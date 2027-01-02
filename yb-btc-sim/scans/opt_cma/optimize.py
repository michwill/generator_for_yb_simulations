"""CMA-ES for the highest mean yb_apy_trd_adj (20% pressure rate) under the weekly TRD mask, over RPF, donation and the
driver's EMA half-lives (space.py), with the base fee solved on the mask's boundary for every candidate.
--objective gm60_adj scores by the median yb_apy_gm60 less the peg expense instead (gm60: plain), under the same mask.

Each generation: CMA-ES proposes --popsize candidates; every one runs over the base-fee sweep on the same fixed set of
paths (common random numbers: the comparison between candidates sees no sampling noise of its own); per candidate and
fee, the mean yb_apy_trd_adj over the paths and the mask statistic, the --mask-q percentile of yb_trd_max_7d (the worst
7-day mean TRD). The mask: that percentile at most --mask-rel x the live pool's on the same paths (or --mask-abs). The
candidate's value is the mean APR where its fitted percentile-vs-fee curve crosses the cap (space.objective).
--mask-stat cvar (the default) caps the mean of the worst 100 - mask_q % instead of the percentile: every tail path
counts, so the cap moves less with the few paths near the percentile.

Per-year runs (SCAN_WINDOW=y<year>, config.json "window"): F4 continued from the real price on 1 January, and with
--source2 genay --ids2 ... Generator A by year (same-year donors, the extended source) as a second source: each
generation runs the candidates on both, the objective is the mean of the two (each its median gm60 less the peg
expense), the tail cap stays on F4's paths. Before 2024-11 the real seconds need SCAN_KLINES (passed to the blades).

F4 paths: gridscan's SCAN_F4 variant, by default (from 2026-12-10) the generator with its deleveraging cascades; a run
keeps its variant in config.json ("f4"; runs without one ran on chop) and refuses another when resumed.

Runs on the cluster head node (blade names resolve there); generations are dispatched over --hosts with evaluate.py:

  .venv/bin/python scans/opt_cma/optimize.py --run f4-ema --hosts blade-a3,blade-a4,... --procs 6 --workers 24
  setsid -f ... > scans/opt_cma/results/f4-ema/driver.log 2>&1 < /dev/null      (detached; the run resumes if restarted)
  --source gena --ids all     Generator A (22 windows x 50 paths) instead of F4
  --dims rpf,donation,fast_hl,slow_ratio,trend_gate    more dimensions (space.PARAMS)
  --bounds fast_hl=60:86400   other bounds for this run (kept in its config.json)
  --mask-stat pct             the percentile mask (run f4-ema)
  --mask-stat geobody         sqrt(best-50% mean x best-mask_q% mean) of the weekly TRD (runs mingeo-*)
  --mask-stat geocvar         sqrt(worst-(100-mask_q)% mean x best-90% mean) of the weekly TRD (runs minmix-*)
  --design sobol --design-n N stage 1 of a global scan: N Sobol candidates over the whole box, scored as the
                              search would score them (no search); --start-u: start a search at a map point
  --local                     evaluate on this machine (tests)
  --fee-mode searched --lam 1 the base fee as a dimension (put "fee" in --dims): each candidate runs at its own fee, on
                              one cell per path instead of the sweep, and the cap is a penalty: the objective less
                              lam x the mask statistic's excess over the cap (space.soft_objective)

Output in results/<run>/: config.json, cma.pkl (the state, for resuming), history.jsonl (every candidate: coordinates,
parameters, value, fee, APR, mask statistic, and at the nearest sweep fee the secondary metrics: the share of losing
60-day windows, gm60, market-marked APR, ...), gen-XXXX.npz (per path and candidate x fee: yb_apy_trd_adj and
yb_trd_max_7d), best.json; the per-path files of a generation are deleted once it is summarised.
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import multiprocessing as mp  # noqa: E402
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import cma  # noqa: E402
from space import (DEFAULT_DIMS, FEE_KEY, FEES, LIVE_FEE, OBJECTIVES, PARAMS, candidate, describe, fixed_of,  # noqa: E402
                   gm60_adj, live_coords, mask_label, mask_stat, objective, objective_matrix, objective_values,
                   soft_objective, trd_adj, use_bounds)
from runner import SCRATCH, parse_ids  # noqa: E402
from gridscan import H as F4_H, ROOT, WINDOW as F4_WINDOW  # noqa: E402


WF: dict = {}  # the walk-forward window and state carry (--wf; walkforward/wf_paths.py)


def days_of(source: str) -> float:
    """The window's days: Generator A's 112-day windows, its two-year crop, the walk-forward's window, else the scan
    window (F4, genay)."""
    if source == "wf":
        return WF["H"] / 24
    if source == "gena":
        return 112.0
    if source == "gena2y":
        return 668.0  # evaluate.GENA2Y_DAYS
    return F4_H / 24


def all_ids(source: str, spec: str) -> list[int]:
    if source == "gena" and spec == "all":
        sys.path.insert(0, str(HERE.parent / "gena_112d"))
        from common import ALL_IDS
        return [i for i in ALL_IDS if i % 100 != 0]  # the Generator A paths, not the real windows
    return parse_ids(spec)


LOADED: dict[Path, dict] = {}  # per-path results read while the generation still runs (summarise takes them)
# the per-path result files: opening one other blades just wrote on ceph takes ~7-30 ms, so many are read at once - in
# processes (2027-01-02: each file's 44 small arrays cost ~3.7 ms of GIL-bound parsing, and 32 threads took 25 s for
# a generation's 2,000 files - half of it, the blades idle - against 0.8 s for 16 processes). Forked at the first
# read (Python 3.12 starts a fork pool's workers all at once), before the cleaner's thread exists
READERS = ProcessPoolExecutor(16, mp_context=mp.get_context("fork"))
CLEANER = ThreadPoolExecutor(1)  # deletes a summarised generation's per-path files while the next one runs


def load_result(f: Path) -> dict:
    z = np.load(f)
    return {key: z[key] for key in z.files}


def dispatch(jobs: list[tuple], hosts: list[str], procs: int, workers: int, logs: Path, cache: str = "") -> None:
    """Split each job's (gen_file, out, ids, source) ids over hosts: round robin (the same split every generation, as
    the input cache needs), or for Generator A's 112-day windows (which fit once per start and process) whole starts.
    One evaluate.py per host runs its share of every job in one pool; the hosts are started in parallel."""
    logs.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    env = (f"SCAN_END={os.environ.get('SCAN_END', '1205')} SCAN_ORACLE={os.environ.get('SCAN_ORACLE', 'binance')} "
           f"SCAN_WINDOW={os.environ.get('SCAN_WINDOW', '2026')} SCAN_F4={os.environ.get('SCAN_F4', 'cascade')} "
           f"SCAN_KLINES={os.environ.get('SCAN_KLINES', '')}")
    cmds = []
    for j, host in enumerate(hosts):
        parts = []
        for gen_file, out, ids, source in jobs:
            starts = sorted({i // 100 for i in ids})
            mine = ([i for i in ids if starts.index(i // 100) % len(hosts) == j] if source == "gena"
                    else ids[j::len(hosts)])
            if mine:
                parts.append(f"--job {gen_file} {','.join(map(str, mine))} {out}")
        if parts:
            cmds.append((host, f"cd {ROOT} && {env} setsid -f nice -n 19 {py} {HERE / 'evaluate.py'} {' '.join(parts)} "
                               f"--procs {procs} --workers {workers}{f' --cache {cache}' if cache else ''} "
                               f"< /dev/null >> {logs}/{host}.log 2>&1"))
    with ThreadPoolExecutor(max(1, len(cmds))) as ex:
        for f in [ex.submit(subprocess.run, ["ssh", "-n", "-o", "BatchMode=yes", h, c], check=True, timeout=60)
                  for h, c in cmds]:
            f.result()


# OPT_PERSIST=1 (user, 2027-01-02: "paths don't need to be rebuilt across generations"): a search's generations run
# on persistent per-host evaluators (persist.py) that keep one simulator session per path for the whole search, instead
# of a fresh evaluate.py per generation and a fresh fxopt run per path; set by main() for its search loop only (the
# walk-forward's pick and other callers of evaluate_jobs keep the per-generation processes)
PERSIST = os.environ.get("OPT_PERSIST") == "1"
PERSIST_DIR: Path | None = None
PERSIST_SEQ: dict[str, int] = {}


def persist_dispatch(jobs: list[tuple], hosts: list[str], procs: int, workers: int, logs: Path, cache: str = "") -> None:
    """dispatch() for persist.py: each host's share (the same split) as the next job file its daemon takes; a daemon
    started where none is alive (its alive file older than 60 s)."""
    logs.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    env = (f"SCAN_END={os.environ.get('SCAN_END', '1205')} SCAN_ORACLE={os.environ.get('SCAN_ORACLE', 'binance')} "
           f"SCAN_WINDOW={os.environ.get('SCAN_WINDOW', '2026')} SCAN_F4={os.environ.get('SCAN_F4', 'cascade')} "
           f"SCAN_KLINES={os.environ.get('SCAN_KLINES', '')}")
    starts = []
    for j, host in enumerate(hosts):
        parts = []
        for gen_file, out, ids, source in jobs:
            starts_ = sorted({i // 100 for i in ids})
            mine = ([i for i in ids if starts_.index(i // 100) % len(hosts) == j] if source == "gena"
                    else ids[j::len(hosts)])
            if mine:
                parts.append([str(gen_file), ",".join(map(str, mine)), str(out)])
        if not parts:
            continue
        hd = PERSIST_DIR / host
        hd.mkdir(parents=True, exist_ok=True)
        alive = hd / "alive"
        if not alive.exists() or time.time() - alive.stat().st_mtime > 60:
            for f in hd.glob("job-*.json"):  # a new daemon numbers its jobs from 0
                f.unlink()
            PERSIST_SEQ[host] = 0
            alive.write_text("starting\n")  # the next generation must not start a second one while this one sets up
            starts.append((host, f"cd {ROOT} && {env} setsid -f nice -n 19 {py} {HERE / 'persist.py'} --run-dir "
                                 f"{PERSIST_DIR.parent} --host {host} --procs {procs}"
                                 f"{f' --cache {cache}' if cache else ''} < /dev/null >> {logs}/{host}.log 2>&1"))
        seq = PERSIST_SEQ.get(host, 0)
        tmp = hd / f".job-{seq:05d}.json"
        tmp.write_text(json.dumps({"jobs": parts, "each": max(1, workers // procs), "procs": procs}))
        os.replace(tmp, hd / f"job-{seq:05d}.json")
        PERSIST_SEQ[host] = seq + 1
    if starts:
        with ThreadPoolExecutor(len(starts)) as ex:
            for f in [ex.submit(subprocess.run, ["ssh", "-n", "-o", "BatchMode=yes", h, c], check=True, timeout=60)
                      for h, c in starts]:
                f.result()


BUNDLED: dict[Path, set[int]] = {}  # per out dir: the path ids persist.py's bundles there delivered


def load_bundle(f: Path) -> dict[int, dict]:
    """persist.py's results of a host's paths in one generation: {path id: the dict evaluate.py's per-path file holds}."""
    with np.load(f) as z:
        ids, host = z["ids"], z["host"]
        arrs = {k: z[k] for k in z.files if k not in ("ids", "host")}
    return {int(i): {"host": host, **{k: a[j] for k, a in arrs.items()}} for j, i in enumerate(ids)}


def persist_stop(d: Path, wait_s: float = 60.0) -> None:
    """Stop a run's persistent evaluators (persist.py) and wait for them to close their sessions."""
    if not d.exists():
        return
    (d / "stop").touch()
    t0 = time.time()
    while time.time() - t0 < wait_s and any(f.exists() for f in d.glob("*/alive")):
        time.sleep(0.5)


def evaluate_jobs(jobs: list[tuple], args, logs: Path) -> list[list[int]]:
    """Run generation files on their paths together, [(gen_file, out, ids, source)]: one pool per host for all of
    them. Returns each job's ids with results (missing ones redispatched once, then dropped); the results are read as
    they arrive (LOADED), so the generation's end waits on no file reads."""
    done = lambda out: {int(p.stem) for p in out.glob("[0-9]*.npz")} | BUNDLED.get(out, set())  # noqa: E731
    bundles: dict[Path, object] = {}  # persist.py's bundle files being read
    if args.local:
        subprocess.run([sys.executable, str(HERE / "evaluate.py"),
                        *[a for g, o, ids, _ in jobs for a in ("--job", str(g), ",".join(map(str, ids)), str(o))],
                        "--procs", str(args.procs), "--workers", str(args.workers)], check=True)
        return [sorted(done(o) & set(ids)) for _, o, ids, _ in jobs]
    cache = f"{args.run}:{args.cache_inputs}" if getattr(args, "cache_inputs", "") else ""
    total = sum(len(ids) for _, _, ids, _ in jobs)
    pending = {}
    for attempt in range(2):
        todo = [(g, o, sorted(set(ids) - done(o)), src) for g, o, ids, src in jobs]
        if not any(t[2] for t in todo):
            break
        hosts = args.hosts.split(",")
        (persist_dispatch if PERSIST_DIR is not None else dispatch)(
            [t for t in todo if t[2]], hosts if attempt == 0 else hosts[::-1], args.procs, args.workers, logs, cache)
        t0, last, last_n = time.time(), time.time(), -1
        while True:
            time.sleep(0.25 if PERSIST_DIR is not None else 2)  # persistent evaluators: generations of a few seconds
            n = 0
            for _, o, ids, _ in jobs:
                for f in o.glob("bundle-*.npz") if PERSIST_DIR is not None else ():
                    if f not in bundles:
                        bundles[f] = READERS.submit(load_bundle, f)
            for f, fut in bundles.items():
                if fut is not None and fut.done():
                    for i, r in fut.result().items():
                        LOADED[f.parent / f"{i:04d}.npz"] = r
                        BUNDLED.setdefault(f.parent, set()).add(i)
                    bundles[f] = None
            for _, o, ids, _ in jobs:
                have = done(o) & set(ids)
                n += len(have)
                for i in have - BUNDLED.get(o, set()):  # a bundle's paths are in LOADED already
                    f = o / f"{i:04d}.npz"
                    if f not in pending:
                        pending[f] = READERS.submit(load_result, f)
            if n >= total:
                break
            if n > last_n:
                last, last_n = time.time(), n
            # stalled: nothing new for --stall s (a hung host, a failed path): redispatch what is left (once)
            if time.time() - last > args.stall:
                print(f"   stalled at {n}/{total} paths after {time.time() - t0:.0f} s", flush=True)
                break
    for f, fut in pending.items():
        try:
            LOADED[f] = fut.result()
        except Exception:  # noqa: BLE001  (summarise reads it again)
            pass
    return [sorted(done(o) & set(ids)) for _, o, ids, _ in jobs]


def evaluate(gen_file: Path, out: Path, ids: list[int], args, logs: Path) -> list[int]:
    """Run one generation file on its paths; returns the ids with results (evaluate_jobs)."""
    return evaluate_jobs([(gen_file, out, ids, getattr(args, "source", "f4"))], args, logs)[0]


def drop_cache(args) -> None:
    """Delete the run's input caches on its hosts (evaluate.py --cache)."""
    if not getattr(args, "cache_inputs", "") or args.local:
        return
    d = SCRATCH / "cache" / args.run
    for host in args.hosts.split(","):
        subprocess.run(["ssh", "-n", "-o", "BatchMode=yes", host, f"rm -rf {d}"], timeout=120, check=False)


def summarise(out: Path, ids: list[int], n: int, k: int, days: float, keys: tuple = ()):
    """Per path [paths, candidates, fees]: yb_apy_trd_adj, yb_trd_max_7d and the secondary metrics (SECONDARY_KEYS and
    `keys`; NaN where a file lacks one)."""
    A, T, extra = [], [], {}
    files = [out / f"{i:04d}.npz" for i in ids]
    rest = dict(zip([f for f in files if f not in LOADED], READERS.map(load_result, [f for f in files if f not in LOADED])))
    for f in files:
        m = LOADED.pop(f) if f in LOADED else rest[f]
        A.append(trd_adj(m, days))
        t7 = m["yb_trd_max_7d"]
        T.append(np.where(t7 >= 0, t7, np.nan))
        for key in (*SECONDARY_KEYS, "status", *keys):
            extra.setdefault(key, []).append(m[key] if key in m else np.full(A[-1].shape, np.nan))
    A, T = np.array(A), np.array(T)
    ext = {key: np.array(v) for key, v in extra.items()}
    wipe(A, T, ext)
    g = ext["yb_external_growth_eth"]
    with np.errstate(invalid="ignore", divide="ignore"):
        ext["market"] = np.where(g > 0, np.expm1(np.log(np.where(g > 0, g, 1.0)) * 365 / days), -1.0)
    return A, T, ext


def wipe(A: np.ndarray, T: np.ndarray, ext: dict) -> None:
    """A path whose market-marked equity reached zero (yb_trd_max >= 1: TRD = 1 - market / fundamental) is a total loss
    for the holder: APY -100%, every TRD term 100%, in place. User, 2026-12-20: the LevAMM's quadratic has a zero-value
    point where x0 switches root; a pool left far above a crashing price drifts into it, after which the LevAMM is
    arbitraged at the scale's LP price and fundamental value explodes (one 2020 F4 path: APY 1,170,000%, TRD max 154%;
    all 16 such runs of 8,000 had TRD max 154-429%, the rest at most 133%): "a real effect, but we should avoid touching this point".
    """
    if "yb_trd_max" not in ext:
        return
    # also the debt ratio within 0.4% of the point (9/16 = 0.5625 at 2x; one run blew up at TRD max 96.5%, ratio
    # 0.5622) and, as a backstop for an explosion past both, an APY of 1000% a year or more
    w = np.asarray(ext["yb_trd_max"], float) >= 1.0
    if "yb_debt_ratio_max" in ext:
        w |= np.asarray(ext["yb_debt_ratio_max"], float) >= 0.56
    if "yb_apy" in ext:
        w |= np.asarray(ext["yb_apy"], float) >= 10.0
    # a run the evaluator rejects (status 1, its metrics NaN), 2026-12-25: from the M chain's stranded 2021-07 state 90
    # of 2,000 paths stop at once with "nonpositive initial external YB equity" (the position wiped in the vote week);
    # nanmean dropped them, flattering every candidate: a total loss like the rest
    if "status" in ext:
        w |= np.asarray(ext["status"], float) > 0
    ext["wiped"] = w.astype(float)
    if not w.any():
        return
    for key, val in (("yb_apy", -1.0), ("yb_apy_gm60", -1.0), ("yb_apy_gm60_worst", -1.0), ("yb_trd_log_avg", -50.0),
                     ("yb_trd_max_7d", 1.0), ("yb_trd_tail90_min", 1.0), ("yb_trd_tail90_avg", 1.0)):
        if key in ext:
            ext[key] = np.where(w, val, ext[key])
    A[w] = -1.0
    T[w] = 1.0


SECONDARY_KEYS = ("yb_apy", "yb_apy_gm60", "yb_apy_gm60_floor_share", "yb_apy_gm60_worst", "yb_external_growth_eth",
                  "yb_trd_max", "yb_trd_final", "n_rebalances", "yb_pressure_frac_avg", "yb_trd_tail90_avg",
                  "yb_trd_tail90_min", "yb_trd_log_avg", "yb_trd_max_7d", "yb_gap_tail90_avg", "yb_lag_tail90_avg", "yb_lag_tail90_min", "yb_gap_tail90_min",
                  "yb_detach_day", "yb_detached_share", "yb_stop_day", "yb_stop_growth", "yb_stop_kind", "yb_pain_episodes", "yb_pain_days", "pool_reserve_final", "pool_reserve_start", "yb_releverage_trades", "yb_debt_ratio_max")
TAIL_TRD = 0.05  # a path "ends detached" when its mean TRD over the last 90 days is at least this (--floor-adapt)


def secondary(ext: dict, c: int, j: int) -> dict:
    """The secondary metrics of candidate c at sweep fee j, over paths: plain APY (mean, median), gm60 (median), the
    share of losing 60-day windows (over all paths' windows), the worst 60-day window (median), market-marked APR (mean,
    median, 10th percentile)."""
    col = lambda key: ext[key][:, c, j].astype(float)  # noqa: E731
    fs = col("yb_apy_gm60_floor_share")
    return {"apy": float(np.nanmean(col("yb_apy"))), "apy_med": float(np.nanmedian(col("yb_apy"))),
            "gm60_med": float(np.nanmedian(col("yb_apy_gm60"))),
            "loss60": float(np.nanmean(np.where(fs >= 0, fs, np.nan))) if np.isfinite(fs).any() else float("nan"),
            "worst60_med": float(np.nanmedian(col("yb_apy_gm60_worst"))),
            "market": float(np.nanmean(col("market"))), "market_med": float(np.nanmedian(col("market"))),
            "market_p10": float(np.nanpercentile(col("market"), 10)),
            "gm60_adj_med": float(np.nanmedian(gm60_adj(col("yb_apy_gm60"), col("yb_pressure_frac_avg")))),
            "pressure": float(np.nanmean(np.where(col("yb_pressure_frac_avg") >= 0, col("yb_pressure_frac_avg"), np.nan))),
            **tail_stats(col("yb_trd_tail90_avg"))}


def holder_paths(ext: dict, weights: tuple) -> tuple[np.ndarray, np.ndarray, dict]:
    """The holder outcome R per path and candidate (the first fee), user 2026-12-19: R = net yield - a x the window's
    mean TRD - w x the worst week's mean TRD - k x the lowest daily-mean TRD of the last 90 days. The net yield is the
    APY less the peg expense (0.2 x the pressure); a mean TRD of the window is what a holder exiting once at a random
    time loses, the worst week what one forced out in stress loses, and the last 90 days' lowest day says whether the
    pool re-attached before the window's end (if not, the next window starts at that discount). Returns (net, R, the
    components), each [paths, candidates]. With weights a:w:k:share:kg:g0 (user, 2026-12-19) also - kg x (exp(G / g0) - 1),
    G the lowest daily mean of max(0, log(price / price_scale)) over the last 90 days: did the scale catch up with the
    price at least once (user: one re-peg shows the pool can; what follows the window is unobserved)? A scale left
    trailing (the H1 2020 holder pick ended H1 18% behind at a TRD of 3.5%, and nothing could hold H2 from there) has
    no such day."""
    col = lambda key: ext[key][:, :, 0].astype(float)  # noqa: E731
    nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)  # noqa: E731  (unset: -1 / -2)
    pr = col("yb_pressure_frac_avg")
    net = np.expm1(np.log1p(col("yb_apy")) - 0.2 * nz(pr))
    parts = {"mean_trd": -np.expm1(np.minimum(col("yb_trd_log_avg"), 0.0)), "worst_week": nz(col("yb_trd_max_7d")),
             "stuck": nz(col("yb_trd_tail90_min"))}
    if len(weights) > 4 and weights[4] > 0:
        parts["gap"] = nz(col("yb_lag_tail90_min"))
    return net, holder_value(net, parts, weights), parts


def floor_apy(ext: dict, days: float) -> np.ndarray:
    """yb_apy [paths, candidates, fees] for the net floor with --floor-reserve (user, 2026-12-20: "apply the net floor
    to the APR not counting the reserve"). The holders' reserve a walk-forward window inherits (pool_reserve_start, 1 -
    lp_xcp_profit / virtual_price at the start) is an endowment: spending it is not a loss for the floor. Reserve built
    in the window, and spent in it, counts as before: re-pegs spend virtual_price down towards lp_xcp_profit without
    touching it, so excluding every reserve flow would drop all re-peg costs from the floor and let the bleeding
    settings back in. The H2 2022 pick left 10% (fee income held as headroom); every setting that re-pegged through the
    2023 rally spent it, read as -10 .. -25% a year, and the floor left only the ones that froze. Holder value moves
    with virtual_price squared (2x leverage), so the credit is ((1 - min(end, start)) / (1 - start))^2 over the window,
    annualised like yb_apy."""
    apy = ext["yb_apy"].astype(float)
    if "pool_reserve_start" not in ext or "pool_reserve_final" not in ext:
        return apy
    s, e = ext["pool_reserve_start"].astype(float), ext["pool_reserve_final"].astype(float)
    ok = np.isfinite(s) & np.isfinite(e) & (s > 0) & (s < 1) & (e >= 0) & np.isfinite(apy) & (apy > -1)
    with np.errstate(invalid="ignore", divide="ignore"):
        credit = 2 * (np.log1p(-np.minimum(np.where(ok, e, 0.0), np.where(ok, s, 0.0))) - np.log1p(-np.where(ok, s, 0.0)))
        return np.where(ok, np.expm1(np.log1p(np.where(ok, apy, 0.0)) + credit * 365 / days), apy)


def lag_penalty(L: np.ndarray, kg: float, g0: float, lc: float = 0.0) -> np.ndarray:
    """kg x (exp(L / g0) - 1), and with lc > 0 its tangent line beyond L = lc (user, 2026-12-19: on F4 v17's H2 2020
    continuations every setting lags 60-100% and the pure exponential made R -8,000% .. -39,000%, set by a few paths:
    a flat landscape with nothing to climb)."""
    if lc <= 0:
        return kg * np.expm1(L / g0)
    e = np.exp(lc / g0)
    return np.where(L <= lc, kg * np.expm1(np.minimum(L, lc) / g0), kg * (e - 1) + kg * e / g0 * (L - lc))


def holder_value(net: np.ndarray, parts: dict, weights: tuple) -> np.ndarray:
    """R from the net yield and the components (holder_paths); weights a:w:k:share[:kg:g0[:lc]]."""
    a, w, k = weights[:3]
    R = net - a * parts["mean_trd"] - w * parts["worst_week"] - k * parts["stuck"]
    if len(weights) > 4 and weights[4] > 0:
        R = R - lag_penalty(parts["gap"], weights[4], weights[5], weights[6] if len(weights) > 6 else 0.0)
    return R


def parse_yield(spec: str) -> tuple:
    """--yield-obj base:trd:k:theta:smax:lamr:cap:lam[:share[:X:lamd:pfree]] (yield_values); share: the mean of the worst
    `share` of paths instead of all (0 or absent: all). X:lamd:pfree (trd pcongp / pcongd only; user, 2026-12-27: "stay
    attached for at least X"): less lamd x max(0, the share of paths on which the walk-forward's re-decision trigger -
    the scale 5%+ off the price at 3 day boundaries in a row, from day 7 - fires within X days of the window's start,
    less pfree) (yb_detach_day: harness-yb-detach-day.patch). Base stop (trd pcongp / pcongd only): yield_values."""
    if not spec:
        return ()
    p = spec.split(":")
    if len(p) not in (8, 9, 12) or p[0] not in ("gm60_adj", "net", "exit", "gmexit", "mix", "stop") or p[1] not in ("none", "week", "mean", "end", "t90f", "t90q", "t90a", "t90s", "pcon", "umul", "qcon", "qcong", "qcongp", "pcongp", "pcongd"):
        raise SystemExit("--yield-obj base:trd:k:theta:smax:lamr:cap:lam[:share[:X:lamd:pfree]], base gm60_adj|net|exit|gmexit|mix|stop, "
                         "trd none|week|mean|end|t90f|t90q|t90a|t90s|pcon|umul|qcon|qcong|qcongp|pcongp|pcongd")
    if len(p) == 12 and p[1] not in ("pcongp", "pcongd"):
        raise SystemExit("--yield-obj: X:lamd:pfree only with trd pcongp / pcongd")
    if p[0] == "stop" and p[1] not in ("pcongp", "pcongd"):
        raise SystemExit("--yield-obj: base stop only with trd pcongp / pcongd")
    return (p[0], p[1], *map(float, p[2:]), *([] if len(p) != 8 else [0.0]))


def yield_values(ext: dict, T: np.ndarray, spec: tuple, days: float | None = None) -> np.ndarray:
    """A yield-first objective per candidate (user, 2026-12-21: the holder outcome R bought zero TRD with zero yield;
    "optimise gm60 less expenses or just the net, TRD a soft limit"). Per path: the base (gm60_adj: yb_apy_gm60 less
    the peg expense, a path whose 60-day windows include losing ones near 0, a wiped path -100%; net: the APY less the
    peg expense) less k x its TRD (week: the worst week's; mean: the window's mean); the mean over paths; less lamr x
    the excess over smax of the share of paths that never re-attached in the last 90 days (no day with a mean TRD at
    most theta: about a 5% scale-to-price gap at 0.25%; user: "a requirement to have at least one reattachment in the
    3-month window at the end of 9 months"; lamr 0: none); less lam x the excess of the worst-35% mean weekly TRD over
    cap (cap 0: none). Wiped paths (wipe) count at their total-loss values.
    exit (objective G, user 2026-12-22: "a fairly simple measure, yet effective"): per path what a holder withdrawing at
    the window's end gets, the net yield times (1 - TRD at the end), annualised over the window (`days`; default the
    walk-forward window's); with share 0.35, the mean of the worst 35% of paths.
    gmexit (objective K, user 2026-12-24: "a geometric mean of gm60 and average apr similar to what's in G ... neg peg
    expense APR and with attachment-at-the-end rule"): per path the geometric mean of 1 + gm60_adj and 1 + exit, less 1
    (a wiped path -100%); with share 0.35, as G, the mean of the worst 35% of paths.
    mix (objective M, user 2026-12-24: "some sort of normal average ... of apr and gm60", the penalty over the paths
    less severe): per path the plain mean of net and gm60_adj (a wiped path -100%); trd end: less k x the TRD at the
    window's end above 3% (a soft penalty on detaching at the end only).
    trd t90f (user, 2026-12-25: "smooth penalization of TRD rather than a hard limit"; screened offline on the M chain's
    windows, results/offline-t90-m189.txt): per path less lam (e^(T90 / tau) - 1), T90 the lowest daily mean TRD of the
    window's last 90 days (did it re-attach near the end?), tau = theta, lam set so a T90 of 10% costs k; each path
    floored at -100% (no path worse than a total loss: one path in 4,000 near 100% no longer dominates the mean); a
    wiped path -100%.
    trd t90q (2026-12-25): the same with e^x - 1 - x (x = T90 / tau) in place of e^x - 1, flat near zero: under t90f a
    path ending 2% off value lost 6 points and the H1 2020 search squeezed out the yield with the risk (forecast APY
    about 0%); here 2% costs 1.5 points, 10% still k.
    trd t90a (user, 2026-12-25: "process the average of TRDs rather than average some exp-containing function of TRDs"):
    the same flat function applied once to the mean T90 over paths (a wiped path T90 = 1), after averaging the yield
    part: the expected detachment with a convex cost; no path can dominate (t90q charged the ~4% of paths stranded
    17% or more as total losses, 3-4 points against a 1-2% yield, and the H2 2020 search chose to earn nothing).
    trd t90s (user, 2026-12-25: "we'd prefer to smoothen it"): per path the flat f = k (e^x - 1 - x) / (e^0.1/tau - 1 -
    0.1/tau), x = T90 / tau, saturating smoothly at C = smax: C (1 - e^(-f / C)), floored at -100%. Screened on the M
    chain's windows (results/offline-t90-*.txt): at k 1.5, tau 10%, C 75% (2% costs 4 points, 5% 25, 10% 65, 17%+ ~75)
    it takes the at-value finalist in H1 2021, live in H2 2023, and a yield-earning setting over a do-nothing one in
    H2 2020; t90a (on the mean) retreated to live in H1 2021, the floor at 100% (t90q) chose to earn nothing in H2 2020.
    trd pcon (2026-12-25: the yield-vs-stranding frontier is convex - each extra unit of risk buys more yield - so any
    penalty lands at one end; a constraint reaches the middle): the mean yield part less k x max(0, P - theta) less
    smax x the mean of max(D - 3%, 0), P = the mean over paths of a sigmoid((D - 5%) / 1%), D = max(T90, the end TRD):
    maximise the yield with at most theta of the paths detached by 5% or more at the end or through the last 90 days.
    trd umul (user, 2026-12-25): per path s = (T90 / theta)^2; Y >= r: Y (1 - s); Y < r: Y - s r (r = smax, the
    regularisation); floored at -100%: the penalty scales with the path's own yield.
    trd qcon (user, 2026-12-25: "maximize mean gm60 while keeping the low limit of the APR confidence interval bigger
    than something while keeping the high limit of the T90 detachment metric confidence interval smaller than
    something"): with base gm60_adj, the mean over paths less k x max(0, smax - the 16.7th percentile of the net APY)
    less k x max(0, the 83.3rd percentile of T90 - theta) (soft constraints, so infeasible settings still rank); T90
    alone (user: max(T90, end TRD) throws T90 away - its window is months 6-9 of the 273-day forecast, after the
    half-year); a wiped path has gm60 and net -100%, T90 100%.
    trd qcong (user, 2026-12-26: "instead of TRD90 something more symmetric over the same 90 days"): qcon with G90 in
    place of T90, the lowest daily mean of |log(price_scale / price)| over the last 90 days (yb_gap_tail90_min,
    patches/harness-yb-gap-tail-min.patch); a wiped path G90 100%.
    trd qcongp (user, 2026-12-26: the G90 chain's H1 2020 pick reached an 87.5% peak TRD in March, "the reason is the
    peak TRD"): qcong less k x max(0, the 90th percentile of the peak TRD - cap) (cap: the spec's cap field, e.g. 0.40);
    a wiped or failed path's peak 100%.
    trd pcongp (user, 2026-12-27: "probability of not catching up should really be penalized"; from a detached state the
    outcome is bimodal - on the 2020-05-08 re-decision ~70% of paths caught up fully, ~28% stayed 10%+ off - so G90's
    83rd percentile fell inside the stranded group and measured how deep, not how likely): qcongp with the G90 quantile
    term replaced by lam x the share of paths not caught up in the last 90 days (G90 above theta), smoothed per path as
    1 / (1 + exp(-(G90 - theta) / w)), w the share field (0: 0.5%); a wiped or failed path not caught up. The net floor
    and the peak limit as in qcongp (k). The lamr field, if above 0, is a free level: lam x max(0, share - lamr) (user,
    2026-12-27: strict only when detached; from an attached state "the less strict setting" - at lamr 1/6 the same
    strictness as qcongp's G90 quantile at 83.3%, in probability units; at lam 2 and no free level the A 5,000 corner,
    with no yield, won the H1 2020 decision, since even good settings left ~16% of its F4 paths not caught up).
    trd pcongd (user, 2026-12-27, for detached states): pcongp with the peak limit as a probability too - lam x
    max(0, the smoothed share (1% wide) of paths whose peak TRD reached cap - 10%); on -gs189's crash re-decision (2020-03-
    15) 13% of the forecast paths were wiped, so the peak's 90th percentile was 100% for every candidate.
    Base stop (user, 2026-12-30: "the APR measured in the metrics is only good until the next re-decision, since we
    will change things anyway - what if the APR in the metric is over time till the next re-decision in the F4
    continuation?"): the yield terms over the settings' own life on each path - to the walk-forward's next re-decision
    on that path (its trigger for the decision's mode plus the vote's delay, at most the forced re-decision; the run's
    end if neither comes first; yb_stop_day / yb_stop_growth, harness-yb-stop-growth.patch, the wf spec's "stop"):
    per path r = growth - 1 less the peg expense over the life (0.2 x the pressure x days / 365); the mean yield term
    pooled over paths, 365 x sum(r) / sum(days) (each life a renewal cycle: a path whose settings live 10 days weighs
    10 days, so short lives are neither dropped nor wildly annualised); the net floor's per-path APY over the life
    annualised over at least 60 days (as gm60's windows). A wiped path: r = -1. The penalties (not caught up in the last
    90 days, the peak TRD) stay on the whole window: a pick must not hand a stranded pool to the next decision."""
    base, trd, k, theta, smax, lamr, cap, lam, share = spec[:9]
    stay_x, stay_lam, stay_free = (tuple(spec[9:12]) + (0.0, 0.0, 0.0))[:3]
    col = lambda key: ext[key][:, :, 0].astype(float)  # noqa: E731
    nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)  # noqa: E731
    pr = nz(col("yb_pressure_frac_avg"))
    with np.errstate(invalid="ignore"):
        if base in ("gm60_adj", "gmexit", "mix"):
            g = col("yb_apy_gm60")
            b = np.where(g >= 0, np.expm1(np.log1p(np.where(g >= 0, g, 0.0)) - 0.2 * pr), -1.0)
        if base == "gmexit":  # with G's exit, by the geometric mean
            gadj = b
            b = yield_values(ext, T, ("exit", "none", 0.0, theta, 0.0, 0.0, 0.0, 0.0, -1.0), days)
            b = np.expm1(0.5 * (np.log1p(np.maximum(gadj, -1.0)) + np.log1p(np.maximum(b, -1.0))))
        elif base == "mix":  # the plain mean of the net yield and gm60_adj
            a = col("yb_apy")
            net = np.where(np.isfinite(a), np.expm1(np.log1p(np.maximum(a, -0.999999)) - 0.2 * pr), np.nan)
            b = 0.5 * (net + b)
            if "wiped" in ext:
                b = np.where(ext["wiped"][:, :, 0] > 0, -1.0, b)
        elif base == "stop":  # the settings' own life on each path (the docstring)
            sd, sgr = col("yb_stop_day"), col("yb_stop_growth")
            if not np.any(np.isfinite(sd) & (sd >= 0)):
                raise SystemExit("base stop needs yb_stop_day (an evaluator built with harness-yb-stop-growth.patch and "
                                 "the wf spec's \"stop\")")
            dd = np.where(np.isfinite(sd) & (sd > 0), sd, np.nan)
            r = np.where(np.isfinite(sgr) & (sgr > 0), sgr - 1.0, np.nan) - 0.2 * pr * dd / 365.0
            if "wiped" in ext:
                wp = ext["wiped"][:, :, 0] > 0
                r = np.where(wp, -1.0, r)
                dd = np.where(wp & ~np.isfinite(dd), days if days is not None else days_of("wf"), dd)
            ok = np.isfinite(r) & np.isfinite(dd)
            stop_pooled = 365.0 * np.sum(np.where(ok, r, 0.0), axis=0) / np.maximum(np.sum(np.where(ok, dd, 0.0), axis=0), 1e-9)
            b = np.where(ok, np.expm1(np.log1p(np.maximum(r, -0.999999)) * 365.0 / np.maximum(dd, 60.0)), np.nan)
            if "wiped" in ext:
                b = np.where(ext["wiped"][:, :, 0] > 0, -1.0, b)
        elif base != "gm60_adj":
            a = col("yb_apy")
            b = np.where(np.isfinite(a), np.expm1(np.log1p(np.maximum(a, -0.999999)) - 0.2 * pr), np.nan)
            if base == "exit":
                yrs = (days if days is not None else days_of("wf")) / 365.0
                te = np.clip(np.where(np.isfinite(col("yb_trd_final")), col("yb_trd_final"), 0.0), 0.0, 1.0)
                b = np.expm1(np.log1p(np.maximum(b, -0.999999)) + np.log(np.maximum(1.0 - te, 1e-9)) / yrs)
                if "wiped" in ext:
                    b = np.where(ext["wiped"][:, :, 0] > 0, -1.0, b)
        t = (nz(col("yb_trd_max_7d")) if trd == "week" else
             -np.expm1(np.minimum(col("yb_trd_log_avg"), 0.0)) if trd == "mean" else
             np.maximum(0.0, np.minimum(nz(col("yb_trd_final")), 1.0) - 0.03) if trd == "end" else 0.0)
        if trd == "t90f":  # k: the cost of a T90 of 10%; theta: tau
            t = np.expm1(np.minimum(nz(col("yb_trd_tail90_min")), 1.0) / theta) / np.expm1(0.10 / theta)
        elif trd == "t90q":
            x = np.minimum(nz(col("yb_trd_tail90_min")), 1.0) / theta
            t = (np.expm1(x) - x) / (np.expm1(0.10 / theta) - 0.10 / theta)
        if trd == "t90s":  # k: the flat penalty at a T90 of 10%; theta: tau; smax: the saturation C
            x = np.minimum(nz(col("yb_trd_tail90_min")), 1.0) / theta
            f = k * (np.expm1(x) - x) / (np.expm1(0.10 / theta) - 0.10 / theta)
            v = b - smax * -np.expm1(-f / smax)
        else:
            v = b - k * t
        if trd in ("t90f", "t90q", "t90s"):
            v = np.maximum(v, -1.0)
        if base == "mix" and "wiped" in ext:  # a wiped path is -100%, with no end-TRD penalty on top (2026-12-25: its
            v = np.where(ext["wiped"][:, :, 0] > 0, -1.0, v)  # raw end TRD reached 2,535%, a value of -26)
        if trd in ("qcon", "qcong", "qcongp", "pcongp", "pcongd"):  # mean gm60_adj, soft constraints: net APY (low), T90 / G90 (high)
            a_ = col("yb_apy")
            net = np.where(np.isfinite(a_), np.expm1(np.log1p(np.maximum(a_, -0.999999)) - 0.2 * pr), np.nan)
            if base == "stop":  # the net floor over the settings' life too
                net = b
            t9 = np.minimum(nz(col("yb_trd_tail90_min")), 1.0)
            if trd in ("qcong", "qcongp", "pcongp", "pcongd"):  # G90: needs an evaluator with the gap-min patch (-2 otherwise: fail loudly)
                g9 = col("yb_gap_tail90_min")
                if not np.any(g9 >= 0):
                    raise SystemExit("qcong needs yb_gap_tail90_min (an evaluator built with harness-yb-gap-tail-min.patch)")
                t9 = np.minimum(nz(g9), 1.0)
            if "wiped" in ext:
                wp = ext["wiped"][:, :, 0] > 0
                net, t9 = np.where(wp, -1.0, net), np.where(wp, 1.0, t9)
            lo = np.nanpercentile(net, 100.0 / 6.0, axis=0)
            if trd in ("pcongp", "pcongd"):  # the smoothed share of paths not caught up in the last 90 days
                w = share if share > 0 else 0.005
                P = np.nanmean(1.0 / (1.0 + np.exp(-np.clip((t9 - theta) / w, -60.0, 60.0))), axis=0)
                V = (stop_pooled if base == "stop" else np.nanmean(b, axis=0)) - k * np.maximum(0.0, smax - lo) - lam * np.maximum(0.0, P - lamr)
            else:
                hi = np.nanpercentile(t9, 500.0 / 6.0, axis=0)
                V = np.nanmean(b, axis=0) - k * np.maximum(0.0, smax - lo) - k * np.maximum(0.0, hi - theta)
            if stay_x > 0 and stay_lam > 0:  # the re-decision trigger within stay_x days, smoothed over ~3 days
                dd = col("yb_detach_day")
                if not np.any(np.isfinite(dd) & (dd >= -1)):
                    raise SystemExit("X:lamd:pfree needs yb_detach_day (an evaluator built with harness-yb-detach-day.patch)")
                hit = np.where(np.isfinite(dd) & (dd >= 0), 1.0 / (1.0 + np.exp(-np.clip((stay_x - dd) / 3.0, -60.0, 60.0))), 0.0)
                if "wiped" in ext:
                    hit = np.where(ext["wiped"][:, :, 0] > 0, 1.0, hit)
                V = V - stay_lam * np.maximum(0.0, np.nanmean(hit, axis=0) - stay_free)
            if trd == "pcongd":  # the smoothed share of paths whose peak TRD reached cap, above 10%
                pk = col("yb_trd_max")
                pk = np.where(np.isfinite(pk), pk, 1.0)
                if "wiped" in ext:
                    pk = np.where(ext["wiped"][:, :, 0] > 0, 1.0, pk)
                Pp = np.nanmean(1.0 / (1.0 + np.exp(-np.clip((pk - cap) / 0.01, -60.0, 60.0))), axis=0)
                V = V - lam * np.maximum(0.0, Pp - 0.10)
            elif trd in ("qcongp", "pcongp"):  # the peak TRD's 90th percentile above cap
                pk = col("yb_trd_max")
                pk = np.where(np.isfinite(pk), pk, 1.0)
                if "wiped" in ext:
                    pk = np.where(ext["wiped"][:, :, 0] > 0, 1.0, pk)
                V = V - k * np.maximum(0.0, np.nanpercentile(np.minimum(np.maximum(pk, 0.0), 1.0), 90.0, axis=0) - cap)
            return V
        if trd == "pcon":  # the stranding probability as a smooth constraint
            D = np.maximum(np.minimum(nz(col("yb_trd_tail90_min")), 1.0), np.minimum(nz(col("yb_trd_final")), 1.0))
            if "wiped" in ext:
                D = np.where(ext["wiped"][:, :, 0] > 0, 1.0, D)
            P = np.nanmean(1.0 / (1.0 + np.exp(-(D - 0.05) / 0.01)), axis=0)
            return (np.nanmean(b, axis=0) - k * np.maximum(0.0, P - theta)
                    - smax * np.nanmean(np.maximum(D - 0.03, 0.0), axis=0))
        if trd == "umul":  # the user's multiplicative penalty, per path, floored at -100%
            sd = (np.minimum(nz(col("yb_trd_tail90_min")), 1.0) / theta) ** 2
            m = np.maximum(np.maximum(b - smax, 0.0) * (1.0 - sd) + np.minimum(b, smax) - sd * smax, -1.0)
            if "wiped" in ext:
                m = np.where(ext["wiped"][:, :, 0] > 0, -1.0, m)
            return np.nanmean(m, axis=0)
        if trd == "t90a":  # the yield part averaged over paths, the flat penalty on the mean T90
            tm = np.nanmean(np.minimum(nz(col("yb_trd_tail90_min")), 1.0), axis=0) / theta
            return np.nanmean(b, axis=0) - k * (np.expm1(tm) - tm) / (np.expm1(0.10 / theta) - 0.10 / theta)
        if share < 0:  # the per-path values (gmexit's inner call)
            return v
        V = (np.array([lower_mean(v[:, c], share) for c in range(v.shape[1])]) if share > 0
             else np.nanmean(v, axis=0))
        if lamr > 0:
            V = V - lamr * np.maximum(0.0, np.mean(nz(col("yb_trd_tail90_min")) > theta, axis=0) - smax)
    if cap > 0:
        V = V - lam * np.maximum(0.0, mask_stat(T, 65.0, "cvar")[:, 0] - cap)
    return V


def lower_mean(x: np.ndarray, share: float) -> float:
    """The mean of the worst `share` of the finite values (the holder objective's risk aversion)."""
    x = np.sort(x[np.isfinite(x)])
    return float(np.mean(x[: max(1, int(share * len(x)))])) if len(x) else float("nan")


def tail_stats(t: np.ndarray) -> dict:
    """The mean TRD over the last 90 days across paths and the share of paths ending detached (TAIL_TRD); none before
    the metric existed."""
    t = t[np.isfinite(t) & (t >= 0)]
    return {"tail90": float(np.mean(t)), "tail_detached": float(np.mean(t >= TAIL_TRD))} if len(t) else {}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--source", default="f4", choices=["f4", "gena", "genay", "wf"])
    ap.add_argument("--wf", default="", help="with --source wf: a JSON file with the walk-forward window and state carry "
                    "(walkforward/wf_paths.py)")
    ap.add_argument("--ids", default="1-500", help="the search paths (F4 seeds; gena: 'all' or ids 100 k + s)")
    ap.add_argument("--source2", default="", choices=["", "genay"],
                    help="a second source (Generator A by year, SCAN_WINDOW=y<year>): the objective becomes the mean of "
                         "the two sources' objectives; the tail cap stays on --source's paths (fee searched only)")
    ap.add_argument("--ids2", default="", help="the second source's paths")
    ap.add_argument("--minimize-tail", action="store_true",
                    help="minimise the mask statistic itself (absolute, not against live), subject to the objective "
                         "at least --floor (fee searched only)")
    ap.add_argument("--floor", type=float, default=0.01, help="with --minimize-tail: the objective's floor")
    ap.add_argument("--tail-cap-q", type=float, default=0.0,
                    help="with --minimize-tail: a candidate is feasible only if the mean of its worst (100 - this) %% of "
                         "the weekly TRD is at most --tail-cap-rel x live's, on each source (0: no cap); for a search "
                         "of the body (--mask-stat body), which leaves the worst paths out")
    ap.add_argument("--tail-cap-rel", type=float, default=1.0)
    ap.add_argument("--tail-both", action="store_true",
                    help="with --minimize-tail and --source2: minimise the mean of the two sources' mask statistics "
                         "(default: --source's alone)")
    ap.add_argument("--floor-each", action="store_true",
                    help="with --minimize-tail and --source2: the floor on each source's objective (default: on their "
                         "mean)")
    ap.add_argument("--floor-lam", type=float, default=10.0,
                    help="with --minimize-tail: below the floor a candidate ranks under every feasible one (value "
                         "-10 - floor_lam x shortfall)")
    ap.add_argument("--floor-soft", type=float, default=0.0,
                    help="with --minimize-tail: a smooth floor of this width w instead of the hard one (user idea, "
                         "2026-12-18): minimise the mask statistic x (1 + floor_a softplus((floor - objective) / w)); "
                         "--floor is then the ramp's centre and the optimum lands ~2 w above it; the tail cap stays hard "
                         "(0: the hard floor)")
    ap.add_argument("--floor-a", type=float, default=0.1, help="with --floor-soft: the ramp's strength (the multiplier "
                    "grows by floor_a per w below the centre)")
    ap.add_argument("--floor-adapt", default="", help="trd:share:step:min:every:start (user idea, 2026-12-18): with "
                    "--floor-soft, when the best's paths end detached (mean TRD over the last 90 days >= trd) on more "
                    "than `share` of paths, lower the floor's centre by `step` (not below `min`), at most every `every` "
                    "generations from generation `start` on; e.g. 0.05:0.5:0.005:0:5:10")
    ap.add_argument("--terminal-k", type=float, default=0.0, help="with --floor-soft: the objective times (1 + k x the "
                    "share of paths ending detached: mean TRD over the last 90 days >= the --floor-adapt trd, 5%% by "
                    "default) -- the price of leaving the pool detached at the window's end, a cost the window itself "
                    "does not see (user, 2026-12-18)")
    ap.add_argument("--min-net", type=float, default=None, help="with --floor-soft: a candidate whose net yield (the "
                    "mean APY less the peg expense, 0.2 x the mean peg pressure) is below this is out (user, 2026-12-18: "
                    "a lowered floor must not buy peg with a negative yield)")
    ap.add_argument("--holder", default="", help="a:w:k:share[:kg:g0] (user, 2026-12-19): maximise the mean of the worst "
                    "`share` of paths of the holder outcome R = net yield - a x the window's mean TRD - w x the worst week's "
                    "TRD - k x the lowest daily-mean TRD of the last 90 days - kg x (exp(G / g0) - 1), G the mean "
                    "|log(scale / price)| over the last 90 days (holder_paths), with --min-net hard and the "
                    "--tail-cap-q cap if set; replaces --minimize-tail and its floors; needs --fee-mode searched")
    ap.add_argument("--holder-soft", default="", help="kn:kc (user, 2026-12-19): with --holder, the net floor and the tail cap "
                    "as penalties, not cuts: R - kn x (min_net - net)+ - kc x (tail - cap x live's)+, so a harsh window "
                    "keeps a gradient where every setting misses the limits; kn inf keeps the net floor hard (a soft one "
                    "chose settings losing 9%% net on v17's H2 2020)")
    ap.add_argument("--yield-obj", default="", help="base:trd:k:theta:smax:lamr:cap:lam (user, 2026-12-21): with --holder, the "
                    "value a yield-first objective (yield_values) instead of R; --holder's terms only reported")
    ap.add_argument("--floor-reserve", action="store_true", help="the net floor (--min-net) on the APY crediting the "
                    "reserve the window inherits and spends (floor_apy; user, 2026-12-20)")
    ap.add_argument("--min-gens", type=int, default=0, help="--patience does not stop a search before this many "
                    "generations (2026-12-19: the v17 H2 2020 search stopped at 17 with its generation-1 best)")
    ap.add_argument("--floor-soft-cut", type=float, default=3.0,
                    help="with --floor-soft: below the centre minus this many w a candidate is out, as with the hard "
                         "floor (2026-12-18: a multiplier alone lets a near-zero tail at near-zero yield win, as F4 2020's "
                         "RPF 0.1 + donation corner did)")
    ap.add_argument("--loss-cap", type=float, default=0.0,
                    help="a hard cap on total redemption loss: a candidate is feasible only if fewer than this share of "
                         "paths (on each source) reach a highest TRD of --loss-trd anywhere (0: off; fee searched only)")
    ap.add_argument("--loss-trd", type=float, default=1.0, help="the TRD that counts as total loss (1: redemption gone)")
    ap.add_argument("--loss-lam", type=float, default=10.0,
                    help="the search's penalty per unit of loss share over the cap, in units of the objective")
    ap.add_argument("--dims", default=",".join(DEFAULT_DIMS))
    ap.add_argument("--bounds", default="", help='other bounds than space.PARAMS, e.g. "fast_hl=60:86400"')
    ap.add_argument("--popsize", type=int, default=12)
    ap.add_argument("--sigma0", type=float, default=0.15, help="initial step, in the [0, 1] coordinates")
    ap.add_argument("--start", default="", help='the first mean, "dim=value,..." (the others live; default: live)')
    ap.add_argument("--start-u", default="", help="the first mean as coordinates in [0, 1], one per --dims, comma-separated "
                                                  "(a point of a --design map; overrides --start)")
    ap.add_argument("--design", default="", choices=["", "sobol"],
                    help="sobol: no search; evaluate --design-n candidates of a scrambled Sobol sequence over the whole "
                         "[0, 1] box of --dims, --popsize per generation, scored as a search would (the global map of "
                         "stage 1; history.jsonl holds it)")
    ap.add_argument("--design-n", type=int, default=1024)
    ap.add_argument("--fixed", default="", help='unsearched parameters held at other values than live\'s in every '
                    'candidate but the live pool, "name=value,..." (space.PARAMS names)')
    ap.add_argument("--generations", type=int, default=60)
    ap.add_argument("--patience", type=int, default=0, help="stop once the best has not improved for this many "
                    "generations (0: run all --generations; 2026-12-18, the walk-forward's harder windows)")
    ap.add_argument("--objective", default="trd_adj", choices=list(OBJECTIVES),
                    help="trd_adj: mean yb_apy_trd_adj; gm60: median yb_apy_gm60; gm60_adj: that less the peg expense")
    ap.add_argument("--mask-q", type=float, default=90.0, help="the percentile of yb_trd_max_7d the mask caps")
    ap.add_argument("--mask-stat", default="cvar", choices=["pct", "cvar", "body", "geobody", "geocvar"],
                    help="cap the percentile (pct) or the mean of the tail beyond it (cvar); body: the mean of the best "
                         "mask_q %%; geobody: sqrt(the best-50%% mean x the best-mask_q %% mean)")
    ap.add_argument("--mask-rel", type=float, default=1.0, help="cap = this x the live pool's percentile")
    ap.add_argument("--mask-abs", type=float, default=0.0, help="cap as an absolute weekly TRD (overrides --mask-rel)")
    ap.add_argument("--fee-mode", default="solved", choices=["solved", "searched"],
                    help="solved: each candidate over the fee sweep, its fee where the mask meets the cap; searched: "
                         "the fee a dimension ('fee' in --dims), the cap a penalty (--lam)")
    ap.add_argument("--lam", type=float, default=1.0, help="with --fee-mode searched: the penalty per unit of the mask "
                    "statistic over the cap, in units of the objective")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--stall", type=float, default=900.0, help="seconds without new paths before a redispatch")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--cache-inputs", default="", help="sources (f4,genay) whose path inputs each host keeps in its /tmp "
                    "for the run's later generations (~0.75 GB a path for 2026, in RAM on the blades; deleted at the end)")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    run.mkdir(parents=True, exist_ok=True)
    cfg_file = run / "config.json"
    if cfg_file.exists():  # resuming: the run's own settings win over the command line's search settings
        cfg = json.loads(cfg_file.read_text())
        for key in ("source", "ids", "dims", "popsize", "sigma0", "mask_q", "mask_rel", "mask_abs", "seed", "start",
                    "fixed", "fee_mode", "lam", "source2", "ids2", "loss_cap", "loss_trd", "loss_lam", "wf",
                    "minimize_tail", "floor", "floor_lam", "floor_soft", "floor_a", "floor_soft_cut", "floor_adapt",
                    "min_net", "terminal_k", "holder", "holder_soft", "yield_obj", "min_gens", "floor_reserve",
                    "tail_both",
                    "floor_each",
                    "tail_cap_q", "tail_cap_rel",
                    "start_u", "design", "design_n"):
            setattr(args, key, cfg[key] if key in cfg else getattr(args, key))
        args.mask_stat = cfg.get("mask_stat", "pct")  # runs before the option: the percentile
        # the F4 variant the run's paths come from (gridscan SCAN_F4): runs before 2026-12-10 ran on chop
        if os.environ.get("SCAN_F4", cfg.get("f4", "chop")) != cfg.get("f4", "chop"):
            raise SystemExit(f"SCAN_F4={os.environ['SCAN_F4']}: run {args.run} ran on {cfg.get('f4', 'chop')}")
        os.environ["SCAN_F4"] = cfg.get("f4", "chop")
        if cfg.get("window", "2026") != F4_WINDOW:  # gridscan has read SCAN_WINDOW already
            raise SystemExit(f"run {args.run} ran on SCAN_WINDOW={cfg.get('window', '2026')}: set it (now {F4_WINDOW})")
        args.objective = cfg.get("objective", "trd_adj")
        args.bounds = cfg.get("bounds", "")
    else:
        cfg = {k: v for k, v in vars(args).items()}
        cfg["fees"] = [] if args.fee_mode == "searched" else FEES
        cfg["f4"] = os.environ.setdefault("SCAN_F4", "cascade")
        cfg["window"] = os.environ.setdefault("SCAN_WINDOW", F4_WINDOW)
        cfg["klines"] = os.environ.get("SCAN_KLINES", "")
        cfg_file.write_text(json.dumps(cfg, indent=1))
    if args.source == "wf":  # the window and state carry, stored in the config at the start
        if isinstance(args.wf, str):
            args.wf = json.loads(Path(args.wf).read_text())
            cfg["wf"] = args.wf
            cfg_file.write_text(json.dumps(cfg, indent=1))
        WF.update(args.wf)
    use_bounds(args.bounds)
    dims = args.dims.split(",")
    searched = args.fee_mode == "searched"
    HW = tuple(map(float, args.holder.split(":"))) if args.holder else ()
    if HW and (not searched or args.minimize_tail or len(HW) not in (4, 6, 7)):
        raise SystemExit("--holder a:w:k:share[:kg:g0[:lc]] needs --fee-mode searched and no --minimize-tail")
    HS = tuple(map(float, args.holder_soft.split(":"))) if args.holder_soft else ()
    YO = parse_yield(getattr(args, "yield_obj", ""))
    if YO and not HW:
        raise SystemExit("--yield-obj needs --holder (its terms are reported)")
    if searched != ("fee" in dims):
        raise SystemExit("--fee-mode searched and 'fee' in --dims go together")
    fees_run = [] if searched else FEES  # the generation files' fee sweep (none: each candidate at its own fee)
    # --fixed: values in space.PARAMS units (slow_ratio a ratio to fast_hl), mapped as candidate() maps them; the live
    # pool gets the same keys at live values
    fixed, live_fixed = fixed_of({"fixed": args.fixed})
    if set(fixed) & set(candidate(dims, live_coords(dims))):
        raise SystemExit("--fixed overlaps --dims")
    ids = all_ids(args.source, args.ids)
    days = days_of(args.source)
    two = bool(args.source2)
    if two and not searched:
        raise SystemExit("--source2 needs --fee-mode searched")
    ids2 = all_ids(args.source2, args.ids2) if two else []
    if args.loss_cap > 0 and not searched:
        raise SystemExit("--loss-cap needs --fee-mode searched")
    if args.minimize_tail and not searched:
        raise SystemExit("--minimize-tail needs --fee-mode searched")
    if (args.tail_both or args.floor_each) and not (two and args.minimize_tail):
        raise SystemExit("--tail-both and --floor-each need --minimize-tail and --source2")
    k = max(1, len(fees_run))
    hist_file, state_file = run / "history.jsonl", run / "cma.pkl"
    if state_file.exists():
        st = pickle.loads(state_file.read_bytes())
        es, gen, cap, live_ref, best = st["es"], st["gen"], st["cap"], st["live"], st["best"]
        live2 = st.get("live2")
        args.floor = st.get("floor", args.floor)  # the adaptive floor where the search left it
        last_improve, last_floor_change = st.get("last_improve", best.get("gen", -1)), st.get("last_floor_change", -1)
        print(f"resuming {args.run} at generation {gen}, best {best['value']:.4%}", flush=True)
    else:
        x0 = live_coords(dims)
        for kv in filter(None, (args.start or "").split(",")):
            d, v = kv.split("=")
            x0[dims.index(d)] = PARAMS[d].coord(float(v))
        if args.start_u:
            x0 = [float(v) for v in args.start_u.split(",")]
            if len(x0) != len(dims):
                raise SystemExit(f"--start-u has {len(x0)} coordinates, --dims {len(dims)}")
        es = cma.CMAEvolutionStrategy(x0, args.sigma0,
                                      {"bounds": [0, 1], "popsize": args.popsize, "seed": args.seed, "verbose": -9})
        gen, cap, live_ref, best = 0, None, None, {"value": -np.inf}
        last_improve = last_floor_change = -1
        live2 = None
    sobol = None
    if args.design == "sobol":  # stage 1: the global map; resumable (the sequence is replayed to where it stopped)
        from scipy.stats import qmc
        sobol = qmc.Sobol(len(dims), scramble=True, seed=args.seed)
        if gen > 0:  # (scipy's fast_forward rejects 0)
            sobol.fast_forward(gen * args.popsize)
        args.generations = -(-args.design_n // args.popsize)
    print(f"{args.run}: {OBJECTIVES[args.objective]}; {args.source}, {len(ids)} paths"
          + (f" + {args.source2}, {len(ids2)} paths (objective: their mean)" if two else "")
          + f", window {os.environ.get('SCAN_WINDOW', '2026')}, dims {dims}, popsize {args.popsize}, "
          + (f"the fee searched, the cap a penalty (lam {args.lam:g})" if searched else
             f"fees {FEES[0] * 1e4:.1f} .. {FEES[-1] * 1e4:.0f} bp ({k})")
          + f", mask: {mask_label(args.mask_q, args.mask_stat)} <= "
          + (f"{args.mask_abs:.1%}" if args.mask_abs > 0 else f"{args.mask_rel:g} x live's")
          + (f" -- replaced: minimise {mask_label(args.mask_q, args.mask_stat)}"
             + (" (the mean of the two sources')" if args.tail_both else "")
             + f" with the objective at least {args.floor:.2%}" + (" on each source" if args.floor_each else "")
             if args.minimize_tail else "")
          + (f"; total loss (highest TRD >= {args.loss_trd:.0%}) on fewer than {args.loss_cap:.1%} of paths"
             + (" on each source" if two else "") if args.loss_cap > 0 else ""), flush=True)
    stale = lambda: (args.patience > 0 and "gen" in best and gen >= getattr(args, "min_gens", 0)  # noqa: E731
                     and gen - 1 - last_improve >= args.patience)  # generations since the best (or the floor) changed
    FA = dict(zip(("trd", "share", "step", "min", "every", "start"), map(float, args.floor_adapt.split(":")))) \
        if args.floor_adapt else {}
    global TAIL_TRD
    TAIL_TRD = FA.get("trd", TAIL_TRD)
    global PERSIST_DIR
    if PERSIST and not args.local:  # persistent per-host evaluators for this search (persist.py)
        d = run / "persist"
        persist_stop(d, 30.0)  # a killed earlier search of this run may have left daemons
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        PERSIST_DIR = d
    while gen < args.generations and (sobol is not None or not es.stop()) and not stale():
        t0 = time.time()
        X = list(sobol.random(args.popsize)) if sobol is not None else es.ask()
        cands = [{**fixed, **candidate(dims, x)} for x in X]
        with_live = live_ref is None  # the first generation also evaluates the live pool (at its 30 bp on the sweep)
        if with_live:
            cands.append({**live_fixed, **candidate(dims, live_coords(dims))})
        gen_file = run / f"gen-{gen:04d}.json"
        gen_file.write_text(json.dumps({"source": args.source, "candidates": cands, "fees": fees_run,
                                        **({"wf": WF} if args.source == "wf" else {})}))
        out = run / "eval" / f"gen-{gen:04d}"
        shutil.rmtree(out, ignore_errors=True)  # a restarted generation has new candidates: no stale per-path results
        jobs = [(gen_file, out, ids, args.source)]
        if two:  # the same candidates on the second source's paths, in the same pools
            gen_file2 = run / f"gen-{gen:04d}-2.json"
            gen_file2.write_text(json.dumps({"source": args.source2, "candidates": cands, "fees": fees_run}))
            out2 = run / "eval" / f"gen-{gen:04d}-2"
            shutil.rmtree(out2, ignore_errors=True)
            jobs.append((gen_file2, out2, ids2, args.source2))
        t_paths = time.time()
        gots = evaluate_jobs(jobs, args, run / "logs")
        t_paths = time.time() - t_paths
        got = gots[0]
        A, T, ext = summarise(out, got, len(cands), k, days)
        Am, Qm = np.nanmean(A, axis=0), mask_stat(T, args.mask_q, args.mask_stat)
        O = objective_matrix(args.objective, A, ext["yb_apy_gm60"], ext["yb_pressure_frac_avg"])
        Vm = objective_values(args.objective, O)
        if two:
            got2 = gots[1]
            A2, T2, ext2 = summarise(out2, got2, len(cands), k, days_of(args.source2))
            Q2 = mask_stat(T2, args.mask_q, args.mask_stat)
            V2 = objective_values(args.objective, objective_matrix(args.objective, A2, ext2["yb_apy_gm60"],
                                                                   ext2["yb_pressure_frac_avg"]))
            V1 = Vm
            Vm = (V1 + V2) / 2
        if HW:
            NETp, Rp, RP = holder_paths(ext, HW)
            HO = np.array([lower_mean(Rp[:, c], HW[3]) for c in range(len(cands))])
            if YO:  # the yield-first objective in R's place (reported as the "holder outcome")
                HO = yield_values(ext, T, YO)
        if with_live:
            j = 0 if searched else FEES.index(LIVE_FEE)
            live_ref = {"value": float(Vm[-1, j]), "apr": float(Am[-1, j]), "q": float(Qm[-1, j]),
                        **secondary(ext, len(cands) - 1, j)}
            if two:
                live_ref.update({"value_1": float(V1[-1, j]), "value_2": float(V2[-1, j])})
                live2 = {"value": float(V2[-1, j]), "q": float(Q2[-1, j]), **secondary(ext2, len(cands) - 1, j)}
                print(f"   live on {args.source2}: objective {live2['value']:.3%}, "
                      f"{mask_label(args.mask_q, args.mask_stat)} {live2['q']:.2%}", flush=True)
            if two and args.tail_both:  # live's tail as the search reads it: the mean of the two sources'
                live_ref.update({"q_1": live_ref["q"], "q_2": live2["q"], "q": (live_ref["q"] + live2["q"]) / 2})
            if args.tail_cap_q:  # live's worst tail on each source: the cap's reference
                live_ref["tcap_1"] = float(mask_stat(T, args.tail_cap_q, "cvar")[-1, j])
                if two:
                    live_ref["tcap_2"] = float(mask_stat(T2, args.tail_cap_q, "cvar")[-1, j])
                print(f"   live: {mask_label(args.tail_cap_q, 'cvar')} "
                      + " / ".join(f"{live_ref[k_]:.2%}" for k_ in ("tcap_1", "tcap_2") if k_ in live_ref)
                      + f" -> capped at {args.tail_cap_rel:g} x that on each source", flush=True)
            if HW:  # live's holder outcome: the reference the search reports against
                live_ref["holder"] = float(HO[-1])
                print(f"   live: holder outcome {HO[-1]:+.2%} (worst {HW[3]:.0%} of paths; net {np.mean(NETp[:, -1]):+.2%}, "
                      f"mean TRD {np.mean(RP['mean_trd'][:, -1]):.2%}, worst week {np.mean(RP['worst_week'][:, -1]):.1%}, "
                      f"stuck {np.mean(RP['stuck'][:, -1]):.2%})", flush=True)
            cap = args.mask_abs if args.mask_abs > 0 else args.mask_rel * live_ref["q"]
            print(f"   live: mean yb_apy_trd_adj {live_ref['apr']:.3%}, {mask_label(args.mask_q, args.mask_stat)} "
                  f"{live_ref['q']:.2%} -> cap {cap:.2%}; losing 60-day windows {live_ref['loss60']:.1%}, gm60 median "
                  f"{live_ref['gm60_med']:.2%} (less the peg expense {live_ref['gm60_adj_med']:.2%}); objective "
                  f"{live_ref['value']:.3%}", flush=True)
        if HW:  # the holder outcome: the mean of the worst share of paths of R, the net yield and the tail cap hard
            res = []
            TC = mask_stat(T, args.tail_cap_q, "cvar") if args.tail_cap_q else None
            APf = floor_apy(ext, days) if getattr(args, "floor_reserve", False) else ext["yb_apy"].astype(float)
            for c in range(len(X)):
                ap_, pr_ = ext["yb_apy"][:, c, 0].astype(float), ext["yb_pressure_frac_avg"][:, c, 0].astype(float)
                with np.errstate(invalid="ignore"):
                    pe_ = 0.2 * np.nanmean(np.where(pr_ >= 0, pr_, np.nan))
                    net = float(np.expm1(np.log1p(np.nanmean(ap_)) - pe_))
                    net_f = float(np.expm1(np.log1p(np.nanmean(APf[:, c, 0])) - pe_))  # the floor's (floor_apy)
                cut = (max(0.0, args.min_net - net_f) if np.isfinite(net_f) else 1.0) if args.min_net is not None else 0.0
                over = 0.0
                if TC is not None:
                    t_ = float(TC[c, 0])
                    over = max(0.0, t_ - args.tail_cap_rel * live_ref["tcap_1"]) if np.isfinite(t_) else 1.0
                within = bool(np.isfinite(HO[c]) and cut == 0 and over == 0)
                st = RP["stuck"][:, c]
                if HS and np.isinf(HS[0]):  # the net floor hard (user: no negative net yield), the tail cap a penalty
                    ok = bool(np.isfinite(HO[c]) and cut == 0)
                    value = float(HO[c]) - HS[1] * over if ok else -10.0 - args.floor_lam * cut
                elif HS:  # soft: every finite setting ranks, the limits as penalties
                    ok = bool(np.isfinite(HO[c]))
                    value = float(HO[c]) - HS[0] * cut - HS[1] * over if ok else -1e9
                else:
                    ok = within
                    value = float(HO[c]) if ok else -10.0 - args.floor_lam * (cut + over)
                res.append({"value": value, "raw": float(HO[c]),
                            "q": float(Qm[c, 0]), "excess": cut + over, "within": within, "feasible": ok, "net": net,
                            "net_floor": net_f, "tail_over": over, "mean_trd": float(np.mean(RP["mean_trd"][:, c])),
                            "worst_week": float(np.mean(RP["worst_week"][:, c])), "stuck": float(np.mean(st)),
                            "stuck_share": float(np.mean(st >= TAIL_TRD)),
                            **({"gap": float(np.mean(RP["gap"][:, c])), "gap_pen": float(np.mean(lag_penalty(
                                RP["gap"][:, c], HW[4], HW[5], HW[6] if len(HW) > 6 else 0.0)))} if "gap" in RP else {}),
                            "fee": float(cands[c][FEE_KEY]),
                            "apr": float(Am[c, 0]), "trd_adj": float(Am[c, 0])})
        elif searched and args.minimize_tail:  # the safest candidate with the objective at its floor or above
            res = []
            if args.tail_cap_q:  # each source's worst tail, against live's
                TC = [mask_stat(T, args.tail_cap_q, "cvar")] + ([mask_stat(T2, args.tail_cap_q, "cvar")] if two else [])
            for c in range(len(X)):
                v, q = float(Vm[c, 0]), float(Qm[c, 0])
                if two and args.tail_both:
                    q = (q + float(Q2[c, 0])) / 2
                if two and args.floor_each:  # the shortfalls of both sources
                    short = sum(max(0.0, args.floor - float(w)) if np.isfinite(w) else args.floor
                                for w in (V1[c, 0], V2[c, 0]))
                else:
                    short = max(0.0, args.floor - v) if np.isfinite(v) else args.floor
                capped = {}
                if args.tail_cap_q:  # over the cap counts as a shortfall too (in units of the weekly TRD)
                    tails = [float(t_[c, 0]) for t_ in TC]
                    over = sum(max(0.0, t_ - args.tail_cap_rel * live_ref[f"tcap_{s_ + 1}"]) if np.isfinite(t_) else 1.0
                               for s_, t_ in enumerate(tails))
                    capped = {f"tail_{s_ + 1}": t_ for s_, t_ in enumerate(tails)} | {"tail_over": over}
                    short += over
                # strict: below the floor (or over the cap) ranks under every candidate within both (CMA-ES uses only
                # the ranking), and among themselves by how far short they fall
                ok = short == 0 and np.isfinite(q)
                value, within = (-q if ok else -10.0 - args.floor_lam * short), bool(short == 0)
                if args.floor_soft > 0:  # smooth: only the cap is hard, the floor a multiplier on the tail
                    over_ = capped.get("tail_over", 0.0)
                    cut = max(0.0, args.floor - args.floor_soft_cut * args.floor_soft - v) if np.isfinite(v) else 1.0
                    ap_, pr_ = ext["yb_apy"][:, c, 0].astype(float), ext["yb_pressure_frac_avg"][:, c, 0].astype(float)
                    with np.errstate(invalid="ignore"):
                        net = float(np.expm1(np.log1p(np.nanmean(ap_)) - 0.2 * np.nanmean(np.where(pr_ >= 0, pr_, np.nan))))
                    if args.min_net is not None:  # the net yield's own floor, hard
                        cut += max(0.0, args.min_net - net) if np.isfinite(net) else 1.0
                    capped = capped | {"net": net}
                    ok = over_ == 0 and cut == 0 and np.isfinite(q) and np.isfinite(v)
                    mult = 1.0 + args.floor_a * float(np.logaddexp(0.0, (args.floor - v) / args.floor_soft)) if ok else np.nan
                    if args.terminal_k > 0:  # the price of ending detached, on top of the window's own tail
                        t90 = ext["yb_trd_tail90_avg"][:, c, 0].astype(float)
                        t90 = t90[np.isfinite(t90) & (t90 >= 0)]
                        term = 1.0 + args.terminal_k * (float(np.mean(t90 >= TAIL_TRD)) if len(t90) else 1.0)
                        mult, capped = mult * term, capped | {"terminal_mult": term}
                    value = -q * mult if ok else -10.0 - args.floor_lam * (over_ + cut)
                    within, capped = bool(np.isfinite(v) and v >= args.floor), capped | {"soft_mult": mult}
                res.append({"value": value, "raw": v, "q": q, "excess": short,
                            "within": within, "feasible": bool(ok), **capped,
                            "fee": float(cands[c][FEE_KEY]), "apr": float(Am[c, 0]), "trd_adj": float(Am[c, 0]),
                            **({"value_1": float(V1[c, 0]), "value_2": float(V2[c, 0]), "q_1": float(Qm[c, 0]),
                                "q_2": float(Q2[c, 0])} if two else {})})
        elif searched:
            res = [{**soft_objective(float(Vm[c, 0]), float(Qm[c, 0]), cap, args.lam), "fee": float(cands[c][FEE_KEY]),
                    "apr": float(Am[c, 0]), "trd_adj": float(Am[c, 0]),
                    **({"value_1": float(V1[c, 0]), "value_2": float(V2[c, 0]), "q_2": float(Q2[c, 0])} if two else {})}
                   for c in range(len(X))]
        else:
            res = [objective(Vm[c], Qm[c], FEES, cap) for c in range(len(X))]
            lf = np.log(np.asarray(FEES))
            for c, r in enumerate(res):  # the mean yb_apy_trd_adj at the candidate's fee, whatever the objective
                r["trd_adj"] = float(np.interp(np.log(r["fee"]), lf, Am[c])) if np.isfinite(r["fee"]) else float("nan")
        if args.loss_cap > 0:  # the hard cap on total redemption loss, on each source's paths
            def loss_share(e: dict, c: int) -> float:
                m = e["yb_trd_max"][:, c, 0].astype(float)
                m = m[m >= 0]
                return float(np.mean(m >= args.loss_trd)) if len(m) else float("nan")
            for c, r in enumerate(res):
                shares = [loss_share(ext, c)] + ([loss_share(ext2, c)] if two else [])
                over = [s_ >= args.loss_cap for s_ in shares]
                viol = sum(max(0.0, s_ - args.loss_cap) for s_ in shares) + 0.001 * sum(over)
                r.update({"loss_1": shares[0], **({"loss_2": shares[1]} if two else {}), "loss_viol": viol})
                if any(over):
                    r["value"] -= args.loss_lam * viol
                    r["feasible"] = False
        if sobol is None:
            es.tell(X, [-r["value"] for r in res])
        with hist_file.open("a") as fh:
            for c, (x, r) in enumerate(zip(X, res)):
                if searched:
                    jf = 0
                else:
                    jf = int(np.argmin(np.abs(np.log(np.asarray(FEES)) - np.log(r["fee"])))) if np.isfinite(r["fee"]) else k - 1
                rec = {"gen": gen, "c": c, "u": [float(v) for v in x], "params": cands[c], "describe": describe(dims, x),
                       **{key: (float(v) if isinstance(v, (float, np.floating)) else v) for key, v in r.items()},
                       "at_fee": r["fee"] if searched else FEES[jf], **{f"{key}_at_fee": v for key, v in secondary(ext, c, jf).items()},
                       "gm60_at_fee": float(np.nanmean(ext["yb_apy_gm60"][:, c, jf])), "paths": len(got),
                       **({f"{key}_at_fee_2": v for key, v in secondary(ext2, c, jf).items()} | {"paths_2": len(got2)}
                          if two else {})}
                fh.write(json.dumps(rec) + "\n")
                if r["feasible"] and r["value"] > best["value"]:
                    best = rec
                    last_improve = gen
        np.savez_compressed(run / f"gen-{gen:04d}.npz", ids=np.array(got), trd_adj=A.astype(np.float32),
                            trd7=T.astype(np.float32), objective=args.objective,
                            fees=np.array([float(c[FEE_KEY]) for c in cands]) if searched else np.array(FEES),
                            **({} if args.objective == "trd_adj" else {"obj": O.astype(np.float32)}))
        CLEANER.submit(shutil.rmtree, out, True)
        if two:
            np.savez_compressed(run / f"gen-{gen:04d}-2.npz", ids=np.array(got2), trd_adj=A2.astype(np.float32),
                                trd7=T2.astype(np.float32), objective=args.objective,
                                fees=np.array([float(c[FEE_KEY]) for c in cands]))
            CLEANER.submit(shutil.rmtree, out2, True)
        if (FA and "gen" in best and gen >= FA["start"] and gen - last_floor_change >= FA["every"]
                and best.get("tail_detached_at_fee", 0.0) > FA["share"] and args.floor - FA["step"] >= FA["min"] - 1e-12):
            # the best still ends detached on most paths: the floor gives (the user's idea: act early, pay in yield)
            args.floor = round(args.floor - FA["step"], 6)
            last_floor_change = last_improve = gen
            if best.get("soft_mult") is not None:  # the best's objective under the new floor
                best["value"] = -best["q"] * best.get("terminal_mult", 1.0) * (1.0 + args.floor_a * float(np.logaddexp(
                    0.0, (args.floor - best["raw"]) / args.floor_soft)))
            print(f"   floor lowered to {args.floor:.2%}: the best ends detached on {best['tail_detached_at_fee']:.0%} "
                  f"of paths", flush=True)
        gen += 1
        state_file.write_bytes(pickle.dumps({"es": es, "gen": gen, "cap": cap, "live": live_ref, "best": best,
                                             "live2": live2, "floor": args.floor, "last_improve": last_improve,
                                             "last_floor_change": last_floor_change}))
        (run / "best.json").write_text(json.dumps({"live": live_ref, "cap": cap, "best": best, "floor": args.floor,
                                                   **({"live2": live2} if two else {})}, indent=1))
        vals = [r["value"] for r in res]
        extra = (f"; best's objective {best.get('raw', float('nan')):+.3%}, mask {best.get('q', float('nan')):.2%} "
                 + (f"(floor {args.floor:.2%} on the objective), {sum(r['within'] for r in res)}/{len(res)} above it"
                    if args.minimize_tail else f"(cap {cap:.2%}), {sum(r['within'] for r in res)}/{len(res)} within")
                 if searched else "")
        if args.loss_cap > 0:
            least = min(res, key=lambda r: r["loss_viol"])
            extra += (f"; total loss: best {best.get('loss_1', float('nan')):.1%}"
                      + (f" / {best.get('loss_2', float('nan')):.1%}" if two else "")
                      + f", least this generation {least['loss_1']:.1%}"
                      + (f" / {least['loss_2']:.1%}" if two else ""))
        if HW:  # the value is the holder outcome: say what the best is made of
            print(f"gen {gen - 1:3d}: {time.time() - t0:4.0f} s ({t_paths:.0f} on the paths), {len(got)} paths, "
                  f"{sum(r['within'] for r in res)}/{len(res)} within the limits; best: holder outcome {best.get('raw', float('nan')):+.2%} "
                  + (f"(soft value {best.get('value', float('nan')):+.2%}) " if HS else "")
                  + f"(live {live_ref['holder']:+.2%}): net {best.get('net', float('nan')):+.2%}, mean TRD "
                  f"{best.get('mean_trd', float('nan')):.2%}, worst week {best.get('worst_week', float('nan')):.1%}, stuck "
                  f"{best.get('stuck', float('nan')):.2%} ({best.get('stuck_share', float('nan')):.0%} of paths)"
                  + (f", tail gap {best['gap']:.1%} (penalty {best['gap_pen']:.2%})" if "gap" in best else "") + ", sigma "
                  f"{es.sigma:.3f} | {best.get('describe', '')} @ {best.get('fee', float('nan')) * 1e4:.1f} bp", flush=True)
            continue
        if args.minimize_tail:  # the value is minus the mask statistic: say what the best is
            per = (f" [{args.source} {best.get('q_1', float('nan')):.2%}, {args.source2} {best.get('q_2', float('nan')):.2%}"
                   f"; objectives {best.get('value_1', float('nan')):+.2%} / {best.get('value_2', float('nan')):+.2%}]"
                   if two else "")
            print(f"gen {gen - 1:3d}: {time.time() - t0:4.0f} s ({t_paths:.0f} on the paths), {len(got)}{f' + {len(got2)}' if two else ''} paths, "
                  f"{sum(r['within'] for r in res)}/"
                  f"{len(res)} at the floor or above; best: {mask_label(args.mask_q, args.mask_stat)} "
                  f"{best.get('q', float('nan')):.2%} (live {live_ref['q']:.2%}){per}, objective "
                  f"{best.get('raw', float('nan')):+.3%} (live {live_ref['value']:+.3%}), sigma {es.sigma:.3f} | "
                  f"{best.get('describe', '')} @ {best.get('fee', float('nan')) * 1e4:.1f} bp{extra[extra.find('; total'):] if args.loss_cap > 0 else ''}",
                  flush=True)
            continue
        print(f"gen {gen - 1:3d}: {time.time() - t0:4.0f} s ({t_paths:.0f} on the paths), {len(got)}{f' + {len(got2)}' if two else ''} paths, values {min(vals):+.3%} .. {max(vals):+.3%} "
              f"({sum(r['feasible'] for r in res)}/{len(res)} feasible{extra}), sigma {es.sigma:.3f} | best "
              f"{best['value'] - live_ref.get('value', live_ref['apr']):+.3%} "
              f"vs live: {best.get('describe', '')} @ {best.get('fee', float('nan')) * 1e4:.1f} bp", flush=True)
    CLEANER.shutdown(wait=True)
    if PERSIST_DIR is not None:
        persist_stop(PERSIST_DIR)
        PERSIST_DIR = None
    drop_cache(args)
    print(f"done: {gen} generations; stop {es.stop()}"
          + (f"; no improvement for {args.patience} generations" if stale() else ""), flush=True)


if __name__ == "__main__":
    main()
