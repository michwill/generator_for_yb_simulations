"""The oracle shift on the 101 paths (the real tape and F4 seeds 1-100, 2026, crvUSD = 1): the live policy alone (one
cell), run with the oracle feed shifted (SCAN_ORACLE=shift<x>, a diagnostic) and each path mirrored (SCAN_MIRROR=1).
Results in results/raw<suffix> and results/scan<suffix>.npz; shift.py compares them.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import GATE_KEY, RESERVE_KEY, Grid, ScanSpec  # noqa: E402

SPEC = ScanSpec(HERE, "oracle-shift", {"live": Grid(RESERVE_KEY, [0.0], GATE_KEY, [0.0042])}, default="live")
