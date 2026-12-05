"""The fee floor against the donation: report_lean's base fee x the pool's donation APY, for cbBTC on the real tape and
100 F4 variants. Windows, paths, metrics and configs are shared with the other scans (scans/lib/gridscan.py).

Grid (every other parameter live, sim/cbbtc-live-pyth.toml: capture 0.875, fallback 200 bp, RPF 0.45, the driver
2 h / 5 h / 42 bp / 30 bp; the live cell 0.55% / 30 bp is on the grid)
  fee  pool.donation_apy 0 .. 2.00% in 0.05% steps (41) x base_fee (policy_params.0) 30 bp x 2^(k/4), k = -6 .. 7,
       10.6 .. 101 bp (14): results/raw, results/scan.npz
  fine donation 0 .. 0.60% in 0.05% steps (13) x base fee 30 bp x 2^(k/16), k = 0 .. 13, 30 .. 52.7 bp (14; the
       coarse grid's 35.7, 42.4 and 50.5 bp among them), on F4 seeds 1-500 (run with --ids 0-500): results/raw-fine,
       results/scan-fine.npz
Windows (SCAN_WINDOW): 2026 (the default) and 2025-26 (results/raw-2025-26, results/scan-2025-26.npz).
Capture stays live: the simulated arbitrageurs trade for any positive profit, so a higher capture would look better
than it would on chain, where arbitrageurs need a margin worth their while.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import BASE_FEE_KEY, DON_KEY, Grid, ScanSpec  # noqa: E402

SPEC = ScanSpec(HERE, "fee-don", {
    "fee": Grid(DON_KEY, [round(0.0005 * i, 6) for i in range(41)],
                BASE_FEE_KEY, [round(0.003 * 2 ** (k / 4), 7) for k in range(-6, 8)]),
    "fine": Grid(DON_KEY, [round(0.0005 * i, 6) for i in range(13)], BASE_FEE_KEY, [round(0.003 * 2 ** (k / 16), 7) for k in range(14)]),
}, default="fee")
