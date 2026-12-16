"""Where was price_scale, and how big the re-peg budget, when a slide began? F4 (user request, 2026-12-16).

On the real Pyth tape the picks that held the December had not chased the autumn rally: their price_scale sat 10-15%
below the price when the slide began (pyth_onset_gap.py). Does that generalise? Full traces (pps_trace.py, with the
re-peg budget: vp_boosted / lp_xcp_profit - 1) of g38c11 (held on the real tape), g18c14 (froze) and live on the
December-like held-out F4 paths whose worst 72 h fall starts at least 90 days in (premove_vol.py's 131).
  the slide's onset  the highest price in the 60 days before the worst 72 h fall's start
  the outcome        the peak TRD from the onset to 30 days after the fall, while the scale is above the price (a
                     downside detachment; frozen: >= 30%)
  at the onset       price_scale / price - 1 (negative: the scale below the price), the re-peg budget, and the rally
                     before it (the onset price over the lowest of the 60 days before)
Traces go to results/slide-onset/traces (not tracked); the per-path summary to results/slide-onset/summary.npz.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/slide_onset.py [--procs 8]
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth")]
OUT = HERE / "slide-onset"
RUNS = {"g38c11": "minmix-ms-y2026-v14-f20w-s0", "g18c14": "minmix-ms-y2026-v14-f20w-s1"}


def trace(job):
    run, i = job
    import pps_trace as T
    T.OUT = OUT / "traces"
    f = T.OUT / f"{T.stem(run, 'f4', i, 'chosen')}.npz"
    if not f.exists():
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            T.simulate(run, "f4", i, "chosen")
    return run, i


def measures(z, k, t_fall, h_fall_end):
    t, p, s = z[f"c{k}_t"], z[f"c{k}_price"], z[f"c{k}_scale"]
    trd = 1 - z[f"c{k}_redeem"] / z[f"c{k}_pps"]
    h = ((t - t[0]) // 3600).astype(int)
    i_fall = np.searchsorted(h, t_fall)
    i_lo = np.searchsorted(h, t_fall - 24 * 60)
    on = i_lo + int(np.argmax(p[i_lo:i_fall + 1]))                   # the slide's onset: the high before the fall
    end = np.searchsorted(h, h_fall_end + 24 * 30)
    pre = np.searchsorted(h, h[on] - 24 * 60)
    dn = p[on:end + 1] < s[on:end + 1]  # a downside detachment: the scale above the price (an upside lag not counted)
    return {"peak": float(trd[on:end + 1][dn].max()) if dn.any() else 0.0, "gap": float(s[on] / p[on] - 1),
            "gap14": float(s[np.searchsorted(h, h[on] - 24 * 14)] / p[np.searchsorted(h, h[on] - 24 * 14)] - 1),
            "budget": float(z[f"c{k}_budget"][on]), "rally": float(p[on] / p[pre:on + 1].min() - 1),
            "depth": float(1 - p[on:end + 1].min() / p[on]), "onset_day": float(h[on] / 24),
            "lead_days": float((t_fall - h[on]) / 24)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=8)
    args = ap.parse_args()
    F = np.load(HERE / "december-like" / "premove-v14-y2026-4001-5000.npz")
    ids = np.arange(4001, 5001)
    sel = (F["speed"] >= 8) & (F["t0_days"] >= 90)
    paths = ids[sel]
    t_fall = (F["t0_days"][sel] * 24).round().astype(int)
    (OUT / "traces").mkdir(parents=True, exist_ok=True)
    jobs = [(run, int(i)) for i in paths for run in RUNS.values()]
    with ProcessPoolExecutor(args.procs) as ex:
        for n, _ in enumerate(as_completed([ex.submit(trace, j) for j in jobs]), 1):
            if n % 20 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} traces", flush=True)
    import pps_trace as T
    rows = {name: [] for name in ("g38c11", "g18c14", "live")}
    for i, tf in zip(paths, t_fall):
        for name, run in RUNS.items():
            z = np.load(OUT / "traces" / f"{T.stem(run, 'f4', int(i), 'chosen')}.npz")
            rows[name].append(measures(z, 0, tf, tf + 72))
            if name == "g38c11":
                rows["live"].append(measures(z, 1, tf, tf + 72))
    S = {f"{name}_{k}": np.array([r[k] for r in rs]) for name, rs in rows.items() for k in rs[0]}
    np.savez_compressed(OUT / "summary.npz", ids=paths, **S)
    print(f"\n{len(paths)} December-like F4 paths; the slide's onset {np.median(S['live_lead_days']):.0f} days (median) "
          f"before the worst 72 h; depth from the onset {np.median(S['live_depth']):.0%} (median)")
    for name in rows:
        pk, fz = S[f"{name}_peak"], S[f"{name}_peak"] >= 0.3
        print(f"\n{name}: frozen on {fz.mean():.0%} of the slides")
        for k, what in (("gap", "price_scale / price - 1 at the onset"), ("gap14", "the same 14 days before"),
                        ("budget", "the re-peg budget at the onset"), ("rally", "the rally into the onset"),
                        ("depth", "the slide's depth")):
            x = S[f"{name}_{k}"]
            rk = rankdata(x)
            auc = (rk[fz].sum() - fz.sum() * (fz.sum() + 1) / 2) / (fz.sum() * (~fz).sum()) if 0 < fz.sum() < len(fz) else np.nan
            print(f"  {what:40s} median held {np.median(x[~fz]):+7.2%}  frozen {np.median(x[fz]):+7.2%}  "
                  f"rho with the peak {spearmanr(x, pk)[0]:+.2f}  AUC(frozen) {auc:.2f}")
        g = S[f"{name}_gap"]
        for lab, b in (("scale >= 10% below the price", g <= -0.10), ("2-10% below", (g > -0.10) & (g <= -0.02)),
                       ("within -2..+1%", (g > -0.02) & (g <= 0.01)), ("above", g > 0.01)):
            if b.any():
                print(f"    {lab:28s} {b.sum():3d} slides, frozen {fz[b].mean():.0%}")
        dp = S[f"{name}_depth"]
        q = np.quantile(dp, [1 / 3, 2 / 3])
        for lab, b in (("shallow", dp < q[0]), ("middle", (dp >= q[0]) & (dp < q[1])), ("deep", dp >= q[1])):
            lo = g[b] <= np.median(g[b])
            print(f"    {lab:7s} slides (depth {np.median(dp[b]):.0%}): frozen {fz[b].mean():.0%}; "
                  f"the half with the scale lower {fz[b][lo].mean():.0%}, the higher half {fz[b][~lo].mean():.0%}")


if __name__ == "__main__":
    main()
