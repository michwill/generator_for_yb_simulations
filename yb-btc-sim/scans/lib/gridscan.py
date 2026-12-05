"""Grid scans of yb-cbBTC (YieldBasis market 8) on the real tape and 100 F4 variants: the shared definitions. A scan
directory (scans/<name>/) defines its grids in its common.py (a ScanSpec) and keeps its results in its results/.

Windows (SCAN_WINDOW; both end at 2026-11-30 00:00, where the F4 paths end; the kline cache now runs to 2026-12-04 14:00)
  2026     2026-01-01 .. 2026-11-30, 333 days (the default)
  2025-26  2025-01-01 .. 2026-11-30, 698 days: results/raw<grid>-2025-26, results/scan<grid>-2025-26.npz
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
  chop     the generator as it is (post-shock choppiness and breakout drift, enable_post_shock_chop; from commit
           4af1923; the default)
  nochop   the same seeds with enable_post_shock_chop off: the paths every scan before scans/chop_2026 ran on;
           results/raw<...>-nochop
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
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]  # yb-btc-sim
sys.path.insert(0, str(ROOT / "synth"))
from f4_paths import F4OscillatorConfig, f4_hourly  # noqa: E402
from windows import Library, Window, config_for, downscale, pyth_filter, pyth_log, write_inputs  # noqa: E402

T_2Y, H_2Y = 1732924800, 17520  # the two-year window of REPORT.md section 6: 2024-11-30 .. 2026-11-30
WINDOWS = {"2026": 1767225600, "2025-26": 1735689600}  # start: 2026-01-01 / 2025-01-01 00:00 UTC
WINDOW = os.environ.get("SCAN_WINDOW", "2026")
T0 = WINDOWS[WINDOW]
H = (T_2Y + 3600 * H_2Y - T0) // 3600  # to 2026-11-30 00:00 (the end of the F4 paths): 7992 hours for 2026
K0 = (T0 - T_2Y) // 3600  # the crop starts at this hour of the two-year path: 9528 for 2026
WIN = Window(f"y{WINDOW}", T0, H)
ORACLE = os.environ.get("SCAN_ORACLE", "binance")
SHIFT_BP = float(ORACLE[5:]) if ORACLE.startswith("shift") and ORACLE[5:6] in "+-" and ORACLE[6:] else None
if ORACLE not in ("binance", "pyth") and SHIFT_BP is None:
    raise SystemExit(f"SCAN_ORACLE={ORACLE}: binance, pyth or shift<+-bp>")
MIRROR = os.environ.get("SCAN_MIRROR", "0") == "1"
F4_VARIANT = os.environ.get("SCAN_F4", "chop")
if F4_VARIANT not in ("chop", "nochop"):
    raise SystemExit(f"SCAN_F4={F4_VARIANT}: chop or nochop")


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
           REFILLH_KEY: lambda v: {REFILL_KEY: v, SHOCK_HOLD_KEY: 259200, "pool.shock_k": 3, "pool.gate_static_rpf": 1}}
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
               REFILL_KEY: 1.0, REFILLH_KEY: 1.0}  # the refill's reference: dynamic RPF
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
           # the research reserve 1 - lp_xcp_profit / virtual_price (harness/yb_reserve.hpp): time average, minimum,
           # end value, share of time below a quarter of the target, time-average effective RPF
           "pool_reserve_avg", "pool_reserve_min", "pool_reserve_final", "pool_reserve_low_share", "pool_rpf_eff_avg",
           # the share of time a regime gate (volatility or shock) is closed (-1 without one)
           "pool_regime_closed_share",
           # the shocks the shock gate saw (-1 without one)
           "pool_shock_count"]


def real_price(t: int) -> float:
    """The real BTCUSDT price at time t: the close of the kline of second t - 1 (as windows.Library reads it)."""
    from windows import CACHE, E0, E1
    return float(np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))[t - 1 - E0])


def crop_path(seed: int, p0_2y: float, p0_window: float) -> tuple[np.ndarray, np.ndarray]:
    """Hourly log prices (H + 1) and sigmas (H) of F4 seed `seed` over the window: the two-year continuation cropped
    and rescaled to open at p0_window."""
    config = None if F4_VARIANT == "chop" else replace(F4OscillatorConfig(), enable_post_shock_chop=False)
    out = f4_hourly(T_2Y, H_2Y, p0_2y, seed, "conditional", config)
    logp = out["logp"][K0:K0 + H + 1]
    return logp - logp[0] + np.log(p0_window), out["sigma"][K0:K0 + H]


def fresh_path(seed: int, p0_window: float) -> tuple[np.ndarray, np.ndarray]:
    """F4 continued from the real price at the window's start directly (for don_rpf_2026's windowing check only)."""
    out = f4_hourly(T0, H, p0_window, seed, "conditional")
    return out["logp"], out["sigma"]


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
