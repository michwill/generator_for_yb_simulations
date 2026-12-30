"""Is a lower A much cheaper to catch up with? (user, 2026-12-30: "6k is totally cheaper than 10k to move down but idk
if it is heaps cheaper"). A chain's real-tape monitor run (the settings in force from a switch, the pool's state then)
re-run to a date with A alone replaced; the daily gap, the day it is back within 2% three days in a row (the re-attach
trigger, from day 7) and the fundamental value per unit.

  python walkforward/replay_a.py <walkforward dir> <monitor tag> <end YYYY-MM-DD> <A,A,...>   (run from scans/opt_cma)"""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

V = Path("/tmp/yb-sim-phil-michwill/arep")
if sys.argv[1] == "run":  # run <gen.json> <label>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    lab = sys.argv[3]
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", str(V / lab / "eval"), "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)
W, tag = Path(sys.argv[1]), sys.argv[2]
t_end = int(datetime.fromisoformat(sys.argv[3]).replace(tzinfo=timezone.utc).timestamp())
As = [float(x) for x in sys.argv[4].split(",")]
g0 = json.loads((W / tag / "gen.json").read_text())
c0 = g0["candidates"][0]
t0 = int(g0["wf"]["T0"])
days = list(range(t0 + 86400, t_end, 86400))
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d")  # noqa: E731
res = {}
for i, a in enumerate([c0["pool.A"]] + As):
    lab = f"a{i}"
    g = json.loads(json.dumps(g0))
    g["candidates"] = [{**c0, "pool.A": a}]
    g["wf"].update(H=(t_end - t0) // 3600, dump_ts=days, dump_dir=str(V / lab / "dumps"))
    (V / lab).mkdir(parents=True, exist_ok=True)
    (V / lab / "gen.json").write_text(json.dumps(g))
    r = subprocess.run([sys.executable, __file__, "run", str(V / lab / "gen.json"), lab], capture_output=True, text=True)
    if r.returncode:
        print(a, "FAILED", r.stderr[-600:])
        continue
    out = []
    for t in days:
        d = json.loads((V / lab / "dumps" / f"0000-{t}.json").read_text())
        h, y = d["historical_state"], d["yb_state"]
        ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
        sh = float(y["collateral"]) / float(h["total_supply"])
        out.append((t, ps / p - 1, (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps))
    run_in, back = 0, None
    for t, gp, _ in out:
        if t < t0 + 7 * 86400:
            continue
        run_in = run_in + 1 if abs(gp) <= 0.02 else 0
        if run_in >= 3 and back is None:
            back = t
    res[a] = (out, back)
marks = [days[k] for k in range(6, len(days), max(1, len(days) // 8))][:8]
print(f"{tag} from {day(t0)}: A replaced (the pick's A first); the gap on")
print(f"{'A':>8s} " + " ".join(f"{day(t):>6s}" for t in marks) + f" | {'back by':>7s} | fundamental to {day(days[-1])}")
for a, (out, back) in res.items():
    m = {t: gp for t, gp, _ in out}
    print(f"{a:8.0f} " + " ".join(f"{100 * m[t]:+6.1f}" for t in marks) + f" | {day(back) if back else '  -':>7s} | "
          f"{100 * (out[-1][2] / out[0][2] - 1):+.2f}%")
