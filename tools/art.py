"""Drumz artwork that is not a render, drawn from code (Pillow + NumPy): the touch pads' (invisible) puck, the ? button, the picture
that shows what each spot plays, and the Sounds mode tile's background, cut from our own render of the kit.
"""
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import panel_geom as G
import stage

HERE = Path(__file__).resolve().parent
S = 3


@lru_cache(None)
def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(str(HERE / "fonts" / name), size)


def mark(z=40):
    """the XYPad's puck: nothing at all; the struck drum shows the touch instead"""
    return Image.new("RGBA", (z, z))


def help_button(on):
    x0, y0, x1, y1 = G.HELP
    w, h = (x1 - x0) * S, (y1 - y0) * S
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    m = 5 * S
    d.ellipse([m, m, w - m, h - m], fill=(*G.TAB, 255) if on else (24, 21, 22, 215), outline=(236, 228, 214, 255), width=2 * S)
    d.text((w / 2, h / 2 - S), "?", font=font(27 * S, "bold"), fill=(255, 246, 232, 255), anchor="mm")
    return im.resize((x1 - x0, y1 - y0), Image.LANCZOS)


LABELS = [  # words, and where: a piece and a place on its face
    ("SNARE", "snare", 0, 0), ("RIMSHOT", "snare", 0, 0.98), ("SIDE STICK", "snare", 0, -0.99),
    ("KICK", "kick", 0, -0.22), ("HIGH TOM", "tomhi", 0, 0), ("MID TOM", "tommid", 0, 0), ("FLOOR TOM", "tomlow", 0, 0),
    ("OPEN", "hat", 0, 0.76), ("HALF", "hat", 0, 0.34), ("CLOSED", "hat", 0, -0.42), ("PEDAL", "pedal", 0, -0.2),
    ("CRASH", "crashl", 0, -0.45), ("CRASH", "crashr", 0, -0.45), ("CHINA", "china", 0, -0.55), ("BELL", "ride", 0, 0.02), ("RIDE", "ride", 0, -0.62),
]


def zones():
    """what each spot plays: the lines are the ones the engine asks (src/Drumz.cpp touched())"""
    im = Image.new("RGBA", (stage.W * S, stage.H * S), (10, 8, 10, 96))
    d = ImageDraw.Draw(im)

    def ring(name, r, a0=0.0, a1=2 * math.pi):
        d.line([(x * S, y * S) for x, y in stage.outline(name, r, 120, a0, a1)], fill=(255, 236, 196, 255), width=int(2.6 * S), joint="curve")

    def across(name, v):
        e = math.sqrt(1 - v * v)
        a, b = stage.project(stage.on_face(name, -e, v)), stage.project(stage.on_face(name, e, v))
        d.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=(255, 236, 196, 255), width=int(2.6 * S))

    for n in stage.ORDER:
        if n not in ("kick", "pedal"):
            ring(n, 1.0)
    ring("snare", 0.80)
    for u in (-1, 1):
        a, b = stage.project(stage.on_face("snare", 0.80 * u, 0)), stage.project(stage.on_face("snare", u, 0))
        d.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=(255, 236, 196, 255), width=int(2.6 * S))
    ring("ride", 0.28)
    across("hat", 0.12)
    across("hat", 0.58)
    f = font(21 * S, "bold")
    for s, n, u, v in LABELS:
        x, y = stage.project(stage.on_face(n, u, v))
        w = f.getlength(s)
        d.rounded_rectangle([x * S - w / 2 - 7 * S, (y - 12) * S, x * S + w / 2 + 7 * S, (y + 13) * S], 5 * S, fill=(20, 16, 18, 225))
        d.text((x * S, y * S), s, font=f, fill=(255, 246, 228, 255), anchor="mm")
    return im.resize((stage.W, stage.H), Image.LANCZOS)


def tile_art(w=1080, h=440):
    """Background for the Sounds mode tile: the red kit, from the stool."""
    kit = Image.open(HERE / "chassis/kit.png").crop((0, stage.H, stage.W, 2 * stage.H))
    im = np.asarray(kit.crop((60, 110, 1060, 110 + int(1000 * h / w))).resize((w, h), Image.LANCZOS), np.float32)
    dark = np.clip(1.25 - im.max(axis=2, keepdims=True) / 150.0, 0, 1)      # the floor and the shadows glow in the shells' red
    return Image.fromarray(np.clip(im + dark * np.array([98, 6, 10], np.float32), 0, 255).astype(np.uint8))
