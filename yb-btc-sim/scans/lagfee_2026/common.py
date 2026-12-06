"""A base fee that rises while price_scale lags the market (policies/lag_lean.hpp), for cbBTC on the real tape and F4
seeds 1..500, to 2026-12-05 20:00 (run with SCAN_END=1205): this scan's grid. Windows, paths, metrics and configs are
shared with the other scans (scans/lib/gridscan.py); scans/gena_112d runs the same grid on Generator A.

Why: on Generator A and the real windows, a reserve and a higher static base fee pay off on the same paths, the ones
where the live pool's re-pegs stall and price_scale falls far behind the market (the February and November 2026
freezes of the real 2025 pools), and both cost on every other path. lag_lean charges the higher fee only while
price_scale lags: the base fee rises from the live 30 bp at a lag |report / price_scale - 1| of lag_start to
lag_base_fee at twice that lag; every other parameter, the capture included, is live.

Grid (every other parameter live)
  lagfee   lag_start: 0 (static: lag_base_fee always, report_lean at that base fee bit for bit), 0.01% (nearly static,
           with the arbitrageur's sizing floor left at 30 bp as on every lagging row: a control for what the floor
           alone changes), 1, 2, 4, 6, 10% (7) x lag_base_fee 30 .. 170 bp in steps of sqrt 2 (6). The 30 bp column is
           the live pool: results/raw-to1205, results/raw-2025-26-to1205
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import LAG_FEE_KEY, LAG_FEES, LAG_LEAN, LAG_START_KEY, LAG_STARTS, Grid, ScanSpec  # noqa: E402

SPEC = ScanSpec(HERE, "lagfee", {
    "lagfee": Grid(LAG_START_KEY, LAG_STARTS, LAG_FEE_KEY, LAG_FEES),
    "lagtest": Grid(LAG_START_KEY, [0.0, 0.0001, 0.02], LAG_FEE_KEY, [0.003, 0.0042426, 0.006]),
}, default="lagfee", policy=LAG_LEAN)
