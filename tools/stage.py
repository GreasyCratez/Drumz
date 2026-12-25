"""stage.py - where every drum and cymbal of Drumz stands, seen from the drummer's stool.

One description for three users: tools/render_kit.py builds it in Blender, tools/make_skin.py cuts the pictures of it, and
tools/panel.py turns it into the engine's touch map (src/dz_params.h), so what you see is exactly what you hit.

World: metres, x right, y away from the drummer, z up. A piece is a round face: centre, radius and a tilt. The camera is a plain
perspective camera, so a face maps to the screen by a 3 x 3 matrix, and the touch map is that matrix turned round: screen pixel ->
place on the face (u right, v away from the drummer, 1 = the edge).
"""
import math

import numpy as np

W, H = 1100, 628                          # the picture of the kit on the 1280 x 628 page; the control column is right of it
EYE = np.array([0.0, -1.22, 2.10])
AIM = np.array([0.0, 0.36, 0.60])
FOCAL = 0.900                             # focal length / picture width

# name: centre (x, y, z), radius, tilt towards the drummer (degrees), roll to the right (degrees), kind
PIECES = dict(
    hat=((-0.694, -0.017, 0.920), 0.186, 9.0, 0.0, "hat"),
    snare=((-0.380, -0.104, 0.700), 0.220, 9.0, -3.0, "drum"),
    kick=((0.023, 0.262, 0.340), 0.346, 58.0, 0.0, "kick"),
    tomhi=((-0.194, 0.337, 0.900), 0.189, 30.0, 5.0, "drum"),
    tommid=((0.225, 0.337, 0.900), 0.204, 30.0, -5.0, "drum"),
    tomlow=((0.440, -0.088, 0.680), 0.243, 10.0, 5.0, "drum"),
    crashl=((-0.511, 0.312, 1.160), 0.225, 24.0, 8.0, "cymbal"),
    crashr=((0.452, 0.319, 1.180), 0.204, 24.0, -4.0, "cymbal"),
    ride=((0.678, -0.009, 1.000), 0.203, 20.0, -12.0, "cymbal"),
    china=((0.760, 0.218, 1.240), 0.127, 28.0, -12.0, "cymbal"),
    pedal=((-0.852, -0.023, 0.300), 0.160, 30.0, 0.0, "pedal"),
)
ORDER = list(PIECES)                      # the engine's enum: Kick, Snare, TomLow, TomHi, TomMid, Hat, CrashL, CrashR, Ride, China, Pedal
# what is asked first when a finger lands where two overlap: the upper one
FRONT = ["pedal", "crashl", "crashr", "china", "ride", "hat", "tomhi", "tommid", "snare", "tomlow", "kick"]
SHAPE = dict(pedal=(0.62, 1.35))          # the pedal is a plate: its face is squeezed to this half width, half length


def camera():
    """rows: right, up, back"""
    f = AIM - EYE
    f = f / np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    return np.array([r, np.cross(r, f), -f])


def project(p):
    q = camera() @ (np.asarray(p, float) - EYE)
    k = FOCAL * W / -q[2]
    return np.array([W / 2 + k * q[0], H / 2 - k * q[1]])


def axes(name):
    """the face's own directions in the world: u to the right, v away from the drummer, n out of it"""
    _, _, tilt, roll, _ = PIECES[name]
    a, b = math.radians(tilt), math.radians(roll)
    v = np.array([0, math.cos(a), math.sin(a)])
    n0 = np.array([0, -math.sin(a), math.cos(a)])
    u0 = np.array([1.0, 0, 0])
    u = math.cos(b) * u0 - math.sin(b) * n0
    return u, v, np.cross(u, v)


def on_face(name, u, v, lift=0.0):
    c, r, *_ = PIECES[name]
    su, sv = SHAPE.get(name, (1, 1))
    U, V, N = axes(name)
    return np.array(c) + r * (u * su * U + v * sv * V) + lift * N


def matrix(name):
    """screen pixel (x, y, 1) -> (u, v, 1) up to scale"""
    c, r, *_ = PIECES[name]
    su, sv = SHAPE.get(name, (1, 1))
    U, V, _ = axes(name)
    cam = camera()
    M = np.stack([cam @ (r * su * U), cam @ (r * sv * V), cam @ (np.array(c) - EYE)], 1)
    k = FOCAL * W
    P = np.array([[k, 0, -W / 2], [0, -k, -H / 2], [0, 0, -1.0]])
    m = np.linalg.inv(P @ M)
    return m / np.abs(m[2]).max()


def face(name, x, y):
    q = matrix(name) @ np.array([x, y, 1.0])
    return q[0] / q[2], q[1] / q[2]


def outline(name, r=1.0, n=96, a0=0.0, a1=2 * math.pi):
    return [tuple(project(on_face(name, r * math.cos(t), r * math.sin(t)))) for t in np.linspace(a0, a1, n)]


def hit(x, y):
    """the piece under a pixel and the place on it: the same rule as the engine's"""
    for grow in (1.0, 1.16):
        for n in FRONT:
            u, v = face(n, x, y)
            if math.hypot(u, v) <= grow:
                return n, u, v
    return None, 0, 0


# The touch pads: rectangles that tile the picture without overlapping, one per piece, so two hands can play two pads at once. A pad
# only reports where the finger is; hit() decides what that means, so a corner that shows the neighbour plays the neighbour.
def tiles():
    from tiles import TILES
    return TILES


if __name__ == "__main__":
    for n in ORDER:
        o = np.array(outline(n))
        c = project(PIECES[n][0])
        assert np.hypot(*face(n, *c)) < 1e-6 and abs(np.hypot(*face(n, *o[7])) - 1) < 1e-6
        print("%-7s centre %4d %4d   x %5d..%-5d y %5d..%-5d  %3d x %3d" % (n, *c, *o.min(0)[:1], *o.max(0)[:1], *o.min(0)[1:], *o.max(0)[1:], *(o.max(0) - o.min(0))))
