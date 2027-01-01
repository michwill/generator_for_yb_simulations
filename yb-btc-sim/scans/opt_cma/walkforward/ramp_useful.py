"""Was each ramp-down useful? (user, 2027-01-01: "what was the gap each time the ramp down happened, and was that ramp
useful in that particular case?"). For every segment of a chain whose pick lowered A (the A before from the segment in
force before it), its real-tape monitor run (the pick from the switch, the pool's real state then) re-run for `days`
days as chosen and with A held at the A before (no ramp, everything else the same), daily snapshots: the gap at the
switch, the day first back within 2% (3 daily snapshots in a row), and the fundamental value change at the chain's
next switch and at `days`.

  python walkforward/ramp_useful.py <chain walkforward dir> [--days 30]   (run from scans/opt_cma)"""
import argparse
import glob
import json
import subprocess
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

V = Path("/tmp/yb-sim-phil-michwill/rampuse")
if len(sys.argv) > 1 and sys.argv[1] == "run":  # run <gen.json> <out>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", sys.argv[3], "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)


def fund(f: Path) -> float:
    d = json.loads(f.read_text())
    h, y = d["historical_state"], d["yb_state"]
    ps = float(h["price_scale"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    return (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps


def gap(f: Path) -> float:
    h = json.loads(f.read_text())["historical_state"]
    return float(h["price_scale"]) / float(h["last_prices"]) - 1.0


def run(job):
    lab, gen = job
    r = subprocess.run([sys.executable, __file__, "run", str(gen), str(V / lab / "eval")], capture_output=True, text=True)
    return lab, r.returncode, r.stderr[-300:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("chain")
    ap.add_argument("--days", type=int, default=30)
    a = ap.parse_args()
    W = Path(a.chain).resolve()
    segs = sorted((int(json.loads((Path(m) / "gen.json").read_text())["wf"]["T0"]), Path(m))
                  for m in glob.glob(str(W / "mon-20*-i*")))
    jobs, rows = [], []
    for j in range(1, len(segs)):
        t0, m = segs[j]
        g = json.loads((m / "gen.json").read_text())
        c = g["candidates"][0]
        a0 = json.loads((segs[j - 1][1] / "gen.json").read_text())["candidates"][0]["pool.A"]
        if c["pool.A"] >= a0 * 0.95:
            continue
        t_next = segs[j + 1][0] if j + 1 < len(segs) else None
        dts = [t0 + 86400 * k for k in range(1, a.days + 1)]
        for name, cc in (("chosen", c), ("held", {**c, "pool.A": float(a0)})):
            lab = f"{m.name}-{name}"
            gg = json.loads(json.dumps(g))
            gg["candidates"] = [cc]
            gg["wf"].update(H=a.days * 24 + 1, dump_ts=sorted(set(dts + ([t_next] if t_next else []))),
                            dump_dir=str(V / lab / "dumps"))
            (V / lab).mkdir(parents=True, exist_ok=True)
            (V / lab / "gen.json").write_text(json.dumps(gg))
            jobs.append((lab, V / lab / "gen.json"))
        rows.append((t0, m, a0, c, t_next, dts))
    with Pool(min(8, len(jobs))) as pool:
        for lab, rc, err in pool.imap_unordered(run, jobs):
            if rc:
                print(lab, "FAILED", err)
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")  # noqa: E731
    print(f"{'switch':16s} {'ramp':>18s} {'gap at switch':>13s} | back within 2% (day): ramp / A held | fundamental at "
          f"the next switch: ramp / held | at day {a.days}: ramp / held")
    for t0, m, a0, c, t_next, dts in rows:
        f0 = fund(Path(json.loads((m / "gen.json").read_text())["wf"]["state_file"]))
        g0 = gap(Path(json.loads((m / "gen.json").read_text())["wf"]["state_file"]))
        out = {}
        for name in ("chosen", "held"):
            d = V / f"{m.name}-{name}" / "dumps"
            back, run_ = None, 0
            for k, t in enumerate(dts, 1):
                f = d / f"0000-{t}.json"
                if not f.exists():
                    continue
                run_ = run_ + 1 if abs(gap(f)) <= 0.02 else 0
                if run_ >= 3 and back is None:
                    back = k - 2
            fn = d / f"0000-{t_next}.json" if t_next else None
            fe = d / f"0000-{dts[-1]}.json"
            out[name] = (back, 100 * (fund(fn) / f0 - 1) if fn and fn.exists() else float("nan"),
                         100 * (fund(fe) / f0 - 1) if fe.exists() else float("nan"))
        (bc, nc, ec), (bh, nh, eh) = out["chosen"], out["held"]
        nd = f" ({(t_next - t0) / 86400:.0f} d)" if t_next else ""
        print(f"{day(t0)} {a0 / 1e3:5.1f}k -> {c['pool.A'] / 1e3:5.1f}k {100 * g0:+12.1f}% | "
              f"{('day ' + str(bc)) if bc else 'not':>8s} / {('day ' + str(bh)) if bh else 'not':>8s} | "
              f"{nc:+6.2f}% / {nh:+6.2f}%{nd} | {ec:+6.2f}% / {eh:+6.2f}%")


if __name__ == "__main__":
    main()
