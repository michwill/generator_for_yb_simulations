"""A reserve the pool can spend on price_scale moves, for cbBTC on the real tape and 100 F4 variants: this scan's
grids. Windows, paths, metrics and configs are shared with the other scans (scans/lib/gridscan.py).

The reserve (patches/twocrypto-reserve.patch, pool.reserve): spendable headroom of the LP value above the LP-protected
floor, 1 - lp_xcp_profit / virtual_price, which the pool starts with (as accumulated wash-trading fees with nothing
reserved would give it) and aims to keep: dynamic RPF, RPF * min(1, level / reserve), refills it first. It is LPs'
money: spending it lowers the YB position's value. pool.reserve_gap > 0: only a move made while |price_oracle /
price_scale - 1| >= reserve_gap may spend it; routine moves stop at its floor.
Grids (every other parameter live, sim/cbbtc-live-pyth.toml; reserve 0 is the live pool)
  gate  reserve 0 .. 4% in 0.2% steps (21) x trend_gate 5.25 .. 475 bp in steps of 2^(1/2) (14; live 42 bp), the
        reserve spendable on any move: results/raw, results/scan.npz
  fast  reserve x fast_half_life_s 636 .. 14,400 s in steps of 2^(1/2) (10; live 7,200 s): results/raw-fast
  gap   reserve x reserve_gap 0.5% .. 32% in steps of 2^(1/2) (13), the reserve spent only beyond the gap:
        results/raw-gap
  ema1  reserve x a single EMA target (fast = slow half-life, so the trend gate has no effect) 0.25 h .. 128 h in
        steps of 2^(1/2) (19): how fast the target moves sets how fast the reserve is spent; results/raw-ema1
  static  reserve with a static RPF (dynamic_rpf 0: spent once, never refilled) x trend gate, as `gate`:
        results/raw-static
  emax  reserve x the live driver (2 h / 5 h, 42 bp gate) with both half-lives scaled x0.25 .. x32 in steps of
        2^(1/2) (15; the policy allows half-lives up to 7 days): results/raw-emax
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (EMA_KEY, EMA_SCALE_KEY, FAST_KEY, GATE_KEY, RESERVE_GAP_KEY, RESERVE_KEY,  # noqa: E402
                      RESERVE_STATIC_KEY, Grid, ScanSpec)

RESERVES = [round(0.002 * i, 4) for i in range(21)]  # 0 .. 4%: past ~2% the reserve rarely runs out and changes nothing
SPEC = ScanSpec(HERE, "reserve", {
    "gate": Grid(RESERVE_KEY, RESERVES, GATE_KEY, [round(0.0042 * 2 ** (k / 2), 7) for k in range(-6, 8)]),
    "fast": Grid(RESERVE_KEY, RESERVES, FAST_KEY, [round(900 * 2 ** (k / 2)) for k in range(-1, 9)]),
    "gap": Grid(RESERVE_KEY, RESERVES, RESERVE_GAP_KEY, [round(0.005 * 2 ** (k / 2), 6) for k in range(13)]),
    "ema1": Grid(RESERVE_KEY, RESERVES, EMA_KEY, [round(3600 * 2 ** (k / 2)) for k in range(-4, 15)]),
    "emax": Grid(RESERVE_KEY, RESERVES, EMA_SCALE_KEY, [round(2 ** (k / 2), 6) for k in range(-4, 11)]),
    "static": Grid(RESERVE_STATIC_KEY, RESERVES, GATE_KEY, [round(0.0042 * 2 ** (k / 2), 7) for k in range(-6, 8)]),
}, default="gate")
