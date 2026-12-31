"""Evaluate one generation's candidates on paths. For each path id: build its 1 s feed and 12 s tape, run fxopt with
the candidates x the base-fee sweep as one grid (or the candidates alone, each at its own fee, when the generation
has no fees), keep the metrics the optimizer needs as <out>/<id>.npz (each an array
[candidates, fees]) and delete the inputs. Ids already done are skipped, so a run can be restarted.

  .venv/bin/python scans/opt_cma/evaluate.py --gen results/<run>/gen-0003.json --ids 1-500 --procs 6 --workers 24 \\
      --out results/<run>/eval/gen-0003
  --job GEN IDS OUT (repeatable)   several generation files (e.g. F4 and Generator A) in one pool of --procs
  --cache <run>:f4,genay           keep these sources' inputs on this host for the run's next generations (the paths
                                   are the same in every generation; ~0.75 GB a path in /tmp, which is RAM on the
                                   blades); the builds then happen once (Generator A's take 10-17 s, F4's 2 s)

Sources (the generation file's "source"):
  f4    F4 seeds over 2026-01-01 .. 2026-12-05 20:00 as scans/lib builds them with SCAN_END=1205 (id 0: the real tape)
  gena  Generator A windows as scans/gena_112d builds them (id 100 k + s: start k, s = 0 the real tape, else seed s - 1)
  gena2y  Generator A's full-record calendar (2024-01-02, 1033 days, full-history donors: in-sample) cropped to
        2025-01-01 .. 2026-10-31, where its history ends, 668 days, and shifted to open at the real price (id = seed + 1;
        id 0 the real tape of that window)
  genay  Generator A by year: same-year donors on the extended source (generator_a/extended, GENA_SOURCE=extended), over
        a calendar-year window (SCAN_WINDOW=y2018 .. y2026), opening at the real price (id = seed + 1; id 0 the real
        tape of the year)
F4 over 2025-01-01 .. 2026-12-05 instead: SCAN_WINDOW=2025-26; one calendar year: SCAN_WINDOW=y<year>, F4 continued from
the real price on 1 January (scans/lib/gridscan.py; before 2024-11 the real seconds need SCAN_KLINES).
The oracle feed: the path itself, or for F4 as SCAN_ORACLE sets it (scans/lib/gridscan.py: pyth, shift<+-bp>).
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")  # the F4 window to 2026-12-05: read by gridscan when it is imported

import argparse  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import shutil  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "walkforward"))
from runner import EVALUATOR, FXOPT_CMD, SCRATCH, evaluator_wrapper, parse_ids  # noqa: E402
from gridscan import ORACLE, ROOT, T0, VOL_LEAN, WIN, WINDOW, YEAR_WINDOW, f4_window_path, oracle_for  # noqa: E402
from windows import Library, config_for, downscale, write_inputs  # noqa: E402
from space import FEE_KEY  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402

OPT_METRICS = ["yb_apy", "yb_apy_par", "yb_par_valid", "yb_trd_log_avg", "yb_pressure_frac_avg", "yb_trd_max_7d",
               "yb_trd_max", "yb_trd_final", "yb_external_growth_eth", "yb_apy_gm60", "yb_apy_gm60_worst",
               "yb_apy_gm60_floor_share",
               "max_7d_rel_price_diff", "n_rebalances", "donated_apy", "elapsed_ms",
               # the research reserve and RPF driver (patches/twocrypto-reserve.patch; -1 while off)
               "pool_reserve_avg", "pool_reserve_min", "pool_reserve_final", "yb_releverage_trades", "yb_debt_ratio_max", "pool_rpf_eff_avg", "pool_rpf_profit_avg",
               "pool_regime_closed_share", "pool_detached_share",
               "yb_trd_tail90_avg", "yb_trd_tail90_min", "yb_gap_tail90_avg", "yb_lag_tail90_avg", "yb_lag_tail90_min", "yb_gap_tail90_min",
               "yb_detach_day", "yb_detached_share",  # the mean TRD over the last 90 days (patches/harness-yb-trd-tail.patch)
               "yb_stop_day", "yb_stop_growth", "yb_stop_kind",  # the settings' own life (harness-yb-stop-growth.patch)
               "yb_pain_episodes", "yb_pain_days"]  # max pain (harness-yb-pain.patch)
CAND_AXIS = "opt.candidate"
# the LevAMM's spare crvUSD as a multiple of a fresh pool's debt ([session] yb_cash_multiplier; the live config's 3): it
# pays every re-lever up and the debt interest and only deleveraging refills it, so a rally above ~2x ran it dry and
# the position could not re-lever after it. User, 2026-12-20: assume an unlimited crvUSD allocation (governance votes
# more whenever needed). 1000x the debt is never reached; carried states: wf_paths.carry cash_topup.
YB_CASH = 1000.0
GENA2Y_T0, GENA2Y_DAYS = 1735689600, 668  # 2025-01-01 .. 2026-10-31 00:00 UTC, the end of Generator A's full record
GENA_FULL = ("2024-01-02", 1033, 1704153600)  # its full-record calendar: start, days, start in s
GEN: dict = {}
LIB: Library | None = None
WRAPPER: Path | None = None
POLICY: dict | None = None  # None: the live config's report_lean; else gridscan.VOL_LEAN
JOBS: list[dict] = []  # per --job: its generation, out dir, ids to do, policy and evaluator wrapper
CACHE: Path | None = None  # --cache: this host's store of path inputs, kept across the run's generations
CACHE_SOURCES: set[str] = set()
CACHE_IDLE_H = 12  # a cache no evaluation touched for this long belongs to a finished (or dead) run
REPORT_LEAN_PARAMS = 9  # report_lean's parameter count: a candidate key policy_params.N with N >= 9 is vol_lean's


def policy_of(cands: list[dict]) -> dict | None:
    """vol_lean when any candidate sets one of its own parameters (space.py: vol_e, vol_hl, vol_min_fee), else None.
    The other candidates then run with vol_lean's defaults, elasticity 0: report_lean exactly."""
    for c in cands:
        if any(k.startswith("policy_params.") and int(k.split(".")[1]) >= REPORT_LEAN_PARAMS for k in c):
            return VOL_LEAN
    return None


def with_harvest(cands: list[dict]) -> list[dict]:
    """With a walk-forward spec's "harvest": [harvest_gap, restore_gap, period_s] (user, 2026-12-22), every candidate,
    live included, runs under the on-chain RPF controller (pool.harvest_gap ...; patches/twocrypto-rpf-harvest.patch:
    RPF 100% from a reserve gap vp / lp_xcp_profit - 1 >= harvest_gap until <= restore_gap, the candidate's own RPF
    otherwise). Needs an evaluator built with that patch (the spec's "evaluator")."""
    h = (GEN.get("wf") or {}).get("harvest") if GEN.get("source") == "wf" else None
    if not h:
        return cands
    keys = {"pool.harvest_gap": float(h[0]), "pool.restore_gap": float(h[1]), "pool.harvest_period_s": float(h[2])}
    return [{**c, **keys} for c in cands]


def with_stop(cands: list[dict]) -> list[dict]:
    """With a walk-forward spec's "stop": [mode, side, delay_days, max_days] (user, 2026-12-30: "what if the APR in the
    metric is over time till the next re-decision in the F4 continuation"), every candidate, live included, measures
    its own life on each path - to the walk-forward's next re-decision trigger for the decision's mode (1: regular
    settings, 2: catch-up settings on that side) plus the vote's delay, at most max_days - and its fundamental growth
    over it (yb_stop_day / yb_stop_growth / yb_stop_kind; patches/harness-yb-stop-growth.patch, metrics only; needs
    the spec's "evaluator" built with it)."""
    w = (GEN.get("wf") or {}) if GEN.get("source") == "wf" else {}
    # the spec's "tail_days" (user, 2026-12-31: "at least one moment attached 3 months after the decision"): the tail
    # metrics (yb_*_tail90_*: G90, T90) over the run's last tail_days instead of 90 - on a 91-day window, 30 gives days
    # 61-91 (patches/harness-yb-tail-days.patch; needs the spec's "evaluator" built with it)
    if w.get("tail_days"):
        cands = [{**c, "pool.tail_days": float(w["tail_days"])} for c in cands]
    s = w.get("stop")
    if not s:
        return cands
    keys = {"pool.stop_mode": float(s[0]), "pool.stop_side": float(s[1]), "pool.stop_delay_days": float(s[2]),
            "pool.stop_max_days": float(s[3])}
    # max pain (user, 2026-12-30: "every detachment scored as if it was paying max rate + min rpf"): the spec's "pain":
    # [donation_apy, rpf, hold_up] - after each detachment on the path the catch-up at these (A kept) until back on
    # the price, then the settings again (harness-yb-pain.patch; regular settings, stop mode 1, only)
    p = (GEN.get("wf") or {}).get("pain")
    if p and float(s[0]) == 1:
        keys.update({"pool.pain_donation_apy": float(p[0]), "pool.pain_rpf": float(p[1]), "pool.pain_hold_up": float(p[2])})
    return [{**c, **keys} for c in cands]


def padded(cands: list[dict]) -> list[dict]:
    """The candidates with the same keys, as fxopt's mapping axis needs: a policy parameter one of them leaves out at
    the policy's default (vol_lean's own ones: elasticity 0, so report_lean exactly)."""
    keys = list(dict.fromkeys(k for c in cands for k in c))
    out = []
    for c in cands:
        missing = [k for k in keys if k not in c]
        if any(not (POLICY and k.startswith("policy_params.")) for k in missing):
            raise SystemExit(f"candidates set different keys: {missing}")
        out.append({**c, **{k: POLICY["defaults"][int(k.split(".")[1])] for k in missing}})
    return out


def build_path(i: int):
    """(window, per-second log series) of path i for the generation's source."""
    if GEN["source"] == "wf":  # the yearly walk-forward (walkforward/wf_paths.py): the window and the path from gen["wf"]
        import wf_paths
        return wf_paths.window(GEN["wf"]), wf_paths.path(GEN["wf"], i)
    if GEN["source"] == "gena":
        sys.path.insert(0, str(HERE.parent / "gena_112d"))
        from common import H as GH, STARTS, split
        from run_scan import gena_log, real_log
        from windows import Window
        k, s = split(i)
        L = real_log(STARTS[k])
        if s == 0:
            return Window(f"g{k:02d}", STARTS[k], GH), L
        S, _ = gena_log(STARTS[k], s - 1)
        return Window(f"g{k:02d}", STARTS[k], GH), S - S[0] + L[0]
    if GEN["source"] == "gena2y":
        from windows import CACHE, E0, E1, Window
        win = Window("g2y", GENA2Y_T0, GENA2Y_DAYS * 24)
        n = win.nsec + 1
        close = np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))
        L0 = float(np.log(close[GENA2Y_T0 - 1 - E0]))  # the real price at the start, as real_price reads it
        if i == 0:
            return win, np.log(np.asarray(close[GENA2Y_T0 - 1 - E0:GENA2Y_T0 - 1 - E0 + n]))
        sys.path.insert(0, str(HERE.parent / "gena_112d"))
        from common import GENA_DIR
        if str(GENA_DIR) not in sys.path:
            sys.path.insert(0, str(GENA_DIR))
        from calendar_blocks import generate
        start, days, t_start = GENA_FULL
        a = GENA2Y_T0 - t_start
        p = generate(start, days, i - 1, "full-history")
        S = np.log(np.array(p.close[a:a + n, 0]))
        del p
        return win, S - S[0] + L0
    if GEN["source"] == "scen":  # stylised scenario paths (scenarios.py): hourly ln price from 0, and hourly sigma
        Z = scen_paths(GEN["scen_file"])
        return WIN, downscale(LIB, Z["logp"][i] + LIB.L[0], Z["sigma"][i], np.random.default_rng([i, 104729]))
    if i == 0:
        return WIN, LIB.L
    if GEN["source"] == "genay":
        return WIN, genay_log(i - 1) + LIB.L[0]
    logp, sig = f4_window_path(i, float(np.exp(LIB.L[0])))
    return WIN, downscale(LIB, logp, sig, np.random.default_rng([i, 104729]))


_SCEN: dict = {}


def scen_paths(f: str) -> dict:
    """The scenario file's arrays (loaded once per process)."""
    if f not in _SCEN:
        z = np.load(f)
        _SCEN[f] = {"logp": z["logp"], "sigma": z["sigma"]}
    return _SCEN[f]


def genay_window() -> tuple[int, int]:
    """Generator A's window for the calendar-year window: from the Monday on or before 1 January, whole weeks to cover
    the scan window."""
    monday = T0 - ((T0 // 86400 + 3) % 7) * 86400  # 1970-01-01 was a Thursday
    days = -(-(T0 + WIN.nsec - monday) // (7 * 86400)) * 7
    return monday, days


def genay_log(seed: int) -> np.ndarray:
    """ln BTC of same-year Generator A seed `seed` over the scan window, opening at 0 (the extended source)."""
    os.environ["GENA_SOURCE"] = "extended"  # read when calendar_blocks is first imported in this process
    sys.path.insert(0, str(HERE.parent / "gena_112d"))
    from common import GENA_DIR
    if str(GENA_DIR) not in sys.path:
        sys.path.insert(0, str(GENA_DIR))
    from calendar_blocks import generate
    from calendar_blocks import _constants as GC
    assert GC.EXTENDED, "calendar_blocks was imported before GENA_SOURCE=extended was set"
    origin, days = genay_window()
    a = T0 - origin
    p = generate(origin, days, seed, "same-year")
    S = np.log(np.array(p.close[a:a + WIN.nsec + 1, 0]))
    del p
    return S - S[0]


_FIELD_CACHE: dict = {}


def _evaluator_has(field: str) -> bool:
    """Whether the evaluator this job runs knows a metric field (2026-12-26: yb_gap_tail90_min exists only in evaluators
    built with patches/harness-yb-gap-tail-min.patch; the others reject a request for it)."""
    ev = str((GEN.get("wf") or {}).get("evaluator") or EVALUATOR)
    if (ev, field) not in _FIELD_CACHE:
        try:
            _FIELD_CACHE[(ev, field)] = field.encode() in Path(ev).read_bytes()
        except OSError:
            _FIELD_CACHE[(ev, field)] = False
    return _FIELD_CACHE[(ev, field)]


OPTIONAL_METRICS = ("yb_gap_tail90_min", "yb_detach_day", "yb_detached_share",  # the two: harness-yb-detach-day.patch
                    "yb_stop_day", "yb_stop_growth", "yb_stop_kind",  # harness-yb-stop-growth.patch
                    "yb_pain_episodes", "yb_pain_days")  # harness-yb-pain.patch


def config(win, tape: Path, feed: Path, template: Path, run_id: str, workers: int) -> str:
    """The live fxopt config on this path's inputs, with the optimizer's metrics and the candidates x fees as axes."""
    out, section = [], ""
    for line in config_for(win, tape, feed, template, run_id).splitlines():
        key = line.split("=")[0].strip()
        if line.startswith("["):
            section = line.strip()
        if POLICY and section == "[compiled_policy]" and key in ("id", "header", "parameter_names"):
            line = {"id": f'id = "{POLICY["id"]}"', "header": f'header = "{POLICY["header"]}"',
                    "parameter_names": "parameter_names = [" + ", ".join(f'"{n}"' for n in POLICY["names"]) + "]"}[key]
        elif POLICY and section == "[candidate.defaults]" and key == "policy_params":
            line = f"policy_params = {POLICY['defaults']}"
        elif key == "evaluator":
            line = f'evaluator = "{WRAPPER}"'
        elif key == "metric_fields":
            extra = ["pool_harvest_share"] if (GEN.get("wf") or {}).get("harvest") and GEN.get("source") == "wf" else []
            fields = [m for m in OPT_METRICS + extra if m not in OPTIONAL_METRICS or _evaluator_has(m)]
            line = "metric_fields = [" + ", ".join(f'"{m}"' for m in fields) + "]"
        elif key == "workers":
            line = f"workers = {workers}"
        elif key == "yb_cash_multiplier" and section == "[session]":
            line = f"yb_cash_multiplier = {YB_CASH!r}"
        elif key == "batch_size":  # fxopt sends one batch at a time and waits for all of it: 16 cells per evaluator
            line = f"batch_size = {max(8, 16 * workers)}"  # keep them busy (8 left 10 evaluators half idle)
        out.append(line)
    cands = "[" + ", ".join("{ " + ", ".join(f'"{k}" = {float(v)!r}' for k, v in c.items()) + " }"
                            for c in padded(with_stop(with_harvest(GEN["candidates"])))) + "]"
    out += ["", "[candidate.axes]", f'"{CAND_AXIS}" = {cands}']
    if GEN["fees"]:  # none: every candidate carries its own base fee (optimize.py --fee-mode searched)
        out.append(f'"{FEE_KEY}" = {[float(f) for f in GEN["fees"]]}')
    return "\n".join(out) + "\n"


def use_job(j: int) -> dict:
    """Job j's generation as the module's globals (a forked worker's own copy)."""
    global POLICY, WRAPPER
    job = JOBS[j]
    GEN.clear()
    GEN.update(job["gen"])
    POLICY, WRAPPER = job["policy"], job["wrapper"]
    return job


def build_inputs(i: int, work: Path):
    """Path i's window and its tape, feed and template, written into work."""
    win, S = build_path(i)
    oracle = oracle_for(i, S) if GEN["source"] == "f4" else None
    tape, feed, template = write_inputs(win, S, work, oracle=oracle)
    if GEN["source"] == "wf":  # the path's starting checkpoint and its dumps
        import wf_paths
        wf_paths.carry(GEN["wf"], i, template)
    return win, tape, feed, template


def inputs_digest() -> str:
    """What a path's inputs depend on besides its id: the source and its window / state carry / generator, and the scan
    settings. Part of the cache key (2026-12-20: a run killed mid-search left its cache under its run name, and a later
    run of the same name but another window and starting state read those paths)."""
    import hashlib
    spec = {"source": GEN["source"], "wf": GEN.get("wf"),
            **{k: os.environ.get(k, "") for k in ("SCAN_WINDOW", "SCAN_END", "SCAN_F4", "SCAN_ORACLE", "SCAN_KLINES",
                                                  "SCAN_MIRROR", "GENA_SOURCE")}}
    return hashlib.sha1(json.dumps(spec, sort_keys=True, default=str).encode()).hexdigest()[:10]


def inputs(i: int, work: Path):
    """Path i's window and inputs: built into the work dir, or with --cache from this host's cache (built there by the
    first generation that needs it: every generation of a run evaluates the same paths)."""
    src = GEN["source"]
    if CACHE is None or src not in CACHE_SOURCES:
        return build_inputs(i, work)
    key = CACHE / f"{src}-{inputs_digest()}-{i:04d}"
    if not (key / "done").exists():
        tmp = CACHE / f".{src}-{i:04d}.{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        build_inputs(i, tmp)
        (tmp / "done").touch()
        try:
            os.rename(tmp, key)
        except OSError:  # another process built it meanwhile
            shutil.rmtree(tmp, ignore_errors=True)
    os.utime(key)
    if src == "wf":
        import wf_paths
        return wf_paths.window(GEN["wf"]), key / "tape.npz", key / "feed.npz", key / "template.json"
    return WIN, key / "tape.npz", key / "feed.npz", key / "template.json"


def run_one(task: tuple[int, int, int]) -> str:
    j, i, workers = task
    job = use_job(j)
    out_dir = job["out"]
    dest = out_dir / f"{i:04d}.npz"
    if dest.exists():
        return f"{i:4d}: already done"
    t0 = time.time()
    work = SCRATCH / f"opt-{i:04d}-{socket.gethostname()}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    win, tape, feed, template = inputs(i, work)
    work.mkdir(parents=True, exist_ok=True)
    cfg = work / "opt.toml"
    cfg.write_text(config(win, tape, feed, template, f"opt-{i:04d}", workers))
    t_build = time.time() - t0
    for attempt in range(3):  # fxopt's fleet now and then reads a late batch reply at close (ProtocolViolationError):
        shutil.rmtree(work / "run", ignore_errors=True)  # the path is fine, so run it again rather than wait for a stall
        proc = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], capture_output=True,
                              text=True, env={**os.environ, "MPLBACKEND": "Agg"})
        if not proc.returncode or "ProtocolViolationError" not in proc.stderr + proc.stdout:
            break
    tag = f"{GEN['source']} {i:4d}" if len(JOBS) > 1 else f"{i:4d}"
    if proc.returncode:
        shutil.rmtree(work, ignore_errors=True)
        return f"{tag}: FAILED\n{proc.stdout[-1500:]}\n{proc.stderr[-3000:]}"
    m = load_run(work / "run")
    n, k = len(GEN["candidates"]), max(1, len(GEN["fees"]))
    swap = bool(GEN["fees"]) and sorted([CAND_AXIS, FEE_KEY])[0] != CAND_AXIS  # fxopt orders the axes by name
    grid = lambda a: (np.asarray(a, float).reshape(k, n).T if swap else np.asarray(a, float).reshape(n, k))  # noqa: E731
    res = {name: grid(m[name]) for name in OPT_METRICS + ["pool_harvest_share"] if name in m}
    if GEN["source"] == "wf":  # the reserve the path inherits (optimize.floor_apy: the net floor's endowment)
        import wf_paths
        res["pool_reserve_start"] = np.full((n, k), wf_paths.start_reserve(GEN["wf"], i))
    tmp = out_dir / f".{i:04d}.{os.getpid()}.npz"
    with open(tmp, "wb") as fh:  # synced before the rename: the head node opens fresh files much faster
        np.savez(fh, status=grid(m["status"]), host=np.array(socket.gethostname()), build_s=t_build,
                 run_s=time.time() - t0 - t_build, **res)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, dest)
    shutil.rmtree(work, ignore_errors=True)
    return f"{tag}: built {t_build:.0f}s, {n} x {k} cells {time.time() - t0 - t_build:.0f}s on {socket.gethostname()}"


def sweep() -> None:
    """Delete this user's dead leftovers on this host: work dirs of processes that no longer run (killed paths leave
    their ~0.75 GB of inputs in /tmp, which is RAM on the blades) and input caches unused for CACHE_IDLE_H hours."""
    host, me = socket.gethostname(), os.getuid()
    for d in SCRATCH.glob(f"opt-*-{host}-*"):
        try:
            pid = int(d.name.rsplit("-", 1)[1])
            if d.stat().st_uid == me and not Path(f"/proc/{pid}").exists():
                shutil.rmtree(d, ignore_errors=True)
        except (ValueError, OSError):
            pass
    for d in (SCRATCH / "cache").glob("*"):
        try:
            if d.stat().st_uid == me and time.time() - d.stat().st_mtime > CACHE_IDLE_H * 3600:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def main() -> None:
    global LIB, CACHE, CACHE_SOURCES
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gen", help="the generation file (with --ids and --out; or --job)")
    ap.add_argument("--ids")
    ap.add_argument("--out")
    ap.add_argument("--job", nargs=3, action="append", default=[], metavar=("GEN", "IDS", "OUT"),
                    help="a generation file, its ids and its out dir; several jobs share one pool of --procs")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--cache", default="", help="TAG:SOURCES, e.g. myrun:f4,genay: keep these sources' path inputs on "
                    "this host (SCRATCH/cache/TAG, ~0.75 GB a path for 2026) for the next generations")
    args = ap.parse_args()
    jobs = ([(args.gen, args.ids, args.out)] if args.gen else []) + [tuple(j) for j in args.job]
    if not jobs:
        raise SystemExit("--gen/--ids/--out or --job")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    sweep()
    if args.cache:
        tag, _, sources = args.cache.partition(":")
        CACHE_SOURCES = set(sources.split(",")) - {""}
        if CACHE_SOURCES - {"f4", "genay", "wf"}:
            raise SystemExit(f"--cache: only f4 and genay paths (on the scan window), not {CACHE_SOURCES}")
        CACHE = SCRATCH / "cache" / tag
        CACHE.mkdir(parents=True, exist_ok=True)
        os.utime(CACHE)  # in use: sweep() keeps it
    for gen_file, ids, out in jobs:
        gen = json.loads(Path(gen_file).read_text())
        if gen["source"] == "genay" and not YEAR_WINDOW:
            raise SystemExit(f"genay: a calendar-year window (SCAN_WINDOW=y2018 .. y2026), not {WINDOW}")
        if gen["source"] not in ("f4", "genay") and ORACLE != "binance":
            raise SystemExit(f"SCAN_ORACLE={ORACLE}: only for F4 paths")
        policy = policy_of(gen["candidates"])
        out_dir = Path(out)
        out_dir.mkdir(parents=True, exist_ok=True)
        JOBS.append({"gen": gen, "out": out_dir, "policy": policy, "file": Path(gen_file),
                     "wrapper": evaluator_wrapper(Path(policy["evaluator"]) if policy else
                                                  Path((gen.get("wf") or {}).get("evaluator") or EVALUATOR)),
                     "ids": [i for i in parse_ids(ids) if not (out_dir / f"{i:04d}.npz").exists()]})
    if any(job["gen"]["source"] in ("f4", "genay", "scen") for job in JOBS):
        LIB = Library.load(WIN)  # before forking: the workers share it
    for job in JOBS:  # the walk-forward's conditioning state and texture, before forking too
        if job["gen"]["source"] == "wf":
            import wf_paths
            wf_paths.prepare(job["gen"]["wf"])
    each = max(1, args.workers // args.procs)
    for job in JOBS:
        print(f"{socket.gethostname()}: {job['file'].name} ({job['policy']['id'] if job['policy'] else 'report_lean'}): "
              f"{len(job['gen']['candidates'])} candidates x {len(job['gen']['fees'])} fees on {len(job['ids'])} paths "
              f"({job['gen']['source']}){' (inputs cached)' if CACHE and job['gen']['source'] in CACHE_SOURCES else ''}"
              f", {args.procs} at a time, {each} evaluators each", flush=True)
    # the slow builds first (Generator A's take 10-17 s, F4's 2 s), so no process is left with one at the end
    order = sorted(range(len(JOBS)), key=lambda j: JOBS[j]["gen"]["source"] == "f4")
    tasks = [(j, i, each) for j in order for i in JOBS[j]["ids"]]
    with mp.get_context("fork").Pool(args.procs) as pool:
        for msg in pool.imap_unordered(run_one, tasks):
            print(time.strftime("%H:%M:%S"), msg, flush=True)


if __name__ == "__main__":
    main()
