"""Is the real tape consistent with F4? A real path is one draw, and where live lands on it matters: the 2026 tape is a
bad path for live (it depegs there), 2025-26 a good one. So each cell's real change against live is compared with the
F4 paths most like the real one for live: the nearest fifth of the F4 paths by live's yb_apy_trd_adj (at least 20).

Per grid and window: where the real live value falls among F4's, then over the cells the correlation between the real
change and (a) the median F4 change, (b) the median change over the look-alike paths, the mean absolute gap between the
real change and (b) in pp, and the share of cells whose real change lies inside the look-alikes' 10-90% band (80% if
consistent).

usage: uv run python scans/chop_2026/consistency.py [--grids hold,...] [--windows 2026,2025-26] [--f4 chop]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import TRD_ADJ, Scan  # noqa: E402
from paired import name, own_live  # noqa: E402

GRIDS = "hold,quiet,follow,k,rate,regime,holds,quiets,regimes,static,fee,ema,ema2,fee2,static2,refill,refillh"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grids", default=GRIDS)
    ap.add_argument("--windows", default="2026,2025-26")
    ap.add_argument("--f4", default="chop")
    args = ap.parse_args()
    print(f"{'window':8s} {'grid':7s} {'paths':>5s} {'live real pct':>13s} {'corr F4 med':>11s} {'corr look-alike':>15s} "
          f"{'|gap| pp':>8s} {'in 10-90%':>9s}")
    for w in args.windows.split(","):
        hp = HERE / "results" / name("hold", w, args.f4)
        hold = Scan(hp) if hp.exists() else None  # only needed for grids without their own live cell
        for g in args.grids.split(","):
            path = HERE / "results" / name(g, w, args.f4)
            if not path.exists():
                continue
            s = Scan(path)
            lc = own_live(s)
            src, li = (s, lc) if lc is not None else (hold, (0, 0))
            if lc is None:
                assert hold is not None and np.array_equal(s.ids, hold.ids)
            live = src.values(TRD_ADJ, 0.2)[:, li[0], li[1]]
            v = s.values(TRD_ADJ, 0.2)
            f4, real = s.f4, s.real
            d = v[f4] - live[f4][:, None, None]
            dr = v[real] - live[real]
            k = max(20, len(f4) // 5)
            near = np.argsort(np.abs(live[f4] - live[real]))[:k]
            med, med_n = np.median(d, axis=0), np.median(d[near], axis=0)
            lo, hi = np.percentile(d[near], [10, 90], axis=0)
            mask = np.ones(dr.shape, bool)
            if s.x.key.startswith("pool.reserve"):
                mask[0] = False  # reserve 0: live itself
            if lc is not None:
                mask[lc] = False
            ok = mask & np.isfinite(dr)
            c1 = np.corrcoef(dr[ok], med[ok])[0, 1]
            c2 = np.corrcoef(dr[ok], med_n[ok])[0, 1]
            gap = np.mean(np.abs(dr[ok] - med_n[ok])) * 100
            inside = np.mean((dr[ok] >= lo[ok]) & (dr[ok] <= hi[ok]))
            pct = np.mean(live[f4] < live[real]) * 100
            print(f"{w:8s} {g:7s} {len(f4):5d} {pct:13.0f} {c1:11.2f} {c2:15.2f} {gap:8.2f} {inside:9.0%}")


if __name__ == "__main__":
    main()
