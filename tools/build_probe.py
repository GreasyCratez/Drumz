"""Compiles tests/probe.cpp to build/probe.exe, and writes build/touch.txt: what tools/stage.py says a finger hits, for the probe."""
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sdk = root.parents[1]
sys.path.insert(0, str(sdk / "tools"))
import numpy as np  # noqa: E402
import stage  # noqa: E402
from build import find_zig  # noqa: E402

out = root / "build" / ("probe.exe" if os.name == "nt" else "probe")
out.parent.mkdir(exist_ok=True)
gx, gy = np.meshgrid(np.arange(3, stage.W, 9), np.arange(3, stage.H, 9))
pt = np.stack([gx.ravel(), gy.ravel(), np.ones(gx.size)])
who = np.full(gx.size, -1)
for grow in (1.0, 1.16):
    for n in stage.FRONT:
        q = stage.matrix(n) @ pt
        who[(who < 0) & (np.hypot(q[0] / q[2], q[1] / q[2]) <= grow)] = stage.ORDER.index(n)
(root / "build/touch.txt").write_text("".join("%d %d %d\n" % (a, b, w) for a, b, w in zip(pt[0], pt[1], who)))
sys.exit(subprocess.run(find_zig() + ["c++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-I" + str(sdk / "framework"),
                                      "-o", str(out), str(root / "tests/probe.cpp")] + sys.argv[1:]).returncode)
