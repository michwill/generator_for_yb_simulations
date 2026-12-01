"""Monte Carlo: hourly generator -> 1 s Pyth feed + 12 s block tape -> fxopt run under the live BTC configs.

For each (generator, seed): build the hourly path (gens.py), downscale it (downscale.py) into a scratch directory, run
every market config of sim/ on it with fxopt, keep the metrics and the path's statistics, delete the inputs.

    uv run python synth/run_mc.py --gen f4slice --seeds 1-40 --workers 4 --out results/f4slice.jsonl
    uv run python synth/run_mc.py --gen real --seeds 1 --method identity --out results/real-identity.jsonl

Environment: MARKETS (default cbbtc; comma-separated sim/<market>-live-pyth.toml names), CRVUSD_PAR (default 1:
crvUSD = 1 in the inputs; 0 keeps the real crvUSD columns), SYNTH_SCRATCH (where inputs are written, ~1.3 GB per worker).

Each output line: generator, seed, method, the path statistics (hourly, and the tape's 12 s realised volatility) and,
per market, every fxopt metric. Hourly log prices go to <out>.paths.npz (one row per line, in completion order).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from downscale import FXOPT, H, RealHF, downscale, write_inputs  # noqa: E402
from gens import hourly, path_stats  # noqa: E402

SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-btc-synth"
MARKETS = tuple(os.environ.get("MARKETS", "cbbtc").split(","))  # tbtc: the WBTC/tBTC parameters on plain BTC

CRVUSD_PAR = os.environ.get("CRVUSD_PAR", "1") == "1"  # crvUSD = 1 in the inputs (default)
REAL: RealHF | None = None
TREE = None


def config_for(market: str, tape: Path, feed: Path, run_id: str) -> str:
    text = (ROOT / "sim" / f"{market}-live-pyth.toml").read_text()
    text = text.replace('"../curve-fx-sim/', f'"{ROOT}/curve-fx-sim/')
    out = []
    for line in text.splitlines():
        if line.startswith("block_tape ="):
            line = f'block_tape = "{tape}"'
        elif line.startswith("price_feed ="):
            line = f'price_feed = "{feed}"'
        elif line.startswith("id = ") and "live-pyth" in line:
            line = f'id = "{run_id}"'
        out.append(line)
    return "\n".join(out) + "\n"


def read_metrics(run: Path) -> dict[str, float]:
    names = json.loads((run / "run.json").read_text())["metric_names"]
    with np.load(run / "results.npz") as z:
        return {n: float(z[f"metric_{i:04d}_00000000"][0]) for i, n in enumerate(names)}


def one(task: tuple[str, int, str, int]) -> dict:
    gen, seed, method, exclude = task
    t_start = time.time()
    logp, sigma = hourly(gen, seed, REAL)
    rng = np.random.default_rng([seed, 7919])
    S, price, arb = downscale(REAL, logp, sigma, method, rng, tree=TREE, exclude_within=exclude)
    r12 = np.diff(np.log(price[:, 1]))
    stats = path_stats(logp)
    stats["vol_12s"] = float(np.sqrt((r12 ** 2).mean() * 300 * 8766))
    stats["vol_1s_feed"] = float(np.sqrt((np.diff(S) ** 2).mean() * 3600 * 8766))
    work = SCRATCH / f"{gen}-{method}-{seed}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    tape, feed = write_inputs(REAL, S, price, arb, work, crvusd_par=CRVUSD_PAR)
    del S, price, arb
    t_build = time.time() - t_start
    result = {"gen": gen, "seed": seed, "method": method, **stats, "build_s": t_build}
    env = {**os.environ, "MPLBACKEND": "Agg"}
    for market in MARKETS:
        cfg = work / f"{market}.toml"
        cfg.write_text(config_for(market, tape, feed, f"{market}-{gen}-{method}-{seed}"))
        out = work / f"run-{market}"
        proc = subprocess.run(["uv", "run", "--project", str(FXOPT), "--no-sync", "fxopt", "run", str(cfg),
                               "--output", str(out)], capture_output=True, text=True, env=env)
        if proc.returncode != 0:
            result[market] = {"error": proc.stderr[-2000:]}
            continue
        result[market] = read_metrics(out)
    shutil.rmtree(work, ignore_errors=True)
    result["total_s"] = time.time() - t_start
    result["logp"] = logp.tolist()
    return result


def parse_seeds(text: str) -> list[int]:
    seeds = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        seeds += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return seeds


def main() -> None:
    global REAL, TREE
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", required=True, choices=["real", "f4", "f4slice", "calib", "gbm"])
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--method", default="bootstrap", choices=["bootstrap", "bridge", "identity"])
    ap.add_argument("--exclude", type=int, default=None,
                    help="never borrow a real hour within this many hours (default 72 for --gen real, else 0)")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    exclude = args.exclude if args.exclude is not None else (72 if args.gen == "real" else 0)

    t = time.time()
    REAL = RealHF.load()
    TREE = REAL.tree()
    print(f"real data loaded in {time.time() - t:.1f}s", flush=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {(r["gen"], r["seed"], r["method"]) for r in map(json.loads, out.read_text().splitlines())}
    tasks = [(args.gen, s, args.method, exclude) for s in parse_seeds(args.seeds)
             if (args.gen, s, args.method) not in done]
    print(f"{len(tasks)} paths to run ({len(done)} already in {out})", flush=True)

    paths = []
    ctx = mp.get_context("fork")
    with ctx.Pool(args.workers) as pool, out.open("a") as fh:
        for res in pool.imap_unordered(one, tasks):
            paths.append(res.pop("logp"))
            fh.write(json.dumps(res) + "\n")
            fh.flush()
            m = {k: res[k].get("yb_apy_par", float("nan")) if isinstance(res[k], dict) else None for k in MARKETS}
            print(f"{res['gen']} seed {res['seed']:4d}: total {res['total_return']:+.1%} vol1h {res['vol_1h']:.1%} "
                  f"vol12s {res['vol_12s']:.1%} | yb_apy_par " + " ".join(f"{k} {v:.2%}" for k, v in m.items())
                  + f" | {res['build_s']:.0f}s build, {res['total_s']:.0f}s total", flush=True)
    if paths:
        npz = out.with_suffix(".paths.npz")
        old = list(np.load(npz)["logp"]) if npz.exists() else []
        np.savez(npz, logp=np.array(old + paths, dtype=np.float32))


if __name__ == "__main__":
    main()
