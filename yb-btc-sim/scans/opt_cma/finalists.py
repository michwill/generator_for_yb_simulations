"""Pick a run's point on fresh paths instead of taking its best evaluation (which carries the luck of the search's own
paths): the best point, the final centre of the CMA-ES distribution and the --top best distinct feasible candidates of
the history (at least --min-dist apart in the search coordinates), each at its own base fee as the search ran them,
with live, on paths the search never saw (--ids, F4 seeds of the run's window; a run with a second source also on
--ids2, fresh paths of it). The pick is the candidate the run's own criterion prefers there: with --minimize-tail, the
lowest tail statistic (the mean of the two sources' with --tail-both) among those with the objective at the floor or
above (the mean of the two sources', or each with --floor-each); otherwise the highest objective with the tail within
the cap. With --minimize-tail, candidates whose tail is within --tie-se paired bootstrap standard errors of the lowest
(the same resamples of the fresh paths for every candidate) count as tied, and the highest net yield among them (the
mean APY less the peg expense) is picked (user, 2026-12-17). Off by default (--tie-se 0: the lowest tail): on F4 v15
it moved the pick from g48c4 to g41c9 for +0.07 net, and g41c9 was no better on held-out paths (the user: the mixed
metric's own minimum is still the best pick). Writes
results/<run>/finalists.txt and
chosen.json (the pick's search coordinates: driver.py --at "$(cat chosen.json)").

  SCAN_WINDOW=y2026 SCAN_KLINES=... python scans/opt_cma/finalists.py --run mintail-y2026-g1 --ids 6001-7000 --hosts ...
"""
from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import driver as D  # noqa: E402
from optimize import days_of, evaluate_jobs, floor_apy, summarise  # noqa: E402
from space import (DEFAULT_PARAMS, FEE_KEY, LIVE_FEE, describe, gm60_adj, mask_label, mask_stat, run_candidate, run_live,  # noqa: E402
                   use_bounds, PARAMS)


FRONTIER_NET = (0.02, 0.03, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15)  # --tol-net's frontier: the best value at these net yields


def finalists(run: Path, top: int, min_dist: float, frontier: bool = False) -> tuple[list[str], list[list[float]]]:
    cfg = json.loads((run / "config.json").read_text())
    H = [json.loads(line) for line in (run / "history.jsonl").read_text().splitlines()]
    best = json.loads((run / "best.json").read_text())["best"]
    if "gen" not in best:  # nothing feasible in the whole search: the least infeasible (the walk-forward's hard years)
        best = max(H, key=lambda h: h["value"])
    names, us = [f"best evaluated (g{best['gen']}c{best['c']})"], [best["u"]]
    es = pickle.loads((run / "cma.pkl").read_bytes())["es"]
    names.append("final CMA-ES mean")
    us.append([float(min(1.0, max(0.0, v))) for v in es.mean])
    key = (lambda h: h["q"]) if cfg.get("minimize_tail") and not cfg.get("floor_soft") else (lambda h: -h["value"])
    pool = sorted((h for h in H if h["feasible"]), key=key)
    if len(pool) < top:  # too few feasible: the least infeasible next, by the search's value
        pool += sorted((h for h in H if not h["feasible"]), key=lambda h: -h["value"])
    for h in pool:
        if len(names) >= top + 2:
            break
        if all(np.linalg.norm(np.subtract(h["u"], u)) >= min_dist for u in us):
            names.append(f"g{h['gen']}c{h['c']} (search: tail {h['q']:.1%}, objective {h['raw']:.2%}"
                         f"{'' if h['feasible'] else ', infeasible'})")
            us.append(h["u"])
    if frontier:  # the search's stability-gain frontier: its best value at each level of net yield (user, 2026-12-20)
        F = [h for h in H if h["feasible"] and "net" in h]
        for lvl in FRONTIER_NET:
            c = [h for h in F if h["net"] >= lvl]
            if not c:
                continue
            h = max(c, key=lambda h: h["value"])
            if all(np.linalg.norm(np.subtract(h["u"], u)) > 1e-9 for u in us):
                names.append(f"g{h['gen']}c{h['c']} (frontier: net >= {lvl:.0%}, objective {h['raw']:.2%})")
                us.append(h["u"])
    return names, us


def main() -> None:
    from runner import parse_ids
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--ids", default="6001-7000")
    ap.add_argument("--ids2", default="3001-3500", help="fresh paths of the run's second source, if it has one")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--min-dist", type=float, default=0.1)
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--workers", type=int, default=112)
    ap.add_argument("--stall", type=float, default=900.0)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--min-net", type=float, default=None, help="the pick's own floor on the net yield (default: the "
                    "search's --min-net); the search should ask a little more, so fresh-path noise cannot knock out every "
                    "candidate that sits on its boundary (2026-12-18)")
    ap.add_argument("--tail-cap-rel", type=float, default=None, help="the pick's own tail cap, x live's (default: the "
                    "search's); as with --min-net, the search should ask a little more (2026-12-19)")
    ap.add_argument("--tol-net", type=float, default=0.0, help="with --holder: add the search's stability-gain frontier "
                    "(its best at net yields of 2-15%%) to the finalists and pick the highest net yield among those within "
                    "this much of the best holder outcome (user, 2026-12-20: on real 2020 the R-optimal setting earned 4.3%% "
                    "in H1, the next frontier points 16%%, all on the price on 1 July; 0: the highest outcome)")
    ap.add_argument("--incumbent-run", default="", help="the previous decision's run: its pick joins the finalists and "
                    "stays unless a finalist beats it by more than --incumbent-margin (user, 2026-12-20: the H2 2020 pick, "
                    "kept, made 16.4%% in real H1 2021 while every new fit was stuck on F4's paths)")
    ap.add_argument("--incumbent-margin", type=float, default=0.01)
    ap.add_argument("--tie-se", type=float, default=0.0, help="tails within this many paired bootstrap SE of the lowest "
                    "tie, broken by the highest net yield (0, the default: off, the lowest tail)")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    cfg = json.loads((run / "config.json").read_text())
    if args.tail_cap_rel is not None:  # the pick's cap, not the search's
        cfg["tail_cap_rel"] = args.tail_cap_rel
    use_bounds(cfg.get("bounds", ""))
    if cfg.get("wf"):  # the walk-forward: the window's days for the summaries
        import optimize
        optimize.WF.update(cfg["wf"])
    dims = cfg["dims"].split(",")
    names, us = finalists(run, args.top, args.min_dist, frontier=args.tol_net > 0 and bool(cfg.get("holder")))
    inc_idx = None
    if args.incumbent_run:  # the previous pick in this run's coordinates (only A's range moves between decisions)
        prun = HERE / "results" / args.incumbent_run
        pcfg = json.loads((prun / "config.json").read_text())
        pu = json.loads((prun / "chosen.json").read_text())
        pdims = pcfg["dims"].split(",")
        if pdims != dims:
            raise SystemExit(f"--incumbent-run {args.incumbent_run}: other dims")
        target = run_candidate(pcfg, pu)
        saved = dict(PARAMS)
        try:  # the previous run's bounds over the defaults, not over this run's (a range this run narrows, e.g. capture)
            PARAMS.clear(); PARAMS.update(DEFAULT_PARAMS)
            use_bounds(pcfg.get("bounds", ""))
            vals = [PARAMS[d].value(x) for d, x in zip(dims, pu)]
            PARAMS.clear(); PARAMS.update(saved)
            use_bounds(cfg.get("bounds", ""))
            ui = [min(1.0, max(0.0, PARAMS[d].coord(v))) for d, v in zip(dims, vals)]
        finally:
            PARAMS.clear(); PARAMS.update(saved)
        got = run_candidate(cfg, ui)
        bad = {k: (target[k], got.get(k)) for k in target if not np.isclose(float(target[k]), float(got.get(k, np.nan)), rtol=1e-6, atol=1e-9)}
        if bad:
            raise SystemExit(f"the incumbent does not decode to itself in this run's space: {bad}")
        inc_idx = len(us)
        names.append(f"incumbent ({args.incumbent_run}'s pick)")
        us.append(ui)
    live = {**run_live(cfg), **D.OFF, FEE_KEY: LIVE_FEE}
    cands = [{**live, **run_candidate(cfg, u)} for u in us] + [live]
    work = run / "finalists-work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    sources = [(cfg["source"], args.ids)] + ([(cfg["source2"], args.ids2)] if cfg.get("source2") else [])
    jobs = []
    for s, (source, spec) in enumerate(sources):  # every source in the same pools
        gen = work / f"gen-{s}.json"
        gen.write_text(json.dumps({"source": source, "candidates": cands, "fees": [],
                                   **({"wf": cfg["wf"]} if source == "wf" else {})}))
        jobs.append((gen, work / f"eval-{s}", parse_ids(spec), source))
    gots = evaluate_jobs(jobs, args, work / "logs")
    per = []  # per source: (label, paths, tail, score, gm60, APY, total loss, net), each per candidate
    worst = []  # per source: the capped worst tail (--tail-cap-q), each per candidate
    Ts = []  # per source: the per-path tail inputs, for the bootstrap of the tie-break
    for s, (source, spec) in enumerate(sources):
        got = gots[s]
        A, T, ext = summarise(work / f"eval-{s}", got, len(cands), 1, days_of(source))
        tm = ext["yb_trd_max"][:, :, 0].astype(float)
        worst.append(mask_stat(T, cfg["tail_cap_q"], "cvar")[:, 0] if cfg.get("tail_cap_q") else None)
        Ts.append(T)
        if s == 0:  # each candidate's share of paths ending detached (the objective's terminal term)
            t90_ = ext["yb_trd_tail90_avg"][:, :, 0].astype(float)
            tail_trd = float(cfg["floor_adapt"].split(":")[0]) if cfg.get("floor_adapt") else 0.05
            Dend = np.array([np.mean(t90_[:, c][np.isfinite(t90_[:, c]) & (t90_[:, c] >= 0)] >= tail_trd)
                             if np.isfinite(t90_[:, c]).any() else 1.0 for c in range(len(cands))])
        if s == 0:
            ext0 = ext
        if s == 0:  # per path, for the pick's stability afterwards (results/floor_stability.py)
            np.savez_compressed(run / "finalists-paths.npz", ids=np.array(got), T=T[:, :, 0].astype(np.float32),
                                G=gm60_adj(ext["yb_apy_gm60"][:, :, 0], ext["yb_pressure_frac_avg"][:, :, 0]).astype(np.float32),
                                apy=ext["yb_apy"][:, :, 0].astype(np.float32), trd_max=ext["yb_trd_max"][:, :, 0].astype(np.float32),
                                pressure=ext["yb_pressure_frac_avg"][:, :, 0].astype(np.float32),
                                gm60=ext["yb_apy_gm60"][:, :, 0].astype(np.float32),
                                tail90=ext["yb_trd_tail90_avg"][:, :, 0].astype(np.float32),
                                tail90min=ext["yb_trd_tail90_min"][:, :, 0].astype(np.float32),
                                trd_log_avg=ext["yb_trd_log_avg"][:, :, 0].astype(np.float32),
                                gap90=ext["yb_lag_tail90_min"][:, :, 0].astype(np.float32),
                                names=np.array(names + ["live (30 bp)"]))
        pr = np.where(ext["yb_pressure_frac_avg"][:, :, 0] >= 0, ext["yb_pressure_frac_avg"][:, :, 0], np.nan)
        net = np.expm1(np.log1p(np.nanmean(ext["yb_apy"][:, :, 0], axis=0)) - 0.2 * np.nanmean(pr, axis=0))
        apf = floor_apy(ext, days_of(source))[:, :, 0] if cfg.get("floor_reserve") else ext["yb_apy"][:, :, 0].astype(float)
        net_f = np.expm1(np.log1p(np.nanmean(apf, axis=0)) - 0.2 * np.nanmean(pr, axis=0))  # the net floor's
        per.append((f"{source} {spec}", len(got), mask_stat(T, cfg["mask_q"], cfg.get("mask_stat", "pct"))[:, 0],
                    np.nanmedian(gm60_adj(ext["yb_apy_gm60"][:, :, 0], ext["yb_pressure_frac_avg"][:, :, 0]), axis=0),
                    np.nanmedian(ext["yb_apy_gm60"][:, :, 0], axis=0), np.nanmean(ext["yb_apy"][:, :, 0], axis=0),
                    np.array([np.mean(tm[:, c][tm[:, c] >= 0] >= 1.0) for c in range(len(cands))]), net, net_f))
    Q = np.mean([p[2] for p in per], axis=0) if cfg.get("tail_both") else per[0][2]
    V = np.mean([p[3] for p in per], axis=0)
    Vmin = np.min([p[3] for p in per], axis=0) if cfg.get("floor_each") else V
    floor = json.loads((run / "best.json").read_text()).get("floor", cfg.get("floor", 0.0))  # adaptive: where the search ended
    n = len(us)
    tied: list[int] = []  # the tie-break's tied candidates (--tie-se), marked ~
    if cfg.get("holder"):  # the holder outcome (optimize.py --holder): the highest, net yield and tail cap hard
        from optimize import holder_paths, lower_mean
        HW = tuple(map(float, cfg["holder"].split(":")))
        _, Rp, RP = holder_paths(ext0, HW)
        HO = np.array([lower_mean(Rp[:, c], HW[3]) for c in range(n + 1)])
        ok = [c for c in range(n) if np.isfinite(HO[c])]
        min_net = args.min_net if args.min_net is not None else cfg.get("min_net")
        if min_net is not None:
            NETmin = np.min([p[8] for p in per], axis=0)
            ok = [c for c in ok if NETmin[c] >= min_net]
        if cfg.get("tail_cap_q"):
            rel = cfg.get("tail_cap_rel", 1.0)
            ok = [c for c in ok if all(wc[c] <= rel * wc[-1] for wc in worst)]
        pick = max(ok, key=lambda c: HO[c]) if ok else int(np.nanargmax(np.where(np.isfinite(HO[:n]), HO[:n], -np.inf)))
        if cfg.get("holder_soft"):  # the limits as penalties (optimize.py --holder-soft): every finalist ranks
            kn, kc = map(float, cfg["holder_soft"].split(":"))
            NETmin = np.min([p[8] for p in per], axis=0)
            cut = np.maximum(0.0, (min_net if min_net is not None else -np.inf) - NETmin)
            rel = cfg.get("tail_cap_rel", 1.0)
            over = (np.max([np.maximum(0.0, wc - rel * wc[-1]) for wc in worst], axis=0) if cfg.get("tail_cap_q")
                    else np.zeros(n + 1))
            SV = np.where(cut > 0, -np.inf, HO - kc * over) if np.isinf(kn) else HO - kn * cut - kc * over
            if np.isfinite(SV[:n]).any():
                pick = int(np.nanargmax(np.where(np.isfinite(SV[:n]), SV[:n], -np.inf)))
        else:
            SV = np.where([c in ok for c in range(n + 1)], HO, -np.inf)
        best_c = pick
        NETm = np.min([p[7] for p in per], axis=0)
        if args.tol_net > 0 and np.isfinite(SV[pick]):  # the highest net yield within the band of the best value
            band = [c for c in range(n) if np.isfinite(SV[c]) and SV[c] >= SV[best_c] - args.tol_net]
            pick = max(band, key=lambda c: NETm[c])
            tied = [c for c in band if c != pick]
        if inc_idx is not None and np.isfinite(SV[inc_idx]):  # the incumbent stays unless clearly beaten
            floor_ = max(SV[best_c] - args.tol_net, SV[inc_idx] + args.incumbent_margin)
            band = [c for c in range(n) if c != inc_idx and np.isfinite(SV[c]) and SV[c] >= floor_]
            pick = max(band, key=lambda c: NETm[c]) if band else inc_idx
            tied = [c for c in band if c != pick]
        rule = ((f"the incumbent ({args.incumbent_run}'s pick) unless a finalist beats it by more than "
                 f"{args.incumbent_margin:.1%}; " if inc_idx is not None else "")
                + (f"the highest net yield within {args.tol_net:.1%} of the best holder outcome (finalists: the search's best "
                   f"and its stability-gain frontier); " if args.tol_net > 0 else "")
                + f"the holder outcome: the mean of the worst {HW[3]:.0%} of paths of net - {HW[0]:g} x mean TRD - "
                f"{HW[1]:g} x worst week - {HW[2]:g} x the last 90 days' lowest daily TRD"
                + (f" - {HW[4]:g} x (exp(tail gap / {HW[5]:g}) - 1)" if len(HW) > 4 and HW[4] > 0 else "")
                + (f" (linear beyond a gap of {HW[6]:g})" if len(HW) > 6 and HW[6] > 0 else "")
                + ((f"; the net floor hard, the tail cap soft: - {cfg['holder_soft'].split(':')[1]} x its overshoot"
                    if cfg["holder_soft"].split(":")[0] == "inf" else
                    f"; the limits soft: - {cfg['holder_soft'].split(':')[0]} x the net shortfall - "
                    f"{cfg['holder_soft'].split(':')[1]} x the tail cap's overshoot") if cfg.get("holder_soft") else "")
                + (f", net yield at least {min_net:.2%}" if min_net is not None else "")
                + (f", {mask_label(cfg['tail_cap_q'], 'cvar')} at most {cfg.get('tail_cap_rel', 1.0):g} x live's"
                   if cfg.get("tail_cap_q") else "")
                + "; " + ", ".join(f"{(names + ['live (30 bp)'])[c].split(' (')[0]} {HO[c]:+.2%} (mean TRD "
                                   f"{np.mean(RP['mean_trd'][:, c]):.1%}, worst wk {np.mean(RP['worst_week'][:, c]):.0%}, "
                                   f"stuck {np.mean(RP['stuck'][:, c] >= 0.05):.0%}"
                                   + (f", tail gap {np.mean(RP['gap'][:, c]):.1%}" if "gap" in RP else "") + ")"
                                   for c in range(n + 1)))
    elif cfg.get("minimize_tail") and cfg.get("floor_soft"):  # the smooth floor: the tail x the multiplier, the cap hard
        w, a = cfg["floor_soft"], cfg.get("floor_a", 0.1)
        mult = 1.0 + a * np.logaddexp(0.0, (floor - Vmin) / w)
        lo = floor - cfg.get("floor_soft_cut", 3.0) * w  # below it a candidate is out, as with the hard floor
        ok = [c for c in range(n) if np.isfinite(Q[c]) and np.isfinite(Vmin[c]) and Vmin[c] >= lo]
        min_net = args.min_net if args.min_net is not None else cfg.get("min_net")
        if min_net is not None:  # the net yield (mean APY less the peg expense) at least min_net
            NETmin = np.min([p[8] for p in per], axis=0)
            ok = [c for c in ok if NETmin[c] >= min_net]
        if cfg.get("tail_cap_q"):
            rel = cfg.get("tail_cap_rel", 1.0)
            ok = [c for c in ok if all(wc[c] <= rel * wc[-1] for wc in worst)]
        term = 1.0 + cfg.get("terminal_k", 0.0) * Dend  # the price of ending detached (--terminal-k)
        pick = min(ok, key=lambda c: Q[c] * mult[c] * term[c]) if ok else int(np.argmax(Vmin[:n]))
        rule = (f"the lowest tail x (1 + {a:g} softplus(({floor:.2%} - score) / {w:.2%})) (smooth floor), score at "
                f"least {lo:.2%}" + (f", net yield at least {min_net:.2%}" if min_net is not None else "")
                + (f", {mask_label(cfg['tail_cap_q'], 'cvar')} at most {cfg.get('tail_cap_rel', 1.0):g} x live's"
                   if cfg.get("tail_cap_q") else ""))
        if cfg.get("terminal_k"):
            rule += f"; x (1 + {cfg['terminal_k']:g} x the share ending detached)"
        rule += "; soft objective " + ", ".join(f"{names[c].split(' (')[0]} {Q[c] * mult[c] * term[c]:.2%} "
                                                f"(ends detached {Dend[c]:.0%})" for c in ok)
    elif cfg.get("minimize_tail"):
        ok = [c for c in range(n) if Vmin[c] >= floor]
        if cfg.get("tail_cap_q"):  # and each source's worst tail within the cap of live's on the same paths
            rel = cfg.get("tail_cap_rel", 1.0)
            ok = [c for c in ok if all(w[c] <= rel * w[-1] for w in worst)]
        pick = min(ok, key=lambda c: Q[c]) if ok else int(np.argmax(Vmin[:n]))
        rule = (f"the lowest tail{' (the mean over the sources)' if cfg.get('tail_both') and len(per) > 1 else ''} "
                f"with the objective at least {floor:.2%}{' on each source' if cfg.get('floor_each') else ''}"
                + (f" and {mask_label(cfg['tail_cap_q'], 'cvar')} at most {cfg.get('tail_cap_rel', 1.0):g} x live's"
                   if cfg.get("tail_cap_q") else ""))
        if ok and args.tie_se > 0 and len(ok) > 1:  # ties within the path noise, broken by the net yield
            rng = np.random.default_rng(0)
            srcs = range(len(per)) if cfg.get("tail_both") else [0]
            boot = []
            for _ in range(300):
                qs = []
                for s in srcs:
                    k = rng.integers(0, Ts[s].shape[0], Ts[s].shape[0])
                    qs.append(mask_stat(Ts[s][k], cfg["mask_q"], cfg.get("mask_stat", "pct"))[:, 0])
                boot.append(np.mean(qs, axis=0))
            boot = np.array(boot)
            NET = np.mean([p[7] for p in per], axis=0)
            lowest = pick
            tied = [c for c in ok if Q[c] - Q[lowest] <= args.tie_se * (boot[:, c] - boot[:, lowest]).std()]
            pick = max(tied, key=lambda c: NET[c])
            rule += (f"; the candidates within {args.tie_se:g} paired bootstrap SE of it ({len(tied)}, marked ~) tie, and "
                     f"the highest net yield among them is picked")
    else:
        cap = cfg["mask_rel"] * Q[-1]
        ok = [c for c in range(n) if Q[c] <= cap]
        pick = max(ok, key=lambda c: V[c]) if ok else int(np.argmin(Q[:n]))
        rule = f"the highest objective with the tail within {cap:.1%}"
    lines = [f"{args.run}: finalists on fresh paths ({', '.join(f'{p[0]}: {p[1]} paths' for p in per)}), each at its "
             f"own fee; tail: {mask_label(cfg['mask_q'], cfg.get('mask_stat', 'pct'))}; the pick: {rule}", "",
             f"{'':3s}{'candidate':62s} " + " | ".join(f"{'tail':>6s} {'score':>6s} {'gm60':>6s} {'APY':>6s} {'loss%':>6s} "
                                                       f"{'net':>6s}" for _ in per)]
    if len(per) > 1:
        lines.insert(2, f"{'':66s}" + " | ".join(f"{p[0]:^34s}" for p in per))
    for c, name in enumerate(names + ["live (30 bp)"]):
        mark = "-> " if c == pick else (" ~ " if c in tied else "   ")
        lines.append(f"{mark}{name:62s} " + " | ".join(f"{p[2][c]:6.1%} {p[3][c]:6.2%} {p[4][c]:6.2%} {p[5][c]:6.2%} "
                                                       f"{p[6][c]:6.2%} {p[7][c]:6.2%}" for p in per)
                     + (" | worst " + " / ".join(f"{w[c]:.1%}" for w in worst) if cfg.get("tail_cap_q") else "")
                     + (" | floor net " + " / ".join(f"{p[8][c]:.2%}" for p in per) if cfg.get("floor_reserve") else ""))
        if c < n:
            lines.append(f"{'':6s}{describe(dims, us[c])}")
    (run / "finalists.txt").write_text("\n".join(lines) + "\n")
    (run / "chosen.json").write_text(json.dumps(us[pick]))
    shutil.rmtree(work, ignore_errors=True)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
