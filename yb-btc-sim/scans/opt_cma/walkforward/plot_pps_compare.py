"""Two chains' value per unit side by side, from chain_daily.py / chain_daily_partial.py JSONs: fundamental value (pps,
the pool at price_scale) solid and redemption value (marked at the market) dashed, in BTC, both normalised to 1 on the
main chain's first day; below, the main chain's lead over the reference in fundamental value (%).

  python plot_pps_compare.py main_daily.json reference_daily.json out.png"""
import json
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def dt(t):
    return datetime.fromtimestamp(t, timezone.utc)


def main():
    a, b = (json.load(open(f)) for f in sys.argv[1:3])
    A = np.array(a["rows"])
    B = np.array([r for r in b["rows"] if A[0, 0] <= r[0] <= A[-1, 0]])
    common = np.intersect1d(A[:, 0], B[:, 0])
    A, B = A[np.isin(A[:, 0], common)], B[np.isin(B[:, 0], common)]
    x = [dt(t) for t in A[:, 0]]
    plt.rcParams.update({"font.size": 11, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
                         "ytick.color": TEXT2, "axes.edgecolor": GRID})
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(20, 9), sharex=True, gridspec_kw={"height_ratios": [2.4, 1], "hspace": 0.05})
    for D, c, tag, z in ((B, ORANGE, b["tag"], 2), (A, BLUE, a["tag"], 3)):
        f0 = D[0, 3]
        ax.plot(x, D[:, 3] / f0, color=c, lw=1.7, zorder=z, label=f"walk-forward{tag}: fundamental value (pps)")
        ax.plot(x, D[:, 4] / f0, color=c, lw=0.9, ls="--", alpha=0.8, zorder=z,
                label=f"walk-forward{tag}: redemption value")
    yA, yB = A[-1, 3] / A[0, 3], B[-1, 3] / B[0, 3]
    ax.text(x[-1], yA, f"  {yA:.3f}", color=TEXT, va="top" if yA < yB else "bottom", fontsize=11)
    ax.text(x[-1], yB, f"  {yB:.3f}", color=TEXT, va="bottom" if yA < yB else "top", fontsize=11)
    ax.set_ylabel(f"BTC per unit (1 = {dt(A[0, 0]):%-d %b %Y})")
    ax.legend(loc="upper left", frameon=False, fontsize=12)
    lead = 100 * ((A[:, 3] / A[0, 3]) / (B[:, 3] / B[0, 3]) - 1)
    bx.axhline(0, color=TEXT2, lw=0.8)
    bx.fill_between(x, 0, lead, where=lead >= 0, color=BLUE, alpha=0.3, lw=0)
    bx.fill_between(x, 0, lead, where=lead < 0, color=ORANGE, alpha=0.3, lw=0)
    bx.plot(x, lead, color=TEXT, lw=0.9)
    bx.set_ylabel(f"{a['tag']} vs {b['tag']} (%)")
    bx.text(0.005, 0.95, f"walk-forward{a['tag']}'s fundamental value relative to walk-forward{b['tag']}'s "
            f"(above 0: {a['tag']} ahead); end {lead[-1]:+.1f}%", transform=bx.transAxes, fontsize=10, color=TEXT2, va="top")
    for g in (ax, bx):
        g.grid(axis="y", color=GRID, lw=0.8)
        for t in range(2020, 2027):
            for m in (1, 7):
                d = datetime(t, m, 1, tzinfo=timezone.utc)
                if x[0] <= d <= x[-1]:
                    g.axvline(d, color=GRID, lw=1.0, zorder=0)
        for side in ("top", "right"):
            g.spines[side].set_visible(False)
    bx.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7)))
    bx.xaxis.set_minor_locator(mdates.MonthLocator(bymonth=(4, 10)))
    bx.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.suptitle(f"Value per unit in BTC, walk-forward{a['tag']} vs walk-forward{b['tag']}, "
                 f"{x[0]:%-d %b %Y} - {x[-1]:%-d %b %Y} (real tape, daily)", fontsize=13, y=0.95)
    fig.savefig(sys.argv[3], dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
