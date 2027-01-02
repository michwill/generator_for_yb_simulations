"""[ramp_replay.py] One real-tape segment replayed with other A-ramp lengths (user, 2027-01-02, -gz23's SVB-rally
catch-up: "what was the price gap when the ramp down which lost most started and ended, and what would that be if it
was 1 day instead of 3?"). The segment's monitor run (its pick from the switch, the pool's real state then) re-run
for --days with each ramp length, snapshots every --step-h hours: the gap (price_scale / price - 1), the fundamental
value change since the switch and A, side by side. Variants besides ramp lengths in days: "hold" - A held at the
pool's A at the switch (no ramp), the rest of the pick as is; "hold-nodon" - also no donation; "divK@D" - A cut
only K-fold from the pool's A at the switch (user, 2027-01-02: "limiting ramp of A here to 2-3x instead of 10x"),
ramped over D days.

  python walkforward/ramp_replay.py <walkforward dir>/mon-<tag> --ramps 3,1 [--days 40] [--step-h 6]   (from scans/opt_cma)
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

V = Path("/tmp/yb-sim-phil-michwill/rampreplay")
if len(sys.argv) > 1 and sys.argv[1] == "run":  # run <gen.json> <out>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", sys.argv[3], "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)


def state(f: Path) -> tuple[float, float, float]:
    """(fundamental value per unit, the gap price_scale / price - 1, A) of a dumped state (as ramp_useful.py)."""
    d = json.loads(f.read_text())
    h, y = d["historical_state"], d["yb_state"]
    ps = float(h["price_scale"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    return ((float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps,
            float(h["price_scale"]) / float(h["last_prices"]) - 1.0, float(d.get("A", float("nan"))))


def run(job):
    lab, gen = job
    out = V / lab / "eval"
    r = subprocess.run([sys.executable, __file__, "run", str(gen), str(out)], capture_output=True, text=True)
    return lab, r.returncode, r.stderr[-400:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mon")
    ap.add_argument("--ramps", default="3,1")
    ap.add_argument("--days", type=float, default=40)
    ap.add_argument("--step-h", type=int, default=6)
    a = ap.parse_args()
    mon = Path(a.mon).resolve()
    g = json.loads((mon / "gen.json").read_text())
    t0 = int(g["wf"]["T0"])
    ts = list(range(t0 + a.step_h * 3600, t0 + int(a.days * 86400) + 1, a.step_h * 3600))
    jobs = []
    a_sw = state(Path(g["wf"]["state_file"]))[2]  # the pool's A at the switch
    for r in a.ramps.split(","):
        lab = f"{mon.parent.name}-{mon.name}-r{r}"
        gg = json.loads(json.dumps(g))
        if r.startswith("div"):  # A cut only K-fold, over D days
            k, d = r[3:].split("@")
            gg["candidates"][0]["pool.A"] = max(float(a_sw) / float(k), float(g["candidates"][0]["pool.A"]))
            ramp_s = int(float(d) * 86400)
        elif r.startswith("hold"):  # no ramp: A stays where it is; optionally no donation either
            gg["candidates"][0]["pool.A"] = float(a_sw)
            if r == "hold-nodon":
                gg["candidates"][0]["pool.donation_apy"] = 0.0
            ramp_s = int(g["wf"].get("a_ramp_s", 3 * 86400))
        else:
            ramp_s = int(float(r) * 86400)
        gg["wf"].update(H=int(a.days * 24) + 1, dump_ts=ts, dump_dir=str(V / lab / "dumps"), a_ramp_s=ramp_s)
        (V / lab).mkdir(parents=True, exist_ok=True)
        (V / lab / "gen.json").write_text(json.dumps(gg))
        jobs.append((lab, V / lab / "gen.json"))
    with Pool(len(jobs)) as pool:
        for lab, rc, err in pool.map(run, jobs):
            if rc:
                print(f"{lab}: FAILED {err}")
    f0, g0, a0 = state(Path(g["wf"]["state_file"]))
    when = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M")  # noqa: E731
    ramps = a.ramps.split(",")
    print(f"{mon}: switch {when(t0)}, gap at the switch {g0:+.1%}, the pick's A {g['candidates'][0]['pool.A']:.0f}")
    print(f"{'time':12s} | " + " | ".join(f"{(r if r[0] in 'hd' else 'ramp ' + r + ' d') + ': gap, fundamental, A':>34s}" for r in ramps))
    for t in ts:
        cells = []
        for r in ramps:
            f = V / f"{mon.parent.name}-{mon.name}-r{r}" / "dumps" / f"0000-{t}.json"
            if f.exists():
                fu, gp, aa = state(f)
                cells.append(f"{gp:+7.1%} {fu / f0 - 1:+7.2%}  A {aa:8.0f}")
            else:
                cells.append(f"{'':>34s}")
        print(f"{when(t):12s} | " + " | ".join(f"{c:>34s}" for c in cells))


if __name__ == "__main__":
    main()
