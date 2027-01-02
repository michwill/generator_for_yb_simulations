"""[attach_rerank.py] Attached decisions re-scored with a "stuck at the end" check on 3-month windows (user, 2027-01-02:
"fundamentally, aren't we trying to prevent pool from ending up detached? Maybe we simply should look at the probability
of ending up detached without reattachment events in the 3-month paths?" - "yes do the cheap check").

Per decision (an attached decision's run dir and the chain's monitor run of its segment): the finalists and live from
its pick evaluation plus the search's best setting in each A band [5k, 20k), [20k, 40k), [40k, 70k), [70k, max], all
evaluated afresh on the first --paths pick paths over 91 days with the tail evaluator twice: tail_days 30 (today's check,
within 5% at least once in days 61-91) and tail_days 14 (never within 5% in the last 14 days = ended detached and not back
for 14 days). Scores: today's (pg5b: 2 points per 1% of paths failing above a 10% free level) and the new check at free
levels 5%, 2.5%, 0%. Each winner held on the real tape for 150 days from the switch.

(The rest is rerank_catchup.py's machinery: the original docstring follows.)

Catch-up decisions re-scored with a TRD-adjusted yield (user, 2026-12-31: "we might need to value trd-adjusted APR a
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
import os
import json
import subprocess
import sys
from argparse import Namespace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

V = Path("/tmp/yb-sim-phil-michwill/rrattach2")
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
BANDS = ((5e3, 2e4), (2e4, 4e4), (4e4, 7e4), (7e4, 1e9))
OUT = Path(os.environ.get("ATTACH_OUT", "results/rerank-attach2")).resolve()  # absolute: the blades read the gen files from another directory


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


TAIL_EV = "/home/michwill/generator_for_yb_simulations/yb-btc-sim/build-tail/curve-fx-arb-harness/build/report-lean-tail/arb_evaluator_f64"
PG5 = "gm60_adj:pcongp:3:0.05:0.01:{free}:0.40:2:0.005"
VARIANTS = (("today: once in days 61-91, 10% free", 30, 0.10), ("stuck last 14 d, 5% free", 14, 0.05),
            ("stuck last 14 d, 2.5% free", 14, 0.025), ("stuck last 14 d, no free level", 14, 0.0))


def decision(rd: Path, mon: Path, a) -> list[str]:
    cfg = json.loads((rd / "config.json").read_text())
    if cfg.get("bounds"):
        use_bounds(cfg["bounds"])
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
            av = float(r["params"].get("pool.A", 0.0))
            u = np.array(r["u"])
            if lo <= av < hi and all(np.max(np.abs(u - np.array(o[1]))) >= 0.1 for o in best) and \
                    all(np.max(np.abs(u - np.array(e))) >= 0.1 for e in extra):
                extra.append(r["u"])
                names.append(f"g{r['gen']}c{r['c']} (A {lo / 1e3:.0f}-{min(hi, 1e5) / 1e3:.0f}k)")
                break
    allc = cands + [{**live, **run_candidate(cfg, u)} for u in extra]
    labels = [f"{n}{' (chain pick)' if i == ch else ''}" for i, (n, _, _) in enumerate(best)] + ["live"] + names
    ids = list(range(6001, 6001 + a.paths))
    ext, T = {}, {}
    for td in (30, 14):
        wf = {**pg["wf"], "H": 91 * 24, "evaluator": TAIL_EV, "tail_days": float(td)}
        d = OUT / rd.name / f"t{td}"
        d.mkdir(parents=True, exist_ok=True)
        gen = d / "gen.json"
        # pool.tail_days straight on every candidate: an evaluate.py without the wf spec's "tail_days" injection (the
        # code copies before 8199212) would silently ignore the spec key - the first pass of this check did
        gen.write_text(json.dumps({"source": "wf", "candidates": [{**c, "pool.tail_days": float(td)} for c in allc], "fees": [],
                                   "wf": wf}))
        got = O.evaluate_jobs([(gen, d / "eval", ids, "wf")], Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers,
                              stall=300.0, local=False, run=f"{rd.name}-t{td}"), d / "logs")[0]
        if len(got) < len(ids):
            raise SystemExit(f"{rd.name} t{td}: {len(ids) - len(got)} of {len(ids)} paths missing")
        O.WF.update(wf)
        _, T[td], ext[td] = O.summarise(d / "eval", ids, len(allc), 1, O.days_of("wf"), keys=("pool_harvest_share", "yb_detached_share"))
    nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)  # noqa: E731
    sc = []
    for c in range(len(allc)):
        row = {}
        for name, td, free in VARIANTS:
            e = {k: v[:, c:c + 1] for k, v in ext[td].items()}
            row[name] = float(O.yield_values(e, T[td][:, c:c + 1], O.parse_yield(PG5.format(free=free)), 91.0)[0])
        e30, e14 = ext[30], ext[14]
        wp = e14["wiped"][:, c, 0] > 0 if "wiped" in e14 else np.zeros(len(ids), bool)
        row["apy"] = float(np.nanmean(np.where(wp, -1.0, e14["yb_apy"][:, c, 0].astype(float))))
        row["p30"] = float(np.mean(np.where(wp, 1.0, nz(e30["yb_gap_tail90_min"][:, c, 0].astype(float))) > 0.05))
        row["p14"] = float(np.mean(np.where(wp, 1.0, nz(e14["yb_gap_tail90_min"][:, c, 0].astype(float))) > 0.05))
        ds = e14["yb_detached_share"][:, c, 0].astype(float) if "yb_detached_share" in e14 else np.full(len(ids), np.nan)
        row["off"] = float(np.nanmean(np.where(ds >= 0, ds, np.nan)))
        sc.append(row)
    nonlive = [i for i in range(len(allc)) if labels[i] != "live"]
    win = {name: max(nonlive, key=lambda i: sc[i][name]) for name, _, _ in VARIANTS}
    L = [f"== {rd.name} ({len(ids)} pick paths, 91-day windows; real tape from {mon.name})",
         f"{'candidate':30s} {'settings':44s} | {'APY':>6s} {'fail 61-91':>10s} {'stuck 14d':>9s} {'days off':>8s} | wins"]
    for i, c in enumerate(allc):
        wins = "; ".join(n for n, j in win.items() if j == i)
        L.append(f"{labels[i][:30]:30s} {desc(c):44s} | {100 * sc[i]['apy']:5.1f}% {100 * sc[i]['p30']:9.1f}% "
                 f"{100 * sc[i]['p14']:8.1f}% {100 * sc[i]['off']:7.1f}% | {wins}")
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
    L.append("  real tape from the switch, 150 days: worst gap | days 5%+ off | longest 10%+ off | fundamental at day 60 / 150")
    for i in todo:
        dd = V / f"{rd.name}-c{i}" / "dumps"
        gs = [(j + 1, dd / f"0000-{t}.json") for j, t in enumerate(dts) if (dd / f"0000-{t}.json").exists()]
        if not gs:
            continue
        g_ = [(j, gap(f), f) for j, f in gs]
        worst = min(g_, key=lambda x: -abs(x[1]))
        run_, best10 = 0, 0
        for _, gg, _ in g_:
            run_ = run_ + 1 if abs(gg) >= 0.10 else 0
            best10 = max(best10, run_)
        at = {j: f for j, _, f in g_}
        v = lambda f: 100 * (fund(f) / f0 - 1)  # noqa: E731
        L.append(f"  {labels[i][:30]:30s} {100 * worst[1]:+6.1f}% (day {worst[0]}) | {sum(abs(gg) >= 0.05 for _, gg, _ in g_):3d} | "
                 f"{best10:3d} d | {(f'{v(at[60]):+6.2f}%' if 60 in at else ''):>7s} / {(f'{v(at[150]):+6.2f}%' if 150 in at else ''):>7s}")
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
