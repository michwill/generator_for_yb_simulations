"""Why do the attached decisions keep A high? (user, 2026-12-30: "a fair share of re-attach picks are probably also
runaway rallies, so it's kinda surprising that it keeps high A over low A, which is easier to keep"). A finished
decision's pick with A alone replaced, and the search's own best settings in A bands (history.jsonl), re-run from the
same states on the same continuation paths (the stop-growth evaluator, the decision's mode and side), each scored by
the decision's objective, its stop version and the terms behind them.

  python walkforward/rerank_a.py <chain results dir> <run> <mode 1|2> <side> <ids> <hosts> <A,A,...> [<evaluator>
    <donation:rpf:hold_up>]
(run from scans/opt_cma; output in results/rerank-a/<run>). With the last two (an evaluator built with
harness-yb-pain.patch): max pain - every detachment on a path followed by the catch-up at those settings (A kept)
until back on the price, then the settings again; output in results/rerank-pain/<run>."""
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE.parent.parent / "lib")]
import driver as D_  # noqa: E402
import optimize as O  # noqa: E402
import yield_exp as Y  # noqa: E402
from runner import parse_ids  # noqa: E402
from space import FEE_KEY, LIVE_FEE, run_candidate, run_live, use_bounds  # noqa: E402

EV = str(Path.home() / "generator_for_yb_simulations/yb-btc-sim/build-stop/curve-fx-arb-harness/build/report-lean-stop/arb_evaluator_f64")
RES, run, mode, side, ids, hosts = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6]
As = [float(x) for x in sys.argv[7].split(",")]
PAIN = [float(x) for x in sys.argv[9].split(":")] if len(sys.argv) > 9 else None
if PAIN:
    EV = sys.argv[8]
out = HERE.parent / "results" / ("rerank-pain" if PAIN else "rerank-a") / run
out.mkdir(parents=True, exist_ok=True)
rd = RES / run
cfg = json.loads((rd / "config.json").read_text())
use_bounds(cfg.get("bounds", ""))
spec_old = O.parse_yield(cfg["yield_obj"])
spec_new = O.parse_yield("stop:" + cfg["yield_obj"].split(":", 1)[1])
holder = tuple(map(float, cfg["holder"].split(":")))
live = {**run_live(cfg), **D_.OFF, FEE_KEY: LIVE_FEE}
pick = {**live, **run_candidate(cfg, json.loads((rd / "chosen.json").read_text()))}
names, cands = [f"chain's pick (A {pick['pool.A'] / 1e3:.0f}k)"], [pick]
for a in As:
    names.append(f"pick at A {a / 1e3:.0f}k")
    cands.append({**pick, "pool.A": a})
rows = [json.loads(l_) for l_ in open(rd / "history.jsonl")]
rows = [r for r in rows if r.get("feasible", True) and np.isfinite(r["value"])]
for lo, hi in ((0, 40000), (40000, 70000)):
    band = [(r, run_candidate(cfg, r["u"])) for r in rows]
    band = [(r, p) for r, p in band if lo <= p["pool.A"] < hi]
    if band:
        r, p = max(band, key=lambda x: x[0]["value"])
        names.append(f"search best, A {lo // 1000}-{hi // 1000}k ({len(band)} tried)")
        cands.append({**live, **p})
wf = {**cfg["wf"], "evaluator": EV, "stop": [mode, side, 8.0, 182.0], **({"pain": PAIN} if PAIN else {})}
gen = out / "gen.json"
gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": wf}))
O.WF.update(wf)
got = O.evaluate_jobs([(gen, out / "eval", parse_ids(ids), "wf")],
                      Namespace(hosts=hosts, procs=64, workers=128, stall=300.0, local=False, run=f"{run}-rerank-a"),
                      out / "logs")[0]
_, T, ext = O.summarise(out / "eval", got, len(cands), 1, O.days_of("wf"), keys=("pool_harvest_share",))
theta = spec_old[3]
L = [f"{run}: mode {mode} side {side}, {len(got)} paths ({ids}); {cfg['yield_obj']} (not caught up: G90 > {theta:.0%})",
     f"{'candidate':38s} {'obj':>8s} {'stop':>8s} | {'gm60':>6s} {'net 9m':>7s} {'life yld':>8s} {'life d':>6s} | "
     f"{'P(G90)':>6s} {'runaway':>7s} {'pk q90':>6s} {'wiped':>5s} {'pains':>5s} {'pain d':>6s} | {'A':>6s} {'fee':>4s} {'RPF':>9s} {'hold_up':>7s} {'don':>5s}"]
for c in range(len(cands)):
    e = {k: v[:, c:c + 1] for k, v in ext.items()}
    m = Y.metrics(ext, T, spec_old, holder, c)
    new = float(O.yield_values(e, T[:, c:c + 1], spec_new)[0])
    col = lambda k: ext[k][:, c, 0].astype(float)  # noqa: E731
    g9, sh, pk = col("yb_gap_tail90_min"), col("yb_detached_share"), col("yb_trd_max")
    g9 = np.where(np.isfinite(g9) & (g9 >= 0), g9, 1.0)
    p = cands[c]
    L.append(f"{names[c][:38]:38s} {m['objective']*100:7.2f}% {new*100:7.2f}% | {m['gm60_mean']*100:5.2f}% {m['net']*100:6.2f}% "
             f"{m.get('life_apy', np.nan)*100:7.2f}% {m.get('life_days', np.nan):6.0f} | {np.mean(g9 > theta)*100:5.1f}% "
             f"{np.mean((g9 > 0.10) & (sh >= 0.8))*100:6.1f}% {np.nanpercentile(np.minimum(np.where(np.isfinite(pk), pk, 1.0), 1.0), 90)*100:5.1f}% "
             f"{m['wiped']*100:4.1f}% {np.nanmean(col('yb_pain_episodes')) if 'yb_pain_episodes' in ext else np.nan:5.2f} "
             f"{np.nanmean(col('yb_pain_days')) if 'yb_pain_days' in ext else np.nan:6.0f} | {p['pool.A']:6.0f} {p[FEE_KEY]*1e4:4.0f} {p['pool.reserved_profit_fraction']:.2f}/"
             f"{p.get('pool.hot_rpf', np.nan):.2f} {p.get('pool.hold_up', np.nan)*100:6.1f}% {p.get('pool.donation_apy', 0)*100:4.2f}%")
(out / "rerank.txt").write_text("\n".join(L) + "\n")
print("\n".join(L))
