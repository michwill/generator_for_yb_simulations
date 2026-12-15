"""Price-only features of many F4 paths for a window (the describe() of discriminating_paths.py, plus the drawdown at the
window's end and the worst 30- and 90-day drawdowns), cached per seed range, and the real tape's for comparison (user
request, 2026-12-15: how often does F4 v14 produce a year as bearish as 2026, and a stress set of such paths).

    SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/f4_year_stats.py 100001-130000
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth")]
from discriminating_paths import describe  # noqa: E402


def more(lp: np.ndarray) -> dict:
    out = describe(lp)
    run = np.maximum.accumulate(lp)
    out["drawdown at the end, %"] = 1 - np.exp(lp[-1] - run[-1])
    for days in (30, 90):
        k = 24 * days  # the largest drawdown within any `days`-long window (from the window's own running high)
        best = 0.0
        for s in range(0, max(1, len(lp) - k), 24):
            seg = lp[s:s + k + 1]
            best = max(best, float((1 - np.exp(seg - np.maximum.accumulate(seg))).max()))
        out[f"worst {days}d drawdown, %"] = best
    return out


def feats(job):
    import gridscan as G
    seed, p0 = job
    lp, _ = G.f4_window_path(int(seed), p0)
    return more(lp)


def main() -> None:
    a, b = map(int, sys.argv[1].split("-"))
    cache = HERE / "december-like" / f"yearstats-{os.environ.get('SCAN_F4')}-{os.environ.get('SCAN_WINDOW')}-{a}-{b}.npz"
    if not cache.exists():
        import gridscan as G
        p0 = G.real_price(G.T0)
        ids = np.arange(a, b + 1)
        with ProcessPoolExecutor(min(16, os.cpu_count() or 4)) as ex:
            fl = list(ex.map(feats, [(int(i), p0) for i in ids], chunksize=64))
        F = {k: np.array([f[k] for f in fl], dtype=float) for k in fl[0]}
        np.savez_compressed(cache, ids=ids, **{k.replace("/", "_"): v for k, v in F.items()}, keys=np.array(list(F)))
    z = np.load(cache)
    F = {k: z[k.replace("/", "_")] for k in z["keys"]}
    import gridscan as G
    from windows import klines
    close, e0, _ = klines()
    t = np.arange(G.T0, G.T0 + 3600 * (G.H + 1), 3600)
    real = more(np.log(close[t - 1 - e0].astype(float)))
    print(f"{len(z['ids'])} F4 paths ({os.environ.get('SCAN_F4')}, {os.environ.get('SCAN_WINDOW')}); the real tape's percentile and the "
          f"share of paths at least as extreme")
    for k in ("year return, %", "drawdown at the end, %", "max drawdown, %", "worst 30d drawdown, %", "worst 90d drawdown, %",
              "72h fall, %", "72h fall, x typical", "crash day", "time below the year start, share"):
        v = F[k]; r = real[k]
        lo = k in ("year return, %",)
        share = np.mean(v <= r) if lo else np.mean(v >= r)
        q = np.percentile(v, [1, 5, 50, 95, 99])
        print(f"  {k:34s} real {r:8.3f} | F4 p1 {q[0]:7.3f} p5 {q[1]:7.3f} p50 {q[2]:7.3f} p95 {q[3]:7.3f} p99 {q[4]:7.3f} | "
              f"as extreme: {share:.2%}")


if __name__ == "__main__":
    main()
