"""Plot a re-decision chain's half-year from scale_path.py's JSON: BTC price and the pool's price_scale (daily
snapshots along the settings in force), the gap below with the re-decision trigger bands, each switch (solid) and
the cut it was decided at (dotted), detached-objective segments shaded, each segment's settings on top.

  python plot_scale_path.py gs189-2020-01.json out.png"""
import json
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE = "#257de0", "#f47230"  # categorical slots 1, 2 (light)
TEXT, TEXT2, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#f1f1f1"


def dt(t: int) -> datetime:
    return datetime.fromtimestamp(t, timezone.utc)


def main() -> None:
    d = json.load(open(sys.argv[1]))
    S, D = d["segments"], d["days"]
    x = [dt(r[0]) for r in D]
    price, scale = [r[1] for r in D], [r[2] for r in D]
    gap = [100 * (r[2] / r[1] - 1) for r in D]
    plt.rcParams.update({"font.size": 9, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
                         "ytick.color": TEXT2, "axes.edgecolor": GRID})
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(14, 8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1], "hspace": 0.06})
    for a in (ax, bx):
        for s in S:
            if s["detached"]:
                a.axvspan(dt(s["t0"]), dt(s["t1"]), color=SHADE, lw=0, zorder=0)
        for s in S[1:]:
            a.axvline(dt(s["t0"]), color=TEXT2, lw=1, zorder=1)
            a.axvline(dt(s["cut"]), color=TEXT2, lw=0.8, ls=":", zorder=1)
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_axisbelow(True)
        for side in ("top", "right"):
            a.spines[side].set_visible(False)
    ax.plot(x, price, color=BLUE, lw=2, label="BTC price", zorder=3)
    ax.plot(x, scale, color=ORANGE, lw=2, label="pool price_scale", zorder=3)
    ax.text(x[-1], price[-1], "  BTC", color=TEXT, va="center", fontsize=9)
    ax.text(x[-1], scale[-1], "  scale", color=TEXT, va="bottom", fontsize=9)
    ax.set_ylabel("USD")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.legend(loc="lower left", frameon=False)
    tr = matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes)
    for k, s in enumerate(S):  # two staggered rows, so short segments' labels don't collide
        mid = dt((s["t0"] + s["t1"]) // 2)
        kind = "catch-up" if s["detached"] else ("regular" if s["name"] == d["lab"] else "re-attached")
        name = dt(s["t0"]).strftime("%b %-d") if s["name"] == d["lab"] else s["name"]
        y = 1.01 if k % 2 == 0 else 1.13
        ax.plot([mid, mid], [1.0, y], transform=tr, color=GRID, lw=0.8, clip_on=False)
        ax.text(mid, y, f"{name} · {kind}\nA {s['A'] / 1000:.0f}k · {s['fee'] * 1e4:.0f} bp\nRPF {s['rpf']:.2f} · storm {s['storm']:.2f}",
                transform=tr, ha="center", va="bottom", fontsize=7.5, color=TEXT, linespacing=1.25)
    bx.plot(x, gap, color=ORANGE, lw=2, zorder=3)
    for y, ls in ((5, "--"), (-5, "--"), (2, ":"), (-2, ":")):
        bx.axhline(y, color=TEXT2, lw=0.8, ls=ls, zorder=2)
    bx.axhline(0, color=TEXT2, lw=0.6, zorder=2)
    bx.text(0.01, 0.95, "dashed ±5%: detached (3 days in a row → re-decide)\ndotted ±2%: re-attached (3 days in a row, after a catch-up)",
            transform=bx.transAxes, color=TEXT2, fontsize=7.5, va="top")
    bx.set_ylabel("scale / price − 1 (%)")
    bx.xaxis.set_major_locator(mdates.MonthLocator())
    bx.xaxis.set_minor_locator(mdates.WeekdayLocator(byweekday=0))
    bx.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.suptitle(f"walk-forward{d['tag']}, {d['lab']}: BTC price and the pool's price_scale (daily snapshots) - solid lines: "
                 f"settings switches; dotted: the day each re-decision was cut; shaded: catch-up (detached objective)",
                 fontsize=10, color=TEXT, y=1.07)
    fig.savefig(sys.argv[2], dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    main()
