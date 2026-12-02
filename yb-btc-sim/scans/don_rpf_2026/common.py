"""Donation APY x RPF scan for cbBTC on the real tape and 100 F4 variants: this scan's grids. Windows, paths, metrics
and configs are shared with the other scans (scans/lib/gridscan.py).

Grids (SCAN_GRID; every other parameter live, sim/cbbtc-live-pyth.toml; the live cell 0.55%, 0.45 is on both)
  base  pool.donation_apy 0.10% .. 2.00% in 0.05% steps (39) x pool.reserved_profit_fraction 0.20 .. 0.60 in 0.01
        steps (41): results/raw, results/scan.npz
  wide  donation 0 .. 2.00% in 0.05% steps (41) x RPF 0.20 .. 1.00 in 0.025 steps (33), out to the end of both
        ranges (RPF 1 with no donation: the pool never rebalances): results/raw-wide, results/scan-wide.npz
Windows (SCAN_WINDOW): 2026 (the default) and 2025-26 (results/raw-wide-2025-26, results/scan-wide-2025-26.npz).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (DON_KEY, H, K0, METRICS, ROOT, RPF_KEY, T0, T_2Y, H_2Y, WIN, WIN_2Y, WINDOW, Grid,  # noqa: E402,F401
                      Library, ScanSpec, crop_path, downscale, fresh_path, real_price, write_inputs)

SPEC = ScanSpec(HERE, "don-rpf", {
    "base": Grid(DON_KEY, [round(0.001 + 0.0005 * i, 6) for i in range(39)], RPF_KEY, [round(0.20 + 0.01 * i, 4) for i in range(41)]),
    "wide": Grid(DON_KEY, [round(0.0005 * i, 6) for i in range(41)], RPF_KEY, [round(0.20 + 0.025 * i, 4) for i in range(33)]),
}, default="base")
GRID, RAW, SUFFIX, LIVE = SPEC.grid, SPEC.raw, SPEC.suffix, SPEC.live
