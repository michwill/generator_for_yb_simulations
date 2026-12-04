"""The oracle offset: which way, how big, fee or driver, and on a rising year. The real 2026 tape (Binance BTCUSDT 1 s,
crvUSD = 1); the oracle feed is the tape's own series times a constant exp(a), so the report sits a bp above (a > 0) or
below (a < 0) the price arbitrageurs trade at. Live policy, and rate_lean 1.28%/h with no reserve (the same fee, another
driver).

The fee and the driver are split with the tape rate oracle (constant q = exp(b)): the fee reads the report over q, the
driver the report itself (or over q with driver_crvusd), and the YieldBasis LP oracle reads the aggregator q. So
  fee only     a = 0, b = -x        fee  exp(x), driver 1,       aggregator exp(-x)
  driver only  a = x, b = x         fee  1,      driver exp(x),  aggregator exp(x)
  aggregator   a = x, b = x, driver_crvusd   fee 1, driver 1, aggregator exp(x): the control for the aggregator
Mirrored: the same tape upside down in log price (2 ln p0 - ln p): 2026's 32% fall becomes a 47% rise.
Base fee: no offset, the live policy with a higher base fee (is the offset only a higher fee on one side?).

Writes results/offset.npz and prints the table. Scratch: $SYNTH_SCRATCH or /tmp/yb-offset (inputs deleted after each run).

--actions name,name: rerun those scenarios (live policy) with every swap logged (fxopt shiftclick --actions) and split
the swaps by direction: count, volume, fee paid, the arbitrageur's profit, and how far the pool was from the market when
the swap began; results/offset-actions.npz.

usage: uv run python scans/oracle_2026/offset.py [--procs 6] [--only name,name] [--actions 0,-6,+6]
"""

import argparse
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import GATE_KEY, RATE_KEY, RATE_LEAN, RESERVE_KEY, ROOT, WIN, Grid, Library, ScanSpec, config_for, write_inputs  # noqa: E402
from runner import EVALUATOR, FXOPT_CMD  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402

SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-offset"
GROUPS = {"live": (None, Grid(RESERVE_KEY, [0.0], GATE_KEY, [0.0042])),
          "rate": (RATE_LEAN, Grid(RESERVE_KEY, [0.0], RATE_KEY, [0.0128]))}
KEYS = ["yb_apy_par", "yb_trd_log_avg", "yb_pressure_frac_avg", "yb_external_growth_eth",
        "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "avg_rel_price_diff", "n_rebalances", "apy",
        "xcp_growth_apy", "tw_avg_pool_fee"]
# name: (mirrored, a in bp, b in bp, driver_crvusd, base fee or None, groups)
SCEN = {f"{x:+d}" if x else "0": (False, x, 0, 0, None, ("live", "rate")) for x in (-12, -6, -3, -1, 0, 1, 3, 6, 12)}
SCEN |= {"fee -6": (False, 0, 6, 0, None, ("live", "rate")), "fee +6": (False, 0, -6, 0, None, ("live", "rate")),
         "driver -6": (False, -6, -6, 0, None, ("live", "rate")), "driver +6": (False, 6, 6, 0, None, ("live", "rate")),
         "aggregator -6": (False, -6, -6, 1, None, ("live",)), "aggregator +6": (False, 6, 6, 1, None, ("live",)),
         "mirror 0": (True, 0, 0, 0, None, ("live", "rate")), "mirror -6": (True, -6, 0, 0, None, ("live", "rate")),
         "mirror +6": (True, 6, 0, 0, None, ("live", "rate")),
         "mirror fee -6": (True, 0, 6, 0, None, ("live",)), "mirror fee +6": (True, 0, -6, 0, None, ("live",)),
         "base 45 bp": (False, 0, 0, 0, 0.0045, ("live",)), "base 70 bp": (False, 0, 0, 0, 0.0070, ("live",))}
L = None  # the real series, loaded once before the workers fork


def run(name: str, keep: bool = False) -> dict:
    mirrored, a, b, crv, base, groups = SCEN[name]
    if keep:
        groups = ("live",)
    S = 2 * L[0] - L if mirrored else L
    work = SCRATCH / name.replace(" ", "_")
    shutil.rmtree(work, ignore_errors=True)
    tape, feed, template = write_inputs(WIN, S, work / "inputs", oracle=S + a * 1e-4 if a else None)
    if b:
        z = dict(np.load(tape))
        for key in ("oracle_live", "oracle_cached"):
            z[key] = np.full_like(z[key], np.exp(b * 1e-4))
        np.savez(tape, **z)
    text = config_for(WIN, tape, feed, template, f"offset-{work.name}")
    if crv:
        assert "driver_crvusd = 0" in text
        text = text.replace("driver_crvusd = 0", "driver_crvusd = 1")
    out = {}
    for group in groups:
        policy, grid = GROUPS[group]
        t = text
        if base is not None:
            assert "policy_params = [0.003, " in t
            t = t.replace("policy_params = [0.003, ", f"policy_params = [{base}, ")
        spec = ScanSpec(HERE, f"offset-{group}", {"g": grid}, default="g", policy=policy)
        cfg = work / f"{group}.toml"
        cfg.write_text(spec.adapt(t, workers=1, evaluator=spec.evaluator or EVALUATOR))
        run_dir = work / f"run-{group}"
        subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(run_dir)], check=True, capture_output=True,
                       env={**os.environ, "MPLBACKEND": "Agg"})
        m = load_run(run_dir)
        out[group] = np.array([float(np.asarray(m[key], dtype=float)[0]) for key in KEYS])
    if not keep:
        shutil.rmtree(work, ignore_errors=True)
    return {"name": name, **out}


ACTION_KEYS = ["swaps", "volume_usd", "fee_usd", "fee_rate_bp", "arb_profit_usd", "gap_median_bp", "gap_p90_bp"]


def actions(name: str) -> dict:
    """The swaps of scenario `name` (live policy) split by direction: 0 = crvUSD in (the arbitrageur buys BTC, the pool
    price rises), 1 = BTC in (it sells BTC, the price falls). The gap is |pool price before / market - 1| in bp."""
    run(name, keep=True)
    work = SCRATCH / name.replace(" ", "_")
    out_dir = work / "actions"
    subprocess.run(FXOPT_CMD + ["shiftclick", str(work / "run-live"), "--ordinal", "0", "--output", str(out_dir),
                                "--trace-interval", "1000000", "--actions"], capture_output=True,
                   env={**os.environ, "MPLBACKEND": "Agg"})  # it fails at its plot, after writing the logs
    import json
    rows = [r for r in json.loads(next(out_dir.glob("*.actions.json")).read_text()) if r["type"] == "exchange"]
    i = np.array([r["i"] for r in rows])
    p = np.array([r["p_cex"] for r in rows])
    vol = np.array([r["dx"] for r in rows]) * np.where(i == 0, 1.0, p)
    fee = np.array([r["fee_tokens"] for r in rows]) * np.where(i == 0, p, 1.0)  # in the output coin
    profit = np.array([r["profit_coin0"] for r in rows])
    gap = np.abs(np.array([r["p_pool_before"] for r in rows]) / p - 1) * 1e4
    res = {}
    for d in (0, 1):
        m = i == d
        res[d] = np.array([m.sum(), vol[m].sum(), fee[m].sum(), fee[m].sum() / vol[m].sum() * 1e4, profit[m].sum(),
                           np.median(gap[m]), np.percentile(gap[m], 90)])
    shutil.rmtree(work, ignore_errors=True)
    return {"name": name, **res}


def action_table(res: dict) -> None:
    print(f"\n{'oracle':10s} {'direction':22s} {'swaps':>7} {'volume $M':>10} {'fees $k':>8} {'fee bp':>7} "
          f"{'arb profit $k':>14} {'gap median':>11} {'gap p90':>8}")
    for name in SCEN:
        for d, lab in ((0, "buys BTC (price up)"), (1, "sells BTC (price down)")):
            v = res.get(f"{name}|{d}")
            if v is None:
                continue
            print(f"{name:10s} {lab:22s} {v[0]:7.0f} {v[1] / 1e6:10.1f} {v[2] / 1e3:8.1f} {v[3]:7.1f} {v[4] / 1e3:14.1f} "
                  f"{v[5]:9.1f}bp {v[6]:6.1f}bp")


def table(res: dict) -> None:
    days = WIN.H / 24
    k = {key: i for i, key in enumerate(KEYS)}
    print(f"\n{'policy':18s} {'oracle':14s} {'LP APY':>7} {'xcp':>7} {'fee':>6} {'par':>7} {'TRD+p':>7} {'market':>7} "
          f"{'max DD':>7} {'7d gap':>7} {'avg gap':>7} {'rebal':>7}")
    for group, lab in (("live", "live report_lean"), ("rate", "rate_lean 1.28%/h")):
        for name in SCEN:
            key = f"{name}|{group}"
            if key not in res:
                continue
            v = res[key]
            trd = np.expm1(np.log1p(v[k["yb_apy_par"]]) + v[k["yb_trd_log_avg"]] * 365 / days
                           - 0.2 * v[k["yb_pressure_frac_avg"]])
            g = v[k["yb_external_growth_eth"]]
            mkt = np.expm1(np.log(g) * 365 / days) if g > 0 else -1
            print(f"{lab:18s} {name:14s} {v[k['apy']]:7.2%} {v[k['xcp_growth_apy']]:7.2%} {v[k['tw_avg_pool_fee']] * 1e4:6.1f} "
                  f"{v[k['yb_apy_par']]:7.2%} {trd:7.2%} {mkt:7.2%} {v[k['yb_external_max_drawdown_hourly']]:7.1%} "
                  f"{v[k['max_7d_rel_price_diff']]:7.1%} {v[k['avg_rel_price_diff']]:7.2%} {v[k['n_rebalances']]:7.0f}")
        print()


def main():
    global L
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--only", default="")
    ap.add_argument("--table", action="store_true", help="print the table from results/offset.npz")
    ap.add_argument("--actions", default="", help="scenarios to rerun with every swap logged")
    args = ap.parse_args()
    if args.actions:
        L = Library.load(WIN).L
        path = HERE / "results/offset-actions.npz"
        res = {k: v for k, v in np.load(path).items() if k != "keys"} if path.exists() else {}
        with mp.get_context("fork").Pool(args.procs) as pool:
            for r in pool.imap_unordered(actions, args.actions.split(",")):
                res |= {f"{r['name']}|{d}": r[d] for d in (0, 1)}
                np.savez(path, keys=np.array(ACTION_KEYS), **res)
        action_table(res)
        return
    path = HERE / "results/offset.npz"
    res = {k: v for k, v in np.load(path).items() if k != "keys"} if path.exists() else {}
    if not args.table:
        L = Library.load(WIN).L
        names = args.only.split(",") if args.only else list(SCEN)
        with mp.get_context("fork").Pool(args.procs) as pool:
            for r in pool.imap_unordered(run, names):
                for group in ("live", "rate"):
                    if group in r:
                        res[f"{r['name']}|{group}"] = r[group]
                np.savez(path, keys=np.array(KEYS), **res)
                print("done", r["name"], flush=True)
    table(res)


if __name__ == "__main__":
    main()
