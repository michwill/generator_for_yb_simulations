"""The shape of calm-month pumps: real BTC (2017-08 .. 2026-12-05) against F4's squeezes in the scans' 2026 window.

A calm-month pump: a 72 h rise of 20% or more (episodes merged within 14 days) whose 30 days before the start stayed
within a 15% range (as synth/fastmove_years.py). For each, in its steepest 72 h window (the 72 h with the largest rise
within 72 h of the first crossing):
  rise72       the rise over that window, %
  g1 .. g48    the largest 1/6/12/24/48 h gain inside it, %
  pullback     the largest fall from a running high inside it, %
  vr72         (net move)^2 / the sum of squared hourly returns
  er72         |net move| / the sum of |hourly returns|
  range30      the 30 days before: high / low - 1, %
  vol30        the 30 days before: annualised hourly volatility, %

  on the cluster (the real record):  .venv/bin/python synth/squeeze_anatomy.py --real   -> results/squeeze_anatomy/real.json
  then, anywhere:  SCAN_WINDOW=y2026 uv run python synth/squeeze_anatomy.py v7 squeeze [--n 1000]
      -> results/squeeze_anatomy/<variant>.npz and the table: F4's median [10-90%] and each real pump's percentile
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/squeeze_anatomy"
KEYS = ["rise72", "g1", "g6", "g12", "g24", "g48", "pullback", "vr72", "er72", "range30", "vol30"]
SEP_H = 14 * 24
T_END = 1796500800  # 2026-12-05 20:00


def calm_pumps(lp: np.ndarray) -> list[int]:
    r = np.full(len(lp), np.nan); r[72:] = lp[72:] - lp[:-72]
    out, last = [], -10**9
    for i in np.flatnonzero(r >= np.log1p(0.20)):
        if i - last > SEP_H:
            s, a = i - 72, i - 72 - 720
            if a >= 0 and np.nanmax(lp[a:s]) - np.nanmin(lp[a:s]) < np.log1p(0.15):
                out.append(int(i))
        last = i
    return out


def anatomy(lp: np.ndarray, i: int) -> dict:
    lo, hi = max(720, i - 72), min(len(lp) - 73, i)
    s = lo + int(np.argmax(lp[lo + 72:hi + 73] - lp[lo:hi + 1]))
    w = lp[s:s + 73]
    r = np.diff(w)
    gain = lambda k: np.expm1(np.max(w[k:] - w[:-k])) * 100  # noqa: E731
    pre = lp[s - 720:s + 1]
    return {"rise72": np.expm1(w[-1] - w[0]) * 100, "g1": gain(1), "g6": gain(6), "g12": gain(12), "g24": gain(24),
            "g48": gain(48), "pullback": -np.expm1(np.min(w - np.maximum.accumulate(w))) * 100,
            "vr72": (w[-1] - w[0]) ** 2 / np.sum(r * r), "er72": abs(w[-1] - w[0]) / np.sum(np.abs(r)),
            "range30": np.expm1(np.nanmax(pre) - np.nanmin(pre)) * 100,
            "vol30": np.nanstd(np.diff(pre)) * np.sqrt(8766) * 100, "start": s}


def real() -> None:
    d = Path(os.path.expanduser("~/data/gena-native-ext/btc"))
    t0s = int(json.loads((d / "meta.json").read_text())["t0"])
    px = np.load(d / "price.npy", mmap_mode="r")
    h0 = -(-t0s // 3600) * 3600
    idx = np.arange(h0 - t0s + 1, T_END - t0s + 2, 3600)  # index i holds the bar that opened at t0 + i - 1
    lp = np.log(np.asarray(px[idx], dtype=float))
    lp[~np.isfinite(lp)] = np.nan
    lp = np.interp(np.arange(len(lp)), np.flatnonzero(np.isfinite(lp)), lp[np.isfinite(lp)])  # fill outage hours
    import datetime as dt
    ev = []
    for i in calm_pumps(lp):
        a = anatomy(lp, i)
        a["date"] = dt.datetime.fromtimestamp(h0 + 3600 * a.pop("start"), dt.UTC).strftime("%Y-%m-%d %H:00")
        ev.append({k: (round(float(v), 4) if k != "date" else v) for k, v in a.items()})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "real.json").write_text(json.dumps(ev, indent=1))
    print(json.dumps(ev, indent=1))


def _f4(args):
    variant, seed, t0, h, p0 = args
    sys.path.insert(0, str(ROOT / "synth"))
    from f4_paths import VARIANTS, f4_hourly
    lp = f4_hourly(t0, h, p0, seed, "conditional", VARIANTS[variant])["logp"]
    return [[anatomy(lp, i)[k] for k in KEYS] for i in calm_pumps(lp)]


def f4(variant: str, n: int) -> np.ndarray:
    import multiprocessing as mp
    sys.path[:0] = [str(ROOT / "scans/lib"), str(ROOT / "synth")]
    from gridscan import H, T0, WIN, WINDOW, Library
    p0 = float(np.exp(Library.load(WIN).L[0]))
    with mp.get_context("fork").Pool(int(os.environ.get("PROCS", "14"))) as pool:
        res = pool.map(_f4, [(variant, s, T0, H, p0) for s in range(1, n + 1)])
    X = np.array([e for r in res for e in r]).reshape(-1, len(KEYS))
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"{variant}-{WINDOW}.npz", keys=np.array(KEYS), events=X, n_paths=n,
                        paths_with=sum(len(r) > 0 for r in res))
    return X


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("variants", nargs="*")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--n", type=int, default=1000)
    a = ap.parse_args()
    if a.real:
        return real()
    ev = json.loads((OUT / "real.json").read_text())
    F = {v: f4(v, a.n) for v in a.variants}
    lab = [e["date"][:10] for e in ev]
    print(f"calm-month pumps: real {len(ev)}; " + ", ".join(f"F4 {v} {len(X)} in {a.n} paths" for v, X in F.items()))
    print(f"{'':10s}" + "".join(f"{d:>11s}" for d in lab) + "".join(f"{'F4 ' + v + ' med [10-90%]':>28s}" for v in F)
          + "".join(f"{'pct in ' + v:>{max(14, 3 + 6 * len(ev))}s}" for v in F))
    for j, k in enumerate(KEYS):
        row = f"{k:10s}" + "".join(f"{e[k]:11.2f}" for e in ev)
        for v, X in F.items():
            q = np.percentile(X[:, j], [50, 10, 90])
            row += f"{q[0]:12.2f} [{q[1]:6.2f},{q[2]:6.2f}]"
        for v, X in F.items():
            row += "  " + " ".join(f"{100 * np.mean(X[:, j] < e[k]):5.0f}" for e in ev).rjust(max(12, 6 * len(ev)))
        print(row)


if __name__ == "__main__":
    main()
