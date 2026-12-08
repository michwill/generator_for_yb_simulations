"""Check a CMA-ES run's best points on paths it never saw: the live pool, the best feasible candidate and the --top
next best distinct ones (at least --sep apart in the search coordinates), each over the base-fee sweep, on fresh F4
seeds (default 501-1500, plus the real tape, id 0) or on Generator A (--source gena: 22 windows x 50 seeds plus the 22
real windows). The cap is recomputed from the live pool on the same paths; each point's fee is solved again.

  .venv/bin/python scans/opt_cma/validate.py --run f4-ema --hosts blade-a3,... --procs 6 --workers 24
  .venv/bin/python scans/opt_cma/validate.py --run f4-ema --source gena --ids all --hosts ...
  uv run python scans/opt_cma/validate.py --run f4-ema --report        # re-print from the saved file
  .venv/bin/python scans/opt_cma/validate.py --run f4-cvar --top -1 --extra f4-cvar/g25c1 \
      --point r0.60:g25c1:rpf=0.60,donation=0.0005 --ids 0,2501-4000 --tag band --hosts ...   # explicit points

With SCAN_ORACLE set (F4: pyth, shift<+-bp>), the oracle feed is that one, and the files are named
validate-<source>-<oracle>. Output: results/<run>/validate-<source>[-<oracle>][-<tag>].npz and .txt.

The final choice (the report's last lines): the points whose gain is not distinguishable from the best one's on these
paths (a paired bootstrap over paths, the fee and the cap re-solved in every draw: the best is ahead by less than its
90% interval), and among them the one with the fewest losing 60-day windows. --top-loss adds candidates of the
search's plateau (within --within of its best value) with the fewest losing 60-day windows, so that choice has some.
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
from space import (FEES, LIVE_FEE, OBJECTIVES, PARAMS, candidate, describe, live_coords, mask_label,  # noqa: E402
                   mask_stat, objective, objective_matrix, objective_values, trd_adj, use_bounds)

EXT = ("yb_apy", "market", "yb_apy_gm60", "yb_apy_gm60_floor_share", "yb_apy_gm60_worst", "yb_pressure_frac_avg",
       "yb_apy_par", "yb_trd_log_avg",  # the parts of yb_apy_trd_adj, kept per path
       "yb_trd_final", "yb_trd_max", "max_7d_rel_price_diff")  # the end-of-window TRD, its maximum, the worst week's gap


def points(run: Path, dims: list[str], top: int, sep: float, top_loss: int = 0,
           within: float = 0.005) -> list[tuple[str, list[float]]]:
    """Live, the best feasible candidate and the next --top best at least --sep apart (in the search coordinates); then
    --top-loss more, each --sep apart from all before, from the candidates within --within of the best value, by the
    fewest losing 60-day windows at their fee (runs that record it)."""
    recs = [json.loads(line) for line in (run / "history.jsonl").read_text().splitlines()]
    recs = sorted((r for r in recs if r["feasible"]), key=lambda r: -r["value"])
    out = [("live", live_coords(dims))]

    def take(pool, n, tag=""):
        k = 0
        for r in pool:
            if k >= n:
                break
            u = np.array(r["u"])
            if all(np.max(np.abs(u - np.array(p))) >= sep for _, p in out[1:]):
                out.append((f"#{len(out)}{tag} g{r['gen']}c{r['c']}", list(map(float, u))))
                k += 1
    take(recs, top + 1)
    if top_loss and recs and "loss60_at_fee" in recs[0]:
        plateau = [r for r in recs if r["value"] >= recs[0]["value"] - within and np.isfinite(r["loss60_at_fee"])]
        take(sorted(plateau, key=lambda r: r["loss60_at_fee"]), top_loss, "L")
    return out


def at_fee(M: np.ndarray, fees: list[float], fee: float) -> np.ndarray:
    """M [..., fees] read at a fee between sweep points (linear in log fee; the ends beyond the sweep)."""
    lf = np.log(fees)
    x = float(np.clip(np.log(fee), lf[0], lf[-1])) if np.isfinite(fee) else lf[-1]
    k = int(min(np.searchsorted(lf, x, side="right") - 1, len(fees) - 2))
    t = (x - lf[k]) / (lf[k + 1] - lf[k])
    return (1 - t) * M[..., k] + t * M[..., k + 1]


def solve_all(A, T, fees, q, kind, rel, absolute, obj="trd_adj"):
    """Every point's objective on the paths of A (the per-path values the objective `obj` aggregates), T [paths, points,
    fees]; point 0 is live, at its 30 bp."""
    Am, Qm = objective_values(obj, A), mask_stat(T, q, kind)
    j = fees.index(LIVE_FEE)
    cap = absolute if absolute > 0 else rel * Qm[0, j]
    res = [dict(value=Am[0, j], fee=LIVE_FEE, apr=Am[0, j], q=Qm[0, j], feasible=True)]
    res += [objective(Am[c], Qm[c], fees, cap) for c in range(1, A.shape[1])]
    return res, cap, Am[0, j]


def bootstrap(A, T, fees, q, kind, rel, absolute, draws=300, seed=7, obj="trd_adj"):
    """Gains over live [draws, points], the paths resampled, the fee and the cap re-solved in every draw."""
    rng = np.random.default_rng(seed)
    n, out = A.shape[0], []
    for _ in range(draws):
        idx = rng.integers(0, n, n)
        res, _, base = solve_all(A[idx], T[idx], fees, q, kind, rel, absolute, obj)
        out.append([r["value"] - base if r["feasible"] else np.nan for r in res])
    return np.array(out)


def report(npz: Path, mask_q: float, mask_rel: float, mask_abs: float = 0.0, kind: str = "pct",
           draws: int = 300, obj: str = "trd_adj") -> str:
    z = np.load(npz, allow_pickle=True)
    ids, names, desc = z["ids"], list(z["names"]), list(z["describe"])
    fees = list(z["fees"])
    real = (ids % 100 == 0) if str(z["source"]) == "gena" else (ids == 0)
    A, T = z["trd_adj"].astype(float), z["trd7"].astype(float)
    ext = {k: (z[k].astype(float) if k in z.files else np.full(A.shape, np.nan)) for k in EXT}
    ext["yb_apy_gm60_floor_share"] = np.where(ext["yb_apy_gm60_floor_share"] >= 0, ext["yb_apy_gm60_floor_share"], np.nan)
    syn = ~real
    if obj == "gm60_adj" and not np.isfinite(ext["yb_pressure_frac_avg"]).any():
        raise SystemExit(f"{npz.name}: no yb_pressure_frac_avg (evaluated before it was kept): rerun the evaluation")
    O = objective_matrix(obj, A, ext["yb_apy_gm60"], ext["yb_pressure_frac_avg"])
    res, cap, base = solve_all(O[syn], T[syn], fees, mask_q, kind, mask_rel, mask_abs, obj)
    G = bootstrap(O[syn], T[syn], fees, mask_q, kind, mask_rel, mask_abs, draws, obj=obj) if draws else None
    with np.errstate(all="ignore"):
        stats = {"apy_med": np.nanmedian(ext["yb_apy"][syn], axis=0), "gm60": np.nanmedian(ext["yb_apy_gm60"][syn], axis=0),
                 "loss60": np.nanmean(ext["yb_apy_gm60_floor_share"][syn], axis=0),
                 "worst60": np.nanmedian(ext["yb_apy_gm60_worst"][syn], axis=0),
                 "mkt": np.nanmean(ext["market"][syn], axis=0), "mkt_med": np.nanmedian(ext["market"][syn], axis=0),
                 "mkt_p10": np.nanpercentile(ext["market"][syn], 10, axis=0), "trd_adj": np.nanmean(A[syn], axis=0)}
    lab = "p90 TRD" if kind == "pct" else "tail TRD"
    lines = [f"{npz.name}: {OBJECTIVES[obj]}; {syn.sum()} paths ({real.sum()} real tapes reported apart), mask: {mask_label(mask_q, kind)} "
             f"<= {cap:.2%}" + ("" if mask_abs > 0 else f" (= {mask_rel:g} x live's)") +
             (f"; 90% intervals from {draws} bootstrap draws over paths, the fee re-solved" if G is not None else ""), "",
             f"{'point':>13} {'value':>8} {'vs live':>8} {'90% interval':>16} {'fee bp':>7} {lab:>8} | at that fee: "
             f"{'trd_adj':>7} {'apy med':>7} {'gm60 md':>7} {'loss60':>7} {'worst60':>7} | {'market':>7} {'med':>7} {'p10':>7} | "
             f"real: {'trd_adj':>8} {'market':>8}"]
    for c, (name, r) in enumerate(zip(names, res)):
        sv = {k: float(at_fee(v[c], fees, r["fee"])) for k, v in stats.items()}
        jf = int(np.argmin(np.abs(np.log(fees) - np.log(r["fee"])))) if np.isfinite(r["fee"]) else len(fees) - 1
        rmean = lambda m: np.nanmean(m[real, c, jf]) if real.any() else np.nan  # noqa: E731
        ci = (f"[{np.nanpercentile(G[:, c], 5):+.2%}, {np.nanpercentile(G[:, c], 95):+.2%}]"
              if G is not None and c and np.isfinite(G[:, c]).any() else "")
        lines.append(f"{name:>13} {r['value']:8.2%} {r['value'] - base:+8.2%} {ci:>16} {r['fee'] * 1e4:7.1f} {r['q']:8.2%}"
                     f"{'' if r['feasible'] else ' (infeasible)':>1} | {'':>13}{sv['trd_adj']:7.2%} {sv['apy_med']:7.2%} {sv['gm60']:7.2%} "
                     f"{sv['loss60']:7.1%} {sv['worst60']:+7.1%} | {sv['mkt']:7.2%} {sv['mkt_med']:7.2%} "
                     f"{sv['mkt_p10']:+7.2%} | {'':>6}{rmean(A):8.2%} {rmean(ext['market']):8.2%}")
    lines += ["", f"value: {OBJECTIVES[obj]}, with the fee solved on the mask; trd_adj: the mean yb_apy_trd_adj there; "
              "apy med, gm60 md: medians over paths of the plain APY and of yb_apy_gm60; loss60: the share of 60-day "
              "windows that lose (over all paths); worst60: the median of each path's worst 60-day window; market: "
              "market-marked APR (mean, median, 10th percentile); read at each point's fee between sweep points; real: "
              "the real tape(s), at the nearest sweep fee."]
    if G is not None:
        feas = [c for c in range(1, len(names)) if res[c]["feasible"]]
        if feas:
            b = max(feas, key=lambda c: res[c]["value"])
            tied = []
            for c in feas:
                d = G[:, c] - G[:, b]
                p_ahead = float(np.nanmean(d > 0)) if c != b else 0.5
                if c == b or np.nanpercentile(d, 95) >= 0:
                    tied.append(c)
                lines.append(f"{'':>2}{names[c]:>13}: {res[c]['value'] - res[b]['value']:+.2%} vs the best on these paths "
                             f"(90%: [{np.nanpercentile(d, 5):+.2%}, {np.nanpercentile(d, 95):+.2%}], ahead in "
                             f"{p_ahead:.0%} of draws)" if c != b else f"{'':>2}{names[c]:>13}: the best on these paths")
            loss = lambda c: at_fee(stats["loss60"][c], fees, res[c]["fee"])  # noqa: E731
            pick = min(tied, key=lambda c: (np.nan_to_num(loss(c), nan=1.0), -res[c]["value"]))
            lines += ["", f"not distinguishable from the best ({names[b]}): {', '.join(names[c] for c in tied)}",
                      f"of those, the fewest losing 60-day windows: {names[pick]} ({loss(pick):.1%}, live "
                      f"{float(stats['loss60'][0, fees.index(LIVE_FEE)]):.1%}), {res[pick]['value'] - base:+.2%} vs live "
                      f"at {res[pick]['fee'] * 1e4:.0f} bp"]
    lines += [""] + [f"{n:>13}: {d}" for n, d in zip(names, desc)]
    return "\n".join(lines)


def main() -> None:
    from optimize import all_ids, days_of, evaluate
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--source", default="f4", choices=["f4", "gena"])
    ap.add_argument("--ids", default="0,501-1500")
    ap.add_argument("--top", type=int, default=4)
    ap.add_argument("--sep", type=float, default=0.05)
    ap.add_argument("--top-loss", type=int, default=0, help="more points: the plateau's fewest losing 60-day windows")
    ap.add_argument("--within", type=float, default=0.005, help="the plateau: within this of the search's best value")
    ap.add_argument("--draws", type=int, default=300, help="bootstrap draws (0: none)")
    ap.add_argument("--extra", default="", help="more points from runs' histories, e.g. f4-ema/g33c8,f4-cvar/g25c1")
    ap.add_argument("--point", action="append", default=[],
                    help="an explicit point, NAME:BASE:dim=value,...: BASE (live or a history candidate of this run, "
                         "g25c1) with those dimensions set, e.g. r0.60:g25c1:rpf=0.60,donation=0.0005 (repeatable)")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--stall", type=float, default=900.0)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--tag", default="", help="suffix of the output files")
    ap.add_argument("--objective", default="", choices=["", *OBJECTIVES], help="default: the run's")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    cfg = json.loads((run / "config.json").read_text())
    use_bounds(cfg.get("bounds", ""))
    oracle = os.environ.get("SCAN_ORACLE", "binance")
    npz = run / f"validate-{args.source}{'' if oracle == 'binance' else '-' + oracle}{'-' + args.tag if args.tag else ''}.npz"
    if not args.report:
        dims = cfg["dims"].split(",")
        pts = points(run, dims, args.top, args.sep, args.top_loss, args.within)
        for item in filter(None, args.extra.split(",")):  # same dims and bounds as this run (checked)
            other, tag = item.split("/")
            ocfg = json.loads((HERE / "results" / other / "config.json").read_text())
            assert ocfg["dims"] == cfg["dims"] and ocfg.get("bounds", "") == cfg.get("bounds", ""), other
            g, c = map(int, tag[1:].split("c"))
            u = next(r["u"] for r in map(json.loads, (HERE / "results" / other / "history.jsonl").read_text().splitlines())
                     if r["gen"] == g and r["c"] == c)
            pts.append((f"{other}:{tag}", list(map(float, u))))
        hist = None
        for item in args.point:
            name, base, sets = item.split(":")
            if base == "live":
                u = live_coords(dims)
            else:
                hist = hist or [json.loads(line) for line in (run / "history.jsonl").read_text().splitlines()]
                g, c = map(int, base[1:].split("c"))
                u = list(next(r["u"] for r in hist if r["gen"] == g and r["c"] == c))
            for kv in filter(None, sets.split(",")):
                d, v = kv.split("=")
                u[dims.index(d)] = PARAMS[d].coord(float(v))
            pts.append((name, list(map(float, u))))
        cands = [candidate(dims, u) for _, u in pts]
        gen_file = run / f"{npz.stem}.json"
        gen_file.write_text(json.dumps({"source": args.source, "candidates": cands, "fees": FEES}))
        ids = all_ids(args.source, args.ids)
        if args.source == "gena" and args.ids == "all":  # the real windows too, reported apart
            ids = sorted(set(ids) | {i - i % 100 for i in ids})
        out = run / "eval" / npz.stem
        got = evaluate(gen_file, out, ids, args, run / "logs")
        days = days_of(args.source)
        A, T, ext = [], [], {k: [] for k in EXT}
        for i in got:
            z = np.load(out / f"{i:04d}.npz")
            m = {k: z[k] for k in z.files}
            A.append(trd_adj(m, days))
            T.append(np.where(m["yb_trd_max_7d"] >= 0, m["yb_trd_max_7d"], np.nan))
            for k in EXT[2:] + EXT[:1]:
                ext[k].append(m[k])
            g = m["yb_external_growth_eth"]
            ext["market"].append(np.where(g > 0, np.expm1(np.log(np.where(g > 0, g, 1.0)) * 365 / days), -1.0))
        np.savez_compressed(npz, ids=np.array(got), trd_adj=np.array(A, np.float32), trd7=np.array(T, np.float32),
                            fees=np.array(FEES), names=np.array([n for n, _ in pts]), source=args.source,
                            describe=np.array([describe(dims, u) for _, u in pts]), u=np.array([u for _, u in pts]),
                            **{k: np.array(v, np.float32) for k, v in ext.items()})
        shutil.rmtree(out, ignore_errors=True)
    text = report(npz, cfg["mask_q"], cfg["mask_rel"], cfg.get("mask_abs", 0.0), cfg.get("mask_stat", "pct"), args.draws,
                  args.objective or cfg.get("objective", "trd_adj"))
    own = (args.objective or cfg.get("objective", "trd_adj")) == cfg.get("objective", "trd_adj")
    (npz.with_suffix(".txt") if own else npz.parent / f"{npz.stem}-{args.objective}.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
