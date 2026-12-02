"""A research price-scale policy, rate_lean (policies/rate_lean.hpp), for cbBTC on the real tape and 100 F4 variants:
its target is the price itself (the fresh oracle report, else the pool's spot), optionally smoothed, and price_scale
moves toward it at a capped speed (rate_per_hour), so it never moves away from the market and spends the pool's
headroom (and a reserve, scans/reserve_2026) no faster than the cap allows. Fees as the live report_lean. Windows,
paths, metrics and configs are shared with the other scans (scans/lib/gridscan.py).

Grids (the rate_lean evaluator; every pool parameter live: donation 0.55%, RPF 0.45)
  reserve  reserve 0 .. 4% in 0.2% steps (21; refilled by dynamic RPF) x speed cap 0.02 .. 20%/h in steps of
           2^(1/2) (21): results/raw, results/scan.npz
  static   the same with the reserve not refilled (static RPF): results/raw-static
  smooth   no reserve; speed cap x target smoothing half-life 5 min .. 21 h in steps of 2^(1/2) (17):
           results/raw-smooth
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import RATE_KEY, RATE_LEAN, RESERVE_KEY, RESERVE_STATIC_KEY, SMOOTH_KEY, Grid, ScanSpec  # noqa: E402

RESERVES = [round(0.002 * i, 4) for i in range(21)]
RATES = [round(0.0002 * 2 ** (k / 2), 8) for k in range(21)]
SPEC = ScanSpec(HERE, "rate-policy", {
    "reserve": Grid(RESERVE_KEY, RESERVES, RATE_KEY, RATES),
    "static": Grid(RESERVE_STATIC_KEY, RESERVES, RATE_KEY, RATES),
    "smooth": Grid(RATE_KEY, RATES, SMOOTH_KEY, [round(300 * 2 ** (k / 2)) for k in range(17)]),
}, default="reserve", policy=RATE_LEAN)
