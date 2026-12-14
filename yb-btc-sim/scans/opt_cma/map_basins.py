"""Stage 1 of a global scan, read: a --design sobol run's map (history.jsonl) -> the feasible region, the distinct basins
among its best points and the settings that matter, for one or more score floors.

    python scans/opt_cma/map_basins.py --run mingeo-map-y2026-v14 --floors 0.02,0.025 [--top 0.15 --radius 0.6 --starts 3]

For each floor, a point is feasible when its score (the logged raw objective) is at least the floor and the mean of its
worst 25% of the weekly TRD is at most --tail-cap-rel x live's (logged tail_1 against the live reference in best.json).
Among the feasible points, the best --top share by the mask statistic (q, lower is better) are grouped greedily into
basins: the best remaining point opens a basin, and every point within --radius of it (Euclidean, in the [0, 1]
coordinates of the 13 settings) joins it. Each basin is reported by its best point, its size and spread, and the
--starts best basins become the stage-2 start points (written to <run>/starts-<floor>.json as --start-u strings).

--derive-from SRC --mask-stat KIND --mask-q Q: write --run as a copy of map SRC rescored with another mask statistic
first, from SRC's per-path worst weeks (its gen-*.npz, gitignored: fetch them from the cluster). The score and the
worst-25% tail do not depend on the statistic, so no simulation is needed.

Sensitivity: for each setting, the correlation ratio eta^2 (the share of the variance explained by 8 equal bins of the
coordinate) of the score over all points, and of q over the feasible points; and where the feasible points sit (their
mean coordinate against 0.5, the mean of a uniform sample).
"""
import argparse
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def eta2(u: np.ndarray, y: np.ndarray, bins: int = 8) -> float:
    ok = np.isfinite(y)
    u, y = u[ok], y[ok]
    if len(y) < 2 * bins or np.var(y) == 0:
        return float("nan")
    b = np.minimum((u * bins).astype(int), bins - 1)
    means = np.array([y[b == k].mean() if np.any(b == k) else np.nan for k in range(bins)])
    counts = np.array([np.sum(b == k) for k in range(bins)])
    ok = counts > 0
    return float(np.sum(counts[ok] * (means[ok] - y.mean()) ** 2) / np.sum((y - y.mean()) ** 2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--floors", default="0.02,0.025")
    ap.add_argument("--top", type=float, default=0.15, help="the share of feasible points grouped into basins")
    ap.add_argument("--radius", type=float, default=0.6)
    ap.add_argument("--starts", type=int, default=3)
    ap.add_argument("--plot", action="store_true", help="draw <run>/map.png")
    ap.add_argument("--derive-from", default="", help="rescore this map with --mask-stat / --mask-q into --run first")
    ap.add_argument("--mask-stat", default="body")
    ap.add_argument("--mask-q", type=float, default=90.0)
    a = ap.parse_args()
    run = HERE / "results" / a.run
    if a.derive_from:
        derive(HERE / "results" / a.derive_from, run, a.mask_stat, a.mask_q)
    cfg = json.loads((run / "config.json").read_text())
    dims = cfg["dims"].split(",")
    live = json.loads((run / "best.json").read_text())["live"]
    rel = cfg.get("tail_cap_rel", 1.0)
    R = [json.loads(line) for line in (run / "history.jsonl").read_text().splitlines()]
    U = np.array([r["u"] for r in R])
    q = np.array([r["q"] for r in R], dtype=float)
    score = np.array([r["raw"] for r in R], dtype=float)
    tail = np.array([r.get("tail_1", np.nan) for r in R], dtype=float)
    apy = np.array([r.get("apy_at_fee", np.nan) for r in R], dtype=float)
    cap = rel * live["tcap_1"]
    print(f"{a.run}: {len(R)} points over {len(dims)} settings, {cfg['ids']} paths; live: q {live['q']:.2%}, "
          f"score {live['value']:.2%}, worst 25% {live['tcap_1']:.1%} (the cap {cap:.1%})")
    print("\nsensitivity (eta^2: the share of the variance one setting explains, 8 bins)")
    print(f"  {'setting':13s} {'score, all':>11s} {'q, feasible 2%':>15s} {'feasible: mean u':>17s}")
    feas2 = (score >= 0.02) & (tail <= cap) & np.isfinite(q)
    for i, d in enumerate(dims):
        print(f"  {d:13s} {eta2(U[:, i], score):11.3f} {eta2(U[feas2, i], q[feas2]):15.3f} "
              f"{U[feas2, i].mean() if feas2.any() else np.nan:17.2f}")
    for fl in map(float, a.floors.split(",")):
        feas = (score >= fl) & (tail <= cap) & np.isfinite(q)
        idx = np.flatnonzero(feas)
        print(f"\n== floor {fl:.1%}: {feas.sum()} of {len(R)} points feasible ({100 * feas.mean():.1f}%); "
              f"best q {np.nanmin(q[feas]):.2%}" if feas.any() else f"\n== floor {fl:.1%}: no feasible point")
        if not feas.any():
            continue
        order = idx[np.argsort(q[idx])]
        top = order[:max(5, int(np.ceil(a.top * len(order))))]
        left, basins = list(top), []
        while left:
            c = left[0]
            members = [j for j in left if np.linalg.norm(U[j] - U[c]) <= a.radius]
            basins.append((c, members))
            left = [j for j in left if j not in members]
        print(f"  {len(top)} best feasible points in {len(basins)} basins (radius {a.radius}); each by its best point:")
        for b, (c, m) in enumerate(basins[:8]):
            spread = np.mean([np.linalg.norm(U[j] - U[c]) for j in m]) if len(m) > 1 else 0.0
            near = min((np.linalg.norm(U[c] - U[o]) for o, _ in basins[:b]), default=np.nan)
            print(f"  {b + 1}. q {q[c]:.2%}  score {score[c]:.2%}  APY {apy[c]:.2%}  worst25 {tail[c]:.1%}  "
                  f"{len(m)} points, spread {spread:.2f}, from the better basins {near:.2f}\n     {R[c]['describe']}")
        starts = [",".join(f"{v:.6f}" for v in U[c]) for c, _ in basins[:a.starts]]
        out = run / f"starts-{fl:g}.json"
        out.write_text(json.dumps({"floor": fl, "dims": dims, "starts": starts,
                                   "describe": [R[c]["describe"] for c, _ in basins[:a.starts]],
                                   "q": [float(q[c]) for c, _ in basins[:a.starts]]}, indent=1))
        print(f"  -> {out.name}: {len(starts)} start points")
    if a.plot:
        plot(run, dims, U, q, score, tail, cap, live, [float(f) for f in a.floors.split(",")])


def derive(src: Path, dst: Path, kind: str, q: float) -> None:
    """dst: map src rescored with the mask statistic (kind, q) from its per-path worst weeks."""
    import sys
    sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
    from space import mask_stat
    cfg = json.loads((src / "config.json").read_text())
    Q = {}
    for f in sorted(src.glob("gen-[0-9][0-9][0-9][0-9].npz")):
        z = np.load(f)
        t7 = z["trd7"].astype(float)
        Q[int(f.stem[4:])] = mask_stat(np.where(t7 >= 0, t7, np.nan), q, kind)[:, 0]
    R = [json.loads(line) for line in (src / "history.jsonl").read_text().splitlines()]
    if set(Q) != {r["gen"] for r in R}:
        raise SystemExit(f"{src.name}: per-path files for generations {sorted(Q)[:3]}.. do not match the history")
    dst.mkdir(exist_ok=True)
    with (dst / "history.jsonl").open("w") as fh:
        for r in R:
            r = {k: v for k, v in r.items() if k != "value"}  # the source objective's value: not this one's
            r["q"] = float(Q[r["gen"]][r["c"]])
            fh.write(json.dumps(r) + "\n")
    b = json.loads((src / "best.json").read_text())
    b["live"]["q"] = float(Q[0][-1])  # the first generation's last candidate is live
    b.pop("best", None)
    (dst / "best.json").write_text(json.dumps(b, indent=1))
    (dst / "config.json").write_text(json.dumps({**cfg, "run": dst.name, "mask_stat": kind, "mask_q": q,
                                                 "derived_from": src.name}, indent=1))
    (dst / "DERIVED.txt").write_text(f"{src.name} rescored with mask statistic {kind} {q:g} (map_basins.py "
                                     f"--derive-from {src.name} --mask-stat {kind} --mask-q {q:g}): the same points, "
                                     f"paths and scores; q recomputed from {src.name}'s gen-*.npz.\n")
    print(f"{dst.name}: {len(R)} points of {src.name} rescored ({kind} {q:g}); live q {b['live']['q']:.2%}")


def plot(run: Path, dims: list, U, q, score, tail, cap, live: dict, floors: list) -> None:
    """The map: q against the score for every point (left), and q against each setting for the points that pass the
    lowest floor and the cap (right; the setting in its own units), with the stage-2 start points ringed."""
    import sys
    import matplotlib
    import matplotlib.ticker
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
    from space import PARAMS, mask_label, use_bounds
    use_bounds(json.loads((run / "config.json").read_text()).get("bounds", ""))
    ok = np.isfinite(q) & np.isfinite(score)
    capped = tail <= cap
    lo, hi = min(floors), max(floors)
    grey, c1, c2, cl = "#b4b4b4", "#4a90c2", "#1f4e79", "#c0392b"
    starts = {}
    for fl in floors:
        f = run / f"starts-{fl:g}.json"
        if f.exists():
            for u in json.loads(f.read_text())["starts"]:
                starts[u] = np.array([float(v) for v in u.split(",")])
    si = [int(np.argmin(np.linalg.norm(U - v, axis=1))) for v in starts.values()]
    fig = plt.figure(figsize=(17, 9.5))
    gs = fig.add_gridspec(4, 6, width_ratios=[2.2, 0.15, 1, 1, 1, 1], hspace=0.55, wspace=0.35)
    ax = fig.add_subplot(gs[:, 0])
    m0 = ok & ~((score >= lo) & capped)
    ax.scatter(100 * score[m0], 100 * q[m0], s=6, c=grey, lw=0, label="fails the floor or the cap")
    m1 = ok & (score >= lo) & (score < hi) & capped
    ax.scatter(100 * score[m1], 100 * q[m1], s=16, c=c1, lw=0, label=f"feasible at {lo:.1%}")
    m2 = ok & (score >= hi) & capped
    ax.scatter(100 * score[m2], 100 * q[m2], s=16, c=c2, lw=0, label=f"feasible at {hi:.1%} too")
    ax.scatter(100 * score[si], 100 * q[si], s=110, facecolors="none", edgecolors="k", lw=1.2,
               label="stage-2 start points")
    ax.scatter([100 * live["value"]], [100 * live["q"]], s=90, marker="*", c=cl, zorder=5, label="live (30 bp)")
    for fl in floors:
        ax.axvline(100 * fl, c="k", lw=0.6, ls=":")
    ax.set_xlim(-1, 6)
    ax.set_ylim(0, max(30, 100 * live["q"] * 2.2))
    ax.set_xlabel("score: median TRD-adjusted gm60, %")
    cfg = json.loads((run / "config.json").read_text())
    ax.set_ylabel(f"{mask_label(cfg['mask_q'], cfg['mask_stat'])}, %  (lower is better)")
    ax.set_title(f"{run.name}: {len(q)} Sobol points, {int(m1.sum() + m2.sum())} feasible at {lo:.1%}", fontsize=10)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, loc="upper left")
    feas = ok & (score >= lo) & capped
    for i, d in enumerate(dims):
        a2 = fig.add_subplot(gs[i // 4, 2 + i % 4])
        p = PARAMS[d]
        val = np.array([p.value(u) for u in U[:, i]])
        a2.scatter(val[feas & ~m2], 100 * q[feas & ~m2], s=9, c=c1, lw=0)
        a2.scatter(val[m2], 100 * q[m2], s=9, c=c2, lw=0)
        a2.scatter(val[si], 100 * q[si], s=50, facecolors="none", edgecolors="k", lw=1)
        a2.axvline(p.live, c=cl, lw=0.8, ls="--")
        if p.scale == "log":
            a2.set_xscale("log")
            a2.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        a2.set_xlim(p.lo, p.hi)
        a2.set_title(d, fontsize=9)
        a2.tick_params(labelsize=7)
        a2.grid(alpha=0.25)
    fig.text(0.62, 0.02, "right: q against each setting (its own units; dashed: live) for the points feasible at "
             f"{lo:.1%}; ringed: the stage-2 start points", fontsize=8, ha="center")
    fig.savefig(run / "map.png", dpi=110, bbox_inches="tight")
    print(f"  -> {run.name}/map.png")


if __name__ == "__main__":
    main()
