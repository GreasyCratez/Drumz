"""One ordered contract for Drumz: the parameter list (order and ids are permanent once released), the page and Q-Link
column of each parameter, and src/dz_params.h for the engine. tools/make_skin.py imports it to draw the skin.

    python tools/panel.py        writes src/dz_params.h and refreshes plugin.json
"""
import json, pathlib

VERSION = "0.2.0"
UID = "Drmz"
DESCRIPTION = ("Four real drum kits, recorded hit by hit: a studio kit, a big rock kit, a jazz kit and a kit played with "
               "brushes. The whole kit stands on the screen: tap a drum, its rim, a cymbal or its bell, softer near the edge. "
               "Close, overhead and room microphones each have their own level, and every drum its own tuning and damping. Swap any "
               "drum for the one of another kit, and let the hits come late, from laid back to drunk.")
root = pathlib.Path(__file__).resolve().parents[1]

KITS = ["Studio", "Big Rock", "Jazz", "Brushes"]
ARTS = ["KICK", "SNARE", "RIMSHOT", "STICK", "GHOST", "TOM_HI", "TOM_MID", "TOM_LOW", "HAT_SHUT", "HAT_HALF", "HAT_OPEN", "HAT_FOOT",
        "CRASH_L", "CRASH_R", "RIDE", "BELL", "CHINA"]
# the eight drums of the mixer: id letters, name, title, damping it starts with
GROUPS = [("k", "Kick", "KICK"), ("s", "Snare", "SNARE"), ("h", "Hat", "HI-HAT"), ("a", "High Tom", "HIGH TOM"),
          ("b", "Mid Tom", "MID TOM"), ("c", "Floor Tom", "FLOOR TOM"), ("x", "Crash", "CRASHES"), ("r", "Ride", "RIDE")]
ONOFF = ["Off", "On"]
VIEWS = ["Drummer", "Audience"]
MAPS = ["Standard", "Kit Order"]

pages = {}      # page -> list of columns, each (caption, [parameter indices])
params = []     # (id, name, default, lo, hi, unit, kind, choices, decimals)
slots = []


def page(label):
    global cols
    cols = pages.setdefault(label, [])


def col(caption):
    global slots
    slots = []
    cols.append((caption, slots))


def add(id, name, val, lo=0, hi=100, unit="%", kind="float", choices=None, dec=0):
    slots.append(len(params))
    params.append((id, name, val, lo, hi, unit, kind, choices, dec))


def again(*ids):
    """parameters shown in a second place"""
    for id in ids:
        slots.append(("ref", id))


def both(id, name, val=0):
    add(id, name, val, -100, 100, "")


def choice(id, name, opts, index=0):
    add(id, name, index, 0, len(opts) - 1, "", "choice", opts)


# Parameter 0 is the master volume: the MPC nudges parameter 0 on every load. It is drawn on TONE (OUT).
add("volume", "Volume", -4, -40, 6, "dB", dec=1)

page("PLAY")
col("KIT")
choice("kit", "Kit", KITS, 0)
add("tune", "Tune", 0, -12, 12, "st", dec=1)         # every drum and cymbal together
add("damp", "Damp", 0)                               # tape and cloth on everything
add("room", "Room", 35)                              # the recorded room microphones

for _p, _g in (("DRUMS", GROUPS[:4]), ("TOMS", GROUPS[4:])):
    page(_p)
    for _i, _n, _t in _g:
        col(_t)
        add("lev" + _i, _n + " Level", 0, -24, 12, "dB", dec=1)
        add("tun" + _i, _n + " Tune", 0, -12, 12, "st", dec=1)
        add("dam" + _i, _n + " Damp", 0)
        both("pan" + _i, _n + " Pan")

page("MICS")
col("MICS")
add("close", "Close Mics", 80)
add("over", "Overheads", 70)
again("room")
add("rlen", "Room Length", 100)                      # short: the room is cut off after each hit, the loud 1980s way
col("KICK + SNARE")
both("click", "Kick Click")
both("weight", "Kick Weight")
both("crack", "Snare Crack")
both("body", "Snare Body")
col("REVERB")
add("rev", "Reverb", 8)
add("rsize", "Reverb Size", 45)
add("rdamp", "Reverb Damp", 45)
add("rpre", "Pre-Delay", 12, 0, 90, "ms")

page("TONE")
col("PUNCH")
both("punch", "Punch")                               # the front of every hit
both("sustain", "Sustain")                           # what follows it
add("squash", "Squash", 15)                          # a compressor over the whole kit
add("drive", "Drive", 0)
col("TONE")
add("bass", "Bass", 0, -12, 12, "dB", dec=1)
add("mid", "Mid", 0, -12, 12, "dB", dec=1)
add("treble", "Treble", 0, -12, 12, "dB", dec=1)
add("lcut", "Low Cut", 20, 20, 400, "Hz", "log")
col("TAPE")
add("tape", "Tape", 0)
add("wow", "Wow", 25)
add("hiss", "Hiss", 0)
add("hcut", "High Cut", 9000, 900, 18000, "Hz", "log")
col("OUT")
again("volume")
add("width", "Width", 100, 0, 200)

page("FEEL")
col("SCREEN")
add("tlevel", "Touch Level", 82)                     # how hard the finger hits the middle of a drum
add("tedge", "Edge Softer", 60)                      # how much softer it gets towards the edge
choice("ckick", "Crash + Kick", ONOFF, 0)            # a tapped crash brings the kick with it
choice("view", "Heard From", VIEWS, 0)
col("DYNAMICS")
add("dyn", "Dynamics", 90, 0, 150)
both("curve", "Pad Curve")
add("human", "Human", 30)                            # no two hits alike
both("hard", "Hardness")                              # which recordings: soft hits turned up (-) or hard ones turned down (+)
col("HI-HAT")
add("hopen", "Hat Pedal", 0)                         # how far the hat is open when the closed pad is played (also CC 4)
choice("hchoke", "Hat Choke", ONOFF, 1)
choice("grab", "Press To Mute", ONOFF, 1)            # leaning on a cymbal's pad stops it
choice("map", "Pad Order", MAPS, 0)

# Screen parameters, after the sound. Not on a Q-Link, not automatable, no text. A finger sets X and Y of a piece's touch
# pad, the engine sets the lamps (which struck picture shows).
import stage
PIECES = stage.ORDER
LAMPS = 1 + 2 * len(KITS)
page("LIVE")
col("LIVE")
for _s in PIECES:
    add("x" + _s, "X " + _s, 0, 0, 1, "", dec=4)
    add("y" + _s, "Y " + _s, 0, 0, 1, "", dec=4)
for _s in PIECES:
    add("l" + _s, "Lamp " + _s, 0, 0, LAMPS - 1, "", "int")

# Added in 0.2.0, after everything 0.1.0 had: projects hold parameters by number, so nothing above may move or change, and the
# value each of these starts with must sound exactly like 0.1.0.
_more = len(params)
FROM = ["As Kit"] + KITS                             # As Kit: whatever Kit on PLAY says
# the parts that can come from another kit: id, name, the engine's Part, the pieces whose picture changes with it
PARTS = [("kick", "Kick", "KICK", ["kick"]), ("snare", "Snare", "SNARE", ["snare"]), ("rim", "Rim", "RIM", []),
         ("toms", "Toms", "TOMS", ["tomhi", "tommid", "tomlow"]), ("hat", "Hat", "HAT", ["hat"]), ("crash", "Crashes", "CRASH", ["crashl", "crashr"]),
         ("ride", "Ride", "RIDE", ["ride"]), ("china", "China", "CHINA", ["china"])]
page("BUILD")
for _c, _g in (("SWAP DRUMS", PARTS[:4]), ("SWAP CYMBALS", PARTS[4:])):
    col(_c)
    for _i, _n, _, _ in _g:
        choice("from" + _i, _n + " From", FROM, 0)
LANES = [("k", "Kick"), ("s", "Snare"), ("h", "Hat"), ("t", "Toms"), ("x", "Crash"), ("r", "Ride")]
col("LATE")
for _i, _n in LANES[:4]:
    add("late" + _i, _n + " Late", 0, 0, 120, "ms")
col("LATE + DRUNK")
for _i, _n in LANES[4:]:
    add("late" + _i, _n + " Late", 0, 0, 120, "ms")
add("drunk", "Drunk", 0)                             # every hit late by its own chance
add("sway", "Sway", 0)                               # the whole drummer drifts behind the beat and comes back

# Remap (the PADS page), after everything before it. "learn": 0 nothing, 1..17 waiting for a pad for that sound, 18 reset all.
# "pad..": only shows which pad plays a sound; the map itself is in the plugin's state (and pads.dat beside the plugin).
ART_NAMES = ["Kick", "Snare", "Rimshot", "Side Stick", "Soft Snare", "High Tom", "Mid Tom", "Floor Tom", "Hat Closed", "Hat Half",
             "Hat Open", "Hat Pedal", "Left Crash", "Right Crash", "Ride", "Ride Bell", "China"]
FIRST_NOTE = [36, 38, 40, 37, 39, 48, 45, 41, 42, 54, 46, 44, 49, 55, 51, 53, 52]      # where the Standard order has each
NO_PAD = 128
page("PADS")
col("PADS")
choice("learn", "Learn", ["Off"] + ART_NAMES + ["Reset All"], 0)
for _k, _n in enumerate(ART_NAMES):
    add("pad" + str(_k), "Pad " + _n, FIRST_NOTE[_k], 0, NO_PAD, "", "int")

ID = {p[0]: i for i, p in enumerate(params)}
assert len(ID) == len(params) and len({p[1] for p in params}) == len(params)
for _cols in pages.values():
    for _, s in _cols:
        s[:] = [ID[x[1]] if isinstance(x, tuple) else x for x in s]
SOUND = ID["x" + PIECES[0]]
MORE = _more                                         # the first parameter 0.1.0 did not have
assert (SOUND, MORE) == (73, 106)
TABS = [("PLAY", 0, 0), ("DRUMS", 1, 0), ("TOMS", 1, 1), ("MICS", 2, 0), ("TONE", 3, 0), ("FEEL", 4, 0), ("BUILD", 5, 0), ("PADS", 4, 1)]


def generate():
    p = {"name": "Drumz", "manufacturer": "GreasyCratez", "author": "GreasyCratez", "version": VERSION, "sdk-version": "1.2", "format": "vst2",
         "kind": "instrument", "uid": UID, "numInputs": 0, "numOutputs": 2, "category": "Drums",
         "file32": "VST/drumz-arm32.so", "file64": "VST/drumz-arm64.so", "description": DESCRIPTION,
         "url": "https://greasy.wtf/cratez", "license": "MIT"}
    (root / "plugin.json").write_text(json.dumps(p, indent=2) + "\n", newline="\n")
    import tiles
    f = lambda v: ("%.7g" % v) + ("f" if "." in "%.7g" % v or "e" in "%.7g" % v else ".0f")
    rows = []
    for n in PIECES:
        m = stage.matrix(n)
        rows.append("{{%s}, {%s}}" % (", ".join(f(v) for v in m.ravel()), ", ".join(f(v) for v in tiles.TILES[n])))
    src = ["// Written by tools/panel.py: do not edit. The order and the ids are permanent.", "#pragma once",
           '#include "mpc_plugin.h"', "namespace dz {", "enum Param { " + ", ".join("k" + a[0] for a in params) + ", Count };",
           "constexpr int kSound = k%s, kKits = %d, kLamps = %d;" % (params[SOUND][0], len(KITS), LAMPS),
           "constexpr int kMore = k%s;      // what 0.1.0 did not have starts here" % params[MORE][0],
           "enum Part { " + ", ".join("PT_" + p[2] for p in PARTS) + ", PARTS };",
           "enum Lane { " + ", ".join("LN_" + n.upper() for _, n in LANES) + ", LANES };",
           "enum Art { " + ", ".join(ARTS) + ", ARTS };",
           "enum Group { " + ", ".join("G" + g[0].upper() for g in GROUPS) + ", GROUPS };",
           "enum Piece { " + ", ".join("P_" + n.upper() for n in PIECES) + ", PIECES };",
           "// each piece on the screen: the matrix from a pixel of the kit's picture to its face, and its touch pad (x, y, width, height)",
           "struct Face { float m[9]; float pad[4]; };",
           "constexpr Face face[PIECES] = {\n    " + ",\n    ".join(rows) + "};",
           "constexpr int front[PIECES] = {" + ", ".join("P_" + n.upper() for n in stage.FRONT) + "};      // the upper ones first",
           "inline mpc::Param descriptor(int i) {", "    switch (i) {"]
    for i, (id, name, v, lo, hi, u, k, c, dec) in enumerate(params):
        a = '%s,%s,%s,""' % (lo, hi, v)              # the unit is part of the value's text, so no host shows it twice
        if k in ("float", "log"):
            a += ",%d" % dec
        if k == "choice":
            a = "{" + ",".join(json.dumps(t) for t in c) + "}," + str(v)
        src.append('    case %d: return mpc::%sParam("%s","%s",%s);' % (i, k, id, name, a))
    (root / "src/dz_params.h").write_text("\n".join(src + ["    default: return {};", "    }", "}",
        "constexpr const char* unitOf[] = {" + ",".join('"%s"' % p[5] for p in params) + "};", "}"]) + "\n", newline="\n")
    print("panel: %d parameters (%d sound), %d pages" % (len(params), SOUND + len(params) - MORE, len(TABS)))


if __name__ == "__main__":
    generate()
