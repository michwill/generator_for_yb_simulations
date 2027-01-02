"""[f4_choices.py] Does a new F4 version change the decisions? (user, 2027-01-02, v19.5: "check it against the key points, if it
changes the choices within the population"). Per saved decision of a chain: ~30 settings of its own search (the best distinct
ones, the best in each A band, a spread over the scores) and live, scored by the run's own objective on each version's
continuations - the delay day re-run with the settings then in force, so each path starts from its own pool state. The
settings were found on the chain's version: this ranks a fixed population, a fresh search could find others.
  python walkforward/f4_choices.py --chain gz23 --runs m3,m5 --f4 f4_v19_2,f4_v19_5 --hosts ... [--ids 6001-8000]   (from scans/opt_cma)
"""
import argparse, json, sys
from argparse import Namespace
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent), ".", "../lib"]
import driver as D_  # noqa: E402
import optimize as O  # noqa: E402
import yield_exp as Y  # noqa: E402
from runner import parse_ids  # noqa: E402
from space import FEE_KEY, LIVE_FEE, run_candidate, run_live, use_bounds  # noqa: E402
RES = Path("results").resolve()
EXTRA = ""
def population(rd, cfg):
    live = {**run_live(cfg), **D_.OFF, FEE_KEY: LIVE_FEE}
    rows = [json.loads(l_) for l_ in open(rd / "history.jsonl")]
    rows = sorted((r for r in rows if r.get("feasible", True) and np.isfinite(r["value"])), key=lambda r: -r["value"])
    U = [u for _, u, _ in Y.distinct_best(rd, 12)]; chosen = json.loads((rd / "chosen.json").read_text())
    far = lambda u: all(np.max(np.abs(np.array(u) - np.array(o))) >= .1 for o in U)  # noqa: E731
    i0 = int(np.argmin([np.max(np.abs(np.array(u) - np.array(chosen))) for u in U]))
    for lo, hi in ((0, 8e3), (8e3, 2e4), (2e4, 4e4), (4e4, 7e4), (7e4, 1e9)):
        k = 0
        for r in rows:
            if lo <= r["params"]["pool.A"] < hi and far(r["u"]):
                U.append(r["u"]); k += 1
                if k == 2: break
    for q in np.linspace(.02, .6, 8):
        for r in rows[int(q * len(rows)):]:
            if far(r["u"]): U.append(r["u"]); break
    own = [{**live, **run_candidate(cfg, u)} for u in U]; ext = []
    for e in filter(None, EXTRA.split(",")):  # other runs' picks (run dirs), decoded under their own bounds
        ecfg = json.loads((Path(e) / "config.json").read_text()); use_bounds(ecfg["bounds"]); ext.append({**live, **run_candidate(ecfg, json.loads((Path(e) / "chosen.json").read_text()))})
    use_bounds(cfg["bounds"])
    return D_.same_keys(own + ext + [live]), i0
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--chain", default="gz23"); ap.add_argument("--runs", required=True); ap.add_argument("--f4", required=True)
    ap.add_argument("--hosts", required=True); ap.add_argument("--ids", default="6001-8000"); ap.add_argument("--out", default="choices")
    ap.add_argument("--extra", default="", help="other runs' dirs whose picks join every population"); a = ap.parse_args()
    global EXTRA
    EXTRA = a.extra
    ids = parse_ids(a.ids); V = a.f4.split(","); NS = lambda n: Namespace(hosts=a.hosts, procs=64, workers=128, stall=300.0, local=False, run=n)  # noqa: E731
    D = []
    for m in a.runs.split(","):
        rd = RES / f"wf-{a.chain}-fit-2023-01-{m}"; cfg = json.loads((rd / "config.json").read_text()); use_bounds(cfg["bounds"])
        c, i0 = population(rd, cfg); D.append((m, rd, cfg, c, i0))
    stage1, stage2 = [], []
    for m, rd, cfg, c, i0 in D:
        vg = json.loads((RES / f"walkforward-{a.chain}/vote-2023-01-{m}/gen.json").read_text())
        for f in V:
            d = RES / a.out / a.chain / m / f; d.mkdir(parents=True, exist_ok=True); wf = dict(cfg["wf"])
            if f != wf["f4"]:
                g = json.loads(json.dumps(vg)); g["wf"].update(f4=f, dump_dir=str(d / "state")); (d / "vote.json").write_text(json.dumps(g))
                stage1.append((d / "vote.json", d / "vote-eval", ids, "wf")); wf.update(f4=f, state_dir=str(d / "state"))
            (d / "gen.json").write_text(json.dumps({"source": "wf", "candidates": c, "fees": [], "wf": wf})); stage2.append((m, f, d, wf))
    got = O.evaluate_jobs(stage1, NS(f"ch-{a.out}-v"), RES / a.out / "logs-vote"); print("delay day done:", min(len(g) for g in got), "of", len(ids), "paths", flush=True)
    got = O.evaluate_jobs([(d / "gen.json", d / "eval", ids, "wf") for _, _, d, _ in stage2], NS(f"ch-{a.out}-e"), RES / a.out / "logs-eval")
    res = {}
    rng = np.random.default_rng(1)
    for (m, f, d, wf), g in zip(stage2, got):
        _, rd, cfg, c, i0 = next(x for x in D if x[0] == m); use_bounds(cfg["bounds"]); O.WF.update(wf); spec = O.parse_yield(cfg["yield_obj"]); hold = tuple(map(float, cfg["holder"].split(":")))
        _, T, ext = O.summarise(d / "eval", g, len(c), 1, O.days_of("wf"), keys=("pool_harvest_share",))
        M = [Y.metrics(ext, T, spec, hold, k) for k in range(len(c))]; s = np.array([x["objective"] for x in M])
        def boot(i, j, g=g, ext=ext, T=T, spec=spec, wf=wf):  # bound now: the loop rebinds these names
            O.WF.update(wf)
            x = []
            for _ in range(60):
                z = rng.integers(0, len(g), len(g)); v = [float(O.yield_values({k_: q[z][:, n:n + 1] for k_, q in ext.items()}, T[z][:, n:n + 1], spec)[0]) for n in (i, j)]; x.append(v[0] - v[1])
            return float(np.mean(np.array(x) > 0))
        res[m, f] = (s, M, len(g), boot)
    desc = lambda x: f"A {x['pool.A']/1e3:5.1f}k {x['policy_params.0']*1e4:3.0f}bp RPF {x['pool.reserved_profit_fraction']:.2f}/{x['pool.hot_rpf']:.2f} don {100*x['pool.donation_apy']:.1f}%"  # noqa: E731
    rk = lambda x: np.argsort(np.argsort(-x))  # noqa: E731
    def reach(cfg, c):  # the run's own A bounds (carried A / 10 .. x 10, one ramp's limit): an added setting outside them was no choice
        lo, hi = map(float, dict(x.split("=") for x in cfg["bounds"].split(","))["A"].split(":"))
        return np.array([.99 * lo <= x["pool.A"] <= 1.01 * hi for x in c[:-1]])
    nx = len(list(filter(None, EXTRA.split(","))))
    for m, rd, cfg, c, i0 in D:
        ok = reach(cfg, c); b0 = V[0]; s0 = np.where(ok, res[m, b0][0][:-1], -np.inf); w0 = int(np.argmax(s0)); print(f"== {m}, cut {cfg['wf']['cut']}, {len(c)-1} settings, {cfg['wf']['H']//24} days; the chain's pick: {desc(c[i0])}")
        for f in V:
            s, M, n, boot = res[m, f]; s = np.where(ok, s[:-1], -np.inf); w = int(np.argmax(s)); r = rk(s); rho = np.corrcoef(rk(s0), r)[0, 1]
            sure = f"beats {b0}'s winner in {boot(w, w0):.0%} of resamples" if w != w0 else f"same winner as {b0}"
            if nx:
                k = len(s) - nx; e = k + int(np.argmax(s[k:])); o = int(np.argmax(s[:k]))
                print(f"    {f}: best own {100*s[o]:+.2f} (A {c[o]['pool.A']/1e3:.0f}k, APY {100*M[o]['apy']:.1f}%, not back {100*M[o]['no_reattach']:.1f}%) vs best added {100*s[e]:+.2f} ({desc(c[e])}, APY {100*M[e]['apy']:.1f}%, not back {100*M[e]['no_reattach']:.1f}%); added beats own in {boot(e, o):.0%} of resamples; {int((~ok).sum())} unreachable left out")
            print(f"  {f:9s} ({n}) winner {desc(c[w])} | score {100*s[w]:+7.2f} APY {100*M[w]['apy']:5.1f}% not back {100*M[w]['no_reattach']:4.1f}% | {sure} | {b0}'s winner: {100*s[w0]:+7.2f}, rank {r[w0]+1}, APY {100*M[w0]['apy']:.1f}%, not back {100*M[w0]['no_reattach']:.1f}% | rank corr {rho:.2f}", flush=True)
    (RES / a.out / a.chain / f"scores-{'-'.join(x[0] for x in D)}.json").write_text(json.dumps({m: {"cands": c, "pick": i0, "ok": reach(cfg, c).tolist(), "added": nx, "f4": {f: {
        "score": res[m, f][0].tolist(), "apy": [x["apy"] for x in res[m, f][1]], "stuck": [x["no_reattach"] for x in res[m, f][1]]} for f in V}} for m, rd, cfg, c, i0 in D}))
    print("CHOICES DONE")
if __name__ == "__main__":
    main()
