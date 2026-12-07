"""Interactive view of a grid scan (a scan directory's results/scan*.npz, from its collect.py), for any two axes:
donation and RPF, the driver's half-lives and trend gate, ... (log scales for the driver's geometric grids). Each scan
directory's explore.py calls main() with its results and default scan; --scan picks another one (NAME:
results/scan-NAME.npz) or a file.

  uv run python scans/<scan>/explore.py                        # window with controls; click a cell to inspect it
  uv run python scans/<scan>/explore.py --save out.png --metric yb_apy_par_adj --rate 0.2 --pct 10
  uv run python scans/<scan>/explore.py --save out.png --stat worst --pct 10    # mean of the worst 10%
  uv run python scans/<scan>/explore.py --save out.png --metric yb_apy_par --gap 1500 --share 0.9 --stat median

Metrics
  yb_apy_trd_adj  yb_apy_trd net of the price-pressure cost (as yb_apy_par_adj): the default when the scan has TRD
  yb_apy_trd      the fundamental YB APR with the final value discounted by the time-geometric mean of 1 - TRD over
                  the year, TRD (temporary redemption discount) = 1 - market-marked / fundamental value of the
                  position, hourly: expm1(log1p(yb_apy_par) + yb_trd_log_avg * 365 / days of the window) (scans
                  run with the TRD evaluator). A soft penalty for the time away from price_scale, in place of a mask
  yb_apy_par_adj  the fundamental YB APR (yb_apy_par) net of the price-pressure cost: incentives paid at `rate` per year
                  on max(debt - crvUSD in the pool, 0), measured hourly as a share of the YB value
                  (yb_pressure_frac_avg): expm1(log1p(yb_apy_par) - rate * yb_pressure_frac_avg)
  yb_market_apy   the YB equity marked at the market price (pool balances at the CEX price, less the debt), in BTC:
                  its return over holding BTC, annualised (yb_external_growth_eth; not in the first base run). It charges a
                  pool that does not follow the price in both directions, not only when debt exceeds its crvUSD
  yb_cost         the costs yb_apy_trd_adj charges, as a positive rate per year: the TRD term (-yb_trd_log_avg * 365 /
                  days) plus `rate` times the pressure share. With --tail it filters cells (below)
  yb_trd_avg / _max   TRD (clipped at 0): time average / maximum over the year
  yb_trd_max_7d   the worst 7-day mean TRD (patches/harness-yb-trd7d.patch; not in earlier runs): the TRD mask's measure
  yb_pressure_frac_avg / _max   that pressure as a share of the YB value: time average / maximum over the year
  pool_reserve_avg / _min   the research reserve (scans/reserve_2026): its level, time average / lowest
  the others as fxopt reports them
Panels
  A  the real tape of the window: the metric, grey where the real run fails the mask
  B  F4 variants of the window: a statistic of the metric over the paths, grey where fewer than `share` of them pass. The
     statistic is the percentile x: the value that x% of the paths fall below (x = 50: the median), which counts the
     paths beyond it but not how far beyond; the mean of the worst x% of the paths (lowest values, highest for the
     pressure, drawdown and gap metrics), which does; or the mean of all of them
     A and B share one colour scale (--cmap, default jet): low/negative blue, high red, zero mid-map when in range
  C  the share of F4 paths that pass the mask, the contour marking the required share; with no mask and an APR
     metric, the share of F4 paths below zero (the chance that the year loses money)
  D  the selected cell (default: the live one): the metric on every F4 path, the real value and the statistic
Tail filter (--tail, slider "tail cap"; 0 = off): a cell is shown in B only if the mean yb_cost of its worst --tail-q%
of generator paths is at most --tail % of the star cell's (or --tail-abs, an absolute cap per year); C then shows
that tail cost with the cap as a contour. With
--metric yb_apy --stat mean, B is the mean APR of the cells that keep the tail cost under the cap.
Generator A scans (scans/gena_112d): the generator paths are its seeds, and A shows the mean over the real windows.
The mask is optional (gap threshold 0 = off). It is fxopt's heatmap mask, applied per path:
max_7d_rel_price_diff <= gap threshold, optionally |final_rel_price_diff| <= final threshold. The TRD mask (--trd, slider
"7d TRD thr"; 0 = off) applies per path too: yb_trd_max_7d (the worst 7-day mean TRD) <= the threshold. Unlike the price
gap it counts only the discount holders take, not a lag on the way up; cells are shown where at least `share` of the paths
pass every mask in use. Paths without a valid
value (yb_par_valid == 0 for the par metrics) are left out of every statistic.
"Over": the statistic over all paths (default) or over the passing paths only.
"""

from __future__ import annotations

import argparse
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gridscan import (BASE_FEE_KEY, RATE1_KEY, REGIME_HL1_KEY, REGIME_HOT8_KEY, REGIME_HOT_KEY, REGIME_OFF,  # noqa: E402
                      REGIME_TREND1_KEY, DON_KEY, EMA_KEY, EMA_SCALE_KEY, FAST_KEY, GATE_KEY, LIVE_VALUES as LIVE, RESERVE_GAP_KEY,  # noqa: E402
                      RESERVE_KEY, RESERVE_STATIC_KEY, RPF_KEY, SLOW_KEY, RATE_KEY, SMOOTH_KEY, DEADBAND_KEY,
                      SHOCK_FOLLOW1_KEY, SHOCK_HOLD3_KEY, SHOCK_HOLD_KEY, SHOCK_HOLDQ_KEY, SHOCK_K1_KEY,
                      SHOCK_HOLD3S_KEY, SHOCK_HOLDQS_KEY, REGIME_HOT8S_KEY, REFILL_KEY, REFILLH_KEY, LAG_START_KEY,
                      LAG_FEE_KEY, VOL_E_KEY, VOL_HL_KEY, VOL_HLN_KEY, VOL_HLU_KEY, DON_RPF_KEYS, RPF_DON_KEYS)

ADJ = "yb_apy_par_adj"
MKT = "yb_market_apy"  # derived from yb_external_growth_eth: YB equity marked at the market price, return over BTC
TRD = "yb_apy_trd"  # yb_apy_par with the final value times the time-geometric mean of 1 - TRD (yb_trd_log_avg)
TRD_ADJ = "yb_apy_trd_adj"  # that, net of the pressure cost
COST = "yb_cost"  # the costs TRD_ADJ charges, as a positive rate per year: TRD term + rate x pressure
T0_2026, HOURS_2026 = 1767225600, 7992  # the window of scans saved without one (2026-01-01 .. 2026-11-30, 333 days)
METRICS = [TRD_ADJ, TRD, ADJ, MKT, COST, "yb_apy_par", "yb_trd_avg", "yb_trd_max", "yb_trd_max_7d", "yb_pressure_frac_avg",
           "yb_pressure_frac_max", "pool_reserve_avg", "pool_reserve_min", "yb_apy", "yb_apy_gm60", "yb_apy_gm60_worst",
           "apy_net", "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff"]
LABELS = {TRD_ADJ: "par x GM(1-TRD) - pressure", COST: "cost: TRD + pressure, /yr", TRD: "yb_apy_par x GM(1-TRD)",
          ADJ: "yb_apy_par - pressure cost", MKT: "market-marked APR vs BTC", "yb_trd_avg": "TRD, avg",
          "yb_trd_max": "TRD, max", "yb_trd_max_7d": "TRD, worst 7-day mean", "yb_pressure_frac_avg": "pressure / YB value, avg",
          "yb_pressure_frac_max": "pressure / YB value, max", "pool_reserve_avg": "reserve level, avg",
          "pool_reserve_min": "reserve level, min"}
LOWER_IS_BETTER = {COST, "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "yb_pressure_frac_avg",
                   "yb_pressure_frac_max", "yb_trd_avg", "yb_trd_max", "yb_trd_max_7d"}
INCENTIVES = {ADJ, TRD_ADJ, COST}  # metrics that charge the pressure at the incentive rate
STATS = {"median": lambda a: np.nanmedian(a, axis=0), "mean": lambda a: np.nanmean(a, axis=0),
         "p10": lambda a: np.nanpercentile(a, 10, axis=0), "p25": lambda a: np.nanpercentile(a, 25, axis=0),
         "p75": lambda a: np.nanpercentile(a, 75, axis=0)}  # used by frontier.py
PCT_ALIASES = {"median": 50.0, "p10": 10.0, "p25": 25.0, "p75": 75.0}
STAT_LABELS = {"percentile": "percentile", "worst": "mean of worst x%", "mean": "mean"}
PCT_LABEL = {"percentile": "percentile\n(% below)", "worst": "worst x%\n(averaged)"}


class Axis:
    """A grid axis for display: its label, the coordinate it is drawn at (linear, or log2 for the driver's geometric
    grids, so every grid is uniform where it is drawn), tick labels in its own units and a cell format."""
    INFO = {  # key: (label, plot coordinate, log2 axis: tick values in the label's units, cell format)
        DON_KEY: ("donation APY, %", lambda v: v * 100, None, lambda v: f"{v:.2%}"),
        RPF_KEY: ("RPF", lambda v: v, None, lambda v: f"{v:.2f}"),
        FAST_KEY: ("fast EMA half-life, h (log scale)", lambda v: np.log2(v / 3600), [0.25, 0.5, 1, 2, 4],
                   lambda v: f"{v / 3600:.2f} h"),
        SLOW_KEY: ("slow EMA half-life, h (log scale)", lambda v: np.log2(v / 3600), [0.5, 1, 2, 4, 8, 16],
                   lambda v: f"{v / 3600:.2f} h"),
        GATE_KEY: ("trend gate, bp (log scale)", lambda v: np.log2(v * 1e4), [5, 10, 20, 50, 100, 200, 500],
                   lambda v: f"{v * 1e4:.0f} bp"),
        EMA_KEY: ("EMA half-life (fast = slow), h (log scale)", lambda v: np.log2(v / 3600),
                  [0.25, 1, 4, 16, 64], lambda v: f"{v / 3600:.3g} h"),
        EMA_SCALE_KEY: ("driver half-lives x (live 2 h / 5 h), log scale", lambda v: np.log2(v),
                        [0.25, 0.5, 1, 2, 4, 8, 16, 32], lambda v: f"x{v:g}"),
        BASE_FEE_KEY: ("base fee, bp (log scale)", lambda v: np.log2(v * 1e4), [10, 15, 20, 30, 50, 70, 100],
                       lambda v: f"{v * 1e4:.3g} bp"),
        RESERVE_KEY: ("reserve, % of LP value", lambda v: v * 100, None, lambda v: f"{v:.1%}"),
        RESERVE_STATIC_KEY: ("reserve, not refilled, % of LP value", lambda v: v * 100, None, lambda v: f"{v:.1%}"),
        RATE_KEY: ("price_scale speed cap, %/h (log scale)", lambda v: np.log2(v * 100), [0.02, 0.1, 0.5, 2, 10],
                   lambda v: f"{v * 100:.3g}%/h"),
        SMOOTH_KEY: ("target smoothing half-life, h (log scale)", lambda v: np.log2(v / 3600), [0.1, 0.5, 2, 8],
                     lambda v: f"{v / 3600:.2g} h"),
        DEADBAND_KEY: ("deadband, % (log scale)", lambda v: np.log2(v * 100), [0.1, 0.5, 2, 8], lambda v: f"{v:.2%}"),
        # the regime gate: "off" (REGIME_OFF, never hot) drawn one step past 4x / 16
        REGIME_HOT_KEY: ("gate closes at short/long variance >=, x (log scale; 8 = off)",
                         lambda v: np.log2(np.where(v >= REGIME_OFF, 8, v)), [0.5, 1, 2, 4, 8],
                         lambda v: "off" if v >= REGIME_OFF else f"{v:.2g}x"),
        REGIME_HOT8_KEY: ("gate closes at short/long variance >=, x (log scale; 8 = off)",
                          lambda v: np.log2(np.where(v >= REGIME_OFF, 8, v)), [0.5, 1, 2, 4, 8],
                          lambda v: "off" if v >= REGIME_OFF else f"{v:.2g}x"),
        REGIME_TREND1_KEY: ("trend override z^2 >= (log scale; 0.5 = none), 1% reserve",
                            lambda v: np.log2(np.where(v <= 0, 0.5, v)), [0.5, 1, 2, 4, 8, 16],
                            lambda v: "none" if v <= 0 else f"{v:g}"),
        REGIME_HL1_KEY: ("short variance half-life, h (log scale), 1% reserve", lambda v: np.log2(v / 3600),
                         [2, 4, 8, 16, 32], lambda v: f"{v / 3600:g} h"),
        RATE1_KEY: ("price_scale speed cap, %/h (log scale), 1% reserve", lambda v: np.log2(v * 100),
                    [0.05, 0.2, 1, 5], lambda v: f"{v * 100:.3g}%/h"),
        # the shock gate: the hold after a shock (0: never closed, the reserve ungated), follow time, threshold
        SHOCK_HOLD_KEY: ("hold after a shock, h", lambda v: v / 3600, None, lambda v: "none" if v <= 0 else f"{v / 3600:g} h"),
        SHOCK_HOLD3_KEY: ("hold after a 3-sigma shock, h", lambda v: v / 3600, None, lambda v: "none" if v <= 0 else f"{v / 3600:g} h"),
        SHOCK_HOLDQ_KEY: ("hold after a 3-sigma shock, h; closed outside shocks too", lambda v: v / 3600, None, lambda v: "none" if v <= 0 else f"{v / 3600:g} h"),
        SHOCK_HOLD3S_KEY: ("hold after a 3-sigma shock, h; live RPF while held", lambda v: v / 3600, None, lambda v: "none" if v <= 0 else f"{v / 3600:g} h"),
        SHOCK_HOLDQS_KEY: ("hold after a 3-sigma shock, h; kept outside shocks too, live RPF while kept", lambda v: v / 3600, None, lambda v: "none" if v <= 0 else f"{v / 3600:g} h"),
        REGIME_HOT8S_KEY: ("gate closes at short/long variance >=, x (log scale; 8 = off); live RPF while closed",
                           lambda v: np.log2(np.where(v >= REGIME_OFF, 8, v)), [0.5, 1, 2, 4, 8],
                           lambda v: "off" if v >= REGIME_OFF else f"{v:.2g}x"),
        REFILL_KEY: ("refill speed (log scale; 1 = dynamic RPF, 0.001 = never)", lambda v: np.log10(np.maximum(v, 1e-3)),
                     [0.001, 0.01, 0.1, 1], lambda v: "never" if v <= 0 else f"{v:g}"),
        REFILLH_KEY: ("refill speed (log scale; 1 = dynamic RPF, 0.001 = never), 72 h hold after shocks",
                      lambda v: np.log10(np.maximum(v, 1e-3)), [0.001, 0.01, 0.1, 1], lambda v: "never" if v <= 0 else f"{v:g}"),
        SHOCK_FOLLOW1_KEY: ("follow after a shock, h, 1% reserve", lambda v: v / 3600, None, lambda v: f"{v / 3600:g} h"),
        SHOCK_K1_KEY: ("shock threshold, sigma of 4 h, 1% reserve", lambda v: v, None, lambda v: f"{v:g} sigma"),
        LAG_START_KEY: ("lag of price_scale where the fee starts rising, % (static: always the lag fee)", lambda v: v * 100,
                        None, lambda v: "static" if v <= 0 else f"{v * 100:g}%"),
        LAG_FEE_KEY: ("base fee at twice that lag, bp (log scale)", lambda v: np.log2(v * 1e4), [30, 50, 70, 100, 150],
                      lambda v: f"{v * 1e4:.3g} bp"),
        VOL_HL_KEY: ("volatility half-life, h (log scale); reference 50%/yr", lambda v: np.log2(v / 3600),
                     [1, 4, 12, 24, 72, 168], lambda v: f"{v / 3600:g} h"),
        VOL_HLN_KEY: ("volatility half-life, h (log scale); reference: its own 30-day level", lambda v: np.log2(v / 3600),
                      [1, 4, 12, 24, 72, 168], lambda v: f"{v / 3600:g} h"),
        VOL_HLU_KEY: ("spike fee: volatility half-life, h (log scale); vs its 30-day level, never below 30 bp",
                      lambda v: np.log2(v / 3600), [0.25, 1, 4, 12, 24], lambda v: f"{v / 3600:g} h"),
        VOL_E_KEY: ("base fee elasticity to volatility (0 = live)", lambda v: v, None, lambda v: f"e {v:g}"),
        RESERVE_GAP_KEY: ("reserve gap, % (log scale)", lambda v: np.log2(v * 100), [0.5, 1, 2, 4, 8, 16, 32],
                          lambda v: f"{v:.1%}"),
    }

    # "index": drawn at the grid index (uneven grids), every value labelled
    INFO.update({k: (f"donation APY, % (RPF {r:.2f})", "index", None, lambda v: f"{v * 100:g}")
                 for r, k in DON_RPF_KEYS.items()})
    INFO.update({k: (f"RPF (donation {d:.2%})", lambda v: v, None, lambda v: f"{v:.3g}") for d, k in RPF_DON_KEYS.items()})

    def __init__(self, key: str, values: np.ndarray):
        self.key, self.values = key, np.asarray(values, dtype=float)
        self.label, to_plot, self.ticks, self.fmt = self.INFO[key]
        self.index = isinstance(to_plot, str) and to_plot == "index"
        self.at = np.arange(len(self.values), dtype=float) if self.index else np.asarray(to_plot(self.values), dtype=float)

    def format_ticks(self, axis) -> None:
        if self.index:  # an uneven grid drawn at its indices: every value labelled
            axis.set_ticks(self.at, [self.fmt(v) for v in self.values], fontsize=7)
            return
        if self.ticks is not None:  # log2 axis: ticks at round values of the label's units
            axis.set_ticks(np.log2(self.ticks), [f"{t:g}" for t in self.ticks])
            axis.set_minor_locator(__import__("matplotlib").ticker.NullLocator())
INK, INK2, MUTED, SURFACE, REAL, GEN = "#191919", "#666666", "#b9b8b3", "#ffffff", "#257de0", "#f47230"


def worst_mean(a: np.ndarray, pct: float, lower_better: bool = False) -> np.ndarray:
    """Mean over the worst pct% of the paths (axis 0) in each cell: the lowest values, or the highest when lower is
    better. At least one path; NaN paths are left out; pct = 100 gives the mean."""
    s = np.sort(-a if lower_better else a, axis=0)  # NaN sorts last
    n = np.isfinite(s).sum(axis=0)
    k = np.clip(np.rint(n * pct / 100).astype(int), 1, None)
    c = np.cumsum(np.where(np.isfinite(s), s, 0.0), axis=0)
    out = np.take_along_axis(c, np.minimum(k, len(s))[None] - 1, axis=0)[0] / k
    out = np.where(n > 0, out, np.nan)
    return -out if lower_better else out


def summarize(a: np.ndarray, stat: str, pct: float, lower_better: bool = False) -> np.ndarray:
    """The statistic over paths (axis 0), NaN-aware: 'mean'; 'percentile' pct (0..100), the value pct% of the paths
    fall below; or 'worst', the mean of the worst pct% of the paths."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN cells stay NaN
        if stat == "mean":
            return np.nanmean(a, axis=0)
        if stat == "worst":
            return worst_mean(a, pct, lower_better)
        return np.nanpercentile(a, pct, axis=0)


def stat_name(stat: str, pct: float) -> str:
    if stat == "mean":
        return "mean"
    if stat == "worst":
        return f"mean of the worst {pct:g}%"
    return "median" if pct == 50 else f"p{pct:g} ({pct:g}% of paths below)"


class Scan:
    def __init__(self, path: Path):
        z = np.load(path)
        self.ids = z["ids"]
        if "x_name" in z.files:
            self.x, self.y = Axis(str(z["x_name"]), z["x"]), Axis(str(z["y_name"]), z["y"])
        else:  # scans collected before the axes were stored: donation x RPF
            self.x, self.y = Axis(DON_KEY, z["donation"]), Axis(RPF_KEY, z["rpf"])
        self.don, self.rpf = self.x.values, self.y.values  # the first and second axes (donation and RPF but for ema)
        self.m = {k: z[k] for k in z.files
                  if k not in ("ids", "donation", "rpf", "x", "y", "x_name", "y_name", "status", "t0", "hours", "lean")}
        # the window: for annualising the market mark and the TRD discount as the harness does its APRs
        self.t0 = int(z["t0"]) if "t0" in z.files else T0_2026
        self.days = (int(z["hours"]) if "hours" in z.files else HOURS_2026) / 24
        a, b = (datetime.fromtimestamp(t, timezone.utc) for t in (self.t0, self.t0 + 86400 * self.days))
        self.span = f"{a:%Y-%m-%d} .. {b:%Y-%m-%d}"
        self.name = f"{a.year}" if a.year == b.year else f"{a.year}-{b:%y}"  # 2026, 2025-26
        if "seed" in z.files:  # Generator A (scans/gena_112d): seeds >= 0, and one real window per start (seed -1)
            self.f4, self.reals, self.real = np.where(z["seed"] >= 0)[0], np.where(z["seed"] < 0)[0], None
            self.gen_name = "Generator A"
            self.m = {k: v for k, v in self.m.items() if k not in ("seed", "start_index", "starts")}
        else:
            self.real = int(np.where(self.ids == 0)[0][0]) if 0 in self.ids else None
            self.f4, self.reals, self.gen_name = np.where(self.ids > 0)[0], None, "F4"
        self.live = (int(np.argmin(np.abs(self.x.values - LIVE[self.x.key]))),
                     int(np.argmin(np.abs(self.y.values - LIVE[self.y.key]))))
        self.pressure = "yb_pressure_frac_avg" in self.m
        self.market = "yb_external_growth_eth" in self.m and np.isfinite(self.m["yb_external_growth_eth"]).any()
        self.trd = "yb_trd_log_avg" in self.m and np.isfinite(self.m["yb_trd_log_avg"]).any()
        derived = {ADJ: self.pressure, MKT: self.market, TRD: self.trd, TRD_ADJ: self.trd and self.pressure,
                   COST: self.trd and self.pressure}
        self.metrics = [k for k in METRICS if derived.get(k, k in self.m and np.isfinite(self.m[k]).any())]

    def values(self, metric: str, rate: float) -> np.ndarray:
        if metric == ADJ:
            return np.expm1(np.log1p(self.m["yb_apy_par"]) - rate * self.m["yb_pressure_frac_avg"])
        if metric in (TRD, TRD_ADJ):  # the final value times GM(1 - TRD), a one-off discount over the window
            lg = np.log1p(self.m["yb_apy_par"]) + self.m["yb_trd_log_avg"] * 365 / self.days
            return np.expm1(lg - rate * self.m["yb_pressure_frac_avg"] if metric == TRD_ADJ else lg)
        if metric == COST:  # the TRD term and the pressure incentives, as a positive cost per year
            return -self.m["yb_trd_log_avg"] * 365 / self.days + rate * self.m["yb_pressure_frac_avg"]
        if metric == MKT:  # equity at or below zero: a total loss
            g = self.m["yb_external_growth_eth"]
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(g > 0, np.expm1(np.log(np.where(g > 0, g, 1.0)) * 365 / self.days),
                                np.where(np.isfinite(g), -1.0, np.nan))
        return self.m[metric]

    def valid(self, metric: str, rate: float) -> np.ndarray:
        ok = np.isfinite(self.values(metric, rate))
        if (metric.startswith("yb_apy_par") or metric in (ADJ, TRD, TRD_ADJ)) and "yb_par_valid" in self.m:
            ok &= self.m["yb_par_valid"] == 1
        if metric in INCENTIVES or metric.startswith("yb_pressure"):
            ok &= self.m["yb_pressure_frac_avg"] >= 0
        if metric in (TRD, TRD_ADJ, COST) or metric.startswith("yb_trd"):
            ok &= self.m["yb_trd_log_avg"] <= 0  # 1.0: no samples
        return ok

    def passes(self, metric: str, gap_bps: float, final_bps: float, rate: float = 0.2, trd_pct: float = 0.0) -> np.ndarray:
        ok = self.valid(metric, rate)
        if trd_pct > 0:  # the TRD mask: worst 7-day mean TRD at most trd_pct %
            if "yb_trd_max_7d" not in self.m or not np.isfinite(self.m["yb_trd_max_7d"]).any():
                raise SystemExit("this scan has no yb_trd_max_7d (run before patches/harness-yb-trd7d.patch)")
            ok &= (self.m["yb_trd_max_7d"] >= 0) & (self.m["yb_trd_max_7d"] <= trd_pct / 100)
        if gap_bps > 0:
            ok &= self.m["max_7d_rel_price_diff"] <= gap_bps / 1e4
        if final_bps > 0:
            ok &= np.abs(self.m["final_rel_price_diff"]) <= final_bps / 1e4
        return ok

    def tail_cost(self, rate: float, q: float) -> np.ndarray:
        """Per cell: the mean yb_cost of the worst q% of generator paths (the highest costs)."""
        c = np.where(self.valid(COST, rate), self.values(COST, rate), np.nan)[self.f4]
        return worst_mean(c, q, lower_better=True)

    def real_view(self, v: np.ndarray, ok: np.ndarray):
        """The real tape's value per cell (NaN where it fails the mask), or for Generator A the mean over the real
        windows that pass."""
        if self.reals is not None:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                return np.nanmean(np.where(ok[self.reals], v[self.reals], np.nan), axis=0)
        return np.where(ok[self.real], v[self.real], np.nan) if self.real is not None else None

    def view(self, metric: str, stat: str, pct: float, gap_bps: float, share: float, final_bps: float, over: str,
             rate: float, tail: float = 0.0, tail_q: float = 10.0, tail_abs: float = 0.0, trd_pct: float = 0.0):
        v = self.values(metric, rate)
        good = self.valid(metric, rate)
        ok = self.passes(metric, gap_bps, final_bps, rate, trd_pct)
        f4v = v[self.f4]
        pass_share = ok[self.f4].mean(axis=0)
        agg = summarize(np.where((ok if over == "passing" else good)[self.f4], f4v, np.nan), stat, pct,
                        metric in LOWER_IS_BETTER)
        shown = np.where(pass_share >= share - 1e-12, agg, np.nan)
        if (tail > 0 or tail_abs > 0) and self.trd and self.pressure:  # the tail filter: worst-q% cost under the cap
            tc = self.tail_cost(rate, tail_q)
            cap = tail_abs if tail_abs > 0 else tail / 100 * tc[self.live]
            shown = np.where(tc <= cap + 1e-12, shown, np.nan)
        return shown, agg, pass_share, self.real_view(v, ok)


def build(scan: Scan, args, interactive: bool):
    import matplotlib
    if not interactive:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.widgets import RadioButtons, Slider

    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 9.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})
    fig = plt.figure(figsize=(15, 9.6) if interactive else (15, 5.4))

    def heat(spec):
        """A heatmap axes with its own colorbar axes beside it. Both are made once; every redraw clears and refills
        them, so no axes are ever removed (removing a colorbar after clearing its parent fails in matplotlib 3.11)."""
        sub = spec.subgridspec(1, 2, width_ratios=[1, 0.05], wspace=0.06)
        return fig.add_subplot(sub[0, 0]), fig.add_subplot(sub[0, 1])

    if interactive:
        gs = fig.add_gridspec(2, 4, height_ratios=[1, 0.72], width_ratios=[1, 1, 1, 0.85], hspace=0.42, wspace=0.42,
                              left=0.05, right=0.98, top=0.90, bottom=0.06)
        (axA, cA), (axB, cB), (axC, cC) = (heat(gs[0, k]) for k in range(3))
        axD = fig.add_subplot(gs[1, 0:2])
        ctrl = gs[:, 3].subgridspec(15, 1, hspace=0.75)
    else:
        gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.05], wspace=0.45, left=0.05, right=0.98, top=0.84,
                              bottom=0.12)
        (axA, cA), (axB, cB), (axC, cC) = (heat(gs[0, k]) for k in range(3))
        axD = fig.add_subplot(gs[0, 3])
    cax = {axA: cA, axB: cB, axC: cC}
    d, r = scan.x.at, scan.y.at  # drawing coordinates, uniform on every grid
    dd, dr = d[1] - d[0], r[1] - r[0]
    fx, fy = scan.x.fmt, scan.y.fmt
    extent = [d[0] - dd / 2, d[-1] + dd / 2, r[0] - dr / 2, r[-1] + dr / 2]
    state = {"metric": args.metric, "stat": args.stat, "pct": args.pct, "rate": args.rate, "gap": args.gap,
             "share": args.share, "final": args.final, "over": args.over, "cell": scan.live,
             "cmap": getattr(args, "cmap", "jet"), "tail": getattr(args, "tail", 0.0), "tail_q": getattr(args, "tail_q", 10.0),
             "tail_abs": getattr(args, "tail_abs", 0.0), "trd": getattr(args, "trd", 0.0)}
    G = scan.gen_name

    def draw():
        for ax in (axA, axB, axC, axD, cA, cB, cC):
            ax.clear()
        mtr, rate = state["metric"], state["rate"]
        shown, agg, share, real = scan.view(mtr, state["stat"], state["pct"], state["gap"], state["share"],
                                            state["final"], state["over"], rate, state["tail"], state["tail_q"],
                                            state["tail_abs"], state["trd"])
        tailed = (state["tail"] > 0 or state["tail_abs"] > 0) and scan.trd and scan.pressure
        allv = np.concatenate([agg[np.isfinite(agg)].ravel()] + ([real[np.isfinite(real)].ravel()] if real is not None else []))
        lo, hi = (np.percentile(allv, [2, 98]) if allv.size else (0, 1))
        lower_better = mtr in LOWER_IS_BETTER
        # low -> blue, high -> red (jet by default); when the range spans zero, zero sits at the middle of the map
        cmap = plt.get_cmap(state["cmap"]).copy()
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi and not lower_better else matplotlib.colors.Normalize(lo, hi)
        cmap.set_bad("#d6d5d0")  # masked cells: grey, outside the map's colours
        sname = stat_name(state["stat"], state["pct"])
        rtitle = (f"A. Real windows (mean of {len(scan.reals)})" if scan.reals is not None else f"A. Real {scan.name} tape")
        for ax, data, title in [(axA, real, rtitle),
                                (axB, shown, f"B. {G}, {len(scan.f4)} paths: {sname}"
                                             f"{', passing only' if state['over'] == 'passing' else ''}"
                                             f"{', tail cap' if tailed else ''}")]:
            if data is None:
                ax.set_title(title + " (not run)")
                cax[ax].set_axis_off()
                continue
            cax[ax].set_axis_on()
            im = ax.imshow(data.T, origin="lower", extent=extent, aspect="auto", cmap=cmap, norm=norm,
                           interpolation="nearest")
            if np.isfinite(data).any():
                bi = np.unravel_index(np.nanargmax(data if not lower_better else -data), data.shape)
                for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):  # black ring with a white halo: visible on any colour
                    ax.plot(d[bi[0]], r[bi[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
                title += f"\nbest {fx(scan.x.values[bi[0]])} / {fy(scan.y.values[bi[1]])}: {data[bi]:.2%}"
            ax.set_title(title)
            fig.colorbar(im, cax=cax[ax], format=matplotlib.ticker.PercentFormatter(1.0, decimals=1))
        masked = state["gap"] > 0 or state["final"] > 0 or state["trd"] > 0
        if tailed and not masked:  # the tail cost per cell, the cap as a contour
            tc = scan.tail_cost(rate, state["tail_q"])
            cap = state["tail_abs"] if state["tail_abs"] > 0 else state["tail"] / 100 * tc[scan.live]
            im = axC.imshow(tc.T, origin="lower", extent=extent, aspect="auto", cmap="Purples",
                            vmin=np.nanmin(tc), vmax=np.nanmax(tc), interpolation="nearest")
            if np.nanmin(tc) < cap < np.nanmax(tc):
                axC.contour(d, r, tc.T, levels=[cap], colors=[INK], linewidths=1.4)
            axC.set_title(f"C. Tail cost, worst {state['tail_q']:g}%, /yr\n"
                          f"star {tc[scan.live]:.1%}, cap " + (f"{cap:.1%}" if state["tail_abs"] > 0
                                                                else f"{state['tail']:.0f}% of it ({cap:.1%})"))
        elif masked or lower_better:
            im = axC.imshow(share.T, origin="lower", extent=extent, aspect="auto", cmap="Purples", vmin=0, vmax=1,
                            interpolation="nearest")
            if 0 < state["share"] < 1 and share.min() < state["share"] <= share.max():
                axC.contour(d, r, share.T, levels=[state["share"]], colors=[INK], linewidths=1.4)
            axC.set_title(f"C. Share of {G} paths passing\n(contour {state['share']:.0%})")
        else:  # no mask: the chance that the year loses money
            vv, gg = scan.values(mtr, rate)[scan.f4], scan.valid(mtr, rate)[scan.f4]
            with np.errstate(invalid="ignore"):
                below = np.where(gg, vv < 0, False).sum(axis=0) / np.maximum(gg.sum(axis=0), 1)
            im = axC.imshow(below.T, origin="lower", extent=extent, aspect="auto", cmap="Purples", vmin=0, vmax=1,
                            interpolation="nearest")
            axC.set_title(f"C. Share of {G} paths below zero\nlive {below[scan.live]:.0%}, "
                          f"selected {below[tuple(state['cell'])]:.0%}")
        fig.colorbar(im, cax=cC, format=matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ci = state["cell"]
        for ax in (axA, axB, axC):
            ax.plot(d[scan.live[0]], r[scan.live[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
            for ec, lw in ((SURFACE, 3.4), (INK, 1.6)):  # selected cell: black box with a white halo
                ax.add_patch(matplotlib.patches.Rectangle((d[ci[0]] - dd / 2, r[ci[1]] - dr / 2), dd, dr, fill=False,
                                                          ec=ec, lw=lw))
            ax.set_xlabel(scan.x.label)
            ax.set_ylabel(scan.y.label)
            scan.x.format_ticks(ax.xaxis)
            scan.y.format_ticks(ax.yaxis)
            ax.set_xlim(extent[0], extent[1])  # ticks at round values must not widen the view past the grid
            ax.set_ylim(extent[2], extent[3])
        # D: the selected cell over the F4 paths
        good = scan.valid(mtr, rate)[scan.f4, ci[0], ci[1]]
        v = scan.values(mtr, rate)[scan.f4, ci[0], ci[1]]
        ok = scan.passes(mtr, state["gap"], state["final"], rate, state["trd"])[scan.f4, ci[0], ci[1]]
        vg = v[good]
        if vg.size:
            bins = np.linspace(vg.min(), vg.max(), 31) if vg.max() > vg.min() else 10
            if masked:
                axD.hist([v[ok], v[good & ~ok]], bins=bins, stacked=True, color=[GEN, MUTED],
                         label=[f"{G} paths passing the mask ({ok.mean():.0%})", f"{G} paths failing the mask"])
            else:
                axD.hist(vg, bins=bins, color=GEN, label=f"{G} paths ({vg.size})")
            sel = v[ok] if state["over"] == "passing" else vg
            if sel.size:
                sv = float(summarize(sel[:, None], state["stat"], state["pct"], lower_better)[0])
                axD.axvline(sv, color=INK, lw=1.4, ls="--", label=f"{G} {sname}: {sv:.2%}")
        if scan.real is not None:
            rv = scan.values(mtr, rate)[scan.real, ci[0], ci[1]]
            rok = scan.passes(mtr, state["gap"], state["final"], rate, state["trd"])[scan.real, ci[0], ci[1]]
            axD.axvline(rv, color=REAL, lw=2.2, label=f"real {scan.name}: {rv:.2%}" + ("" if rok else " (fails the mask)"))
        elif scan.reals is not None and real is not None and np.isfinite(real[ci[0], ci[1]]):
            axD.axvline(real[ci[0], ci[1]], color=REAL, lw=2.2, label=f"real windows, mean: {real[ci[0], ci[1]]:.2%}")
        axD.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))
        sub = f"10-90%: {np.percentile(vg, 10):.2%} .. {np.percentile(vg, 90):.2%}" if vg.size else "no valid paths"
        if mtr in (ADJ, TRD, TRD_ADJ) and vg.size:
            costs = []
            if mtr in (TRD, TRD_ADJ):
                costs.append(("TRD", scan.m["yb_apy_par"] - scan.values(TRD, rate)))
            if mtr in INCENTIVES:
                costs.append((f"pressure at {rate:.0%}", scan.values(TRD if mtr == TRD_ADJ else "yb_apy_par", rate)
                              - scan.values(mtr, rate)))
            for name, c in costs:  # as legend lines without a mark: the title stays short
                cc = c[scan.f4, ci[0], ci[1]][good]
                axD.plot([], [], " ", label=f"{name} cost: median {np.median(cc):.2%}, p90 {np.percentile(cc, 90):.2%}")
        axD.set_title(f"D. Cell {fx(scan.x.values[ci[0]])} / {fy(scan.y.values[ci[1]])}{' (live)' if tuple(ci) == scan.live else ''}, "
                      f"{G} paths\n{sub}")
        axD.set_ylabel("paths")
        axD.legend(frameon=True, facecolor=SURFACE, edgecolor="none", framealpha=0.85, fontsize=8, loc="upper right")
        parts = []
        if state["gap"] > 0:
            parts.append(f"gap <= {state['gap'] / 100:.0f}%")
        if state["final"] > 0:
            parts.append(f"final <= {state['final'] / 100:.1f}%")
        if state["trd"] > 0:
            parts.append(f"7-day TRD <= {state['trd']:g}%")
        mask = ("mask " + ", ".join(parts) + f", shown where >= {state['share']:.0%} of {G} paths pass") if parts \
            else "no mask"
        if tailed:
            mask += (f"; tail cost (worst {state['tail_q']:g}%) <= " +
                     (f"{state['tail_abs']:.1%}/yr" if state["tail_abs"] > 0 else f"{state['tail']:.0f}% of the star cell's"))
        what = LABELS.get(mtr, mtr) + (f" (incentives {rate:.0%}/yr on the pressure)" if mtr in INCENTIVES else "")
        fig.suptitle(f"cbBTC, {scan.span}, live parameters except {scan.x.label.split(',')[0]} / "
                     f"{scan.y.label.split(',')[0]}: {what}; {mask}",
                     x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK)
        fig.canvas.draw_idle()

    draw()
    if not interactive:
        return fig
    widgets = []
    labels = [LABELS.get(k, k) for k in scan.metrics]
    by_label = dict(zip(labels, scan.metrics))
    ax_m = fig.add_subplot(ctrl[0:5, 0])
    rb_m = RadioButtons(ax_m, labels, active=scan.metrics.index(state["metric"]))
    ax_m.set_title("metric", fontsize=9)
    ax_s = fig.add_subplot(ctrl[5:7, 0])
    rb_s = RadioButtons(ax_s, list(STAT_LABELS.values()), active=list(STAT_LABELS).index(state["stat"]))
    ax_s.set_title("statistic over F4 paths", fontsize=9)
    ax_o = fig.add_subplot(ctrl[7, 0])
    rb_o = RadioButtons(ax_o, ["all", "passing"], active=["all", "passing"].index(state["over"]))
    ax_o.set_title("over", fontsize=9)
    s_pct = Slider(fig.add_subplot(ctrl[8, 0]), PCT_LABEL.get(state["stat"], PCT_LABEL["percentile"]), 0, 100,
                   valinit=state["pct"], valstep=1, valfmt="%.0f%%")
    s_rate = Slider(fig.add_subplot(ctrl[9, 0]), "incentive\nAPR", 0, 150, valinit=state["rate"] * 100, valstep=1,
                    valfmt="%.0f%%")
    s_gap = Slider(fig.add_subplot(ctrl[10, 0]), "gap thr\n(bps, 0=off)", 0, 6000, valinit=state["gap"], valstep=50)
    s_share = Slider(fig.add_subplot(ctrl[11, 0]), "required\nshare", 0.0, 1.0, valinit=state["share"], valstep=0.01)
    s_final = Slider(fig.add_subplot(ctrl[12, 0]), "final thr\n(bps, 0=off)", 0, 2000, valinit=state["final"],
                     valstep=25)
    s_tail = Slider(fig.add_subplot(ctrl[13, 0]), "tail cap\n(% live, 0=off)", 0, 150, valinit=state["tail"], valstep=5)
    s_trd = Slider(fig.add_subplot(ctrl[14, 0]), "7d TRD thr\n(%, 0=off)", 0, 60, valinit=state["trd"], valstep=1)

    def set_stat(lab):
        state["stat"] = {v: k for k, v in STAT_LABELS.items()}[lab]
        s_pct.label.set_text(PCT_LABEL.get(state["stat"], PCT_LABEL["percentile"]))
        draw()

    def setter(key, cast=lambda x: x):
        def f(val):
            state[key] = cast(val)
            draw()
        return f
    rb_m.on_clicked(setter("metric", lambda lab: by_label[lab]))
    rb_s.on_clicked(set_stat)
    rb_o.on_clicked(setter("over"))
    s_pct.on_changed(setter("pct", float))
    s_rate.on_changed(setter("rate", lambda x: float(x) / 100))
    s_gap.on_changed(setter("gap", float))
    s_share.on_changed(setter("share", float))
    s_final.on_changed(setter("final", float))
    s_tail.on_changed(setter("tail", float))
    s_trd.on_changed(setter("trd", float))
    widgets += [rb_m, rb_s, rb_o, s_pct, s_rate, s_gap, s_share, s_final, s_tail, s_trd]

    def on_click(event):
        if event.inaxes in (axA, axB, axC) and event.xdata is not None:
            state["cell"] = (int(np.argmin(np.abs(d - event.xdata))), int(np.argmin(np.abs(r - event.ydata))))
            draw()
    fig.canvas.mpl_connect("button_press_event", on_click)
    fig._widgets = widgets  # keep references alive
    plt.show()
    return fig


def main(results: Path, default: str, named: dict[str, Path] | None = None, usage: str = "") -> None:
    """results: the scan directory's results/; default: the scan shown without --scan (a name or a file name);
    named: extra names (e.g. base -> results/scan.npz); usage: the scan's own lines, shown above these docs."""
    ap = argparse.ArgumentParser(description=(usage.rstrip() + "\n\n" if usage else "") + __doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scan", default=None,
                    help=f"a scan in {results}: NAME (results/scan-NAME.npz"
                         + "".join(f", {k}: {v.name}" for k, v in (named or {}).items()) + f"), or a file; default {default}")
    ap.add_argument("--metric", default=None, choices=METRICS,
                    help=f"default {TRD_ADJ} ({ADJ} without TRD data, yb_apy_par without pressure data)")
    ap.add_argument("--stat", default="percentile", choices=["percentile", "worst", "mean", *PCT_ALIASES],
                    help="percentile (see --pct), worst (the mean of the worst --pct %% of the paths) or mean; "
                         "median / p10 / p25 / p75 are percentiles")
    ap.add_argument("--pct", type=float, default=50.0,
                    help="percentile: the value this %% of F4 paths fall below; worst: the share of paths averaged")
    ap.add_argument("--rate", type=float, default=0.20, help="incentive APR paid on the price pressure (default 0.20)")
    ap.add_argument("--over", default="all", choices=["all", "passing"])
    ap.add_argument("--gap", type=float, default=0.0,
                    help="mask: max 7-day price_scale gap, bps; 0 = off (fxopt's heatmaps use 1500)")
    ap.add_argument("--share", type=float, default=0.9, help="required share of F4 paths passing the mask")
    ap.add_argument("--final", type=float, default=0.0, help="mask: max |final gap|, bps; 0 = off")
    ap.add_argument("--trd", type=float, default=0.0,
                    help="TRD mask: worst 7-day mean TRD at most this %%, per path (with --share); 0 = off")
    ap.add_argument("--tail", type=float, default=0.0,
                    help="tail filter: show a cell only if its worst --tail-q%% yb_cost is <= this %% of live's; 0 = off")
    ap.add_argument("--tail-q", type=float, default=10.0, help="the worst share of paths for the tail filter, %%")
    ap.add_argument("--tail-abs", type=float, default=0.0,
                    help="tail filter with an absolute cap on the worst --tail-q%% yb_cost, per year (0.2 = 20%%/yr); "
                         "overrides --tail (to compare grids whose star cell is not the live pool)")
    ap.add_argument("--cmap", default="jet", help="colour map for panels A and B, low to high (jet, turbo, ...)")
    ap.add_argument("--save", default="", help="write a static figure (no window)")
    args = ap.parse_args()
    if args.stat in PCT_ALIASES:
        args.stat, args.pct = "percentile", PCT_ALIASES[args.stat]
    named = dict(named or {})
    if args.scan is None:
        args.scan = default
    path = named.get(args.scan) or next((q for q in (Path(args.scan), results / args.scan,
                                                     results / f"scan-{args.scan}.npz") if q.exists()), Path(args.scan))
    if not path.exists():
        ap.error(f"no scan at {args.scan}")
    args.scan = str(path)
    scan = Scan(path)
    print(f"{path.name}: {scan.span} ({scan.days:.0f} days), {scan.x.label.split(',')[0]} {scan.x.fmt(scan.x.values[0])} .. "
          f"{scan.x.fmt(scan.x.values[-1])}, {scan.y.label.split(',')[0]} {scan.y.fmt(scan.y.values[0])} .. "
          f"{scan.y.fmt(scan.y.values[-1])}, "
          f"{len(scan.ids)} paths")
    if args.metric is None:
        args.metric = TRD_ADJ if TRD_ADJ in scan.metrics else ADJ if scan.pressure else "yb_apy_par"
    if args.metric not in scan.metrics:
        ap.error(f"{args.metric} is not in {args.scan}")
    fig = build(scan, args, interactive=not args.save)
    if args.save:
        fig.savefig(args.save, dpi=130)
        print("wrote", args.save)

