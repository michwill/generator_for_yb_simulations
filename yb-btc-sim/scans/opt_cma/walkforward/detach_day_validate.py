"""Validate the detach-day evaluator on -gs189's real-tape monitor runs, without changing any file the chain uses:
evaluate.py imported, the two new fields added to the metrics it requests in this process only, each monitor's
generation re-run with the new evaluator (dumps to a scratch dir); then every common metric compared with the chain's
run, and yb_detach_day compared with walkforward's trigger rule on the chain's own daily snapshots (no end cutoff)."""
import json, sys, glob, subprocess, os
from pathlib import Path
import numpy as np
NEW = str(Path.home() / "generator_for_yb_simulations/yb-btc-sim/build-detach/curve-fx-arb-harness/build/report-lean-detach/arb_evaluator_f64")
OUT = Path("results/walkforward-gs189")
V = Path("/tmp/yb-sim-phil-michwill/ddval")
mode = sys.argv[1]
if mode == "run":  # python ddval.py run <mon tag>: one evaluate.py process for that monitor's generation
    tag = sys.argv[2]
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    E.OPT_METRICS += ["yb_detach_day", "yb_detached_share"]
    g = json.loads((OUT / tag / "gen.json").read_text())
    g["wf"]["evaluator"] = NEW
    g["wf"]["dump_dir"] = str(V / tag / "dumps")
    (V / tag).mkdir(parents=True, exist_ok=True)
    (V / tag / "gen.json").write_text(json.dumps(g))
    sys.argv = ["evaluate.py", "--gen", str(V / tag / "gen.json"), "--ids", "0", "--out", str(V / tag / "eval"), "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)
for tag in sys.argv[2:]:
    r = subprocess.run([sys.executable, __file__, "run", tag], capture_output=True, text=True)
    if r.returncode:
        print(tag, "FAILED", r.stdout[-800:], r.stderr[-1500:]); continue
    a, b = np.load(OUT / tag / "eval" / "0000.npz"), np.load(V / tag / "eval" / "0000.npz")
    common = [k for k in a.files if k in b.files and k not in ("host", "build_s", "run_s")]
    diff = [k for k in common if not np.array_equal(np.asarray(a[k]), np.asarray(b[k]), equal_nan=True)]
    t0 = int(json.loads((OUT / tag / "gen.json").read_text())["wf"]["T0"])
    days = []
    for f in sorted((OUT / tag / "dumps").glob("0000-*.json")):
        ts = int(f.stem.split("-")[1]); h = json.loads(f.read_text())["historical_state"]
        days.append(((ts - t0) // 86400, abs(float(h["price_scale"]) / float(h["last_prices"]) - 1.0)))
    run, exp, n, off = 0, -1, 0, 0
    for k, gap in days:
        if k < 7:
            continue
        n += 1; off += gap >= 0.05
        run = run + 1 if gap >= 0.05 else 0
        if run >= 3 and exp < 0:
            exp = k
    dd, sh = float(np.ravel(b["yb_detach_day"])[0]), float(np.ravel(b["yb_detached_share"])[0])
    print(f"{tag}: {len(common)} common metrics, {len(diff)} differ {diff[:5]}; detach_day {dd:.0f} (from the chain's "
          f"snapshots {exp}); detached_share {sh:.3f} (snapshots {off / max(n, 1):.3f}, {n} days)")
