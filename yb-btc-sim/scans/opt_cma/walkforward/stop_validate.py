"""Validate the stop-growth evaluator (patches/harness-yb-stop-growth.patch) on a finished chain's real-tape monitor
runs, without changing any file the chain wrote: each monitor's generation re-run with the new evaluator and the
segment's own stop settings (dumps to a scratch dir); every common metric compared with the chain's run (the patch only
adds metrics), and yb_stop_day / yb_stop_kind with the chain's own next switch (its trigger plus the delay, the forced
re-decision, or the tape's end), yb_stop_growth with the fundamental value per unit in the chain's daily snapshots.

  python walkforward/stop_validate.py <chain's walkforward dir> <evaluator> <tag>:<mode>:<side>:<end ts>:<kind> ...
(run from scans/opt_cma; kind 1 a trigger, 2 the forced limit, 0 the tape's end)"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

V = Path("/tmp/yb-sim-phil-michwill/stopval")
if sys.argv[1] == "run":  # run <out> <evaluator> <tag> <mode> <side>: one evaluate.py process for that monitor
    out, ev, tag, sm, sd = Path(sys.argv[2]), sys.argv[3], sys.argv[4], float(sys.argv[5]), float(sys.argv[6])
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    g = json.loads((out / tag / "gen.json").read_text())
    g["wf"].update(evaluator=ev, dump_dir=str(V / tag / "dumps"), stop=[sm, sd, 8.0, 182.0])
    (V / tag).mkdir(parents=True, exist_ok=True)
    (V / tag / "gen.json").write_text(json.dumps(g))
    sys.argv = ["evaluate.py", "--gen", str(V / tag / "gen.json"), "--ids", "0", "--out", str(V / tag / "eval"),
                "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)


def fund(f: Path) -> float:
    """The position's fundamental value per unit in BTC (chain_daily.py's row)."""
    d = json.loads(f.read_text())
    h, y = d["historical_state"], d["yb_state"]
    ps = float(h["price_scale"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    return (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps


out, ev = Path(sys.argv[1]), sys.argv[2]
for item in sys.argv[3:]:
    tag, sm, sd, end, kind = item.split(":")
    r = subprocess.run([sys.executable, __file__, "run", str(out), ev, tag, sm, sd], capture_output=True, text=True)
    if r.returncode:
        print(tag, "FAILED", r.stdout[-800:], r.stderr[-1500:])
        continue
    a, b = np.load(out / tag / "eval" / "0000.npz"), np.load(V / tag / "eval" / "0000.npz")
    common = [k for k in a.files if k in b.files and k not in ("host", "build_s", "run_s", "elapsed_ms")]
    diff = [k for k in common if not np.array_equal(np.asarray(a[k]), np.asarray(b[k]), equal_nan=True)]
    t0 = int(json.loads((out / tag / "gen.json").read_text())["wf"]["T0"])
    day, gr, kd = (float(np.ravel(b[k])[0]) for k in ("yb_stop_day", "yb_stop_growth", "yb_stop_kind"))
    exp_day = (int(end) - t0) / 86400
    snaps = {int(f.stem.split("-")[1]): f for f in (out / tag / "dumps").glob("0000-*.json")}
    ts_stop = min(snaps, key=lambda s: abs(s - (t0 + day * 86400)))
    ts_0 = min(snaps)
    g_snap = fund(snaps[ts_stop]) / fund(snaps[ts_0])
    print(f"{tag}: mode {sm} side {sd}: {len(common)} common metrics, {len(diff)} differ {diff[:6]}; life {day:.2f} d "
          f"(the chain's next switch {exp_day:.2f} d), kind {kd:.0f} (expected {kind}); growth {gr:.5f} vs snapshots "
          f"{g_snap:.5f} (days {(ts_0 - t0) / 86400:.1f} to {(ts_stop - t0) / 86400:.1f})")
