"""-gt23's fundamental value per unit over its test window (Jan 2023 - Jun 2024) against the chains from the same
start (-gs189, -ge23, -gf23), its catch-up segments shaded with their cost, and its gap to the price below.

  python plot_fund_23.py fund_series_23.json out.png      (the JSON from a daily extraction: chain -> [t, fund, gap, price])"""
import json
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

TEXT, TEXT2, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#f1f1f1"
COL = {"-gt23": "#257de0", "-gs189": "#f47230", "-ge23": "#00b894", "-gf23": "#f2a600"}  # categorical slots 1-4
LAB = {"-gt23": "-gt23: no A floor, A <= 60k, 1-day switch, event-driven", "-gs189": "-gs189 (full chain)",
       "-ge23": "-ge23: A floor, event-driven, 10% free level", "-gf23": "-gf23: A floor (chain A)"}
d = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)  # noqa: E731
# -gt23's catch-up segments (walkforward-gt23.log) and their fundamental change (the real segments' yb_apy)
CATCH = [("2023-01-01", "2023-01-18", -1.50, "A 96k -> 60k"), ("2023-01-18", "2023-01-31", -1.50, "A 60k -> 6k"),
         ("2023-03-16", "2023-04-30", -3.95, "A 18.7k -> 5k"), ("2024-01-16", "2024-02-02", -0.28, "A 22.5k -> 60k"),
         ("2024-02-13", "2024-03-21", -4.66, "A 56.6k -> 5.75k")]
SWITCH = ["2023-01-18", "2023-01-31", "2023-03-16", "2023-04-30", "2023-10-29", "2024-01-16", "2024-02-02", "2024-02-13",
          "2024-03-21"]

data = json.load(open(sys.argv[1]))
plt.rcParams.update({"font.size": 11, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
                     "ytick.color": TEXT2, "axes.edgecolor": GRID})
fig, (ax, bx) = plt.subplots(2, 1, figsize=(18, 9), sharex=True, gridspec_kw={"height_ratios": [2.6, 1], "hspace": 0.06})
for a in (ax, bx):
    for s0, s1, _, _ in CATCH:
        a.axvspan(d(s0), d(s1), color=SHADE, lw=0, zorder=0)
    for s in SWITCH:
        a.axvline(d(s), color="#b0b0b0", lw=0.7, ls="--", zorder=1)
    a.grid(axis="y", color=GRID, lw=0.8)
    a.set_axisbelow(True)
    for side in ("top", "right"):
        a.spines[side].set_visible(False)
ends = []
for k in ("-gs189", "-ge23", "-gf23", "-gt23"):
    R = np.array(data[k])
    x = [datetime.fromtimestamp(t, timezone.utc) for t in R[:, 0]]
    y = 100 * (R[:, 1] / R[0, 1] - 1)
    ax.plot(x, y, color=COL[k], lw=2.4 if k == "-gt23" else 1.5, zorder=4 if k == "-gt23" else 3, label=LAB[k])
    ends.append((y[-1], x[-1], k))
ends.sort()
last = -1e9
for y, x, k in ends:  # end labels, nudged apart
    yy = max(y, last + 1.1)
    ax.text(x, yy, f"  {y:+.1f}%  {k}", color=TEXT, va="center", fontsize=10.5)
    last = yy
tr = matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes)
for s0, s1, cost, what in CATCH:
    mid = d(s0) + (d(s1) - d(s0)) / 2
    ax.text(mid, 0.985, f"{cost:+.1f}", transform=tr, ha="center", va="top", fontsize=10, color=TEXT, fontweight="bold")
    ax.text(mid, 0.93, what, transform=tr, ha="center", va="top", fontsize=8, color=TEXT2, rotation=90)
ax.axhline(0, color=TEXT2, lw=0.8)
ax.set_ylabel("fundamental value per unit since Jan 2 2023 (%)")
ax.legend(loc="lower left", frameon=False, fontsize=10.5)
R = np.array(data["-gt23"])
x = [datetime.fromtimestamp(t, timezone.utc) for t in R[:, 0]]
g = 100 * R[:, 2]
bx.fill_between(x, 0, g, color=COL["-gt23"], alpha=0.25, lw=0)
bx.plot(x, g, color=COL["-gt23"], lw=1.2)
for lvl in (5, -5):
    bx.axhline(lvl, color=TEXT2, lw=0.8, ls=":")
bx.axhline(0, color=TEXT2, lw=0.8)
bx.set_ylabel("-gt23: scale / price - 1 (%)")
bx.text(0.005, 0.95, "dotted: the 5% re-decision trigger level", transform=bx.transAxes, fontsize=9, color=TEXT2, va="top")
bx.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
bx.xaxis.set_minor_locator(mdates.MonthLocator())
bx.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
fig.suptitle("-gt23 test, Jan 2023 - Jun 2024, real tape: fundamental value per unit (BTC) against the chains from the same "
             "start; shaded: -gt23's catch-up segments with their change in points; dashed: its switches", fontsize=12.5, y=0.96)
fig.savefig(sys.argv[2], dpi=110, bbox_inches="tight")
