"""Where did a chain's segments lose value? (user, 2026-12-30: "were the losses mostly due to ramping A up and down all
the time?"). Each segment's real-tape monitor run (its settings from its switch, the pool's state then) re-run to the
next switch as chosen, with A held at the carried A (no ramp), and with no donation; the fundamental value per unit
over the segment for each.

  python walkforward/replay_seg.py <walkforward dir> <tag:end YYYY-MM-DD:carried A> ...   (run from scans/opt_cma)"""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

V = Path("/tmp/yb-sim-phil-michwill/segrep")
if sys.argv[1] == "run":  # run <gen.json> <label>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    lab = sys.argv[3]
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", str(V / lab / "eval"), "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)
W = Path(sys.argv[1])
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d")  # noqa: E731


def fund(f: Path) -> float:
    d = json.loads(f.read_text())
    h, y = d["historical_state"], d["yb_state"]
    ps = float(h["price_scale"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    return (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps


print(f"{'segment':16s} {'settings':34s} | {'as chosen':>9s} {'A held':>8s} {'no donation':>11s} | ramp  donation  rest")
for spec in sys.argv[2:]:
    tag, end, a_carried = spec.split(":")
    g0 = json.loads((W / tag / "gen.json").read_text())
    c0 = g0["candidates"][0]
    t0 = int(g0["wf"]["T0"])
    t_end = int(datetime.fromisoformat(end).replace(tzinfo=timezone.utc).timestamp())
    s0 = Path(g0["wf"]["state_file"])
    f0 = fund(s0)
    out = {}
    for name, c in (("chosen", c0), ("held", {**c0, "pool.A": float(a_carried)}), ("nodon", {**c0, "pool.donation_apy": 0.0})):
        lab = f"{tag}-{name}"
        g = json.loads(json.dumps(g0))
        g["candidates"] = [c]
        g["wf"].update(H=(t_end - t0) // 3600, dump_ts=[t_end], dump_dir=str(V / lab / "dumps"))
        (V / lab).mkdir(parents=True, exist_ok=True)
        (V / lab / "gen.json").write_text(json.dumps(g))
        r = subprocess.run([sys.executable, __file__, "run", str(V / lab / "gen.json"), lab], capture_output=True, text=True)
        if r.returncode:
            print(tag, name, "FAILED", r.stderr[-500:])
            out[name] = float("nan")
            continue
        out[name] = fund(V / lab / "dumps" / f"0000-{t_end}.json") / f0 - 1
    ch, he, nd = out["chosen"], out["held"], out["nodon"]
    st = f"A {float(a_carried) / 1e3:.1f}k -> {c0['pool.A'] / 1e3:.1f}k, don {100 * c0.get('pool.donation_apy', 0):.2f}%"
    print(f"{day(t0)} - {day(t_end)} {st:34s} | {100 * ch:+8.2f}% {100 * he:+7.2f}% {100 * nd:+10.2f}% | "
          f"{100 * (ch - he):+5.2f} {100 * (ch - nd):+8.2f} {100 * (ch - (ch - he) - (ch - nd)):+5.2f}")
