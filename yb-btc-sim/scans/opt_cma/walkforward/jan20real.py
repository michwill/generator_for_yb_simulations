import json, subprocess, sys
from multiprocessing import Pool
from datetime import datetime, timezone
from pathlib import Path
sys.path[:0] = ["walkforward", ".", "../lib"]
from ramp_replay import state
R = Path("results").resolve(); g = json.loads((R / "walkforward-gr23/mon-2023-01-i2/gen.json").read_text()); T0 = int(g["wf"]["T0"])
W = json.loads((Path.home() / "generator_for_yb_simulations/yb-dd9/scans/opt_cma/results/why-low-a/wf-gr23-fit-2023-01-m2/gen.json").read_text())["candidates"]
tmpl = g["candidates"][0]; V = Path("/tmp/yb-sim-phil-michwill/rampreplay/jan20"); DAYS = 95
def job(a):
    n, i = a; d = V / n; d.mkdir(parents=True, exist_ok=True); gg = json.loads(json.dumps(g))
    gg["candidates"] = [{k: W[i].get(k, tmpl[k]) for k in tmpl}]
    gg["wf"].update(H=DAYS * 24 + 1, dump_ts=[T0 + h * 3600 for h in range(3, DAYS * 24 + 1, 3)], dump_dir=str(d / "dumps"))
    (d / "gen.json").write_text(json.dumps(gg))
    r = subprocess.run([sys.executable, "walkforward/ramp_replay.py", "run", str(d / "gen.json"), str(d / "eval")], capture_output=True, text=True)
    return n, r.returncode, r.stderr[-200:]
N = [("gr23 pick, A 25k", 0), ("gz23 Jan 14 settings, A 98k", 1), ("gz23 Apr settings, A 93k", 3)]
with Pool(3) as p:
    for n, rc, e in p.map(job, N):
        if rc: print(n, "FAILED", e)
f0, g0, a0 = state(Path(g["wf"]["state_file"])); day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d")
print(f"switch {day(T0)}, gap {g0:+.1%}, A {a0:.0f}")
ts = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())
for n, _ in N:
    rows = [(t, *state(f)) for t in range(T0 + 10800, T0 + DAYS * 86400 + 1, 10800) if (f := V / n / "dumps" / f"0000-{t}.json").exists()]
    pre = [r for r in rows if r[0] < ts("2023-03-09")]; svb = [r for r in rows if r[0] >= ts("2023-03-09")]
    a, b = max(pre, key=lambda r: abs(r[2])), max(svb, key=lambda r: abs(r[2]))
    print(f"{n:28s} to Mar 8: fundamental {pre[-1][1]/f0-1:+.2%}, widest {a[2]:+.1%} ({day(a[0])}) | SVB: widest {b[2]:+.1%} ({day(b[0])}) | {day(rows[-1][0])}: fundamental {rows[-1][1]/f0-1:+.2%}, gap {rows[-1][2]:+.1%}")
