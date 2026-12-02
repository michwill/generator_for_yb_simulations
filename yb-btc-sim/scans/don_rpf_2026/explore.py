"""Interactive view of the donation x RPF scan (results/scan.npz, from collect.py).

  uv run python scans/don_rpf_2026/explore.py                  # window with controls; click a cell to inspect it
  uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par --gap 1500 --share 0.9

Panels
  A  the real 2026 tape: the metric, grey where the real run fails the mask
  B  F4 variants of 2026: a statistic of the metric over the paths, grey where fewer than `share` of them pass
     A and B share one colour scale (--cmap, default jet): low/negative blue, high red, zero mid-map when in range
  C  the share of F4 paths that pass the mask; the contour marks the required share
  D  the selected cell (default: the live one): the metric on every F4 path, the real value, the pass share
The mask is fxopt's heatmap mask, applied per path: max_7d_rel_price_diff <= gap threshold, optionally
|final_rel_price_diff| <= final threshold, and yb_par_valid == 1 for the crvUSD-at-par metrics (yb_apy_par).
"Over": the statistic over all paths (default) or over the passing paths only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
METRICS = ["yb_apy_par", "yb_apy", "yb_apy_gm", "yb_apy_gm30", "yb_apy_gm60", "yb_apy_gm60_worst", "apy_net",
           "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff"]
STATS = {"median": lambda a: np.nanmedian(a, axis=0), "mean": lambda a: np.nanmean(a, axis=0),
         "p10": lambda a: np.nanpercentile(a, 10, axis=0), "p25": lambda a: np.nanpercentile(a, 25, axis=0),
         "p75": lambda a: np.nanpercentile(a, 75, axis=0)}
LIVE = (0.0055, 0.45)
INK, INK2, MUTED, SURFACE, REAL, GEN = "#191919", "#666666", "#b9b8b3", "#ffffff", "#257de0", "#f47230"


class Scan:
    def __init__(self, path: Path):
        z = np.load(path)
        self.ids, self.don, self.rpf = z["ids"], z["donation"], z["rpf"]
        self.m = {k: z[k] for k in z.files if k not in ("ids", "donation", "rpf", "status")}
        self.real = int(np.where(self.ids == 0)[0][0]) if 0 in self.ids else None
        self.f4 = np.where(self.ids > 0)[0]
        self.live = (int(np.argmin(np.abs(self.don - LIVE[0]))), int(np.argmin(np.abs(self.rpf - LIVE[1]))))

    def passes(self, metric: str, gap_bps: float, final_bps: float) -> np.ndarray:
        ok = self.m["max_7d_rel_price_diff"] <= gap_bps / 1e4
        if final_bps > 0:
            ok &= np.abs(self.m["final_rel_price_diff"]) <= final_bps / 1e4
        if metric.startswith("yb_apy_par") and "yb_par_valid" in self.m:
            ok &= self.m["yb_par_valid"] == 1
        return ok & np.isfinite(self.m[metric])

    def view(self, metric: str, stat: str, gap_bps: float, share: float, final_bps: float, over: str):
        ok = self.passes(metric, gap_bps, final_bps)
        v = self.m[metric]
        f4v, f4ok = v[self.f4], ok[self.f4]
        pass_share = f4ok.mean(axis=0)
        agg = STATS[stat](np.where(f4ok, f4v, np.nan) if over == "passing" else f4v)
        shown = np.where(pass_share >= share - 1e-12, agg, np.nan)
        real = None
        if self.real is not None:
            real = np.where(ok[self.real], v[self.real], np.nan)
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
    fig = plt.figure(figsize=(15, 9.2) if interactive else (15, 5.4))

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
        ctrl = gs[:, 3].subgridspec(9, 1, hspace=0.6)
    else:
        gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.05], wspace=0.45, left=0.05, right=0.98, top=0.84,
                              bottom=0.12)
        (axA, cA), (axB, cB), (axC, cC) = (heat(gs[0, k]) for k in range(3))
        axD = fig.add_subplot(gs[0, 3])
    cax = {axA: cA, axB: cB, axC: cC}
    d, r = scan.don * 100, scan.rpf
    dd, dr = d[1] - d[0], r[1] - r[0]
    extent = [d[0] - dd / 2, d[-1] + dd / 2, r[0] - dr / 2, r[-1] + dr / 2]
    state = {"metric": args.metric, "stat": args.stat, "gap": args.gap, "share": args.share, "final": args.final,
             "over": args.over, "cell": scan.live, "cmap": getattr(args, "cmap", "jet")}

    def draw():
        for ax in (axA, axB, axC, axD, cA, cB, cC):
            ax.clear()
        mtr = state["metric"]
        shown, agg, share, real = scan.view(mtr, state["stat"], state["gap"], state["share"], state["final"],
                                            state["over"])
        allv = np.concatenate([agg[np.isfinite(agg)].ravel()] + ([real[np.isfinite(real)].ravel()] if real is not None else []))
        lo, hi = (np.percentile(allv, [2, 98]) if allv.size else (0, 1))
        stress = mtr in ("yb_external_max_drawdown_hourly", "max_7d_rel_price_diff")
        # low -> blue, high -> red (jet by default); when the range spans zero, zero sits at the middle of the map
        cmap = plt.get_cmap(state["cmap"]).copy()
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi and not stress else matplotlib.colors.Normalize(lo, hi)
        cmap.set_bad("#d6d5d0")  # masked cells: grey, outside the map's colours
        for ax, data, title in [(axA, real, "A. Real 2026 tape"),
                                (axB, shown, f"B. F4, {len(scan.f4)} paths: {state['stat']}"
                                             f"{' (passing only)' if state['over'] == 'passing' else ''}")]:
            if data is None:
                ax.set_title(title + " (not run)")
                cax[ax].set_axis_off()
                continue
            cax[ax].set_axis_on()
            im = ax.imshow(data.T, origin="lower", extent=extent, aspect="auto", cmap=cmap, norm=norm,
                           interpolation="nearest")
            if np.isfinite(data).any():
                bi = np.unravel_index(np.nanargmax(data if not stress else -data), data.shape)
                for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):  # black ring with a white halo: visible on any colour
                    ax.plot(d[bi[0]], r[bi[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
                title += f"\nbest {d[bi[0]]:.2f}% / {r[bi[1]]:.2f}: {data[bi]:.2%}"
            ax.set_title(title)
            fig.colorbar(im, cax=cax[ax], format=matplotlib.ticker.PercentFormatter(1.0, decimals=1))
        im = axC.imshow(share.T, origin="lower", extent=extent, aspect="auto", cmap="Purples", vmin=0, vmax=1,
                        interpolation="nearest")
        if 0 < state["share"] < 1:
            axC.contour(d, r, share.T, levels=[state["share"]], colors=[INK], linewidths=1.4)
        axC.set_title(f"C. Share of F4 paths passing\n(contour {state['share']:.0%})")
        fig.colorbar(im, cax=cC, format=matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ci = state["cell"]
        for ax in (axA, axB, axC):
            ax.plot(d[scan.live[0]], r[scan.live[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
            for ec, lw in ((SURFACE, 3.4), (INK, 1.6)):  # selected cell: black box with a white halo
                ax.add_patch(matplotlib.patches.Rectangle((d[ci[0]] - dd / 2, r[ci[1]] - dr / 2), dd, dr, fill=False,
                                                          ec=ec, lw=lw))
            ax.set_xlabel("donation APY, %")
            ax.set_ylabel("RPF")
        # D: the selected cell
        v = scan.m[mtr][scan.f4, ci[0], ci[1]]
        ok = scan.passes(mtr, state["gap"], state["final"])[scan.f4, ci[0], ci[1]]
        bins = np.linspace(np.nanmin(v), np.nanmax(v), 31) if np.nanmax(v) > np.nanmin(v) else 10
        axD.hist([v[ok], v[~ok]], bins=bins, stacked=True, color=[GEN, MUTED],
                 label=[f"F4 paths passing ({ok.mean():.0%})", "F4 paths failing the mask"])
        if scan.real is not None:
            rv = scan.m[mtr][scan.real, ci[0], ci[1]]
            rok = scan.passes(mtr, state["gap"], state["final"])[scan.real, ci[0], ci[1]]
            axD.axvline(rv, color=REAL, lw=2.2, label=f"real 2026: {rv:.2%} ({'passes' if rok else 'fails'})")
        axD.axvline(np.nanmedian(v), color=INK, lw=1.4, ls="--", label=f"F4 median {np.nanmedian(v):.2%}")
        axD.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))
        axD.set_title(f"D. Cell {d[ci[0]]:.2f}% / {r[ci[1]]:.2f}{' (live)' if tuple(ci) == scan.live else ''}, "
                      f"F4 paths\n10-90%: {np.nanpercentile(v, 10):.2%} .. {np.nanpercentile(v, 90):.2%}")
        axD.set_ylabel("paths")
        axD.legend(frameon=False, fontsize=8, loc="upper right")
        mask = f"gap <= {state['gap'] / 100:.0f}%" + (f", final <= {state['final'] / 100:.1f}%" if state["final"] else "")
        fig.suptitle(f"cbBTC, 2026-01-01 .. 2026-11-30, live parameters except donation / RPF: {mtr}; mask {mask}, "
                     f"shown where >= {state['share']:.0%} of F4 paths pass", x=0.01, ha="left", fontsize=11,
                     fontweight="bold", color=INK)
        fig.canvas.draw_idle()

    draw()
    if not interactive:
        return fig
    widgets = []
    ax_m = fig.add_subplot(ctrl[0:3, 0])
    rb_m = RadioButtons(ax_m, METRICS, active=METRICS.index(state["metric"]))
    ax_m.set_title("metric", fontsize=9)
    ax_s = fig.add_subplot(ctrl[3:5, 0])
    rb_s = RadioButtons(ax_s, list(STATS), active=list(STATS).index(state["stat"]))
    ax_s.set_title("statistic over F4 paths", fontsize=9)
    ax_o = fig.add_subplot(ctrl[5, 0])
    rb_o = RadioButtons(ax_o, ["all", "passing"], active=["all", "passing"].index(state["over"]))
    ax_o.set_title("over", fontsize=9)
    s_gap = Slider(fig.add_subplot(ctrl[6, 0]), "gap thr\n(bps)", 100, 6000, valinit=state["gap"], valstep=50)
    s_share = Slider(fig.add_subplot(ctrl[7, 0]), "required\nshare", 0.0, 1.0, valinit=state["share"], valstep=0.01)
    s_final = Slider(fig.add_subplot(ctrl[8, 0]), "final thr\n(bps, 0=off)", 0, 2000, valinit=state["final"],
                     valstep=25)

    def setter(key, cast=lambda x: x):
        def f(val):
            state[key] = cast(val)
            draw()
        return f
    rb_m.on_clicked(setter("metric"))
    rb_s.on_clicked(setter("stat"))
    rb_o.on_clicked(setter("over"))
    s_gap.on_changed(setter("gap", float))
    s_share.on_changed(setter("share", float))
    s_final.on_changed(setter("final", float))
    widgets += [rb_m, rb_s, rb_o, s_gap, s_share, s_final]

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
    ap.add_argument("--scan", default=str(HERE / "results/scan.npz"))
    ap.add_argument("--metric", default="yb_apy_par", choices=METRICS)
    ap.add_argument("--stat", default="median", choices=list(STATS))
    ap.add_argument("--over", default="all", choices=["all", "passing"])
    ap.add_argument("--gap", type=float, default=1500.0, help="max 7-day price_scale gap, bps (fxopt default 1500)")
    ap.add_argument("--share", type=float, default=0.9, help="required share of F4 paths passing the mask")
    ap.add_argument("--final", type=float, default=0.0, help="max |final gap|, bps; 0 = off")
    ap.add_argument("--cmap", default="jet", help="colour map for panels A and B, low to high (jet, turbo, ...)")
    ap.add_argument("--save", default="", help="write a static figure (no window)")
    args = ap.parse_args()
    scan = Scan(Path(args.scan))
    fig = build(scan, args, interactive=not args.save)
    if args.save:
        fig.savefig(args.save, dpi=130)
        print("wrote", args.save)


if __name__ == "__main__":
    main()
