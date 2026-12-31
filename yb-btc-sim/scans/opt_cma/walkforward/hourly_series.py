"""A chain's real-tape gap (price_scale / price - 1) every hour: each of its monitor runs (the settings in force from a
switch) re-run from its start to the next switch with hourly snapshots; output JSON [[t, gap], ...] over the chain.
(user, 2026-12-31: how much more often would an hourly 3% x 6 h trigger fire than 5% x 3 daily snapshots?)

  python walkforward/hourly_series.py <chain walkforward dir> <out.json> [--procs 17]   (run from scans/opt_cma, SCAN_KLINES set)"""
import argparse
import json
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

V = Path("/tmp/yb-sim-phil-michwill/hourser")

if len(sys.argv) > 1 and sys.argv[1] == "run":  # run <gen.json> <label>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    lab = sys.argv[3]
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", str(V / lab / "eval"), "--procs", "1", "--workers", "4"]
    E.main()
    sys.exit(0)


def one(job):
    lab, mon, t1 = job
    g0 = json.loads((mon / "gen.json").read_text())
    t0 = int(g0["wf"]["T0"])
    hours = list(range(t0 + 3600 - t0 % 3600, t1, 3600))
    g = json.loads(json.dumps(g0))
    g["wf"].update(H=(t1 - t0) // 3600 + 1, dump_ts=hours, dump_dir=str(V / lab / "dumps"))
    (V / lab).mkdir(parents=True, exist_ok=True)
    (V / lab / "gen.json").write_text(json.dumps(g))
    r = subprocess.run([sys.executable, __file__, "run", str(V / lab / "gen.json"), lab], capture_output=True, text=True)
    if r.returncode:
        return lab, None, r.stderr[-300:]
    out = []
    for t in hours:
        f = V / lab / "dumps" / f"0000-{t}.json"
        if f.exists():
            h = json.loads(f.read_text())["historical_state"]
            out.append([t, float(h["price_scale"]) / float(h["last_prices"]) - 1.0])
    return lab, out, ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("w")
    ap.add_argument("out")
    ap.add_argument("--procs", type=int, default=17)
    a = ap.parse_args()
    W = Path(a.w)
    mons = []
    for m in W.glob("mon-*"):
        try:
            mons.append((int(json.loads((m / "gen.json").read_text())["wf"]["T0"]), m))
        except Exception:
            pass
    mons.sort()
    # the last day the chain's daily snapshots cover (the real tape's end)
    last = max(int(f.stem.split("-")[1]) for f in (mons[-1][1] / "dumps").glob("0000-*.json"))
    jobs = [(f"s{i:03d}", m, mons[i + 1][0] if i + 1 < len(mons) else last) for i, (t0, m) in enumerate(mons)]
    with Pool(a.procs) as pool:
        res = pool.map(one, jobs, chunksize=1)
    rows = []
    for lab, out, err in res:
        if out is None:
            print(lab, "FAILED", err)
        else:
            rows += out
    rows.sort()
    json.dump(rows, open(a.out, "w"))
    print(f"{len(rows)} hours from {len(jobs)} segments")


if __name__ == "__main__":
    main()
