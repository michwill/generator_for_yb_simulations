"""Interactive view of the donation x RPF scan (results/scan.npz, from collect.py).

  uv run python scans/don_rpf_2026/explore.py                  # window with controls; click a cell to inspect it
                                                               # (the wide grid, RPF 0.20 .. 1.00, donation 0 .. 2%)
  uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par_adj --rate 0.2 --pct 10
  uv run python scans/don_rpf_2026/explore.py --save out.png --stat worst --pct 10    # mean of the worst 10%
  uv run python scans/don_rpf_2026/explore.py --scan base     # the first grid (RPF 0.20 .. 0.60 in 0.01 steps)
  uv run python scans/don_rpf_2026/explore.py --scan wide-2025-26   # the wide grid from 2025-01-01 (698 days)
  uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par --gap 1500 --share 0.9 --stat median

Metrics
  yb_apy_trd_adj  yb_apy_trd net of the price-pressure cost (as yb_apy_par_adj): the default when the scan has TRD
  yb_apy_trd      the fundamental YB APR with the final value discounted by the time-geometric mean of 1 - TRD over
                  the year, TRD (temporary redemption discount) = 1 - market-marked / fundamental value of the
                  position, hourly: expm1(log1p(yb_apy_par) + yb_trd_log_avg * 365 / 333) (wide scan only). A soft
                  penalty for the time spent away from price_scale, in place of a hard gap mask
  yb_apy_par_adj  the fundamental YB APR (yb_apy_par) net of the price-pressure cost: incentives paid at `rate` per year
                  on max(debt - crvUSD in the pool, 0), measured hourly as a share of the YB value
                  (yb_pressure_frac_avg): expm1(log1p(yb_apy_par) - rate * yb_pressure_frac_avg)
  yb_market_apy   the YB equity marked at the market price (pool balances at the CEX price, less the debt), in BTC:
                  its return over holding BTC, annualised (yb_external_growth_eth; wide scan only). It charges a
                  pool that does not follow the price in both directions, not only when debt exceeds its crvUSD
  yb_trd_avg / _max   TRD (clipped at 0): time average / maximum over the year
  yb_pressure_frac_avg / _max   that pressure as a share of the YB value: time average / maximum over the year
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
The mask is optional (gap threshold 0 = off). It is fxopt's heatmap mask, applied per path:
max_7d_rel_price_diff <= gap threshold, optionally |final_rel_price_diff| <= final threshold. Paths without a valid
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

HERE = Path(__file__).resolve().parent
ADJ = "yb_apy_par_adj"
MKT = "yb_market_apy"  # derived from yb_external_growth_eth: YB equity marked at the market price, return over BTC
TRD = "yb_apy_trd"  # yb_apy_par with the final value times the time-geometric mean of 1 - TRD (yb_trd_log_avg)
TRD_ADJ = "yb_apy_trd_adj"  # that, net of the pressure cost
T0_2026, HOURS_2026 = 1767225600, 7992  # the window of scans saved without one (2026-01-01 .. 2026-11-30, 333 days)
METRICS = [TRD_ADJ, TRD, ADJ, MKT, "yb_apy_par", "yb_trd_avg", "yb_trd_max", "yb_pressure_frac_avg",
           "yb_pressure_frac_max", "yb_apy", "yb_apy_gm60", "yb_apy_gm60_worst", "apy_net",
           "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff"]
LABELS = {TRD_ADJ: "par x GM(1-TRD) - pressure", TRD: "yb_apy_par x GM(1-TRD)",
          ADJ: "yb_apy_par - pressure cost", MKT: "market-marked APR vs BTC", "yb_trd_avg": "TRD, avg",
          "yb_trd_max": "TRD, max", "yb_pressure_frac_avg": "pressure / YB value, avg",
          "yb_pressure_frac_max": "pressure / YB value, max"}
LOWER_IS_BETTER = {"yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "yb_pressure_frac_avg",
                   "yb_pressure_frac_max", "yb_trd_avg", "yb_trd_max"}
INCENTIVES = {ADJ, TRD_ADJ}  # metrics that charge the pressure at the incentive rate
STATS = {"median": lambda a: np.nanmedian(a, axis=0), "mean": lambda a: np.nanmean(a, axis=0),
         "p10": lambda a: np.nanpercentile(a, 10, axis=0), "p25": lambda a: np.nanpercentile(a, 25, axis=0),
         "p75": lambda a: np.nanpercentile(a, 75, axis=0)}  # used by frontier.py
PCT_ALIASES = {"median": 50.0, "p10": 10.0, "p25": 25.0, "p75": 75.0}
STAT_LABELS = {"percentile": "percentile", "worst": "mean of worst x%", "mean": "mean"}
PCT_LABEL = {"percentile": "percentile\n(% below)", "worst": "worst x%\n(averaged)"}
LIVE = (0.0055, 0.45)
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
        self.ids, self.don, self.rpf = z["ids"], z["donation"], z["rpf"]
        self.m = {k: z[k] for k in z.files if k not in ("ids", "donation", "rpf", "status", "t0", "hours")}
        # the window: for annualising the market mark and the TRD discount as the harness does its APRs
        self.t0 = int(z["t0"]) if "t0" in z.files else T0_2026
        self.days = (int(z["hours"]) if "hours" in z.files else HOURS_2026) / 24
        a, b = (datetime.fromtimestamp(t, timezone.utc) for t in (self.t0, self.t0 + 86400 * self.days))
        self.span = f"{a:%Y-%m-%d} .. {b:%Y-%m-%d}"
        self.name = f"{a.year}" if a.year == b.year else f"{a.year}-{b:%y}"  # 2026, 2025-26
        self.real = int(np.where(self.ids == 0)[0][0]) if 0 in self.ids else None
        self.f4 = np.where(self.ids > 0)[0]
        self.live = (int(np.argmin(np.abs(self.don - LIVE[0]))), int(np.argmin(np.abs(self.rpf - LIVE[1]))))
        self.pressure = "yb_pressure_frac_avg" in self.m
        self.market = "yb_external_growth_eth" in self.m and np.isfinite(self.m["yb_external_growth_eth"]).any()
        self.trd = "yb_trd_log_avg" in self.m and np.isfinite(self.m["yb_trd_log_avg"]).any()
        derived = {ADJ: self.pressure, MKT: self.market, TRD: self.trd, TRD_ADJ: self.trd and self.pressure}
        self.metrics = [k for k in METRICS if derived.get(k, k in self.m and np.isfinite(self.m[k]).any())]

    def values(self, metric: str, rate: float) -> np.ndarray:
        if metric == ADJ:
            return np.expm1(np.log1p(self.m["yb_apy_par"]) - rate * self.m["yb_pressure_frac_avg"])
        if metric in (TRD, TRD_ADJ):  # the final value times GM(1 - TRD), a one-off discount over the window
            lg = np.log1p(self.m["yb_apy_par"]) + self.m["yb_trd_log_avg"] * 365 / self.days
            return np.expm1(lg - rate * self.m["yb_pressure_frac_avg"] if metric == TRD_ADJ else lg)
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
        if metric in (TRD, TRD_ADJ) or metric.startswith("yb_trd"):
            ok &= self.m["yb_trd_log_avg"] <= 0  # 1.0: no samples
        return ok

    def passes(self, metric: str, gap_bps: float, final_bps: float, rate: float = 0.2) -> np.ndarray:
        ok = self.valid(metric, rate)
        if gap_bps > 0:
            ok &= self.m["max_7d_rel_price_diff"] <= gap_bps / 1e4
        if final_bps > 0:
            ok &= np.abs(self.m["final_rel_price_diff"]) <= final_bps / 1e4
        return ok

    def view(self, metric: str, stat: str, pct: float, gap_bps: float, share: float, final_bps: float, over: str,
             rate: float):
        v = self.values(metric, rate)
        good = self.valid(metric, rate)
        ok = self.passes(metric, gap_bps, final_bps, rate)
        f4v = v[self.f4]
        pass_share = ok[self.f4].mean(axis=0)
        agg = summarize(np.where((ok if over == "passing" else good)[self.f4], f4v, np.nan), stat, pct,
                        metric in LOWER_IS_BETTER)
        shown = np.where(pass_share >= share - 1e-12, agg, np.nan)
        real = np.where(ok[self.real], v[self.real], np.nan) if self.real is not None else None
        return shown, agg, pass_share, real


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
        ctrl = gs[:, 3].subgridspec(13, 1, hspace=0.75)
    else:
        gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.05], wspace=0.45, left=0.05, right=0.98, top=0.84,
                              bottom=0.12)
        (axA, cA), (axB, cB), (axC, cC) = (heat(gs[0, k]) for k in range(3))
        axD = fig.add_subplot(gs[0, 3])
    cax = {axA: cA, axB: cB, axC: cC}
    d, r = scan.don * 100, scan.rpf
    dd, dr = d[1] - d[0], r[1] - r[0]
    extent = [d[0] - dd / 2, d[-1] + dd / 2, r[0] - dr / 2, r[-1] + dr / 2]
    state = {"metric": args.metric, "stat": args.stat, "pct": args.pct, "rate": args.rate, "gap": args.gap,
             "share": args.share, "final": args.final, "over": args.over, "cell": scan.live,
             "cmap": getattr(args, "cmap", "jet")}

    def draw():
        for ax in (axA, axB, axC, axD, cA, cB, cC):
            ax.clear()
        mtr, rate = state["metric"], state["rate"]
        shown, agg, share, real = scan.view(mtr, state["stat"], state["pct"], state["gap"], state["share"],
                                            state["final"], state["over"], rate)
        allv = np.concatenate([agg[np.isfinite(agg)].ravel()] + ([real[np.isfinite(real)].ravel()] if real is not None else []))
        lo, hi = (np.percentile(allv, [2, 98]) if allv.size else (0, 1))
        lower_better = mtr in LOWER_IS_BETTER
        # low -> blue, high -> red (jet by default); when the range spans zero, zero sits at the middle of the map
        cmap = plt.get_cmap(state["cmap"]).copy()
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi and not lower_better else matplotlib.colors.Normalize(lo, hi)
        cmap.set_bad("#d6d5d0")  # masked cells: grey, outside the map's colours
        sname = stat_name(state["stat"], state["pct"])
        for ax, data, title in [(axA, real, f"A. Real {scan.name} tape"),
                                (axB, shown, f"B. F4, {len(scan.f4)} paths: {sname}"
                                             f"{', passing only' if state['over'] == 'passing' else ''}")]:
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
                title += f"\nbest {d[bi[0]]:.2f}% / {r[bi[1]]:.2f}: {data[bi]:.2%}"
            ax.set_title(title)
            fig.colorbar(im, cax=cax[ax], format=matplotlib.ticker.PercentFormatter(1.0, decimals=1))
        masked = state["gap"] > 0 or state["final"] > 0
        if masked or lower_better:
            im = axC.imshow(share.T, origin="lower", extent=extent, aspect="auto", cmap="Purples", vmin=0, vmax=1,
                            interpolation="nearest")
            if 0 < state["share"] < 1 and share.min() < state["share"] <= share.max():
                axC.contour(d, r, share.T, levels=[state["share"]], colors=[INK], linewidths=1.4)
            axC.set_title(f"C. Share of F4 paths passing\n(contour {state['share']:.0%})")
        else:  # no mask: the chance that the year loses money
            vv, gg = scan.values(mtr, rate)[scan.f4], scan.valid(mtr, rate)[scan.f4]
            with np.errstate(invalid="ignore"):
                below = np.where(gg, vv < 0, False).sum(axis=0) / np.maximum(gg.sum(axis=0), 1)
            im = axC.imshow(below.T, origin="lower", extent=extent, aspect="auto", cmap="Purples", vmin=0, vmax=1,
                            interpolation="nearest")
            axC.set_title(f"C. Share of F4 paths below zero\nlive {below[scan.live]:.0%}, "
                          f"selected {below[tuple(state['cell'])]:.0%}")
        fig.colorbar(im, cax=cC, format=matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ci = state["cell"]
        for ax in (axA, axB, axC):
            ax.plot(d[scan.live[0]], r[scan.live[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
            for ec, lw in ((SURFACE, 3.4), (INK, 1.6)):  # selected cell: black box with a white halo
                ax.add_patch(matplotlib.patches.Rectangle((d[ci[0]] - dd / 2, r[ci[1]] - dr / 2), dd, dr, fill=False,
                                                          ec=ec, lw=lw))
            ax.set_xlabel("donation APY, %")
            ax.set_ylabel("RPF")
        # D: the selected cell over the F4 paths
        good = scan.valid(mtr, rate)[scan.f4, ci[0], ci[1]]
        v = scan.values(mtr, rate)[scan.f4, ci[0], ci[1]]
        ok = scan.passes(mtr, state["gap"], state["final"], rate)[scan.f4, ci[0], ci[1]]
        vg = v[good]
        if vg.size:
            bins = np.linspace(vg.min(), vg.max(), 31) if vg.max() > vg.min() else 10
            if masked:
                axD.hist([v[ok], v[good & ~ok]], bins=bins, stacked=True, color=[GEN, MUTED],
                         label=[f"F4 paths passing the mask ({ok.mean():.0%})", "F4 paths failing the mask"])
            else:
                axD.hist(vg, bins=bins, color=GEN, label=f"F4 paths ({vg.size})")
            sel = v[ok] if state["over"] == "passing" else vg
            if sel.size:
                sv = float(summarize(sel[:, None], state["stat"], state["pct"], lower_better)[0])
                axD.axvline(sv, color=INK, lw=1.4, ls="--", label=f"F4 {sname}: {sv:.2%}")
        if scan.real is not None:
            rv = scan.values(mtr, rate)[scan.real, ci[0], ci[1]]
            rok = scan.passes(mtr, state["gap"], state["final"], rate)[scan.real, ci[0], ci[1]]
            axD.axvline(rv, color=REAL, lw=2.2, label=f"real {scan.name}: {rv:.2%}" + ("" if rok else " (fails the mask)"))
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
        axD.set_title(f"D. Cell {d[ci[0]]:.2f}% / {r[ci[1]]:.2f}{' (live)' if tuple(ci) == scan.live else ''}, "
                      f"F4 paths\n{sub}")
        axD.set_ylabel("paths")
        axD.legend(frameon=True, facecolor=SURFACE, edgecolor="none", framealpha=0.85, fontsize=8, loc="upper right")
        parts = []
        if state["gap"] > 0:
            parts.append(f"gap <= {state['gap'] / 100:.0f}%")
        if state["final"] > 0:
            parts.append(f"final <= {state['final'] / 100:.1f}%")
        mask = ("mask " + ", ".join(parts) + f", shown where >= {state['share']:.0%} of F4 paths pass") if parts \
            else "no mask"
        what = LABELS.get(mtr, mtr) + (f" (incentives {rate:.0%}/yr on the pressure)" if mtr in INCENTIVES else "")
        fig.suptitle(f"cbBTC, {scan.span}, live parameters except donation / RPF: {what}; {mask}",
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
    widgets += [rb_m, rb_s, rb_o, s_pct, s_rate, s_gap, s_share, s_final]

    def on_click(event):
        if event.inaxes in (axA, axB, axC) and event.xdata is not None:
            state["cell"] = (int(np.argmin(np.abs(d - event.xdata))), int(np.argmin(np.abs(r - event.ydata))))
            draw()
    fig.canvas.mpl_connect("button_press_event", on_click)
    fig._widgets = widgets  # keep references alive
    plt.show()
    return fig


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scan", default=None,
                    help="wide (RPF to 1, donation from 0: results/scan-wide.npz, the default when present), base "
                         "(the first, finer grid: results/scan.npz), wide-2025-26 (results/scan-wide-2025-26.npz: "
                         "from 2025-01-01) or a path")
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
    ap.add_argument("--cmap", default="jet", help="colour map for panels A and B, low to high (jet, turbo, ...)")
    ap.add_argument("--save", default="", help="write a static figure (no window)")
    args = ap.parse_args()
    if args.stat in PCT_ALIASES:
        args.stat, args.pct = "percentile", PCT_ALIASES[args.stat]
    named = {"wide": HERE / "results/scan-wide.npz", "base": HERE / "results/scan.npz"}
    if args.scan is None:
        args.scan = "wide" if named["wide"].exists() else "base"
    path = named.get(args.scan) or next((q for q in (Path(args.scan), HERE / args.scan, HERE / "results" / args.scan,
                                                     HERE / f"results/scan-{args.scan}.npz") if q.exists()),
                                        Path(args.scan))
    if not path.exists():
        ap.error(f"no scan at {args.scan}")
    args.scan = str(path)
    scan = Scan(path)
    print(f"{path.name}: {scan.span} ({scan.days:.0f} days), donation {scan.don[0]:.2%} .. {scan.don[-1]:.2%}, RPF {scan.rpf[0]:.2f} .. {scan.rpf[-1]:.2f}, "
          f"{len(scan.ids)} paths")
    if args.metric is None:
        args.metric = TRD_ADJ if TRD_ADJ in scan.metrics else ADJ if scan.pressure else "yb_apy_par"
    if args.metric not in scan.metrics:
        ap.error(f"{args.metric} is not in {args.scan}")
    fig = build(scan, args, interactive=not args.save)
    if args.save:
        fig.savefig(args.save, dpi=130)
        print("wrote", args.save)


if __name__ == "__main__":
    main()
