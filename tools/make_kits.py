"""Turns the recordings (tools/kits.py) into Content/Kits/<n>.dkz, one file per kit.

    python tools/make_kits.py [kit ...]       needs NumPy, SciPy and ffmpeg; run once, the .dkz files are checked in

For every hit: decode to 44.1 kHz, turn microphones that work against each other the right way round, mix the close ones, tidy each layer
with a little EQ (what an engineer does before the first fader), cut the silence before the stroke (the microphones keep their distances),
trim and fade the tail. Then choose hits spread evenly from softest to hardest, measure how loud each is (K-weighted, first 150 ms of the
mix) and balance the sounds of the kit against its snare. Kits without room microphones get a room: their own overheads and close
microphones played into a decaying-noise impulse response made here.

File: "DKZ1", u32 hits, then per hit: u32 sound, f32 loudness in dB, 3 x (u32 frames, u32 channels, f32 gain, u32 byte offset, u32 byte
length), then the data: 16-bit samples packed without loss (blocks of 256: 2 bits predictor order, 5 bits Rice parameter, codes).
"""
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tools"))
import kits  # noqa: E402

SRC = Path(os.environ.get("DRUMZ_SAMPLES", root.parents[1] / "briefs/Drumz-ref/samples")).resolve()
CACHE = SRC.parent / "cache"
SR = 44100
#            hits kept, longest in seconds, loudness against the snare in dB
PLAN = dict(KICK=(14, 1.0, -1.5), SNARE=(20, 0.9, 0), RIMSHOT=(8, 0.9, 1.0), STICK=(8, 0.5, -8), GHOST=(10, 0.7, -6), TOM_HI=(9, 1.8, -0.5), TOM_MID=(9, 2.0, -0.5),
            TOM_LOW=(9, 2.2, -0.5), HAT_SHUT=(16, 0.45, -9), HAT_HALF=(8, 1.5, -7), HAT_OPEN=(8, 3.2, -5.5), HAT_FOOT=(6, 0.4, -14), CRASH_L=(6, 4.6, -3), CRASH_R=(6, 4.6, -3),
            RIDE=(10, 3.4, -9), BELL=(6, 3.4, -7), CHINA=(5, 3.8, -3))
DRUMS = ("KICK", "SNARE", "RIMSHOT", "STICK", "GHOST", "TOM_HI", "TOM_MID", "TOM_LOW")
CLOSE_TOO = DRUMS + ("HAT_SHUT", "HAT_HALF", "HAT_OPEN", "HAT_FOOT", "RIDE", "BELL")
# the layers of one sound against each other: overheads and room below the close microphone, dB
OVER = dict(KICK=-13, SNARE=-6, RIMSHOT=-6, STICK=-5, GHOST=-5, TOM_HI=-7, TOM_MID=-7, TOM_LOW=-8)
ROOM = dict(KICK=-14, SNARE=-12, RIMSHOT=-12, STICK=-13, GHOST=-13, TOM_HI=-13, TOM_MID=-13, TOM_LOW=-13)


def pk(hz, q, db):
    A, w = 10 ** (db / 40), 2 * np.pi * hz / SR
    al, c = np.sin(w) / (2 * q), np.cos(w)
    a0 = 1 + al / A
    return [(1 + al * A) / a0, -2 * c / a0, (1 - al * A) / a0, 1, -2 * c / a0, (1 - al / A) / a0]


def shelf(hz, db, high):
    A, w = 10 ** (db / 40), 2 * np.pi * hz / SR
    c, al, s = np.cos(w), np.sin(w) / 2 * np.sqrt(2), 1 if high else -1
    r = 2 * np.sqrt(A) * al
    b = [A * ((A + 1) + s * (A - 1) * c + r), -2 * s * A * ((A - 1) + s * (A + 1) * c), A * ((A + 1) + s * (A - 1) * c - r)]
    a = [(A + 1) - s * (A - 1) * c + r, 2 * s * ((A - 1) - s * (A + 1) * c), (A + 1) - s * (A - 1) * c - r]
    return [x / a[0] for x in b] + [x / a[0] for x in a]


def hp(hz, n=2):
    return [list(s) for s in butter(n, hz, "highpass", fs=SR, output="sos")]


# the engineer's first moves, per kit: how much (1 = as listed)
AMOUNT = [1.0, 0.9, 0.45, 0.5]
EQ = dict(
    KICK=[pk(62, 1.0, 5), pk(360, 1.1, -7), pk(3800, 0.9, 6), shelf(9000, 2, True)],
    SNARE=[pk(205, 1.1, 3), pk(520, 1.6, -3), pk(5200, 0.8, 4), shelf(9500, 3, True)],
    STICK=[pk(1700, 1.0, 2), shelf(8000, 3, True)],
    TOM_HI=[pk(135, 1.0, 3), pk(480, 1.0, -6), pk(4600, 0.9, 5)], TOM_MID=[pk(110, 1.0, 3), pk(430, 1.0, -6), pk(4400, 0.9, 5)],
    TOM_LOW=[pk(82, 1.0, 4), pk(380, 1.0, -7), pk(4000, 0.9, 6)],
    HAT=[pk(420, 1.0, -3), shelf(9000, 2, True)], CYM=[pk(420, 0.9, -3), shelf(10000, 2, True)])


def eq(x, art, kit, layer):
    k = AMOUNT[kit]
    if layer == "close":
        base = {"RIMSHOT": "SNARE", "GHOST": "SNARE"}.get(art, art)
        base = "HAT" if art.startswith("HAT") or art in ("RIDE", "BELL") else base
        s = [scale(q, k) for q in EQ[base]] + (hp(28) if art == "KICK" else hp(55) if art in DRUMS else hp(260))
    elif art in DRUMS:
        s = hp(90 if layer == "over" else 45) + [scale(pk(420, 0.9, -3), k), scale(shelf(9500, 2, True), k)]
    else:
        s = hp(190) + [scale(q, k) for q in EQ["CYM"]]
    return sosfilt(np.array(s), x, axis=-1)


def scale(sos, k):
    """a section taken only part of the way: mixed with straight wire (all sections here are minimum phase and gentle)"""
    b, a = np.array(sos[:3]), np.array(sos[3:])
    return list(a + k * (b - a)) + list(a)


KA = [[1.5351249, -2.6916962, 1.1983928, 1, -1.6906593, 0.7324808], [1, -2, 1, 1, -1.9900475, 0.9900723]]


def loud(x):
    """K-weighted energy of the first 150 ms (cymbals speak in that time too), dB"""
    y = sosfilt(np.array(KA), np.atleast_2d(x)[:, : int(0.15 * SR)], axis=-1)
    return 10 * np.log10(max(1e-12, float((y ** 2).sum() / (0.15 * SR))))


def read(f):
    a = np.load((CACHE / f.relative_to(SRC)).with_suffix(".npy"))
    return a.astype(np.float64)


def put(dst, src, g):
    n = max(dst.shape[1], src.shape[1])
    out = np.zeros((dst.shape[0], n))
    out[:, : dst.shape[1]] += dst
    out[:, : src.shape[1]] += g * src
    return out


def low(x):
    return lfilter(*butter(2, 500, fs=SR), np.atleast_2d(x).mean(0))[: int(0.12 * SR)]


def agree(a, b):
    """+1 when b pulls the same way as a in the lows, else -1; a few milliseconds of distance are allowed"""
    n = min(len(a), len(b))
    c = np.correlate(np.pad(a[:n], 220), b[:n], "valid") if n else np.zeros(1)
    c = c[180:]                                              # b (further away) comes later: look that way
    return -1.0 if -c.min() > 1.25 * c.max() else 1.0


def pitch(x, semis):
    from fractions import Fraction
    q = Fraction(2 ** (-semis / 12)).limit_denominator(60)
    return resample_poly(x, q.numerator, q.denominator, axis=-1)


def room_ir(kit):
    """a made room: thinning early echoes, then noise that dies away faster at the top"""
    rng = np.random.default_rng(40 + kit)
    T, n = (0.62, int(1.1 * SR)) if kit == 1 else (0.34, int(0.7 * SR))
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    for lo, hi, f in ((60, 250, 1.15), (250, 1200, 1.0), (1200, 4000, 0.72), (4000, 9500, 0.42)):
        band = sosfilt(butter(2, (lo, hi), "bandpass", fs=SR, output="sos"), rng.standard_normal((2, n)), axis=-1)
        out += band * 10 ** (-3 * t / (T * f)) * np.sqrt(np.clip(t / 0.030, 0, 1)) * (0.6 if hi > 4000 else 1.0)
    for c in range(2):
        for _ in range(16):
            at = int((0.004 + 0.034 * rng.random() ** 1.4) * SR)
            out[c, at] += (1 if rng.random() < 0.6 else -1) * 14 * (0.04 - at / SR) / 0.04
    out = np.pad(out, ((0, 0), (int(0.009 * SR), 0)))
    return out / np.sqrt((out ** 2).sum(-1, keepdims=True))


def hits_of(kit, art, src):
    out = []
    for h in src:
        close = np.zeros((1, 1))
        first = None
        for (files, g) in h["close"]:
            m = read(files[0]).mean(0, keepdims=True)
            sign = 1.0 if first is None else agree(first, low(m))
            first = low(m) if first is None else first
            close = put(close, m, abs(g) * sign)
        lay = [close]
        for part in ("over", "room"):
            x = np.zeros((2, 1))
            for l, r, g in h[part]:
                a = read(l[0])
                if r:
                    a = put(np.vstack([a[:1], np.zeros((1, a.shape[1]))]), np.vstack([np.zeros((1, 1)), np.zeros((1, 1))]), 0)
                    b = read(r[0])
                    a = put(a, np.vstack([np.zeros_like(b), b]), 1)
                elif a.shape[0] == 1:
                    a = np.vstack([a, a])
                x = put(x, a, g)
            lay.append(x)
        out.append(lay)
    return out


def finish(kit, art, lays, ir):
    keep, longest, target = PLAN[art]
    if kit == 3 and art == "GHOST":                          # the brush stirs: one sweep out of a long recording
        longest = 0.55
        for lay in lays:
            a = int(0.9 * SR)
            n = int(longest * SR)
            w = np.sin(np.pi * np.clip(np.arange(n) / n, 0, 1) ** 0.7) ** 1.2
            for i in (0, 1):
                lay[i] = lay[i][:, a: a + n] * w
    res = []
    for lay in lays:
        if art not in CLOSE_TOO:
            lay[0] = np.zeros((1, 1))
        if art in DRUMS and lay[2].shape[1] < 100:           # no room microphones: play it into the made room
            dry = put(np.vstack([lay[0], lay[0]]) * 0.35, lay[1], 1.0)
            lay[2] = np.vstack([fftconvolve(dry[c], ir[c]) for c in (0, 1)])
        if art not in DRUMS:
            lay[2] = np.zeros((2, 1))
        lay = [eq(x, art, kit, n) if x.shape[1] > 100 else x for x, n in zip(lay, ("close", "over", "room"))]
        # the stroke: where the first microphone rises to a twentieth of its peak, half a millisecond before that
        on = []
        for x in lay[:2]:
            if x.shape[1] > 100:
                e = np.abs(x).max(0)
                on.append(int(np.argmax(e > e.max() * 0.05)))
        a = max(0, min(on) - 22)
        for i, x in enumerate(lay):
            if x.shape[1] <= 100:
                continue
            x = x[:, a: a + int(min(longest, 1.1 if i == 2 else 9) * SR)].copy()
            e = np.abs(x).max(0)
            e = np.maximum.accumulate(e[::-1])[::-1]
            n = max(2000, int(np.argmax(e < e[0] * 10 ** (-60 / 20))) or x.shape[1])
            x = x[:, :n]
            f = int(n * 0.35)
            x[:, -f:] *= np.cos(np.linspace(0, np.pi / 2, f)) ** 2
            u = min(18, n)
            x[:, :u] *= np.linspace(0, 1, u) ** 0.5
            lay[i] = x
        if lay[0].shape[1] > 100 and art in DRUMS:           # do overheads and room push with the close microphone?
            for i in (1, 2):
                lay[i] *= agree(low(lay[0]), low(lay[i]))
        res.append(lay)
    # spread evenly over loudness, the hardest hit always in
    ref = 0 if res[0][0].shape[1] > 100 and art in DRUMS else 1
    lev = np.array([loud(x[ref]) for x in res])
    order = np.argsort(lev)
    ok = [i for i in order if lev[i] > lev.max() - 38]
    if len(ok) > keep:
        want, pick = np.linspace(lev[ok[0]], lev[ok[-1]], keep), []
        for w in want[::-1]:
            left = [i for i in ok if i not in pick]
            pick.append(min(left, key=lambda i: abs(lev[i] - w)))
        ok = sorted(pick, key=lambda i: lev[i])
    res = [res[i] for i in ok]
    # layers against each other, measured on the louder half
    top = res[len(res) // 2:]
    mean = lambda i: float(np.mean([loud(x[i]) for x in top]))
    if ref == 0:
        gains = [0.0, mean(0) + OVER[art] - mean(1), mean(0) + ROOM[art] - mean(2)]
    else:
        gains = [(mean(1) - 5 - mean(0)) if top[0][0].shape[1] > 100 else 0.0, 0.0, 0.0]
    for x in res:
        for i in range(3):
            x[i] = x[i] * 10 ** (gains[i] / 20)
    return res


def mix(lay):
    m = np.vstack([lay[0], lay[0]])
    for x in lay[1:]:
        m = put(m, x, 1.0)
    return m


def pack(x):
    """whole numbers up to 17 bits (right minus left needs one more than the sound itself) -> bytes, without loss"""
    B = 256
    n = len(x)
    x = np.pad(x.astype(np.int64), (0, (-n) % B))
    d1 = np.diff(x, prepend=0)
    d2 = np.diff(d1, prepend=0)
    d3 = np.diff(d2, prepend=0)
    r = np.stack([x, d1, d2, d3]).reshape(4, -1, B)
    u = np.where(r >= 0, 2 * r, -2 * r - 1)
    order = u.sum(2).argmin(0)
    u = u[order, np.arange(u.shape[1])]
    ks = np.arange(18)
    cost = np.stack([((u >> k).sum(1) + B * (k + 1)) + 1e9 * ((u >> k).max(1) > 30) for k in ks])
    k = cost.argmin(0)
    q = u >> k[:, None]
    # every code: q zeros, a one, then k bits, high first; every block: 7 bits in front
    ln = (q + 1 + k[:, None])
    ln = np.concatenate([np.full((len(k), 1), 7), ln], 1).ravel()
    val = np.concatenate([((order << 5) | k)[:, None], (1 << k[:, None]) | (u & ((1 << k[:, None]) - 1))], 1).ravel()
    end = np.cumsum(ln)
    bits = np.zeros(int(end[-1]) + 64, np.uint8)
    for b in range(19):
        s = (val >> b) & 1
        w = np.nonzero(s)[0]
        bits[end[w] - 1 - b] = 1
    return np.packbits(bits).tobytes()


def unpack(b, n):
    """slow, for the self-test only"""
    bits = np.unpackbits(np.frombuffer(b, np.uint8))
    p, out, h = 0, [], [0, 0, 0]
    while len(out) < n:
        v = int("".join(map(str, bits[p: p + 7])), 2)
        p += 7
        o, k = v >> 5, v & 31
        for _ in range(256):
            q = 0
            while not bits[p]:
                q += 1
                p += 1
            p += 1
            u = (q << k) | (int("".join(map(str, bits[p: p + k])), 2) if k else 0)
            p += k
            e = (u >> 1) ^ -(u & 1)
            v = e + (0, h[0], 2 * h[0] - h[1], 3 * h[0] - 3 * h[1] + h[2])[o]
            h = [v, h[0], h[1]]
            out.append(v)
    return np.array(out[:n])


def build(kit):
    src = kits.load(SRC)[kit]
    ir = room_ir(kit)
    done = {}
    for art in kits.ARTS:
        if src.get(art):
            done[art] = finish(kit, art, hits_of(kit, art, src[art]), ir)
    if "TOM_MID" not in done:                                # a kit with two toms: the small one, tuned down four semitones
        done["TOM_MID"] = [[pitch(x, -4) if x.shape[1] > 100 else x for x in lay] for lay in done["TOM_HI"]]
    if kit == 0:                                             # no rimshots were recorded: the hardest snares with the rim's own click on top
        rim = done["RIMSHOT"]
        sn = done["SNARE"][-8:]
        done["RIMSHOT"] = [[put(a, b, 10 ** ((loud(s[0]) - loud(r[0]) - 5) / 20)) if b.shape[1] > 100 else a for a, b in zip(s, r)]
                           for s, r in zip(sn, [rim[min(len(rim) - 1, i * len(rim) // len(sn))] for i in range(len(sn))])]
        done["GHOST"] = [[x.copy() for x in lay] for lay in done["SNARE"][:12]]
    if kit == 2:                                             # recorded from the front: turned round so that every kit is heard from the stool
        for art, hits in done.items():
            if art != "CHINA":                               # (its china stands by the hi-hat; ours is on the right)
                done[art] = [[x[::-1] if len(x) > 1 else x for x in lay] for lay in hits]
    head, data, lines, ram = [], [], [], 0
    at = 0
    ref = None
    snare = max(loud(mix(x)) for x in done["SNARE"])
    for n, art in enumerate(kits.ARTS):
        hits = done[art]
        lv = [loud(mix(x)) for x in hits]
        g = 10 ** ((snare + PLAN[art][2] - max(lv)) / 20)
        g = min(g, 5.0 * 10 ** (snare / 20) / max(np.abs(mix(x)).max() for x in hits))      # no sound more pointed than the snare
        o = hits[-1][1]
        lean = 10 * np.log10(((o[1] ** 2).sum() + 1e-12) / ((o[0] ** 2).sum() + 1e-12)) if len(o) > 1 else 0.0
        tops = [max(np.abs(x[i]).max() for x in hits) or 1.0 for i in range(3)]
        for x, l in zip(hits, lv):
            row = struct.pack("<If", n, l + 20 * np.log10(g) - snare)
            for i in range(3):
                if x[i].shape[1] <= 100:
                    row += struct.pack("<IIfII", 0, 0, 0.0, 0, 0)
                    continue
                q = np.round(x[i] * (30000.0 / tops[i])).astype(np.int64)
                b = pack(q[0])
                if len(q) > 1:                                   # two channels: the length of the first goes in front
                    b = struct.pack("<I", len(b)) + b + pack(q[1] - q[0])
                ram += q.size * 2
                row += struct.pack("<IIfII", q.shape[1], len(q), float(tops[i] * g / 10 ** (snare / 20) / 30000.0), at, len(b))
                data.append(b)
                at += len(b)
            head.append(row)
        m = mix(hits[-1]) * g / 10 ** (snare / 20)
        lines.append("%-9s %2d hits %6.1f..%5.1f dB  %4.2f s  peak of the hardest %5.2f  overheads lean right %+5.1f dB" % (art, len(hits), min(lv) - snare + 20 * np.log10(g), max(lv) - snare + 20 * np.log10(g),
                                                                                 max(x[1].shape[1] for x in hits) / SR, np.abs(m).max(), lean))
    out = root / "Content/Kits" / ("%d.dkz" % kit)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(b"DKZ1" + struct.pack("<I", len(head)) + b"".join(head) + b"".join(data))
    return "== %s: %d hits, %.1f MB on disk, %.1f MB in memory\n   %s" % (kits.KITS[kit], len(head), out.stat().st_size / 1e6, ram / 1e6, "\n   ".join(lines))


if __name__ == "__main__":
    t = np.round(np.random.default_rng(1).standard_normal(700) * np.exp(-np.arange(700) / 90) * 9000).astype(int)
    t[5:9] = 60000, -60000, 59000, -65000
    assert (unpack(pack(t), 700) == t).all()
    which = [int(a) for a in sys.argv[1:]] or [0, 1, 2, 3]
    with ProcessPoolExecutor(4) as ex:
        for s in ex.map(build, which):
            print(s, flush=True)
