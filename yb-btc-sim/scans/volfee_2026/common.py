"""A base fee that follows volatility (policies/vol_lean.hpp), for cbBTC on the real tape and F4 seeds 1..500, to
2026-12-05 20:00 (run with SCAN_END=1205): this scan's grids. Windows, paths, metrics and configs are shared with the
other scans (scans/lib/gridscan.py); scans/gena_112d runs the same grids on Generator A.

The base fee is clamp(30 bp x (short / ref)^(e / 2), 5 bp, 150 bp): short is the variance rate of the oracle reports
(an exponentially weighted mean of squared log returns per second, sampled at each delivered report) at the volatility
half-life; every other parameter, the capture included, is live. e = 0 is the live pool (report_lean bit for bit), 1
makes the base fee proportional to volatility. Volatility clusters (unlike the direction of the next move), so the fee
can be high through a burst and low in calm periods.

Grids (rows: the volatility half-life 1, 4, 12, 24, 72, 168 h; columns: e 0, 0.01, 0.5, 1, 1.5, 2)
  volfee   ref = a fixed 50%/yr: the fee level follows the volatility regime too (results/raw-to1205, ...)
  volfeen  ref = the same variance at a 30-day half-life: fee-neutral, only the timing of the fee changes
           (results/raw-volfeen-to1205, ...)
  volfeei, volfeeni  the inverse, e 0, -0.01, -0.5, -1, -1.5, -2: a higher base fee in calm periods, lower in
           volatile ones (results/raw-volfeei-to1205, raw-volfeeni-to1205, ...)
  volup    a fee that only rises after a volatility spike: 30 bp x max(1, (short / its 30-day level)^(e / 2)), at
           most 150 bp; short half-life 15 min, 1, 4, 12, 24 h x e 0, 0.5, 1, 1.5, 2, 3. The fee never drops below
           30 bp, so the arbitrageur's sizing floor is live's and the grid needs no control (results/raw-volup-to1205)
The e = 0.01 (-0.01) column is a control: the fee stays within ~1% of 30 bp, but the arbitrageur's sizing floor drops to
base_min_fee (5 bp) as on every column with e > 0, so it measures what the floor alone changes.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (VOL_E_KEY, VOL_ES, VOL_ES_INV, VOL_ES_UP, VOL_HL_KEY, VOL_HLN_KEY, VOL_HLS, VOL_HLS_UP,  # noqa: E402
                      VOL_HLU_KEY, VOL_LEAN, Grid, ScanSpec)

SPEC = ScanSpec(HERE, "volfee", {
    "volfee": Grid(VOL_HL_KEY, VOL_HLS, VOL_E_KEY, VOL_ES),
    "volfeen": Grid(VOL_HLN_KEY, VOL_HLS, VOL_E_KEY, VOL_ES),
    "volfeei": Grid(VOL_HL_KEY, VOL_HLS, VOL_E_KEY, VOL_ES_INV),
    "volfeeni": Grid(VOL_HLN_KEY, VOL_HLS, VOL_E_KEY, VOL_ES_INV),
    "volup": Grid(VOL_HLU_KEY, VOL_HLS_UP, VOL_E_KEY, VOL_ES_UP),
}, default="volfee", policy=VOL_LEAN)
