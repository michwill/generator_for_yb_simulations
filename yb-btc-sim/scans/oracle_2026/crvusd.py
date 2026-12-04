"""crvUSD on the live feed: is a pool that trades in crvUSD and prices its reports at the crvUSD aggregator the same as
one trading in USD with no crvUSD at all?

On chain (YBOraclizedPolicy.vy, "UNITS"), fees value the Pyth report in crvUSD at the aggregator's rate, but the
price-scale driver "counts coin0 as one USD": its target is the USD price, while price_scale is in crvUSD. The live-feed
inputs (sim/cbbtc-live-pyth-to-20261129.toml: Pyth, Binance blocks, the on-chain aggregator) run three ways:
  on-chain       as deployed: the driver reads the USD report (driver_crvusd = 0)
  driver-crvusd  the driver reads the report in crvUSD, like the fee (driver_crvusd = 1)
  crvusd-1       crvUSD fixed at 1: the tape's arbitrage price is the USD price, the aggregator 1
over two spans: 2026 (a fresh pool on 2026-01-01, as the scans' window) and live (the REPORT's run from 2025-03-24),
both to 2026-11-29, for the live policy and rate_lean (speed cap 0.32 / 1.28 %/h x reserve 0 / 0.4% / 1%).
If driver-crvusd matches crvusd-1, the crvUSD effect is the driver's unit alone.
Writes results/crvusd.npz and prints the table. Scratch: $SYNTH_SCRATCH or /tmp.

usage: uv run python scans/oracle_2026/crvusd.py
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import GATE_KEY, RATE_KEY, RATE_LEAN, RESERVE_KEY, ROOT, WIN, Grid, ScanSpec  # noqa: E402
from runner import EVALUATOR, FXOPT_CMD  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402

SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-crvusd"
CONFIG = ROOT / "sim/cbbtc-live-pyth-to-20261129.toml"
TAPE = ROOT / "data/extended/btc-tape-20250324-20261129.npz"
GROUPS = {"live": (None, Grid(RESERVE_KEY, [0.0], GATE_KEY, [0.0042])),
          "rate": (RATE_LEAN, Grid(RESERVE_KEY, [0.0, 0.004, 0.01], RATE_KEY, [0.0032, 0.0128]))}
VARIANTS = ["on-chain", "driver-crvusd", "crvusd-1"]
SPANS = {"2026": WIN.T0, "live": None}
KEYS = ["yb_apy_par", "yb_trd_log_avg", "yb_pressure_frac_avg", "yb_external_growth_eth",
        "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "avg_rel_price_diff", "n_rebalances", "apy"]


def label(group, k):
    if group == "live":
        return "live report_lean"
    g = GROUPS[group][1]
    i, j = divmod(k, len(g.y))
    return f"rate_lean {g.y[j] * 100:g}%/h, reserve {g.x[i]:.1%}"


def config_text(variant: str, start: int | None, work: Path) -> str:
    text = CONFIG.read_text().replace('"../', f'"{ROOT}/')
    if start is not None:
        text = "\n".join(f"start_time = {start}" if ln.startswith("start_time") else ln for ln in text.splitlines())
    if variant == "driver-crvusd":
        assert "driver_crvusd = 0" in text
        text = text.replace("driver_crvusd = 0", "driver_crvusd = 1")
    if variant == "crvusd-1":
        z = dict(np.load(TAPE))
        z["arb_price"] = z["price"][:, 1].copy()
        for key in ("oracle_live", "oracle_cached"):
            z[key] = np.ones_like(z[key])
        tape = work / "tape-crvusd1.npz"
        if not tape.exists():
            np.savez(tape, **z)
        text = text.replace(str(TAPE), str(tape))
    return text


def span_days(text: str) -> float:
    get = lambda key: int(next(ln for ln in text.splitlines() if ln.startswith(key)).split("=")[1].split("#")[0])  # noqa: E731
    return (get("end_time") - get("start_time")) / 86400


def main():
    out, rows = {}, []
    for span, start in SPANS.items():
        for variant in VARIANTS:
            work = SCRATCH / f"{span}-{variant}"
            work.mkdir(parents=True, exist_ok=True)
            text = config_text(variant, start, work)
            days = span_days(text)
            for group, (policy, grid) in GROUPS.items():
                spec = ScanSpec(HERE, f"crvusd-{group}", {"g": grid}, default="g", policy=policy)
                cfg = work / f"{group}.toml"
                cfg.write_text(spec.adapt(text, workers=7, evaluator=spec.evaluator or EVALUATOR))
                run_dir = work / f"run-{group}"
                subprocess.run(["rm", "-rf", str(run_dir)], check=True)
                subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(run_dir)], check=True,
                               capture_output=True, env={**os.environ, "MPLBACKEND": "Agg"})
                m = load_run(run_dir)
                for k in range(len(grid.x) * len(grid.y)):
                    v = {key: float(np.asarray(m[key], dtype=float)[k]) for key in KEYS}
                    out[f"{span}|{variant}|{label(group, k)}"] = np.array([v[key] for key in KEYS])
                    rows.append((span, label(group, k), variant, days, v))
            print("done", span, variant, flush=True)
    np.savez(HERE / "results/crvusd.npz", keys=np.array(KEYS), **out)
    print(f"\n{'span':5s} {'policy':34s} {'variant':14s} {'LP APY':>7} {'par':>7} {'TRD+p':>7} {'market':>7} "
          f"{'max DD':>7} {'7d gap':>7} {'avg gap':>7} {'rebal':>7}")
    for span, lab in dict.fromkeys((r[0], r[1]) for r in rows):
        for _, _, variant, days, v in (r for r in rows if (r[0], r[1]) == (span, lab)):
            trd = np.expm1(np.log1p(v["yb_apy_par"]) + v["yb_trd_log_avg"] * 365 / days - 0.2 * v["yb_pressure_frac_avg"])
            g = v["yb_external_growth_eth"]
            mkt = np.expm1(np.log(g) * 365 / days) if g > 0 else -1
            print(f"{span:5s} {lab:34s} {variant:14s} {v['apy']:7.2%} {v['yb_apy_par']:7.2%} {trd:7.2%} {mkt:7.2%} "
                  f"{v['yb_external_max_drawdown_hourly']:7.1%} {v['max_7d_rel_price_diff']:7.1%} "
                  f"{v['avg_rel_price_diff']:7.2%} {v['n_rebalances']:7.0f}")


if __name__ == "__main__":
    main()
