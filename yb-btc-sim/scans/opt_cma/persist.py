"""[persist.py] A search's evaluations on one host with persistent per-path simulator sessions (user, 2027-01-02:
"paths don't need to be rebuilt across generations"; prof_path.py: of a path's ~2.1 s fxopt run, ~0.6 s was Python
start-up and ~0.85 s the evaluator building its per-second structures - the same every generation - and ~0.47 s the
simulation of 16 settings).

One daemon per host and search run (started by optimize.py with OPT_PERSIST=1, see persist_dispatch there). It keeps
one evaluator process (`serve`) with one open session per path it has seen: the session loads and builds the path once,
and every generation's candidates are sent to it as a point batch (the evaluator takes one registered grid per session,
so not as a grid): fxopt's own grid of the generation's config, each position made into a candidate as fxopt's replay
does it (results.GridResults.candidate_at), with the grid's ordinals and candidate ids. Each path's result is written as evaluate.py's run_one writes it (same keys, shapes and status
codes; host, build_s - the session's set-up, 0 once open - and run_s - this generation's evaluation), but all of a
host's paths of a job in one bundle file (<out>/bundle-<host>-<job>.npz: ids, host, and every per-path key stacked on a
first axis; optimize.load_bundle unpacks it): 112 per-path files with an fsync each on ceph took longer than the
simulation (median 0.5-1.5 s a file).

Jobs: optimize.py writes <run>/persist/<host>/job-NNNNN.json ({"jobs": [[gen_file, ids, out], ...], "each": workers
per evaluator, "procs": paths at a time}); the daemon takes them in order. It touches <host>/alive every 2 s, and
exits - closing every session - on <run>/persist/stop, when the run directory is gone, or after --idle-s without a
job. Inputs come from this host's cache (evaluate.py --cache), built in a fork pool set up before any thread exists.

  python persist.py --run-dir <run> --host <name> --procs 64 --cache <tag>:wf   (from scans/opt_cma; optimize.py starts it)
"""
import argparse
import json
import multiprocessing as mp
import os
import shutil
import signal
import socket
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import evaluate as E  # noqa: E402
from runner import FXOPT  # noqa: E402

# fxopt and its harness client from fxopt's own environment, after this one's packages (our numpy stays first)
for _p in (FXOPT / "src", FXOPT.parent / "curve-fx-arb-harness" / "python" / "src",
           *sorted((FXOPT / ".venv" / "lib").glob("python3*/site-packages"))):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))
from fxopt.candidates import candidate_id  # noqa: E402
from fxopt.config import RunConfig  # noqa: E402
from fxopt.contract import Candidate  # noqa: E402
from fxopt.placement import local_client_factory  # noqa: E402
from fxopt.results import _STATUS_TO_CODE  # noqa: E402
from fxopt.run import _evaluator_policy_contract, _grid_request, open_session_request  # noqa: E402

HOST = socket.gethostname()
LOG_LOCK = threading.Lock()


def log(msg: str) -> None:
    with LOG_LOCK:
        print(time.strftime("%H:%M:%S"), msg, flush=True)


def field(value, name, default=None):
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def spec_key(gen: dict, policy, wrapper) -> str:
    """What a path's session depends on besides the path: its source, walk-forward spec, policy and evaluator."""
    return json.dumps({"source": gen["source"], "wf": gen.get("wf"), "policy": policy, "wrapper": str(wrapper)},
                      sort_keys=True, default=str)


class Session:
    """One path's evaluator process and open session."""

    def __init__(self, i: int, key: str, each: int):
        t0 = time.time()
        self.i, self.key, self.seq = i, key, 0
        self.work = E.SCRATCH / f"persist-{i:04d}-{HOST}-{os.getpid()}"
        shutil.rmtree(self.work, ignore_errors=True)
        self.inputs = E.inputs(i, self.work)  # a cache hit: built by the pool beforehand
        self.work.mkdir(parents=True, exist_ok=True)
        cfg = self.work / "opt.toml"
        cfg.write_text(E.config(*self.inputs, f"opt-{i:04d}", each))
        config = RunConfig.from_toml(cfg)
        self.sid = config.run_id
        self.fields = tuple(sorted(config.metric_fields))  # as fxopt's fleet requests them and its writer stores them
        self.defaults = _grid_request(config)[1]["candidate_defaults"]
        factory = local_client_factory(config.evaluator, work_dir=config.path.parent, workers=config.workers,
                                       client_options={f"expected_{k}": v
                                                       for k, v in _evaluator_policy_contract(config).items()})
        self.client = factory()
        try:
            self.client.start()
            self.client.open_session(self.sid, **open_session_request(config))
        except Exception:
            self.client.shutdown()
            raise
        self.build_s = time.time() - t0

    def evaluate(self, cands: list) -> dict[str, np.ndarray]:
        """This generation's candidates (job_grid) as one point batch in the open session: load_run's dict."""
        self.seq += 1
        total = len(cands)
        resp = self.client.evaluate_batch([c.to_dict(ordinal=o) for o, c in enumerate(cands)],
                                          metric_fields=list(self.fields), metrics_format="array",
                                          trusted_candidates=True, session_id=self.sid)
        if tuple(field(resp, "metric_fields") or ()) != self.fields:
            raise RuntimeError("evaluator metric_fields do not match the request")
        rows = [r if isinstance(r, dict) else r.model_dump() for r in field(resp, "results", resp)]
        if len(rows) != total or any(r["candidate_id"] != candidate_id(o) for o, r in enumerate(rows)):
            raise RuntimeError("evaluator results out of order or incomplete")
        values = np.asarray([r["metrics"] for r in rows], dtype=np.float64)  # as fxopt's GridResultWriter stores them
        m = {name: values[:, j] for j, name in enumerate(self.fields)}
        m["status"] = np.fromiter((_STATUS_TO_CODE[r.get("status", "ok")] for r in rows), dtype=np.uint8, count=total)
        return m

    def close(self) -> None:
        try:
            self.client.close_session(self.sid)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.client.shutdown()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.work, ignore_errors=True)


SESSIONS: dict[tuple[str, int], Session] = {}
STATS: list[tuple[float, float, float]] = []  # per path of the current job: open, grid, evaluate (s)
JOB_SEQ = 0
SESS_LOCK = threading.Lock()
FIRST_KEY: str | None = None


def build(i: int) -> int:
    """A path's inputs into this host's cache (in a forked worker: the first job's spec, as set before the fork)."""
    E.use_job(0)
    work = E.SCRATCH / f"persist-build-{i:04d}-{HOST}-{os.getpid()}"
    E.inputs(i, work)
    shutil.rmtree(work, ignore_errors=True)
    return i


def job_grid(sess: Session) -> list:
    """This job's candidates: fxopt's grid of the generation's config (the same text as `fxopt run` gets), each
    position made into a point candidate as fxopt's replay does (results.GridResults._candidate_at_row)."""
    cfg = sess.work / "grid.toml"
    cfg.write_text(E.config(*sess.inputs, f"opt-{sess.i:04d}", 1))
    grid = RunConfig.from_toml(cfg).candidate.grid()
    out = []
    for o in range(len(grid)):
        spec = grid.candidate_at(o)
        payload = spec.payload
        if set(payload) - {"policy_params", "pool"} or not isinstance(payload.get("pool"), dict):
            raise RuntimeError(f"candidate payload keys {sorted(payload)}: not a policy_params / pool candidate")
        out.append(Candidate(candidate_id=spec.candidate_id, policy_params=tuple(payload["policy_params"]),
                             pool_overrides=payload["pool"]))
    return out


def run_path(i: int, key: str, each: int, grids: dict, glock: threading.Lock) -> tuple[str, int, dict]:
    t0 = time.time()
    with SESS_LOCK:
        sess = SESSIONS.get((key, i))
    fresh = sess is None
    if fresh:
        sess = Session(i, key, each)
        with SESS_LOCK:
            SESSIONS[(key, i)] = sess
    t_build = time.time() - t0
    dk = json.dumps(sess.defaults, sort_keys=True, default=str)
    with glock:
        grid = grids.get(dk)
        if grid is None:
            grid = grids[dk] = job_grid(sess)
    t1 = time.time()
    try:
        m = sess.evaluate(grid)
    except Exception:
        with SESS_LOCK:
            SESSIONS.pop((key, i), None)
        sess.close()
        raise
    run_s = time.time() - t1
    gen = E.GEN
    n, k = len(gen["candidates"]), max(1, len(gen["fees"]))
    swap = bool(gen["fees"]) and sorted([E.CAND_AXIS, E.FEE_KEY])[0] != E.CAND_AXIS
    grid_ = lambda a: (np.asarray(a, float).reshape(k, n).T if swap else np.asarray(a, float).reshape(n, k))  # noqa: E731
    res = {name: grid_(m[name]) for name in E.OPT_METRICS + ["pool_harvest_share"] if name in m}
    if gen["source"] == "wf":
        import wf_paths
        res["pool_reserve_start"] = np.full((n, k), wf_paths.start_reserve(gen["wf"], i))
    STATS.append((t_build, t1 - t0 - t_build, run_s))
    return ((f"{i:4d}: built {t_build:.0f}s, {n} x {k} cells {run_s:.2f}s on {HOST}"
             + (f" (session opened in {sess.build_s:.2f}s)" if fresh else "")), i,
            {"status": grid_(m["status"]), "build_s": t_build, "run_s": run_s, **res})


def do_job(spec: dict, pool, tpool: ThreadPoolExecutor) -> None:
    each = int(spec.get("each", 1))
    for gen_file, ids, out in spec["jobs"]:
        gen = json.loads(Path(gen_file).read_text())
        policy = E.policy_of(gen["candidates"])
        wrapper = E.evaluator_wrapper(Path(policy["evaluator"]) if policy else
                                      Path((gen.get("wf") or {}).get("evaluator") or E.EVALUATOR))
        out_dir = Path(out)
        out_dir.mkdir(parents=True, exist_ok=True)
        ids = [int(x) for x in str(ids).split(",") if x]
        E.JOBS[:] = [{"gen": gen, "out": out_dir, "policy": policy, "file": Path(gen_file), "wrapper": wrapper,
                      "ids": ids}]
        E.use_job(0)
        key = spec_key(gen, policy, wrapper)
        new = [i for i in ids if (key, i) not in SESSIONS and not (out_dir / f"{i:04d}.npz").exists()]
        log(f"{HOST}: {Path(gen_file).name}: {len(gen['candidates'])} candidates x {len(gen['fees'])} fees on "
            f"{len(ids)} paths ({gen['source']}), {len(new)} new sessions, {spec.get('procs')} at a time, {each} "
            f"evaluators each (persistent)")
        if new and E.CACHE is not None and gen["source"] in E.CACHE_SOURCES:
            if key == FIRST_KEY:  # inputs missing from the cache: built in the fork pool (the first job's spec)
                for _ in pool.imap_unordered(build, new):
                    pass
        grids: dict = {}
        glock = threading.Lock()
        STATS.clear()
        t_job = time.time()
        futs = [tpool.submit(run_path, i, key, each, grids, glock) for i in ids]
        got: list[tuple[int, dict]] = []
        for f in futs:
            try:
                msg, i, r = f.result()
                log(msg)
                got.append((i, r))
            except Exception as err:  # noqa: BLE001  (no result: optimize.py's stall check redispatches it)
                log(f"FAILED: {err!r}\n{traceback.format_exc()[-2000:]}")
        t_eval = time.time() - t_job
        if got:  # one bundle: every per-path key stacked on a first axis (optimize.load_bundle)
            global JOB_SEQ
            JOB_SEQ += 1
            keys = list(got[0][1])
            dest = out_dir / f"bundle-{HOST}-{JOB_SEQ:05d}.npz"
            tmp = out_dir / f".bundle-{HOST}-{JOB_SEQ:05d}.{os.getpid()}.npz"
            with open(tmp, "wb") as fh:
                np.savez(fh, ids=np.array([i for i, _ in got], dtype=np.int64), host=np.array(HOST),
                         **{k_: np.stack([np.asarray(r[k_]) for _, r in got]) for k_ in keys})
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, dest)
        if STATS:  # where the job's time went: slots busy evaluating vs opening sessions / building grids / writing
            wall = time.time() - t_job
            op, gr, ev = (np.array(x) for x in zip(*STATS))
            slots = min(max(1, int(spec.get("procs") or 1)), len(STATS))
            log(f"{HOST}: job done: {len(STATS)} paths in {wall:.2f} s (bundle written in {wall - t_eval:.2f} s); per "
                f"path: evaluate median {np.median(ev):.2f} s (p90 {np.percentile(ev, 90):.2f}), open {op.sum():.1f} s "
                f"total, grid {gr.sum():.2f} s total; {ev.sum() / (t_eval * slots):.0%} of {slots} slots busy evaluating")


def main() -> None:
    global FIRST_KEY
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--host", default=HOST)
    ap.add_argument("--procs", type=int, default=64)
    ap.add_argument("--cache", default="")
    ap.add_argument("--idle-s", type=float, default=900.0)
    a = ap.parse_args()
    base = Path(a.run_dir) / "persist"
    hd = base / a.host
    hd.mkdir(parents=True, exist_ok=True)
    E.SCRATCH.mkdir(parents=True, exist_ok=True)
    E.sweep()
    if a.cache:
        tag, _, sources = a.cache.partition(":")
        E.CACHE_SOURCES = set(sources.split(",")) - {""}
        E.CACHE = E.SCRATCH / "cache" / tag
        E.CACHE.mkdir(parents=True, exist_ok=True)
        os.utime(E.CACHE)
    (hd / "alive").write_text(f"{os.getpid()} starting\n")
    # the first job: its spec set up (conditioning state, library) before the fork pool, as evaluate.py does
    seq = 0
    t_last = time.time()
    while not (hd / f"job-{seq:05d}.json").exists():
        if (base / "stop").exists() or time.time() - t_last > a.idle_s:
            return
        (hd / "alive").touch()
        time.sleep(0.2)
    first = json.loads((hd / f"job-{seq:05d}.json").read_text())
    gen = json.loads(Path(first["jobs"][0][0]).read_text())
    policy = E.policy_of(gen["candidates"])
    wrapper = E.evaluator_wrapper(Path(policy["evaluator"]) if policy else
                                  Path((gen.get("wf") or {}).get("evaluator") or E.EVALUATOR))
    E.JOBS[:] = [{"gen": gen, "out": Path(first["jobs"][0][2]), "policy": policy, "file": Path(first["jobs"][0][0]),
                  "wrapper": wrapper, "ids": []}]
    FIRST_KEY = spec_key(gen, policy, wrapper)
    if gen["source"] in ("f4", "genay", "scen"):
        E.LIB = E.Library.load(E.WIN)
    if gen["source"] == "wf":
        import wf_paths
        wf_paths.prepare(gen["wf"])
    pool = mp.get_context("fork").Pool(a.procs)  # before any thread
    stop_evt = threading.Event()

    def heartbeat():
        while not stop_evt.wait(2.0):
            try:
                (hd / "alive").write_text(f"{os.getpid()} {len(SESSIONS)} sessions\n")
            except OSError:
                pass
    threading.Thread(target=heartbeat, daemon=True).start()
    tpool = ThreadPoolExecutor(a.procs)

    def shutdown(*_):
        stop_evt.set()
        with SESS_LOCK:
            ss = list(SESSIONS.values())
            SESSIONS.clear()
        with ThreadPoolExecutor(32) as ex:
            list(ex.map(lambda s: s.close(), ss))
        pool.terminate()
        try:
            (hd / "alive").unlink()
        except OSError:
            pass
        log(f"{HOST}: persistent evaluator stopped ({len(ss)} sessions closed)")
        os._exit(0)
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGHUP, shutdown)
    try:
        while True:
            f = hd / f"job-{seq:05d}.json"
            if f.exists():
                do_job(json.loads(f.read_text()), pool, tpool)
                seq += 1
                t_last = time.time()
                continue
            if (base / "stop").exists() or not base.parent.exists() or time.time() - t_last > a.idle_s:
                break
            time.sleep(0.1)
    finally:
        shutdown()


if __name__ == "__main__":
    main()
