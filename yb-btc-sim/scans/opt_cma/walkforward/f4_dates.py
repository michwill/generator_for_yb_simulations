"""[f4_dates.py] F4 versions at the walk-forward's own decision times, price paths only (user, 2027-01-02: "what are the
critical dates/times you'd check the new generator on since you have data saved, without simulation?"). Per decision cut
(the hour its trigger fired, from the runs' logs): continuations measured over 30 days from the switch a day later - the
largest rise and fall from the switch, the largest 3-day rise and fall, a rebound after a 10% fall - each with the real
tape's value and the share of paths at least as extreme; then the real values' ranks pooled over the cuts (an even
spread: right on average). Single dates are one draw each: judge the pooled rows, not one date.

  python walkforward/f4_dates.py --f4 f4_v19_4 --n 1000 --procs 64   (from scans/opt_cma; SCAN_KLINES set)
"""
import argparse, multiprocessing as mp, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent), ".", "../lib"]
import wf_paths as P  # noqa: E402
from f4_vcheck import measures  # noqa: E402
CUTS = [("A", "2020-02-22T00", "re-attach, then the Covid crash"), ("A", "2022-04-14T00", "re-attach, then Luna"), ("A", "2023-01-13T17", "re-attach, jump next day"),
        ("A", "2023-02-21T10", "re-attach, then SVB"), ("A", "2023-06-11T07", "re-attach, then the ETF-filing rally"), ("A", "2023-10-29T06", "re-attach after the October jump"),
        ("A", "2024-02-01T16", "re-attach, then the 2024 rally"), ("A", "2024-02-19T14", "re-attach, then the Feb 28 jump"), ("A", "2024-03-18T07", "re-attach near the top"),
        ("B", "2023-02-16T02", "chase: jump that faded"), ("B", "2023-03-13T04", "chase: SVB rebound under way"), ("B", "2023-06-05T21", "chase down: SEC news"),
        ("B", "2023-08-29T20", "chase: one-day spike"), ("B", "2023-10-24T07", "chase: October breakout"), ("B", "2024-01-12T21", "chase down: ETF launch"),
        ("B", "2024-02-14T15", "chase: rally leg one"), ("B", "2024-02-27T02", "chase: a day before the jump"), ("B", "2021-07-27T00", "chase: July 2021 reversal"),
        ("C", "2023-04-23T03", "quiet re-attach"), ("C", "2023-09-03T19", "quiet re-attach"), ("C", "2023-12-03T00", "forced, quiet")]
KEYS = ("up30", "down30", "rise3", "fall3", "vreb30")
def one(a):
    cut, seed, t_end, f4 = a
    m = measures(P.continuation(cut, seed, t_end, f4)[0], 24); return [m[k] for k in KEYS]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--f4", default="f4_v19_4"); ap.add_argument("--n", type=int, default=1000); ap.add_argument("--procs", type=int, default=64)
    a = ap.parse_args(); ts = lambda s: int(datetime.fromisoformat(s + ":00").replace(tzinfo=timezone.utc).timestamp())  # noqa: E731
    with mp.get_context("fork").Pool(a.procs) as pool:
        for f4 in a.f4.split(","):
            jobs = [(ts(c), s, ts(c) + 32 * 86400, f4) for _, c, _ in CUTS for s in range(1, a.n + 1)]
            X = np.array(pool.map(one, jobs, chunksize=25)).reshape(len(CUTS), a.n, len(KEYS))
            print(f"== {f4}, {a.n} paths per cut; over 30 days from the switch (cut + 1 day): real value (share of paths at least as extreme)")
            print(f"{'':2s}{'cut (UTC)':14s} {'vol30':>6s} | {'largest rise':>16s} {'largest fall':>16s} {'3-day rise':>16s} {'3-day fall':>16s} | rebound after a 10% fall")
            U = {k: [] for k in KEYS[:4]}
            for i, (g, c, why) in enumerate(CUTS):
                lp = np.log(P.hourly_history(ts(c) + 32 * 86400)); k = len(lp) - 1 - 32 * 24; R = measures(lp[k:], 24)
                v = np.std(np.diff(lp[k - 720:k + 1:24])) * np.sqrt(365); cells = []
                for j, key in enumerate(KEYS[:4]):
                    x = X[i, :, j]; up = key in ("up30", "rise3"); p = np.mean(x >= R[key]) if up else np.mean(x <= R[key]); U[key].append(p); cells.append(f"{100*R[key]:+6.1f}% ({100*p:4.1f}%)")
                vr = f"{100*R['vreb30']:+.0f}% ({100*np.mean(X[i, :, 4] >= R['vreb30']):.1f}%)" if np.isfinite(R["vreb30"]) and R["vreb30"] > -1 else f"none ({100*np.mean(X[i, :, 4] > -1):.0f}% of paths fall 10%)"
                print(f"{g} {c.replace('T', ' ')}h {100*v:5.0f}% | " + " ".join(f"{x:>16s}" for x in cells) + f" | {vr:34s} {why}")
            for g in "ABC":
                I = [i for i, c in enumerate(CUTS) if c[0] == g]
                print(f"  group {g}: mean share " + ", ".join(f"{k} {100*np.mean([U[k][i] for i in I]):.0f}%" for k in U) + " (50% = right on average; low = real moves larger than forecast)")
            print("  all cuts: below 10% / above 90%: " + ", ".join(f"{k} {sum(u < .1 for u in U[k])} / {sum(u > .9 for u in U[k])}" for k in U) + f" of {len(CUTS)} (about {len(CUTS)/10:.0f} each expected)", flush=True)
    print("DATES DONE")
if __name__ == "__main__":
    main()
