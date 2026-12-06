"""The volatility-following base fee against live, against static base fees and against a reserve, on every source:
Generator A (22 windows of 112 days, 50 paths each, scans/gena_112d), F4 (500 paths over 2026 and over 2025-26, to
2026-12-05) and the real tapes (the 22 Generator A windows; 2026 and 2025-26 to 2026-12-05).

Per source, grid (volfee: a fixed 50%/yr reference; volfeen: fee-neutral, its own 30-day level) and metric, over the
grid (rows: volatility half-life; columns: elasticity e, e = 0 live):
  generator median change vs live and its 5% bound, worst-10% change and its 5% bound (Generator A: resampling whole
  starts; F4: resampling paths), mean change, share of paths better, the real change (Generator A: mean over the
  windows and how many improve), the median worst 7-day price_scale gap (the freeze measure) and on freezing paths
then the control (e = 0.01 against live: what the arbitrageur's sizing floor alone changes), the cells better than
live on both the median and the worst 10%, and the front with the static fees (scans/lagfee_2026's static row: 42.4,
60, 84.9 bp) and the reserves (0.1 / 0.2 / 0.5%, never refilled) on the same paths beside it.

Metrics: trd_adj (yb_apy_trd_adj at 20%, the default), end (that with the TRD open at the end charged once), market,
apy (plain yb_apy: no TRD or pressure charge).

usage: uv run python scans/volfee_2026/compare.py [--metric trd_adj|end|market|apy] [--boot 300]
                                                  [--sources gena,2026,2025-26] [--grids volfee,volfeen,volfeei,volfeeni,volup]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SCANS = HERE.parent
sys.path.insert(0, str(SCANS / "lib"))
from explorer import MKT, TRD_ADJ, Scan  # noqa: E402

R_GENA, R_LAG, R_CHOP = SCANS / "gena_112d/results", SCANS / "lagfee_2026/results", SCANS / "chop_2026/results"
SOURCES = {  # name: ({grid: scan file}, lag-fee scan (static row), reserve refill scan, label)
    "gena": ({g: R_GENA / f"scan-{g}.npz" for g in ("volfee", "volfeen", "volfeei", "volfeeni", "volup")}, R_GENA / "scan-lagfee.npz",
             R_GENA / "scan-refill.npz", "Generator A, 22 windows x 50 paths, 112 days; real = the 22 windows"),
    "2026": ({"volfee": HERE / "results/scan-to1205.npz", **{g: HERE / f"results/scan-{g}-to1205.npz" for g in ("volfeen", "volfeei", "volfeeni", "volup")}},
             R_LAG / "scan-to1205.npz", R_CHOP / "scan-refill-to1205.npz",
             "F4, 500 paths, 2026-01-01 .. 2026-12-05; real = that tape"),
    "2025-26": ({"volfee": HERE / "results/scan-2025-26-to1205.npz", **{g: HERE / f"results/scan-{g}-2025-26-to1205.npz" for g in ("volfeen", "volfeei", "volfeeni", "volup")}},
                R_LAG / "scan-2025-26-to1205.npz", R_CHOP / "scan-refill-2025-26-to1205.npz",
                "F4, 500 paths, 2025-01-01 .. 2026-12-05; real = that tape"),
}
STATIC_COLS = [1, 2, 3]  # lagfee static row (lag_start 0): 42.4, 60, 84.9 bp
RESERVE_CELLS = [(1, 0), (2, 0), (3, 0)]  # refill grid: reserve 0.1 / 0.2 / 0.5%, never refilled


def worst10(a):
    s = np.sort(a, axis=0)
    return s[:max(1, int(round(len(a) * 0.10)))].mean(axis=0)


def values(s: Scan, metric: str) -> np.ndarray:
    if metric == "trd_adj":
        return s.values(TRD_ADJ, 0.2)
    if metric == "end":
        return np.expm1(np.log1p(s.values(TRD_ADJ, 0.2)) + np.log1p(-np.clip(s.m["yb_trd_final"], 0, 0.99)) * 365 / s.days)
    if metric == "market":
        return s.values(MKT, 0.2)
    if metric == "apy":
        return s.m["yb_apy"]
    raise SystemExit(f"--metric {metric}")


def table(lab, a, s, f):
    print(f"  {lab}")
    print("  " + " " * 9 + "".join(f"{s.y.fmt(y):>9}" for y in s.y.values))
    for i, x in enumerate(s.x.values):
        print(f"  {s.x.fmt(x):>8} " + "".join(f.format(a[i, j]) for j in range(len(s.y.values))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metric", default="trd_adj")
    ap.add_argument("--boot", type=int, default=300)
    ap.add_argument("--sources", default=",".join(SOURCES))
    ap.add_argument("--grids", default="volfee,volfeen,volfeei,volfeeni,volup")
    args = ap.parse_args()
    for src in args.sources.split(","):
        grids, lag_path, res_path, label = SOURCES[src]
        for grid in args.grids.split(","):
            path = grids[grid]
            if not path.exists():
                print(f"\n{path}: missing")
                continue
            s, z = Scan(path), np.load(path)
            v = values(s, args.metric)
            live = v[:, 0, 0]  # elasticity 0: live, on every row
            assert s.y.values[0] == 0 and np.allclose(v[:, :, 0], live[:, None], equal_nan=True), "e = 0 is not live on every row"
            if "seed" in z.files:
                gen, real, groups = z["seed"] >= 0, z["seed"] < 0, z["start_index"]
            else:
                gen, real, groups = s.ids > 0, s.ids == 0, None
            d = v - live[:, None, None]
            rng = np.random.default_rng(7)
            gi = np.where(gen)[0]
            if groups is not None:
                per = {k: gi[groups[gi] == k] for k in np.unique(groups[gi])}
                draws = [np.concatenate([per[k] for k in rng.choice(list(per), len(per))]) for _ in range(args.boot)]
            else:
                draws = [rng.choice(gi, len(gi)) for _ in range(args.boot)]
            med, wst = np.median(d[gen], axis=0), worst10(v[gen]) - worst10(live[gen])
            med_lo = np.percentile([np.median(d[b], axis=0) for b in draws], 5, axis=0)
            wst_lo = np.percentile([worst10(v[b]) - worst10(live[b]) for b in draws], 5, axis=0)
            dr = d[real]
            gap = s.m["max_7d_rel_price_diff"]
            frz = gen & (gap[:, 0, 0] > 0.24)
            nreal = int(real.sum())
            print(f"\n=== {src} / {grid} ({args.metric}): {label}")
            print(f"live: generator median {np.median(live[gen]):.2%}, worst-10% mean {worst10(live[gen]):.2%}, mean "
                  f"{np.mean(live[gen]):.2%}; real {np.mean(live[real]):.2%}" + (f" (mean of {nreal})" if nreal > 1 else "")
                  + f"; {frz.sum()} freezing paths (live worst 7-day gap > 24%)")
            rows = [("generator median change vs live, pp", med * 100, "{:+9.2f}"), ("  5% bound", med_lo * 100, "{:+9.2f}"),
                    ("generator worst-10% change vs live, pp", wst * 100, "{:+9.2f}"), ("  5% bound", wst_lo * 100, "{:+9.2f}"),
                    ("generator mean change, pp", np.mean(d[gen], axis=0) * 100, "{:+9.2f}"),
                    ("generator paths better than live, share", np.mean(d[gen] > 0, axis=0), "{:9.0%}"),
                    ("real change vs live, pp" + (" (mean over the windows)" if nreal > 1 else ""), dr.mean(axis=0) * 100, "{:+9.2f}")]
            if nreal > 1:
                rows.append((f"real windows better (of {nreal})", (dr > 0).sum(axis=0), "{:9d}"))
            rows += [("median worst 7-day gap, freezing paths", np.median(gap[frz], axis=0), "{:9.1%}"),
                     ("share of paths with a worst 7-day gap > 15%", np.mean(gap[gen] > 0.15, axis=0), "{:9.1%}")]
            for lab, a, f in rows:
                table(lab, a, s, f)
            control = abs(abs(s.y.values[1]) - 0.01) < 1e-9  # a control column (e = +-0.01) where the grid has one
            if control:
                c = d[gen][:, :, 1]
                print("  control, e = +-0.01 minus live (the sizing floor alone), by row: mean " +
                      " ".join(f"{x * 100:+.2f}" for x in c.mean(axis=0)) + " pp; mean |difference| " +
                      " ".join(f"{x * 100:.2f}" for x in np.abs(c).mean(axis=0)) + " pp")
            cells = [("vol", f"{s.x.fmt(s.x.values[i])} / {s.y.fmt(s.y.values[j])}", med[i, j], med_lo[i, j], wst[i, j],
                      wst_lo[i, j], float(np.mean(d[gen][:, i, j])), float(dr[:, i, j].mean()), int((dr[:, i, j] > 0).sum()))
                     for i in range(len(s.x.values)) for j in range(2 if control else 1, len(s.y.values))]
            for ref_path, kind in ((lag_path, "static"), (res_path, "reserve")):
                if not ref_path.exists():
                    continue
                r = Scan(ref_path)
                assert np.array_equal(r.ids, s.ids), f"{ref_path.name} has other paths"
                vr = values(r, args.metric)
                lv = vr[:, 0, 0] if kind == "static" else vr[:, 0, -1]
                assert np.allclose(lv, live, equal_nan=True), f"{ref_path.name}: its live pool differs"
                for (i, j) in ([(0, k) for k in STATIC_COLS] if kind == "static" else RESERVE_CELLS):
                    dd = vr[:, i, j] - live
                    cells.append((kind, (f"{r.y.fmt(r.y.values[j])}" if kind == "static" else f"{r.x.fmt(r.x.values[i])} never refilled"),
                                  np.median(dd[gen]), np.percentile([np.median(dd[b]) for b in draws], 5),
                                  worst10(vr[gen, i, j]) - worst10(live[gen]),
                                  np.percentile([worst10(vr[b, i, j]) - worst10(live[b]) for b in draws], 5),
                                  float(np.mean(dd[gen])), float(dd[real].mean()), int((dd[real] > 0).sum())))
            fmt = lambda c: (f"  {c[0]:7s} {c[1]:20s} median {c[2] * 100:+6.2f} [{c[3] * 100:+6.2f}], worst 10% {c[4] * 100:+6.2f} "  # noqa: E731
                             f"[{c[5] * 100:+6.2f}], mean {c[6] * 100:+6.2f}; real {c[7] * 100:+6.2f} pp"
                             + (f", {c[8]}/{nreal} better" if nreal > 1 else ""))
            print("  ##### better than live on both the median and the worst 10% (5% bounds above zero)")
            good = [c for c in cells if c[3] > 0 and c[5] > 0]
            for c in sorted(good, key=lambda c: -c[2]):
                print(fmt(c))
            if not good:
                print("    none")
            print("  ##### the front of median change against worst-10% change (vol, static and reserve cells together)")
            front = [c for c in cells if not any(o[2] >= c[2] and o[4] >= c[4] and (o[2] > c[2] or o[4] > c[4]) for o in cells)]
            for c in sorted(front, key=lambda c: -c[2]):
                print(fmt(c))
            print("  ##### static fees and reserves for reference")
            for c in cells:
                if c[0] != "vol":
                    print(fmt(c))


if __name__ == "__main__":
    main()
