"""Old projects must open and sound unchanged: checks this build against what the released 0.1.0 saved.

    python tests/compat.py                    against tests/compat_0.1.0.json (part of tools/build_all.py)
    python tests/compat.py --old <0.1.0 dll>  also plays the 28 programs, saved states and rides of the Kit knob in both
                                              libraries and compares every sample. --part k/n: a share of those, to run several at once
    python tests/compat.py --record <dll>     writes the json from a 0.1.0 library (done once, 2026-12-26)

What a user can have saved, and what is compared:
  projects and presets  the plugin's state: every parameter reads the same after loading an old one
  automation, Q-Links   the knob's place from 0 to 1, by parameter number: every knob over its whole travel shows the same text
  added parameters      at "as 0.1.0" after an old state or program, whatever they were set to before
  the program number    programs 1 to 28 keep their number, name and every value
Kits are read by a thread, so a phrase waits for its kit before it starts. Needs a native build; plain VST 2.4 through ctypes
(after Breathz/tests/compat.py).
"""
import base64, ctypes as C, json, random, sys, time
from pathlib import Path
import numpy as np
root = Path(__file__).resolve().parents[1]
GOLD = root / "tests/compat_0.1.0.json"
SOUND, KIT = 73, 1            # 0..72 the sound, 73..105 the screen's fingers and lamps
V, P, F, I = C.c_ssize_t, C.c_void_p, C.c_float, C.c_int32


class Effect(C.Structure):
    pass


DISP = C.CFUNCTYPE(V, C.POINTER(Effect), I, I, V, P, F)
SETP = C.CFUNCTYPE(None, C.POINTER(Effect), I, F)
GETP = C.CFUNCTYPE(F, C.POINTER(Effect), I)
PROC = C.CFUNCTYPE(None, C.POINTER(Effect), P, P, I)
HOST = C.CFUNCTYPE(V, P, I, I, V, P, F)
Effect._fields_ = [("magic", I), ("dispatcher", DISP), ("process", P), ("setParameter", SETP), ("getParameter", GETP),
                   ("numPrograms", I), ("numParams", I), ("numInputs", I), ("numOutputs", I), ("flags", I), ("r1", V), ("r2", V),
                   ("initialDelay", I), ("q1", I), ("q2", I), ("q3", F), ("object", P), ("user", P), ("uniqueID", I), ("version", I),
                   ("processReplacing", PROC), ("processDouble", P), ("future", C.c_char * 56)]


class Midi(C.Structure):
    _fields_ = [("type", I), ("size", I), ("delta", I), ("flags", I), ("len", I), ("off", I), ("data", C.c_ubyte * 4),
                ("detune", C.c_byte), ("rel", C.c_ubyte), ("a", C.c_byte), ("b", C.c_byte)]


class Events(C.Structure):
    _fields_ = [("n", I), ("r", V), ("e", C.c_void_p * 4)]


class Plugin:
    def __init__(self, path):
        self.host = HOST(lambda e, op, i, v, p, f: 2400 if op == 1 else 0)
        lib = C.CDLL(str(path))
        lib.VSTPluginMain.restype = C.POINTER(Effect)
        lib.VSTPluginMain.argtypes = [HOST]
        self.e = lib.VSTPluginMain(self.host)
        self.fx = self.e.contents
        self.d(0); self.d(10, f=44100.0); self.d(11, v=128); self.d(12, v=1)

    def d(self, op, i=0, v=0, p=None, f=0.0):
        return self.fx.dispatcher(self.e, op, i, v, p, f)

    def text(self, op, i):
        b = C.create_string_buffer(256)
        self.d(op, i, 0, C.cast(b, P))
        return b.value.decode()

    def shown(self): return [self.text(7, i) for i in range(self.fx.numParams)]
    def names(self): return [self.text(8, i) for i in range(self.fx.numParams)]
    def norm(self, i): return float(self.fx.getParameter(self.e, i))
    def put(self, i, x): self.fx.setParameter(self.e, i, x)

    def save(self):
        p = P()
        n = self.d(23, 0, 0, C.cast(C.byref(p), P))
        return C.string_at(p, n)

    def load(self, data):
        assert self.d(24, 0, len(data), C.cast(C.create_string_buffer(data, len(data)), P)) == 1

    def program(self, i): self.d(2, 0, i)

    def blocks(self, out, first, count, events):
        ptr = (P * 2)()
        for b in range(first, first + count):
            now = [m for at, m in events if at == b]
            if now:
                ms = [Midi(1, C.sizeof(Midi), 7 * k, 0, 0, 0, (C.c_ubyte * 4)(*m, 0), 0, 0, 0, 0) for k, m in enumerate(now[:4])]
                ev = Events(len(ms), 0, (C.c_void_p * 4)(*[C.addressof(m) for m in ms]))
                self.d(25, 0, 0, C.cast(C.byref(ev), P))
            for c in range(2):
                ptr[c] = out[c, b * 128:].ctypes.data
            self.fx.processReplacing(self.e, None, C.cast(ptr, P), 128)

    def rest(self):
        """time for the reading thread, then blocks that take the kit over: the same number in both libraries. Twice: the thread
        reads no further while a kit waits to be taken, and the one before this may still be waiting"""
        for _ in range(2):
            time.sleep(0.6)
            self.blocks(np.zeros((2, 128 * 8), np.float32), 0, 8, [])

    def play(self, i, state=None, ride=None, seconds=2.6):
        """A beat on program i, or on a saved state; ride = {block: {parameter: place}} is automation"""
        self.program(i)
        if state:
            self.load(state)
        self.rest()
        self.d(12, v=0); self.d(12, v=1)
        n = int(seconds * 44100) // 128
        out = np.zeros((2, n * 128), np.float32)
        beat = [(2, 36, 112), (2, 49, 104), (60, 42, 70), (110, 38, 114), (110, 42, 92), (160, 46, 80), (200, 42, 66), (230, 39, 45), (260, 36, 100), (260, 51, 90),
                (300, 37, 90), (340, 40, 118), (380, 48, 100), (420, 45, 104), (460, 41, 110), (500, 44, 80), (520, 52, 100), (560, 53, 90), (600, 57, 100), (640, 38, 60),
                (680, 38, 60), (720, 36, 60), (760, 42, 60), (800, 38, 126)]
        events = [(at, (0x90, k, v)) for at, k, v in beat]
        at = 0
        for b in sorted(ride or {}) + [n]:
            self.blocks(out, at, b - at, events)
            at = b
            if b < n:
                for j, x in ride[b].items():
                    self.put(j, x)
                time.sleep(0.75)
        return out


def sweep(a, i):
    """What parameter i shows at 201 places over its travel; then back where it was."""
    was, out = a.norm(i), []
    for k in range(201):
        a.put(i, k / 200.0)
        out.append(a.text(7, i))
    a.put(i, was)
    return out


def record(path):
    a = Plugin(path)
    n = a.fx.numParams
    gold = {"params": a.names(), "places": [sweep(a, i) for i in range(SOUND)], "states": [], "programs": []}
    random.seed(12)
    for k in range(24):                          # each kit with every knob somewhere else; the last ones with Kit between two choices
        for i in range(SOUND):
            a.put(i, random.random())
        a.put(0, 0.75)
        a.put(KIT, (k % 4) / 3.0 if k < 16 else random.random())
        gold["states"].append([base64.b64encode(a.save()).decode(), a.shown()])
    for k in range(a.fx.numPrograms):
        a.program(k)
        gold["programs"].append([a.text(5, 0), a.shown()[:SOUND], [round(a.norm(i), 6) for i in range(SOUND)]])
    GOLD.write_text(json.dumps(gold) + "\n", encoding="utf8", newline="\n")
    print("recorded", n, "parameters,", len(gold["states"]), "states,", len(gold["programs"]), "programs")


def main():
    if "--record" in sys.argv:
        return record(sys.argv[sys.argv.index("--record") + 1])
    lib = next(p for p in (root / "build/native").glob("drumz.*") if p.suffix == {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so"))
    for f in (root / "build").rglob("pads.dat"):     # pads a test run left behind
        f.unlink()
    new, gold, bad = Plugin(lib), json.loads(GOLD.read_text(encoding="utf8")), []
    old_n = len(gold["params"])
    late = range(old_n, new.fx.numParams)        # what later versions added: as 0.1.0 unless a user turns it

    def check(what, was, now):
        if was != now:
            bad.append("%s: was %r, is %r" % (what, was, now))

    def spoil(x=1.0):
        for i in late:
            new.put(i, x)

    if "--old" not in sys.argv:
        check("parameter names", gold["params"], new.names()[:old_n])
        for i, shown in enumerate(gold["places"]):
            for k, (was, now) in enumerate(zip(shown, sweep(new, i))):
                check("%s at %.3f" % (gold["params"][i], k / 200.0), was, now)
        off = [new.text(7, i) for i in late]
        check("added parameters start as 0.1.0", ["As Kit"] * 8 + ["On Time"] * 6 + ["Sober", "Steady", "Off"] + "A01 A03 A05 A02 A04 A13 A10 A06 A07 B03 A11 A09 A14 B04 A16 B02 B01".split(), off)
        for k, (chunk, shown) in enumerate(gold["states"]):
            spoil()                              # opened over an instance that is set to something new
            new.load(base64.b64decode(chunk))
            check("state %d" % k, shown, new.shown()[:old_n])
            check("state %d, added parameters" % k, off, new.shown()[old_n:])
            again = new.save()                   # saved by this version, opened again
            spoil(); new.program(0); new.load(again)
            check("state %d saved again" % k, shown + off, new.shown())
        for k, (name, shown, norms) in enumerate(gold["programs"]):
            spoil()
            new.program(k)
            check("program %s, added parameters" % name, off, new.shown()[old_n:])
            check("program %d name" % k, name, new.text(5, 0))
            check("program %s" % name, shown, new.shown()[:SOUND])
            check("program %s places" % name, norms, [round(new.norm(i), 6) for i in range(SOUND)])
        for i in late[:16]:                      # and what is new must itself survive a save (the PADS page's are read-outs)
            for k in range(5):
                new.put(i, k / 4.0)
                was, data = new.shown(), new.save()
                new.program(0); new.load(data)
                check("added parameter %d saved" % i, was, new.shown())
        print("compat: %d knobs over their whole travel, %d states (each saved again), %d programs of 0.1.0" % (len(gold["places"]), len(gold["states"]), len(gold["programs"])))
    else:
        old = Plugin(sys.argv[sys.argv.index("--old") + 1])
        jobs = [("program " + g[0], dict(i=k)) for k, g in enumerate(gold["programs"])]
        jobs += [("state %d" % k, dict(i=0, state=base64.b64decode(g[0]))) for k, g in enumerate(gold["states"])]
        for k in (0, 9, 17, 23):                 # the Kit knob moved while it plays: on its choices and between them
            jobs.append(("Kit automated on program %d" % (k + 1), dict(i=k, ride={150: {KIT: 0.4}, 400: {KIT: 1.0}, 650: {KIT: 0.7}})))
        k, n = map(int, (sys.argv[sys.argv.index("--part") + 1] if "--part" in sys.argv else "0/1").split("/"))
        jobs, same = jobs[k::n], 0
        for name, how in jobs:
            spoil(0.5)                           # the new library starts from a mixed, drunk kit: it must not leak in
            a, b = old.play(**how), new.play(**how)
            if not np.array_equal(a, b):
                bad.append("%s sounds different: %.1f dB" % (name, 20 * np.log10(max(1e-10, np.sqrt(((a - b) ** 2).mean()) / max(1e-9, np.sqrt((a ** 2).mean()))))))
            elif np.sqrt((a ** 2).mean()) < 1e-3 and name.startswith("program"):
                bad.append(name + " is silent")
            else:
                same += 1
        new.program(0); old.program(0); spoil(0.5); new.rest(); old.rest()                   # and the comparison can tell: a mixed, drunk kit is not the same
        x = new.save()
        if np.array_equal(old.play(0), new.play(0, state=x)):
            bad.append("the comparison hears no difference where there is one")
        print("sound: %d of %d phrases (programs, states, automation) identical to the sample" % (same, len(jobs)))
    for line in bad[:20]:
        print("FAIL", line[:400])
    print("compat: %s" % ("%d FAIL" % len(bad) if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
