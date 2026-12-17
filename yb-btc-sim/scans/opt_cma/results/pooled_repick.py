"""Pooled re-pick with a train / validation / test split (user request, 2026-12-17): can a larger, pooled pick stage
steady the picks? The finalists of the v15 runs near the same optimum (the 2% run and both 2.5% runs: best evaluated,
final CMA-ES mean and up to 8 distinct best candidates each), each with 8 small perturbations (N(0, 0.03) in the search
coordinates; flat optima), all with the hold switch on, are scored on 4000 new validation paths (F4 v15 20001-24000).
Two rules pick among the finalists with the score at least 2.5% and the worst 25% within live's: R1 the lowest mixed
metric, R2 the lowest mixed metric averaged over the point and its neighbours. The two picks, the runs' own picks (g48c4,
g43c15, g49c15) and live are then reported once on an untouched test set (F4 v15 30001-32000), Gen A 2026 (2001-2500)
and the real 2026 tape (both feeds). Writes results/pooled-repick/{val,test-*}/ (eval gitignored) and summary.txt.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v15 SCAN_KLINES=... .venv/bin/python \\
        scans/opt_cma/results/pooled_repick.py all --hosts blade-a10,...
    SCAN_ORACLE=pyth ... pooled_repick.py test-pyth --hosts ...     # the real tape on the Pyth feed
    ... pooled_repick.py summary
"""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "pooled-repick"
RUNS = ["minhold-en-mix-y2026-v15-f20w-live", "minhold-mix-y2026-v15-f25w-live", "minhold-mix-y2026-v15-f25w-g40c11"]
PICKS = {"g49c15 (2% run pick)": RUNS[0], "g48c4 (2.5% run pick)": RUNS[1], "g43c15 (2.5% from g40c11)": RUNS[2]}
VAL, TEST = list(range(20001, 24001)), list(range(30001, 32001))
FLOOR, NB, SD = 0.025, 8, 0.03
EN = {"pool.hold_enable": 1.0}


def pool():
    import driver as D
    from finalists import finalists
    from space import FEE_KEY, LIVE_FEE, run_candidate, run_live
    rng = np.random.default_rng(7)
    names, C, group, us_all = [], [], [], []
    live = None
    for g, run in enumerate(RUNS):
        cfg = json.loads((HERE / run / "config.json").read_text())
        lv = {**run_live(cfg), **D.OFF, FEE_KEY: LIVE_FEE}
        live = live or lv
        fn, us = finalists(HERE / run, 8, 0.1)
        for name, u in zip(fn, us):
            names.append(f"{run.replace('minhold-', '').replace('-y2026-v15', '')}: {name.split(' (search')[0]}")
            C.append({**lv, **run_candidate(cfg, u), **EN}); group.append((len(names) - 1, -1)); us_all.append(list(u))
            k = len(names) - 1
            for _ in range(NB):
                v = np.clip(np.asarray(u) + rng.normal(0, SD, len(u)), 0, 1).tolist()
                names.append(f"  neighbour of {k}")
                C.append({**lv, **run_candidate(cfg, v), **EN}); group.append((k, len(group))); us_all.append(v)
    names.append("live (30 bp)")
    C.append(live); group.append((len(names) - 1, -1)); us_all.append([])
    return names, D.same_keys(C), group


def run_eval(sub: str, C: list, ids: list, source: str, hosts: str) -> list:
    import optimize as O
    d = OUT / sub
    d.mkdir(parents=True, exist_ok=True)
    json.dump({"source": source, "candidates": C, "fees": []}, open(d / "gen.json", "w"))
    args = Namespace(hosts=hosts, procs=48, workers=128, stall=900, local=False, run=f"pooled-repick-{sub}")
    return O.evaluate_jobs([(d / "gen.json", d / "eval", ids, source)], args, d / "logs")[0]


def stats(sub: str, n: int, source: str, got=None):
    """Per candidate (score, mixed metric, worst 25%, APY, net) and the per-path weekly TRD (paths x candidates)."""
    from optimize import days_of, summarise
    from space import gm60_adj, mask_stat
    d = OUT / sub
    got = got or sorted(int(p.stem) for p in (d / "eval").glob("[0-9]*.npz"))
    A, T, ext = summarise(d / "eval", got, n, 1, days_of(source))
    pr = np.where(ext["yb_pressure_frac_avg"][:, :, 0] >= 0, ext["yb_pressure_frac_avg"][:, :, 0], np.nan)
    apy = np.nanmean(ext["yb_apy"][:, :, 0], axis=0)
    tm = np.sort(ext["yb_trd_max"][:, :, 0].astype(float), axis=0)
    return {"p99": tm[int(.99 * len(tm))], "s30": np.mean(tm >= 0.3, axis=0), "score": np.nanmedian(gm60_adj(ext["yb_apy_gm60"][:, :, 0], ext["yb_pressure_frac_avg"][:, :, 0]), axis=0),
            "mix": mask_stat(T, 65, "geocvar")[:, 0], "w25": mask_stat(T, 75, "cvar")[:, 0], "apy": apy,
            "net": np.expm1(np.log1p(apy) - 0.2 * np.nanmean(pr, axis=0)), "T": T, "n": len(got)}


def pick(names, group, S):
    fin = [i for i, (k, j) in enumerate(group) if j == -1 and i < len(names) - 1]
    nb = {k: [i for i, (kk, j) in enumerate(group) if kk == k] for k in fin}  # the point and its neighbours
    ok = [i for i in fin if S["score"][i] >= FLOOR and S["w25"][i] <= S["w25"][-1]]
    nbmix = {k: float(np.mean(S["mix"][nb[k]])) for k in fin}
    r1 = min(ok, key=lambda i: S["mix"][i])
    r2 = min(ok, key=lambda i: nbmix[i])
    return fin, ok, nbmix, r1, r2


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["all", "test-pyth", "summary"])
    ap.add_argument("--hosts", default="")
    a = ap.parse_args()
    import pps_trace as PT
    names, C, group = pool()
    if a.mode == "all":
        print(len(C), "candidates on", len(VAL), "validation paths", flush=True)
        got = run_eval("val", C, VAL, "f4", a.hosts)
        OUT.mkdir(exist_ok=True)
        json.dump(names, open(OUT / "names.json", "w"))
        S = stats("val", len(C), "f4", got)
        fin, ok, nbmix, r1, r2 = pick(names, group, S)
        print("R1", names[r1], "R2", names[r2], flush=True)
        json.dump({"r1": r1, "r2": r2}, open(OUT / "picks.json", "w"))
    p = json.load(open(OUT / "picks.json"))
    test = {f"R1 {names[p['r1']]}": C[p["r1"]], f"R2 {names[p['r2']]}": C[p["r2"]]}
    for lab, run in PICKS.items():
        _, (cand, _) = PT.candidates(run, "chosen")
        test[lab] = {**cand, **EN}
    test["live (30 bp)"] = C[-1]
    import driver as D
    TC = D.same_keys(list(test.values()))
    if a.mode == "all":
        json.dump(list(test), open(OUT / "test-names.json", "w"))
        for sub, ids, src in (("test-f4", TEST, "f4"), ("test-gena", list(range(2001, 2501)), "genay"), ("test-real", [0], "f4")):
            run_eval(sub, TC, ids, src, a.hosts)
            print(sub, "done", flush=True)
    elif a.mode == "test-pyth":
        run_eval("test-real-pyth", TC, [0], "f4", a.hosts)
    else:
        summary(names, group, list(test))


def summary(names, group, tnames) -> None:
    S = stats("val", len(names), "f4")
    fin, ok, nbmix, r1, r2 = pick(names, group, S)
    rng = np.random.default_rng(3)
    from space import mask_stat
    T = S["T"]
    boot = np.array([mask_stat(T[rng.integers(0, len(T), len(T))], 65, "geocvar")[:, 0] for _ in range(200)])
    L = [f"Pooled re-pick: {len(fin)} finalists of {', '.join(RUNS)}, each with {NB} neighbours (N(0, {SD}) in the search "
         f"coordinates), hold switch on; validation F4 v15 {VAL[0]}-{VAL[-1]} ({S['n']} paths). Eligible: score >= {FLOOR:.1%}"
         f" and worst 25% within live's ({len(ok)} of {len(fin)}). +-: paired bootstrap SE of the difference from R1.", "",
         f"{'':3s}{'finalist':58s} {'score':>6s} {'APY':>6s} {'net':>6s} {'mixed':>6s} {'+-':>5s} {'nbhd':>6s} {'w25':>6s}"]
    for i in sorted(fin, key=lambda i: S["mix"][i]):
        mark = ("R1" if i == r1 else "") + ("R2" if i == r2 else "")
        se = np.std(boot[:, i] - boot[:, r1])
        L.append(f"{mark:3s}{names[i][:58]:58s} {S['score'][i]:6.2%} {S['apy'][i]:6.2%} {S['net'][i]:6.2%} {S['mix'][i]:6.2%} "
                 f"{se:5.2%} {nbmix[i]:6.2%} {S['w25'][i]:6.1%}" + ("" if i in ok else "  (not eligible)"))
    L.append(f"{'':3s}{'live (30 bp)':58s} {S['score'][-1]:6.2%} {S['apy'][-1]:6.2%} {S['net'][-1]:6.2%} {S['mix'][-1]:6.2%}")
    for sub, src, label in (("test-f4", "f4", f"test F4 v15 {TEST[0]}-{TEST[-1]}"), ("test-gena", "genay", "Gen A 2026 2001-2500")):
        if not (OUT / sub / "eval").exists():
            continue
        R = stats(sub, len(tnames), src)
        L += ["", f"{label} ({R['n']} paths), each at its own fee",
              f"{'':32s} {'score':>6s} {'APY':>6s} {'peg':>6s} {'net':>6s} {'mixed':>6s} {'w25':>6s} | max TRD {'p99':>6s} {'>=30%':>6s}"]
        for j, t in enumerate(tnames):
            L.append(f"{t[:32]:32s} {R['score'][j]:6.2%} {R['apy'][j]:6.2%} {R['apy'][j] - R['net'][j]:6.2%} {R['net'][j]:6.2%} "
                     f"{R['mix'][j]:6.1%} {R['w25'][j]:6.1%} | {'':7s} {R['p99'][j]:6.1%} {R['s30'][j]:6.1%}")
    for sub in ("test-real", "test-real-pyth"):
        f = OUT / sub / "eval" / "0000.npz"
        if f.exists():
            z = np.load(f)
            L += ["", f"real 2026 tape{', Pyth feed' if 'pyth' in sub else ''}: APY, max TRD, end TRD"]
            for j, t in enumerate(tnames):
                L.append(f"{t[:32]:32s} {float(z['yb_apy'][j, 0]):6.2%} {float(z['yb_trd_max'][j, 0]):6.1%} "
                         f"{float(z['yb_trd_final'][j, 0]) if 'yb_trd_final' in z.files else float('nan'):6.1%}")
    (OUT / "summary.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
