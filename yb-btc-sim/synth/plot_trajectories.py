"""Generated BTC trajectories against the real one over 2025-03-24 .. 2026-11-08, and their cbBTC YB returns.

Reads results/<gen>.jsonl and results/<gen>.paths.npz (run_mc.py), plus results/real-identity.* and
results/real-bootstrap.* (the historical run and its downscaling controls), writes results/<gen>-trajectories.png:
  A  hourly price paths (log scale)            B  rolling 30-day realised volatility of hourly returns
  C  tail of hourly |return| (CCDF, log-log)   D  cbBTC yb_apy_par against the path's hourly volatility

usage: uv run python synth/plot_trajectories.py [gen]      (default f4)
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

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
T0 = 1742774400
# Reference palette (dataviz skill), light mode: slot 1 blue = real, slot 2 orange = generator, slot 3 aqua = controls
SURFACE, INK, INK2, GRID, MUTED = "#ffffff", "#191919", "#666666", "#e4e3df", "#b9b8b3"
REAL, GEN, CTRL = "#257de0", "#f47230", "#00b894"


def load(name):
    rows = [json.loads(line) for line in (RES / f"{name}.jsonl").read_text().splitlines()]
    paths = np.load(RES / f"{name}.paths.npz")["logp"].astype(float)
    assert len(rows) == len(paths)
    return rows, paths


def rolling_vol(logp, w=720):
    r = np.diff(logp)
    c1 = np.concatenate([[0], np.cumsum(r)])
    c2 = np.concatenate([[0], np.cumsum(r * r)])
    m = (c1[w:] - c1[:-w]) / w
    v = (c2[w:] - c2[:-w]) / w - m * m
    return np.sqrt(np.maximum(v, 0) * 8766)


def ccdf(x):
    x = np.sort(np.abs(x))[::-1]
    return x, np.arange(1, len(x) + 1) / len(x)


def main(gen="f4"):
    real_rows, real_paths = load("real-identity")
    ctrl_rows, _ = load("real-bootstrap")
    rows, paths = load(gen)
    real = real_paths[0]
    hours = np.arange(len(real))
    dates = [dt.datetime.fromtimestamp(T0 + 3600 * h, dt.UTC) for h in hours]

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, ax = plt.subplots(2, 2, figsize=(13, 8.6))
    n = len(paths)

    a = ax[0, 0]
    for p in paths:
        a.plot(dates, np.exp(p), color=MUTED, lw=0.7, alpha=0.75)
    a.plot([], [], color=MUTED, lw=1.2, label=f"{gen}: {n} paths")
    a.plot(dates, np.exp(real), color=REAL, lw=2, label="real BTC (Pyth)")
    a.set_yscale("log")
    a.set_yticks([40e3, 60e3, 80e3, 100e3, 150e3, 200e3])
    a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v / 1e3:.0f}k"))
    a.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    a.set_title("A. Hourly price paths from 2025-03-24 ($86,083)")
    a.legend(frameon=False, loc="upper left")

    b = ax[0, 1]
    rv = np.array([rolling_vol(p) for p in paths])
    d30 = dates[720:]
    lo, med, hi = np.percentile(rv, [10, 50, 90], axis=0)
    b.fill_between(d30, lo, hi, color=GEN, alpha=0.18, lw=0, label=f"{gen}: 10-90% of paths")
    b.plot(d30, med, color=GEN, lw=2, label=f"{gen}: median")
    b.plot(d30, rolling_vol(real), color=REAL, lw=2, label="real BTC")
    b.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    b.set_title("B. Volatility: rolling 30-day, annualised from hourly returns")
    b.legend(frameon=False, loc="upper left")
    for x in (a, b):
        x.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
        x.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))

    c = ax[1, 0]
    allr = np.concatenate([np.diff(p) for p in paths])
    x, y = ccdf(allr)
    c.loglog(x, y, color=GEN, lw=2, label=f"{gen} (pooled, kurtosis {np.median([r['kurt_1h'] for r in rows]):.0f} median)")
    x, y = ccdf(np.diff(real))
    c.loglog(x, y, color=REAL, lw=2, label=f"real BTC (kurtosis {real_rows[0]['kurt_1h']:.0f})")
    c.set_xlim(1e-3, 0.2)
    c.set_ylim(1e-5, 1)
    c.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))
    c.set_xlabel("|hourly log return|")
    c.set_ylabel("share of hours above")
    c.set_title("C. Tail of hourly moves")
    c.legend(frameon=False, loc="lower left")

    d = ax[1, 1]
    v = np.array([r["vol_1h"] for r in rows])
    yb = np.array([r["cbbtc"]["yb_apy_par"] for r in rows])
    d.scatter(v, yb, s=46, color=GEN, edgecolor=SURFACE, lw=1.5, label=f"{gen} paths", zorder=3)
    cv = [r["vol_1h"] for r in ctrl_rows]
    cy = [r["cbbtc"]["yb_apy_par"] for r in ctrl_rows]
    d.scatter(cv, cy, s=46, color=CTRL, edgecolor=SURFACE, lw=1.5, label="real hourly path, other hours' texture",
              zorder=4)
    d.scatter([real_rows[0]["vol_1h"]], [real_rows[0]["cbbtc"]["yb_apy_par"]], s=90, color=REAL, edgecolor=SURFACE,
              lw=2, label="real tape", zorder=5)
    d.annotate(f"{real_rows[0]['cbbtc']['yb_apy_par']:.2%}", (real_rows[0]["vol_1h"], real_rows[0]["cbbtc"]["yb_apy_par"]),
               xytext=(8, 6), textcoords="offset points", color=INK)
    d.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    d.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    d.set_xlabel("hourly volatility of the path, annualised")
    d.set_ylabel("cbBTC yb_apy_par")
    d.set_title(f"D. cbBTC YB return vs volatility (median {gen}: {np.median(yb):.2%})")
    d.legend(frameon=False, loc="upper left")

    fig.suptitle(f"BTC trajectories: {gen} vs real, 2025-03-24 .. 2026-11-08 (cbBTC live parameters, crvUSD = 1)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = RES / f"{gen}-trajectories.png"
    fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
