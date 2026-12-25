"""cut_kit.py - turns the Blender renders of tools/render_kit.py (build/kit/k<kit>_<pose>.png) into the pictures the skin uses:

    chassis/kit.png           a film strip: the four kits at rest, 1100 x 628 each
    chassis/hit_<piece>.png   a film strip a piece: nothing, then for each kit its two struck pictures; only the piece itself
    chassis/hits.json         where each of those lies on the kit

    python tools/cut_kit.py
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import panel
import stage

root = Path(__file__).resolve().parents[1]
SRC, OUT = root / "build/kit", root / "tools/chassis"


def shoulder(im):
    """the brightest metal bends over instead of burning out; everything under three quarters stays as it is"""
    a = np.asarray(im.convert("RGB"), np.float32) / 255
    top = a.max(2, keepdims=True)
    k = 0.74
    new = np.where(top > k, k + (1 - k) * 0.80 * np.tanh((top - k) / (1 - k) * 1.05), top)
    a = a * (new / np.maximum(top, 1e-4))
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def near(name, grow):
    """the area a struck piece may change: its face and what moves or lights round it"""
    m = Image.new("L", (stage.W, stage.H))
    ImageDraw.Draw(m).polygon(stage.outline(name, grow), fill=255)
    if name in ("snare", "tomhi", "tommid", "tomlow"):               # the shell hangs below the face
        o = np.array(stage.outline(name, 1.10))
        d = ImageDraw.Draw(m)
        for dy in range(0, 60, 6):
            d.polygon([(x, y + dy) for x, y in o], fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255


def cut(name, rest):
    grow = {"hat": 1.22, "crashl": 1.22, "crashr": 1.22, "ride": 1.22, "china": 1.25, "pedal": 1.5}.get(name, 1.10)
    allow = near(name, grow)
    frames = []
    for k in range(len(panel.KITS)):
        for p in (1, 2):
            im = shoulder(Image.open(SRC / ("k%d_%s%d.png" % (k, name, p))))
            d = np.abs(np.asarray(im, np.float32) - np.asarray(rest[k], np.float32)).max(2)
            m = Image.fromarray(np.where((d > 9) & (allow > 0.5), 255, 0).astype(np.uint8))
            m = m.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.6))
            a = np.asarray(m, np.float32) / 255 * allow
            frames.append(np.dstack([np.asarray(im, np.float32), a * 255]))
    used = np.max([f[..., 3] for f in frames], 0) > 4
    ys, xs = np.nonzero(used.any(1))[0], np.nonzero(used.any(0))[0]
    x0, x1, y0, y1 = int(xs[0]), int(xs[-1]) + 1, int(ys[0]), int(ys[-1]) + 1
    w, h = x1 - x0, y1 - y0
    strip = np.zeros((h * (1 + len(frames)), w, 4), np.float32)
    for i, f in enumerate(frames):
        part = f[y0:y1, x0:x1].copy()
        part[part[..., 3] < 2] = 0
        strip[h * (i + 1):h * (i + 2)] = part
    Image.fromarray((strip + 0.5).astype(np.uint8), "RGBA").save(OUT / ("hit_%s.png" % name), optimize=True)
    return name, (x0, y0, w, h), float((frames[0][..., 3] > 128).sum())


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    rest = [shoulder(Image.open(SRC / ("k%d_rest.png" % k))) for k in range(len(panel.KITS))]
    strip = Image.new("RGB", (stage.W, stage.H * len(rest)))
    for k, im in enumerate(rest):
        strip.paste(im, (0, k * stage.H))
    strip.save(OUT / "kit.png", optimize=True)
    where, total = {}, 0
    with ThreadPoolExecutor(6) as ex:
        for name, box, n in ex.map(lambda q: cut(q, rest), stage.ORDER):
            where[name] = box
            total += box[2] * box[3] * 4 * panel.LAMPS
            print("  %-7s %s  %d pixels change" % (name, box, n))
    (OUT / "hits.json").write_text(json.dumps(where, indent=1) + "\n", newline="\n")
    print("hits unpack to %.1f MB, the kits to %.1f MB" % (total / 1e6, stage.W * stage.H * 4 * len(rest) / 1e6))
