"""[prof_path.py] Where one path's simulation run spends its time (user, 2027-01-02: "we should aim for majority of time
being actually the simulation itself"). Sets up one path of a generation file exactly as evaluate.py does (its inputs
in this host's cache under --tag), writes the fxopt config for the first N settings, and times:
  - the fxopt CLI's import alone;
  - `fxopt run` end to end for each N (--reps times), and evaluate.load_run on its output;
  - with --cprofile, a cProfile of one `fxopt run` (top functions by cumulative time).
Measurement only; the work dirs and (unless --keep-cache) the cached inputs are removed at the end.

  python prof_path.py --gen <gen-XXXX.json> --id 16 --n 1,16 --workers 2 --reps 3 [--cprofile]   (from scans/opt_cma;
  SCAN_WINDOW / SCAN_F4 / SCAN_KLINES / SCAN_END / SCAN_ORACLE as the search's dispatch sets them)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
import evaluate as E  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", required=True)
    ap.add_argument("--id", type=int, default=16)
    ap.add_argument("--n", default="1,16")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--tag", default="profpath")
    ap.add_argument("--cprofile", action="store_true")
    ap.add_argument("--strace", action="store_true", help="a process / input-open timeline of one run under strace")
    ap.add_argument("--keep-cache", action="store_true")
    a = ap.parse_args()
    E.SCRATCH.mkdir(parents=True, exist_ok=True)
    E.CACHE_SOURCES = {"wf", "f4", "genay"}
    E.CACHE = E.SCRATCH / "cache" / a.tag
    E.CACHE.mkdir(parents=True, exist_ok=True)
    gen = json.loads(Path(a.gen).read_text())
    policy = E.policy_of(gen["candidates"])
    E.JOBS.append({"gen": gen, "out": Path("/dev/null"), "policy": policy, "file": Path(a.gen),
                   "wrapper": E.evaluator_wrapper(Path(policy["evaluator"]) if policy else
                                                  Path((gen.get("wf") or {}).get("evaluator") or E.EVALUATOR)),
                   "ids": [a.id]})
    if gen["source"] == "wf":
        import wf_paths
        wf_paths.prepare(gen["wf"])
    E.use_job(0)
    t = time.time()
    work = E.SCRATCH / f"prof-{a.id:04d}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    win, tape, feed, template = E.inputs(a.id, work)
    print(f"inputs (built or cached): {time.time() - t:.2f} s; tape {tape.stat().st_size / 1e6:.0f} MB, feed "
          f"{feed.stat().st_size / 1e6:.0f} MB", flush=True)
    work.mkdir(parents=True, exist_ok=True)
    fx_py = Path(E.FXOPT_CMD[0]).parent / "python"
    t = time.time()
    subprocess.run([str(fx_py), "-c", "import fxopt.cli"], check=True)
    print(f"fxopt CLI import in a fresh interpreter: {time.time() - t:.2f} s", flush=True)
    all_c = list(gen["candidates"])
    for n in map(int, a.n.split(",")):
        E.GEN["candidates"] = all_c[:n]
        cfg = work / f"opt-{n}.toml"
        cfg.write_text(E.config(win, tape, feed, template, f"prof-{n}", a.workers))
        walls, loads = [], []
        for _ in range(a.reps):
            out = work / f"run-{n}"
            shutil.rmtree(out, ignore_errors=True)
            t = time.time()
            p = subprocess.run(E.FXOPT_CMD + ["run", str(cfg), "--output", str(out)], capture_output=True, text=True,
                               env={**os.environ, "MPLBACKEND": "Agg"})
            walls.append(time.time() - t)
            if p.returncode:
                print(p.stdout[-800:], p.stderr[-1500:])
                raise SystemExit(f"fxopt run failed for {n} settings")
            t = time.time()
            E.load_run(out)
            loads.append(time.time() - t)
        size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
        print(f"{n:3d} settings, {a.workers} evaluators: fxopt run {', '.join(f'{w:.2f}' for w in walls)} s; "
              f"load_run {min(loads):.2f} s; output {size / 1e3:.0f} kB in {sum(1 for _ in out.rglob('*'))} entries", flush=True)
        if a.cprofile:
            out = work / f"run-{n}-prof"
            prof = work / f"prof-{n}.txt"
            with open(prof, "w") as fh:
                subprocess.run([str(fx_py), "-m", "cProfile", "-s", "cumtime", "-m", "fxopt.cli", "run", str(cfg),
                                "--output", str(out)], stdout=fh, stderr=subprocess.STDOUT, text=True,
                               env={**os.environ, "MPLBACKEND": "Agg"})
            lines = prof.read_text().splitlines()
            k = next((j for j, l_ in enumerate(lines) if "ncalls" in l_), 0)
            print(f"--- cProfile, {n} settings (top by cumulative time)")
            print("\n".join(l_[:150] for l_ in lines[k:k + 28]), flush=True)
        if a.strace:  # the run's processes: starts, input opens, exits (relative to the run's start)
            out = work / f"run-{n}-strace"
            tr = work / f"strace-{n}.txt"
            t0 = time.time()
            subprocess.run(["strace", "-f", "-ttt", "-e", "trace=execve,openat,exit_group", "-o", str(tr)] + E.FXOPT_CMD +
                           ["run", str(cfg), "--output", str(out)], capture_output=True, text=True,
                           env={**os.environ, "MPLBACKEND": "Agg"})
            print(f"--- strace, {n} settings ({time.time() - t0:.2f} s under strace)")
            first, n_open = None, 0
            for l_ in tr.read_text().splitlines():
                parts = l_.split(None, 2)
                if len(parts) < 3:
                    continue
                pid, ts, rest = parts[0], float(parts[1]), parts[2]
                first = first if first is not None else ts
                if "openat(" in rest and ".py" in rest:
                    n_open += 1
                    continue
                keep = (rest.startswith("execve(") and "= 0" in rest) or rest.startswith("exit_group(") or \
                    ("openat(" in rest and any(x in rest for x in ("tape.npz", "feed.npz", "template.json", "opt-")))
                if keep:
                    print(f"  +{ts - first:6.3f} s  pid {pid:>8s}  {rest[:110]}")
            print(f"  ({n_open} .py/.pyc opens)", flush=True)
            # the evaluator's phases from its reads / writes: each input read, the gaps after them, its replies
            tr2 = work / f"strace-io-{n}.txt"
            subprocess.run(["strace", "-f", "-ttt", "-e", "trace=execve,openat,read,write,exit_group", "-o", str(tr2)] +
                           E.FXOPT_CMD + ["run", str(cfg), "--output", str(work / f"run-{n}-io")], capture_output=True,
                           text=True, env={**os.environ, "MPLBACKEND": "Agg"})
            ev, fds, ev_t = None, {}, []
            for l_ in tr2.read_text().splitlines():
                parts = l_.split(None, 2)
                if len(parts) < 3:
                    continue
                pid, ts, rest = parts[0], float(parts[1]), parts[2]
                if rest.startswith("execve(") and "arb_evaluator_f64" in rest and "build" in rest and "= 0" in rest:
                    ev = pid
                if pid != ev:
                    continue
                if rest.startswith("openat(") and "= " in rest:
                    fd = rest.rsplit("= ", 1)[1].split()[0]
                    name = rest.split('"')[1] if '"' in rest else "?"
                    fds[fd] = name.split("/")[-1]
                    ev_t.append((ts, f"open {fds[fd]}"))
                elif rest.startswith("read(") or rest.startswith("write("):
                    fd = rest[rest.index("(") + 1:].split(",")[0]
                    what = fds.get(fd, f"fd {fd}")
                    ev_t.append((ts, f"{rest[:rest.index('(')]} {what}"))
                elif rest.startswith("exit_group("):
                    ev_t.append((ts, "exit"))
            if ev_t:  # collapse runs of the same event into one line (first .. last, count)
                t_0, rows, cur = ev_t[0][0], [], None
                for ts, what in ev_t:
                    if cur and cur[0] == what:
                        cur[2], cur[3] = ts, cur[3] + 1
                    else:
                        if cur:
                            rows.append(cur)
                        cur = [what, ts, ts, 1]
                rows.append(cur)
                print(f"--- evaluator {ev}: phases (from its first traced call)")
                for what, a_, b_, k_ in rows[:40]:
                    print(f"  +{a_ - t_0:6.3f} .. +{b_ - t_0:6.3f} s  {what} x{k_}")
            sys.stdout.flush()
    shutil.rmtree(work, ignore_errors=True)
    if not a.keep_cache:
        shutil.rmtree(E.CACHE, ignore_errors=True)


if __name__ == "__main__":
    main()
