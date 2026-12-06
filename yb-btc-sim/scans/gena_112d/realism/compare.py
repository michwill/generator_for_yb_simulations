"""Real BTC vs Generator A (before-start) vs F4 (conditional, chop on) on the same 22 windows of 112 days (Mondays every
4 weeks, 2024-11-04 .. 2026-06-15), hourly. Real: value [bootstrap 90% over windows]; generators: all seeds pooled
[10-90% over seeds, each seed = the 22 windows]. Trailing variance uses the real 30 days before each window."""
import sys
import numpy as np
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../synth"))
from f4_paths import f4_hourly

D = np.load(sys.argv[1])
real, gen, starts = D["real"], D["gen"], D["starts"]
NW, NS, H = gen.shape[0], gen.shape[1], gen.shape[2] - 1
f4 = np.array([[f4_hourly(int(t), H, float(np.exp(real[w, 720])), 1 + s)["logp"] for s in range(NS)]
               for w, t in enumerate(starts)])
pre = real[:, :720]
SETS = {"real": real[:, None, :],
        "gen A": np.concatenate([np.repeat(pre[:, None], NS, 1), gen], axis=2),
        "F4": np.concatenate([np.repeat(pre[:, None], NS, 1), f4 - f4[:, :, :1] + real[:, None, 720:721]], axis=2)}
A0 = 720
rng = np.random.default_rng(3)


class P:
    def __init__(self, lp):
        self.lp = lp; r = np.diff(lp)
        self.cs = np.concatenate([[0], np.cumsum(r * r)])
        self.v = np.full(len(lp), np.nan); self.v[720:] = (self.cs[720:] - self.cs[:-720]) / 720
        t = np.arange(730, len(lp))
        self.z1 = np.zeros(len(lp)); self.z4 = np.zeros(len(lp))
        self.z1[t] = np.abs(lp[t] - lp[t - 1]) / np.sqrt(self.v[t - 1])
        self.z4[t] = np.abs(lp[t] - lp[t - 4]) / np.sqrt(4 * self.v[t - 4])
        flag = (self.z1 > 3) | (self.z4 > 3); self.cf = np.concatenate([[0], np.cumsum(flag)])

    def shocks(self, kind, Hmax):
        t = np.arange(A0 + 4, len(self.lp) - Hmax - 1)
        cand = t[(self.z4 if kind == "4h" else self.z1)[t] > 3]
        ev, last = [], -10**9
        for x in cand:
            if x - last >= 24: ev.append(x); last = x
        return np.array(ev, dtype=int)


PRE = {nm: [[P(X[w, s]) for w in range(NW)] for s in range(X.shape[1])] for nm, X in SETS.items()}


def report(label, fn, f="{:.2f}"):
    """fn(list of P over windows, window indices) -> value"""
    row = []
    for nm, reps in PRE.items():
        if nm == "real":
            q = reps[0]; v = fn(q)
            bs = [fn([q[i] for i in rng.integers(0, NW, NW)]) for _ in range(300)]
            lo, hi = np.nanpercentile(bs, [5, 95])
        else:
            v = fn([p for rep in reps for p in rep]); per = [fn(rep) for rep in reps]
            lo, hi = np.nanpercentile(per, [10, 90])
        row.append(f"{nm}: {f.format(v)} [{f.format(lo)},{f.format(hi)}]")
    print(f"  {label:34s} " + " | ".join(row))


print(f"{NW} windows x 112 d; generators {NS} seeds each")
print("annualized spread of H-hour moves")
for Hh in (1, 24, 168):
    report(f"{Hh} h", lambda q, Hh=Hh: np.sqrt(np.mean(np.concatenate([(p.lp[A0 + Hh:] - p.lp[A0:-Hh]) ** 2 for p in q])) * 8760 / Hh), "{:.0%}")
print("VR any time (net^2 / realized)")
for Hh in (6, 24, 72, 168, 672):
    report(f"{Hh} h", lambda q, Hh=Hh: sum(np.sum((p.lp[A0 + Hh:] - p.lp[A0:-Hh]) ** 2) for p in q)
           / sum(np.sum(p.cs[A0 + Hh:] - p.cs[A0:-Hh]) for p in q))
for kind in ("4h", "1h"):
    L = 4 if kind == "4h" else 1
    print(f"after |{kind} move| > 3 sigma of trailing 30 d, 24 h apart")
    report("shocks per year", lambda q: sum(len(p.shocks(kind, 72)) for p in q) / (len(q) * H / 8766), "{:.0f}")
    for Hh in (6, 24, 72):
        report(f"VR next {Hh} h", lambda q, Hh=Hh: sum(np.sum((p.lp[e + Hh] - p.lp[e]) ** 2) for p in q for e in [p.shocks(kind, 72)])
               / sum(np.sum(p.cs[e + Hh] - p.cs[e]) for p in q for e in [p.shocks(kind, 72)]))
    for Hh in (24, 72):
        report(f"retraced after {Hh} h", lambda q, Hh=Hh: sum(np.sum(-np.sign(p.lp[e] - p.lp[e - L]) * (p.lp[e + Hh] - p.lp[e])) for p in q for e in [p.shocks(kind, 72)])
               / sum(np.sum(np.abs(p.lp[e] - p.lp[e - L])) for p in q for e in [p.shocks(kind, 72)]), "{:+.0%}")
    report("vol next 72 h / trailing", lambda q: np.sqrt(np.mean(np.concatenate([(p.cs[e + 72] - p.cs[e]) / (72 * p.v[e - L]) for p in q for e in [p.shocks(kind, 72)]]))), "{:.2f}x")
print("windows that start calm (no 3-sigma move in the past 72 h) with a big move inside: VR")
for Hh in (24, 72):
    def calm(q, Hh=Hh):
        n = d = 0.0
        for p in q:
            s = np.arange(A0 + 72, len(p.lp) - Hh - 1)
            m = (p.cf[s + 1] - p.cf[s - 71] == 0) & (p.cf[s + Hh + 1] - p.cf[s + 1] > 0)
            n += np.sum((p.lp[s[m] + Hh] - p.lp[s[m]]) ** 2); d += np.sum(p.cs[s[m] + Hh] - p.cs[s[m]])
        return n / d
    report(f"{Hh} h", calm)
print("volatility clustering: autocorrelation of |1 h return|")
for lag in (1, 24, 168):
    def ac(q, lag=lag):
        out = []
        for p in q:
            a = np.abs(np.diff(p.lp[A0:])); a = a - a.mean()
            out.append(np.sum(a[lag:] * a[:-lag]) / np.sum(a * a))
        return np.mean(out)
    report(f"lag {lag} h", ac)
report("hourly return kurtosis", lambda q: (lambda r: np.mean(r**4) / np.mean(r**2) ** 2)(np.concatenate([np.diff(p.lp[A0:]) for p in q])), "{:.1f}")
print("112-day outcomes")
report("net move, mean", lambda q: np.mean([p.lp[-1] - p.lp[A0] for p in q]), "{:+.1%}")
report("net move, spread", lambda q: np.std([p.lp[-1] - p.lp[A0] for p in q]), "{:.1%}")
report("max drawdown, median", lambda q: np.median([np.max(np.maximum.accumulate(p.lp[A0:]) - p.lp[A0:]) for p in q]), "{:.1%}")
report("worst 7-day drop, median", lambda q: np.median([np.max(-(p.lp[A0 + 168:] - p.lp[A0:-168])) for p in q]), "{:.1%}")
report("worst 7-day drop, 90th pct", lambda q: np.percentile([np.max(-(p.lp[A0 + 168:] - p.lp[A0:-168])) for p in q], 90), "{:.1%}")
print(f"\ngen A lineage: continuation share at eligible joins {D['cont'].mean():.0%}; largest single-source-week share median "
      f"{np.median(D['week']):.0%} (max {D['week'].max():.0%}); removed drift {np.mean(D['drift']) * 86400 * 365:+.1%}/yr "
      f"[{np.min(D['drift']) * 86400 * 365:+.1%}, {np.max(D['drift']) * 86400 * 365:+.1%}] over starts")
