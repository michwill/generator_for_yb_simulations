"""The same grids on the same seeds with and without F4's post-shock chop: what the generator change moves. Per grid and
window: the live pool's F4 median and worst-10% mean under each variant, then each cell's paired median change and
worst-10% change against live, chop / no chop, and the real tape's change (the same under both: path 0 is real).

usage: uv run python scans/chop_2026/abtest.py [--grids hold,fee,ema,ema2] [--windows 2026,2025-26]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import TRD_ADJ, Scan  # noqa: E402
from paired import name, own_live, worst10  # noqa: E402


def load(g, w, f4):
    s = Scan(HERE / "results" / name(g, w, f4))
    lc = own_live(s)
    if lc is None or s.x.key == "pool.reserve":
        lc = (0, 0)  # reserve 0 on the hold grid
    v = s.values(TRD_ADJ, 0.2)
    return s, v, v[:, lc[0], lc[1]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grids", default="hold,fee,ema,ema2")
    ap.add_argument("--windows", default="2026,2025-26")
    args = ap.parse_args()
    for w in args.windows.split(","):
        for g in args.grids.split(","):
            try:
                (sc, vc, lcv), (sn, vn, lnv) = load(g, w, "chop"), load(g, w, "nochop")
            except FileNotFoundError as e:
                print(f"\n{g} {w}: missing ({e.filename})")
                continue
            assert np.array_equal(sc.ids, sn.ids)
            f4 = sc.f4
            X, Y = sc.x, sc.y
            print(f"\n=== {g}, {sc.span}, {len(f4)} F4 paths: rows {X.label}; columns {Y.label}")
            print(f"live, F4 median / worst-10% mean: chop {np.median(lcv[f4]):.2%} / {worst10(lcv[f4]):.2%}, "
                  f"no chop {np.median(lnv[f4]):.2%} / {worst10(lnv[f4]):.2%}; real {lcv[sc.real]:.2%}")
            dm = [np.median(v[f4] - l[f4][:, None, None], axis=0) * 100 for v, l in ((vc, lcv), (vn, lnv))]
            dt = [(worst10(v[f4]) - worst10(l[f4])) * 100 for v, l in ((vc, lcv), (vn, lnv))]
            dr = (vc[sc.real] - lcv[sc.real]) * 100
            for lab, (a, b) in (("median change vs live, pp: chop / no chop", dm), ("worst-10% change vs live, pp: chop / no chop", dt)):
                print(f"  {lab}")
                print("  " + " " * 9 + "".join(f"{Y.fmt(y):>14}" for y in Y.values))
                for i, x in enumerate(X.values):
                    print(f"  {X.fmt(x):>8} " + "".join(f"{a[i, j]:+7.2f}/{b[i, j]:+6.2f}" for j in range(len(Y.values))))
            print("  real change vs live, pp")
            print("  " + " " * 9 + "".join(f"{Y.fmt(y):>14}" for y in Y.values))
            for i, x in enumerate(X.values):
                print(f"  {X.fmt(x):>8} " + "".join(f"{dr[i, j]:+14.2f}" for j in range(len(Y.values))))


if __name__ == "__main__":
    main()
