"""The lag fee against live, against a static base fee and against a reserve, on every source: Generator A (22 windows
of 112 days, 50 paths each, scans/gena_112d), F4 (500 paths over 2026 and over 2025-26, to 2026-12-05) and the real
tapes (the 22 Generator A windows; 2026 and 2025-26 to 2026-12-05).

Per source and metric, over the lagfee grid (rows lag_start, columns lag_base_fee; the 30 bp column is live):
  generator median change vs live and its 5% bound, worst-10% change and its 5% bound (Generator A: resampling whole
  starts; F4: resampling paths), mean change, the real change (Generator A: mean over the windows and how many improve)
then the control (0.01% row against the static row: what the arbitrageur's sizing floor alone changes), the cells
better than live on both the median and the worst 10%, and the front of median against worst-10% change with the
static fees and the reserve cells (0.1 / 0.2 / 0.5%, never refilled; scans/chop_2026 refill and scans/gena_112d refill,
the same paths) beside it.

Metrics: trd_adj (yb_apy_trd_adj at 20%, the default), end (that with the TRD open at the end charged once), market.

usage: uv run python scans/lagfee_2026/compare.py [--metric trd_adj|end|market] [--boot 300] [--sources gena,2026,2025-26]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SCANS = HERE.parent
sys.path.insert(0, str(SCANS / "lib"))
from explorer import MKT, TRD_ADJ, Scan  # noqa: E402

SOURCES = {  # name: (lag grid, reserve refill grid, label)
    "gena": (SCANS / "gena_112d/results/scan-lagfee.npz", SCANS / "gena_112d/results/scan-refill.npz",
             "Generator A, 22 windows x 50 paths, 112 days; real = the 22 windows"),
    "2026": (HERE / "results/scan-to1205.npz", SCANS / "chop_2026/results/scan-refill-to1205.npz",
             "F4, 500 paths, 2026-01-01 .. 2026-12-05; real = that tape"),
    "2025-26": (HERE / "results/scan-2025-26-to1205.npz", SCANS / "chop_2026/results/scan-refill-2025-26-to1205.npz",
                "F4, 500 paths, 2025-01-01 .. 2026-12-05; real = that tape"),
}
RESERVE_CELLS = [(1, 0), (2, 0), (3, 0)]  # refill grid: reserve 0.1 / 0.2 / 0.5%, never refilled (refill speed 0)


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
    args = ap.parse_args()
    for src in args.sources.split(","):
        lag_path, res_path, label = SOURCES[src]
        if not lag_path.exists():
            print(f"\n{lag_path}: missing")
            continue
        s, z = Scan(lag_path), np.load(lag_path)
        v = values(s, args.metric)
        live = v[:, 0, 0]  # lag_start 0, lag_base_fee 30 bp: live
        assert np.isclose(s.y.values[0], 0.003) and s.x.values[0] == 0
        assert np.allclose(v[:, :, 0], live[:, None], equal_nan=True), "the 30 bp column is not live on every row"
        if "seed" in z.files:  # Generator A: per-path start and seed
            gen, real, groups = z["seed"] >= 0, z["seed"] < 0, z["start_index"]
        else:
            gen, real, groups = s.ids > 0, s.ids == 0, None
        d = v - live[:, None, None]
        rng = np.random.default_rng(7)
        gi = np.where(gen)[0]
        if groups is not None:  # resample whole starts: a start's seeds share its history
            per = {k: gi[groups[gi] == k] for k in np.unique(groups[gi])}
            draws = [np.concatenate([per[k] for k in rng.choice(list(per), len(per))]) for _ in range(args.boot)]
        else:
            draws = [rng.choice(gi, len(gi)) for _ in range(args.boot)]
        med, wst = np.median(d[gen], axis=0), worst10(v[gen]) - worst10(live[gen])[..., None, None]
        med_lo = np.percentile([np.median(d[b], axis=0) for b in draws], 5, axis=0)
        wst_lo = np.percentile([worst10(v[b]) - worst10(live[b]) for b in draws], 5, axis=0)
        dr = d[real]
        print(f"\n=== {src} ({args.metric}): {label}")
        print(f"live: generator median {np.median(live[gen]):.2%}, worst-10% mean {worst10(live[gen]):.2%}, mean "
              f"{np.mean(live[gen]):.2%}; real {np.mean(live[real]):.2%}" + (f" (mean of {real.sum()})" if real.sum() > 1 else ""))
        for lab, a, f in [("generator median change vs live, pp", med * 100, "{:+9.2f}"),
                          ("  5% bound", med_lo * 100, "{:+9.2f}"),
                          ("generator worst-10% change vs live, pp", wst * 100, "{:+9.2f}"),
                          ("  5% bound", wst_lo * 100, "{:+9.2f}"),
                          ("generator mean change, pp", np.mean(d[gen], axis=0) * 100, "{:+9.2f}"),
                          ("generator paths better than live, share", np.mean(d[gen] > 0, axis=0), "{:9.0%}"),
                          ("real change vs live, pp" + (" (mean over the windows)" if real.sum() > 1 else ""),
                           dr.mean(axis=0) * 100, "{:+9.2f}")] + (
                [("real windows better (of %d)" % real.sum(), (dr > 0).sum(axis=0), "{:9d}")] if real.sum() > 1 else []):
            table(lab, a, s, f)
        # the control: the 0.01% row (sizing floor 30 bp) against the static row (floor = the fee)
        c = d[gen][:, 1, :] - d[gen][:, 0, :]
        print("  control, 0.01% row minus static row (the sizing floor alone): mean " +
              " ".join(f"{x * 100:+.2f}" for x in c.mean(axis=0)) + " pp; mean |difference| " +
              " ".join(f"{x * 100:.2f}" for x in np.abs(c).mean(axis=0)) + " pp")
        cells = []
        for i in range(len(s.x.values)):
            for j in range(1, len(s.y.values)):
                if i == 1:
                    continue  # the control row
                cells.append(("lag" if i else "static", f"{s.x.fmt(s.x.values[i])} / {s.y.fmt(s.y.values[j])}", med[i, j],
                              med_lo[i, j], wst[i, j], wst_lo[i, j], float(np.mean(d[gen][:, i, j])), float(dr[:, i, j].mean()),
                              int((dr[:, i, j] > 0).sum())))
        if res_path.exists():  # the reserve on the same paths, against the same live pool
            r = Scan(res_path)
            assert np.array_equal(r.ids, s.ids), "the reserve scan has other paths"
            vr = values(r, args.metric)
            assert np.allclose(vr[:, 0, -1], live, equal_nan=True), "the reserve scan's live pool differs"
            for (i, j) in RESERVE_CELLS:
                dd = vr[:, i, j] - live
                bm = np.percentile([np.median(dd[b]) for b in draws], 5)
                bw = np.percentile([worst10(vr[b, i, j]) - worst10(live[b]) for b in draws], 5)
                cells.append(("reserve", f"{r.x.fmt(r.x.values[i])} never refilled", np.median(dd[gen]), bm,
                              worst10(vr[gen, i, j]) - worst10(live[gen]), bw, float(np.mean(dd[gen])),
                              float(dd[real].mean()), int((dd[real] > 0).sum())))
        nreal = int(real.sum())
        fmt = lambda c: (f"  {c[0]:7s} {c[1]:26s} median {c[2] * 100:+6.2f} [{c[3] * 100:+6.2f}], worst 10% {c[4] * 100:+6.2f} "  # noqa: E731
                         f"[{c[5] * 100:+6.2f}], mean {c[6] * 100:+6.2f}; real {c[7] * 100:+6.2f} pp"
                         + (f", {c[8]}/{nreal} better" if nreal > 1 else ""))
        print(f"  ##### better than live on both the median and the worst 10% (5% bounds above zero)")
        good = [c for c in cells if c[3] > 0 and c[5] > 0]
        for c in sorted(good, key=lambda c: -c[2]):
            print(fmt(c))
        if not good:
            print("    none")
        print(f"  ##### the front of median change against worst-10% change (lag, static and reserve cells together)")
        front = [c for c in cells if not any(o[2] >= c[2] and o[4] >= c[4] and (o[2] > c[2] or o[4] > c[4]) for o in cells)]
        for c in sorted(front, key=lambda c: -c[2]):
            print(fmt(c))
        print(f"  ##### static fees and reserves for reference")
        for c in cells:
            if c[0] != "lag":
                print(fmt(c))


if __name__ == "__main__":
    main()
