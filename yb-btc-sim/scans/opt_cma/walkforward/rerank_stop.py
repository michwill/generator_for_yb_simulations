"""Re-rank a finished decision's candidates under the stop objective (user, 2026-12-30: "if you check it in the
challenging segments of the current chain run, how would it have ranked the candidates on detachment and
reattachment?"), without touching the chain: the search's best distinct settings, the chain's pick, the pick without
its donation, the pick without donation at RPF 0.3 / 0.5 (calm = storm: wait rather than chase) and the settings in
force before (hold), re-run from the same states on the same continuation paths with the stop-growth evaluator and the
decision's mode and side; each candidate scored by the decision's own objective and by its stop version (base stop).

  python walkforward/rerank_stop.py <chain results dir> <run> <mode 1|2> <side> <ids> <hosts> [<previous run>]
(run from scans/opt_cma; output in results/rerank-stop/<run> of the tree it runs from: the blades write there)"""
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
prev = sys.argv[7] if len(sys.argv) > 7 else None
out = HERE.parent / "results" / "rerank-stop" / run
out.mkdir(parents=True, exist_ok=True)
rd = RES / run
cfg = json.loads((rd / "config.json").read_text())
use_bounds(cfg.get("bounds", ""))
spec_old = O.parse_yield(cfg["yield_obj"])
spec_new = O.parse_yield("stop:" + cfg["yield_obj"].split(":", 1)[1])
holder = tuple(map(float, cfg["holder"].split(":")))
live = {**run_live(cfg), **D_.OFF, FEE_KEY: LIVE_FEE}
pick = {**live, **run_candidate(cfg, json.loads((rd / "chosen.json").read_text()))}
names, cands = ["chain's pick"], [pick]
for n, u, _ in Y.distinct_best(rd, 10):
    names.append(f"search {n}")
    cands.append({**live, **run_candidate(cfg, u)})
nod = {"pool.donation_apy": 0.0, **({"pool.hot_donation_apy": 0.0} if "pool.hot_donation_apy" in pick else {})}
names.append("pick, no donation")
cands.append({**pick, **nod})
for r in (0.3, 0.5):
    names.append(f"pick, no donation, RPF {r}")
    cands.append({**pick, **nod, "pool.reserved_profit_fraction": r, "pool.hot_rpf": r})
if prev:
    pc = json.loads((RES / prev / "config.json").read_text())
    use_bounds(pc.get("bounds", ""))
    names.append("hold (the settings before)")
    cands.append({**live, **run_candidate(pc, json.loads((RES / prev / "chosen.json").read_text()))})
    use_bounds(cfg.get("bounds", ""))
wf = {**cfg["wf"], "evaluator": EV, "stop": [mode, side, 8.0, 182.0]}
gen = out / "gen.json"
gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": wf}))
O.WF.update(wf)
got = O.evaluate_jobs([(gen, out / "eval", parse_ids(ids), "wf")],
                      Namespace(hosts=hosts, procs=64, workers=128, stall=300.0, local=False, run=f"{run}-rerank"),
                      out / "logs")[0]
_, T, ext = O.summarise(out / "eval", got, len(cands), 1, O.days_of("wf"), keys=("pool_harvest_share",))
rows = []
for c in range(len(cands)):
    e = {k: v[:, c:c + 1] for k, v in ext.items()}
    m = Y.metrics(ext, T, spec_old, holder, c)
    new = float(O.yield_values(e, T[:, c:c + 1], spec_new)[0])
    g9 = ext["yb_gap_tail90_min"][:, c, 0].astype(float)
    pk = ext["yb_trd_max"][:, c, 0].astype(float)
    p = cands[c]
    rows.append((names[c], m["objective"], new, m.get("life_apy", np.nan), m.get("life_days", np.nan),
                 m.get("life_trig", np.nan), m["net"], float(np.mean(np.where(np.isfinite(g9), g9, 1.0) > spec_old[3])),
                 float(np.nanpercentile(np.minimum(np.where(np.isfinite(pk), pk, 1.0), 1.0), 90)), m["wiped"],
                 p["pool.A"], p[FEE_KEY] * 1e4, p["pool.reserved_profit_fraction"], p.get("pool.hot_rpf", np.nan),
                 p.get("pool.donation_apy", 0.0) * 100))
ro = {r[0]: i + 1 for i, r in enumerate(sorted(rows, key=lambda r: -r[1]))}
rn = {r[0]: i + 1 for i, r in enumerate(sorted(rows, key=lambda r: -r[2]))}
L = [f"{run}: mode {mode} side {side}, {len(got)} paths ({ids}); old {cfg['yield_obj']}, new base stop",
     f"{'candidate':30s} {'old':>8s} {'#':>3s} {'new':>8s} {'#':>3s} | {'life yld':>8s} {'life d':>6s} {'trig':>5s} "
     f"{'net 9m':>7s} {'P(G90)':>6s} {'pk q90':>6s} {'wiped':>5s} | {'A':>6s} {'fee':>4s} {'RPF':>9s} {'don':>5s}"]
for r in sorted(rows, key=lambda r: -r[2]):
    L.append(f"{r[0][:30]:30s} {r[1]*100:7.2f}% {ro[r[0]]:3d} {r[2]*100:7.2f}% {rn[r[0]]:3d} | {r[3]*100:7.2f}% {r[4]:6.0f} "
             f"{r[5]*100:4.0f}% {r[6]*100:6.2f}% {r[7]*100:5.1f}% {r[8]*100:5.1f}% {r[9]*100:4.1f}% | {r[10]:6.0f} {r[11]:4.0f} "
             f"{r[12]:.2f}/{r[13]:.2f} {r[14]:4.2f}%")
(out / "rerank.txt").write_text("\n".join(L) + "\n")
print("\n".join(L))
