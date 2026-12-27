"""Drumz's four drum sets, rendered in Blender 5.x (Cycles) from the drummer's stool.

    blender -b -P tools/render_kit.py -- --kit 0 [--kit 1 ...] [--pose rest] [--pose snare1 ...] [--draft]
    blender -b -P tools/render_kit.py -- --masks        only where each piece is visible: build/kit/mask_<piece>.png (one kit is enough:
                                                        the four stand in the same places)

Writes build/kit/k<kit>_<pose>.png. Poses: rest, and for every piece <piece>1 (just struck) and <piece>2 (settling). Without
--pose all of them. tools/cut_kit.py turns the pictures into tools/chassis/. The normal build never runs Blender.
Where everything stands comes from tools/stage.py. All geometry and materials are our own.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import numpy as np  # noqa: E402
import stage as S  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
DRAFT = "--draft" in ARGS
KITS = [int(b) for a, b in zip(ARGS, ARGS[1:]) if a == "--kit"] or [0, 1, 2, 3]
POSES = [b for a, b in zip(ARGS, ARGS[1:]) if a == "--pose"] or ["rest"] + [n + p for n in S.ORDER for p in "12"]
OUT = TOOLS.parent / "build/kit"
OUT.mkdir(parents=True, exist_ok=True)

# finish of the shells (two tones of the grain or sparkle), hoops, heads, cymbals, rug
LOOKS = [
    dict(name="Studio", kind="wood", a=(176, 92, 34), b=(112, 50, 16), hoop="chrome", head=(236, 232, 222), dot=None, cym=(214, 172, 98), rug=(58, 34, 30), rug2=(96, 62, 44)),
    dict(name="Big Rock", kind="sparkle", a=(168, 12, 18), b=(70, 2, 6), hoop="black", head=(238, 236, 232), dot=(24, 24, 26), cym=(232, 194, 116), rug=(26, 26, 30), rug2=(62, 60, 66)),
    dict(name="Jazz", kind="sparkle", a=(20, 128, 132), b=(4, 46, 56), hoop="chrome", head=(240, 230, 206), dot=None, cym=(190, 146, 82), rug=(66, 26, 36), rug2=(120, 74, 52)),
    dict(name="Brushes", kind="pearl", a=(236, 228, 208), b=(196, 182, 152), hoop="brass", head=(234, 220, 190), dot=None, cym=(164, 124, 70), rug=(34, 46, 42), rug2=(84, 92, 74)),
]


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def material(name, color, metal=0.0, rough=0.4, coat=0.0, spec=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.06
    if spec is not None:
        p.inputs["Specular IOR Level"].default_value = spec
    return m


def nodes(m):
    nt = m.node_tree
    return nt, nt.nodes["Principled BSDF"], lambda kind: nt.nodes.new("ShaderNode" + kind), nt.links.new


def ramp(nt, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    while len(e) < len(stops):
        e.new(0.5)
    for x, (at, col) in zip(e, stops):
        x.position, x.color = at, (*col, 1)
    return r


def shell_material(k):
    a, b = srgb(k["a"]), srgb(k["b"])
    if k["kind"] == "wood":                                  # maple under lacquer, grain round the shell
        m = material("Shell", a, 0.0, 0.32, 0.9)
        nt, p, new, link = nodes(m)
        tc, mp, n = new("TexCoord"), new("Mapping"), new("TexNoise")
        mp.inputs["Scale"].default_value = (2.0, 2.0, 38.0)
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 2.4, 6.0
        r = ramp(nt, [(0.34, b), (0.66, a)])
        link(tc.outputs["Object"], mp.inputs["Vector"]); link(mp.outputs["Vector"], n.inputs["Vector"])
        link(n.outputs["Fac"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"])
        return m
    if k["kind"] == "sparkle":                               # metal flakes under lacquer
        m = material("Shell", a, 0.75, 0.30, 1.0)
        nt, p, new, link = nodes(m)
        tc, v = new("TexCoord"), new("TexVoronoi")
        v.inputs["Scale"].default_value = 420.0
        r = ramp(nt, [(0.0, b), (0.55, a), (1.0, tuple(min(1, 2.2 * x + 0.04) for x in a))])
        link(tc.outputs["Object"], v.inputs["Vector"]); link(v.outputs["Color"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"])
        bump = new("Bump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.002
        link(v.outputs["Color"], bump.inputs["Height"]); link(bump.outputs["Normal"], p.inputs["Normal"])
        return m
    m = material("Shell", a, 0.0, 0.22, 1.0)                  # marine pearl: slow clouds
    nt, p, new, link = nodes(m)
    tc, n = new("TexCoord"), new("TexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = 9.0, 3.0, 2.2
    r = ramp(nt, [(0.36, b), (0.60, a)])
    link(tc.outputs["Object"], n.inputs["Vector"]); link(n.outputs["Fac"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"])
    return m


def cymbal_material(k):
    m = material("Cymbal", srgb(k["cym"]), 1.0, 0.27)
    nt, p, new, link = nodes(m)
    tc, sep = new("TexCoord"), new("SeparateXYZ")
    link(tc.outputs["Object"], sep.inputs["Vector"])
    x2, y2, add, root, wave = (new("Math") for _ in range(5))
    for t, axis in ((x2, "X"), (y2, "Y")):
        t.operation = "MULTIPLY"; link(sep.outputs[axis], t.inputs[0]); link(sep.outputs[axis], t.inputs[1])
    add.operation = "ADD"; link(x2.outputs[0], add.inputs[0]); link(y2.outputs[0], add.inputs[1])
    root.operation = "SQRT"; link(add.outputs[0], root.inputs[0])
    wave.operation = "MULTIPLY"; wave.inputs[1].default_value = 260.0; link(root.outputs[0], wave.inputs[0])
    n = new("TexNoise"); n.noise_dimensions = "1D"
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.0, 3.0
    link(wave.outputs[0], n.inputs["W"])                      # the lathe's grooves: rings of noise
    bump = new("Bump"); bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.20, 0.0010
    link(n.outputs["Fac"], bump.inputs["Height"]); link(bump.outputs["Normal"], p.inputs["Normal"])
    c = srgb(k["cym"])
    r = ramp(nt, [(0.25, tuple(0.84 * v for v in c)), (0.75, tuple(min(1, 1.10 * v) for v in c))])
    link(n.outputs["Fac"], r.inputs["Fac"]); link(r.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Anisotropic"].default_value = 0.7
    tan = new("Tangent"); tan.direction_type, tan.axis = "RADIAL", "Z"
    link(tan.outputs["Tangent"], p.inputs["Tangent"])
    return m


def frame_of(name):
    """the piece's own axes as a matrix: x = u, y = v, z = out of the face"""
    u, v, n = S.axes(name)
    c = S.PIECES[name][0]
    return Matrix((( *(float(a) for a in (u[0], v[0], n[0])), c[0]), (*(float(a) for a in (u[1], v[1], n[1])), c[1]), (*(float(a) for a in (u[2], v[2], n[2])), c[2]), (0, 0, 0, 1)))


def lathe(name, M, profile, mat, seg=160, smooth=True, close=False):
    bm = bmesh.new()
    loops = [[bm.verts.new((r * math.cos(i * math.tau / seg), r * math.sin(i * math.tau / seg), z)) for i in range(seg)] for r, z in profile]
    for a, b in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if close:
        bm.faces.new(loops[-1]); bm.faces.new(list(reversed(loops[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for f in me.polygons:
        f.use_smooth = smooth and len(f.vertices) == 4
    o = bpy.data.objects.new(name, me)
    o.matrix_world = M
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def ring(name, M, r, t, z, mat, tall=1.0):
    n = 20
    return lathe(name, M, [(r + t * math.cos(math.tau * i / n), z + tall * t * math.sin(math.tau * i / n)) for i in range(n + 1)], mat, 192)


def rod(name, a, b, r, mat, seg=20):
    a, b = Vector(a), Vector(b)
    q = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return lathe(name, Matrix.Translation(a) @ q, [(0.0005, 0), (r, 0), (r, (b - a).length), (0.0005, (b - a).length)], mat, seg)


def box(name, M, dims, mat, bevel=0.004):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.data.transform(Matrix.Diagonal((*dims, 1)))
    o.matrix_world = M
    o.name = name
    o.data.materials.append(mat)
    b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 3
    return o


def at(M, x, y, z):
    return M @ Vector((x, y, z))


def build(kit):
    k = LOOKS[kit]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 40 if DRAFT else 180
    sc.cycles.use_denoising = True
    sc.cycles.seed = 7
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                sc.cycles.device = "GPU"
                break
        except (TypeError, RuntimeError):
            continue
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = S.W, S.H, 100
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
    sc.view_settings.exposure = 0.0
    sc.world = bpy.data.worlds.new("Room")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.30, 0.31, 0.36, 1), 0.32

    chrome = material("Chrome", (0.72, 0.72, 0.74), 1.0, 0.14)
    steel = material("Steel", (0.42, 0.42, 0.44), 1.0, 0.30)
    black = material("Black metal", (0.018, 0.018, 0.02), 0.6, 0.30, 0.5)
    brass = material("Brass", (0.74, 0.50, 0.20), 1.0, 0.22)
    rubber = material("Rubber", (0.012, 0.012, 0.013), 0.0, 0.6)
    felt = material("Felt", srgb((206, 200, 186)), 0.0, 0.95)
    hoop = dict(chrome=chrome, black=black, brass=brass)[k["hoop"]]
    shell, cym = shell_material(k), cymbal_material(k)
    wood = material("Hoop wood", srgb(k["a"]) if k["kind"] != "pearl" else srgb((120, 78, 40)), 0.0, 0.3, 0.8)

    def head_material(name, strength):
        """a coated skin; when it is struck it lights up from the middle, warm"""
        m = material("Head " + name, srgb(k["head"]), 0.0, 0.55, 0.0, 0.25)
        nt, p, new, link = nodes(m)
        n = new("TexNoise"); n.inputs["Scale"].default_value = 700.0
        b = new("Bump"); b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 0.12, 0.0005
        link(n.outputs["Fac"], b.inputs["Height"]); link(b.outputs["Normal"], p.inputs["Normal"])
        p.inputs["Emission Color"].default_value = (1.0, 0.50, 0.14, 1)
        p.inputs["Emission Strength"].default_value = strength
        return m

    heads, moving = {}, {}

    def drum(name, depth, lugs, bottom=True):
        M, r = frame_of(name), S.PIECES[name][1]
        s = r * 0.955                                        # the skin meets the hoop just inside the face's edge
        lathe("Shell " + name, M, [(s, -0.012), (s, -depth)], shell, 192)
        m = head_material(name, 0.0)
        heads[name] = m
        lathe("Head " + name, M, [(0.0005, 0), (s * 0.5, 0), (s * 0.955, -0.0005), (s * 0.985, -0.004), (s * 1.0, -0.014)], m, 192)
        if k["dot"] and name in ("snare", "tomhi", "tommid", "tomlow"):
            lathe("Dot", M, [(0.0005, 0.0008), (s * 0.36, 0.0008), (s * 0.362, 0.0003)], material("Dot", srgb(k["dot"]), 0.0, 0.45), 96)
        # a triple-flanged hoop: flat band, rolled top edge
        lathe("Hoop " + name, M, [(s + 0.003, -0.016), (s + 0.004, 0.012), (s + 0.0055, 0.017), (s + 0.011, 0.017), (s + 0.011, 0.012), (s + 0.0065, 0.010),
                                  (s + 0.0065, -0.012), (s + 0.014, -0.014), (s + 0.014, -0.018), (s + 0.003, -0.018)], hoop, 192)
        if bottom:
            lathe("Hoop low " + name, M, [(s + 0.002, -depth + 0.02), (s + 0.012, -depth + 0.02), (s + 0.012, -depth - 0.012), (s + 0.002, -depth - 0.012)], hoop, 192)
        for i in range(lugs):
            a = math.tau * (i + 0.5) / lugs
            c, d = math.cos(a), math.sin(a)
            rod("Rod", at(M, c * (s + 0.013), d * (s + 0.013), 0.004), at(M, c * (s + 0.013), d * (s + 0.013), -depth * 0.45), 0.0028, chrome, 12)
            rod("Rod head", at(M, c * (s + 0.013), d * (s + 0.013), -0.002), at(M, c * (s + 0.013), d * (s + 0.013), 0.011), 0.0052, chrome, 8)
            L = M @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((s + 0.008, 0, -depth * 0.45))
            box("Lug", L, (0.020, 0.018, min(0.055, depth * 0.35)), hoop if hoop is not black else chrome, 0.006)
        return M, s

    def stand(x, y, top, r=0.011, spread=0.21, turn=0.4):
        rod("Tube", (x, y, 0.16), (x, y, top * 0.62), r * 1.25, chrome)
        rod("Tube", (x, y, top * 0.60), (x, y, top), r * 0.8, chrome)
        lathe("Collar", Matrix.Translation((x, y, top * 0.60)), [(0.001, -0.018), (r * 2.0, -0.018), (r * 2.0, 0.018), (0.001, 0.018)], black, 40)
        for i in range(3):
            a = turn + math.tau * i / 3
            e = (x + spread * math.cos(a), y + spread * math.sin(a), 0.016)
            rod("Leg", (x, y, 0.30), e, r * 0.62, chrome)
            rod("Foot", e, (e[0] + 0.03 * math.cos(a), e[1] + 0.03 * math.sin(a), 0.012), r * 1.3, rubber)

    def plate(name, r, height, bell, M, flip=1.0):
        """a cymbal: bell, bow, edge; both sides"""
        pts, n = [], 26
        rb = r * 0.21
        for i in range(n + 1):
            q = i / n * r
            z = height * (1 - (q / r) ** 1.8)
            if q < rb:
                z += bell * math.sqrt(max(0.0, 1 - (q / rb) ** 2.4))
            pts.append((max(0.004, q), z * flip))
        return lathe(name, M, pts + [(q, z - 0.0012 * flip) for q, z in reversed(pts)], cym, 224)

    def cymbal(name, base):
        M, r = frame_of(name), S.PIECES[name][1]
        parts = [plate("Cymbal " + name, r, r * 0.055, r * 0.055, M)]
        if name == "china":                                  # its edge turns up
            for v in parts[0].data.vertices:
                q = math.hypot(v.co.x, v.co.y) / r
                if q > 0.78:
                    v.co.z += (q - 0.78) * r * 0.42
        top = r * 0.11
        parts.append(lathe("Felt", M, [(0.001, top), (0.017, top), (0.017, top + 0.012), (0.001, top + 0.012)], felt, 40))
        parts.append(lathe("Wing nut", M, [(0.001, top + 0.012), (0.009, top + 0.012), (0.008, top + 0.032), (0.001, top + 0.034)], chrome, 24))
        moving[name] = (parts, [p.matrix_world.copy() for p in parts], M)
        c = at(M, 0, 0, 0)
        joint = at(M, 0, 0, -0.10)
        rod("Tilter", joint, c, 0.007, chrome)
        lathe("Joint", Matrix.Translation(joint), [(0.001, -0.02), (0.017, -0.02), (0.017, 0.02), (0.001, 0.02)], chrome, 32)
        rod("Boom", joint, base, 0.009, chrome)
        stand(base[0], base[1], base[2], 0.012)

    # ---- the floor: dark boards, a rug
    floor = material("Floor", srgb((46, 34, 27)), 0.0, 0.42, 0.15)
    nt, p, new, link = nodes(floor)
    geo, mp, br = new("NewGeometry"), new("Mapping"), new("TexBrick")
    mp.inputs["Rotation"].default_value = (0, 0, math.pi / 2)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value, br.inputs["Mortar Size"].default_value = 1.6, 0.115, 0.0018
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (*srgb((52, 38, 29)), 1), (*srgb((38, 28, 23)), 1)
    br.inputs["Mortar"].default_value = (0.002, 0.0015, 0.001, 1)
    link(geo.outputs["Position"], mp.inputs["Vector"]); link(mp.outputs["Vector"], br.inputs["Vector"]); link(br.outputs["Color"], p.inputs["Base Color"])
    box("Floor", Matrix.Translation((0, 1, -0.05)), (12, 12, 0.1), floor, 0)
    rug = material("Rug", srgb(k["rug"]), 0.0, 0.95, 0.0, 0.05)
    trim = material("Rug border", srgb(k["rug2"]), 0.0, 0.95, 0.0, 0.05)
    box("Rug border", Matrix.Translation((0, 0.42, 0.004)), (2.30, 1.72, 0.008), trim, 0.003)
    box("Rug", Matrix.Translation((0, 0.42, 0.006)), (2.16, 1.58, 0.009), rug, 0.003)

    # ---- kick: the side the beater hits
    M, s = drum("kick", 0.40, 10, False)
    r = S.PIECES["kick"][1]
    lathe("Kick hoop", M, [(s + 0.004, -0.030), (s + 0.004, 0.022), (s + 0.018, 0.022), (s + 0.018, -0.030)], wood, 192)
    for i in range(10):
        a = math.tau * (i + 0.5) / 10
        L = M @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((s + 0.012, 0, 0.022))
        box("Claw", L, (0.030, 0.020, 0.008), chrome, 0.003)
    mask = bpy.data.images.load(str(TOOLS / "brand/greasy-wtf-mask.png"))
    lw = s * 1.02
    lh = lw * mask.size[1] / mask.size[0]
    me = bpy.data.meshes.new("Mark")
    me.from_pydata([(-lw / 2, -lh / 2, 0), (lw / 2, -lh / 2, 0), (lw / 2, lh / 2, 0), (-lw / 2, lh / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = q
    ink = material("Mark ink", (0.012, 0.011, 0.012), 0.0, 0.5)
    nt, p, new, link = nodes(ink)
    tex = new("TexImage"); tex.image = mask; mask.colorspace_settings.name = "Non-Color"
    link(tex.outputs["Color"], p.inputs["Alpha"])
    mark = bpy.data.objects.new("Mark", me)
    mark.matrix_world = M @ Matrix.Translation((0, s * 0.30, 0.0012))
    sc.collection.objects.link(mark); me.materials.append(ink)
    # beater and its pedal
    pivot = M @ Vector((0, -s * 0.86, 0.14))
    beater = []
    tip = at(M, 0, -s * 0.16, 0.085)
    beater.append(rod("Beater rod", pivot, tip, 0.0048, chrome))
    q = (at(M, 0, -s * 0.16, 0.0) - tip).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    beater.append(lathe("Beater", Matrix.Translation(tip) @ q, [(0.001, -0.026), (0.020, -0.024), (0.024, -0.010), (0.024, 0.016), (0.018, 0.026), (0.001, 0.028)], felt, 48))
    moving["kick"] = (beater, [b.matrix_world.copy() for b in beater], M)
    rod("Axle", pivot + Vector((-0.075, 0, 0)), pivot + Vector((0.075, 0, 0)), 0.007, chrome)
    for x in (-0.075, 0.075):
        rod("Post", pivot + Vector((x, 0, 0)), Vector((pivot.x + x, pivot.y, 0.01)), 0.008, black)
    foot = Matrix.Translation((pivot.x, pivot.y - 0.15, 0.075)) @ Matrix.Rotation(math.radians(18), 4, "X")
    box("Kick pedal", foot, (0.085, 0.27, 0.010), steel, 0.004)
    for y in (-0.08, -0.04, 0.0, 0.04, 0.08):
        box("Tread", foot @ Matrix.Translation((0, y, 0.006)), (0.066, 0.012, 0.004), black, 0.001)

    # ---- snare, toms
    drum("snare", 0.125, 10)
    c = S.PIECES["snare"][0]
    stand(c[0], c[1], c[2] - 0.13, 0.011, 0.24, 0.9)
    drum("tomhi", 0.17, 6)
    drum("tommid", 0.19, 6)
    kick = Vector(S.PIECES["kick"][0])
    for n in ("tomhi", "tommid"):
        T = frame_of(n)
        rod("Tom arm", at(T, 0, 0.02, -0.12), (kick.x + (0.03 if n == "tommid" else -0.03), 0.62, 0.62), 0.010, chrome)
    rod("Tom post", (kick.x, 0.62, 0.30), (kick.x, 0.62, 0.68), 0.014, chrome)
    M, s = drum("tomlow", 0.36, 8)
    for a in (0.5, 2.2, 4.4):
        p0 = at(M, (s + 0.022) * math.cos(a), (s + 0.022) * math.sin(a), -0.10)
        rod("Tom leg", p0, (p0.x, p0.y, 0.02), 0.0065, chrome)
        lathe("Tom foot", Matrix.Translation((p0.x, p0.y, 0)), [(0.001, 0), (0.016, 0), (0.013, 0.035), (0.001, 0.035)], rubber, 24)

    # ---- hi-hat: two plates, a rod through both, a foot pedal
    M, r = frame_of("hat"), S.PIECES["hat"][1]
    top = [plate("Hat top", r, r * 0.06, r * 0.07, M @ Matrix.Translation((0, 0, 0.004)))]
    plate("Hat bottom", r, r * 0.06, r * 0.07, M @ Matrix.Translation((0, 0, -0.012)), -1.0)
    top.append(lathe("Clutch", M, [(0.001, r * 0.12), (0.013, r * 0.12), (0.013, r * 0.12 + 0.040), (0.001, r * 0.12 + 0.040)], chrome, 32))
    top.append(lathe("Hat felt", M, [(0.001, r * 0.105), (0.018, r * 0.105), (0.018, r * 0.125), (0.001, r * 0.125)], felt, 32))
    moving["hat"] = (top, [t.matrix_world.copy() for t in top], M)
    c = S.PIECES["hat"][0]
    rod("Hat rod", (c[0], c[1], 0.3), (c[0], c[1], c[2] + 0.13), 0.0036, chrome)
    stand(c[0], c[1], c[2] - 0.05, 0.011, 0.22, 1.9)
    F, r = frame_of("pedal"), S.PIECES["pedal"][1]
    su, sv = S.SHAPE["pedal"]
    pm = head_material("pedal", 0.0)
    pm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.36, 0.38, 1)
    pm.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.9
    heads["pedal"] = pm
    parts = [box("Hat pedal", F, (1.66 * r * su, 1.72 * r * sv, 0.012), pm, 0.010)]
    for i in range(-3, 4):
        parts.append(box("Hat tread", F @ Matrix.Translation((0, i * 0.052 * r / 0.169, 0.008)), (1.30 * r * su, 0.018, 0.006), black, 0.002))
    moving["pedal"] = (parts, [t.matrix_world.copy() for t in parts], F)
    heel = at(F, 0, -0.86 * r * sv, 0)
    box("Heel plate", Matrix.Translation((heel.x, heel.y - 0.03, heel.z - 0.03)), (1.5 * r * su, 0.08, 0.02), black, 0.006)
    rod("Heel post", (heel.x, heel.y, heel.z - 0.02), (heel.x, heel.y, 0.01), 0.03, black)

    cymbal("crashl", (S.PIECES["crashl"][0][0] - 0.07, S.PIECES["crashl"][0][1] + 0.26, 0.98))
    cymbal("crashr", (S.PIECES["crashr"][0][0] + 0.03, S.PIECES["crashr"][0][1] + 0.28, 0.99))
    cymbal("ride", (S.PIECES["ride"][0][0] + 0.10, S.PIECES["ride"][0][1] + 0.24, 0.80))
    cymbal("china", (S.PIECES["china"][0][0] + 0.10, S.PIECES["china"][0][1] + 0.22, 1.04))

    # ---- light and camera
    def area(name, loc, power, color, size, aim):
        d = bpy.data.lights.new(name, "AREA")
        o = bpy.data.objects.new(name, d)
        sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
        d.energy, d.color, d.shape, d.size, d.size_y = power, color, "RECTANGLE", *size
    area("Key", (-1.9, 0.9, 3.6), 82, (1.0, 0.94, 0.86), (1.5, 1.1), (0, 0.35, 0.7))
    area("Fill", (2.1, 0.7, 3.4), 44, (0.90, 0.94, 1.0), (1.5, 1.6), (0.3, 0.3, 0.8))
    area("Front", (-0.3, -2.6, 1.0), 30, (1.0, 0.96, 0.92), (2.6, 0.7), (0.05, 0.3, 0.5))
    area("Back", (0.2, 3.0, 2.8), 52, (1.0, 0.86, 0.70), (2.8, 0.5), (0, 0.5, 0.8))
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    sc.collection.objects.link(cam)
    R = S.camera()
    cam.matrix_world = Matrix((*[(float(R[0][i]), float(R[1][i]), float(R[2][i]), float(S.EYE[i])) for i in range(3)], (0, 0, 0, 1)))
    cam.data.sensor_width, cam.data.lens = 36.0, 36.0 * S.FOCAL
    sc.camera = cam
    return sc, heads, moving


def pose(heads, moving, which):
    for m in heads.values():
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
    for parts, home, _ in moving.values():
        for p, m in zip(parts, home):
            p.matrix_world = m
    if which == "rest":
        return
    name, step = which[:-1], int(which[-1])
    if name in heads:
        heads[name].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = (0.62, 0.24)[step - 1]
    if name in moving:
        parts, home, M = moving[name]
        if name == "kick":                                   # the beater goes to the skin, then half way back
            d = (M.to_3x3() @ Vector((0, 0, -1))) * (0.056, 0.026)[step - 1]
            move = Matrix.Translation(d)
        elif name == "pedal":
            move = M @ Matrix.Rotation(math.radians((-9, -4)[step - 1]), 4, "X") @ M.inverted()
        else:                                                # a cymbal dips where the stick lands, then swings back
            turn = dict(hat=(5, -2.5)).get(name, (13, -7))[step - 1]
            move = M @ Matrix.Rotation(math.radians(turn), 4, "X") @ Matrix.Rotation(math.radians(turn * 0.35), 4, "Y") @ M.inverted()
        for p, m in zip(parts, home):
            p.matrix_world = move @ m


def masks():
    """white where the coloured parts of a piece are seen, black for everything else and what stands in front of them"""
    scene, _, _ = build(1)
    white, dark = bpy.data.materials.new("White"), bpy.data.materials.new("Dark")
    for m, v in ((white, 1.0), (dark, 0.0)):
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
        e.inputs["Color"].default_value = (v, v, v, 1)
        nt.links.new(e.outputs[0], o.inputs["Surface"])
    whose, now = {}, None
    for o in scene.collection.objects:                       # in the order build() made them: a drum's own parts follow its shell
        name = o.name.split(".")[0]
        if name.startswith("Shell "):
            now = name[6:]
        elif name.startswith("Cymbal "):
            now = None
        if o.type != "MESH":
            continue
        if name.startswith(("Shell ", "Head ", "Hoop ", "Cymbal ")):
            whose[o] = name.split()[-1]
        elif name in ("Dot", "Lug", "Rod", "Rod head"):
            whose[o] = now
        elif name in ("Kick hoop", "Claw", "Mark"):
            whose[o] = "kick"
        elif name in ("Hat top", "Hat bottom"):
            whose[o] = "hat"
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.max_bounces = 64, False, 0
    scene.view_settings.view_transform = "Raw"
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    for o in scene.collection.objects:
        if o.type == "LIGHT":
            o.hide_render = True
    for piece in [n for n in S.ORDER if n != "pedal"]:
        for o in scene.collection.objects:
            if o.type == "MESH":
                o.data.materials[0] = white if whose.get(o) == piece else dark
        scene.render.filepath = str(OUT / ("mask_%s.png" % piece))
        bpy.ops.render.render(write_still=True)


if "--masks" in ARGS:
    masks()
    KITS = []
for kit in KITS:
    scene, heads, moving = build(kit)
    for q in POSES:
        pose(heads, moving, q)
        scene.render.filepath = str(OUT / ("%sk%d_%s.png" % ("draft_" if DRAFT else "", kit, q)))
        bpy.ops.render.render(write_still=True)
