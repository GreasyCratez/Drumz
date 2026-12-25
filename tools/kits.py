"""kits.py - what is in each of Drumz's four kits: which recordings make which sound, and which microphones make which layer.

Every sound is a list of hits; every hit has three layers that the player mixes live:
    close  one channel    the microphones on the drum itself
    over   two channels   the pair above the kit
    room   two channels   the pair out in the room
The recordings are not in this repository (about 1 GB). README.md "Where the sounds come from" names them and their licences;
tools/make_kits.py expects them in $DRUMZ_SAMPLES (default: <sdk>/briefs/Drumz-ref/samples).
"""
from pathlib import Path
import re

# the sounds, in the order of the engine's enum
ARTS = ["KICK", "SNARE", "RIMSHOT", "STICK", "GHOST", "TOM_HI", "TOM_MID", "TOM_LOW", "HAT_SHUT", "HAT_HALF", "HAT_OPEN", "HAT_FOOT",
        "CRASH_L", "CRASH_R", "RIDE", "BELL", "CHINA"]
KITS = ["Studio", "Big Rock", "Jazz", "Brushes"]


def studio(root):
    """DRSKit (DrumGizmo team and DRSDrums), CC-BY 4.0: mono files N-<piece>-<mic>.flac"""
    def art(folder, close):
        out = []
        for n in sorted({int(f.name.split("-")[0]) for f in (root / folder).glob("*-OHL.flac")}):
            f = lambda m: [root / folder / ("%d-%s-%s.flac" % (n, folder, m))]
            out.append(dict(close=[(f(m), g) for m, g in close], over=[(f("OHL"), f("OHR"), 1.0)], room=[(f("AmbL"), f("AmbR"), 1.0)]))
        return out
    tops = [("Snare_top", 1.0), ("Snare_bottom", -0.45)]        # the bottom microphone hears the skin the other way round
    hat, ride = [("Hihat", 1.0)], [("Ride", 1.0)]
    return dict(KICK=art("Kdrum_with_contact", [("Kdrum_back", 0.6), ("Kdrum_front", 1.0)]), SNARE=art("Snare", tops), RIMSHOT=art("Snare_rim", tops),
                STICK=art("Snare_rest", tops), GHOST=None,
                TOM_HI=art("Tom1", [("Tom1", 1.0)]), TOM_MID=art("Tom2", [("Tom2", 1.0)]), TOM_LOW=art("Tom3", [("Tom3", 1.0)]),
                HAT_SHUT=art("Hihat_closed", hat), HAT_HALF=art("Hihat_semi_open", hat), HAT_OPEN=art("Hihat_open", hat), HAT_FOOT=art("Hihat_foot", hat),
                CRASH_L=art("Crash_left_shank", []), CRASH_R=art("Crash_right_shank", []), RIDE=art("Ride_tip", ride), BELL=art("Ride_shank_bell", ride),
                CHINA=art("Ride_shank", ride))


def rusty(root, brush):
    """Big Rusty Drums (Karoryfer Samples), CC0: <drum>/<stroke>/<mic>/*.flac, stereo overheads, no room microphones"""
    def art(folder, close):
        out = []
        for f in sorted((root / folder / "oh").glob("*.*")):
            if folder.endswith("bstir"):
                pass
            out.append(dict(close=[([root / folder / m / f.name], g) for m, g in close], over=[([f], None, 1.0)], room=[]))
        return out
    sn, tom, cym = [("top", 1.0), ("btm", -0.4)], [("cl", 1.0)], [("cl", 0.7)]
    kick = [("kick", 1.0), ("sn", 0.15)]
    if brush:
        return dict(KICK=art("kick_24_nodamp/kick", kick), SNARE=art("snare_14/brush", sn), RIMSHOT=art("snare_14/bdig", sn), STICK=art("snare_14/sidestick", sn),
                    GHOST=art("snare_14/bstir", sn), TOM_HI=art("tom_14/brush", tom), TOM_MID=art("tom_18/brush", tom), TOM_LOW=art("tom_22/brush", tom),
                    HAT_SHUT=art("hihat_14/cl_brush", cym), HAT_HALF=art("hihat_14/ho_brush", cym), HAT_OPEN=art("hihat_14/open_brush", cym), HAT_FOOT=art("hihat_14/chik", cym),
                    CRASH_L=art("crash_17/brush", cym), CRASH_R=art("crash_sizzle_17/brush", cym), RIDE=art("ride_22/brush", cym), BELL=art("ride_22/bl", cym),
                    CHINA=art("china_18/brush", cym))
    return dict(KICK=art("kick_24/kick", kick), SNARE=art("snare_14/center", sn), RIMSHOT=art("snare_14/rimshot", sn), STICK=art("snare_14/sidestick", sn),
                GHOST=art("snare_14/edge", sn), TOM_HI=art("tom_14/center", tom), TOM_MID=art("tom_18/center", tom), TOM_LOW=art("tom_22/center", tom),
                HAT_SHUT=art("hihat_14/cl", cym), HAT_HALF=art("hihat_14/ho", cym), HAT_OPEN=art("hihat_14/open", cym), HAT_FOOT=art("hihat_14/chik", cym),
                CRASH_L=art("crash_17/cr", cym), CRASH_R=art("crash_sizzle_17/cr", cym), RIDE=art("ride_22/rd", cym), BELL=art("ride_22/bl", cym),
                CHINA=art("china_18/cn", cym))


def jazz(root):
    """Virtuosity Drums (Versilian Studios, Karoryfer Samples), CC0: <mic>/<drum>/<mic>_<drum>_<stroke>_<n>.flac"""
    def art(drum, stroke, close):
        out = []
        for f in sorted((root / "oh" / drum).glob("oh_%s_%s_*.flac" % (drum, stroke))):
            tail = f.name[3:]
            out.append(dict(close=[([root / m / drum / ("%s_%s" % (m, tail))], g) for m, g in close], over=[([f], None, 1.0)],
                            room=[([root / "room" / drum / ("room_" + tail)], None, 1.0)]))
        return out
    sn, kick = [("snaremic", 1.0)], [("kickmic", 1.0)]
    low = art("ltom", "center", sn)
    return dict(KICK=art("kick", "snon", kick), SNARE=art("snare", "center", sn), RIMSHOT=art("snare", "rimshot", sn), STICK=art("snare", "crossstick", sn),
                GHOST=art("snare", "offcenter", sn), TOM_HI=art("htom", "center", sn), TOM_MID=None, TOM_LOW=low,
                HAT_SHUT=art("hh", "closed", sn), HAT_HALF=art("hh", "half", sn), HAT_OPEN=art("hh", "open", sn), HAT_FOOT=art("hh", "pedal", sn),
                CRASH_L=art("crash", "crash", []), CRASH_R=art("crash", "sizzle", []), RIDE=art("ride", "ride", []), BELL=art("ride", "bell", []),
                CHINA=art("flatride", "crash", []))


def load(root):
    root = Path(root)
    return [studio(root / "studio"), rusty(root / "rusty", False), jazz(root / "jazz"), rusty(root / "rusty", True)]
