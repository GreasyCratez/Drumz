"""panel_geom.py - where everything sits on Drumz's six pages, in final screen pixels (1280 x 628).

The print painter (panel_paint.py), the Blender bakes (render_plates.py) and the skin (make_skin.py) all read this one file, so the
art, the hardware and the touch areas cannot drift apart. The kit of PLAY has its own description, stage.py.

The bake's camera is orthographic and tilted TILT degrees, so a rectangle on the panel stays a rectangle on the screen
and a point of the panel's top lands exactly where it is written here. Only things that stand up shift upwards, by
height * sin(TILT) * PPU pixels.

The instrument: white pearl drum wrap with charcoal print, cheeks of red sparkle shell with a chrome hoop and its lugs, black knobs
with chrome collars, dark glass read-outs. PLAY is the kit from the drummer's stool with one narrow column of knobs.
"""
import math
import os

import panel

W, H = 1280, 628
PPU = 100.0
TILT = 15.0
CT = math.cos(math.radians(TILT))
PANEL_Z = 0.42
CHEEK = 36
KNOB = (0.33, 0.37)
CAP = 0.56
SWEEP = 270.0

HEADER_Y = 32
RULE_Y = 57
COL_TOP, COL_BOT = 64, 620
TAB_H = 26
ROW0, PITCH, CELL_H = 98, 129, 124
WIN_H = 42

# ---- the colours every tool shares (RGB) -----------------------------------------------------------------------------
PEARL = (224, 219, 208)           # the wrap, on average
INK = (30, 27, 30)                # charcoal print
SOFT = (70, 64, 66)               # notes, the page's description
RULE = (138, 132, 126)            # thin lines
TAB = (150, 24, 30)               # a column's title tab: the red of the cheeks
TAB_TEXT = (255, 246, 232)
ACCENT = (190, 28, 34)            # the focus outline; the zero of a knob that goes both ways
WARM = (252, 240, 218)            # live text on dark glass

KIT_W = 1100                      # PLAY: the kit's picture, then the knobs
PLAY_Y, PLAY_PITCH, PLAY_H = 10, 153, 149


def columns_x(page):
    """(x of the first column, column width, gap)."""
    return (1103, 142, 0) if page == "PLAY" else (44, 292, 8)


def cell_rect(page, c, r):
    x0, w, gap = columns_x(page)
    if page == "PLAY":
        return (x0, PLAY_Y + PLAY_PITCH * r, x0 + w, PLAY_Y + PLAY_PITCH * r + PLAY_H)
    x = x0 + (w + gap) * c
    return (x + 5, ROW0 + PITCH * r, x + w - 5, ROW0 + PITCH * r + CELL_H)


def parts(cell):
    """Where a cell's parts are: knob centre on the panel, the name's anchor (left-middle, or the middle in PLAY's narrow
    column), the read-out's glass."""
    x0, y0, x1, y1 = cell
    if x1 - x0 < 200:
        m = (x0 + x1) // 2
        return dict(knob=(m, y0 + 69), name=(m, y0 + 10), window=(x0 + 9, y0 + 111, x1 - 9, y0 + 111 + 35), centre=True)
    return dict(knob=(x0 + 50, y0 + 66), name=(x0 + 101, y0 + 36), window=(x0 + 93, y0 + 56, x1 - 6, y0 + 56 + WIN_H), centre=False)


HELP = (14, 14, 64, 64)           # the ? button on the kit


# ---- what is on each page -------------------------------------------------------------------------------------------
PAGES = [t[0] for t in panel.TABS]
SUBTITLE = {
    "PLAY": "",
    "DRUMS": "level, tune, damp and place",
    "TOMS": "toms, crashes and ride",
    "MICS": "where the microphones stand",
    "TONE": "punch, colour and tape",
    "FEEL": "how it answers your hands",
    "BUILD": "your own kit, and a drummer who comes late",
    "PADS": "tap a drum, then hit the pad you want for it",
}
NOTES = {
    "MICS": [(3, "THE PADS", ["Bottom row: kick, side stick, snare, soft snare.",
                              "Then rimshot, floor tom and closed hat.",
                              "Then hat pedal, mid tom and open hat.",
                              "Top row: high tom, left crash, ride."])],
    "FEEL": [(3, "HANDS", ["Tap ? on PLAY to see what each spot plays.",
                           "Hold a crash pad down hard to stop it ringing.",
                           "Brushes: stir on the snare with one finger."])],
}
NOTE_SIZE, NOTE_PITCH, NOTE_GAP = 23, 30, 17

PREFIX = ("Kick ", "Snare ", "Hat ", "High Tom ", "Mid Tom ", "Floor Tom ", "Crash ", "Ride ", "Reverb ")
NAMES = {"tune": "TUNE", "ckick": "CRASH + KICK", "close": "CLOSE", "rlen": "ROOM LENGTH", "click": "KICK CLICK", "weight": "KICK WEIGHT",
         "crack": "SNARE CRACK", "body": "SNARE BODY", "grab": "PRESS MUTE", "hopen": "PEDAL", "hchoke": "CHOKE", "rev": "AMOUNT",
         "tedge": "EDGE SOFTER", "view": "HEARD FROM",
         "fromkick": "KICK", "fromsnare": "SNARE", "fromrim": "RIM + STICK", "fromtoms": "TOMS", "fromhat": "HI-HAT", "fromcrash": "CRASHES",
         "fromride": "RIDE", "fromchina": "CHINA", "latek": "KICK", "lates": "SNARE", "lateh": "HI-HAT", "latet": "TOMS", "latex": "CRASHES",
         "later": "RIDE", "drunk": "DRUNK", "sway": "SWAY"}
OWN = {"Tape": "AMOUNT", "Punch": "PUNCH"}


def short(i, caption=""):
    pid, name = panel.params[i][:2]
    if name.upper() == caption and name in OWN:
        return OWN[name]
    if pid in NAMES:
        return NAMES[pid]
    for pre in PREFIX:
        if name.startswith(pre) and len(name) > len(pre):
            name = name[len(pre):]
            break
    return name.upper()


def columns(page):
    """[(caption, frame rectangle, [(parameter index, cell rectangle)])] for a page's Q-Link columns."""
    x0, w, gap = columns_x(page)
    out = []
    for c, (caption, ids) in enumerate([] if page == "PADS" else panel.pages[page]):      # PADS: tiles(), no knobs
        x = x0 + (w + gap) * c
        out.append((caption, (x, COL_TOP, x + w, COL_BOT), [(i, cell_rect(page, c, r)) for r, i in enumerate(ids)]))
    return out


def tiles():
    """PADS: six across, three down; a tile a sound and the last one Reset All. [(tile rectangle, glass rectangle)]"""
    out = []
    for n in range(18):
        x, y = 44 + 199 * (n % 6), 72 + 182 * (n // 6)
        out.append(((x, y, x + 193, y + 176), (x + 12, y + 92, x + 181, y + 160)))
    return out


def cells(page):
    return [(i, q, short(i, caption)) for caption, _, col in columns(page) for i, q in col]


def notes(page):
    x0, w, gap = columns_x(page)
    out = []
    for c, title, paragraphs in NOTES.get(page, []):
        assert c >= len(panel.pages[page]), "notes go in a spare column"
        x = x0 + (w + gap) * c
        out.append(((x, COL_TOP, x + w, COL_BOT), title, x + 18, COL_TOP + 62, w - 34, paragraphs))
    return out


def plate(page, kind="plate"):
    return "%s_%s.png" % (kind, page.lower().replace("-", ""))


CHASSIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chassis")
