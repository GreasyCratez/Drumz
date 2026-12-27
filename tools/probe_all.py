"""Runs the probe's independent parts side by side, then the speed test alone. python tools/probe_all.py [--wav]"""
import os, subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
exe = str(root / "build" / ("probe.exe" if os.name == "nt" else "probe"))
jobs = [(n, subprocess.Popen([exe, n] + (["--wav"] if n.startswith("bank") and "--wav" in sys.argv else []), cwd=root, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)) for n in ("kits", "swap", "late", "sounds0", "sounds1", "sounds2", "sounds3", "spectra0", "spectra1", "spectra2", "spectra3", "touch", "pads", "remap", "knobs0", "knobs1", "knobs2", "knobs3", "bank0", "bank1", "bank2", "bank3", "stress")]
bad = 0
for n, j in jobs:
    print(j.communicate()[0], end=""); bad += j.returncode != 0
r = subprocess.run([exe, "speed"], cwd=root)
sys.exit(1 if bad or r.returncode else 0)
