"""[f4_vcheck.py] How likely F4 rated a V like the SVB one from a decision's cut (user, 2027-01-02, at -gz23's Feb 22
2023 re-attachment: "check directly ... we might want to value the probability of being stuck a little bit more").
The decision's own continuations (seeds 1..N, the search's paths) on each F4 version, measured from its switch (T0):
the largest rise and fall within 21 / 30 days, a V (a fall of at least 10% from T0 followed by a rise of at least 20%
from that low), the largest 3-day rise and fall; each against the real tape's values (and the real value's
percentile among the paths).

  python walkforward/f4_vcheck.py --wf <run>/wf.json --f4 f4_v19_2,f4_v18_9 --n 2000 --procs 32   (from scans/opt_cma;
  SCAN_KLINES set)
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), ".", "../lib"]
import wf_paths as P  # noqa: E402

DAYS = 30


def one(a):
    cut, seed, t_end, f4 = a
    return P.continuation(cut, seed, t_end, f4)[0]


def measures(lp: np.ndarray, k0: int) -> dict:
    out = {}
    for days in (21, 30):
        x = lp[k0:k0 + days * 24 + 1] - lp[k0]
        lo = np.minimum.accumulate(x)
        out[f"up{days}"] = float(np.expm1(x.max()))
        out[f"down{days}"] = float(np.expm1(x.min()))
        out[f"vreb{days}"] = float(np.expm1(np.max(np.where(lo <= np.log(0.9), x - lo, -np.inf))))  # rebound after a 10% fall
    x = lp[k0:k0 + DAYS * 24 + 1] - lp[k0]
    r3 = x[72:] - x[:-72]
    out["rise3"], out["fall3"] = float(np.expm1(r3.max())), float(np.expm1(r3.min()))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wf", required=True)
    ap.add_argument("--f4", default="f4_v19_2,f4_v18_9")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--procs", type=int, default=32)
    a = ap.parse_args()
    w = json.loads(Path(a.wf).read_text())
    cut, t0 = int(w["cut"]), int(w["T0"])
    k0 = (t0 - cut) // 3600
    t_end = t0 + (DAYS + 1) * 86400
    real = np.log(P.hourly_history(t_end))[-((t_end - cut) // 3600 + 1):]
    R = measures(real, k0)
    when = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")  # noqa: E731
    print(f"cut {when(cut)}, switch {when(t0)}; {a.n} continuations per version (the search's seeds 1..{a.n})")
    rows = [("largest rise within 21 / 30 days", "up21", "up30"), ("largest fall within 21 / 30 days", "down21", "down30"),
            ("rise after a 10%+ fall, within 21 / 30 days", "vreb21", "vreb30"), ("largest 3-day rise / fall (30 days)", "rise3", "fall3")]
    for f4 in a.f4.split(","):
        with Pool(a.procs) as pool:
            M = [measures(lp, k0) for lp in pool.map(one, [(cut, s, t_end, f4) for s in range(1, a.n + 1)], chunksize=8)]
        col = {k: np.array([m[k] for m in M]) for k in M[0]}
        print(f"== {f4}")
        for label, k1, k2 in rows:
            q = lambda k: np.percentile(np.where(np.isfinite(col[k]), col[k], np.nan), [16.7, 50, 83.3])  # noqa: E731
            pr = lambda k: 100 * np.mean(col[k] >= R[k]) if R[k] >= 0 else 100 * np.mean(col[k] <= R[k])  # noqa: E731
            print(f"  {label:44s} real {100 * R[k1]:+6.1f}% / {100 * R[k2]:+6.1f}% | F4 median {100 * q(k1)[1]:+6.1f}% "
                  f"[{100 * q(k1)[0]:+.1f}, {100 * q(k1)[2]:+.1f}] / {100 * q(k2)[1]:+6.1f}% [{100 * q(k2)[0]:+.1f}, "
                  f"{100 * q(k2)[2]:+.1f}] | paths at least as extreme as real: {pr(k1):4.1f}% / {pr(k2):4.1f}%")
        for lvl in (0.10, 0.20, 0.30):
            print(f"  P(a {lvl:.0%}+ rise after a 10%+ fall within 30 days) {100 * np.mean(col['vreb30'] >= lvl):5.1f}%;"
                  f" P({lvl:.0%}+ rise within 30 days) {100 * np.mean(col['up30'] >= lvl):5.1f}%;"
                  f" P(3-day rise of {lvl:.0%}+) {100 * np.mean(col['rise3'] >= lvl):5.1f}%", flush=True)


if __name__ == "__main__":
    main()
