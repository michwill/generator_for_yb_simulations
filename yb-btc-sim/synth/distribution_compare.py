"""Return distributions of real BTC and F4 paths at horizons 1 h .. 1 week, as in the F4 report's Figure 4.

Two spans:
  history  2017-08-17 .. 2026-10-31: Binance BTCUSDT 1h closes against 40 F4 paths run from the model's origin
           (2016-07-09, $650), over the same dates. The report compares the same span with one path (seed 42).
  2y       2024-11-30 .. 2026-11-30: Binance (kline cache) against 40 F4 slices of the same dates and 40 F4
           continuations from the real price (synth/f4_paths.py).
Per horizon h: log returns over h hours, overlapping (one per hour; missing real hours skipped). Level: the standard
deviation. Shape: |r| / sd at the 99% and 99.9% quantiles, the share beyond 3 sd and 5 sd, the excess kurtosis. For F4,
each statistic per path (median and 10-90% across paths) and pooled.

usage: uv run python synth/distribution_compare.py      -> results/distributions/*.png, *.csv and a printed table
"""

import glob
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import YB_CORRELATIONS  # noqa: E402
from f4_paths import HALVING2_TS, P_BASE, F4StepOscillatorGenerator, f4_hourly  # noqa: E402
from plot_trajectories import GEN, GRID, INK, INK2, MUTED, REAL, SURFACE  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/distributions"
HORIZONS = [(1, "1 hour"), (4, "4 hours"), (12, "12 hours"), (24, "1 day"), (72, "3 days"), (168, "1 week")]
CONT = "#00b894"  # slot 3: the continuation
N_SEEDS = 40
T_2Y, H_2Y = 1732924800, 17520
CACHE = ROOT / "data/klines-cache/btcusdt-1s-close.f64"
E0 = 1730419200


def real_history():
    fs = sorted(glob.glob(str(YB_CORRELATIONS / "data/binance/BTCUSDT-1h/*.parquet")))
    df = pd.concat([pd.read_parquet(f, columns=["t", "close"]) for f in fs]).drop_duplicates("t").sort_values("t")
    t0, t1 = int(df.t.iloc[0]), int(df.t.iloc[-1])
    lp = np.full((t1 - t0) // 3600 + 1, np.nan)
    lp[(df.t.values - t0) // 3600] = np.log(df.close.values)
    return t0, lp


def real_2y():
    close = np.memmap(CACHE, mode="r", dtype=np.float64)
    a = T_2Y - 1 - E0
    return np.log(np.asarray(close[a:a + H_2Y * 3600 + 1:3600]))


def returns(lp, h):
    r = lp[h:] - lp[:-h]
    return r[np.isfinite(r)]


def shape(r):
    sd = r.std()
    z = np.abs(r - r.mean()) / sd
    return {"sd": sd, "q99": np.quantile(z, 0.99), "q999": np.quantile(z, 0.999), "p3": np.mean(z > 3),
            "p5": np.mean(z > 5), "kurt": np.mean(z ** 4) - 3}


def summarize(name, real_lp, gen_lps):
    rows = []
    for h, label in HORIZONS:
        rs = shape(returns(real_lp, h))
        per = pd.DataFrame([shape(returns(g, h)) for g in gen_lps])
        pooled = shape(np.concatenate([returns(g, h) for g in gen_lps]))
        for k in rs:
            rows.append({"span": name, "horizon": label, "stat": k, "real": rs[k], "gen_median": per[k].median(),
                         "gen_p10": per[k].quantile(0.1), "gen_p90": per[k].quantile(0.9),
                         "real_rank": float(np.mean(per[k] < rs[k])), "gen_pooled": pooled[k]})
    return pd.DataFrame(rows)


def print_table(df, title):
    print(f"\n{title}")
    fmt = {"sd": "{:.2%}", "q99": "{:.2f}", "q999": "{:.2f}", "p3": "{:.2%}", "p5": "{:.3%}", "kurt": "{:.1f}"}
    names = {"sd": "sd of log return", "q99": "99% |r| / sd", "q999": "99.9% |r| / sd", "p3": "share beyond 3 sd",
             "p5": "share beyond 5 sd", "kurt": "excess kurtosis"}
    for stat in fmt:
        print(f"  {names[stat]}")
        for _, r in df[df.stat == stat].iterrows():
            f = fmt[stat]
            print(f"    {r.horizon:>8}: real {f.format(r.real):>8} | F4 median {f.format(r.gen_median):>8} "
                  f"[{f.format(r.gen_p10)}, {f.format(r.gen_p90)}] pooled {f.format(r.gen_pooled):>8} | "
                  f"real's rank {r.real_rank:.0%}")


def density_panels(series, title, out):
    """series: list of (label, short, color, [log price paths]) with the real one first (a single path)."""
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, axes = plt.subplots(3, 2, figsize=(12.5, 12))
    for ax, (h, label) in zip(axes.flat, HORIZONS):
        real_r = returns(series[0][3][0], h)
        sd = real_r.std()
        edges = np.linspace(-10 * sd, 10 * sd, 121)
        mid = (edges[1:] + edges[:-1]) / 2
        width = edges[1] - edges[0]
        sds = []
        for i, (lab, short, col, paths) in enumerate(series):
            if i == 0:
                d, _ = np.histogram(real_r, bins=edges)
                d = d / (len(real_r) * width)
                ax.step(mid, np.where(d > 0, d, np.nan), where="mid", color=col, lw=2, label=lab, zorder=5)
                sds.append(f"real {sd:.2%}")
                continue
            dens = []
            for p in paths:
                r = returns(p, h)
                c, _ = np.histogram(r, bins=edges)
                dens.append(c / (len(r) * width))
            dens = np.array(dens)
            lo, hi = np.percentile(dens, [10, 90], axis=0)
            ax.fill_between(mid, np.where(hi > 0, lo, np.nan), np.where(hi > 0, hi, np.nan), step="mid", color=col,
                            alpha=0.18, lw=0)
            pooled = dens.mean(axis=0)
            ax.step(mid, np.where(pooled > 0, pooled, np.nan), where="mid", color=col, lw=1.6,
                    label=f"{lab}: all paths (band: 10-90% of paths)")
            sds.append(f"{short} {np.median([returns(p, h).std() for p in paths]):.2%}")
        ax.set_yscale("log")
        ax.set_ylim(bottom=max(0.5 / (len(real_r) * width), 1e-4 / width))
        ax.set_xlim(edges[0], edges[-1])
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0 if h >= 24 else 1))
        ax.set_title(f"{label}. sd: {', '.join(sds)}")
        ax.set_xlabel("log return")
        ax.set_ylabel("probability density")
    axes[0, 0].legend(frameon=False, loc="upper left", fontsize=8)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out, dpi=120)
    print("wrote", out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0, real_lp = real_history()
    t_end = t0 + 3600 * (len(real_lp) - 1)
    n_hours = (1795996800 - HALVING2_TS) // 3600  # the model's origin .. 2026-11-30
    full = [np.log(F4StepOscillatorGenerator().generate(n_steps=n_hours, initial_price=P_BASE, seed=s)["prices"])
            for s in range(1, N_SEEDS + 1)]
    k0, k1 = (t0 - HALVING2_TS) // 3600, (t_end - HALVING2_TS) // 3600
    hist = summarize("history", real_lp, [f[k0:k1 + 1] for f in full])
    print_table(hist, "2017-08-17 .. 2026-10-31: real (Binance 1h) vs 40 F4 paths from 2016, same dates")
    density_panels([("real BTC 2017-08 .. 2026-10", "real", REAL, [real_lp]),
                    ("F4 from 2016", "F4", GEN, [f[k0:k1 + 1] for f in full])],
                   "Log-return distributions, 2017-08-17 .. 2026-10-31: real vs 40 F4 paths",
                   OUT / "history.png")

    r2 = real_2y()
    j0 = (T_2Y - HALVING2_TS) // 3600
    sl = [f[j0:j0 + H_2Y + 1] for f in full]
    co = [f4_hourly(T_2Y, H_2Y, float(np.exp(r2[0])), s, "conditional")["logp"] for s in range(1, N_SEEDS + 1)]
    two_s = summarize("2y slice", r2, sl)
    two_c = summarize("2y continuation", r2, co)
    print_table(two_s, "2024-11-30 .. 2026-11-30: real vs 40 F4 slices (from 2016)")
    print_table(two_c, "2024-11-30 .. 2026-11-30: real vs 40 F4 continuations from the real price")
    density_panels([("real BTC 2024-11 .. 2026-11", "real", REAL, [r2]), ("F4 slice from 2016", "slice", GEN, sl),
                    ("F4 continuation from the real price", "continuation", CONT, co)],
                   "Log-return distributions, 2024-11-30 .. 2026-11-30: real vs F4 (slice and continuation)",
                   OUT / "2y.png")
    pd.concat([hist, two_s, two_c]).to_csv(OUT / "distribution_compare.csv", index=False)


if __name__ == "__main__":
    main()
