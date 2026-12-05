"""What works on the F4 paths with post-shock choppiness (btc_f4_oscillator_simulator, enable_post_shock_chop, from
commit 4af1923), for cbBTC on the real tape and F4 seeds 1-100: this scan's grids. Windows, paths, metrics and configs
are shared with the other scans (scans/lib/gridscan.py); the paths are generated afresh, so every earlier lever is
re-baselined here against the same live pool.

The shock gate (patches/twocrypto-reserve.patch, pool.shock_*): a 4 h move of ln price_oracle above shock_k sigma of the
10-day variance EMA is a shock. While it lasts and for shock_follow s (4 h unless the grid sets it) after, the reserve may
be spent on following the price; for the next shock_hold s it may not (the pool spends only what it earns); after that,
spending is free again (shock_quiet 0) or not (1: the reserve only serves shocks). A hold of 0 never closes the gate:
the ungated reserve of scans/reserve_2026.

Grids (every other parameter live; a reserve refilled by dynamic RPF)
  hold    reserve 0 .. 2% (7) x hold after a 3-sigma shock 0 .. 168 h (7): results/raw, results/scan.npz. Reserve 0 is the
          live pool, hold 0 the ungated reserve
  quiet   as hold, but the reserve is also kept outside shocks (shock_quiet = 1): results/raw-quiet
  follow  the follow time 0 .. 16 h (6) x hold (7), 3 sigma, 1% reserve: results/raw-follow
  k       the threshold 2 .. 5 sigma (6) x hold (7), 4 h follow, 1% reserve: results/raw-k
  rate    rate_lean (policies/rate_lean.hpp): the price_scale speed cap 0.04 .. 10.24%/h (9) x hold (7), 3 sigma, 1%
          reserve: results/raw-rate
  regime  reserve (7) x the volatility gate of scans/regime_2026 (closed while 8 h variance >= x times the 10-day one;
          8 values with off): results/raw-regime
  fee     donation APY 0 .. 1.5% (7) x the policy's base fee 21 .. 85 bp (9), no reserve: results/raw-fee
  ema     the driver's half-lives scaled x0.25 .. x8 (11) x its trend gate 10 .. 168 bp (9), no reserve: results/raw-ema
  holds   as hold, quiets as quiet, regimes as regime, but while the gate is closed the pool runs the configured RPF
          (gate_static_rpf = 1: no dynamic refill, so a closed pool is the live one); dynamic RPF only while open
  static  a reserve never refilled (static RPF throughout, scans/reserve_2026 `static`) x hold after a 3-sigma shock
  ema2    finer, for 500 paths: half-lives x0.25 .. x1 (5) x trend gate 42 .. 119 bp (7): results/raw-ema2
  static2 finer, for 500 paths: a reserve never refilled 0 .. 0.5% (5) x hold after a 3-sigma shock 0 .. 168 h (4):
          results/raw-static2
  refill  for 500 paths: reserve 0 .. 2% (6) x refill speed s 0 .. 1 (8): dynamic RPF adds RPF (1 - s (1 - level /
          target)) of profit to the floor, so s = 1 is dynamic RPF and s = 0 never refills: results/raw-refill
  refillh as refill, with a 72 h hold after 3-sigma shocks and the live RPF while held: results/raw-refillh
  fee2    finer, for 500 paths: donation 0 .. 0.55% (4) x base fee 30 .. 60 bp in steps of 2^(1/8) (9): results/raw-fee2
SCAN_F4=nochop runs any grid on the same seeds with the post-shock chop off (the earlier F4): results/raw<...>-nochop
"""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (BASE_FEE_KEY, DON_KEY, EMA_SCALE_KEY, GATE_KEY, RATE1_KEY, RATE_LEAN, REGIME_HOT8_KEY,  # noqa: E402
                      REGIME_OFF, RESERVE_KEY, SHOCK_FOLLOW1_KEY, SHOCK_HOLD3_KEY, SHOCK_HOLD_KEY, SHOCK_HOLDQ_KEY,
                      SHOCK_K1_KEY, SHOCK_HOLD3S_KEY, SHOCK_HOLDQS_KEY, REGIME_HOT8S_KEY, RESERVE_STATIC_KEY, REFILL_KEY,
                      REFILLH_KEY, Grid, ScanSpec)

HOLDS = [3600 * h for h in (0, 12, 24, 48, 72, 120, 168)]
RESERVES = [0.0, 0.0025, 0.005, 0.0075, 0.01, 0.015, 0.02]
HOTS = [round(2 ** (k / 2), 3) for k in range(-2, 5)] + [REGIME_OFF]
SPEC = ScanSpec(HERE, "chop", {
    "hold": Grid(RESERVE_KEY, RESERVES, SHOCK_HOLD3_KEY, HOLDS),
    "quiet": Grid(RESERVE_KEY, RESERVES, SHOCK_HOLDQ_KEY, HOLDS),
    "follow": Grid(SHOCK_FOLLOW1_KEY, [0, 3600, 7200, 14400, 28800, 57600], SHOCK_HOLD3_KEY, HOLDS),
    "k": Grid(SHOCK_K1_KEY, [2.0, 2.5, 3.0, 3.5, 4.0, 5.0], SHOCK_HOLD_KEY, HOLDS),
    "rate": Grid(RATE1_KEY, [round(0.0004 * 2 ** k, 6) for k in range(9)], SHOCK_HOLD3_KEY, HOLDS),
    "regime": Grid(RESERVE_KEY, RESERVES, REGIME_HOT8_KEY, HOTS),
    "fee": Grid(DON_KEY, [0.0, 0.0015, 0.0035, 0.0055, 0.008, 0.011, 0.015],
                BASE_FEE_KEY, [round(0.003 * 2 ** (k / 4), 7) for k in range(-2, 7)]),
    "ema": Grid(EMA_SCALE_KEY, [round(2 ** (k / 2), 6) for k in range(-4, 7)],
                GATE_KEY, [round(0.0042 * 2 ** (k / 2), 7) for k in range(-4, 5)]),
    # while a gate is closed, the configured RPF (no dynamic refill): a closed pool is the live one
    "holds": Grid(RESERVE_KEY, RESERVES, SHOCK_HOLD3S_KEY, HOLDS),
    "quiets": Grid(RESERVE_KEY, RESERVES, SHOCK_HOLDQS_KEY, HOLDS),
    "regimes": Grid(RESERVE_KEY, RESERVES, REGIME_HOT8S_KEY, HOTS),
    # a reserve never refilled (static RPF throughout), kept through aftershocks
    "static": Grid(RESERVE_STATIC_KEY, RESERVES, SHOCK_HOLD3_KEY, HOLDS),
    # finer, for 500 paths: around the driver and fee cells on the front of the first pass
    "ema2": Grid(EMA_SCALE_KEY, [round(2 ** (k / 2), 6) for k in range(-4, 1)],
                 GATE_KEY, [round(0.0042 * 2 ** (k / 4), 7) for k in range(7)]),
    "static2": Grid(RESERVE_STATIC_KEY, [0.0, 0.001, 0.002, 0.003, 0.005], SHOCK_HOLD3_KEY, [3600 * h for h in (0, 24, 72, 168)]),
    # the refill speed, for 500 paths: reserve x s (0 never refilled .. 1 dynamic RPF), without and with a 72 h hold
    "refill": Grid(RESERVE_KEY, [0.0, 0.001, 0.002, 0.005, 0.01, 0.02], REFILL_KEY, [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]),
    "refillh": Grid(RESERVE_KEY, [0.0, 0.001, 0.002, 0.005, 0.01, 0.02], REFILLH_KEY, [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]),
    "fee2": Grid(DON_KEY, [0.0, 0.0015, 0.0035, 0.0055], BASE_FEE_KEY, [round(0.003 * 2 ** (k / 8), 7) for k in range(9)]),
    "test": Grid(RESERVE_KEY, [0.0, 0.01], SHOCK_HOLD3_KEY, [0, 259200]),
}, default="hold", policy=RATE_LEAN if os.environ.get("SCAN_GRID") == "rate" else None)
