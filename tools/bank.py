"""Drumz factory programs: the source of truth. Writes src/dz_bank.h.

    python tools/bank.py            write the header (uses tools/bank_levels.json when it is there)
    python tools/bank.py --level    read build/levels0..3.txt (written by the probe) and store a Volume for every program
                                    so they all play at about the same loudness, then write the header

A program is a name plus the parameters that differ from the defaults (ids from tools/panel.py; a choice may be given
by its name). Names are moods, places and uses, never brands or artists.
"""
import json, math, sys, pathlib
import panel

root = pathlib.Path(__file__).resolve().parents[1]
TARGET_DB = -20.5       # RMS of the probe's beat (every program should end up within 1.5 dB of it)
HOT_MAX = 1.7           # ... but never asking the peak catcher (it holds 0.82) for more than about 6 dB on the hardest hit
BASE_DB = -4.0
BOOST_MAX = 10.0

def prog(name, kit, **kw):
    v = {"kit": panel.KITS.index(kit)}
    for k, x in kw.items():
        assert k in panel.ID, (name, k)
        p = panel.params[panel.ID[k]]
        if isinstance(x, str):
            assert p[6] == "choice" and x in p[7], (name, k, x)
            x = p[7].index(x)
        v[k] = x
    return name, v


S, B, J, R = panel.KITS
PROGRAMS = [
    # ---- the studio kit ----
    prog("First Take", S, punch=12, squash=22, crack=10, weight=15, click=12, rev=10),
    prog("Dry Booth", S, room=6, over=48, rev=0, damp=18, squash=25),
    prog("Tight Pocket", S, room=15, damp=34, punch=30, sustain=-28, squash=30, rev=4, tuns=1),
    prog("Radio Ready", S, click=24, weight=28, crack=14, body=12, punch=8, squash=60, treble=2, rev=12, room=30),
    prog("Tea Towels", S, damp=58, tune=-2, over=42, room=16, tape=42, hcut=8000, squash=30, rev=0, weight=20),
    prog("Dusty Crate", S, tape=78, hcut=4600, wow=35, hiss=22, drive=22, squash=55, room=28, tune=-1.5, rev=0, width=60),
    prog("Slow Motion", S, tune=-5, room=62, sustain=30, rev=22, rsize=70, squash=30),
    prog("Snap And Air", S, tuns=3, levs=-2.5, crack=12, treble=3, weight=25, squash=62, drive=26, room=22, rev=10, rsize=25),
    # ---- the big rock kit ----
    prog("Big Rock Stage", B, room=48, punch=15, squash=28, click=20, weight=20, rev=8),
    prog("Arena Night", B, room=75, rev=32, rsize=85, rpre=35, squash=32, crack=20, weight=22),
    prog("Stone Hall", B, room=96, close=48, over=62, squash=42, rev=14, rsize=70),
    prog("Cut Off Room", B, room=100, rlen=34, squash=45, crack=25, body=20, punch=15, rev=0),
    prog("Garage Door", B, drive=52, squash=58, room=58, mid=2, treble=-1, rev=0, width=70),
    prog("Heavy Boots", B, tune=-3, click=58, weight=42, crack=22, punch=34, squash=40, mid=-3, treble=2, room=38),
    prog("Cassette Demo", B, tape=62, hcut=6500, wow=30, hiss=20, drive=34, squash=50, width=45, room=40, rev=0),
    prog("Thunder Hill", B, tune=-7, room=82, sustain=35, rev=26, rsize=90, squash=36, weight=30),
    # ---- the jazz kit ----
    prog("Small Club", J, room=42, rev=12, rsize=38, squash=8),
    prog("Late Set", J, close=52, over=92, room=48, rev=16, rsize=50, squash=4, tune=1),
    prog("Bop Corner", J, tune=2.5, over=86, close=60, room=30, squash=8, treble=1, rev=8),
    prog("Warm Lounge", J, tape=34, hcut=7500, wow=18, treble=-2, bass=2, room=34, rev=14, squash=20),
    prog("Lazy Loop", J, tape=70, hcut=5000, damp=30, squash=55, drive=18, tune=-2, width=60, rev=0, weight=30),
    # ---- the kit played with brushes ----
    prog("Soft Brushes", R, room=36, rev=14, rsize=45, squash=14),
    prog("Rainy Window", R, room=50, rev=38, rsize=78, rpre=28, treble=-1, tape=20, hcut=9000, squash=14),
    prog("Front Porch", R, room=16, damp=22, close=88, over=56, squash=28, weight=20, rev=4),
    prog("Midnight Tape", R, tape=58, hcut=5600, hiss=18, wow=28, squash=34, room=30, rev=18, rsize=60, tune=-1),
    # ---- further away ----
    prog("From The Front Row", S, view="Audience", room=58, close=62, rev=20, rsize=62, squash=18),
    prog("One Speaker", B, width=0, lcut=130, hcut=5200, tape=40, drive=52, squash=70, mid=4, room=45, rev=0),
    prog("Little Toms", S, tune=5, damp=28, punch=8, room=20, squash=38, rev=8, rsize=20),
    # ==== 0.2.0. Everything above is as 0.1.0 had it, levels too: people's projects hold these by number. New ones go to the end. ====
    # ---- a small basement studio in the sixties: dead drums, a dry close snare, hardly any top, an echo chamber, all in the middle ----
    prog("Basement Soul", S, fromsnare=J, fromrim=J, fromhat=J, damp=36, tuns=2, damk=20, close=86, over=52, room=18, tape=46, hcut=6800, wow=8, squash=48,
         bass=1.5, mid=2, width=28, rev=17, rsize=30, rdamp=55, rpre=24),
    prog("Motor Town Stomp", S, fromsnare=B, fromtoms=J, damp=30, tuns=1.5, weight=20, crack=16, click=10, close=88, over=50, room=24, drive=26, tape=38, hcut=7600, wow=6,
         squash=58, mid=2.5, width=22, rev=20, rsize=36, rdamp=50, rpre=30),
    prog("Sunday Soul", J, fromkick=S, damp=26, damk=28, close=78, over=64, room=20, tape=32, hcut=8200, wow=8, squash=34, bass=1, mid=1, width=40, rev=14, rsize=28, rpre=18,
         lates=9),
    # ---- jazz ----
    prog("Blue Hour Trio", J, fromride=R, tune=1.5, tunk=2, close=48, over=94, room=40, squash=4, rev=13, rsize=42, dyn=108, treble=0.5),
    prog("Dance Hall Swing", J, fromkick=B, fromcrash=B, fromchina=B, tuns=1, levk=-1.5, close=58, over=84, room=64, squash=16, rev=20, rsize=64, rpre=22),
    prog("Sticks And Brushes", J, fromsnare=R, fromtoms=R, tune=1, close=62, over=80, room=34, squash=10, rev=14, rsize=46),
    # ---- the drummer comes late ----
    prog("Behind The Beat", J, fromkick=S, lates=22, lateh=8, drunk=8, damp=24, tape=50, hcut=6200, wow=14, squash=46, drive=14, room=26, width=60, rev=4, weight=24),
    prog("Last Call", S, fromsnare=J, fromhat=R, drunk=46, sway=38, lates=12, tape=58, hcut=5600, wow=38, hiss=12, damp=22, squash=44, room=36, rev=8, width=70, tune=-1),
]
OLD = 28                # the programs of 0.1.0


def main():
    levels_file = root / "tools/bank_levels.json"
    levels = json.loads(levels_file.read_text()) if levels_file.exists() else {}
    frozen = {n for n, _ in PROGRAMS[:OLD]}
    if "--level" in sys.argv:
        for line in [l for f in sorted((root / "build").glob("levels[0-3].txt")) for l in f.read_text().splitlines()]:
            parts = line.split("\t")
            if len(parts) < 5 or parts[0] != "LEVEL":
                continue
            name, rms, hot = parts[1], float(parts[2]), float(parts[3])
            if name in frozen:
                continue
            got = levels.setdefault(name, {})
            vol = got.get("volume", BASE_DB)
            need, room = TARGET_DB - rms, 20 * math.log10(HOT_MAX / max(hot, 1e-6))
            step = min(need, room, BASE_DB + BOOST_MAX - vol)
            got["volume"] = round(max(-30.0, vol + step), 1)
        levels_file.write_text(json.dumps(levels, indent=1) + "\n", newline="\n")
    names = [n for n, _ in PROGRAMS]
    assert len(set(names)) == len(names)
    out = ["// Written by tools/bank.py: do not edit.", "#pragma once", '#include "dz_params.h"', "namespace dz {",
           "struct BankValue { int id; float value; };", "struct BankProgram { const char* name; int count; BankValue values[64]; };",
           "static const BankProgram factoryBank[] = {"]
    for name, v in PROGRAMS:
        v = dict(v)
        v["volume"] = BASE_DB
        v.update(levels.get(name, {}))
        for k, x in v.items():
            _, _, _, lo, hi, _, _, _, _ = panel.params[panel.ID[k]]
            assert lo <= x <= hi, (name, k, x)
        assert 0 < len(name) <= 24, name
        if not v:
            v = {"volume": panel.params[0][2]}
        items = ", ".join("{k%s, %gf}" % (k, x) if isinstance(x, float) and x != int(x) else "{k%s, %d}" % (k, x)
                          for k, x in v.items())
        out.append('    {"%s", %d, {%s}},' % (name, len(v), items))
    out += ["};", "}"]
    (root / "src/dz_bank.h").write_text("\n".join(out) + "\n", newline="\n")
    print("bank: %d programs%s" % (len(PROGRAMS), "" if levels else " (not levelled yet)"))


if __name__ == "__main__":
    main()
