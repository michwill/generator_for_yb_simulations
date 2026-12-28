"""Plot a whole re-decision chain from chain_daily.py's JSON: (1) BTC price and price_scale (log scale), every settings
switch as a dashed line, catch-up segments shaded, the gap below with the trigger bands; (2) the position's value per
unit at fundamental value (the pool at price_scale) and its redemption value (marked at the market), both in BTC and
normalised to 1 at the start, with the discount between them below.

  python plot_chain.py gs189_daily.json out_prefix"""
import json
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT2, GRID, SHADE, LINE = "#191919", "#666666", "#e6e6e6", "#f3f3f3", "#9a9a9a"


def dt(t):
    return datetime.fromtimestamp(t, timezone.utc)


def frame(axes, S, halfyears):
    for a in axes:
        for s in S:
            if s["detached"]:
                a.axvspan(dt(s["t0"]), dt(s["t1"]), color=SHADE, lw=0, zorder=0)
        for s in S:
            if s["name"] != s["lab"]:  # a re-decision's switch
                a.axvline(dt(s["t0"]), color=LINE, lw=0.7, ls="--", zorder=1)
        for t in halfyears:  # the regular half-yearly decisions
            a.axvline(dt(t), color=TEXT2, lw=1.0, ls="--", zorder=1)
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_axisbelow(True)
        for side in ("top", "right"):
            a.spines[side].set_visible(False)


def main():
    d = json.load(open(sys.argv[1]))
    S, R = d["segments"], np.array(d["rows"])
    x = [dt(t) for t in R[:, 0]]
    ps, p, ef, em = R[:, 1], R[:, 2], R[:, 3], R[:, 4]
    halfyears = sorted({s["t0"] for s in S if s["name"] == s["lab"]})
    plt.rcParams.update({"font.size": 11, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
                         "ytick.color": TEXT2, "axes.edgecolor": GRID})
    nsw = sum(s["name"] != s["lab"] for s in S)

    # (1) price and price_scale
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(20, 10), sharex=True, gridspec_kw={"height_ratios": [2.4, 1], "hspace": 0.05})
    frame((ax, bx), S, halfyears)
    ax.plot(x, p, color=BLUE, lw=1.4, label="BTC price", zorder=3)
    ax.plot(x, ps, color=ORANGE, lw=1.4, label="pool price_scale", zorder=3)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v / 1000:,.0f}k"))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_yticks([5000, 10000, 20000, 40000, 80000, 120000])
    ax.set_ylabel("USD (log scale)")
    ax.legend(loc="upper left", frameon=False, fontsize=12)
    tr = matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes)
    for t in halfyears:
        h = dt(t)
        ax.text(dt(t + 91 * 86400), 1.01, f"H{1 if h.month == 1 else 2} {h.year}", transform=tr, ha="center", va="bottom",
                fontsize=10, color=TEXT2)
    gap = 100 * (ps / p - 1)
    bx.plot(x, np.clip(gap, -40, 40), color=ORANGE, lw=1.1, zorder=3)
    for y, ls in ((5, "-"), (-5, "-")):
        bx.axhline(y, color=TEXT2, lw=0.6, ls=":", zorder=2)
    bx.axhline(0, color=TEXT2, lw=0.6, zorder=2)
    bx.set_ylabel("scale / price − 1 (%)")
    bx.set_ylim(-40, 40)
    bx.text(0.005, 0.95, "dotted ±5%: the re-decision trigger (3 days in a row); clipped at ±40%", transform=bx.transAxes,
            fontsize=9, color=TEXT2, va="top")
    bx.xaxis.set_major_locator(mdates.YearLocator())
    bx.xaxis.set_minor_locator(mdates.MonthLocator(bymonth=(4, 7, 10)))
    bx.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.suptitle(f"walk-forward{d['tag']}, 2020 - 2026 (real tape, daily): BTC price and the pool's price_scale. Dark dashed: "
                 f"half-yearly decisions; light dashed: the {nsw} re-decisions' switches; shaded: catch-up settings",
                 fontsize=12, y=0.995)
    fig.savefig(sys.argv[2] + "-price-scale.png", dpi=110, bbox_inches="tight")

    # (2) value per unit: fundamental (pps) vs redemption, in BTC
    f0 = ef[0]
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(20, 9), sharex=True, gridspec_kw={"height_ratios": [2.4, 1], "hspace": 0.05})
    frame((ax, bx), S, halfyears)
    ax.plot(x, ef / f0, color=BLUE, lw=1.6, label="value per unit at fundamental value (pps: the pool at price_scale)", zorder=3)
    ax.plot(x, em / f0, color=ORANGE, lw=1.2, label="redemption value (the pool marked at the market price)", zorder=3)
    ax.set_ylabel("BTC per unit (1 = 2 Jan 2020)")
    ax.legend(loc="upper left", frameon=False, fontsize=12)
    ax.text(x[-1], ef[-1] / f0, f"  {ef[-1] / f0:.2f}", color=TEXT, va="bottom", fontsize=11)
    ax.text(x[-1], em[-1] / f0, f"  {em[-1] / f0:.2f}", color=TEXT, va="top", fontsize=11)
    tr = matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes)
    for t in halfyears:
        h = dt(t)
        ax.text(dt(t + 91 * 86400), 1.01, f"H{1 if h.month == 1 else 2} {h.year}", transform=tr, ha="center", va="bottom",
                fontsize=10, color=TEXT2)
    disc = 100 * (1 - em / ef)
    bx.fill_between(x, 0, disc, color=ORANGE, alpha=0.35, lw=0, zorder=2)
    bx.plot(x, disc, color=ORANGE, lw=0.9, zorder=3)
    bx.set_ylabel("discount (%)")
    bx.text(0.005, 0.95, "discount = 1 − redemption value / fundamental value (the TRD a holder redeeming would take)",
            transform=bx.transAxes, fontsize=9, color=TEXT2, va="top")
    bx.xaxis.set_major_locator(mdates.YearLocator())
    bx.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.suptitle(f"walk-forward{d['tag']}: the YB position's value per unit in BTC - at fundamental value (price_scale) and at "
                 f"redemption (market) - with every settings switch marked as above", fontsize=12, y=0.995)
    fig.savefig(sys.argv[2] + "-pps-redemption.png", dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
