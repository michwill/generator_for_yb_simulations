"""The yearly walk-forward of the hold-and-release tuning over 2020-2026 (user request, 2026-12-18).

  2020: the usual per-year fit on fresh F4 v15 paths of 2020 (the methodology so far), picked on 4000 fresh paths.
  Each year Y: the real tape over Y with Y's settings, the pool carried from the end of Y-1 (2020: a fresh pool), writing
  its state at the vote (7 days before Y ends) and at the end. Then, for Y+1: F4 v15.2 continuations of the real
  history up to the vote; on each, the vote week from the real vote state with Y's settings, then the fit of Y+1 from
  each path's own state at 1 January (the same search: the mixed metric, a smooth score floor landing near 2.5%, the
  worst 25% within live's), picked on 4000 more such paths. Y+1's settings start on the real tape from the real pool
  at the end of Y. 2026 ends with the tape (5 December 20:00).
  Alongside: the same real chain with live's settings throughout, the pool carried the same way.

Each step is skipped when its output exists, so the chain can be restarted. Results under results/walkforward/ and
the fits as results/wf-fit-<year>/; report.txt compares each year's forecast (the pick on its 4000 paths) with the
real year.

    cd yb-btc-sim && SCAN_KLINES=$HOME/data/gena-native-ext nice -n 10 .venv/bin/python \\
        scans/opt_cma/walkforward/walkforward.py --hosts blade-a10,...   [--years 2020-2026] [--gens 50]
    ... walkforward.py --report     (the table only)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OPT = HERE.parent
ROOT = OPT.parents[1]
sys.path[:0] = [str(OPT), str(OPT.parent / "lib"), str(HERE)]
RES = OPT / "results"
TAG = os.environ.get("WF_TAG", "")  # a test run's own directories (results/walkforward<TAG>, wf<TAG>-fit-<year>)
OUT = RES / f"walkforward{TAG}"
TAPE_END = 1796500800  # 2026-12-05 20:00, the end of the scans' real tape
VOTE_S = 7 * 86400
DIMS = ("rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,"
        "relev_fee,hold_gap,hold_up,A")  # A searched (user, 2026-12-18): from the second year on reached by a ramp
A_RAMP_S = 7 * 86400  # the ramp to a new year's A, from 1 January
A_LO, A_HI = 5000.0, 500000.0
START_U = ("0.700000,0.000000,0.317394,0.654313,0.473197,0.302765,0.273003,0.500000,0.305865,0.519798,0.437618,"
           "0.606912,0.682606,0.223607,0.210526")  # live with the hold at 0.1% / 5%, as the v15 searches started


def a_bounds(a_prev: float | None) -> tuple[float, float]:
    """A's search range: within 10x of the carried A (one ramp_A_gamma), inside A_LO .. A_HI."""
    if a_prev is None:
        return A_LO, A_HI
    return max(A_LO, a_prev / 10), min(A_HI, a_prev * 10)


def start_u(a_lo: float, a_hi: float, a_start: float) -> str:
    """Live with the hold at 0.1% / 5% (as the v15 searches started) and A at the carried A (no ramp)."""
    return START_U + f",{(np.log(a_start) - np.log(a_lo)) / (np.log(a_hi) - np.log(a_lo)):.6f}"


def search_args(gens: int, a_prev: float | None = None) -> list[str]:
    lo, hi = a_bounds(a_prev)
    return ["--objective", "gm60_adj", "--dims", DIMS, "--bounds", f"rpf=0.1:0.6,A={lo:g}:{hi:g}", "--fixed", "hold_enable=1",
            "--sigma0", "0.2", "--popsize", "16", "--generations", str(gens), "--mask-q", "65", "--mask-stat",
            "geocvar", "--fee-mode", "searched", "--minimize-tail", "--floor", "0.02", "--floor-soft", "0.0025",
            "--floor-a", "0.1", "--floor-lam", "10", "--tail-cap-q", "75", "--tail-cap-rel", "1",
            "--start-u", start_u(lo, hi, a_prev or 50000.0)]


def jan1(y: int) -> int:
    return int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp())


def year_end(y: int) -> int:
    return min(jan1(y + 1), TAPE_END)


def stamp() -> str:
    return time.strftime("%H:%M", time.gmtime())


def log(msg: str) -> None:
    print(f"{stamp()} {msg}", flush=True)


def py(script: str, args: list[str], env: dict, logfile: Path) -> None:
    with open(logfile, "a") as fh:
        p = subprocess.run([sys.executable, str(OPT / script), *args], cwd=ROOT, env={**os.environ, **env},
                           stdout=fh, stderr=subprocess.STDOUT)
    if p.returncode:
        raise SystemExit(f"{script} failed: see {logfile}")


def candidate(run: str) -> tuple[dict, dict]:
    """(the run's pick, live), with the same keys, as the evaluator takes them."""
    import driver as D
    import pps_trace as PT
    _, (cand, live) = PT.candidates(run, "chosen")
    cand, live = D.same_keys([cand, live])
    return cand, live


def evaluate(tag: str, cands: list[dict], wf: dict, ids: list[int], a) -> Path:
    """One generation of candidates on the walk-forward source, through the cluster (or locally)."""
    from optimize import evaluate_jobs
    d = OUT / tag
    out = d / "eval"
    if out.exists() and all((out / f"{i:04d}.npz").exists() for i in ids):
        return out
    d.mkdir(parents=True, exist_ok=True)
    gen = d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": wf}))
    got = evaluate_jobs([(gen, out, ids, "wf")], Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=900.0,
                                                           local=a.local, run=f"wf-{tag}"), d / "logs")[0]
    if len(got) < len(ids):
        raise SystemExit(f"{tag}: {len(ids) - len(got)} of {len(ids)} paths missing")
    return out


def fit(y: int, a, env: dict, prev: int | None, a_prev: float | None = None) -> str:
    """The fit of year y: on fresh F4 paths (the first year) or on continuations from the vote of the year before."""
    run = f"wf{TAG}-fit-{y}"
    rd = RES / run
    if (rd / "chosen.json").exists():
        return run
    rd.mkdir(parents=True, exist_ok=True)
    common = ["--hosts", a.hosts, "--procs", str(a.procs), "--workers", str(a.workers)] + (["--local"] if a.local else [])
    if prev is None:
        e = {**env, "SCAN_WINDOW": f"y{y}", "SCAN_F4": "v15"}
        src = ["--source", "f4", "--cache-inputs", "f4"]
    else:
        cut = year_end(prev) - VOTE_S
        wf = {"cut": cut, "T0": jan1(y), "H": (year_end(y) - jan1(y)) // 3600,
              "state_dir": str(OUT / f"vote-{prev}" / "dumps"), "state_ts": jan1(y), "a_ramp_s": A_RAMP_S}
        (rd / "wf.json").write_text(json.dumps(wf, indent=1))
        e = {**env, "SCAN_WINDOW": f"y{y}", "SCAN_F4": "v15"}
        src = ["--source", "wf", "--wf", str(rd / "wf.json"), "--cache-inputs", "wf"]
    if not (rd / "best.json").exists() or "done:" not in (rd / "driver.log").read_text(errors="ignore"):
        log(f"{run}: search")
        py("optimize.py", ["--run", run, *src, "--ids", a.search_ids, *search_args(a.gens, a_prev), *common], e,
           rd / "driver.log")
    log(f"{run}: pick on {a.val_ids}")
    py("finalists.py", ["--run", run, "--ids", a.val_ids, *common], e, rd / "finalists.log")
    return run


def real_year(y: int, label: str, cand: dict, state: Path | None, a) -> tuple[Path, Path | None]:
    """The real tape over year y with these settings, the pool from `state` (None: fresh); its end state and its vote
    state (None in 2026)."""
    vote = year_end(y) - VOTE_S if y < 2026 else None
    end_req = year_end(y) + 60  # past the last event: the end state
    wf = {"T0": jan1(y), "H": (year_end(y) - jan1(y)) // 3600, "dump_ts": ([vote] if vote else []) + [end_req],
          "dump_dir": str(OUT / f"{label}-real-{y}" / "dumps"), "a_ramp_s": A_RAMP_S}
    if state is not None:
        wf["state_file"] = str(state)
    evaluate(f"{label}-real-{y}", [cand], wf, [0], a)
    d = OUT / f"{label}-real-{y}" / "dumps"
    return d / f"0000-{end_req}.json", (d / f"0000-{vote}.json" if vote else None)


def vote_week(y: int, cand: dict, vote_state: Path, a) -> None:
    """Year y's vote week on each continuation path (search and pick paths), from the real vote state with y's
    settings; each path's state at 1 January of y + 1."""
    cut = year_end(y) - VOTE_S
    wf = {"cut": cut, "T0": cut, "H": VOTE_S // 3600, "state_file": str(vote_state), "dump_ts": [jan1(y + 1)],
          "dump_dir": str(OUT / f"vote-{y}" / "dumps")}
    from runner import parse_ids
    evaluate(f"vote-{y}", [cand], wf, parse_ids(a.search_ids) + parse_ids(a.val_ids), a)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=48)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--years", default="2020-2026")
    ap.add_argument("--gens", type=int, default=50)
    ap.add_argument("--search-ids", default="1-2000")
    ap.add_argument("--val-ids", default="6001-10000")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    y0, y1 = (int(x) for x in a.years.split("-"))
    if a.report:
        return report(y0, y1)
    OUT.mkdir(parents=True, exist_ok=True)
    env = {"SCAN_END": "1205", "SCAN_ORACLE": "binance"}
    state = state_live = None
    prev = a_prev = None
    for y in range(y0, y1 + 1):
        run = fit(y, a, env, prev, a_prev)
        cand, live = candidate(run)
        a_prev = float(cand["pool.A"])
        log(f"{y}: real year with {run}'s pick")
        state, vote_state = real_year(y, "wf", cand, state, a)
        state_live, _ = real_year(y, "live", live, state_live, a)
        if y < y1:
            log(f"{y}: vote week on the continuation paths")
            vote_week(y, cand, vote_state, a)
        prev = y
    log("walk-forward done")
    report(y0, y1)


def report(y0: int, y1: int) -> None:
    from space import FEE_KEY, PARAMS, run_candidate, use_bounds
    L = [f"Walk-forward {y0}-{y1}: each year's pick (forecast on its 4000 pick paths) against the real year (the pool carried "
         "from the year before), and live's settings on the same real chain", ""]
    hdr = (f"{'year':5s} {'pick':10s} {'A':>7s} {'fee bp':>6s} {'RPF':>5s} {'rally':>6s} | {'APY fcst mean [10-90%]':>24s} {'real':>7s} "
           f"{'pct':>4s} | {'net fcst':>8s} {'real':>7s} | {'P(TRDmax>=30%)':>14s} {'TRDmax real':>11s} {'pct':>4s} | "
           f"{'live APY':>8s} {'live net':>8s} {'live TRDmax':>11s}")
    L.append(hdr)
    for y in range(y0, y1 + 1):
        rd = RES / f"wf{TAG}-fit-{y}"
        fin = rd / "finalists-paths.npz"
        if not fin.exists() or not (OUT / f"wf-real-{y}" / "eval" / "0000.npz").exists():
            L.append(f"{y}: not done")
            continue
        z = np.load(fin, allow_pickle=True)
        names = [str(x) for x in z["names"]]
        picked = next(l[3:].split("  ")[0].split(" (search")[0].strip() for l in (rd / "finalists.txt").read_text().splitlines()
                      if l.startswith("->"))
        c = next(k for k, n in enumerate(names) if n.split(" (search")[0].strip() == picked)
        apy, trd, pr = z["apy"][:, c].astype(float), z["trd_max"][:, c].astype(float), z["pressure"][:, c].astype(float)
        net = np.expm1(np.log1p(apy) - 0.2 * pr)
        r = np.load(OUT / f"wf-real-{y}" / "eval" / "0000.npz")
        rl = np.load(OUT / f"live-real-{y}" / "eval" / "0000.npz")
        ra, rt, rp = float(r["yb_apy"][0, 0]), float(r["yb_trd_max"][0, 0]), float(r["yb_pressure_frac_avg"][0, 0])
        rnet = float(np.expm1(np.log1p(ra) - 0.2 * rp))
        la, lt, lp = float(rl["yb_apy"][0, 0]), float(rl["yb_trd_max"][0, 0]), float(rl["yb_pressure_frac_avg"][0, 0])
        cfg = json.loads((rd / "config.json").read_text())
        use_bounds(cfg.get("bounds", ""))
        p = run_candidate(cfg, json.loads((rd / "chosen.json").read_text()))
        fee, rpf, hu = p.get(FEE_KEY, np.nan), p.get(PARAMS["rpf"].key, np.nan), p.get("pool.hold_up", np.nan)
        A = p.get("pool.A", 50000.0)
        L.append(f"{y:<5d} {picked[:10]:10s} {A:7.0f} {fee * 1e4:6.0f} {rpf:5.2f} {hu:6.1%} | "
                 f"{np.mean(apy):7.1%} [{np.percentile(apy, 10):5.1%}-{np.percentile(apy, 90):5.1%}] {ra:7.1%} "
                 f"{np.mean(apy < ra):4.0%} | {np.mean(net):8.1%} {rnet:7.1%} | {np.mean(trd >= .3):14.1%} {rt:11.1%} "
                 f"{np.mean(trd < rt):4.0%} | {la:8.1%} {np.expm1(np.log1p(la) - 0.2 * lp):8.1%} {lt:11.1%}")
    (OUT / "report.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
