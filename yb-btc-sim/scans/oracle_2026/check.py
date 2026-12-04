"""Which oracle feed: the real 2026 tape (Binance BTCUSDT 1 s, crvUSD = 1) run with four oracle feeds, for the live
policy and rate_lean (speed cap 0.32 / 1.28 %/h x reserve 0 / 0.4% / 1%):
  binance    the tape's own series (what every scan so far used)
  pyth       the real Pyth feed (to 2026-11-08; the file's Binance-based extension after)
  synthetic  pyth_filter of the Binance series: how Pyth's aggregation follows it, nothing added
  synth-6bp  the same less Pyth's median level against BTCUSDT, 5.84 bp (USD against USDT): a diagnostic only
Writes results/check.npz and prints the table. Scratch (inputs, runs; ~1.5 GB): $SYNTH_SCRATCH or /tmp.

usage: uv run python scans/oracle_2026/check.py
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import (GATE_KEY, RATE_KEY, RATE_LEAN, RESERVE_KEY, ROOT, WIN, Grid, Library, ScanSpec,  # noqa: E402
                      config_for, write_inputs)
from runner import EVALUATOR, FXOPT_CMD  # noqa: E402
from windows import pyth_filter, pyth_log  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402

SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-oracle"
GROUPS = {"live": (None, Grid(RESERVE_KEY, [0.0], GATE_KEY, [0.0042])),
          "rate": (RATE_LEAN, Grid(RESERVE_KEY, [0.0, 0.004, 0.01], RATE_KEY, [0.0032, 0.0128]))}
KEYS = ["yb_apy_par", "yb_trd_log_avg", "yb_pressure_frac_avg", "yb_external_growth_eth",
        "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "avg_rel_price_diff", "n_rebalances", "apy"]


def label(group, k):
    if group == "live":
        return "live report_lean"
    g = GROUPS[group][1]
    i, j = divmod(k, len(g.y))
    return f"rate_lean {g.y[j] * 100:g}%/h, reserve {g.x[i]:.1%}"


def main():
    lib = Library.load(WIN)
    real = pyth_log(WIN.T0, WIN.nsec + 1)
    syn = pyth_filter(lib.L)
    oracles = {"binance": None, "pyth": np.where(np.isfinite(real), real, syn), "synthetic": syn,
               "synth-6bp": syn - 5.84e-4}
    out, rows = {}, []
    for name, oracle in oracles.items():
        work = SCRATCH / name
        tape, feed, template = write_inputs(WIN, lib.L, work / "inputs", oracle=oracle)
        text = config_for(WIN, tape, feed, template, f"oracle-{name}")
        for group, (policy, grid) in GROUPS.items():
            spec = ScanSpec(HERE, f"oracle-{group}", {"g": grid}, default="g", policy=policy)
            cfg = work / f"{group}.toml"
            cfg.write_text(spec.adapt(text, workers=7, evaluator=spec.evaluator or EVALUATOR))
            run_dir = work / f"run-{group}"
            subprocess.run(["rm", "-rf", str(run_dir)], check=True)
            subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(run_dir)], check=True, capture_output=True,
                           env={**os.environ, "MPLBACKEND": "Agg"})
            m = load_run(run_dir)
            for k in range(len(grid.x) * len(grid.y)):
                v = {key: float(np.asarray(m[key], dtype=float)[k]) for key in KEYS}
                out[f"{name}|{label(group, k)}"] = np.array([v[key] for key in KEYS])
                rows.append((label(group, k), name, v))
        print("done", name, flush=True)
    np.savez(HERE / "results/check.npz", keys=np.array(KEYS), **out)
    days = WIN.H / 24
    print(f"\n{'policy':34s} {'oracle':10s} {'LP APY':>7} {'par':>7} {'TRD+p':>7} {'market':>7} {'max DD':>7} {'7d gap':>7} {'avg gap':>7} {'rebal':>7}")
    for lab in dict.fromkeys(r[0] for r in rows):
        for _, name, v in (r for r in rows if r[0] == lab):
            trd = np.expm1(np.log1p(v["yb_apy_par"]) + v["yb_trd_log_avg"] * 365 / days - 0.2 * v["yb_pressure_frac_avg"])
            g = v["yb_external_growth_eth"]
            mkt = np.expm1(np.log(g) * 365 / days) if g > 0 else -1
            print(f"{lab:34s} {name:10s} {v['apy']:7.2%} {v['yb_apy_par']:7.2%} {trd:7.2%} {mkt:7.2%} "
                  f"{v['yb_external_max_drawdown_hourly']:7.1%} {v['max_7d_rel_price_diff']:7.1%} "
                  f"{v['avg_rel_price_diff']:7.2%} {v['n_rebalances']:7.0f}")


if __name__ == "__main__":
    main()
