"""[choices_real.py] The winners f4_choices.py found per F4 version, each on the real tape from the decision's real state (user,
2027-01-02: "check preceeding decisions (which define which are the parameters with which the sudden drops or pumps are
met)"): the widest gap, the time 3%+ off and the fundamental value over --days without a re-decision.
  python walkforward/choices_real.py <results/choices dir>/<chain>/scores-....json --days 30   (from scans/opt_cma; SCAN_KLINES set)"""
import argparse, json, multiprocessing as mp, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path[:0] = ["walkforward", ".", "../lib"]
from ramp_replay import state  # noqa: E402
def job(a):
    lab, g, c, d, days = a; T0 = int(g["wf"]["T0"]); d.mkdir(parents=True, exist_ok=True); g = json.loads(json.dumps(g)); t = g["candidates"][0]
    g["candidates"] = [{k: c.get(k, t[k]) for k in t}]; ts = [T0 + h * 3600 for h in range(2, days * 24 + 1, 2)]
    g["wf"].update(H=days * 24 + 1, dump_ts=ts, dump_dir=str(d / "dumps")); (d / "gen.json").write_text(json.dumps(g))
    r = subprocess.run([sys.executable, "walkforward/ramp_replay.py", "run", str(d / "gen.json"), str(d / "eval")], capture_output=True, text=True)
    return lab, r.returncode, r.stderr[-200:]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("scores"); ap.add_argument("--days", type=int, default=30); a = ap.parse_args()
    f = Path(a.scores).resolve(); S = json.loads(f.read_text()); chain = f.parent.name; V = Path("/tmp/yb-sim-phil-michwill/rampreplay") / f"choices-{chain}"; jobs = []; info = []
    for m, x in S.items():
        g = json.loads((Path(f"results/walkforward-{chain}/mon-2023-01-i{m[1:]}").resolve() / "gen.json").read_text()); W = {}
        for v, y in x["f4"].items():
            s = [q if o else float("-inf") for q, o in zip(y["score"][:-1], x.get("ok") or [True] * len(y["score"]))]; W.setdefault(s.index(max(s)), []).append(v[3:])
            if x.get("added"): k = len(s) - x["added"]; W.setdefault(k + max(range(x["added"]), key=lambda j: s[k + j]), []).append(f"added {v[3:]}")
        W.setdefault(x["pick"], []).append("as run")
        for i, who in W.items():
            d = V / f"{m}-{i}"; jobs.append((f"{m}-{i}", g, x["cands"][i], d, a.days)); info.append((m, i, who, d, g, x))
    with mp.get_context("fork").Pool(min(12, len(jobs))) as p:
        for lab, rc, e in p.imap_unordered(job, jobs):
            if rc: print(lab, "FAILED", e)
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d")  # noqa: E731
    last = None
    for m, i, who, d, g, x in info:
        T0 = int(g["wf"]["T0"]); f0, g0, a0 = state(Path(g["wf"]["state_file"])); c = x["cands"][i]
        if m != last: print(f"== {m}: switch {day(T0)}, gap {g0:+.1%}, A {a0/1e3:.0f}k; {a.days} days on the real tape"); last = m
        R = [(t, *state(q)) for t in range(T0 + 7200, T0 + a.days * 86400 + 1, 7200) if (q := d / "dumps" / f"0000-{t}.json").exists()]
        w = max(R, key=lambda r: abs(r[2])); off = sum(abs(r[2]) >= .03 for r in R) / len(R)
        print(f"  {' + '.join(who):32s} A {c['pool.A']/1e3:5.1f}k {c['policy_params.0']*1e4:3.0f}bp RPF {c['pool.reserved_profit_fraction']:.2f}/{c['pool.hot_rpf']:.2f} don {100*c['pool.donation_apy']:.1f}% | widest {w[2]:+6.1%} ({day(w[0])}), 3%+ off {off:4.0%}, end gap {R[-1][2]:+6.1%}, fundamental {R[-1][1]/f0-1:+.2%}")
    print("REAL DONE")
if __name__ == "__main__":
    main()
