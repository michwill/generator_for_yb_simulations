"""The price-scale driver: fast EMA half-life x trend gate of the report_lean policy, for cbBTC on the real tape and
100 F4 variants. Windows, paths, metrics and configs are shared with the other scans (scans/lib/gridscan.py).

Grid (every other parameter live, sim/cbbtc-live-pyth.toml: donation 0.55%, RPF 0.45, slow half-life 18,000 s,
step cap 30 bp, ...; the live cell 7,200 s / 42 bp is on the grid)
  ema  fast_half_life_s (policy_params.4) 636 .. 17,125 s in steps of 2^(1/4) (20; below the slow half-life) x
       trend_gate (policy_params.6) 5.25 .. 475 bp in steps of 2^(1/4) (27): results/raw, results/scan.npz
Windows (SCAN_WINDOW): 2026 (the default) and 2025-26 (results/raw-2025-26, results/scan-2025-26.npz).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import FAST_KEY, GATE_KEY, Grid, ScanSpec  # noqa: E402

SPEC = ScanSpec(HERE, "ema-gate", {
    "ema": Grid(FAST_KEY, [round(900 * 2 ** (k / 4)) for k in range(-2, 18)],
                GATE_KEY, [round(0.0042 * 2 ** (k / 4), 7) for k in range(-12, 15)]),
}, default="ema")
