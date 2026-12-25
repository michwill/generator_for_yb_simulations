import sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
D, out = Path(sys.argv[1]), sys.argv[2]
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
S = [("M", "M pick (A 99,872)", "#257de0", 2.0), ("live", "live (A 50,000)", "#00b894", 1.4), ("G", "G pick, -g3 (A 5,009)", "#f47230", 1.4)]
z = {w: dict(np.load(D / f"{w}.npz")) for w, *_ in S}
dt = lambda t: np.array([datetime.fromtimestamp(x, timezone.utc).replace(tzinfo=None) for x in t])
for w in z: z[w]["d"] = dt(z[w]["t"])
plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False})
fig = plt.figure(figsize=(13, 10.5))
gs = fig.add_gridspec(3, 2, height_ratios=[1, 1, 1.15], hspace=0.38, wspace=0.12)
axP, axT = fig.add_subplot(gs[0, :]), fig.add_subplot(gs[1, :])
axZP, axZT = fig.add_subplot(gs[2, 0]), fig.add_subplot(gs[2, 1])
z0, z1 = datetime(2020, 3, 6), datetime(2020, 4, 20)
def price_panel(ax, zoom):
    m = z["M"]; ax.plot(m["d"], m["price"], color=INK, lw=1.0, label="BTC price")
    for w, lab, c, lw in S:
        ax.plot(z[w]["d"], z[w]["scale"], color=c, lw=lw, label=f"price_scale, {lab}")
    ax.set_ylabel("USD"); ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
def trd_panel(ax):
    for w, lab, c, lw in S:
        ax.plot(z[w]["d"], 100 * z[w]["trd"], color=c, lw=lw, label=lab)
    ax.set_ylabel("TRD, % below fundamental value"); ax.axhline(0, color=INK2, lw=0.6)
for ax in (axP, axT, axZP, axZT):
    ax.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
price_panel(axP, False); trd_panel(axT)
price_panel(axZP, True); trd_panel(axZT)
for ax in (axP, axT):
    ax.set_xlim(datetime(2020, 1, 1), datetime(2020, 7, 1)); ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.axvspan(z0, z1, color="#f3f3f3", zorder=0)
for ax in (axZP, axZT):
    ax.set_xlim(z0, z1); ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO)); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
axZP.set_ylim(3500, 9500)
axP.set_title("Real H1 2020 (fresh pools from Jan 1): BTC price and each setting's price_scale", loc="left", color=INK, fontsize=11)
axT.set_title("TRD = 1 - market-marked value / fundamental value (price_scale)", loc="left", color=INK, fontsize=11)
axZP.set_title("Zoom Mar 6 - Apr 20: price and price_scale", loc="left", color=INK, fontsize=11)
axZT.set_title("Zoom Mar 6 - Apr 20: TRD", loc="left", color=INK, fontsize=11)
axP.legend(loc="lower right", frameon=False, fontsize=9, ncol=2); axT.legend(loc="upper right", frameon=False, fontsize=9)
m = z["M"]; k = int(np.argmax(m["trd"]))
axZT.annotate(f"M peak {100 * m['trd'][k]:.0f}%\nMar 13 02:20, BTC {m['price'][k]:,.0f}\nscale {m['scale'][k]:,.0f}", xy=(m["d"][k], 100 * m["trd"][k]),
              xytext=(m["d"][k] + (z1 - z0) * 0.22, 100 * m["trd"][k] - 14), fontsize=9, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
for w, lab, c, lw in S:
    r = z[w]; k = int(np.argmax(r["trd"])); after = np.nonzero(r["trd"][k:] < 0.01)[0]
    if len(after) and w != "M":
        pass
fig.text(0.01, 0.005, "M chain (-m189, F4 v18.9, A <= 100k) H1 2020 pick vs -g3's G pick and live on the real tape; trace every 100 s. "
         "TRD relative to the start (fresh pool at value).", fontsize=8, color=INK2)
fig.savefig(out, dpi=130, bbox_inches="tight", facecolor="white")
print(out)
