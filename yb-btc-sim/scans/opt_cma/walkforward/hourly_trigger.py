"""How much earlier would an hourly trigger fire? (user, 2026-12-31: "how much earlier does hourly 3% x 6h come than
what we do now (5% x 3 daily snapshots)?"). For every excursion of a chain's real daily gap that reached the current
trigger (5% at 3 daily snapshots in a row), the settings in force then (the chain's monitor run covering that day) are
re-run on the real tape from their start with hourly snapshots over the excursion; each hourly rule's first firing in
the excursion against the daily rule's (the 3rd snapshot, 00:00 UTC), and the gap when it fires.

  python walkforward/hourly_trigger.py <chain walkforward dir> [--procs 16]      (run from scans/opt_cma, SCAN_KLINES set)"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

V = Path("/tmp/yb-sim-phil-michwill/hourtrig")
RULES = [(0.03, 6), (0.03, 12), (0.02, 12), (0.04, 6), (0.05, 6), (0.05, 12)]

if len(sys.argv) > 1 and sys.argv[1] == "run":  # run <gen.json> <label>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    lab = sys.argv[3]
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", str(V / lab / "eval"), "--procs", "1", "--workers", "4"]
    E.main()
    sys.exit(0)


def gap(f: Path) -> float:
    h = json.loads(f.read_text())["historical_state"]
    return float(h["price_scale"]) / float(h["last_prices"]) - 1.0


def monitors(w: Path) -> list:
    out = []
    for m in w.glob("mon-*"):
        try:
            out.append((int(json.loads((m / "gen.json").read_text())["wf"]["T0"]), m))
        except Exception:
            pass
    return sorted(out)


def one(job) -> dict:
    lab, mon, t_from, t5 = job
    g0 = json.loads((mon / "gen.json").read_text())
    t0 = int(g0["wf"]["T0"])
    t_end = t5 + 3600
    hours = list(range(max(t0 + 3600, t_from), t_end + 1, 3600))
    g = json.loads(json.dumps(g0))
    g["wf"].update(H=(t_end - t0) // 3600 + 1, dump_ts=hours, dump_dir=str(V / lab / "dumps"))
    (V / lab).mkdir(parents=True, exist_ok=True)
    (V / lab / "gen.json").write_text(json.dumps(g))
    r = subprocess.run([sys.executable, __file__, "run", str(V / lab / "gen.json"), lab], capture_output=True, text=True)
    if r.returncode:
        return {"lab": lab, "err": r.stderr[-400:]}
    gs = []
    for t in hours:
        f = V / lab / "dumps" / f"0000-{t}.json"
        if f.exists():
            gs.append((t, abs(gap(f))))
    return {"lab": lab, "t5": t5, "g": gs}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("w")
    ap.add_argument("--procs", type=int, default=16)
    a = ap.parse_args()
    W = Path(a.w)
    mons = monitors(W)
    # the chain's daily gap: each day from the latest-starting monitor run covering it
    days = {}
    for t0, m in mons:
        for f in (m / "dumps").glob("0000-*.json"):
            t = int(f.stem.split("-")[1])
            if t >= t0 and (t not in days or days[t][0] < t0):
                days[t] = (t0, f)
    ts = sorted(days)
    g = [abs(gap(days[t][1])) for t in ts]
    # excursions (runs of >= 2%) that reach the daily trigger (5% x 3)
    jobs, i = [], 0
    while i < len(g):
        if g[i] >= 0.02:
            j = i
            while j < len(g) and g[j] >= 0.02:
                j += 1
            run, i5 = 0, None
            for k in range(i, j):
                run = run + 1 if g[k] >= 0.05 else 0
                if run >= 3:
                    i5 = k
                    break
            if i5 is not None:
                t5 = ts[i5]
                mon = days[t5][1].parent.parent
                jobs.append((f"x{len(jobs):02d}", mon, ts[i] - 2 * 86400, t5))
            i = j
        else:
            i += 1
    with Pool(a.procs) as pool:
        res = pool.map(one, jobs, chunksize=1)
    ok = [r for r in res if "g" in r]
    for r in res:
        if "err" in r:
            print(r["lab"], "FAILED", r["err"])
    print(f"{W.name}: {len(ok)} excursions reaching 5% x 3 daily snapshots; hourly rules re-run on the real tape\n")
    print(f"{'rule':14s} {'earlier than 5% x 3 daily (median / mean)':>42s} {'gap when it fires (median)':>27s} {'never earlier':>14s}")
    print(f"{'5% x 3 daily':14s} {'-':>42s} {100 * np.median([dict(r['g']).get(r['t5'], np.nan) for r in ok]):26.1f}%")
    for thr, hrs in RULES:
        lead, gaps, none = [], [], 0
        for r in ok:
            run, hit = 0, None
            for t, x in r["g"]:
                run = run + 1 if x >= thr else 0
                if run >= hrs:
                    hit = (t, x)
                    break
            if hit is None or hit[0] >= r["t5"]:
                none += 1
                lead.append(0.0)
                gaps.append(dict(r["g"]).get(r["t5"], np.nan))
            else:
                lead.append((r["t5"] - hit[0]) / 86400)
                gaps.append(hit[1])
        print(f"{f'{thr:.0%} x {hrs} h':14s} {np.median(lead):24.1f} / {np.mean(lead):4.1f} days {100 * np.median(gaps):26.1f}% {none:13d}")
    print("\nper excursion (the daily trigger: days earlier for 3% x 6 h, the gap then / at the daily trigger):")
    for r in ok:
        run, hit = 0, None
        for t, x in r["g"]:
            run = run + 1 if x >= 0.03 else 0
            if run >= 6:
                hit = (t, x)
                break
        gd = dict(r["g"]).get(r["t5"], float("nan"))
        if hit and hit[0] < r["t5"]:
            print(f"  {datetime.fromtimestamp(r['t5'], timezone.utc):%Y-%m-%d}: {(r['t5'] - hit[0]) / 86400:4.1f} days earlier, "
                  f"gap {100 * hit[1]:4.1f}% / {100 * gd:4.1f}%")
        else:
            print(f"  {datetime.fromtimestamp(r['t5'], timezone.utc):%Y-%m-%d}: not earlier, gap {100 * gd:4.1f}%")


if __name__ == "__main__":
    main()
