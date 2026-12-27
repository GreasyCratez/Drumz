"""Drumz's skin: the live parts on top of the rendered kit and panel.

    python tools/make_skin.py build/params.json skins --preview docs/skin-preview

The pages are 3D renders baked once with Blender (tools/render_kit.py + cut_kit.py, tools/render_plates.py -> tools/chassis/, checked
in). This script needs only Pillow + NumPy and writes skins/ (TUI.json, Q-Links.json, PNGs):

  knobs      the plate holds the knob; one film strip holds its engraved pointer (copied from the handbook's
             shared/knob_indent_line.py into tools/)
  read-outs  the plate holds the dark glass; the live value is a warm white Label on it
  the kit    PLAY: one film strip of the four kits, its frame chosen by the Kit parameter; over it a strip for every drum that can come
             from another kit, its frame chosen by that drum's From parameter; over those a strip a piece with its struck
             pictures, driven by a lamp the engine sets
  fingers    one XYPad a piece (tools/tiles.py). X and Y go back to 0 when the finger lifts (ResetOnGestureEnd)
  ?          a switch that lives in the skin only (a Local handle): shows what each spot plays

Five function keys, every page in vertical Q-Link columns (top knob = top control).
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path
from PIL import Image, ImageDraw

here = Path(__file__).resolve().parent
sdk = Path(os.getenv("MPC_SDK", here.parents[2]))
sys.path.insert(0, str(sdk / "tools"))
from gen_ui import (  # noqa: E402
    Obj, obj, entry, component_definition as comp, action,
    knob_filmstrip_data, overlay_component, knob_overlay_data, dump_json, button_data, hit_button, HIT_IMAGE,
)
import art, gc_mark, panel, stage, tiles  # noqa: E402,F401  # gc_mark prints the Greasy.wtf mark via panel_paint.py
import panel_geom as G  # noqa: E402
from knob_indent_line import indent_line_strip  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("params", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--preview", type=Path, required=True)
args = ap.parse_args()
for path in (args.out, args.preview):
    path.mkdir(parents=True, exist_ok=True)

P = json.loads(args.params.read_text(encoding="utf-8"))["params"][:len(panel.params)]
assert len(P) == len(panel.params) and all(p["name"] == q[1] for p, q in zip(P, panel.params)), \
    "tools/panel.py and %s disagree" % args.params

ID = panel.ID
CHASSIS = here / "chassis"
PTR = json.loads((CHASSIS / "pointer.json").read_text(encoding="utf-8"))

WARM = G.WARM
FOCUS = G.ACCENT
KNOB_BOX = 72                     # the pointer strip's frame: the whole knob is the drag area
POINTER_FRAMES = 101
VALUE_SIZE = 27
NAME_SIZE = 27

# ---- what the previews show in the places the engine fills in while it plays: nothing struck, as it opens ---------------
SHOW = {}


def handle(i): return "Parameter %d" % i
def rect(*v): return " ".join(str(int(round(x))) for x in v)
def argb(c): return "ff%02x%02x%02x" % tuple(c[:3])
def norm(i): return SHOW.get(i, P[i]["default"])


assets = {}
defs = {"knob overlay": overlay_component("KnobOverlay", knob_overlay_data(False), "ff1c1512")}
tabs, links, touch = [], [], []
ACTS = [
    action("Mouse Down", "Q-Link", "Data", ""),
    action("Double Click", "Show Overlay", "Data", "knob overlay"),
    action("Enter Pressed", "Show Overlay", "Data", "knob overlay"),
]


def asset(name, make):
    if name not in assets:
        assets[name] = make()
    return name


def frame_of(name, frames, v):
    im = assets[name]
    h = im.height // frames
    f = min(frames - 1, max(0, int(round(v * (frames - 1)))))
    return im.crop((0, f * h, im.width, (f + 1) * h))


def shown(i):
    """Preview only: what the MPC's value label shows. That is the engine's value text alone; the MPC does not add
    the parameter's unit field (SDK docs/host-contract.md), so a unit has to be in the text itself."""
    return P[i]["display"]


def value_label(col, size, just="left"):
    return obj(
        ("version", 1),
        ("textStyle", obj(
            ("version", 1),
            ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(size)))),
            ("colour", argb(col)),
            ("justification", just + " verticallyCentred"),
            ("case", "Original"),
        )),
        ("type", "Value"),
        ("handleName", "Data"),
    )


def focus(w, h, col):
    return entry(
        "focus", "Focus",
        obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", argb(col)),
            ("backgroundInset", 1.0), ("outlineThickness", 2.0)),
        rect(0, 0, w, h), "No", "Show", "WhenFocussed",
    )


def film(file, frames):
    return Obj([("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", file), ("numFrames", frames), ("handleName", "Data")])


def pointer_strip(paint=(250, 244, 230)):
    """The cap's cream line, turning in the plate's own tilt. One strip serves every knob: the camera is orthographic."""
    c = KNOB_BOX / 2.0
    return indent_line_strip(
        KNOB_BOX, POINTER_FRAMES, (c, c + PTR["dy"]), (PTR["rx"], 0), (0, -PTR["ry"]),
        sweep=G.SWEEP, rho=(0.16, 0.95), width=0.19, depth=1.0, paint=paint,
    )


def live_text(x, y, w, h, s, size, col, centre=False):
    """Preview only: roughly what the MPC's own value label will show."""
    f = art.font(int(round(size * 0.72)), "bold")
    ImageDraw.Draw(fg).text((x - 3 + w / 2.0 if centre else x, y + h / 2.0), s, font=f, fill=col, anchor="mm" if centre else "lm")


def cell(i, q):
    """One knob with its live value: the whole cell selects its Q-Link column, the knob's own box turns it."""
    x0, y0, x1, y1 = q
    w, h = x1 - x0, y1 - y0
    p = G.parts(q)
    kx, ky = p["knob"]
    wx0, wy0, wx1, wy1 = p["window"]
    file = asset("pointer.png", pointer_strip)
    text_w = wx1 - wx0 - 12
    just = "horizontallyCentred" if p["centre"] else "left"
    key = "cell %d %d" % (w, text_w)
    if key not in defs:
        defs[key] = comp(
            ACTS,
            [
                focus(w, h, FOCUS),
                entry("knob", "Knob", knob_filmstrip_data(file, POINTER_FRAMES),
                      rect(kx - x0 - KNOB_BOX / 2, ky - y0 - KNOB_BOX / 2, KNOB_BOX, KNOB_BOX), "No", "Show", "Always"),
                entry("value", "Label", value_label(WARM, VALUE_SIZE, just), rect(wx0 - x0 + (wx1 - wx0 - text_w) / 2 + (0 if p["centre"] else 3), wy0 - y0, text_w, wy1 - wy0), "No", "Show", "Always"),
            ],
            "00000000",
        )
    kids.append(entry(P[i]["name"], key, obj(("version", 1), ("handleName", "Data")),
                      rect(x0, y0, w, h), "Yes", "Hide", "Always", remap=[("Data", handle(i))]))
    touch.append((len(tabs), P[i]["name"], x0, y0, w, h))
    s = shown(i)
    assert art.font(int(round(VALUE_SIZE * 0.72)), "bold").getlength(s) <= text_w, "value too wide: %s" % s
    live_text(wx0 + 9, wy0, text_w, wy1 - wy0, s, VALUE_SIZE, WARM, p["centre"])
    fg.alpha_composite(frame_of(file, POINTER_FRAMES, norm(i)), (int(kx - KNOB_BOX / 2), int(ky - KNOB_BOX / 2)))


def the_kit():
    n = len(panel.KITS)
    whole = rect(0, 0, stage.W, stage.H)
    asset("kit.png", lambda: Image.open(CHASSIS / "kit.png").convert("RGB"))
    kids.append(entry("the kit", "Image", film("kit.png", n), whole, "No", "Show", "Always", remap=[("Data", handle(ID["kit"]))]))
    fg.paste(frame_of("kit.png", n, norm(ID["kit"])), (0, 0))
    # a drum from another kit wears that kit's finish: nothing at As Kit, else the drum itself over the picture
    where = json.loads((CHASSIS / "swaps.json").read_text(encoding="utf-8"))
    for part, _, _, pieces in panel.PARTS:
        for name in pieces:
            x, y, w, h = where[name]
            file, source = asset("swap_%s.png" % name, lambda: Image.open(CHASSIS / ("swap_%s.png" % name)).convert("RGBA")), ID["from" + part]
            assert assets[file].size == (w, h * len(panel.FROM))
            kids.append(entry("swapped " + name, "Image", film(file, len(panel.FROM)), rect(x, y, w, h), "No", "Hide", "Always", remap=[("Data", handle(source))]))
            fg.alpha_composite(frame_of(file, len(panel.FROM), norm(source)), (x, y))
    where = json.loads((CHASSIS / "hits.json").read_text(encoding="utf-8"))
    for name in reversed(stage.FRONT):                               # the lower ones first
        x, y, w, h = where[name]
        file, lamp = asset("hit_%s.png" % name, lambda: Image.open(CHASSIS / ("hit_%s.png" % name)).convert("RGBA")), ID["l" + name]
        assert assets[file].size == (w, h * panel.LAMPS)
        kids.append(entry("hit " + name, "Image", film(file, panel.LAMPS), rect(x, y, w, h), "No", "Hide", "Always", remap=[("Data", handle(lamp))]))
        fg.alpha_composite(frame_of(file, panel.LAMPS, norm(lamp)), (x, y))
    local = "Local/2/zones"
    asset("zones.png", art.zones)
    kids.append(entry("what each spot plays", "Image", obj(("version", 2), ("imageType", "Regular"), ("colour", "0"), ("image", "zones.png")), whole,
                      "No", "Hide", "Always", invalidating=["IndexedEnabling/1/2/" + local]))
    puck = asset("mark.png", art.mark)
    for name in stage.ORDER:
        x, y, w, h = tiles.TILES[name]
        up = "ResetOnGestureEnd/"
        kids.append(entry("play " + name, "XYPad", obj(("version", 1), ("xPositionHandle", up + handle(ID["x" + name])),
                                                       ("yPositionHandle", up + handle(ID["y" + name])), ("image", puck)),
                          rect(x, y, w, h), "No", "Show", "Always"))
        touch.append((len(tabs), "play " + name, x, y, w, h))
    x0, y0, x1, y1 = G.HELP
    asset("help_on.png", lambda: art.help_button(True))
    asset("help_off.png", lambda: art.help_button(False))
    kids.append(entry("what plays what", "Button", obj(("version", 2), ("onImage", "help_on.png"), ("offImage", "help_off.png"), ("buttonId", 1),
                                                       ("numButtonsInGroup", 1), ("handleName", local), ("gestureBehaviour", "Instant")),
                      rect(x0, y0, x1 - x0, y1 - y0), "No", "Show", "Always"))
    fg.alpha_composite(assets["help_off.png"], (x0, y0))


# ---- page plumbing -------------------------------------------------------------------------------------------
def begin(name):
    global bg, fg, kids
    bg = Image.open(CHASSIS / G.plate(name)).convert("RGBA")
    assert bg.size == (G.W, G.H)
    fg = Image.new("RGBA", bg.size)
    kids = []


def qmap(groups):
    q = {13 + c - 4 * r: v for c, col in enumerate(groups) for r, v in enumerate(col)}
    return Obj(("Q-Link %d" % n, q.get(n, -1)) for n in range(1, 17))


def finish(name, groups, boxes):
    num = len(tabs)
    _, key, sub = panel.TABS[num]
    assert panel.TABS[num][0] == name
    file = "page_%d.png" % num
    assets[file] = bg.convert("RGB")
    tabs.append(obj(
        ("version", 1),
        ("tabName", name),
        ("fnKeyIndex", key),
        ("fnKeySubIndex", sub),
        ("componentDefinition", comp([], kids, argb(G.PEARL), bg_image=file)),
        ("qlinkBoundsData", boxes),
    ))
    links.append(obj(("Tab", key + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"), ("Q-Links", qmap(groups))))
    im = bg.copy()
    im.alpha_composite(fg)
    im.convert("RGB").save(args.preview / ("%d-%s.png" % (num + 1, name)))
    d = ImageDraw.Draw(im)
    for b in boxes:
        x, y, w, h = map(int, b.split())
        d.rounded_rectangle((x, y, x + w, y + h), 6, outline=(220, 60, 30), width=2)
    im.convert("RGB").save(args.preview / ("%d-%s (Q-Link frames).png" % (num + 1, name)))


def lit_tile():
    """The tile that waits for its pad: a red frame and a red wash."""
    (x0, y0, x1, y1), _ = G.tiles()[0]
    im = Image.new("RGBA", (x1 - x0, y1 - y0))
    ImageDraw.Draw(im).rounded_rectangle((1, 1, x1 - x0 - 2, y1 - y0 - 2), 10, fill=G.ACCENT + (60,), outline=G.ACCENT + (255,), width=6)
    return im


def the_pads():
    asset(HIT_IMAGE, lambda: Image.new("RGBA", (8, 8)))
    asset("tile_on.png", lit_tile)
    learn = ID["learn"]
    count = len(panel.params[learn][7])
    for n, (box, glass) in enumerate(G.tiles()):
        x0, y0, x1, y1 = box
        name = panel.params[ID["pad%d" % n]][1] if n < 17 else "Reset All"
        remap = [("Data", handle(learn))]
        kids.append(entry("lit " + name, "Button", button_data("tile_on.png", HIT_IMAGE, n + 1, count), rect(x0, y0, x1 - x0, y1 - y0),
                          "No", "Show", "Always", remap))
        if n < 17:
            i = ID["pad%d" % n]
            gx0, gy0, gx1, gy1 = glass
            kids.append(entry(name, "Label", value_label(WARM, 34, "horizontallyCentred"), rect(gx0 + 4, gy0, gx1 - gx0 - 8, gy1 - gy0),
                              "No", "Show", "Always", remap=[("Data", handle(i))]))
            note = panel.FIRST_NOTE[n] - 36
            live_text(gx0, gy0, gx1 - gx0, gy1 - gy0, "%s%02d" % ("AB"[note // 16], note % 16 + 1), 34, WARM, True)
        kids.append(hit_button("tap " + name, n + 1, count, rect(x0, y0, x1 - x0, y1 - y0), remap))
        touch.append((len(tabs), name, x0, y0, x1 - x0, y1 - y0))


def build_page(name):
    begin(name)
    if name == "PADS":
        the_pads()
    if name == "PLAY":
        the_kit()
    groups, boxes = [], []
    for caption, (fx0, fy0, fx1, fy1), col in G.columns(name):
        for i, q in col:
            cell(i, q)
        groups.append([i for i, _ in col])
        top, end = col[0][1][1], col[-1][1][3]
        boxes.append(rect(fx0 - 1, top - 3, fx1 - fx0 + 2, end - top + 6) if name == "PLAY" else rect(fx0 + 3, top - 3, fx1 - fx0 - 6, end - top + 6))
    finish(name, groups, boxes)


for name in G.PAGES:
    build_page(name)

# one more picture of PLAY: with the ? switched on, and three pieces struck, so the live parts can be judged
im = Image.new("RGBA", (G.W, G.H))
im.paste(Image.open(args.preview / "1-PLAY.png"))
im.alpha_composite(assets["zones.png"], (0, 0))
im.alpha_composite(assets["help_on.png"], G.HELP[:2])
im.convert("RGB").save(args.preview / "1-PLAY (zones).png")
# and one with a mixed kit
SHOW.update({ID["from" + p]: k / 4.0 for p, k in (("kick", 2), ("snare", 3), ("toms", 4), ("hat", 4), ("crash", 2), ("ride", 3), ("china", 4))})
keep = (bg, fg, kids, touch, tabs)
bg, fg, kids, touch, tabs = Image.open(CHASSIS / G.plate("PLAY")).convert("RGBA"), Image.new("RGBA", (G.W, G.H)), [], [], []
the_kit()
bg.alpha_composite(fg)
bg.convert("RGB").save(args.preview / "1-PLAY (mixed kit).png")
bg, fg, kids, touch, tabs = keep
SHOW.clear()
art.tile_art().save(args.params.parent / "tile_art.png")

# The 16 knobs in the MPC's Program mode: PLAY's column as it stands, then levels, microphones and punch.
PROGRAM_MODE = [["kit", "tune", "damp", "room"], ["levk", "levs", "levh", "levx"], ["close", "over", "rlen", "rev"], ["punch", "squash", "drive", "volume"]]

# ---- checks ---------------------------------------------------------------------------------------------------
for a in range(len(touch)):
    for b in range(a + 1, len(touch)):
        ta, na, ax, ay, aw, ah = touch[a]
        tb, nb, bx, by, bw, bh = touch[b]
        if ta == tb and ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
            sys.exit("touch areas overlap on page %d: %s / %s" % (ta + 1, na, nb))
placed = {n for _, n, *_ in touch}
assert all("play " + n in placed for n in stage.ORDER)
missing = [p[1] for p in panel.params[:panel.SOUND] + panel.params[panel.MORE:] if p[1] not in placed and p[0] != "learn"]
assert not missing, "not on any page: %s" % missing
assert len(tabs) == len(panel.TABS)

total = 0
for name, im in assets.items():
    im.save(args.out / name, optimize=True)
    if not name.startswith("page_"):
        total += im.width * im.height * 4
        print("  %-16s %4d x %-6d %5.2f MB" % (name, im.width, im.height, im.width * im.height * 4 / 1e6))
print("skin: %d images, film strips and pictures unpack to %.1f MB (pages %.1f MB)" %
      (len(assets), total / 1e6, len(tabs) * G.W * G.H * 4 / 1e6))

strings = [obj(("key", handle(p["index"])), ("value", p["choices"]))
           for p in P if p["choices"] and panel.params[p["index"]][6] == "choice"]
info = obj(("version", 1), ("type", "CompleteDescription"))
tui = obj(
    ("version", 1),
    ("componentDefinitions", obj(
        ("version", 2),
        ("importFiles", []),
        ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs.items()]),
    )),
    ("replacementStrings", strings),
    ("info", info),
    ("tabs", tabs),
)
q = obj(
    ("version", 4),
    ("info", info),
    ("Screen Mode Q-Links", obj(("version", 4), ("map", links))),
    ("Program Mode Q-Links", qmap([[ID[k] for k in col] for col in PROGRAM_MODE])),
)
for fn, data in (("TUI", obj(("pageData", tui))), ("Q-Links", q)):
    (args.out / (fn + ".json")).write_text(dump_json(data) + "\n", encoding="utf-8")
