"""TRD over time from chain_daily.py's JSON: 1 - redemption value / fundamental value per day (the discount a holder
redeeming that day would take; daily snapshots, so intraday peaks are missed), for a chain and optionally a reference
chain over the same span, with the chain's settings switches and catch-up segments marked.

  python plot_trd.py gf23_daily.json out.png [reference_daily.json ...]"""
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


def main():
    d = json.load(open(sys.argv[1]))
    S, R = d["segments"], np.array(d["rows"])
    x = [dt(t) for t in R[:, 0]]
    trd = 100 * (1 - R[:, 4] / R[:, 3])
    plt.rcParams.update({"font.size": 11, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
                         "ytick.color": TEXT2, "axes.edgecolor": GRID})
    fig, ax = plt.subplots(figsize=(20, 7))
    for s in S:
        if s["detached"]:
            ax.axvspan(dt(s["t0"]), dt(s["t1"]), color=SHADE, lw=0, zorder=0)
        ax.axvline(dt(s["t0"]), color=TEXT2 if s["name"] == s["lab"] else LINE, lw=1.0 if s["name"] == s["lab"] else 0.7,
                   ls="--", zorder=1)
    for k, fref in enumerate(sys.argv[3:]):  # reference chains: the first orange, the next grey
        rd = json.load(open(fref))
        RR = np.array([r for r in rd["rows"] if R[0, 0] <= r[0] <= R[-1, 0]])
        rt = 100 * (1 - RR[:, 4] / RR[:, 3])
        ax.plot([dt(t) for t in RR[:, 0]], rt, color=ORANGE if k == 0 and len(sys.argv) > 4 else TEXT2, lw=1.3, alpha=0.85,
                zorder=2, label=f"walk-forward{rd['tag']} (max {rt.max():.1f}%, mean {np.clip(rt, 0, None).mean():.2f}%)")
    ax.plot(x, trd, color=BLUE, lw=1.6, zorder=3,
            label=f"walk-forward{d['tag']} (max {trd.max():.1f}%, mean {np.clip(trd, 0, None).mean():.2f}%)")
    ax.axhline(0, color=TEXT2, lw=0.6)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_ylabel("TRD = 1 − redemption / fundamental value (%)")
    ax.legend(loc="upper right", frameon=False, fontsize=12)
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
    ax.xaxis.set_minor_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.text(0.005, 0.97, "dark dashed: half-yearly decisions; light dashed: re-decision switches; shaded: catch-up settings "
            f"(walk-forward{d['tag']}); daily snapshots, intraday peaks not shown", transform=ax.transAxes, fontsize=9,
            color=TEXT2, va="top")
    fig.suptitle(f"TRD over time, {dt(R[0, 0]):%b %Y} - {dt(R[-1, 0]):%b %Y} (real tape)", fontsize=13, y=0.98)
    fig.savefig(sys.argv[2], dpi=110, bbox_inches="tight")


if __name__ == "__main__":
    main()
