"""Yield-first objectives on selected half-years (user, 2026-12-21: the holder outcome R bought zero TRD with zero yield;
"optimise gm60 less expenses or just the net, TRD a soft limit ... do some optimisations in selected years to see which
metrics are possible").

For each half-year and objective: the walk-forward chain's own search (its paths, start states, dimensions, A range and
start point; wf<WF_TAG>-fit-<half>/wf.json: WF_TAG picks the chain, as for walkforward.py), scored by optimize.py --yield-obj instead of R and without R's tail cap; then the
search's best distinct settings on the pick paths (with the chain's R pick and live), the objective's choice; then that
choice on the real half-year from the chain's real state. Objectives (optimize.yield_values):

  gcap   gm60 less the peg expense (mean over paths), less 1 x the worst-35% weekly TRD above 5%
  ncap   the net yield (mean over paths), the same soft cap
  gwk    per path gm60 less the peg expense - 0.1 x the worst week's TRD, the mean over paths; re-attachment required:
         at most 10% of paths without a day of mean TRD <= 0.25% (~a 5% gap) in the last 90 days, 1 point per 1% beyond
  gmean  the same with 0.3 x the window's mean TRD instead of the worst week
  gexit  (G) the worst-35% mean over paths of the exit value: net yield x (1 - TRD at the window's end), what a holder
         withdrawing at the end gets (user, 2026-12-22, after re-scoring the pick tables)
  nmean  the net yield less 0.3 x the window's mean TRD, the same re-attachment requirement (user, 2026-12-21: crashes
         like COVID's and Terra's may not be trackable, nor should they be: the average TRD, not the worst)

  .venv/bin/python scans/opt_cma/walkforward/yield_exp.py --hosts blade-a3,... [--labs 2021-01,...] [--objs gcap,...]
Outputs: results/yx-<obj>-<half> (the search), results/walkforward/yield-exp/<obj>-<half>/ (pick and real) and
results/walkforward/yield-exp/summary.txt.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OPT = HERE.parent
sys.path[:0] = [str(OPT), str(HERE), str(OPT.parent / "lib")]
import walkforward as W  # noqa: E402

OBJS = {"gcap": "gm60_adj:none:0:0.0025:0:0:0.05:1", "ncap": "net:none:0:0.0025:0:0:0.05:1",
        "gwk": "gm60_adj:week:0.1:0.0025:0.1:1:0:0", "gmean": "gm60_adj:mean:0.3:0.0025:0.1:1:0:0",
        "nmean": "net:mean:0.3:0.0025:0.1:1:0:0",
        "gexit": "exit:none:0:0.0025:0:0:0:0:0.35",
        "gmexit": "gmexit:none:0:0.0025:0:0:0:0:0.35",  # K (user, 2026-12-24): geometric mean of gm60_adj and G's exit
        # the penalty over the paths less severe (user, 2026-12-24): K over all paths, G over the worst 70%, and M (the
        # plain mean of net and gm60_adj over all paths, less the end TRD above 3%)
        "kall": "gmexit:none:0:0.0025:0:0:0:0:1", "g70": "exit:none:0:0.0025:0:0:0:0:0.7",
        "mixend": "mix:end:1:0.0025:0:0:0:0:0",
        # 2026-12-25, on the hardest half-years from -g3's states: the saturating per-path re-attach penalty, the
        # stranding-probability constraint and the user's multiplicative metric (optimize.yield_values t90s/pcon/umul)
        "mixt90s": "mix:t90s:1.5:0.10:0.75:0:0:0:0", "mixpcon": "mix:pcon:3:0.10:0:0:0:0:0",
        "mixumul": "mix:umul:0:0.03:0.02:0:0:0:0",
        # user, 2026-12-25: max mean gm60_adj, the 16.7th percentile of net APY >= 1% and the 83.3rd percentile of T90
        # <= 5%, 3 points per point of violation (optimize.yield_values qcon)
        "gq": "gm60_adj:qcon:3:0.05:0.01:0:0:0:0",
        # the same with the T90 bar at 3% (user, 2026-12-25, after H2 2023's gq pick was left 24% behind the rally)
        "gq3": "gm60_adj:qcon:3:0.03:0.01:0:0:0:0",
        # lower bars (user, 2026-12-26, after the gq3 chain stranded in H2 2023: "run that year with lower T90")
        "gq2": "gm60_adj:qcon:3:0.02:0.01:0:0:0:0", "gq1": "gm60_adj:qcon:3:0.01:0.01:0:0:0:0",
        # G90 in place of T90 (user, 2026-12-26): the scale within 5% of the price on at least one day of months 6-9 on
        # all but a sixth of the paths (needs the gap-min evaluator)
        "gg5": "gm60_adj:qcong:3:0.05:0.01:0:0:0:0",
        "pg5p": "gm60_adj:pcongp:3:0.05:0.01:0:0.40:2:0.005", "pg3p": "gm60_adj:pcongp:3:0.03:0.01:0:0.40:2:0.005"}
EXP = W.OUT / "yield-exp"
COND: dict = {}  # the experiment's conditions, put into every wf spec (main: --reserve-zero, --harvest, --evaluator)


def spec(wf: dict) -> dict:
    """A wf spec under the experiment's conditions (user, 2026-12-22, to choose the objective: every start without a
    spendable reserve, wf_paths.carry; the on-chain RPF controller on every candidate, evaluate.with_harvest)."""
    return {**wf, **COND}


def log(msg: str) -> None:
    EXP.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now(timezone.utc):%H:%M} {msg}"
    print(line, flush=True)
    with open(EXP / "driver.log", "a") as fh:
        fh.write(line + "\n")


def search(lab: str, obj: str, a) -> str:
    """The chain's search at `lab` with the objective `obj` (optimize.py --yield-obj), R's tail cap dropped."""
    run = f"{a.prefix}-{obj}-{lab}"
    rd = W.RES / run
    if (rd / "best.json").exists() and "done:" in (rd / "driver.log").read_text(errors="ignore"):
        return run
    rd.mkdir(parents=True, exist_ok=True)
    D = W.decisions("2020-01", "2026-07")
    k = [l_ for l_, _ in D].index(lab)
    t = D[k][1]
    a_prev = float(W.candidate(f"wf{W.TAG}-fit-{D[k - 1][0]}")[0]["pool.A"]) if k > 0 else None
    wf = spec(json.loads((W.RES / f"wf{W.TAG}-fit-{lab}" / "wf.json").read_text()))
    (rd / "wf.json").write_text(json.dumps(wf, indent=1))
    sa = W.search_args(a.gens, a_prev)
    for flag in ("--tail-cap-q", "--tail-cap-rel"):  # R's cap relative to live: the objectives carry their own
        i = sa.index(flag)
        del sa[i:i + 2]
    y = datetime.fromtimestamp(t, timezone.utc).year
    env = {"SCAN_END": "1205", "SCAN_ORACLE": "binance", "SCAN_WINDOW": f"y{y}", "SCAN_F4": W.F4_YEAR}
    log(f"{run}: search ({OBJS[obj]})")
    W.py("optimize.py", ["--run", run, "--source", "wf", "--wf", str(rd / "wf.json"), "--cache-inputs", "wf",
                         "--ids", a.search_ids, *sa, "--yield-obj", OBJS[obj],
                         "--hosts", a.hosts, "--procs", str(a.procs), "--workers", str(a.workers), "--stall", "300"],
         env, rd / "driver.log")
    return run


def distinct_best(rd: Path, n: int, min_dist: float = 0.1) -> list[tuple[str, list[float], float]]:
    """The run's n best settings (history.jsonl, by the search's value), each at least min_dist (max norm, in the
    search coordinates) from the ones before it."""
    rows = [json.loads(l_) for l_ in open(rd / "history.jsonl")]
    rows = [r for r in rows if r.get("feasible", True) and np.isfinite(r["value"])]
    rows.sort(key=lambda r: -r["value"])
    out: list[tuple[str, list[float], float]] = []
    for r in rows:
        u = np.array(r["u"])
        if all(np.max(np.abs(u - np.array(o[1]))) >= min_dist for o in out):
            out.append((f"g{r['gen']}c{r['c']}", r["u"], float(r["value"])))
        if len(out) >= n:
            break
    return out


def metrics(ext: dict, T: np.ndarray, spec: tuple, holder: tuple, c: int) -> dict:
    """One candidate's numbers on the pick paths."""
    import optimize as O
    col = lambda key: ext[key][:, c, 0].astype(float)  # noqa: E731
    nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)  # noqa: E731
    g = col("yb_apy_gm60")
    gv = np.where(g >= 0, g, np.nan)
    tq = np.sort(T[:, c, 0][np.isfinite(T[:, c, 0])])
    _, Rp, _ = O.holder_paths({k_: v[:, c:c + 1] for k_, v in ext.items()}, holder)
    pr = nz(col("yb_pressure_frac_avg"))
    ap = col("yb_apy")
    return {"objective": float(O.yield_values({k_: v[:, c:c + 1] for k_, v in ext.items()}, T[:, c:c + 1], spec)[0]),
            "apy": float(np.nanmean(ap)), "net": float(np.nanmean(np.expm1(np.log1p(np.maximum(ap, -0.999999)) - 0.2 * pr))),
            "gm60_mean": float(np.nanmean(np.where(g >= 0, g, 0.0))), "gm60_med": float(np.nanmedian(gv)) if np.isfinite(gv).any() else 0.0,
            "loss60": float(np.nanmean(nz(col("yb_apy_gm60_floor_share")))) if "yb_apy_gm60_floor_share" in ext else float("nan"),
            "wk_tail": float(tq[-max(1, int(0.35 * len(tq))):].mean()) if len(tq) else float("nan"),
            "wk_mean": float(np.mean(nz(col("yb_trd_max_7d")))),
            "trd_mean": float(np.mean(-np.expm1(np.minimum(col("yb_trd_log_avg"), 0.0)))),
            "no_reattach": float(np.mean(nz(col("yb_trd_tail90_min")) > spec[3])),
            "wiped": float(np.mean(ext["wiped"][:, c, 0])) if "wiped" in ext else 0.0,
            "harvest": float(np.nanmean(np.where(col("pool_harvest_share") >= 0, col("pool_harvest_share"), np.nan)))
            if "pool_harvest_share" in ext and np.any(col("pool_harvest_share") >= 0) else float("nan"),
            "R": float(O.lower_mean(Rp[:, 0], holder[3])), **stop_life(ext, c, pr)}


def stop_life(ext: dict, c: int, pr: np.ndarray) -> dict:
    """The settings' own life on the pick paths (harness-yb-stop-growth.patch; empty without it): the mean days to the
    next re-decision, the share of paths where a trigger ends it, and the yield over it pooled as optimize's base stop
    (365 x sum(growth - 1 - peg) / sum(days))."""
    if "yb_stop_day" not in ext:
        return {}
    d, g, k = (ext[key][:, c, 0].astype(float) for key in ("yb_stop_day", "yb_stop_growth", "yb_stop_kind"))
    ok = np.isfinite(d) & (d > 0) & np.isfinite(g) & (g > 0)
    if not ok.any():
        return {}
    r = g - 1.0 - 0.2 * pr * d / 365.0
    return {"life_days": float(np.mean(d[ok])), "life_trig": float(np.mean(k[ok] == 1)),
            "life_apy": float(365.0 * np.sum(r[ok]) / np.sum(d[ok]))}


def pick(lab: str, obj: str, run: str, a) -> dict:
    """The search's best distinct settings, the chain's R pick and live on the pick paths; the objective's choice."""
    import driver as D
    import optimize as O
    from runner import parse_ids
    from space import FEE_KEY, LIVE_FEE, run_candidate, run_live
    rd = W.RES / run
    out_d = EXP / f"{obj}-{lab}"
    if (out_d / "pick.json").exists():
        return json.loads((out_d / "pick.json").read_text())
    out_d.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((rd / "config.json").read_text())
    spec, holder = O.parse_yield(cfg["yield_obj"]), tuple(map(float, cfg["holder"].split(":")))
    best = distinct_best(rd, a.top)
    # as finalists.py builds its candidates (the chain's R pick the same way, from its own run)
    live = {**run_live(cfg), **D.OFF, FEE_KEY: LIVE_FEE}
    rcfg = json.loads((W.RES / f"wf{W.TAG}-fit-{lab}" / "config.json").read_text())
    ru = json.loads((W.RES / f"wf{W.TAG}-fit-{lab}" / "chosen.json").read_text())
    names = [f"{n} (search {v:+.2%})" for n, _, v in best] + ["R's pick (the chain)", "live"]
    cands = [{**live, **run_candidate(cfg, u)} for _, u, _ in best] + [{**live, **run_candidate(rcfg, ru)}, live]
    gen = out_d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": cfg["wf"]}))
    O.WF.update(cfg["wf"])
    got = O.evaluate_jobs([(gen, out_d / "eval", parse_ids(a.val_ids), "wf")],
                          Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=300.0, local=False,
                                    run=f"yx-pick-{obj}-{lab}"), out_d / "logs")[0]
    A, T, ext = O.summarise(out_d / "eval", got, len(cands), 1, O.days_of("wf"), keys=("pool_harvest_share",))
    M = [metrics(ext, T, spec, holder, c) for c in range(len(cands))]
    ch = int(np.argmax([m["objective"] for m in M[:len(best)]]))
    L = [f"{run}: {OBJS[obj]} on {len(got)} pick paths ({a.val_ids})",
         f"{'setting':34s} {'objective':>9s} {'APY':>7s} {'net':>7s} {'gm60 mean':>9s} {'gm60 med':>8s} {'60d<=0':>7s} "
         f"{'wk tail35':>9s} {'wk mean':>7s} {'TRD mean':>8s} {'no reatt':>8s} {'wiped':>6s} {'R':>8s} {'100%RPF':>7s} | fee  capture"]
    for c, (n, m) in enumerate(zip(names, M)):
        L.append(f"{'-> ' if c == ch else '   '}{n[:31]:31s} {m['objective']*100:8.2f}% {m['apy']*100:6.2f}% {m['net']*100:6.2f}% "
                 f"{m['gm60_mean']*100:8.2f}% {m['gm60_med']*100:7.2f}% {m['loss60']*100:6.1f}% {m['wk_tail']*100:8.2f}% "
                 f"{m['wk_mean']*100:6.2f}% {m['trd_mean']*100:7.2f}% {m['no_reattach']*100:7.1f}% {m['wiped']*100:5.1f}% "
                 f"{m['R']*100:7.2f}% {m['harvest']*100:6.1f}% | {cands[c]['policy_params.0']*1e4:.0f} bp {cands[c]['policy_params.1']:.2f}")
    (out_d / "pick.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L), flush=True)
    (rd / "chosen.json").write_text(json.dumps(best[ch][1]))  # for walkforward.candidate, as the chain's real runs build it
    res = {"name": names[ch], "u": best[ch][1], "forecast": M[ch], "r_pick": M[len(best)], "live": M[len(best) + 1]}
    (out_d / "pick.json").write_text(json.dumps(res, indent=1))
    return res


def real(lab: str, obj: str, cand: dict, a) -> list[dict]:
    """The choice, the chain's R pick and live on the real half-year from the chain's real state at `lab` (the pool as
    R's picks left it), under the experiment's conditions."""
    D = W.decisions("2020-01", "2026-07")
    k = [l_ for l_, _ in D].index(lab)
    t, t_end = D[k][1], min(D[k + 1][1] if k + 1 < len(D) else W.TAPE_END, W.TAPE_END)
    import driver as D_
    wf = {"T0": t, "H": (t_end - t) // 3600, "a_ramp_s": W.A_RAMP_S}
    if k > 0:
        wf.update({"state_file": str(W.OUT / f"wf-real-{D[k - 1][0]}" / "dumps" / f"0000-{t + 60}.json"), **W.CASH})
    r_cand, live = W.candidate(f"wf{W.TAG}-fit-{lab}")
    cands = D_.same_keys([cand, r_cand, live])
    out = W.evaluate(f"{EXP.name}/{obj}-{lab}/real", cands, spec(wf), [0],
                     Namespace(hosts=a.real_host, procs=1, workers=24, local=False))
    return [real_numbers(out / "0000.npz", c) for c in range(3)]


def real_numbers(f: Path, c: int = 0) -> dict:
    z = np.load(f)
    g = lambda key: float(np.ravel(z[key])[c]) if key in z.files else float("nan")  # noqa: E731
    return {"harvest": g("pool_harvest_share"), "reserve0": g("pool_reserve_start"), "apy": g("yb_apy"), "worst_week": g("yb_trd_max_7d"), "trd_max": g("yb_trd_max"), "trd_end": g("yb_trd_final"),
            "trd_mean": -float(np.expm1(min(g("yb_trd_log_avg"), 0.0))), "gm60": g("yb_apy_gm60"),
            "loss60": g("yb_apy_gm60_floor_share"), "worst60": g("yb_apy_gm60_worst")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hosts", required=True)
    ap.add_argument("--procs", type=int, default=48)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--real-host", default="blade-a4")
    ap.add_argument("--labs", default="2021-01,2021-07,2022-01,2023-01")
    ap.add_argument("--objs", default="gcap,gmean,nmean,ncap")  # 2026-12-21: the average TRD (21:00 UTC), gcap on every half-year (21:50)
    ap.add_argument("--gens", type=int, default=80)
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--search-ids", default="1-2000")
    ap.add_argument("--val-ids", default="6001-10000")
    ap.add_argument("--prefix", default="yx")
    ap.add_argument("--reserve-zero", action="store_true", help="every start without a spendable reserve")
    ap.add_argument("--harvest", default="", help="harvest_gap:restore_gap:period_s, the on-chain RPF controller on every "
                    "candidate (e.g. 0.004:0.002:600, the YB WETH pool's)")
    ap.add_argument("--evaluator", default="", help="an evaluator built with the RPF controller patch (needed with --harvest)")
    a = ap.parse_args()
    global EXP
    EXP = W.OUT / ("yield-exp" if a.prefix == "yx" else f"yield-exp-{a.prefix}")  # a test run's own outputs
    if a.reserve_zero:
        COND["reserve_zero"] = True
    if a.harvest:
        if not a.evaluator:
            raise SystemExit("--harvest needs --evaluator (built with patches/*rpf-harvest.patch)")
        COND["harvest"] = [float(x) for x in a.harvest.split(":")]
    if a.evaluator:
        COND["evaluator"] = a.evaluator
    log(f"conditions: {COND or 'none'}")
    for lab in a.labs.split(","):
        for obj in a.objs.split(","):
            done_ = (EXP / "summary.txt").read_text().splitlines() if (EXP / "summary.txt").exists() else []
            if any(l_.startswith(f"{lab} {obj:6s} |") for l_ in done_):  # finished before a restart
                continue
            run = search(lab, obj, a)
            log(f"{run}: pick on {a.val_ids}")
            p = pick(lab, obj, run, a)
            log(f"{run}: the real half-year with {p['name']}")
            cand, _ = W.candidate(run)
            r, rr, rl = real(lab, obj, cand, a)
            f = p["forecast"]
            line = (f"{lab} {obj:6s} | forecast: APY {f['apy']:6.2%} net {f['net']:6.2%} gm60 mean {f['gm60_mean']:5.2%} "
                    f"60d<=0 {f['loss60']:5.1%} wk tail {f['wk_tail']:5.1%} no-reattach {f['no_reattach']:5.1%} | "
                    f"wiped {f['wiped']:4.1%} | real: APY {r['apy']:6.2%} worst wk {r['worst_week']:5.1%} peak TRD {r['trd_max']:5.1%} "
                    f"TRD end {r['trd_end']:6.2%} gm60 {r['gm60']:6.2%} 60d<=0 {r['loss60']:5.1%} worst 60d {r['worst60']:6.1%} "
                    f"at 100% RPF {r['harvest']:5.1%} | R pick real APY {rr['apy']:6.2%} wk {rr['worst_week']:5.1%} 60d<=0 {rr['loss60']:5.1%}"
                    f" | live real APY {rl['apy']:6.2%} wk {rl['worst_week']:5.1%} | fee {cand['policy_params.0']*1e4:.0f} bp "
                    f"capture {cand['policy_params.1']:.2f}")
            with open(EXP / "summary.txt", "a") as fh:
                fh.write(line + "\n")
            log(line)
    log("yield experiment done")


if __name__ == "__main__":
    main()
