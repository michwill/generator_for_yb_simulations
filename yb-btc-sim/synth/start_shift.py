"""How robust is the real tape's result to where the run starts? cbBTC (live parameters) on the real finalist tape
(Pyth feed, Binance tape), started 0 .. 28 days after 2025-03-24 and run to 2026-11-08, with the real crvUSD columns
and with crvUSD = 1 (as downscale.write_inputs(crvusd_par=True) writes them). The pool template is moved to each start
(opening price from the feed, the same $69.6M), as synth/windows.py does.

usage: uv run python synth/start_shift.py      -> results/start_shift.jsonl and a printed table
"""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FXOPT = ROOT / "curve-fx-sim/curve-fx-optimization"
DATA = FXOPT / "data/market"
TAPE = DATA / "binance/spot/blocks-20250324-d25-20261109/btc-d22-blocks-20250324-20261109.npz"
FEED = DATA / "pyth/btcusd-20261109/reports-20250324-20261109.npz"
TEMPLATE = FXOPT / "configs/templates/btcusd-yb-wbtc-live-20250324.json"
POOL_USD = 34_819_959.0
T0 = 1742774400
SHIFT_DAYS = [0, 1, 2, 3, 4, 5, 7, 10, 14, 21, 28]
KEYS = ["yb_apy_par", "max_7d_rel_price_diff", "yb_external_max_drawdown_hourly", "yb_apy_gm60_worst", "n_rebalances",
        "xcp_growth_apy"]
WORK = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-btc-start-shift"


def par_tape(out: Path) -> Path:
    with np.load(TAPE) as z:
        t = {k: z[k] for k in z.files}
    n = t["price"].shape[0]
    t.update(arb_price=t["price"][:, 1].copy(), oracle_live=np.ones(n), oracle_cached=np.ones(n),
             oracle_cached_ts=(int(t["t0"]) + 12 * np.arange(n)).astype(np.float64))
    np.savez(out, **t)
    return out


def run(start: int, tape: Path, p0: float, tag: str) -> dict:
    work = WORK / tag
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
        line = {"block_tape": f'block_tape = "{tape}"', "price_feed": f'price_feed = "{FEED}"',
                "template": f'template = "{work / "template.json"}"', "start_time": f"start_time = {start}"}.get(key, line)
        lines.append(line)
    (work / "cbbtc.toml").write_text("\n".join(lines) + "\n")
    proc = subprocess.run(["uv", "run", "--project", str(FXOPT), "--no-sync", "fxopt", "run", str(work / "cbbtc.toml"),
                           "--output", str(work / "run")], capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:])
    names = json.loads((work / "run/run.json").read_text())["metric_names"]
    with np.load(work / "run/results.npz") as z:
        m = {n: float(z[f"metric_{i:04d}_00000000"][0]) for i, n in enumerate(names)}
    shutil.rmtree(work, ignore_errors=True)
    return {k: m[k] for k in KEYS}


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    tapes = {"real crvUSD": TAPE, "crvUSD = 1": par_tape(WORK / "tape-par.npz")}
    with np.load(FEED) as z:
        ts, px = z["ts"], z["price"]
    rows = []
    for days in SHIFT_DAYS:
        start = T0 + 86400 * days
        p0 = float(px[np.searchsorted(ts, start, side="right") - 1])
        for name, tape in tapes.items():
            r = {"shift_days": days, "crvusd": name, "p0": p0, **run(start, tape, p0, f"{days}-{name[:4]}")}
            rows.append(r)
            print(f"+{days:2d} d  {name:11}  yb_apy_par {r['yb_apy_par']:.2%}  gap {r['max_7d_rel_price_diff']:.1%}  "
                  f"redemption dd {r['yb_external_max_drawdown_hourly']:.1%}  rebalances {r['n_rebalances']:.0f}",
                  flush=True)
    (ROOT / "results/start_shift.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
