"""Check the 2026 windowing before the scan.

1. Identity: the 2026 crops of seeds 1-40 equal the stored two-year paths (results/windows/2y-f4-bootstrap.paths.npz).
2. Hourly properties over 2026-01-01 .. 2026-11-30: real BTC, 100 crops of the two-year continuations (what the scan
   uses) and 100 continuations started fresh at 2026-01-01 (an independent windowing of the generator).
3. Feed level, the simulator inputs: hourly pins, realized volatility from 1 s to 1 h, tape / feed / template
   timestamps and alignment, and the real feed against the raw kline cache.

usage: uv run python scans/don_rpf_2026/verify_window.py [n_seeds]   -> results/verify.png and a printed report
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import H, K0, ROOT, T0, WIN, Library, WIN_2Y, crop_path, downscale, fresh_path, write_inputs  # noqa: E402
from windows import CACHE, E0, E1  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from plot_trajectories import CTRL, GEN, GRID, INK, INK2, MUTED, REAL, SURFACE  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
HZ = [(1, "1 h"), (4, "4 h"), (24, "1 d"), (168, "1 w")]


def hourly_stats(lp):
    r = np.diff(lp)
    out = {"vol_1h": r.std() * np.sqrt(8766), "vol_1d": np.diff(lp[::24]).std() * np.sqrt(365.25),
           "kurt_1h": ((r - r.mean()) ** 4).mean() / r.var() ** 2, "total_return": np.exp(lp[-1] - lp[0]) - 1,
           "max_dd": 1 - np.exp((lp - np.maximum.accumulate(lp)).min()), "max_1h": np.abs(r).max(),
           "share_5sd_1h": np.mean(np.abs(r - r.mean()) > 5 * r.std())}
    c = np.concatenate([[0], np.cumsum(r * r)])
    out["med_30d_vol"] = np.median(np.sqrt((c[720:] - c[:-720]) / 720 * 8766))
    for h, name in HZ:
        out[f"sd_{name}"] = (lp[h:] - lp[:-h]).std()
    return out


def feed_stats(S):
    out = {}
    for step, name in [(1, "1 s"), (12, "12 s"), (60, "1 min"), (3600, "1 h")]:
        r = np.diff(S[::step])
        out[f"vol_{name}"] = np.sqrt((r ** 2).mean() * (365.25 * 86400 / step))
    return out


def summary(name, real, gens, fmt):
    v = np.array(gens)
    return (f"  {name:16} real {fmt.format(real):>8} | F4 median {fmt.format(np.median(v)):>8} "
            f"[{fmt.format(np.percentile(v, 10))}, {fmt.format(np.percentile(v, 90))}]  real's rank {np.mean(v < real):.0%}")


def main(n=100):
    OUT.mkdir(parents=True, exist_ok=True)
    lib = Library.load(WIN)
    p0_2y = float(np.exp(Library.load(WIN_2Y).L[0]))
    p0 = float(np.exp(lib.L[0]))
    real_lp = lib.L[::3600]
    print(f"window 2026-01-01 + {H} h ({H / 24:.0f} days); real open ${p0:,.0f}; two-year open ${p0_2y:,.0f}; crop "
          f"starts at hour {K0} of the two-year path")

    # 1. identity with the stored two-year paths
    rows = [json.loads(line) for line in (ROOT / "results/windows/2y.jsonl").read_text().splitlines()]
    seeds_stored = [r["seed"] for r in rows if r["gen"] == "f4"]
    stored = np.load(ROOT / "results/windows/2y-f4-bootstrap.paths.npz")["logp"].astype(float)
    worst = 0.0
    for k, seed in enumerate(seeds_stored):
        lp, _ = crop_path(seed, p0_2y, p0)
        ref = stored[k][K0:K0 + H + 1]
        worst = max(worst, np.abs((lp - lp[0]) - (ref - ref[0])).max())
    print(f"1. crops of the {len(seeds_stored)} stored seeds vs the stored two-year paths: max |diff| {worst:.1e} "
          f"(float32 storage)")

    # 2. hourly properties
    crops = [crop_path(s, p0_2y, p0) for s in range(1, n + 1)]
    fresh = [fresh_path(s, p0) for s in range(1, n + 1)]
    sr = hourly_stats(real_lp)
    sc = [hourly_stats(lp) for lp, _ in crops]
    sf = [hourly_stats(lp) for lp, _ in fresh]
    fmts = {"vol_1h": "{:.0%}", "vol_1d": "{:.0%}", "med_30d_vol": "{:.0%}", "kurt_1h": "{:.0f}",
            "total_return": "{:+.0%}", "max_dd": "{:.0%}", "max_1h": "{:.1%}", "share_5sd_1h": "{:.2%}",
            "sd_1 h": "{:.2%}", "sd_4 h": "{:.2%}", "sd_1 d": "{:.2%}", "sd_1 w": "{:.2%}"}
    for label, s in [(f"2. hourly, 2026: real vs {n} crops of the two-year continuations (the scan's paths)", sc),
                     (f"   hourly, 2026: real vs {n} continuations started fresh at 2026-01-01", sf)]:
        print(label)
        for k, f in fmts.items():
            print(summary(k, sr[k], [x[k] for x in s], f))

    # 3. feed level
    print("3. feed level (1 s series S as written to feed and tape)")
    S_real = lib.L
    fr = feed_stats(S_real)
    fc, fails = [], []
    work = Path(tempfile.mkdtemp(prefix="verify2026-"))
    for seed in range(1, 6):
        lp, sig = crops[seed - 1]
        S = downscale(lib, lp, sig, np.random.default_rng([seed, 104729]))
        pins = np.abs(S[::3600] - lp).max()
        if pins > 1e-9:
            fails.append(f"seed {seed}: pins off by {pins:.2e}")
        fc.append(feed_stats(S))
        if seed == 1:
            tape, feed, template = write_inputs(WIN, S, work / "s1")
            with np.load(tape) as t, np.load(feed) as fd:
                checks = {
                    "tape t0 = T0 + 11": int(t["t0"]) == T0 + 11,
                    "tape slots": t["price"].shape == (WIN.n_slots, 5),
                    "tape price[k, o] = exp(S[11 + 12k + o])": np.allclose(
                        t["price"][:1000], np.exp(S[11 + 12 * np.arange(1000)[:, None] + np.arange(5)[None, :]])),
                    "arb_price = price[:, 1]": np.array_equal(t["arb_price"], t["price"][:, 1]),
                    "feed ts = T0 .. T0 + NSEC - 1": int(fd["ts"][0]) == T0 and len(fd["ts"]) == WIN.nsec,
                    "feed = exp(S[:NSEC])": np.allclose(fd["price"][::997], np.exp(S[:WIN.nsec:997])),
                }
            tj = json.loads(template.read_text())["pools"][0]["pool"]
            checks["template opens at exp(S[0]) at T0 - 5"] = (
                abs(int(tj["initial_price"]) / 1e18 - np.exp(S[0])) < 1e-6 * np.exp(S[0])
                and int(tj["start_timestamp"]) == T0 - 5)
            for k, ok in checks.items():
                print(f"  {'ok  ' if ok else 'FAIL'} {k}")
                if not ok:
                    fails.append(k)
    close = np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))
    probe = [T0 + 3600 * 24 * d + 3 for d in (0, 31, 151, 300, 332)]
    real_ok = all(abs(np.exp(S_real[t - T0]) - close[t - 1 - E0]) < 1e-9 * close[t - 1 - E0] for t in probe)
    print(f"  {'ok  ' if real_ok else 'FAIL'} real feed at T = last trade before T (kline close of second T - 1), "
          f"5 probes through the year")
    for k in fr:
        print(summary(k, fr[k], [x[k] for x in fc], "{:.0%}") + "  (5 crops)")
    r2 = [json.loads(line) for line in (ROOT / "results/windows/2y.jsonl").read_text().splitlines()]
    g2 = [r["vol_12s"] / r["vol_1h"] for r in r2 if r["gen"] == "f4"]
    real2 = [r["vol_12s"] / r["vol_1h"] for r in r2 if r["gen"] == "real" and r["method"] == "identity"][0]
    c26 = [x["vol_12 s"] / x["vol_1 h"] for x in fc]
    print(f"  12 s vol / 1 h vol: real 2026 {fr['vol_12 s'] / fr['vol_1 h']:.2f}, 2026 crops {np.median(c26):.2f} "
          f"[{min(c26):.2f}, {max(c26):.2f}]; two-year runs before: real {real2:.2f}, F4 {np.median(g2):.2f}")
    shutil.rmtree(work, ignore_errors=True)
    print("FAILURES: " + "; ".join(fails) if fails or not real_ok else "all checks passed")

    # figure
    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    import datetime as dt
    dates = [dt.datetime.fromtimestamp(T0 + 3600 * h, dt.UTC) for h in range(H + 1)]
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
    a = ax[0]
    for lp, _ in crops[:40]:
        a.plot(dates, np.exp(lp), color=MUTED, lw=0.6, alpha=0.7)
    a.plot([], [], color=MUTED, label="F4 crops (40 of 100)")
    a.plot(dates, np.exp(real_lp), color=REAL, lw=2, label="real BTC")
    a.set_yscale("log")
    a.set_yticks([40e3, 60e3, 80e3, 100e3, 150e3])
    a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v / 1e3:.0f}k"))
    a.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    a.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
    a.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    a.set_title("A. 2026 hourly paths")
    a.legend(frameon=False, loc="lower left")
    b = ax[1]

    def rv(lp):
        r = np.diff(lp)
        c = np.concatenate([[0], np.cumsum(r * r)])
        return np.sqrt((c[720:] - c[:-720]) / 720 * 8766)
    for paths, col, lab in [(crops, GEN, "crops"), (fresh, CTRL, "fresh continuations")]:
        m = np.array([rv(lp) for lp, _ in paths])
        lo, med, hi = np.percentile(m, [10, 50, 90], axis=0)
        b.fill_between(dates[720:], lo, hi, color=col, alpha=0.15, lw=0)
        b.plot(dates[720:], med, color=col, lw=1.8, label=f"F4 {lab}: median, 10-90%")
    b.plot(dates[720:], rv(real_lp), color=REAL, lw=2, label="real BTC")
    b.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    b.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
    b.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    b.set_title("B. Rolling 30-day volatility (hourly)")
    b.legend(frameon=False, loc="upper left", fontsize=8.5)
    c = ax[2]
    x = np.arange(len(HZ))
    for off, s, col, lab in [(-0.12, sc, GEN, "crops"), (0.12, sf, CTRL, "fresh continuations")]:
        v = np.array([[q[f"sd_{name}"] for _, name in HZ] for q in s]) / np.array([sr[f"sd_{name}"] for _, name in HZ])
        lo, med, hi = np.percentile(v, [10, 50, 90], axis=0)
        c.errorbar(x + off, med, yerr=[med - lo, hi - med], fmt="o", color=col, ms=7, capsize=3, label=f"F4 {lab}")
    c.axhline(1.0, color=REAL, lw=2, label="real BTC")
    c.set_xticks(x)
    c.set_xticklabels([name for _, name in HZ])
    c.set_ylabel("sd of log returns / real")
    c.set_title("C. Volatility by horizon, relative to real")
    c.set_ylim(0.55, 1.45)
    c.legend(frameon=False, loc="upper center", ncol=3, fontsize=8.5)
    fig.suptitle("2026 window check: real BTC vs F4 crops (scan paths) and fresh continuations", x=0.01, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT / "verify.png", dpi=130)
    print("wrote", OUT / "verify.png")


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
