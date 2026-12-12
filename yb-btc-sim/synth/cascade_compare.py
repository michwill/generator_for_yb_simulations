"""Fast crashes in real BTC and in F4 with and without its deleveraging cascades (enable_deleveraging_cascade).

The generator's cascade (2026-12-10): a Poisson clock (0.5 a year, 30-day cooldown) arms it, the next sharp down-shock
starts a 48-96 h waterfall (a heavy-tailed drift of about -25% to -48%, volatility boosted), then a 48-108 h partial
refill (15-80% of the drop, or a dead-cat bounce below 12% in 11% of cascades). With the flag off the paths are the
previous version's bit for bit (same seeds).

Per path: crash episodes (runs merged within SEP_H hours, the worst hour kept) of
  72 h falls      the 72 h log return at most ln(1 + x), x = -20%, -25%, -30%, -40%
  30-day drops    the price at least 30% / 40% below its trailing 30-day high (2026-12-05: -43%)
and after each 72 h fall of at least 20% (from the start of its worst 72 h to the bottom, the end of it): the rebound,
the highest price in the next 5 days and the price 7 days on, as shares of the fall regained, and the further fall in
the next 14 days (a second leg).
Spans: real Binance 1 h closes 2017-08-17 .. 2026-12-05 20:00 against N_SLICE F4 paths from the model's origin over
the same dates; real 2024-11-30 .. 2026-12-05 against N_CONT continuations from the real price (as the scans' paths).

usage: uv run python synth/cascade_compare.py [--plot-only]   -> results/cascade_compare/{summary.txt, stats.npz, cascades.png}
"""

import argparse
import multiprocessing as mp
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dec2026_move import real_hourly  # noqa: E402
from f4_paths import F4_V5, HALVING2_TS, P_BASE, f4_hourly  # noqa: E402
from plot_trajectories import GEN, GRID, INK, INK2, MUTED, REAL, SURFACE  # noqa: E402
from windows import E1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/cascade_compare"
T_2Y = 1732924800  # 2024-11-30 00:00, where the scans' continuations start
T_END = E1  # the kline cache's end, 2026-12-05 20:00
FALLS = (-0.20, -0.25, -0.30, -0.40)
DROPS = (-0.30, -0.40)
SEP_H = 24 * 14
N_SLICE, N_CONT = 200, 1000
ON = F4_V5  # the fifth version, as this compare was made (the generator has moved on: f4_paths.F4_V5)
OFF = replace(F4_V5, enable_deleveraging_cascade=False)
OLD = "#9aa0a6"  # F4 without cascades: muted grey (the previous version)


def episodes(x, thr):
    idx = np.flatnonzero(np.isfinite(x) & (x <= thr))
    if not len(idx):
        return []
    groups = np.split(idx, np.flatnonzero(np.diff(idx) > SEP_H) + 1)
    return [int(g[np.argmin(x[g])]) for g in groups]


def drop30(lp):
    """Log price over its trailing 30-day (720 h) high, NaN for the first 720 h."""
    from numpy.lib.stride_tricks import sliding_window_view
    w = 720
    m = np.full(len(lp), np.nan)
    v = np.where(np.isfinite(lp), lp, -np.inf)
    m[w - 1:] = sliding_window_view(v, w).max(axis=1)
    return np.where(np.isfinite(m) & (m > -np.inf), lp - m, np.nan)


def crash_stats(lp):
    """Episode counts and per-crash rebounds of one log-price series."""
    r72 = np.full(len(lp), np.nan)
    r72[72:] = lp[72:] - lp[:-72]
    d30 = drop30(lp)
    out = {f"f{-round(x * 100)}": len(episodes(r72, np.log1p(x))) for x in FALLS}
    out.update({f"d{-round(x * 100)}": len(episodes(d30, np.log1p(x))) for x in DROPS})
    reb = []
    for j in episodes(r72, np.log1p(-0.20)):
        fall = -r72[j]
        if j + 336 >= len(lp) or not np.isfinite(lp[j:j + 337]).all():
            continue
        reb.append(((lp[j:j + 121].max() - lp[j]) / fall, (lp[j + 168] - lp[j]) / fall,
                    np.expm1(lp[j:j + 337].min() - lp[j]), np.expm1(-fall)))
    out["reb"] = np.array(reb).reshape(-1, 4)
    out["hours"] = int(np.isfinite(lp).sum())
    return out


def _slice(args):
    seed, cascade, n_model, k0 = args
    x = f4_hourly(HALVING2_TS, n_model, P_BASE, 10_000 + seed, "slice", ON if cascade else OFF)["logp"]
    return crash_stats(x[k0:])


def _cont(args):
    seed, cascade, h_c, p0 = args
    return crash_stats(f4_hourly(T_2Y, h_c, p0, seed, "conditional", ON if cascade else OFF)["logp"])


def pooled(stats):
    yrs = sum(s["hours"] for s in stats) / 8766
    rates = {k: sum(s[k] for s in stats) / yrs for k in stats[0] if k[0] in "fd"}
    per_path = {k: np.array([s[k] for s in stats]) for k in rates}
    reb = np.concatenate([s["reb"] for s in stats]) if stats else np.zeros((0, 4))
    return rates, per_path, reb, yrs


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0, lp = real_hourly()
    i2 = (T_2Y - t0) // 3600
    real_all, real_2y = crash_stats(lp), crash_stats(lp[i2:])
    n_model = (T_END - HALVING2_TS) // 3600
    k0 = (t0 - HALVING2_TS) // 3600
    h_c = (T_END - T_2Y) // 3600
    p0 = float(np.exp(lp[i2]))
    res = {}
    with mp.Pool(max(1, mp.cpu_count() - 2)) as pool:
        for cascade in (True, False):
            tag = "on" if cascade else "off"
            res[f"slice_{tag}"] = pool.map(_slice, [(s, cascade, n_model, k0) for s in range(1, N_SLICE + 1)])
            res[f"cont_{tag}"] = pool.map(_cont, [(s, cascade, h_c, p0) for s in range(1, N_CONT + 1)])
    lines = []
    say = lambda s="": (print(s), lines.append(s))  # noqa: E731
    stamp = lambda i: np.datetime_as_string(np.datetime64(t0 + 3600 * int(i), "s"), "D")  # noqa: E731
    r72 = np.full(len(lp), np.nan)
    r72[72:] = lp[72:] - lp[:-72]
    say(f"Real 72 h falls of 20% or more ({real_all['f20']}, merged within {SEP_H // 24} days): "
        + ", ".join(f"{stamp(j)} {np.expm1(r72[j]):+.0%}" for j in episodes(r72, np.log1p(-0.20))))
    d30 = drop30(lp)
    say(f"Real 30-day drops of 30% or more ({real_all['d30']}): "
        + ", ".join(f"{stamp(j)} {np.expm1(d30[j]):+.0%}" for j in episodes(d30, np.log1p(-0.30))))
    keys = [f"f{-round(x * 100)}" for x in FALLS] + [f"d{-round(x * 100)}" for x in DROPS]
    head = "".join(f"{('72h <=' if k[0] == 'f' else '30d <=') + ' -' + k[1:] + '%':>11}" for k in keys)
    for span, real, a, b in [("2017-08-17 .. 2026-12-05", real_all, "slice_on", "slice_off"),
                             ("2024-11-30 .. 2026-12-05", real_2y, "cont_on", "cont_off")]:
        say(f"\n{span}: episodes per year (F4 pooled over paths; in brackets the share of paths with at least one)")
        say(f"{'':26}{head}")
        yrs = real["hours"] / 8766
        say(f"{'real':26}" + "".join(f"{real[k] / yrs:11.2f}" for k in keys))
        for name in (a, b):
            rates, per, _, _ = pooled(res[name])
            say(f"{'F4 ' + ('with' if name.endswith('on') else 'without') + ' cascades':26}"
                + "".join(f"{rates[k]:7.2f} ({(per[k] > 0).mean():.0%})".rjust(11) for k in keys))
    say("\nAfter each 72 h fall of at least 20%: median [10-90%] of the share of the fall regained at the 5-day high and "
        "7 days on, the further fall within 14 days, and the share of crashes regaining under 25% in 5 days")
    for span, real, names in [("2017-26", real_all, ("slice_on", "slice_off")), ("2024-26", real_2y, ("cont_on", "cont_off"))]:
        for name, R in [("real", real["reb"])] + [(n, pooled(res[n])[2]) for n in names]:
            if not len(R):
                say(f"  {span} {name:10s} no crashes")
                continue
            q = lambda c: f"{np.median(R[:, c]):+.0%} [{np.quantile(R[:, c], .1):+.0%}, {np.quantile(R[:, c], .9):+.0%}]"  # noqa: E731
            say(f"  {span} {name:10s} n {len(R):5d}  5-day high {q(0):22s} 7 days on {q(1):22s} further fall {q(2):22s} "
                f"under 25%: {(R[:, 0] < 0.25).mean():.0%}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    save = {"real_all_" + k: v for k, v in real_all.items()}
    save.update({"real_2y_" + k: v for k, v in real_2y.items()})
    for name, stats in res.items():
        rates, per, reb, yrs = pooled(stats)
        save.update({f"{name}_rate_{k}": v for k, v in rates.items()})
        save.update({f"{name}_n_{k}": v for k, v in per.items()})
        save[f"{name}_reb"], save[f"{name}_years"] = reb, yrs
    np.savez_compressed(OUT / "stats.npz", **save)
    plot()


def plot():
    z = np.load(OUT / "stats.npz")
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), facecolor=SURFACE)
    xs = [20, 25, 30, 40]
    for ax, span, real, a, b in [(axes[0], "2017–26: F4 from 2016 over the same dates", "real_all", "slice_on", "slice_off"),
                                 (axes[1], "2024-11-30 .. 2026-12-05: F4 continuations", "real_2y", "cont_on", "cont_off")]:
        yrs = float(z[f"{real}_hours"]) / 8766
        pos = lambda v: [x if x > 0 else np.nan for x in v]  # noqa: E731  (none: left off the log scale)
        rv = [float(z[f"{real}_f{x}"]) / yrs for x in xs]
        ax.plot(xs, pos(rv), "o-", color=REAL, lw=2, ms=8, label="real BTC")
        ax.plot(xs, pos([float(z[f"{a}_rate_f{x}"]) for x in xs]), "s-", color=GEN, lw=2, ms=8, label="F4 with cascades")
        ax.plot(xs, pos([float(z[f"{b}_rate_f{x}"]) for x in xs]), "^--", color=OLD, lw=2, ms=8,
                label="F4 without (previous)")
        for x, v in zip(xs, rv):
            if v == 0:
                ax.annotate("real: none", (x, 0.22), xycoords=("data", "axes fraction"), xytext=(0, 0),
                            textcoords="offset points", ha="center", fontsize=9, color=INK2)
        ax.set_yscale("log")
        ax.set_xticks(xs)
        ax.set_xticklabels([f"−{x}%" for x in xs])
        ax.set_xlabel("72 h fall at least")
        ax.set_title(span, fontsize=10, color=INK)
    axes[0].set_ylabel("crashes per year (merged within 14 days)")
    axes[0].legend(frameon=False, fontsize=9)
    ax = axes[2]
    for key, col, lab, kw in [("real_all_reb", REAL, "real 2017–26", {"lw": 2.2, "marker": "o", "ms": 5}),
                              ("slice_on_reb", GEN, "F4 with cascades", {"lw": 2}),
                              ("slice_off_reb", OLD, "F4 without", {"lw": 2, "ls": "--"})]:
        R = z[key]
        if len(R):
            x = np.sort(R[:, 0])
            ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=col, label=f"{lab} (n {len(R)})", **kw)
    ax.set_xlim(-0.1, 1.3)
    ax.set_xlabel("share of the 72 h fall regained at the 5-day high")
    ax.set_ylabel("share of crashes regaining at most this")
    ax.set_title("Rebound after falls of 20% or more, 2017–26", fontsize=10, color=INK)
    ax.legend(frameon=False, fontsize=9)
    for ax in axes:
        ax.set_facecolor(SURFACE)
        ax.grid(color=GRID, lw=0.6)
        ax.tick_params(colors=INK2)
        for s in ax.spines.values():
            s.set_color(MUTED)
    fig.tight_layout()
    fig.savefig(OUT / "cascades.png", dpi=120, facecolor=SURFACE)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plot-only", action="store_true")
    if ap.parse_args().plot_only:
        plot()
    else:
        main()
