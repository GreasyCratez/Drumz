"""panel_paint.py - the print on Drumz's pearl panel, one picture per page (3 x screen pixels).

    python tools/panel_paint.py          writes tools/chassis/print_<page>.png

Charcoal ink on white pearl: the Greasy.wtf mark (gc_mark.stamp, never the name in a font), the DRUMZ wordmark, a rule under them; a
groove with a red title tab round every Q-Link column; a ring of scale marks round every knob. PLAY has only its one column of knobs
(its mark is on the kick drum's head). Original lettering; no maker's marks but our own.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gc_mark  # noqa: E402
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

S = 3
OUT = G.CHASSIS


def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf", "italic": "Barlow-BlackItalic.ttf"}[kind]
    return ImageFont.truetype(os.path.join(HERE, "fonts", name), int(round(size * S)))


def width(s, size, track=0.0, kind="semi"):
    f = font(size, kind)
    return sum(f.getlength(c) for c in s) / S + track * (len(s) - 1) if track else f.getlength(s) / S


def text(d, x, y, s, size, fill=G.INK, anchor="lm", track=0.0, kind="semi"):
    """Text at screen pixel x, y. Returns its width in screen pixels."""
    f = font(size, kind)
    if not track:
        d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)
        return f.getlength(s) / S
    w = width(s, size, track, kind)
    cx = x - w / 2.0 if anchor[0] == "m" else x - w if anchor[0] == "r" else x
    for c in s:
        d.text((cx * S, y * S), c, font=f, fill=fill, anchor="l" + anchor[1])
        cx += f.getlength(c) / S + track
    return w


def wrap(s, size, room, track, kind):
    lines, line = [], ""
    for word in s.split():
        t = (line + " " + word).strip()
        if line and width(t, size, track, kind) > room:
            lines.append(line)
            line = word
        else:
            line = t
    return lines + [line]


def frame(d, box, title, tint=G.TAB, ink=G.TAB_TEXT):
    """A thin rounded frame; its title sits in a dark tab at the top left, pale letters."""
    x0, y0, x1, y1 = box
    lit = tuple(int(c + (255 - c) * 0.55) for c in G.PEARL)                    # the groove: its lower lip catches the light
    d.rounded_rectangle([(x0 + 1.3) * S, (y0 + 1.3) * S, (x1 + 1.3) * S, (y1 + 1.3) * S], radius=9 * S, outline=lit, width=int(1.4 * S))
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=9 * S, outline=G.SOFT, width=int(1.4 * S))
    w = width(title, 19, 1.8)
    assert x0 + w + 30 < x1, "tab too wide: " + title
    d.rounded_rectangle([x0 * S, y0 * S, (x0 + w + 30) * S, (y0 + G.TAB_H) * S], radius=9 * S, fill=tint)
    d.rectangle([x0 * S, (y0 + 12) * S, (x0 + 12) * S, (y0 + G.TAB_H) * S], fill=tint)          # square where it meets the frame
    d.rectangle([(x0 + w + 18) * S, y0 * S, (x0 + w + 30) * S, (y0 + 12) * S], fill=tint)
    text(d, x0 + 15, y0 + G.TAB_H / 2.0 - 0.5, title, 19, ink, "lm", 1.8)


def scale(d, x, y, bipolar, steps=0):
    """Scale marks round a knob: eleven (the ends and the middle longer), or one per choice of a short list. A knob
    that goes both ways has its zero in red."""
    r = G.KNOB[0] * G.PPU
    n = steps if 2 <= steps <= 12 else 11
    for i in range(n):
        a = math.radians(-G.SWEEP / 2.0 + G.SWEEP * i / (n - 1))
        major = i in (0, n - 1) or (n % 2 == 1 and i == n // 2) or 2 <= steps <= 12
        centre = bipolar and n % 2 == 1 and i == n // 2
        p = [(x + q * math.sin(a), y - q * math.cos(a)) for q in (r + 5, r + (13.5 if centre else 12 if major else 9.5))]
        d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], fill=G.ACCENT if centre else G.INK if major else G.SOFT,
               width=int((3.4 if centre else 2.2 if major else 1.5) * S))


def enamel():
    """White marine pearl: folds of nacre, light and grey, the way the celluloid runs; quiet enough to read on."""
    rng = np.random.default_rng(12)
    h, w = G.H, G.W

    def cloud(cx, cy):
        q = Image.fromarray((rng.random((cy, cx)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        return np.asarray(q, np.float32) / 255 - 0.5

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wx = 46 * cloud(13, 8) + 20 * cloud(34, 18)
    wy = 46 * cloud(13, 8) + 20 * cloud(34, 18)
    fold = np.sin((xx + 3.2 * wx) / 15.0 + (yy + 3.2 * wy) / 24.0 + 7 * cloud(9, 5))
    fine = np.sin((xx * 0.7 - yy + 5.0 * wy) / 7.0 + 9 * cloud(20, 11))
    v = 6.5 * np.sign(fold) * np.abs(fold) ** 0.7 + 3.0 * fine * (0.5 + cloud(16, 9)) + 9 * cloud(22, 12)
    im = np.array(G.PEARL, np.float32)[None, None] + v[..., None] * np.array([1.0, 0.99, 0.94], np.float32)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).resize((w * S, h * S), Image.BICUBIC)


def header(im, d, page):
    y = G.HEADER_Y - 1
    gc_mark.stamp(im, 60 * S, int((y - 92 / gc_mark.ASPECT / 2) * S), 92 * S, G.INK)
    x = 172 + text(d, 172, y - 0.5, "DRUMZ", 33, G.INK, "lm", 6.5, "italic") + 20
    d.line([x * S, (y - 14) * S, x * S, (y + 14) * S], fill=G.RULE, width=int(1.4 * S))
    end = x + 18 + text(d, x + 18, y + 0.5, G.SUBTITLE[page], 23, G.SOFT, "lm", 0.4, "medium")
    right = G.W - 60
    w = text(d, right, y, page, 23, G.INK, "rm", 3.2)
    assert end < right - w - 30, "header text collides on " + page
    d.line([44 * S, G.RULE_Y * S, (G.W - 44) * S, G.RULE_Y * S], fill=G.RULE, width=int(1.2 * S))


def paint(page, ground):
    im = ground.copy()
    d = ImageDraw.Draw(im)
    if page != "PLAY":
        header(im, d, page)
        for caption, box, _ in G.columns(page):
            frame(d, box, caption)
    for i, cell, name in G.cells(page):
        p = G.parts(cell)
        par = panel.params[i]
        steps = len(par[7]) if par[6] == "choice" else par[4] - par[3] + 1 if par[6] == "int" else 0      # one mark per choice or whole step
        scale(d, p["knob"][0], p["knob"][1], par[3] == -par[4], steps)
        w = text(d, p["name"][0], p["name"][1], name, 22, G.INK, "mm" if p["centre"] else "lm", 0.9)
        assert w <= (cell[2] - cell[0] - 8 if p["centre"] else cell[2] - 1 - p["name"][0]), "name too wide: " + name
    if page == "PADS":
        for n, (box, _) in enumerate(G.tiles()):
            x0, y0, x1, y1 = box
            d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=9 * S, outline=G.SOFT, width=int(1.6 * S))
            name = panel.ART_NAMES[n].upper() if n < 17 else "RESET ALL"
            assert text(d, (x0 + x1) / 2, y0 + 46, name, 28, G.INK if n < 17 else G.TAB, "mm", 0.8) < x1 - x0 - 10
            if n == 17:
                text(d, (x0 + x1) / 2, y0 + 126, "back to stock", 24, G.SOFT, "mm", 0.4, "medium")
    for box, title, x, y, room, paragraphs in G.notes(page):
        frame(d, box, title, G.TAB)
        for n, para in enumerate(paragraphs):
            y += G.NOTE_GAP if n else 0
            for line in wrap(para, G.NOTE_SIZE, room, 0.2, "medium"):
                text(d, x, y, line, G.NOTE_SIZE, G.SOFT, "lm", 0.2, "medium")
                y += G.NOTE_PITCH
        assert y - G.NOTE_PITCH + 12 < G.COL_BOT - 8, "notes too long on " + page
    im.save(os.path.join(OUT, G.plate(page, "print")))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    ground = enamel()
    for page in G.PAGES:
        paint(page, ground)
    print("print: %d pages" % len(G.PAGES))
