"""Is the fitting tape's low stress a property of the live parameters or of the tape? cbBTC on the real finalist tape
(2025-03-24 .. 2026-11-08, Pyth feed, Binance tape, real crvUSD), for the live parameters and nearby ones, from a few
start dates; and once with crvUSD = 1.

Candidates (all in one fxopt grid per start, a single axis of parameter dicts):
  live          the live cbBTC parameters (sim/cbbtc-live-pyth.toml)
  one-at-a-time each of 14 parameters at x0.8, x0.9, x1.1, x1.25 (capture: -0.10, -0.05, +0.05, +0.10), others live
  cloud         64 points with every parameter perturbed at once, log-uniform within +-15% (capture +-0.04)
Starts: 0, 1, 2, 3, 5, 7 days after 2025-03-24 with the real crvUSD columns, and day 0 with crvUSD = 1.

usage: SYNTH_SCRATCH=... uv run python synth/param_neighbourhood.py [--test]
       -> results/param_neighbourhood.jsonl (one row per candidate and start)
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from show import load_run  # noqa: E402
from start_shift import FEED, FXOPT, POOL_USD, ROOT, T0, TAPE, TEMPLATE, par_tape  # noqa: E402

POLICY = ["base_fee", "capture", "fallback_fee", "relax_time_s", "fast_half_life_s", "slow_half_life_s", "trend_gate",
          "step_cap", "report_lifetime_s"]
LIVE_POLICY = [0.003, 0.875, 0.02, 90.0, 7200.0, 18000.0, 0.0042, 0.003, 5400.0]
LIVE_POOL = {"pool.donation_apy": 0.0055, "pool.reserved_profit_fraction": 0.45, "pool.adjustment_step_max": 0.006,
             "pool.ma_time": 865, "pool.run.yb_releverage_fee": 0.018}
NAMES = {f"policy_params.{i}": n for i, n in enumerate(POLICY)} | {k: k.split(".")[-1] for k in LIVE_POOL}
LIVE = {f"policy_params.{i}": v for i, v in enumerate(LIVE_POLICY)} | LIVE_POOL
STARTS = [(0, "real"), (1, "real"), (2, "real"), (3, "real"), (5, "real"), (7, "real"), (0, "par")]
KEYS = ["yb_apy_par", "max_7d_rel_price_diff", "yb_external_max_drawdown_hourly", "yb_apy_gm60_worst", "n_rebalances",
        "xcp_growth_apy"]
WORK = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-btc-param-neighbourhood"


def clean(key, value):
    if key == "pool.ma_time":
        return int(round(value))
    return float(value)


def candidates(test=False):
    out = [("live", "", 1.0, dict(LIVE))]
    if test:
        out.append(("one", "trend_gate", 1.25, LIVE | {"policy_params.6": 0.0042 * 1.25}))
        out.append(("one", "yb_releverage_fee", 1.25, LIVE | {"pool.run.yb_releverage_fee": 0.018 * 1.25}))
        out.append(("one", "donation_apy", 1.25, LIVE | {"pool.donation_apy": 0.0055 * 1.25}))
        return out
    for key, v in LIVE.items():
        for m, d in zip((0.8, 0.9, 1.1, 1.25), (-0.10, -0.05, 0.05, 0.10)):
            nv = v + d if key == "policy_params.1" else v * m
            out.append(("one", NAMES[key], d if key == "policy_params.1" else m, LIVE | {key: clean(key, nv)}))
    rng = np.random.default_rng(20261201)
    for _ in range(64):
        c = {}
        for key, v in LIVE.items():
            if key == "policy_params.1":
                c[key] = v + rng.uniform(-0.04, 0.04)
            else:
                c[key] = clean(key, v * np.exp(rng.uniform(np.log(1 / 1.15), np.log(1.15))))
        out.append(("cloud", "", 0.0, c))
    return out


def toml_value(d):
    return "{ " + ", ".join(f'"{k}" = {v!r}' for k, v in d.items()) + " }"


def run_start(days, crv, cands, tapes, ts, px, workers):
    start = T0 + 86400 * days
    p0 = float(px[np.searchsorted(ts, start, side="right") - 1])
    work = WORK / f"{days}-{crv}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    t = json.loads(TEMPLATE.read_text())
    pool = t["pools"][0]
    pool["pool"]["initial_price"] = str(int(round(p0 * 1e18)))
    pool["pool"]["initial_liquidity"] = [str(int(POOL_USD * 1e18)), str(int(round(POOL_USD / p0 * 1e18)))]
    pool["pool"]["start_timestamp"] = str(start - 5)
    (work / "template.json").write_text(json.dumps(t, indent=2))
    text = (ROOT / "sim/cbbtc-live-pyth.toml").read_text().replace('"../curve-fx-sim/', f'"{ROOT}/curve-fx-sim/')
    lines = []
    for line in text.splitlines():
        key = line.split("=")[0].strip()
        line = {"block_tape": f'block_tape = "{tapes[crv]}"', "price_feed": f'price_feed = "{FEED}"',
                "template": f'template = "{work / "template.json"}"', "start_time": f"start_time = {start}",
                "batch_size": "batch_size = 4", "workers": f"workers = {workers}"}.get(key, line)
        lines.append(line)
    lines += ["", "[candidate.axes]", "cand = [" + ", ".join(toml_value(c[3]) for c in cands) + "]"]
    (work / "grid.toml").write_text("\n".join(lines) + "\n")
    proc = subprocess.run(["uv", "run", "--project", str(FXOPT), "--no-sync", "fxopt", "run", str(work / "grid.toml"),
                           "--output", str(work / "run")], capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-1500:] + proc.stderr[-2500:])
    m = load_run(work / "run")
    assert len(m["yb_apy_par"]) == len(cands), (len(m["yb_apy_par"]), len(cands))
    rows = []
    for i, (kind, param, mult, c) in enumerate(cands):
        rows.append({"start_days": days, "crvusd": crv, "kind": kind, "param": param, "mult": mult, "i": i,
                     "params": {NAMES[k]: v for k, v in c.items()}, "status": int(m["status"][i]),
                     **{k: float(m[k][i]) for k in KEYS}})
    shutil.rmtree(work, ignore_errors=True)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    tapes = {"real": TAPE, "par": par_tape(WORK / "tape-par.npz")}
    with np.load(FEED) as z:
        ts, px = z["ts"], z["price"]
    cands = candidates(args.test)
    starts = STARTS[:1] if args.test else STARTS
    rows = []
    for days, crv in starts:
        r = run_start(days, crv, cands, tapes, ts, px, args.workers)
        rows += r
        live = r[0]
        dd = np.array([x["yb_external_max_drawdown_hourly"] for x in r])
        print(f"start +{days} d, crvUSD {crv}: live dd {live['yb_external_max_drawdown_hourly']:.1%} gap "
              f"{live['max_7d_rel_price_diff']:.1%} yb {live['yb_apy_par']:.2%} | all {len(r)}: dd median "
              f"{np.median(dd):.1%}, share <= 3% {np.mean(dd <= 0.03):.0%}", flush=True)
        if args.test:
            for x in r:
                print("  ", x["kind"], x["param"], x["mult"], {k: round(x[k], 4) for k in KEYS})
    out = ROOT / ("results/param_neighbourhood-test.jsonl" if args.test else "results/param_neighbourhood.jsonl")
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("wrote", out)


if __name__ == "__main__":
    main()
