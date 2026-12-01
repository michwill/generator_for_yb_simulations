"""A window's real path against generated paths over it: price, volatility, tails, cbBTC YB return (crvUSD = 1).

Reads results/windows/<window>.jsonl and its .paths.npz files (run_windows.py), prints the comparison and writes
results/windows/<window>-<gen>.png.

usage: uv run python synth/plot_window.py [window] [gen]       (defaults: 2y f4slice)
"""

import datetime as dt
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_trajectories import CTRL, GEN, GRID, INK, INK2, MUTED, REAL, SURFACE, ccdf, rolling_vol  # noqa: E402
from run_windows import WINDOWS  # noqa: E402

RES = Path(__file__).resolve().parents[1] / "results/windows"


def group(rows, paths_file, gen, method):
    sel = [r for r in rows if r["gen"] == gen and r["method"] == method]
    P = np.load(paths_file)["logp"].astype(float) if paths_file.exists() else None
    return sel, P


def main(window="2y", gen="f4slice"):
    win = WINDOWS[window]
    rows = [json.loads(line) for line in (RES / f"{window}.jsonl").read_text().splitlines()]
    real, Pr = group(rows, RES / f"{window}-real-identity.paths.npz", "real", "identity")
    ctrl, _ = group(rows, RES / f"{window}-real-bootstrap.paths.npz", "real", "bootstrap")
    gens, Pg = group(rows, RES / f"{window}-{gen}-bootstrap.paths.npz", gen, "bootstrap")
    assert len(gens) == len(Pg)
    real_lp = Pr[0]
    yr, yg = real[0]["cbbtc"]["yb_apy_par"], np.array([r["cbbtc"]["yb_apy_par"] for r in gens])

    def line(name, f, real_v, gen_v):
        gen_v = np.asarray(gen_v)
        print(f"{name:34} real {f.format(real_v):>8} | {gen} median {f.format(np.median(gen_v)):>8} "
              f"[10-90%: {f.format(np.percentile(gen_v, 10))}, {f.format(np.percentile(gen_v, 90))}]  "
              f"real's rank {np.mean(gen_v < real_v):.0%}")

    print(f"window {window}: {dt.datetime.fromtimestamp(win.T0, dt.UTC):%Y-%m-%d} + {win.H // 24} days, "
          f"{len(gens)} {gen} paths")
    for key, name, f in (("total_return", "BTC total return", "{:+.0%}"), ("vol_1h", "hourly vol (annualised)", "{:.0%}"),
                         ("vol_1d", "daily vol (annualised)", "{:.0%}"), ("max_dd", "max drawdown of BTC", "{:.0%}"),
                         ("kurt_1h", "hourly kurtosis", "{:.0f}")):
        line(name, f, real[0][key], [r[key] for r in gens])
    line("median rolling 30-day vol", "{:.0%}", np.median(rolling_vol(real_lp)), [np.median(rolling_vol(p)) for p in Pg])
    line("hours with |r| > 5%", "{:.0f}", np.sum(np.abs(np.diff(real_lp)) > 0.05), [np.sum(np.abs(np.diff(p)) > 0.05) for p in Pg])
    line("largest hourly move", "{:.1%}", np.abs(np.diff(real_lp)).max(), [np.abs(np.diff(p)).max() for p in Pg])
    line("cbBTC yb_apy_par (fundamental)", "{:.2%}", yr, yg)
    print(f"{'controls (real hourly, other texture)':34} " + ", ".join(f"{r['cbbtc']['yb_apy_par']:.2%}" for r in ctrl))
    vg = np.array([r["vol_1h"] for r in gens])
    near = np.abs(vg - real[0]["vol_1h"]) < 0.03
    print(f"{gen} paths within 3 pp of the real vol ({near.sum()}): yb_apy_par "
          + ", ".join(f"{v:.2%}" for v in np.sort(yg[near])))
    fit = np.polyfit(vg, yg, 2)
    print(f"quadratic fit of yb_apy_par on vol, at the real vol: {np.polyval(fit, real[0]['vol_1h']):.2%}; "
          f"corr {np.corrcoef(vg, yg)[0, 1]:.2f}")

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    dates = [dt.datetime.fromtimestamp(win.T0 + 3600 * h, dt.UTC) for h in range(len(real_lp))]
    fig, ax = plt.subplots(2, 2, figsize=(13, 8.6))
    a = ax[0, 0]
    for p in Pg:
        a.plot(dates, np.exp(p), color=MUTED, lw=0.7, alpha=0.75)
    a.plot([], [], color=MUTED, lw=1.2, label=f"{gen}: {len(Pg)} paths")
    a.plot(dates, np.exp(real_lp), color=REAL, lw=2, label="real BTC (Binance)")
    a.set_yscale("log")
    a.set_yticks([40e3, 60e3, 80e3, 100e3, 150e3, 200e3, 300e3])
    a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v / 1e3:.0f}k"))
    a.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    a.set_title(f"A. Hourly price paths from {dates[0]:%Y-%m-%d} (${np.exp(real_lp[0]):,.0f})")
    a.legend(frameon=False, loc="upper left")
    b = ax[0, 1]
    rv = np.array([rolling_vol(p) for p in Pg])
    lo, med, hi = np.percentile(rv, [10, 50, 90], axis=0)
    b.fill_between(dates[720:], lo, hi, color=GEN, alpha=0.18, lw=0, label=f"{gen}: 10-90% of paths")
    b.plot(dates[720:], med, color=GEN, lw=2, label=f"{gen}: median")
    b.plot(dates[720:], rolling_vol(real_lp), color=REAL, lw=2, label="real BTC")
    b.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    b.set_title("B. Volatility: rolling 30-day, annualised from hourly returns")
    b.legend(frameon=False, loc="upper left")
    for x in (a, b):
        x.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
        x.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    c = ax[1, 0]
    x, y = ccdf(np.concatenate([np.diff(p) for p in Pg]))
    c.loglog(x, y, color=GEN, lw=2, label=f"{gen} (pooled)")
    x, y = ccdf(np.diff(real_lp))
    c.loglog(x, y, color=REAL, lw=2, label="real BTC")
    c.set_xlim(1e-3, 0.2)
    c.set_ylim(1e-5, 1)
    c.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))
    c.set_xlabel("|hourly log return|")
    c.set_ylabel("share of hours above")
    c.set_title("C. Tail of hourly moves")
    c.legend(frameon=False, loc="lower left")
    d = ax[1, 1]
    d.scatter(vg, yg, s=46, color=GEN, edgecolor=SURFACE, lw=1.5, label=f"{gen} paths", zorder=3)
    d.scatter([r["vol_1h"] for r in ctrl], [r["cbbtc"]["yb_apy_par"] for r in ctrl], s=46, color=CTRL,
              edgecolor=SURFACE, lw=1.5, label="real hourly path, other hours' texture", zorder=4)
    d.scatter([real[0]["vol_1h"]], [yr], s=90, color=REAL, edgecolor=SURFACE, lw=2, label="real tape", zorder=5)
    d.annotate(f"{yr:.2%}", (real[0]["vol_1h"], yr), xytext=(-10, 10), textcoords="offset points", color=INK,
               ha="right")
    d.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    d.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    d.set_xlabel("hourly volatility of the path, annualised")
    d.set_ylabel("cbBTC yb_apy_par (fundamental)")
    d.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.02))
    d.set_title(f"D. cbBTC YB return vs volatility (median {gen}: {np.median(yg):.2%})")
    d.legend(frameon=False, loc="upper left")
    fig.suptitle(f"BTC over {dates[0]:%Y-%m-%d} .. {dates[-1]:%Y-%m-%d}: {gen} vs real (cbBTC live parameters, "
                 "crvUSD = 1)", x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = RES / f"{window}-{gen}.png"
    fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
