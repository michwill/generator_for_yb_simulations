"""Final numbers on the untouched test set (user, 2026-12-18: train / validation / test): settings given as runs (their
chosen.json) or run:gXcY (a candidate of a run's history), all with the hold switch on, and live at 30 bp, each at its
own fee, on F4 v15 30001-32000 (never used to choose), Gen A 2026 2001-2500 and the real 2026 tape (both feeds). Writes
results/test-set/<name>/{f4,gena,real,real-pyth}/ (eval gitignored) and summary.txt.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v15 SCAN_KLINES=... .venv/bin/python \\
        scans/opt_cma/results/test_set.py --name soft25 --hosts ... RUN RUN:g48c11 ...
    SCAN_ORACLE=pyth ... test_set.py --name soft25 --pyth --hosts ... (the same settings)
    ... test_set.py --name soft25 --summary (the same settings)
"""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
TEST = list(range(30001, 32001))
EN = {"pool.hold_enable": 1.0}


def settings(specs):
    import driver as D
    import pps_trace as PT
    from space import run_candidate
    names, C, live = [], [], None
    for spec in specs:
        run, _, gc = spec.partition(":")
        if gc:
            cfg = json.loads((HERE / run / "config.json").read_text())
            g, c = (int(x) for x in gc[1:].split("c"))
            h = next(json.loads(line) for line in (HERE / run / "history.jsonl").read_text().splitlines()
                     if f'"gen": {g}, "c": {c},' in line)
            _, (_, lv) = PT.candidates(run, "chosen")
            cand = {**lv, **run_candidate(cfg, h["u"])}
            label = f"{gc} ({run.replace('minhold-', '').replace('-y2026-v15', '')})"
        else:
            _, (cand, lv) = PT.candidates(run, "chosen")
            fin = (HERE / run / "finalists.txt").read_text().splitlines()
            label = next(l[3:].split("  ")[0].split(" (search")[0].strip() for l in fin if l.startswith("->"))
            label = f"{label} ({run.replace('minhold-', '').replace('-y2026-v15', '')} pick)"
        names.append(label)
        C.append({**cand, **EN})
        live = live or lv
    return names + ["live (30 bp)"], D.same_keys(C + [live])


def run_eval(d: Path, C, ids, source, hosts):
    import optimize as O
    d.mkdir(parents=True, exist_ok=True)
    json.dump({"source": source, "candidates": C, "fees": []}, open(d / "gen.json", "w"))
    args = Namespace(hosts=hosts, procs=48, workers=128, stall=900, local=False, run=f"test-set-{d.parent.name}-{d.name}")
    return O.evaluate_jobs([(d / "gen.json", d / "eval", ids, source)], args, d / "logs")[0]


def stats(d: Path, n, source):
    from optimize import days_of, summarise
    from space import gm60_adj, mask_stat
    got = sorted(int(p.stem) for p in (d / "eval").glob("[0-9]*.npz"))
    A, T, ext = summarise(d / "eval", got, n, 1, days_of(source))
    pr = np.where(ext["yb_pressure_frac_avg"][:, :, 0] >= 0, ext["yb_pressure_frac_avg"][:, :, 0], np.nan)
    apy = np.nanmean(ext["yb_apy"][:, :, 0], axis=0)
    tm = np.sort(ext["yb_trd_max"][:, :, 0].astype(float), axis=0)
    return {"n": len(got), "score": np.nanmedian(gm60_adj(ext["yb_apy_gm60"][:, :, 0], ext["yb_pressure_frac_avg"][:, :, 0]), axis=0),
            "mix": mask_stat(T, 65, "geocvar")[:, 0], "w25": mask_stat(T, 75, "cvar")[:, 0], "apy": apy,
            "net": np.expm1(np.log1p(apy) - 0.2 * np.nanmean(pr, axis=0)), "p99": tm[int(.99 * len(tm))],
            "s30": np.mean(tm >= 0.3, axis=0)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--name", required=True)
    ap.add_argument("--hosts", default="")
    ap.add_argument("--pyth", action="store_true")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    out = HERE / "test-set" / a.name
    names, C = settings(a.specs)
    if a.pyth:
        run_eval(out / "real-pyth", C, [0], "f4", a.hosts)
        return
    if not a.summary:
        json.dump(names, open((out.mkdir(parents=True, exist_ok=True), out)[1] / "names.json", "w"))
        for sub, ids, src in (("f4", TEST, "f4"), ("gena", list(range(2001, 2501)), "genay"), ("real", [0], "f4")):
            run_eval(out / sub, C, ids, src, a.hosts)
            print(sub, "done", flush=True)
        return
    L = [f"test set ({', '.join(a.specs)}), hold switch on, each at its own fee"]
    for sub, src, label in (("f4", "f4", f"F4 v15 {TEST[0]}-{TEST[-1]} (never used to choose)"), ("gena", "genay", "Gen A 2026 2001-2500")):
        R = stats(out / sub, len(names), src)
        L += ["", f"{label}, {R['n']} paths", f"{'':40s} {'score':>6s} {'APY':>6s} {'peg':>6s} {'net':>6s} {'mixed':>6s} "
              f"{'w25':>6s} | max TRD {'p99':>6s} {'>=30%':>6s}"]
        for j, t in enumerate(names):
            L.append(f"{t[:40]:40s} {R['score'][j]:6.2%} {R['apy'][j]:6.2%} {R['apy'][j] - R['net'][j]:6.2%} {R['net'][j]:6.2%} "
                     f"{R['mix'][j]:6.1%} {R['w25'][j]:6.1%} | {'':7s} {R['p99'][j]:6.1%} {R['s30'][j]:6.1%}")
    for sub in ("real", "real-pyth"):
        f = out / sub / "eval" / "0000.npz"
        if f.exists():
            z = np.load(f)
            L += ["", f"real 2026 tape{', Pyth feed' if 'pyth' in sub else ''}: APY, max TRD, end TRD"]
            for j, t in enumerate(names):
                L.append(f"{t[:40]:40s} {float(z['yb_apy'][j, 0]):6.2%} {float(z['yb_trd_max'][j, 0]):6.1%} "
                         f"{float(z['yb_trd_final'][j, 0]):6.1%}")
    (out / "summary.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
