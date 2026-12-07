"""The reserve, fee and driver grids of scans/chop_2026 on Generator A (generator_a/calendar_blocks: a block bootstrap of
real 1 s Binance BTC/ETH weeks) instead of F4, over rolling 112-day windows, each with its own real tape.

Windows: 22 starts, Mondays 00:00 UTC every 28 days, 2024-11-04 .. 2026-06-15 (the last ends 2026-10-05). Generator A
supports 112-day before-start windows from 2024-11-04 to 2026-07-06 only: its history ends 2026-11-01, so nothing past
October 2026 (the November slide, the December crash) can be in these windows.

Paths: id = 100 k + s, k the start (STARTS[k]), and
  s = 0       the real tape of the window (Binance 1 s klines, crvUSD = 1), as synth/windows.py builds it
  s = 1..50   Generator A seed s - 1, before-start donors (only history completed before the window's start), BTC
              column; shifted to open at the real tape's price (Generator A opens at the same real close). Its own
              1 s texture: no downscaling. Seeds 0..19 are the paths of the realism check against real and F4.
Oracle: the feed is the path itself (no Pyth filter, no noise); the pool opens at the window's price (synth/windows.py).

Grids (every other parameter live, sim/cbbtc-live-pyth.toml; the live cell on every grid)
  refill   reserve 0 .. 2% (6) x refill speed s 0 .. 1 (8): dynamic RPF adds RPF (1 - s (1 - level / target)) of
           profit to the floor, so s = 1 is dynamic RPF and s = 0 never refills. Reserve 0 is the live pool
  refillh  as refill, with a 72 h hold after 3-sigma shocks and the live RPF while held
  fee2     donation 0 .. 0.55% (4) x base fee 30 .. 60 bp in steps of 2^(1/8) (9), no reserve
  ema2     the driver's half-lives x0.25 .. x1 (5) x trend gate 42 .. 119 bp (7), no reserve
  lagfee   policies/lag_lean.hpp: the base fee rises while price_scale lags the report, from 30 bp at a lag of lag_start
           to lag_base_fee at twice that. lag_start 0 (static), 0.01% (control), 1 .. 10% (7) x lag_base_fee 30 ..
           170 bp in steps of sqrt 2 (6): the static row is a constant base fee (report_lean at that fee, bit for bit),
           the 0.01% row nearly the same with the arbitrageur's sizing floor left at 30 bp as on the lagging rows,
           the 30 bp column the live pool
  volfee   policies/vol_lean.hpp: the base fee follows volatility, clamp(30 bp (short / ref)^(e / 2), 5, 150 bp), short
           the variance rate of the reports at a half-life of 1 h .. 7 d (6), ref 50%/yr; x elasticity e 0 (live), 0.01
           (control: the arbitrageur's sizing floor drops to 5 bp while the fee stays ~30 bp), 0.5, 1, 1.5, 2 (6)
  volfeen  as volfee, ref the same variance at a 30-day half-life: fee-neutral, only the fee's timing changes
  volup    a fee that only rises after a volatility spike: 30 bp x max(1, (short / its 30-day level)^(e / 2)), at most
           150 bp; short half-life 15 min .. 1 d (5) x e 0 (live), 0.5, 1, 1.5, 2, 3 (6)
  dfr30, dfr45, dfr60, dfr75  donation 0 .. 0.8% (5) x base fee 30 .. 120 bp in steps of 2^(1/4) (9) at RPF 0.30, 0.45
           (live), 0.60, 0.75: live is 0.55% / 30 bp on dfr45
  dfw25, dfw35, dfw45, dfw60, dfw75  wide and finer: donation 0 .. 5% (12: 0, 0.1, 0.2, 0.35, 0.55, 0.8, 1.1, 1.5, 2,
           2.75, 3.75, 5%) x base fee 30 .. 120 bp in steps of 2^(1/8) (17) at RPF 0.25, 0.35, 0.45, 0.60, 0.75
  rfd0, rfd25, rfd55, rfd110, rfd220, rfd500  RPF 0.30 .. 0.70 in steps of 0.025 (17) x base fee 30 .. 120 bp in steps of
           2^(1/8) (17), one grid per donation APY (0, 0.25, 0.55, 1.1, 2.2, 5%): live is RPF 0.45 / 30 bp on rfd55
  volfeei, volfeeni  as volfee, volfeen with negative elasticities 0, -0.01 (control), -0.5 .. -2: the base fee higher in
           calm periods and lower in volatile ones
Results: results/raw-<grid>/<id>/ (per path, not tracked), results/scan-<grid>.npz (collect.py), results/paths.npz.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (BASE_FEE_KEY, DON_KEY, EMA_SCALE_KEY, GATE_KEY, LAG_FEE_KEY, LAG_FEES, LAG_LEAN,  # noqa: E402
                      LAG_START_KEY, LAG_STARTS, LIVE_VALUES, REFILL_KEY, REFILLH_KEY, RESERVE_KEY, VOL_E_KEY,
                      VOL_ES, VOL_ES_INV, VOL_ES_UP, VOL_HL_KEY, VOL_HLN_KEY, VOL_HLS, VOL_HLS_UP, VOL_HLU_KEY, VOL_LEAN,
                      DFR_BASE_FEES, DFR_DONATIONS, DFR_RPFS, DFW_BASE_FEES, DFW_DONATIONS, DFW_RPFS, DON_RPF_KEYS, RFD_BASE_FEES, RFD_DONATIONS, RFD_RPFS, RPF_DON_KEYS,
                      Grid, ScanSpec)

DAY, DAYS = 86400, 112
H = DAYS * 24
STARTS = [1730678400 + 28 * DAY * k for k in range(22)]  # 2024-11-04 .. 2026-06-15, Mondays
N_SEEDS = 50  # Generator A paths per start (s = 1 .. N_SEEDS)
DONORS = "before-start"
ALL_IDS = [100 * k + s for k in range(len(STARTS)) for s in range(N_SEEDS + 1)]
GENA_DIR = HERE.parents[2] / "generator_a"  # the package calendar_blocks; its source arrays are on the cluster

REFILLS = [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]
RESERVES = [0.0, 0.001, 0.002, 0.005, 0.01, 0.02]
GRIDS = {
    "refill": Grid(RESERVE_KEY, RESERVES, REFILL_KEY, REFILLS),
    "refillh": Grid(RESERVE_KEY, RESERVES, REFILLH_KEY, REFILLS),
    "fee2": Grid(DON_KEY, [0.0, 0.0015, 0.0035, 0.0055], BASE_FEE_KEY, [round(0.003 * 2 ** (k / 8), 7) for k in range(9)]),
    "ema2": Grid(EMA_SCALE_KEY, [round(2 ** (k / 2), 6) for k in range(-4, 1)],
                 GATE_KEY, [round(0.0042 * 2 ** (k / 4), 7) for k in range(7)]),
    "lagfee": Grid(LAG_START_KEY, LAG_STARTS, LAG_FEE_KEY, LAG_FEES),
    "test": Grid(RESERVE_KEY, [0.0, 0.01], REFILL_KEY, [0.0, 1.0]),
    "lagtest": Grid(LAG_START_KEY, [0.0, 0.0001, 0.02], LAG_FEE_KEY, [0.003, 0.0042426, 0.006]),
    "volfee": Grid(VOL_HL_KEY, VOL_HLS, VOL_E_KEY, VOL_ES),
    "volfeen": Grid(VOL_HLN_KEY, VOL_HLS, VOL_E_KEY, VOL_ES),
    "volfeei": Grid(VOL_HL_KEY, VOL_HLS, VOL_E_KEY, VOL_ES_INV),
    "volfeeni": Grid(VOL_HLN_KEY, VOL_HLS, VOL_E_KEY, VOL_ES_INV),
    "volup": Grid(VOL_HLU_KEY, VOL_HLS_UP, VOL_E_KEY, VOL_ES_UP),
    **{f"dfr{int(round(r * 100))}": Grid(DON_RPF_KEYS[r], DFR_DONATIONS, BASE_FEE_KEY, DFR_BASE_FEES) for r in DFR_RPFS},
    **{f"dfw{int(round(r * 100))}": Grid(DON_RPF_KEYS[r], DFW_DONATIONS, BASE_FEE_KEY, DFW_BASE_FEES) for r in DFW_RPFS},
    **{f"rfd{int(round(d * 1e4))}": Grid(RPF_DON_KEYS[d], RFD_RPFS, BASE_FEE_KEY, RFD_BASE_FEES) for d in RFD_DONATIONS},
    "voltest": Grid(VOL_HL_KEY, [3600, 86400], VOL_E_KEY, [0.0, 0.01, 1.0, 2.0]),
    "voltesti": Grid(VOL_HL_KEY, [86400], VOL_E_KEY, [0.0, -1.0, -2.0]),
}
POLICIES = {"lagfee": LAG_LEAN, "lagtest": LAG_LEAN, "volfee": VOL_LEAN, "volfeen": VOL_LEAN, "voltest": VOL_LEAN,
            "volfeei": VOL_LEAN, "volfeeni": VOL_LEAN, "voltesti": VOL_LEAN, "volup": VOL_LEAN}  # grids on another compiled policy than report_lean
DEFAULT_GRIDS = ["refill", "refillh", "fee2", "ema2"]


def split(i: int) -> tuple[int, int]:
    """(start index k, s) of path id i: s = 0 the real tape, else Generator A seed s - 1."""
    return divmod(i, 100)


class GenASpec(ScanSpec):
    """One grid of this scan: scans/lib/gridscan.py's ScanSpec (fxopt config, axes) with results/raw-<grid> for every
    grid, and run ids by path id."""

    def __init__(self, grid: str):
        super().__init__(HERE, "gena", GRIDS, default="refill")
        if grid not in GRIDS:
            raise SystemExit(f"grid {grid}: {', '.join(GRIDS)}")
        g = GRIDS[grid]
        self.grid, self.x_key, self.x, self.y_key, self.y = grid, g.x_key, g.x, g.y_key, g.y
        self.suffix = f"-{grid}"
        self.raw = self.results / f"raw-{grid}"
        self.live = (LIVE_VALUES[self.x_key], LIVE_VALUES[self.y_key])
        self.policy = POLICIES.get(grid)
        self.evaluator = Path(self.policy["evaluator"]) if self.policy else None

    def run_id(self, i: int) -> str:
        return f"gena-{self.grid}-{i:04d}"
