"""How often redemption value is lost entirely, anywhere on the path, for a set of hand-picked settings: the share of
paths whose highest TRD (yb_trd_max, 1 - redemption / pricePerShare at its worst moment) reaches --trd (default 1: the
redemption value gone), on F4 and same-year Generator A paths of a calendar year (SCAN_WINDOW=y<year>), each setting
at its own base fee. A feasibility check for a hard cap on total loss (optimize.py --loss-cap).

Settings: live and live with one lever moved (donation, a static lower RPF, faster steps), f4-drv's best and the same
with live's EMAs and trend gate and/or more donation. Every candidate carries the same keys (live's, overridden).

  SCAN_WINDOW=y2026 SCAN_KLINES=~/data/gena-native-ext python scans/opt_cma/loss_probe.py --f4 1001-2000 \\
      --gena 1-1000 --hosts ... -> results/loss-probe/loss-probe-<window>.txt
"""
from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import driver as D  # noqa: E402
from gridscan import WINDOW  # noqa: E402
from heatmap import point  # noqa: E402
from optimize import days_of, evaluate, summarise  # noqa: E402
from space import (FEE_KEY, LIVE_FEE, gm60_adj, mask_stat, run_candidate, run_live, use_bounds)  # noqa: E402

OUT = HERE / "results" / "loss-probe"
EMA_LIVE = {"policy_params.4": 7200.0, "policy_params.5": 18000.0, "policy_params.6": 0.0042}


def settings() -> tuple[list[str], list[dict]]:
    cfg = json.loads((HERE / "results/f4c-drv/config.json").read_text())  # its keys: dims and fixed values
    use_bounds(cfg.get("bounds", ""))
    live = {**run_live(cfg), **D.OFF, FEE_KEY: LIVE_FEE}
    rd = HERE / "results/f4-drv"
    c2 = json.loads((rd / "config.json").read_text())
    b = json.loads((rd / "best.json").read_text())["best"]
    p = b["params"]
    drv = {**run_candidate(c2, point(rd, "best")), **D.OFF,
           **D.drv(p[D.RPF], p["pool.hot_rpf"], p["pool.regime_hot"], **{D.DON: p.get(D.DON, 0.0), FEE_KEY: b["fee"]})}
    drv = {k: drv[k] for k in live}  # the same keys as live
    rows = [("live (static RPF 0.45, donation 0.55%, 30 bp)", {}),
            ("live, donation 1.5%", {D.DON: 0.015}),
            ("live, donation 3%", {D.DON: 0.03}),
            ("live, static RPF 0.30", {D.RPF: 0.30}),
            ("live, static RPF 0.15", {D.RPF: 0.15}),
            ("live, steps 1% (pool cap 2%)", {"policy_params.7": 0.01, "pool.adjustment_step_max": 0.02}),
            ("live, RPF 0.30, donation 1.5%", {D.RPF: 0.30, D.DON: 0.015}),
            ("f4-drv best (0.37 / 0.70 at 2.21x, 47.6 bp)", drv),
            ("f4-drv best, live EMAs and trend gate", {**drv, **EMA_LIVE}),
            ("f4-drv best, donation 1.5%", {**drv, D.DON: 0.015}),
            ("f4-drv best, live EMAs, donation 1.5%", {**drv, **EMA_LIVE, D.DON: 0.015}),
            ("f4-drv best, live EMAs and steps", {**drv, **EMA_LIVE, "policy_params.7": 0.003,
                                                  "pool.adjustment_step_max": 0.006})]
    return [n for n, _ in rows], [{**live, **o} for _, o in rows]


def run_source(src: str, ids: list[int], names: list[str], cands: list[dict], args, trd: float) -> list[dict]:
    work = OUT / f"work-{WINDOW}-{src}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    gen = work / "gen.json"
    gen.write_text(json.dumps({"source": src, "candidates": cands, "fees": []}))
    args.source = src
    got = evaluate(gen, work / "eval", ids, args, work / "logs")
    A, T, ext = summarise(work / "eval", got, len(cands), 1, days_of(src))
    Q = mask_stat(T, 90.0, "cvar")
    out = []
    for c in range(len(cands)):
        m = ext["yb_trd_max"][:, c, 0].astype(float)
        m = m[m >= 0]
        g = gm60_adj(ext["yb_apy_gm60"][:, c, 0].astype(float), ext["yb_pressure_frac_avg"][:, c, 0].astype(float))
        out.append({"total": float(np.mean(m >= trd)), "p50": float(np.mean(m >= 0.5)), "tail": float(Q[c, 0]),
                    "score": float(np.nanmedian(g)), "apy": float(np.nanmean(ext["yb_apy"][:, c, 0])), "n": int(len(m))})
    shutil.rmtree(work, ignore_errors=True)
    return out


def main() -> None:
    from runner import parse_ids
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--f4", default="1001-2000")
    ap.add_argument("--gena", default="1-1000")
    ap.add_argument("--trd", type=float, default=1.0)
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--workers", type=int, default=112)
    ap.add_argument("--stall", type=float, default=900.0)
    ap.add_argument("--local", action="store_true")
    args = ap.parse_args()
    names, cands = settings()
    res = {"f4": run_source("f4", parse_ids(args.f4), names, cands, args, args.trd),
           "genay": run_source("genay", parse_ids(args.gena), names, cands, args, args.trd)}
    lines = [f"Total redemption loss (highest TRD >= {args.trd:.0%} anywhere on the path), {WINDOW}: share of paths; "
             f"peak TRD >= 50%; the weekly tail (worst-10% mean of each path's worst week); score (median gm60 less "
             f"the peg expense) and mean APY at fundamental value, each setting at its own fee", "",
             f"{'setting':46s} | {'F4: total':>9s} {'>=50%':>6s} {'tail':>6s} {'score':>6s} {'APY':>6s} | "
             f"{'Gen A: total':>12s} {'>=50%':>6s} {'tail':>6s} {'score':>6s} {'APY':>6s}"]
    for c, n in enumerate(names):
        f, g = res["f4"][c], res["genay"][c]
        lines.append(f"{n:46s} | {f['total']:9.1%} {f['p50']:6.1%} {f['tail']:6.1%} {f['score']:6.2%} {f['apy']:6.2%} | "
                     f"{g['total']:12.1%} {g['p50']:6.1%} {g['tail']:6.1%} {g['score']:6.2%} {g['apy']:6.2%}")
    lines.append(f"\npaths: F4 {res['f4'][0]['n']}, Generator A {res['genay'][0]['n']}")
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"loss-probe-{WINDOW}.txt"
    out.write_text("\n".join(lines) + "\n")
    (OUT / f"loss-probe-{WINDOW}.json").write_text(json.dumps({"names": names, **res}))
    print(out.read_text())


if __name__ == "__main__":
    main()
