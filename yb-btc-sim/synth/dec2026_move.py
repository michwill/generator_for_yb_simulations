"""The fall of 2026-12-03 ($59.4k to $51.4k in nine hours) against the real history and F4: is it still inside the
generator's distribution?

The event: the worst h-hour log return of hourly closes between 2026-12-02 00:00 and 2026-12-04 14:00 UTC (the end of
the kline cache), for h = 1, 4, 9, 24, 72, both as is and in units of the volatility before it (the return over the
sd of hourly returns in the 30 days before it, times sqrt(h)).
Its frequency: episodes (hours at or below the event's level, merged within 7 days) per year,
  real    Binance BTCUSDT 1 h closes 2017-08-17 .. 2026-10-31 (yb-correlations) and the kline cache from 2026-11-01;
  F4      N_SLICE paths from the model's origin (2016-07-09, $650) over the same dates, and N_CONT continuations from
          the real price at 2024-11-30 to 2026-12-04 14:00 (synth/f4_paths.py). F4 does not keep a seed's path when the
          run is longer, so these are fresh paths, not the scans' 100, which end at 2026-11-30.
Its level: the real price at the end against the continuations at the same hour, and the real return since 2025-01-01
and 2026-01-01 (the scans' windows) against the continuations' over the same hours.

usage: uv run python synth/dec2026_move.py [--plot-only]   -> results/dec2026_move/{move.png, summary.txt, stats.npz}
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import NullFormatter  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from distribution_compare import real_history  # noqa: E402
from f4_paths import HALVING2_TS, P_BASE, f4_hourly  # noqa: E402
from plot_trajectories import GEN, GRID, INK, INK2, MUTED, REAL, SURFACE  # noqa: E402
from windows import CACHE, E0, E1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/dec2026_move"
T_2Y = 1732924800  # 2024-11-30 00:00, where the scans' continuations start
T_EV0, T_END = 1796169600, E1  # the event's span: 2026-12-02 00:00 .. 2026-12-04 14:00
T_WIN = {"2025-01-01": 1735689600, "2026-01-01": 1767225600}
HORIZONS = [1, 4, 9, 24, 72]
VOL_DAYS = 30
SEP_H = 24 * 7
N_CONT, N_SLICE = 2000, 300


def real_hourly():
    """Hourly log closes from 2017-08-17 to T_END, the history files then the kline cache (2026-11-01 on)."""
    t0, lp = real_history()
    close = np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))
    t_c = 1793491200  # 2026-11-01 00:00
    n = (T_END - t0) // 3600 + 1
    out = np.full(n, np.nan)
    m = min(len(lp), (t_c - t0) // 3600)
    out[:m] = lp[:m]
    k = np.arange((t_c - t0) // 3600, n)
    out[k] = np.log(close[t0 + 3600 * k - 1 - E0])  # the close of the second before the hour
    return t0, out


def h_returns(lp, h):
    r = np.full(len(lp), np.nan)
    r[h:] = lp[h:] - lp[:-h]
    return r


def trailing_vol(lp):
    """Sd of hourly returns over the VOL_DAYS days ending at each hour (NaN for the first VOL_DAYS days)."""
    r1 = np.diff(lp, prepend=np.nan)
    w = 24 * VOL_DAYS
    ok = np.isfinite(r1)
    x = np.where(ok, r1, 0.0)
    c1, c2, cn = (np.concatenate([[0.0], np.cumsum(v)]) for v in (x, x * x, ok.astype(float)))
    n = cn[w:] - cn[:-w]
    mean = (c1[w:] - c1[:-w]) / np.maximum(n, 1)
    var = (c2[w:] - c2[:-w]) / np.maximum(n, 1) - mean ** 2
    out = np.full(len(lp), np.nan)
    out[w:] = np.sqrt(np.maximum(var[:-1], 0)) * np.where(n[:-1] > w / 2, 1, np.nan)  # the w hours before
    return out


def measures(lp, h):
    """Per hour t: the h-hour return ending at t and that return over the vol of the 30 days before t - h."""
    r = h_returns(lp, h)
    vol = trailing_vol(lp)
    z = np.full(len(lp), np.nan)
    z[h:] = r[h:] / (vol[:-h] * np.sqrt(h))
    return r, z


def episodes(x, thr):
    """Indices of the worst hour of each run of hours with x <= thr, runs merged within SEP_H hours."""
    idx = np.flatnonzero(np.isfinite(x) & (x <= thr))
    if not len(idx):
        return []
    groups = np.split(idx, np.flatnonzero(np.diff(idx) > SEP_H) + 1)
    return [g[np.argmin(x[g])] for g in groups]


def rate(paths, thr, which, years):
    n = sum(len(episodes(m[which], thr)) for m in paths)
    return n / (years * len(paths))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t0, lp = real_hourly()
    i_ev0, i_end = (T_EV0 - t0) // 3600, (T_END - t0) // 3600
    years_real = (len(lp) - 1) / (24 * 365.25)
    lines = []
    say = lambda s="": (print(s), lines.append(s))  # noqa: E731

    # ------------------------------------------------ the event
    ev = {}
    for h in HORIZONS:
        r, z = measures(lp, h)
        j = i_ev0 + int(np.nanargmin(r[i_ev0:i_end + 1]))
        jz = i_ev0 + int(np.nanargmin(z[i_ev0:i_end + 1]))
        ev[h] = dict(r=r[j], j=j, z=z[jz], jz=jz)
    vol_before = trailing_vol(lp)[ev[9]["j"] - 9] * np.sqrt(24 * 365)
    stamp = lambda i: np.datetime_as_string(np.datetime64(t0 + 3600 * int(i), "s"), "m").replace("T", " ")  # noqa: E731
    say(f"The move: hourly closes to {stamp(i_end)} UTC. Volatility in the 30 days before it: {vol_before:.0%} a year.")
    for h in HORIZONS:
        e = ev[h]
        say(f"  worst {h:2d} h: {np.expm1(e['r']):+.1%} (log {e['r']:+.3f}) ending {stamp(e['j'])}; "
            f"in 30-day vol units {e['z']:+.1f} ending {stamp(e['jz'])}")

    # ------------------------------------------------ F4
    p_2y = float(np.exp(lp[(T_2Y - t0) // 3600]))
    H_c = (T_END - T_2Y) // 3600
    cont = [f4_hourly(T_2Y, H_c, p_2y, seed)["logp"] for seed in range(1, N_CONT + 1)]
    n_model = (T_END - HALVING2_TS) // 3600
    k0 = (t0 - HALVING2_TS) // 3600
    slices = []
    for seed in range(1, N_SLICE + 1):
        x = f4_hourly(HALVING2_TS, n_model, P_BASE, 10_000 + seed, "slice")["logp"]
        slices.append(x[k0:])  # same hours as the real series
    say(f"\nF4: {N_SLICE} paths from the model's origin over the real history's dates, "
        f"{N_CONT} continuations from ${p_2y:,.0f} at 2024-11-30.")

    # ------------------------------------------------ frequencies
    say("\nEpisodes per year at least as deep as the move (merged within 7 days):")
    say(f"{'':22}{'real 2017-26':>14}{'F4 2017-26':>12}{'F4 2024-26':>12}   real episodes")
    years_cont = H_c / (24 * 365.25)
    stats = {}
    for kind in ("r", "z"):
        for h in HORIZONS:
            thr = ev[h][kind]
            m_real = dict(zip("rz", measures(lp, h)))
            m_sl = [dict(zip("rz", measures(x, h))) for x in slices]
            m_co = [dict(zip("rz", measures(x, h))) for x in cont]
            eps = episodes(m_real[kind], thr)
            rr = len(eps) / years_real
            rs, rc = rate(m_sl, thr, kind, years_real), rate(m_co, thr, kind, years_cont)
            stats[f"{kind}{h}"] = (thr, rr, rs, rc)
            lab = f"{h:2d} h {'return' if kind == 'r' else 'in vol units'}"
            dates = ", ".join(stamp(i)[:10] for i in eps if i < i_ev0)
            say(f"  {lab:20}{rr:14.2f}{rs:12.2f}{rc:12.2f}   {len(eps) - 1} before: {dates}")

    # ------------------------------------------------ level
    end = np.array([x[-1] for x in cont])
    q_end = (end < lp[i_end]).mean()
    say(f"\nLevel at {stamp(i_end)}: real ${np.exp(lp[i_end]):,.0f}; continuations median ${np.exp(np.median(end)):,.0f}, "
        f"10-90% ${np.exp(np.quantile(end, .1)):,.0f}-${np.exp(np.quantile(end, .9)):,.0f}; "
        f"real at the {q_end:.1%} quantile (lowest path ${np.exp(end.min()):,.0f}).")
    sl_end = np.array([x[-1] for x in slices])
    say(f"  F4 from the model's origin (unscaled), same hour: median ${np.exp(np.median(sl_end)):,.0f}, 10-90% "
        f"${np.exp(np.quantile(sl_end, .1)):,.0f}-${np.exp(np.quantile(sl_end, .9)):,.0f}; real at the "
        f"{(sl_end < lp[i_end]).mean():.1%} quantile")
    for name, tw in T_WIN.items():
        a = (tw - T_2Y) // 3600
        ret = np.array([x[-1] - x[a] for x in cont])
        real_ret = lp[i_end] - lp[(tw - t0) // 3600]
        real_30 = lp[(T_2Y + 3600 * 17520 - t0) // 3600] - lp[(tw - t0) // 3600]
        ret_30 = np.array([x[17520] - x[a] for x in cont])
        say(f"  since {name}: real {np.expm1(real_ret):+.0%} (to 2026-11-30: {np.expm1(real_30):+.0%}); "
            f"F4 median {np.expm1(np.median(ret)):+.0%}, 10% quantile {np.expm1(np.quantile(ret, .1)):+.0%}; "
            f"real at the {(ret < real_ret).mean():.1%} quantile (2026-11-30: {(ret_30 < real_30).mean():.1%})")

    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    qs = np.array([0.1, 0.25, 0.5, 0.75, 0.9])
    fan = np.quantile(np.array(cont), qs, axis=0)
    np.savez_compressed(OUT / "stats.npz", t0=t0, real=lp, cont_end=end, fan_q=qs, fan=fan, horizons=HORIZONS,
                        **{k: np.array(v) for k, v in stats.items()})
    plot()


def plot():
    z = np.load(OUT / "stats.npz")
    t0, lp, fan, qs = int(z["t0"]), z["real"], np.exp(z["fan"]), list(z["fan_q"])
    stats = {k: z[k] for k in z.files if k[0] in "rz" and k[1:].isdigit()}
    H_c = fan.shape[1] - 1
    i_end = (T_END - t0) // 3600
    stamp = np.datetime_as_string(np.datetime64(T_END, "s"), "m").replace("T", " ")

    # ------------------------------------------------ figure
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), facecolor=SURFACE, gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    dc = 3600 * np.arange(H_c + 1) / 86400
    for lo, hi, a in [(0.1, 0.9, 0.18), (0.25, 0.75, 0.3)]:
        ax.fill_between(dc, fan[qs.index(lo)], fan[qs.index(hi)], color=GEN, alpha=a, lw=0,
                        label=f"F4 {lo:.0%}-{hi:.0%}")
    ax.plot(dc, fan[qs.index(0.5)], color=GEN, lw=1.5, label="F4 median")
    ra = (T_2Y - t0) // 3600
    ax.plot(dc, np.exp(lp[ra:ra + H_c + 1]), color=REAL, lw=1.5, label="real (Binance)")
    ax.set_yscale("log")
    ax.set_ylim(45e3, 135e3)
    ax.set_yticks([50e3, 60e3, 75e3, 100e3, 125e3])
    ax.set_yticklabels(["$50k", "$60k", "$75k", "$100k", "$125k"])
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(axis="y", which="minor", length=0)
    ax.annotate(f"${np.exp(lp[i_end]):,.0f}", (dc[-1], np.exp(lp[i_end])), xytext=(-4, -2), textcoords="offset points",
                ha="right", va="top", fontsize=8, color=INK)
    ax.set_xlabel("days from 2024-11-30")
    ax.set_title(f"BTC since 2024-11-30 against {N_CONT} F4 continuations, to {stamp} UTC", color=INK, fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper left")

    ax = axes[1]
    labels = [f"{h} h\n{np.expm1(stats[f'r{h}'][0]):+.1%}" for h in HORIZONS]
    x = np.arange(len(HORIZONS))
    w = 0.26
    for k, (col, name, c) in enumerate([(1, "real 2017-26", REAL), (2, "F4 2017-26", GEN), (3, "F4 2024-26", MUTED)]):
        ax.bar(x + (k - 1) * w, [stats[f"r{h}"][col] for h in HORIZONS], w * 0.9, color=c, label=name)
    ax.set_xticks(x, labels)
    ax.set_xlabel("window, and the move's fall over it")
    ax.set_ylabel("episodes per year")
    ax.set_title("Falls at least as deep as this move, per year", color=INK, fontsize=10)
    ax.legend(frameon=False, fontsize=8)
    for a in axes:
        a.set_facecolor(SURFACE)
        a.grid(color=GRID, lw=0.6)
        a.tick_params(colors=INK2, labelsize=8)
        for s in a.spines.values():
            s.set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "move.png", dpi=130)
    print("wrote", OUT / "move.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plot-only", action="store_true", help="redraw move.png from stats.npz")
    plot() if ap.parse_args().plot_only else main()
