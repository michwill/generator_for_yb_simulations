"""Catch-up decisions re-scored with a TRD-adjusted yield (user, 2026-12-31: "we might need to value trd-adjusted APR a
bit more relative to repegs when we are in catchup mode"; -gv23's and -gk23's July 2023 catch-ups tied at -52.0 / -52.6
by opposite routes - re-peg from fees vs a 6% donation chase - and the fee route cost 0.8 points less on the real tape).

Per decision (a catch-up search's run dir and the chain's real-tape monitor run of its segment):
  - candidates: the six finalists and live from its pick evaluation, plus the search's best setting (history.jsonl, by
    the search's value) in each donation band [0, 0.5%), [0.5, 2%), [2, 4%), [4%, max] that is not a finalist (at least
    0.1 from each in the search coordinates), evaluated on the same pick paths (the first --paths of them);
  - every candidate scored on those paths: the chain's objective V (pg3d) and the variants
        V(k, lam) = V - k x mean TRD + (lam_chain - lam) x P
    (mean TRD: the per-path time-mean TRD; P: the smoothed share of paths not back within 3% in months 6-9, which V
    charges at lam_chain = 2 per unit share, no free level); the winner of each among the non-live candidates;
  - the real tape from the decision's switch (the monitor run's real state) for each distinct winner, 150 days: the day
    first back within 2% (3 daily snapshots in a row, from day 7), the fundamental value change then and at 60 / 120
    days, the mean |gap| over 120 days.

  python walkforward/rerank_catchup.py <run dir>:<monitor dir> ... --hosts ... [--paths 2000]   (run from scans/opt_cma)
"""
import argparse
import json
import subprocess
import sys
from argparse import Namespace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

V = Path("/tmp/yb-sim-phil-michwill/rrcatch")
if len(sys.argv) > 1 and sys.argv[1] == "run":  # run <gen.json> <out dir>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", sys.argv[3], "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)
sys.path[:0] = [".", "../lib", str(Path(__file__).resolve().parent)]
import optimize as O  # noqa: E402
import yield_exp as Y  # noqa: E402
from space import run_candidate, use_bounds  # noqa: E402

KS, LAMS = (0.0, 1.0, 2.0), (2.0, 1.0, 0.5)
BANDS = ((0.0, 0.005), (0.005, 0.02), (0.02, 0.04), (0.04, 1.0))
OUT = Path("results/rerank-catchup").resolve()  # absolute: the blades read the gen files from another directory


def fund(f: Path) -> float:
    d = json.loads(f.read_text())
    h, y = d["historical_state"], d["yb_state"]
    ps = float(h["price_scale"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    return (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps


def gap(f: Path) -> float:
    h = json.loads(f.read_text())["historical_state"]
    return float(h["price_scale"]) / float(h["last_prices"]) - 1.0


def real_run(job):
    lab, gen = job
    d = V / lab
    r = subprocess.run([sys.executable, __file__, "run", str(gen), str(d / "eval")], capture_output=True, text=True)
    return lab, r.returncode, r.stderr[-400:]


def desc(c: dict) -> str:
    return (f"A {c['pool.A'] / 1e3:5.1f}k don {100 * c.get('pool.donation_apy', 0):4.2f}% RPF "
            f"{c.get('pool.reserved_profit_fraction', 0):.2f}/{c.get('pool.hot_rpf', 0):.2f} fee "
            f"{1e4 * c.get('policy_params.0', 0):3.0f}bp")


def decision(rd: Path, mon: Path, a) -> list[str]:
    cfg = json.loads((rd / "config.json").read_text())
    if cfg.get("bounds"):
        use_bounds(cfg["bounds"])
    spec = O.parse_yield(cfg["yield_obj"])
    assert spec[1] == "pcongd" and spec[5] == 0.0, spec
    O.WF.update(cfg["wf"])
    days = O.days_of("wf")
    pg = json.loads((rd / "pick" / "gen.json").read_text())
    cands = pg["candidates"]
    live = cands[-1]
    best = Y.distinct_best(rd, 6)
    for (_, u, _), c in zip(best, cands):  # the finalists rebuilt from their coordinates: the construction holds
        r = {**live, **run_candidate(cfg, u)}
        bad = [k for k in c if isinstance(c[k], (int, float)) and abs(float(r.get(k, np.nan)) - float(c[k])) > 1e-9 * max(1.0, abs(float(c[k])))]
        if bad:
            raise SystemExit(f"{rd.name}: rebuilt finalist differs in {bad[:5]}")
    chosen = json.loads((rd / "chosen.json").read_text())
    ch = int(np.argmin([np.max(np.abs(np.array(u) - np.array(chosen))) for _, u, _ in best]))
    rows = [json.loads(l_) for l_ in open(rd / "history.jsonl")]
    rows = [r for r in rows if r.get("feasible", True) and np.isfinite(r["value"])]
    rows.sort(key=lambda r: -r["value"])
    extra, names = [], []
    for lo, hi in BANDS:
        for r in rows:
            don = float(r["params"].get("pool.donation_apy", 0.0))
            u = np.array(r["u"])
            if lo <= don < hi and all(np.max(np.abs(u - np.array(o[1]))) >= 0.1 for o in best) and \
                    all(np.max(np.abs(u - np.array(e))) >= 0.1 for e in extra):
                extra.append(r["u"])
                names.append(f"g{r['gen']}c{r['c']} (band {100 * lo:.1f}-{min(100 * hi, 6):.0f}%)")
                break
    ec = [{**live, **run_candidate(cfg, u)} for u in extra]
    ids = list(range(6001, 6001 + a.paths))
    d = OUT / rd.name
    d.mkdir(parents=True, exist_ok=True)
    gen = d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": ec, "fees": [], "wf": cfg["wf"]}))
    if ec:
        got = O.evaluate_jobs([(gen, d / "eval", ids, "wf")], Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers,
                              stall=300.0, local=False, run=f"{rd.name}-rr"), d / "logs")[0]
        if len(got) < len(ids):
            raise SystemExit(f"{rd.name}: {len(ids) - len(got)} of {len(ids)} paths missing")
    _, T, ext = O.summarise(rd / "pick" / "eval", ids, len(cands), 1, days, keys=("pool_harvest_share",))
    if ec:
        _, T2, e2 = O.summarise(d / "eval", ids, len(ec), 1, days, keys=("pool_harvest_share",))
        T = np.concatenate([T, T2], axis=1)
        ext = {k: np.concatenate([v, e2[k]], axis=1) for k, v in ext.items() if k in e2}
    allc = cands + ec
    labels = [f"{n}{' (chain pick)' if i == ch else ''}" for i, (n, _, _) in enumerate(best)] + ["live"] + names
    nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)  # noqa: E731
    sc = []
    for c in range(len(allc)):
        e = {k: v[:, c:c + 1] for k, v in ext.items()}
        v0 = float(O.yield_values(e, T[:, c:c + 1], spec, days)[0])
        wp = e["wiped"][:, 0, 0] > 0 if "wiped" in e else np.zeros(len(ids), bool)
        mt = np.where(wp, 1.0, -np.expm1(np.minimum(e["yb_trd_log_avg"][:, 0, 0].astype(float), 0.0)))
        t9 = np.where(wp, 1.0, np.minimum(nz(e["yb_gap_tail90_min"][:, 0, 0].astype(float)), 1.0))
        w = spec[8] if spec[8] > 0 else 0.005
        p = float(np.nanmean(1.0 / (1.0 + np.exp(-np.clip((t9 - spec[3]) / w, -60, 60)))))
        apy = float(np.nanmean(np.where(wp, -1.0, e["yb_apy"][:, 0, 0].astype(float))))
        sc.append({"v0": v0, "trd": float(np.nanmean(mt)), "p": p, "apy": apy,
                   "v": {(k, lam): v0 - k * float(np.nanmean(mt)) + (spec[7] - lam) * p for k in KS for lam in LAMS}})
    nonlive = [i for i in range(len(allc)) if labels[i] != "live"]
    win = {kl: max(nonlive, key=lambda i: sc[i]["v"][kl]) for kl in sc[0]["v"]}
    L = [f"== {rd.name} ({len(ids)} pick paths; real tape from {mon.name})",
         f"{'candidate':34s} {'settings':44s} | {'V chain':>8s} {'APY':>6s} {'TRD mean':>8s} {'not back':>8s} | wins (k TRD, lam)"]
    for i, c in enumerate(allc):
        wins = " ".join(f"({k:g},{lam:g})" for (k, lam), j in win.items() if j == i)
        L.append(f"{labels[i][:34]:34s} {desc(c):44s} | {100 * sc[i]['v0']:7.1f}% {100 * sc[i]['apy']:5.1f}% "
                 f"{100 * sc[i]['trd']:7.2f}% {100 * sc[i]['p']:7.1f}% | {wins}")
    # the real tape with each distinct winner (and the chain's pick), from the switch
    mg = json.loads((mon / "gen.json").read_text())
    tmpl = mg["candidates"][0]
    t0 = int(mg["wf"]["T0"])
    f0 = fund(Path(mg["wf"]["state_file"]))
    dts = [t0 + 86400 * j for j in range(1, 151)]
    todo = sorted(set(win.values()) | {ch})
    jobs = []
    for i in todo:
        c = {**tmpl, **{k: allc[i][k] for k in tmpl if k in allc[i]}}
        lab = f"{rd.name}-c{i}"
        g = json.loads(json.dumps(mg))
        g["candidates"] = [c]
        g["wf"].update(H=150 * 24, dump_ts=dts, dump_dir=str(V / lab / "dumps"))
        (V / lab).mkdir(parents=True, exist_ok=True)
        (V / lab / "gen.json").write_text(json.dumps(g))
        jobs.append((lab, V / lab / "gen.json"))
    with Pool(min(8, len(jobs))) as pool:
        for lab, rc, err in pool.imap_unordered(real_run, jobs):
            if rc:
                L.append(f"  {lab}: real tape FAILED {err}")
    L.append(f"  real tape from {mon.name}'s switch: back within 2% (day) | value change then, at day 60, at day 120 | "
             "mean |gap| to day 120")
    for i in todo:
        dd = V / f"{rd.name}-c{i}" / "dumps"
        gs = [(j + 1, dd / f"0000-{t}.json") for j, t in enumerate(dts) if (dd / f"0000-{t}.json").exists()]
        if not gs:
            continue
        g_ = [(j, abs(gap(f)), f) for j, f in gs]
        back, run_ = None, 0
        for j, gg, f in g_:
            run_ = run_ + 1 if (j >= 7 and gg <= 0.02) else 0
            if run_ >= 3 and back is None:
                back = (j, f)
        at = {j: f for j, _, f in g_}
        v = lambda f: 100 * (fund(f) / f0 - 1)  # noqa: E731
        mg120 = 100 * np.mean([gg for j, gg, _ in g_ if j <= 120])
        L.append(f"  {labels[i][:34]:34s} back {'day ' + str(back[0]) if back else 'not by day 150':>14s} | "
                 f"{(f'{v(back[1]):+6.2f}%' if back else '   n/a'):>7s} {(f'{v(at[60]):+6.2f}%' if 60 in at else ''):>7s} "
                 f"{(f'{v(at[120]):+6.2f}%' if 120 in at else ''):>7s} | {mg120:5.1f}%")
    return L


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--paths", type=int, default=2000)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    allL = []
    for s in a.specs:
        rd, mon = s.split(":")
        try:
            L = decision(Path(rd).resolve(), Path(mon).resolve(), a)
        except SystemExit as e:
            L = [f"== {rd}: FAILED {e}"]
        print("\n".join(L), flush=True)
        allL += L + [""]
        (OUT / "summary.txt").write_text("\n".join(allL) + "\n")


if __name__ == "__main__":
    main()
