"""Validate the max-pain evaluator (patches/harness-yb-pain.patch) on a chain's real-tape monitor run: (1) without pain
every common metric equals the chain's run; (2) with pain, the dates the donation rate switches (the daily dumps'
yb_state.rate) against the walk-forward's trigger rule on the run's own daily gaps (detach 5%+ x 3 from day 7 of a
segment, + delay; back within 2% x 3 from day 7 of the catch-up, + delay), and the value over the first catch-up.

  python walkforward/pain_validate.py <chain's walkforward dir> <evaluator> <monitor tag> <donation:rpf:hold_up>
(run from scans/opt_cma)"""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

V = Path("/tmp/yb-sim-phil-michwill/painval")
if sys.argv[1] == "run":  # run <out> <evaluator> <tag> <pain or "off"> <label>
    out, ev, tag, pain, lab = Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    g = json.loads((out / tag / "gen.json").read_text())
    g["wf"].update(evaluator=ev, dump_dir=str(V / lab / "dumps"), stop=[1, 0, 8.0, 182.0])
    if pain != "off":
        g["wf"]["pain"] = [float(x) for x in pain.split(":")]
    (V / lab).mkdir(parents=True, exist_ok=True)
    (V / lab / "gen.json").write_text(json.dumps(g))
    sys.argv = ["evaluate.py", "--gen", str(V / lab / "gen.json"), "--ids", "0", "--out", str(V / lab / "eval"),
                "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)

day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
out, ev, tag, pain = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
for p, lab in (("off", f"{tag}-off"), (pain, f"{tag}-pain")):
    r = subprocess.run([sys.executable, __file__, "run", str(out), ev, tag, p, lab], capture_output=True, text=True)
    if r.returncode:
        print(lab, "FAILED", r.stdout[-800:], r.stderr[-1500:])
        sys.exit(1)
a, b, c = (np.load(f) for f in (out / tag / "eval" / "0000.npz", V / f"{tag}-off" / "eval" / "0000.npz",
                                 V / f"{tag}-pain" / "eval" / "0000.npz"))
common = [k for k in a.files if k in b.files and k not in ("host", "build_s", "run_s", "elapsed_ms")]
diff = [k for k in common if not np.array_equal(np.asarray(a[k]), np.asarray(b[k]), equal_nan=True)]
print(f"pain off: {len(common)} common metrics with the chain's run, {len(diff)} differ {diff[:6]}")
print(f"pain on: episodes {float(np.ravel(c['yb_pain_episodes'])[0]):.0f}, days in pain {float(np.ravel(c['yb_pain_days'])[0]):.0f}; "
      f"APY {float(np.ravel(c['yb_apy'])[0]) * 100:.2f}% vs {float(np.ravel(b['yb_apy'])[0]) * 100:.2f}% without")


def snaps(lab: str) -> list[tuple[int, float, float, float]]:
    rows = []
    for f in sorted((V / lab / "dumps").glob("0000-*.json"), key=lambda f: int(f.stem.split("-")[1])):
        d = json.loads(f.read_text())
        h, y = d["historical_state"], d["yb_state"]
        ps, px = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
        sh = float(y["collateral"]) / float(h["total_supply"])
        ef = (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps
        rows.append((int(f.stem.split("-")[1]), ps / px - 1.0, float(y["rate"]), ef))
    return rows


S = snaps(f"{tag}-pain")
t0 = int(json.loads((out / tag / "gen.json").read_text())["wf"]["T0"])
# the expected switches by the trigger rule on the pain run's own daily gaps
exp, state, seg, pend, side, run_off, run_in, run_flip = [], 0, t0, None, 0, 0, 0, 0
for ts, g, _, _ in S:
    if pend is not None and ts >= pend:
        state, seg, pend, run_off, run_in, run_flip = 1 - state, ts, None, 0, 0, 0
        exp.append((day(ts), "catch-up" if state else "settings"))
    if pend is not None or ts < seg + 7 * 86400:
        continue
    if state == 0:
        run_off = run_off + 1 if abs(g) >= 0.05 else 0
        if run_off >= 3:
            pend, side = ts + 8 * 86400, (1 if g > 0 else -1)
    else:
        run_in = run_in + 1 if abs(g) <= 0.02 else 0
        run_flip = run_flip + 1 if side * g <= -0.05 else 0
        if run_in >= 3:
            pend = ts + 8 * 86400
        elif run_flip >= 3:
            side, seg, run_in, run_flip = -side, ts + 8 * 86400, 0, 0
got = [(day(S[i][0]), "catch-up" if S[i][2] > S[i - 1][2] else "settings") for i in range(1, len(S)) if S[i][2] != S[i - 1][2]]
print(f"switches by the rule on the daily gaps (first 8): {exp[:8]}")
print(f"donation-rate changes in the dumps (first 8):     {got[:8]}")
if got:
    i0 = next(i for i in range(1, len(S)) if S[i][2] != S[i - 1][2])
    i1 = next((i for i in range(i0 + 1, len(S)) if S[i][2] != S[i - 1][2]), len(S) - 1)
    print(f"the first catch-up {day(S[i0][0])} - {day(S[i1][0])}: fundamental {100 * (S[i1][3] / S[i0 - 1][3] - 1):+.2f}%, "
          f"gap {100 * S[i0][1]:+.1f}% -> {100 * S[i1][1]:+.1f}%")
