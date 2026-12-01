"""cbBTC (live parameters, crvUSD = 1) on a real window and on generated paths over the same window.

Windows (Binance one-second klines, synth/windows.py):
  2y        2024-11-30 .. 2026-11-30, 730 days: the two years to today
  finalist  2025-03-24 .. 2026-11-09, the Pyth-based finalist window: checks the kline-built inputs against it

    uv run python synth/run_windows.py --window 2y --gen real --method identity
    uv run python synth/run_windows.py --window 2y --gen real --seeds 1-3              # controls (bootstrap)
    uv run python synth/run_windows.py --window 2y --gen f4slice --seeds 1-40 --workers 4

One JSON line per path in results/windows/<window>.jsonl (window, gen, method, seed, path statistics, the fxopt metrics
under "cbbtc"); hourly log prices in results/windows/<window>-<gen>-<method>.paths.npz.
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
sys.path.insert(0, str(HERE))
from f4_paths import f4_hourly  # noqa: E402
from gens import path_stats  # noqa: E402
from windows import Library, Window, config_for, downscale, write_inputs  # noqa: E402

FXOPT = HERE.parent / "curve-fx-sim/curve-fx-optimization"
OUT = HERE.parent / "results/windows"
SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-btc-windows"
WINDOWS = {
    "2y": Window("2y", 1732924800, 17520),
    "finalist": Window("finalist", 1742774400, 14280),
}
LIB: Library | None = None


def hourly(gen: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
    win = LIB.win
    if gen == "real":
        return LIB.L[::3600].copy(), LIB.rv1m.copy()
    if gen in ("f4slice", "f4"):
        out = f4_hourly(win.T0, win.H, float(np.exp(LIB.L[0])), seed, "slice" if gen == "f4slice" else "conditional")
        return out["logp"], out["sigma"]
    raise ValueError(gen)


def one(task: tuple[str, str, int]) -> dict:
    gen, method, seed = task
    win = LIB.win
    t0 = time.time()
    logp, sigma = hourly(gen, seed)
    if method == "identity":
        S = LIB.L
    else:
        S = downscale(LIB, logp, sigma, np.random.default_rng([seed, 104729]), exclude_within=72 if gen == "real" else 0)
    stats = path_stats(logp)
    r12 = np.diff(S[11::12])
    stats["vol_12s"] = float(np.sqrt((r12 ** 2).mean() * 300 * 8766))
    work = SCRATCH / f"{win.name}-{gen}-{method}-{seed}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    tape, feed, template = write_inputs(win, S, work)
    cfg = work / "cbbtc.toml"
    cfg.write_text(config_for(win, tape, feed, template, f"cbbtc-{win.name}-{gen}-{method}-{seed}"))
    proc = subprocess.run(["uv", "run", "--project", str(FXOPT), "--no-sync", "fxopt", "run", str(cfg), "--output",
                           str(work / "run")], capture_output=True, text=True, env={**os.environ, "MPLBACKEND": "Agg"})
    res = {"window": win.name, "gen": gen, "method": method, "seed": seed, **stats}
    if proc.returncode:
        res["cbbtc"] = {"error": proc.stderr[-2000:]}
    else:
        names = json.loads((work / "run/run.json").read_text())["metric_names"]
        with np.load(work / "run/results.npz") as z:
            res["cbbtc"] = {n: float(z[f"metric_{i:04d}_00000000"][0]) for i, n in enumerate(names)}
    shutil.rmtree(work, ignore_errors=True)
    res["total_s"] = time.time() - t0
    res["logp"] = logp.tolist()
    return res


def parse_seeds(text: str) -> list[int]:
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def main() -> None:
    global LIB
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", default="2y", choices=list(WINDOWS))
    ap.add_argument("--gen", required=True, choices=["real", "f4slice", "f4"])
    ap.add_argument("--method", default="bootstrap", choices=["bootstrap", "identity"])
    ap.add_argument("--seeds", default="0")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    LIB = Library.load(WINDOWS[args.window])
    OUT.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{args.window}.jsonl"
    done = {(r["gen"], r["method"], r["seed"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    tasks = [(args.gen, args.method, s) for s in parse_seeds(args.seeds) if (args.gen, args.method, s) not in done]
    print(f"{args.window}: {len(tasks)} paths ({len(done)} already done)", flush=True)
    paths = []
    with mp.get_context("fork").Pool(args.workers) as pool, out.open("a") as fh:
        for res in pool.imap_unordered(one, tasks):
            paths.append(res.pop("logp"))
            fh.write(json.dumps(res) + "\n")
            fh.flush()
            m = res["cbbtc"]
            print(f"{res['gen']} {res['method']} seed {res['seed']:3d}: total {res['total_return']:+.1%} "
                  f"vol1h {res['vol_1h']:.1%} vol12s {res['vol_12s']:.1%} | yb_apy_par "
                  f"{m.get('yb_apy_par', float('nan')):.2%} | {res['total_s']:.0f}s", flush=True)
    if paths:
        npz = OUT / f"{args.window}-{args.gen}-{args.method}.paths.npz"
        old = list(np.load(npz)["logp"]) if npz.exists() else []
        np.savez(npz, logp=np.array(old + paths, dtype=np.float32))


if __name__ == "__main__":
    main()
