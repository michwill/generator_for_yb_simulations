"""[why_low_a.py] Why -gr23's Jan 20 2023 re-attachment ended at low A while -gz23's (Jan 14) went to ~100k (user, 2027-01-02):
the same settings scored on both decisions' own pick paths and states, by the runs' own objective (walkforward.g_pick)."""
import json, sys
from argparse import Namespace
from pathlib import Path
sys.path[:0] = ["walkforward", ".", "../lib"]
import numpy as np
import driver as D_
import optimize as O
import yield_exp as Y
from runner import parse_ids
from space import FEE_KEY, LIVE_FEE, run_candidate, run_live, use_bounds
H = Path.home() / "generator_for_yb_simulations"
GZ, GR = H / "yb-dd9/scans/opt_cma/results", H / "yb-dd10/scans/opt_cma/results"
def setting(rd):
    cfg = json.loads((rd / "config.json").read_text()); use_bounds(cfg["bounds"])
    return {**run_live(cfg), **D_.OFF, FEE_KEY: LIVE_FEE, **run_candidate(cfg, json.loads((rd / "chosen.json").read_text()))}
S = {"gr23 pick (Jan 20)": setting(GR / "wf-gr23-fit-2023-01-m2"), "gz23 pick (Jan 14)": setting(GZ / "wf-gz23-fit-2023-01-m1"),
     "gz23 pick (Feb 22)": setting(GZ / "wf-gz23-fit-2023-01-m3"), "gz23 pick (Apr)": setting(GZ / "wf-gz23-fit-2023-01-m6"),
     "gz23 pick (Jun)": setting(GZ / "wf-gz23-fit-2023-01-m8")}
S["gr23 pick, A 97k"] = {**S["gr23 pick (Jan 20)"], "pool.A": 97000.0}
S["gz23 Jan 14 pick, A 25k"] = {**S["gz23 pick (Jan 14)"], "pool.A": S["gr23 pick (Jan 20)"]["pool.A"]}
S["gz23 Apr pick, A 25k"] = {**S["gz23 pick (Apr)"], "pool.A": S["gr23 pick (Jan 20)"]["pool.A"]}
for k in S: S[k]["pool.A"] = min(S[k]["pool.A"], 97700.0)
ids = parse_ids("6001-10000"); L = []
for lab, rd in (("gr23 Jan 20: the pool carried at A 9.8k", GR / "wf-gr23-fit-2023-01-m2"), ("gz23 Jan 14: the pool carried at A 96.5k", GZ / "wf-gz23-fit-2023-01-m1")):
    cfg = json.loads((rd / "config.json").read_text()); spec, holder = O.parse_yield(cfg["yield_obj"]), tuple(map(float, cfg["holder"].split(":")))
    wf = cfg["wf"]; names, cands = list(S), D_.same_keys(list(S.values()))
    d = Path("results/why-low-a").resolve() / rd.name; d.mkdir(parents=True, exist_ok=True); gen = d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": wf})); O.WF.update(wf)
    got = O.evaluate_jobs([(gen, d / "eval", ids, "wf")], Namespace(hosts=sys.argv[1], procs=64, workers=128, stall=300.0, local=False, run=f"whylowa-{rd.name}"), d / "logs")[0]
    _, T, ext = O.summarise(d / "eval", got, len(cands), 1, O.days_of("wf"), keys=("pool_harvest_share",))
    M = [Y.metrics(ext, T, spec, holder, c) for c in range(len(cands))]
    L += [f"== {lab} ({len(got)} paths)", f"{'settings':26s} {'score':>8s} {'APY':>7s} {'gm60':>7s} {'stuck':>6s} {'TRD':>6s} {'wiped':>6s} | A fee RPF/storm donation"]
    for n, m, c in zip(names, M, cands):
        L.append(f"{n:26s} {m['objective']*100:+7.2f}% {m['apy']*100:6.2f}% {m['gm60_mean']*100:6.2f}% {m['no_reattach']*100:5.1f}% {m['trd_mean']*100:5.2f}% {m['wiped']*100:5.1f}% | "
                 f"{c['pool.A']/1e3:.1f}k {c['policy_params.0']*1e4:.0f}bp {c['pool.reserved_profit_fraction']:.2f}/{c['pool.hot_rpf']:.2f} {c['pool.donation_apy']*100:.2f}%")
    print("\n".join(L), flush=True); L = []
print("WHY DONE")
