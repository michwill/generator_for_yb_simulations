"""Donation x base fee at several RPFs, for cbBTC on the real tape and F4 seeds 1..1000, to 2026-12-05 20:00 (run with
SCAN_END=1205): this scan's grids. Windows, paths, metrics and configs are shared with the other scans
(scans/lib/gridscan.py); scans/gena_112d runs the same grids on Generator A (dfr30 .. dfr75).

Why: a constant higher base fee is the one lever that cut depegs (peak TRD, the time the token trades below its
fundamental value) on every generator, at a cost in APR; donation and RPF buy the same protection from the LP side, and
are partly interchangeable. The question is the cheapest combination for a given tail cost: judge cells by the mean APR,
filtered by the tail cost (the mean of the worst 10% of paths' TRD + 20% pressure cost per year) against live's
(explore.py --metric yb_apy --stat mean --tail 75: the cells that cut the tail cost to 75% of live's).

Grids (every other parameter live): donation 0, 0.15, 0.35, 0.55, 0.8% x base fee 30 .. 120 bp in steps of 2^(1/4)
(30, 35.7, 42.4, 50.5, 60, 71.4, 84.9, 100.9, 120 bp), one grid per RPF:
  dfr30   RPF 0.30   results/raw-dfr30-to1205, results/scan-dfr30-to1205.npz
  dfr45   RPF 0.45 (live; live is its 0.55% / 30 bp cell)
  dfr60   RPF 0.60
  dfr75   RPF 0.75
  dfw25, dfw35, dfw45, dfw60, dfw75   wide and finer: donation 0 .. 5% (12: 0, 0.1, 0.2, 0.35, 0.55, 0.8, 1.1, 1.5, 2,
          2.75, 3.75, 5%) x base fee 30 .. 120 bp in steps of 2^(1/8) (17), at RPF 0.25, 0.35, 0.45, 0.60, 0.75:
          results/raw-dfw45-to1205, results/scan-dfw45-to1205.npz, ...
  rfd0, rfd25, rfd55, rfd110, rfd220, rfd500   RPF 0.30 .. 0.70 in steps of 0.025 (17) x base fee 30 .. 120 bp in steps
          of 2^(1/8) (17), one grid per donation APY (0, 0.25, 0.55, 1.1, 2.2, 5%); live is RPF 0.45 / 30 bp on rfd55:
          results/raw-rfd55-to1205, results/scan-rfd55-to1205.npz, ...
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (BASE_FEE_KEY, DFR_BASE_FEES, DFR_DONATIONS, DFR_RPFS, DFW_BASE_FEES, DFW_DONATIONS,  # noqa: E402
                      DFW_RPFS, DON_RPF_KEYS, RFD_BASE_FEES, RFD_DONATIONS, RFD_RPFS, RPF_DON_KEYS, Grid, ScanSpec)

SPEC = ScanSpec(HERE, "dfr", {
    **{f"dfr{int(round(r * 100))}": Grid(DON_RPF_KEYS[r], DFR_DONATIONS, BASE_FEE_KEY, DFR_BASE_FEES) for r in DFR_RPFS},
    **{f"dfw{int(round(r * 100))}": Grid(DON_RPF_KEYS[r], DFW_DONATIONS, BASE_FEE_KEY, DFW_BASE_FEES) for r in DFW_RPFS},
    **{f"rfd{int(round(d * 1e4))}": Grid(RPF_DON_KEYS[d], RFD_RPFS, BASE_FEE_KEY, RFD_BASE_FEES) for d in RFD_DONATIONS},
}, default="dfr45")
