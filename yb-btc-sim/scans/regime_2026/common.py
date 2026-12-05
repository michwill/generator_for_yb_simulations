"""A reserve that is not spent in aftershocks, for cbBTC on the real tape and F4 variants: this scan's grids. Windows,
paths, metrics and configs are shared with the other scans (scans/lib/gridscan.py); the reserve is scans/reserve_2026's.

The regime gate (patches/twocrypto-reserve.patch, pool.regime_*): once per block, EMAs of the variance rate of
ln price_oracle with a short (regime_short_hl) and a long (10-day) half-life. While the short one is at least
regime_hot times the long one (a hot stretch, as after a big move), and the move is not trending (z^2 < regime_trend,
z the distance of ln price_oracle from its short EMA in units of its random-walk spread; 0: no override), the gate is
closed: a move may not take the reserve below the level it had when the gate closed. The pool then spends only what
it earns meanwhile. regime_hot = REGIME_OFF (1e6): never closed, the reserve of scans/reserve_2026.

Grids (every other parameter live; the reserve refilled by dynamic RPF)
  hot    reserve 0 .. 2.4% in 0.2% steps (13) x regime_hot 0.5 .. 4 in steps of 2^(1/2), and off (8); short
         half-life 8 h, no trend override: results/raw, results/scan.npz. Reserve 0 is the live pool.
  trend  regime_hot (8 h, as `hot`) x the trend override z^2 0 (none), 1 .. 16 (6), 1% reserve: results/raw-trend
  hl     the short half-life 2 .. 32 h in steps of 2 (5) x regime_hot, 1% reserve: results/raw-hl
  rate   the research policy rate_lean (policies/rate_lean.hpp): speed cap 0.04 .. 10.24%/h in steps of 2 (9) x
         regime_hot (8 h), 1% reserve: results/raw-rate
"""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (RATE1_KEY, RATE_LEAN, REGIME_HL1_KEY, REGIME_HOT8_KEY, REGIME_HOT_KEY, REGIME_OFF,  # noqa: E402
                      REGIME_TREND1_KEY, RESERVE_KEY, Grid, ScanSpec)

HOTS = [round(2 ** (k / 2), 3) for k in range(-2, 5)] + [REGIME_OFF]
SPEC = ScanSpec(HERE, "regime", {
    "hot": Grid(RESERVE_KEY, [round(0.002 * i, 4) for i in range(13)], REGIME_HOT8_KEY, HOTS),
    "trend": Grid(REGIME_HOT8_KEY, HOTS, REGIME_TREND1_KEY, [0, 1, 2, 4, 8, 16]),
    "hl": Grid(REGIME_HL1_KEY, [7200 * 2 ** k for k in range(5)], REGIME_HOT_KEY, HOTS),
    "rate": Grid(RATE1_KEY, [round(0.0004 * 2 ** k, 6) for k in range(9)], REGIME_HOT8_KEY, HOTS),
    "test": Grid(RESERVE_KEY, [0.0, 0.01], REGIME_HOT8_KEY, [1.0, REGIME_OFF]),
}, default="hot", policy=RATE_LEAN if os.environ.get("SCAN_GRID") == "rate" else None)
