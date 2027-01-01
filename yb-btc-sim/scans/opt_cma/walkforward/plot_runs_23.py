"""All test runs from -gs189's end-2022 state over their window (Jan 2 2023 - Jun 30 2024, real tape): fundamental value
and redemption value per unit since Jan 2 2023, one panel each (user, 2027-01-01).

  python plot_runs_23.py series_23_all.json out.png   (chain -> [[t, fundamental change, redemption change, gap], ...])"""
import json
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

TEXT, TEXT2, GRID, SHADE = "#191919", "#666666", "#e6e6e6", "#f3f3f3"
# categorical slots 1-8 in order (validated: scripts/validate_palette.js, light); names at the line ends carry identity
RUNS = [("-gu23", "#257de0", "hourly trigger, no A floor, 3-day ramps"),
        ("-gv23", "#f47230", "hourly trigger, A floor"),
        ("-ge23", "#00b894", "A floor, event-driven, 10% free level"),
        ("-gf23", "#f2a600", "A floor, half-yearly (chain A)"),
        ("-gs189", "#ee7fac", "the chain (no A floor)"),
        ("-gj23", "#008a17", "A floor, A <= 60k, 1-day switch"),
        ("-gk23", "#6a4ce2", "A floor, 1-day switch, daily trigger"),
        ("-gt23", "#ec4647", "no A floor, A <= 60k, event-driven")]
EPIS = [("2023-03-09", "2023-06-15", "SVB dip and V"), ("2023-10-20", "2023-12-10", "Q4 2023 breakout"),
        ("2024-02-08", "2024-03-15", "Feb-Mar 2024 rally")]
d = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)  # noqa: E731

data = json.load(open(sys.argv[1]))
plt.rcParams.update({"font.size": 11, "text.color": TEXT, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
                     "ytick.color": TEXT2, "axes.edgecolor": GRID})
fig, axes = plt.subplots(2, 1, figsize=(17, 11), sharex=True, gridspec_kw={"hspace": 0.08})
for i, (a, col, lab) in enumerate(zip(axes, (1, 2), ("fundamental value per unit since Jan 2 2023 (%)",
                                                      "redemption value per unit since Jan 2 2023 (%)"))):
    for s0, s1, name in EPIS:
        a.axvspan(d(s0), d(s1), color=SHADE, lw=0, zorder=0)
        if i == 0:
            a.text(d(s0) + (d(s1) - d(s0)) / 2, 1.0, name, transform=matplotlib.transforms.blended_transform_factory(
                a.transData, a.transAxes), ha="center", va="bottom", fontsize=9.5, color=TEXT2)
    a.grid(axis="y", color=GRID, lw=0.8)
    a.set_axisbelow(True)
    for side in ("top", "right"):
        a.spines[side].set_visible(False)
    a.axhline(0, color=TEXT2, lw=0.8)
    ends = []
    for k, c, _ in RUNS:
        R = np.array(data[k])
        x = [datetime.fromtimestamp(t, timezone.utc) for t in R[:, 0]]
        y = 100 * R[:, col]
        a.plot(x, y, color=c, lw=2.0, zorder=3, label=k if i == 0 else None)
        ends.append((y[-1], x[-1], k, c))
    ends.sort()
    lo, hi = a.get_ylim()
    step = (hi - lo) * 0.032
    last = -1e9
    for y, x, k, c in ends:  # names at the line ends, nudged apart
        yy = max(y, last + step)
        a.plot([x], [y], "o", color=c, ms=5, zorder=4)
        a.text(x, yy, f"   {y:+.1f}%  {k}", color=TEXT, va="center", fontsize=10)
        last = yy
    a.set_ylabel(lab)
axes[0].legend([plt.Line2D([], [], color=c, lw=2.4) for _, c, _ in RUNS], [f"{k}: {t}" for k, _, t in RUNS],
               loc="upper left", ncol=2, frameon=False, fontsize=10)
axes[1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
axes[1].xaxis.set_minor_locator(mdates.MonthLocator())
axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
axes[1].set_xlim(d("2023-01-01"), d("2024-08-20"))
fig.suptitle("Test runs from the same end-2022 state, real tape Jan 2023 - Jun 2024 (F4 v18.9): value per unit in BTC; "
             "shaded: the hard episodes", fontsize=13, y=0.94)
fig.savefig(sys.argv[2], dpi=110, bbox_inches="tight")
