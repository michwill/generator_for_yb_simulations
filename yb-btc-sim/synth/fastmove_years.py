"""Fast moves per calendar year 2018 .. 2026: real BTC against F4 (by gridscan's SCAN_F4 variant: v7, squeeze = the sixth
version, cascade = the fifth) and same-year Generator A, built as the per-year scans build them: F4 fresh from the real price on 1 January
(gridscan.fresh_path), Generator A from same-year donors (extended source, evaluate.genay_log). Hourly closes; 2026 to
2026-12-05 20:00. Statistics only: no pool runs.

Per path and year (episodes: runs of hits merged within 14 days; 'calm': the 30 days before the move's start within a
15% range, so a move in the year's first 30 days never counts as calm, for the real year as for the paths):
  vol          annualised hourly volatility, %
  up6 / dn6    6 h moves of +5% / -5% or more
  up72 / dn72  72 h moves of +20% / -20% or more; up72c / dn72c the same after a calm month
  dn72x        72 h falls of 30% or more
  dd30         the deepest fall below the trailing 30-day high, %
  maxup / maxdn  the largest 72 h rise / fall, %

  cd yb-btc-sim && SCAN_WINDOW=y2024 SCAN_KLINES=~/data/gena-native-ext .venv/bin/python synth/fastmove_years.py 400 100
      -> results/fastmove_years/y2024.npz
  uv run python synth/fastmove_years.py --add v7          -> adds F4 v7 to every year's npz (no data needed: the window
                                                             and its opening price are in the npz)
  uv run python synth/fastmove_years.py --table          -> results/fastmove_years/table.txt
"""
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/fastmove_years"
METRICS = ["vol", "up6", "dn6", "up72", "dn72", "up72c", "dn72c", "dn72x", "dd30", "maxup", "maxdn"]
SEP_H = 14 * 24


def _episodes(r, thr):
    hit = np.flatnonzero(r >= thr) if thr > 0 else np.flatnonzero(r <= thr)
    out, last = [], -10**9
    for i in hit:
        if i - last > SEP_H:
            out.append(int(i))
        last = i
    return out


def stats(lp: np.ndarray) -> np.ndarray:
    lp = np.asarray(lp, dtype=float)
    r1 = np.diff(lp)
    r6 = np.full(len(lp), np.nan); r6[6:] = lp[6:] - lp[:-6]
    r72 = np.full(len(lp), np.nan); r72[72:] = lp[72:] - lp[:-72]

    def calm(i):  # the 30 days before the start (i - 72) of a 72 h move ending at i
        s = i - 72; a = s - 720
        return a >= 0 and np.nanmax(lp[a:s]) - np.nanmin(lp[a:s]) < np.log1p(0.15)

    up72, dn72 = _episodes(r72, np.log1p(0.20)), _episodes(r72, np.log1p(-0.20))
    hi30 = np.array([np.nanmax(lp[max(0, t - 720):t + 1]) for t in range(len(lp))])
    return np.array([np.nanstd(r1) * np.sqrt(8766) * 100, len(_episodes(r6, np.log1p(0.05))),
                     len(_episodes(r6, np.log1p(-0.05))), len(up72), len(dn72), sum(map(calm, up72)),
                     sum(map(calm, dn72)), len(_episodes(r72, np.log1p(-0.30))),
                     np.nanmax(1 - np.exp(lp - hi30)) * 100, np.expm1(np.nanmax(r72)) * 100,
                     -np.expm1(np.nanmin(r72)) * 100])


def f4_job(args):
    seed, variant, t0, h, p0 = args
    sys.path.insert(0, str(ROOT / "synth"))
    from f4_paths import VARIANTS, f4_hourly
    return stats(f4_hourly(t0, h, p0, seed, "conditional", VARIANTS[variant])["logp"])


def gena_job(seed):
    sys.path[:0] = [str(ROOT / "scans/opt_cma"), str(ROOT / "scans/lib")]
    import evaluate as E
    return stats(E.genay_log(seed)[::3600])


def run(n_f4: int, n_gena: int) -> None:
    import multiprocessing as mp
    sys.path[:0] = [str(ROOT / "scans/lib"), str(ROOT / "synth")]
    from gridscan import H, T0, WIN, WINDOW, Library
    L = Library.load(WIN).L
    real = L[::3600][:H + 1]
    p0 = float(np.exp(L[0]))
    res = {"real": stats(real), "hours": len(real) - 1, "window": WINDOW, "p0": p0, "t0": T0}
    with mp.Pool(int(os.environ.get("PROCS", "32"))) as pool:
        for v in os.environ.get("F4_VARIANTS", "squeeze,cascade").split(","):
            res[f"f4_{v}"] = np.array(pool.map(f4_job, [(s, v, T0, H, p0) for s in range(1, n_f4 + 1)]))
            print(f"{WINDOW}: F4 {v} {n_f4} paths", flush=True)
    with mp.get_context("spawn").Pool(int(os.environ.get("GENA_PROCS", "24"))) as pool:
        res["gena"] = np.array(pool.map(gena_job, range(n_gena)))
    print(f"{WINDOW}: Generator A {n_gena} paths", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"{WINDOW}.npz", metrics=np.array(METRICS), **res)


# each year's opening price (exp of gridscan Library's first second, read on the cluster 2026-12-12) for npz files
# written before the price was stored
P0_READ = {"y2018": 13716.36, "y2019": 3702.9, "y2020": 7195.23, "y2021": 28923.63, "y2022": 46216.93,
           "y2023": 16542.4, "y2024": 42283.58, "y2025": 93576.0, "y2026": 87648.22}


def add(variant: str, n: int = 400) -> None:
    """F4 `variant` for every year already run: the same window, opening price and seeds."""
    import datetime as dt
    import multiprocessing as mp
    for f in sorted(OUT.glob("y20*.npz")):
        z = dict(np.load(f))
        y = int(f.stem[1:])
        t0 = int(dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp())
        h = int(z["hours"])
        assert h == (min(int(dt.datetime(y + 1, 1, 1, tzinfo=dt.timezone.utc).timestamp()), 1796500800) - t0) // 3600
        p0 = float(z["p0"]) if "p0" in z else P0_READ[f.stem]
        with mp.get_context("fork").Pool(int(os.environ.get("PROCS", "14"))) as pool:
            z[f"f4_{variant}"] = np.array(pool.map(f4_job, [(s, variant, t0, h, p0) for s in range(1, n + 1)]))
        z.update(p0=p0, t0=t0)
        np.savez_compressed(f, **z)
        print(f"{f.stem}: F4 {variant} {n} paths", flush=True)


LABELS = {"f4_latest": "F4 latest", "f4_v14": "F4 v14", "f4_v13": "F4 v13", "f4_v12": "F4 v12", "f4_v11": "F4 v11", "f4_v10": "F4 v10", "f4_v9": "F4 v9", "f4_v8": "F4 v8", "f4_v7": "F4 v7", "f4_squeeze": "F4 v6", "f4_cascade": "F4 v5", "gena": "Gen A"}


def table() -> str:
    years = sorted(OUT.glob("y20*.npz"))
    Z = {f.stem: np.load(f) for f in years}
    keys = set.intersection(*(set(z.files) for z in Z.values()))
    src = [(k, LABELS[k]) for k in LABELS if k in keys]
    rate = {"vol", "dd30", "maxup", "maxdn"}  # per year as is; the counts per year of window

    def pct(gen, x):
        return 100 * (np.mean(gen < x) + 0.5 * np.mean(gen == x))

    lines = ["real against each generator, per calendar year: the generator's mean (the real year's percentile among its "
             "paths); counts per year of window", ""]
    band = {k: {m: [] for m in METRICS} for k, _ in src}
    for j, m in enumerate(METRICS):
        lines.append(f"{m}")
        lines.append(f"  {'year':6s} {'real':>7s}" + "".join(f"{lab:>18s}" for _, lab in src))
        pooled = {k: [] for k in ["real"] + [s for s, _ in src]}
        for y, z in Z.items():
            yrs = 1.0 if m in rate else float(z["hours"]) / 8766
            x = float(z["real"][j]) / yrs
            row = f"  {y[1:]:6s} {x:7.2f}"
            pooled["real"].append(x)
            for k, _ in src:
                g = z[k][:, j] / yrs
                p = pct(g, x)
                band[k][m].append(p)
                pooled[k].append(g.mean())
                row += f"{g.mean():10.2f} ({p:3.0f})"
            lines.append(row)
        lines.append(f"  {'mean':6s} {np.mean(pooled['real']):7.2f}" + "".join(f"{np.mean(pooled[k]):10.2f}      " for k, _ in src))
        lines.append("")
    lines.append(f"calibration over {len(Z)} years: years with the real year outside the generator's 5-95% range, "
                 "and the mean real percentile")
    lines.append(f"  {'':8s}" + "".join(f"{lab:>16s}" for _, lab in src))
    for m in METRICS:
        lines.append(f"  {m:8s}" + "".join(
            f"{sum(p < 5 or p > 95 for p in band[k][m]):6d} / {np.mean(band[k][m]):5.0f}%  " for k, _ in src))
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--add"]:
        add(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 400)
    elif sys.argv[1:2] == ["--table"]:
        t = table()
        (OUT / "table.txt").write_text(t + "\n")
        print(t)
    else:
        run(int(sys.argv[1]) if len(sys.argv) > 1 else 400, int(sys.argv[2]) if len(sys.argv) > 2 else 100)
