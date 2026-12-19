"""Grid scans of yb-cbBTC (YieldBasis market 8) on the real tape and 100 F4 variants: the shared definitions. A scan
directory (scans/<name>/) defines its grids in its common.py (a ScanSpec) and keeps its results in its results/.

Windows (SCAN_WINDOW)
  2026     2026-01-01 .. 2026-11-30, 333 days (the default)
  2025-26  2025-01-01 .. 2026-11-30, 698 days: results/raw<grid>-2025-26, results/scan<grid>-2025-26.npz
  y2018 .. y2026  one calendar year (y2026 to 2026-12-05 20:00, SCAN_END ignored); F4 paths start fresh at the real
           price on 1 January; before 2024-11 the real seconds come from SCAN_KLINES (synth/windows.py)
End (SCAN_END)
  1130     2026-11-30 00:00, where the F4 two-year paths end (the default)
  1205     2026-12-05 20:00, the end of the kline cache: 338.8 / 703.8 days; results/raw<grid><-window>-to1205. Each F4
           path is its two-year path unchanged to 2026-11-30, then a fresh F4 continuation (seed 1000000 + id) from its
           end price over the 140 hours to 2026-12-05 20:00
  MMDD, MMDDHH  any other 2026 date (00:00, or that hour) up to 2026-12-05 20:00: the stress windows of
           scans/opt_cma/stress.py (the real tapes ending inside the late-2026 drop); F4 paths end there too
Paths
  id 0       the real tape of the window (Binance 1 s klines, crvUSD = 1), as synth/windows.py builds it
  id 1..N    F4 seed = id: the two-year continuation from the real price at 2024-11-30 (exactly the paths of
             REPORT.md section 6; seeds 1-40 are those paths), cropped to the window and rescaled to open at the
             real price at its start. Sub-hour texture: the window's own real hours (synth/windows.py bootstrap).
Oracle (SCAN_ORACLE)
  binance  the oracle feed is the tape's own series (the default; every scan to 2026-12-03)
  pyth     the real path takes the real Pyth feed (scans/oracle_2026), the F4 paths a synthetic Pyth oracle: their series
           as Pyth's aggregation follows it (synth/windows.py pyth_filter); results/raw<...>-pyth, scan<...>-pyth.npz
  shift<x> a diagnostic only: the series times exp(x bp), e.g. shift+6 / shift-3, the report x bp above / below the price
           arbitrageurs trade at (scans/oracle_2026); results/raw<...>-shift+6
F4 variant (SCAN_F4)
  latest   the generator as it is now (btc_f4_oscillator_simulator); results/raw<...>-latest
  v17      the seventeenth version (2026-12-19, frozen in synth/f4_frozen/f4_v17.py): v16 with an epoch-invariant annual
           cycle oscillator, a looser tether and stacked post-halving markup legs; results/raw<...>-v17
  v16      the sixteenth version (2026-12-19, frozen in synth/f4_frozen/f4_v16.py): v15.2 with the epoch clock on the real
           halvings (2016-07-09, 2020-05-11, 2024-04-20; v15's uniform 4-year steps ran 59 / 81 days late); results/raw<...>-v16
  v15      the fifteenth version (2026-12-17, frozen in synth/f4_frozen/f4_v15.py): v14 with multi-scale volatility
           persistence (16 / 30 / 91 days) and the 72 h - 1 week variance ratio fixed; results/raw<...>-v15
  v14      the fourteenth version (2026-12-13, frozen in synth/f4_frozen/f4_v14.py): v13 with uniform cycle-phase tilts
           instead of per-era thresholds; results/raw<...>-v14
  v13      the thirteenth version (2026-12-13, frozen in synth/f4_frozen/f4_v13.py): v12 with faster climaxes, spaced
           legs and per-phase crash thresholds; results/raw<...>-v13
  v12      the twelfth version (2026-12-13, frozen in synth/f4_frozen/f4_v12.py): v11 with fragility driving crash depth
           and the tether off during cascades; results/raw<...>-v12
  v11      the eleventh version (2026-12-13, frozen in synth/f4_frozen/f4_v11.py): v10 with stronger cycle-phase contrast,
           five-wave squeezes and scripted 4-6 h impulses; results/raw<...>-v11
  v10      the tenth version (2026-12-13, frozen in synth/f4_frozen/f4_v10.py): v9's regime with every size and trigger
           scaled by the current volatility, multi-day legs and a 28-48 h climax; results/raw<...>-v10
  v9       the ninth version (2026-12-13, frozen in synth/f4_frozen/f4_v9.py): a capitulation regime (slow fragility
           state, drawdown-armed multi-leg cascades ending in a climax, a post-climax floor); results/raw<...>-v9
  v8       the eighth version (2026-12-12 night, frozen in synth/f4_frozen/f4_v8.py): v7 with cascades that can cluster
           when the price is already 10% down over 30 days (5-day cooldown, 2.2x hazard); results/raw<...>-v8
  v7       the seventh version (2026-12-12 evening, frozen in synth/f4_frozen/f4_v7.py): slower, smoother squeezes, 4 h
           bursts weighted up, Lorentzian cycle bumps, flat 28-64 h waterfalls; results/raw<...>-v7
  squeeze  the sixth version (commit 1bde7ae, frozen in synth/f4_frozen/f4_v6.py): cascades modulated by cycle phase and
           the last 30 days, and upward squeezes out of calm months; results/raw<...>-squeeze
  cascade  the fifth version, deleveraging cascades only (2026-12-10; the default from then on): f4_paths.F4_V5, the
           same seeds as chop until a path's first cascade; results/raw<...>-cascade
  chop     post-shock choppiness and breakout drift (enable_post_shock_chop, from commit 4af1923), cascades and
           squeezes off: the paths every scan from scans/chop_2026 to 2026-12-10 ran on; results/raw<...> (no suffix,
           as those scans wrote them)
  nochop   chop and cascades off: the paths every scan before scans/chop_2026 ran on; results/raw<...>-nochop
Mirror (SCAN_MIRROR=1): each path upside down in log price, 2 ln p0 - ln p (a diagnostic of up/down asymmetry);
  results/raw<...>-mirror
Grids (SCAN_GRID, from the scan's ScanSpec; its default grid writes results/raw and results/scan.npz, another one
results/raw-<grid> and results/scan-<grid>.npz): two fxopt axes, the first one slow; every other parameter live
(sim/cbbtc-live-pyth.toml), and the live cell on every grid. SCAN_RAW sends a run's raw results elsewhere.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, replace
from datetime import datetime as _datetime, timezone as _timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]  # yb-btc-sim
sys.path.insert(0, str(ROOT / "synth"))
from f4_paths import VARIANTS as F4_VARIANTS, f4_hourly  # noqa: E402
from windows import Library, Window, config_for, downscale, pyth_filter, pyth_log, write_inputs  # noqa: E402

T_2Y, H_2Y = 1732924800, 17520  # the two-year window of REPORT.md section 6: 2024-11-30 .. 2026-11-30
WINDOWS = {"2026": 1767225600, "2025-26": 1735689600}  # start: 2026-01-01 / 2025-01-01 00:00 UTC
# the calendar years y2018 .. y2026 (per-year optimisation): 1 January to 1 January (y2026: to SCAN_END=1205's end),
# F4 paths continued from the real price on 1 January (fresh_path), not cropped from the two-year path
WINDOWS.update({f"y{y}": int(_datetime(y, 1, 1, tzinfo=_timezone.utc).timestamp()) for y in range(2018, 2027)})
WINDOW = os.environ.get("SCAN_WINDOW", "2026")
if WINDOW not in WINDOWS:
    raise SystemExit(f"SCAN_WINDOW={WINDOW}: one of {', '.join(WINDOWS)}")
YEAR_WINDOW = WINDOW.startswith("y")
T0 = WINDOWS[WINDOW]
END = os.environ.get("SCAN_END", "1130")
ENDS = {"1130": T_2Y + 3600 * H_2Y, "1205": 1796500800}  # 2026-11-30 00:00 (the end of the F4 paths) / 2026-12-05 20:00


def end_time(end: str) -> int:
    """The window's end (s): 1130 or 1205 as above, else MMDD[HH] in 2026, at least 30 days in and at most 1205's."""
    if end in ENDS:
        return ENDS[end]
    if end.isdigit() and len(end) in (4, 6):
        import datetime as _dt
        try:
            t = int(_dt.datetime(2026, int(end[:2]), int(end[2:4]), int(end[4:6] or 0), tzinfo=_dt.timezone.utc).timestamp())
        except ValueError:
            t = 0
        if T0 + 30 * 86400 <= t <= ENDS["1205"]:
            return t
    raise SystemExit(f"SCAN_END={end}: 1130, 1205 or MMDD[HH] in 2026 up to 2026-12-05 20:00")


T1 = min(WINDOWS.get(f"y{int(WINDOW[1:]) + 1}", ENDS["1205"]), ENDS["1205"]) if YEAR_WINDOW else end_time(END)
END_SUFFIX = "" if END == "1130" or YEAR_WINDOW else f"-to{END}"
H = (T1 - T0) // 3600  # 7992 hours for 2026 to 2026-11-30 00:00
EXT_H, EXT_SEED = (T1 - T_2Y) // 3600 - H_2Y, 1_000_000  # F4 hours past the two-year path, and the seed offset there
K0 = (T0 - T_2Y) // 3600  # the crop starts at this hour of the two-year path: 9528 for 2026
WIN = Window(f"y{WINDOW}", T0, H)
ORACLE = os.environ.get("SCAN_ORACLE", "binance")
SHIFT_BP = float(ORACLE[5:]) if ORACLE.startswith("shift") and ORACLE[5:6] in "+-" and ORACLE[6:] else None
if ORACLE not in ("binance", "pyth") and SHIFT_BP is None:
    raise SystemExit(f"SCAN_ORACLE={ORACLE}: binance, pyth or shift<+-bp>")
MIRROR = os.environ.get("SCAN_MIRROR", "0") == "1"
F4_VARIANT = os.environ.get("SCAN_F4", "cascade")
if F4_VARIANT not in F4_VARIANTS:
    raise SystemExit(f"SCAN_F4={F4_VARIANT}: one of {', '.join(F4_VARIANTS)}")
F4_CONFIG = F4_VARIANTS[F4_VARIANT]  # the generator's config, of its own version (None: the generator as it is)


def oracle_for(i: int, S) -> "np.ndarray | None":
    """The oracle feed of path i with per-second series S: None (the series itself) unless SCAN_ORACLE=pyth, then the
    real Pyth feed for the real path (filling its gaps from the filter) and pyth_filter(S) for an F4 path; with
    SCAN_ORACLE=shift<x>, S times exp(x bp) for every path."""
    if SHIFT_BP is not None:
        return S + SHIFT_BP * 1e-4
    if ORACLE != "pyth":
        return None
    syn = pyth_filter(S)
    if i != 0:
        return syn
    real = pyth_log(T0, len(S))
    return np.where(np.isfinite(real), real, syn)
WIN_2Y = Window("2y", T_2Y, H_2Y)

# fxopt axes: pool fields, and the report_lean policy's parameters by index (sim/cbbtc-live-pyth.toml: base_fee,
# capture, fallback_fee, relax_time_s, fast_half_life_s, slow_half_life_s, trend_gate, step_cap, report_lifetime_s)
DON_KEY, RPF_KEY, FAST_KEY, SLOW_KEY, GATE_KEY = ("pool.donation_apy", "pool.reserved_profit_fraction",
                                                 "policy_params.4", "policy_params.5", "policy_params.6")
BASE_FEE_KEY = "policy_params.0"  # the fee floor over which the report capture applies; live 30 bp
# the research reserve (patches/twocrypto-reserve.patch): initial = target spendable headroom, and the gap from which
# it may be spent; live: none
RESERVE_KEY, RESERVE_GAP_KEY = "pool.reserve", "pool.reserve_gap"
# grouped axes, one value setting several parameters (fxopt mapping values; the names only label and order them):
# a single EMA target (fast = slow half-life, s; the trend gate then has no effect), and the live driver with both
# half-lives scaled by a factor (live: 1)
EMA_KEY, EMA_SCALE_KEY = "policy_params.4=5", "policy_params.4x5"
RESERVE_STATIC_KEY = "pool.reserve/static"  # the reserve with a static RPF: spent once, never refilled
# the research policy rate_lean (policies/rate_lean.hpp): params base_fee, capture, fallback_fee, relax_time_s,
# report_lifetime_s, rate_per_hour, smooth_half_life_s, deadband; its axes are named apart from report_lean's
RATE_KEY, SMOOTH_KEY, DEADBAND_KEY = "rate_lean.rate_per_hour", "rate_lean.smooth_half_life_s", "rate_lean.deadband"
RATE_LEAN = {"id": "rate_lean", "header": ROOT / "build/twocrypto-install/include/pools/twocrypto_fx/policies/rate_lean.hpp",
             "names": ["base_fee", "capture", "fallback_fee", "relax_time_s", "report_lifetime_s", "rate_per_hour",
                       "smooth_half_life_s", "deadband"],
             "defaults": [0.003, 0.875, 0.02, 90.0, 5400.0, 0.01, 0.0, 0.0],  # live fee; 1%/h, no smoothing or deadband
             "evaluator": ROOT / "build/curve-fx-arb-harness/build/rate-lean/arb_evaluator_f64"}
# the research policy lag_lean (policies/lag_lean.hpp): report_lean with a base fee that rises while price_scale lags the
# report, from base_fee at a lag of lag_start to lag_base_fee at twice that (lag_start 0: lag_base_fee always, a static
# base fee); params report_lean's nine, then lag_start, lag_base_fee. lag_base_fee = base_fee is report_lean exactly.
LAG_START_KEY, LAG_FEE_KEY = "lag_lean.lag_start", "lag_lean.lag_base_fee"
LAG_LEAN = {"id": "lag_lean", "header": ROOT / "build/twocrypto-install/include/pools/twocrypto_fx/policies/lag_lean.hpp",
            "names": ["base_fee", "capture", "fallback_fee", "relax_time_s", "fast_half_life_s", "slow_half_life_s",
                      "trend_gate", "step_cap", "report_lifetime_s", "lag_start", "lag_base_fee"],
            "defaults": [0.003, 0.875, 0.02, 90.0, 7200.0, 18000.0, 0.0042, 0.003, 5400.0, 0.0, 0.003],  # live
            "evaluator": ROOT / "build/curve-fx-arb-harness/build/lag-lean/arb_evaluator_f64"}
# its grid (scans/lagfee_2026 on F4 and the real tape, scans/gena_112d on Generator A): lag_start 0 is a static base fee
# (report_lean at that fee, bit for bit); 0.01% is nearly static but leaves the arbitrageur's sizing floor at 30 bp, as
# on every lagging row (a control for what the floor alone changes); lag_base_fee 30 bp (live) .. 170 bp
LAG_STARTS = [0.0, 0.0001, 0.01, 0.02, 0.04, 0.06, 0.1]
LAG_FEES = [round(0.003 * 2 ** (k / 2), 7) for k in range(6)]  # 30, 42.4, 60, 84.9, 120, 170 bp
# the research policy vol_lean (policies/vol_lean.hpp): report_lean with a base fee that follows volatility,
# clamp(base_fee (short / ref)^(e / 2), base_min_fee, base_max_fee), short the variance rate of the reports at
# vol_half_life_s, ref a 50%/yr reference (volfee) or the same variance at a 30-day half-life (volfeen: fee-neutral);
# params report_lean's nine, then vol_half_life_s, vol_long_half_life_s, vol_ref, vol_elasticity, base_min_fee,
# base_max_fee. vol_elasticity 0 is report_lean exactly.
VOL_HL_KEY, VOL_HLN_KEY, VOL_E_KEY = "vol_lean.vol_half_life_s", "vol_lean.vol_half_life_s/n30", "vol_lean.vol_elasticity"
# a fee that only rises after a volatility spike: the short variance against its own 30-day level, never below 30 bp
# (base_min_fee = base_fee, so the arbitrageur's sizing floor stays the live one)
VOL_HLU_KEY = "vol_lean.vol_half_life_s/up"
VOL_LEAN = {"id": "vol_lean", "header": ROOT / "build/twocrypto-install/include/pools/twocrypto_fx/policies/vol_lean.hpp",
            "names": ["base_fee", "capture", "fallback_fee", "relax_time_s", "fast_half_life_s", "slow_half_life_s",
                      "trend_gate", "step_cap", "report_lifetime_s", "vol_half_life_s", "vol_long_half_life_s", "vol_ref",
                      "vol_elasticity", "base_min_fee", "base_max_fee"],
            "defaults": [0.003, 0.875, 0.02, 90.0, 7200.0, 18000.0, 0.0042, 0.003, 5400.0,
                         14400.0, 0.0, 0.5, 0.0, 0.0005, 0.015],  # live (elasticity 0)
            "evaluator": ROOT / "build/curve-fx-arb-harness/build/vol-lean/arb_evaluator_f64"}
# its grids: the volatility half-life 1 h .. 7 d x elasticity 0 (live), 0.01 (a control: the fee stays ~30 bp but the
# arbitrageur's sizing floor drops to base_min_fee, as on every other column), 0.5, 1, 1.5, 2
VOL_HLS = [3600, 14400, 43200, 86400, 259200, 604800]
VOL_ES = [0.0, 0.01, 0.5, 1.0, 1.5, 2.0]
VOL_ES_INV = [0.0, -0.01, -0.5, -1.0, -1.5, -2.0]  # the inverse: a higher base fee in calm periods, lower in volatile ones
VOL_HLS_UP = [900, 3600, 14400, 43200, 86400]  # the spike fee: short half-lives, 15 min .. 1 d
# donation x base fee at a fixed RPF (scans/donfee_rpf_2026 on F4, grids dfr<RPF> in scans/gena_112d): one grid per RPF,
# the donation axis carrying it; live is the 0.55% / 30 bp cell of the RPF 0.45 grid
DFR_RPFS = [0.30, 0.45, 0.60, 0.75]
DFR_DONATIONS = [0.0, 0.0015, 0.0035, 0.0055, 0.008]
DFR_BASE_FEES = [round(0.003 * 2 ** (k / 4), 7) for k in range(9)]  # 30, 35.7, 42.4, 50.5, 60, 71.4, 84.9, 100.9, 120 bp
# ... and the wide, finer version (grids dfw<RPF>): donation 0 .. 5% (12, denser near live) x base fee 30 .. 120 bp in
# steps of 2^(1/8) (17), at five RPFs
DFW_RPFS = [0.25, 0.35, 0.45, 0.60, 0.75]
DFW_DONATIONS = [0.0, 0.001, 0.002, 0.0035, 0.0055, 0.008, 0.011, 0.015, 0.02, 0.0275, 0.0375, 0.05]
DFW_BASE_FEES = [round(0.003 * 2 ** (k / 8), 7) for k in range(17)]
DON_RPF_KEYS = {r: f"pool.donation_apy/rpf{int(round(r * 100))}" for r in sorted(set(DFR_RPFS) | set(DFW_RPFS))}
# RPF x base fee at a fixed donation (grids rfd<donation in bp>, scans/donfee_rpf_2026 and scans/gena_112d): RPF 0.30 ..
# 0.70 in steps of 0.025 (17) x base fee 30 .. 120 bp in steps of 2^(1/8) (17), one grid per donation; live is RPF 0.45 /
# 30 bp on rfd55
RFD_DONATIONS = [0.0, 0.0025, 0.0055, 0.011, 0.022, 0.05]
RFD_RPFS = [round(0.30 + 0.025 * k, 4) for k in range(17)]
RFD_BASE_FEES = DFW_BASE_FEES
RPF_DON_KEYS = {d: f"pool.reserved_profit_fraction/don{int(round(d * 1e4))}" for d in RFD_DONATIONS}
VOL_ES_UP = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0]
# the research regime gate (patches/twocrypto-reserve.patch): the reserve is not spent while the short-term variance
# rate of ln price_oracle is at least regime_hot times the long-term one (10-day half-life) unless the move is trending
# (z^2 >= regime_trend > 0). REGIME_OFF as regime_hot: never hot, the reserve ungated.
REGIME_OFF = 1e6
REGIME_HOT_KEY = "pool.regime_hot"                     # alone: needs the short half-life set by the other axis
REGIME_HOT8_KEY = "pool.regime_hot/8h"                 # with an 8 h short half-life
REGIME_TREND1_KEY = "pool.regime_trend/r1"             # the trend override, with a 1% reserve
REGIME_HL1_KEY = "pool.regime_short_hl/r1"             # the short half-life (s), with a 1% reserve
RATE1_KEY = "rate_lean.rate_per_hour/r1"               # rate_lean's speed cap, with a 1% reserve
# the research shock gate (patches/twocrypto-reserve.patch): after a 4 h move of ln price_oracle above shock_k sigma of
# the 10-day variance EMA, the reserve may be spent for shock_follow s (4 h unless set), then not for shock_hold s; with
# shock_quiet = 1 not outside shocks either. A hold of 0 (and shock_quiet 0) never closes: the reserve ungated.
SHOCK_HOLD_KEY = "pool.shock_hold"                     # alone: needs shock_k (and a reserve) from the other axis
SHOCK_HOLD3_KEY = "pool.shock_hold/k3"                 # with shock_k = 3
SHOCK_HOLDQ_KEY = "pool.shock_hold/k3q"                # with shock_k = 3 and shock_quiet = 1 (shocks only)
SHOCK_FOLLOW1_KEY = "pool.shock_follow/r1"             # the follow time (s), with a 1% reserve
SHOCK_K1_KEY = "pool.shock_k/r1"                       # the threshold (sigma), with a 1% reserve
# ... and with gate_static_rpf = 1: while the gate is closed the pool runs the configured RPF (no dynamic refill), so a
# closed pool behaves as the live one
SHOCK_HOLD3S_KEY = "pool.shock_hold/k3s"               # shock_k = 3, static RPF while closed
SHOCK_HOLDQS_KEY = "pool.shock_hold/k3qs"              # shock_k = 3, kept outside shocks too, static RPF while closed
REGIME_HOT8S_KEY = "pool.regime_hot/8hs"               # the volatility gate (8 h), static RPF while closed
# the reserve's refill speed s (patches/twocrypto-reserve.patch): dynamic RPF adds RPF * (1 - s (1 - min(1, level /
# target))) of profit to the floor; 1 is dynamic RPF (an empty reserve takes the whole floor share), 0 never refills
REFILL_KEY = "pool.reserve_refill"
REFILLH_KEY = "pool.reserve_refill/h72"                # with a 72 h hold after 3-sigma shocks, live RPF while held
GROUPED = {EMA_KEY: lambda v: {FAST_KEY: int(v), SLOW_KEY: int(v)},
           EMA_SCALE_KEY: lambda m: {FAST_KEY: int(round(7200 * m)), SLOW_KEY: int(round(18000 * m))},
           RESERVE_STATIC_KEY: lambda r: {RESERVE_KEY: r, "pool.dynamic_rpf": 0},
           RATE_KEY: lambda v: {"policy_params.5": v}, SMOOTH_KEY: lambda v: {"policy_params.6": v},
           DEADBAND_KEY: lambda v: {"policy_params.7": v},
           REGIME_HOT8_KEY: lambda v: {REGIME_HOT_KEY: v, "pool.regime_short_hl": 28800},
           REGIME_TREND1_KEY: lambda v: {"pool.regime_trend": v, RESERVE_KEY: 0.01},
           REGIME_HL1_KEY: lambda v: {"pool.regime_short_hl": int(v), RESERVE_KEY: 0.01},
           RATE1_KEY: lambda v: {"policy_params.5": v, RESERVE_KEY: 0.01},
           SHOCK_HOLD3_KEY: lambda v: {SHOCK_HOLD_KEY: int(v), "pool.shock_k": 3},
           SHOCK_HOLDQ_KEY: lambda v: {SHOCK_HOLD_KEY: int(v), "pool.shock_k": 3, "pool.shock_quiet": 1},
           SHOCK_FOLLOW1_KEY: lambda v: {"pool.shock_follow": int(v), RESERVE_KEY: 0.01},
           SHOCK_K1_KEY: lambda v: {"pool.shock_k": v, RESERVE_KEY: 0.01},
           SHOCK_HOLD3S_KEY: lambda v: {SHOCK_HOLD_KEY: int(v), "pool.shock_k": 3, "pool.gate_static_rpf": 1},
           SHOCK_HOLDQS_KEY: lambda v: {SHOCK_HOLD_KEY: int(v), "pool.shock_k": 3, "pool.shock_quiet": 1,
                                        "pool.gate_static_rpf": 1},
           REGIME_HOT8S_KEY: lambda v: {REGIME_HOT_KEY: v, "pool.regime_short_hl": 28800, "pool.gate_static_rpf": 1},
           REFILLH_KEY: lambda v: {REFILL_KEY: v, SHOCK_HOLD_KEY: 259200, "pool.shock_k": 3, "pool.gate_static_rpf": 1},
           LAG_START_KEY: lambda v: {"policy_params.9": v}, LAG_FEE_KEY: lambda v: {"policy_params.10": v},
           VOL_HL_KEY: lambda v: {"policy_params.9": int(v)},
           VOL_HLN_KEY: lambda v: {"policy_params.9": int(v), "policy_params.10": 2592000},
           VOL_E_KEY: lambda v: {"policy_params.12": v},
           VOL_HLU_KEY: lambda v: {"policy_params.9": int(v), "policy_params.10": 2592000, "policy_params.13": 0.003},
           **{k: (lambda v, r=r: {DON_KEY: v, RPF_KEY: r}) for r, k in DON_RPF_KEYS.items()},
           **{k: (lambda v, d=d: {RPF_KEY: v, DON_KEY: d}) for d, k in RPF_DON_KEYS.items()}}
LIVE_VALUES = {DON_KEY: 0.0055, RPF_KEY: 0.45, FAST_KEY: 7200, SLOW_KEY: 18000, GATE_KEY: 0.0042, BASE_FEE_KEY: 0.003,
               RESERVE_KEY: 0.0,
               RESERVE_GAP_KEY: 0.0, EMA_KEY: 7200, EMA_SCALE_KEY: 1.0, RESERVE_STATIC_KEY: 0.0,
               RATE_KEY: 0.01, SMOOTH_KEY: 0.0, DEADBAND_KEY: 0.0,
               # the regime gate's reference: ungated (with the 1% reserve of its grids, or none: the live pool)
               REGIME_HOT_KEY: REGIME_OFF, REGIME_HOT8_KEY: REGIME_OFF, REGIME_TREND1_KEY: 0.0, REGIME_HL1_KEY: 28800,
               RATE1_KEY: 0.0128,  # rate_lean's: reference values, not a live policy
               # the shock gate's reference: ungated (hold 0), 3 sigma, 4 h follow
               SHOCK_HOLD_KEY: 0, SHOCK_HOLD3_KEY: 0, SHOCK_HOLDQ_KEY: 0, SHOCK_FOLLOW1_KEY: 14400, SHOCK_K1_KEY: 3.0,
               SHOCK_HOLD3S_KEY: 0, SHOCK_HOLDQS_KEY: 0, REGIME_HOT8S_KEY: REGIME_OFF,
               REFILL_KEY: 1.0, REFILLH_KEY: 1.0,  # the refill's reference: dynamic RPF
               LAG_START_KEY: 0.0, LAG_FEE_KEY: 0.003,  # lag_lean: any lag_start with the live 30 bp is live
               VOL_HL_KEY: 14400, VOL_HLN_KEY: 14400, VOL_HLU_KEY: 3600, VOL_E_KEY: 0.0,  # vol_lean: elasticity 0
               **{k: 0.0055 for k in DON_RPF_KEYS.values()},  # the live donation, on every RPF's grid
               **{k: 0.45 for k in RPF_DON_KEYS.values()}}  # the live RPF, on every donation's grid
# EMA_KEY: no live cell (live is 2 h / 5 h)

METRICS = ["yb_apy", "yb_apy_par", "yb_par_valid", "yb_apy_gm", "yb_apy_gm30", "yb_apy_gm60", "yb_apy_gm90",
           "yb_apy_gm60_worst", "yb_final_growth_par", "yb_external_max_drawdown_hourly", "apy", "apy_net",
           "max_7d_rel_price_diff", "max_rel_price_diff", "final_rel_price_diff", "avg_rel_price_diff", "n_rebalances",
           "pool_nav_vs_hold", "xcp_growth_apy", "donated_apy", "tw_avg_pool_fee", "yb_releverage_trades",
           "early_stop_ts", "elapsed_ms",
           # price pressure, max(debt - crvUSD in the pool, 0): needs the patched evaluator (patches/harness-yb-pressure.patch)
           "yb_pressure_frac_avg", "yb_pressure_frac_max", "yb_pressure_signed_frac_avg", "yb_pressure_usd_avg",
           "yb_pressure_time_share",
           # YB equity marked at the market price, in BTC (growth vs holding 1 BTC), and its crvUSD exposure (missing
           # from don_rpf_2026's first, base run: collect leaves them NaN there)
           "yb_external_growth_eth", "yb_exposure_return", "yb_exposure_rms",
           # temporary redemption discount, 1 - market-marked / fundamental value (harness/yb_trd.hpp in the patch):
           # time average of log(1 - TRD), of TRD (clipped at 0 and signed), its maximum and end value
           "yb_trd_log_avg", "yb_trd_avg", "yb_trd_signed_avg", "yb_trd_max", "yb_trd_final",
           # the worst 7-day mean TRD (patches/harness-yb-trd7d.patch; missing from earlier runs)
           "yb_trd_max_7d",
           # the research reserve 1 - lp_xcp_profit / virtual_price (harness/yb_reserve.hpp): time average, minimum,
           # end value, share of time below a quarter of the target, time-average effective RPF
           "pool_reserve_avg", "pool_reserve_min", "pool_reserve_final", "pool_reserve_low_share", "pool_rpf_eff_avg",
           # the share of time a regime gate (volatility or shock) is closed (-1 without one)
           "pool_regime_closed_share",
           # the shocks the shock gate saw (-1 without one)
           "pool_shock_count"]


# lean scan files (SCAN_LEAN=1 for collect.py): only the metrics the explorer, pick.py and the compare scripts read, as
# float32 (7 significant digits); the full set stays in the raw per-path results. For the large grids (LFS budget).
LEAN_METRICS = ["yb_apy", "yb_apy_par", "yb_par_valid", "yb_apy_gm60", "yb_apy_gm60_worst", "yb_trd_log_avg",
                "yb_trd_avg", "yb_trd_max", "yb_trd_max_7d", "yb_trd_final", "yb_pressure_frac_avg",
                "yb_pressure_frac_max", "yb_external_growth_eth", "yb_external_max_drawdown_hourly",
                "max_7d_rel_price_diff", "final_rel_price_diff", "apy", "apy_net", "donated_apy", "n_rebalances",
                "pool_reserve_avg", "pool_reserve_min"]
LEAN = os.environ.get("SCAN_LEAN", "0") == "1"


def lean_metrics(out: dict) -> dict:
    """The metrics a scan file keeps: all of them, or with SCAN_LEAN=1 the LEAN_METRICS as float32."""
    if not LEAN:
        return out
    return {k: out[k].astype(np.float32) for k in LEAN_METRICS if k in out}


def real_price(t: int) -> float:
    """The real BTCUSDT price at time t: the close of the kline of second t - 1 (as windows.Library reads it)."""
    from windows import klines
    close, e0, _ = klines()
    return float(close[t - 1 - e0])


def crop_path(seed: int, p0_2y: float, p0_window: float) -> tuple[np.ndarray, np.ndarray]:
    """Hourly log prices (H + 1) and sigmas (H) of F4 seed `seed` over the window: the two-year continuation cropped
    and rescaled to open at p0_window."""
    config = F4_CONFIG
    out = f4_hourly(T_2Y, H_2Y, p0_2y, seed, "conditional", config)
    logp, sigma = out["logp"], out["sigma"]
    if EXT_H > 0:  # past 2026-11-30: the two years unchanged, then a fresh continuation from where the path ended
        ext = f4_hourly(T_2Y + 3600 * H_2Y, EXT_H, float(np.exp(logp[-1])), EXT_SEED + seed, "conditional", config)
        logp = np.concatenate([logp, ext["logp"][1:] - ext["logp"][0] + logp[-1]])
        sigma = np.concatenate([sigma, ext["sigma"]])
    logp = logp[K0:K0 + H + 1]
    return logp - logp[0] + np.log(p0_window), sigma[K0:K0 + H]


def fresh_path(seed: int, p0_window: float) -> tuple[np.ndarray, np.ndarray]:
    """F4 continued from the real price at the window's start directly (the calendar-year windows; earlier only
    don_rpf_2026's windowing check)."""
    out = f4_hourly(T0, H, p0_window, seed, "conditional", F4_CONFIG)
    return out["logp"], out["sigma"]


def f4_window_path(seed: int, p0_window: float) -> tuple[np.ndarray, np.ndarray]:
    """F4 seed `seed` over the window: fresh from 1 January in a calendar-year window, else cropped from the two-year
    path."""
    return fresh_path(seed, p0_window) if YEAR_WINDOW else crop_path(seed, real_price(T_2Y), p0_window)


@dataclass(frozen=True)
class Grid:
    x_key: str
    x: list
    y_key: str
    y: list


class ScanSpec:
    """A scan directory: its grids (the default one and SCAN_GRID's choice), run ids and results layout."""

    def __init__(self, here: Path, run_prefix: str, grids: dict[str, Grid], default: str, policy: dict | None = None):
        """policy: another compiled policy (e.g. RATE_LEAN: id, header, parameter names, defaults, evaluator) in place
        of the live config's report_lean."""
        self.here, self.run_prefix, self.grids, self.default = Path(here), run_prefix, grids, default
        self.policy = policy
        self.evaluator = Path(policy["evaluator"]) if policy else None
        self.results = self.here / "results"
        self.grid = os.environ.get("SCAN_GRID", default)
        if self.grid not in grids:
            raise SystemExit(f"SCAN_GRID={self.grid}: {self.here.name} has the grids {', '.join(grids)}")
        g = grids[self.grid]
        self.x_key, self.x, self.y_key, self.y = g.x_key, g.x, g.y_key, g.y
        # results/raw<suffix>, results/scan<suffix>.npz: the default grid over 2026 has none
        self.suffix = (("" if self.grid == default else f"-{self.grid}") + ("" if WINDOW == "2026" else f"-{WINDOW}")
                       + END_SUFFIX
                       + ("" if ORACLE == "binance" else f"-{ORACLE}") + ("-mirror" if MIRROR else "")
                       + ("" if F4_VARIANT == "chop" else f"-{F4_VARIANT}"))
        self.raw = Path(os.environ.get("SCAN_RAW", self.results / f"raw{self.suffix}"))
        self.live = (LIVE_VALUES[self.x_key], LIVE_VALUES[self.y_key])

    def run_id(self, i: int) -> str:
        return f"{self.run_prefix}-{WINDOW}-{i:03d}"

    def config(self, tape: Path, feed: Path, template: Path, run_id: str, workers: int,
               evaluator: Path | None = None) -> str:
        """The fxopt config of one path: the live cbBTC config on this window's inputs, with this grid's axes."""
        return self.adapt(config_for(WIN, tape, feed, template, run_id), workers, evaluator)

    def adapt(self, text: str, workers: int, evaluator: Path | None = None) -> str:
        """Any fxopt config text (e.g. sim/cbbtc-live-pyth-to-20261129.toml with absolute paths) with this scan's
        policy, metrics, workers, evaluator and grid axes."""
        lines, section = [], ""
        for line in text.splitlines():
            key = line.split("=")[0].strip()
            if line.startswith("["):
                section = line.strip()
            if self.policy and section == "[compiled_policy]" and key in ("id", "header", "parameter_names"):
                line = {"id": f'id = "{self.policy["id"]}"', "header": f'header = "{self.policy["header"]}"',
                        "parameter_names": "parameter_names = [" + ", ".join(f'"{n}"' for n in self.policy["names"]) + "]"}[key]
            elif self.policy and section == "[candidate.defaults]" and key == "policy_params":
                line = f"policy_params = {self.policy['defaults']}"
            elif key == "evaluator" and evaluator is not None:
                line = f'evaluator = "{evaluator}"'
            elif key == "metric_fields":
                line = "metric_fields = [" + ", ".join(f'"{m}"' for m in METRICS) + "]"
            elif key == "workers":
                line = f"workers = {workers}"
            elif key == "batch_size":
                line = "batch_size = 8"
            lines.append(line)

        def axis(key, values):  # a grouped axis as a list of inline tables
            if key not in GROUPED:
                return f'"{key}" = {values}'
            return f'"{key}" = [' + ", ".join(
                "{ " + ", ".join(f'"{k}" = {u}' for k, u in GROUPED[key](v).items()) + " }" for v in values) + "]"
        lines += ["", "[candidate.axes]", axis(self.x_key, self.x), axis(self.y_key, self.y)]
        return "\n".join(lines) + "\n"
