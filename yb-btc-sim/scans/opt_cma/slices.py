"""2D slices through a point of a CMA-ES run (by default its best), every other dimension held at the point.

Two kinds of slice:
  --pair rpf,donation    two search dimensions: every cell runs the whole base-fee sweep, and shows the optimizer's
                         own objective (mean yb_apy_trd_adj with the fee solved on the mask's boundary) and that fee
  --pair rpf,fee         a search dimension x the base fee: the raw mean yb_apy_trd_adj, with the mask's boundary
                         (the run's mask statistic of the weekly TRD = its cap) drawn on it

The grid spans --span around the point in the search coordinates (log for the half-lives), --n values per side, on
the run's own paths or on --ids (fresh seeds: the landscape without the search's own overfitting). The live pool runs
alongside, and its mean APR and mask cap (--mask-rel x its mask statistic) are taken on the same paths. --at picks the
point: the run's best, a candidate of its history (g33c8: generation 33, candidate 8) or coordinates.
Output: results/<run>/slice-<a>-<b>[-<tag>].npz (per path, candidate and fee) and .png.

  .venv/bin/python scans/opt_cma/slices.py --run f4-ema --pair rpf,fee --hosts blade-a3,... --procs 6 --workers 24
  uv run python scans/opt_cma/slices.py --run f4-ema --pair rpf,fee --plot     # replot a slice already evaluated
  uv run python scans/opt_cma/slices.py --run f4-cvar --pair rpf,fee --tag fresh --show   # in a window
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from space import (FEES, LIVE_FEE, PARAMS, candidate, describe, live_coords, mask_label, mask_stat,  # noqa: E402
                   objective, use_bounds)

SLICE_FEES = [round(0.003 * 2 ** (k / 6), 7) for k in range(-2, 17)]  # 23.8 .. 190 bp, twice as fine as the sweep


def fmt(dim: str, v: float) -> str:
    if dim == "fee":
        return f"{v * 1e4:.0f}"
    if dim == "donation":
        return f"{v:.2%}"
    if dim == "fast_hl":
        return f"{v / 3600:.2g}h"
    if dim == "slow_ratio":
        return f"x{v:.2g}"
    return f"{v:.3g}"


def plot(npz: Path, mask_q: float, kind: str = "pct", show: bool = False) -> Path:
    """Draw a slice to its .png, or with show open it in a window (zoom, pan, the values under the cursor)."""
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    elif "MPLBACKEND" not in os.environ:
        matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    pick = lambda v, n: min(max(int(round(v)), 0), n - 1)  # noqa: E731  the cell index under the cursor
    z = np.load(npz, allow_pickle=True)
    a, b = str(z["a"]), str(z["b"])
    A, T, fees = z["trd_adj"].astype(float), z["trd7"].astype(float), z["fees"]
    Am, Qm = np.nanmean(A, axis=0), mask_stat(T, mask_q, kind)
    j = list(fees).index(LIVE_FEE)  # the last candidate is the live pool
    live, cap = {"apr": Am[-1, j]}, float(z["mask_rel"]) * Qm[-1, j]
    Am, Qm = Am[:-1], Qm[:-1]
    xa = z["va"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), constrained_layout=True)
    if b == "fee":  # raw grid: [candidates along a, fees]
        V, Y = (Am - live["apr"]) * 100, np.asarray(fees) * 1e4
        lim = np.nanmax(np.abs(V))
        for ax, M, title, cmap, kw in [
            (axes[0], V, "mean yb_apy_trd_adj vs live, pp", "RdBu", dict(vmin=-lim, vmax=lim)),
            (axes[1], Qm * 100, f"{mask_label(mask_q, kind)}, %", "Blues", {})]:
            im = ax.pcolormesh(np.arange(len(xa)), np.arange(len(Y)), M.T, cmap=cmap, shading="nearest", **kw)
            ax.contour(np.arange(len(xa)), np.arange(len(Y)), Qm.T, levels=[cap], colors="k", linewidths=1.5)
            ax.set_xticks(range(len(xa)), [fmt(a, v) for v in xa], rotation=45, fontsize=8)
            ax.set_yticks(range(0, len(Y), 2), [f"{v:.0f}" for v in Y[::2]], fontsize=8)
            ax.set_xlabel(a), ax.set_ylabel("base fee, bp"), ax.set_title(title, fontsize=10)
            fig.colorbar(im, ax=ax)
            ax.format_coord = lambda x, y: (
                f"{a} {fmt(a, xa[pick(x, len(xa))])}, fee {Y[pick(y, len(Y))]:.0f} bp: "
                f"{V[pick(x, len(xa)), pick(y, len(Y))]:+.2f} pp vs live, mask {Qm[pick(x, len(xa)), pick(y, len(Y))]:.1%} "
                f"(cap {cap:.1%})")
        cen = int(z["center_a"])
        for ax in axes:
            ax.axvline(cen, color="0.4", lw=0.8, ls=":")
    else:  # cells [n_a x n_b], each with the fee solved
        xb = z["vb"]
        na, nb = len(xa), len(xb)
        res = [objective(Am[c], Qm[c], list(fees), cap) for c in range(na * nb)]
        V = np.array([r["value"] if r["feasible"] else np.nan for r in res]).reshape(na, nb)
        F = np.array([r["fee"] if r["feasible"] else np.nan for r in res]).reshape(na, nb)
        V = (V - live["apr"]) * 100
        lim = np.nanmax(np.abs(V)) if np.isfinite(V).any() else 1
        for ax, M, title, cmap, kw in [
            (axes[0], V, "objective vs live, pp (fee on the mask's boundary)", "RdBu", dict(vmin=-lim, vmax=lim)),
            (axes[1], F * 1e4, "that base fee, bp", "Blues", {})]:
            ax.set_facecolor("0.85")  # grey: no feasible fee on the sweep
            im = ax.pcolormesh(np.arange(na), np.arange(nb), M.T, cmap=cmap, shading="nearest", **kw)
            ax.set_xticks(range(na), [fmt(a, v) for v in xa], rotation=45, fontsize=8)
            ax.set_yticks(range(nb), [fmt(b, v) for v in xb], fontsize=8)
            ax.set_xlabel(a), ax.set_ylabel(b), ax.set_title(title, fontsize=10)
            ax.plot(int(z["center_a"]), int(z["center_b"]), "k*", ms=12)
            fig.colorbar(im, ax=ax)
            ax.format_coord = lambda x, y: (
                f"{a} {fmt(a, xa[pick(x, na)])}, {b} {fmt(b, xb[pick(y, nb)])}: "
                f"{V[pick(x, na), pick(y, nb)]:+.2f} pp vs live at {F[pick(x, na), pick(y, nb)] * 1e4:.0f} bp")
    fig.suptitle(f"{npz.parent.name}: {z['describe']}\n{A.shape[0]} paths ({z['ids_spec']}); live {live['apr']:.2%}, "
                 f"cap: {mask_label(mask_q, kind)} <= {cap:.1%}",
                 fontsize=10)
    out = npz.with_suffix(".png")
    if show:
        plt.show()
        return out
    fig.savefig(out, dpi=110)
    return out


def main() -> None:
    from optimize import days_of, evaluate, summarise, all_ids
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--pair", required=True, help="two of the run's dimensions, or one and 'fee'")
    ap.add_argument("--n", type=int, default=9)
    ap.add_argument("--span", type=float, default=0.2, help="half-width in the [0, 1] search coordinates")
    ap.add_argument("--at", default="best", help="'best', a history candidate (g33c8) or a JSON list of coordinates")
    ap.add_argument("--tag", default="", help="suffix of the output files")
    ap.add_argument("--ids", default="", help="paths (default: the run's)")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--stall", type=float, default=900.0)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--plot", action="store_true", help="only replot")
    ap.add_argument("--show", action="store_true", help="open a slice already evaluated in a window")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    cfg = json.loads((run / "config.json").read_text())
    use_bounds(cfg.get("bounds", ""))
    args.source = cfg["source"]
    st = json.loads((run / "best.json").read_text())
    dims = cfg["dims"].split(",")
    a, b = args.pair.split(",")
    if a == "fee":
        a, b = b, a
    npz = run / f"slice-{a}-{b}{'-' + args.tag if args.tag else ''}.npz"
    if args.plot or args.show:
        print(plot(npz, cfg["mask_q"], cfg.get("mask_stat", "pct"), show=args.show))
        return
    if args.at == "best":
        u0 = st["best"]["u"]
    elif args.at.startswith("g"):
        g, c = map(int, args.at[1:].split("c"))
        u0 = next(r["u"] for r in map(json.loads, (run / "history.jsonl").read_text().splitlines())
                  if r["gen"] == g and r["c"] == c)
    else:
        u0 = json.loads(args.at)
    ia = dims.index(a)
    def grid(i: int) -> list[float]:  # 2 x span wide around the point, shifted inside [0, 1] at an edge
        lo = min(max(u0[i] - args.span, 0.0), max(1.0 - 2 * args.span, 0.0))
        return list(np.linspace(lo, min(lo + 2 * args.span, 1.0), args.n))
    ua = grid(ia)
    if b == "fee":
        us = [[*u0[:ia], x, *u0[ia + 1:]] for x in ua]
        fees, ub = SLICE_FEES, []
    else:
        ib = dims.index(b)
        ub = grid(ib)
        us = []
        for x in ua:
            for y in ub:
                u = list(u0)
                u[ia], u[ib] = x, y
                us.append(u)
        fees = FEES
    cands = [candidate(dims, u) for u in us] + [candidate(dims, live_coords(dims))]
    if LIVE_FEE not in fees:
        fees = sorted(fees + [LIVE_FEE])
    name = npz.stem
    gen_file = run / f"{name}.json"
    gen_file.write_text(json.dumps({"source": cfg["source"], "candidates": cands, "fees": fees}))
    ids = all_ids(cfg["source"], args.ids or cfg["ids"])
    out = run / "eval" / name
    got = evaluate(gen_file, out, ids, args, run / "logs")
    A, T, _ = summarise(out, got, len(cands), len(fees), days_of(cfg["source"]))
    np.savez_compressed(npz, ids=np.array(got), trd_adj=A.astype(np.float32), trd7=T.astype(np.float32),
                        fees=np.array(fees), a=a, b=b, va=np.array([PARAMS[a].value(x) for x in ua]),
                        vb=np.array([PARAMS[b].value(y) for y in ub]) if ub else np.array([]),
                        center_a=int(np.argmin(np.abs(np.array(ua) - u0[ia]))),
                        center_b=int(np.argmin(np.abs(np.array(ub) - u0[dims.index(b)]))) if ub else -1,
                        describe=describe(dims, u0), u0=np.array(u0), mask_rel=cfg["mask_rel"],
                        ids_spec=args.ids or cfg["ids"])
    shutil.rmtree(out, ignore_errors=True)
    print(plot(npz, cfg["mask_q"], cfg.get("mask_stat", "pct")))


if __name__ == "__main__":
    main()
