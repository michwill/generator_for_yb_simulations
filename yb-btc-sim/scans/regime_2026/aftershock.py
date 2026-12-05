"""Is BTC choppier after big moves, and can the recent past tell? Real hourly BTCUSDT 2017-08 .. 2026-12
(scripts/fetch_hourly_history.py, then the 1 s close cache) against 40 F4 paths over the same hours (seeds 3000-3039,
from F4's 2016 anchor, as btc_f4_oscillator_simulator/generate_fig11_clustering.py).

  VR(H)       variance ratio over H hours: (net move)^2 / realized variance (sum of squared hourly returns), summed over
              the windows; 1 for a random walk, below 1 when the price comes back, above 1 when it trends
  shocks      |4 h move| > 3 sigma of the trailing 30 days, 24 h apart: VR after the shock, the share of the shock
              retraced, and the volatility against before
  persistence the next 24 h / 72 h VR by the past day: its VR (choppy / trending) and its variance against the
              trailing month (calm / hot); per calendar year, and F4's spread per path and per one-year slice

usage: uv run python scans/regime_2026/aftershock.py      (~1 min)
"""
import sys
import numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent / "btc_f4_oscillator_simulator"))
from f4_oscillator_generator import F4StepOscillatorGenerator, F4OscillatorConfig

E0, E1 = 1730419200, 1796392800
CACHE = ROOT / "data/klines-cache/btcusdt-1s-close.f64"
old = np.load(ROOT / "data/btc-1h-history.npz")
t_old, p_old = old["t"] + 3600, old["close"]   # close of the bar opening at t = price at t + 1 h
grid = np.arange(t_old[0], E1, 3600)
c = np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))
p = np.full(len(grid), np.nan)
idx = np.searchsorted(grid, t_old); ok = (idx < len(grid)) & (grid[np.minimum(idx, len(grid) - 1)] == t_old)
p[idx[ok]] = p_old[ok]
m = grid > E0
p[m] = c[grid[m] - 1 - E0]
for i in range(1, len(p)):  # forward-fill outages
    if not np.isfinite(p[i]): p[i] = p[i - 1]
real = np.log(p)
print(f"real hourly {len(real)} h, {np.sum(~ok)} gaps filled")

H0_2016 = int((grid[0] - 1468080000) // 3600)  # hours from 2016-07-09 16:00 (F4's anchor)
gen = F4StepOscillatorGenerator(F4OscillatorConfig())
f4 = []
for i in range(40):
    sim = gen.generate(n_steps=H0_2016 + len(real) + 24, initial_price=650.0, seed=3000 + i)
    r = sim["returns"][H0_2016:H0_2016 + len(real) - 1]
    f4.append(np.concatenate([[0], np.cumsum(r)]))
print("F4 40 paths generated")

HS = [6, 24, 72, 168]


def trailing_var(r, w=720):
    cs = np.concatenate([[0], np.cumsum(r * r)])
    v = np.full(len(r) + 1, np.nan)
    v[w:] = (cs[w:] - cs[:-w]) / w   # mean squared hourly return over the w hours ending at index t
    return v


def shocks(lp, k=3.0, L=4, gap=24):
    r = np.diff(lp); v = trailing_var(r)
    ev, last = [], -10**9
    for t in range(720 + L, len(lp) - max(HS) - 1):
        s = lp[t] - lp[t - L]
        if abs(s) > k * np.sqrt(L * v[t - L]) and t - last >= gap:
            ev.append((t, s, v[t - L])); last = t
    return ev


def post_stats(lp, ev):
    r = np.diff(lp); cs2 = np.concatenate([[0], np.cumsum(r * r)])
    out = {}
    for H in HS:
        N = np.array([lp[t + H] - lp[t] for t, s, v in ev])
        RV = np.array([cs2[t + H] - cs2[t] for t, s, v in ev])
        sg = np.array([np.sign(s) for t, s, v in ev]); S = np.array([abs(s) for t, s, v in ev])
        V0 = np.array([v for t, s, v in ev])
        out[H] = dict(N2=np.sum(N**2), RV=np.sum(RV), retr=-np.sum(sg * N), S=np.sum(S), volr=np.sum(RV / (H * V0)), n=len(N))
    return out


def uncond(lp, H):
    N = lp[H:] - lp[:-H]; r = np.diff(lp); cs2 = np.concatenate([[0], np.cumsum(r * r)])
    RV = cs2[H:] - cs2[:-H]
    return np.sum(N**2) / np.sum(RV)


def summarize(name, stats_list, lps):
    print(f"\n{name}: {sum(s[HS[0]]['n'] for s in stats_list)} shocks (|4 h move| > 3 trailing-30d sigma, 24 h apart)")
    print(f"  {'H':>5} {'VR after shock':>15} {'VR any time':>12} {'retraced':>9} {'vol vs before':>14}")
    for H in HS:
        tot = {k: sum(s[H][k] for s in stats_list) for k in ("N2", "RV", "retr", "S", "volr", "n")}
        vu = np.mean([uncond(lp, H) for lp in lps])
        print(f"  {H:4d}h {tot['N2'] / tot['RV']:15.2f} {vu:12.2f} {tot['retr'] / tot['S']:9.1%} {np.sqrt(tot['volr'] / tot['n']):13.2f}x")


summarize("real BTC 2017-08..2026-12", [post_stats(real, shocks(real))], [real])
summarize("real BTC 2024-11..2026-12", [post_stats(real[-(E1 - E0) // 3600:], shocks(real[-(E1 - E0) // 3600:]))], [real[-(E1 - E0) // 3600:]])
summarize("F4, 40 paths, same hours", [post_stats(lp, shocks(lp)) for lp in f4], f4)

# per-path spread of F4's VR after shocks at 72 h
vr72 = []
for lp in f4:
    s = post_stats(lp, shocks(lp))[72]; vr72.append(s["N2"] / s["RV"])
print(f"  F4 per-path VR after shock at 72 h: median {np.median(vr72):.2f}, 10-90% {np.percentile(vr72, 10):.2f}-{np.percentile(vr72, 90):.2f}")


# regime persistence: does a choppy past day predict a choppy next day?
def persistence(lps, P=24, F=(24, 72), stride=6):
    rows = []
    for lp in lps:
        r = np.diff(lp); cs2 = np.concatenate([[0], np.cumsum(r * r)]); v = trailing_var(r)
        for t in range(720 + P, len(lp) - max(F) - 1, stride):
            rv_p = cs2[t] - cs2[t - P]
            if rv_p <= 0: continue
            cp = (lp[t] - lp[t - P]) ** 2 / rv_p            # past choppiness: 1 random walk, < 1 choppy, > 1 trending
            vl = rv_p / (P * v[t - P])                      # past day's variance vs the trailing month
            fut = [((lp[t + f] - lp[t]) ** 2, cs2[t + f] - cs2[t]) for f in F]
            rows.append((cp, vl, *[x for pair in fut for x in pair]))
    return np.array(rows)


for name, lps in (("real BTC 2017-26", [real]), ("F4 40 paths", f4)):
    R = persistence(lps)
    print(f"\n{name}: the next day / 3 days' VR (net move^2 / realized variance), by the past day's state")
    qc = np.quantile(R[:, 0], [1 / 3, 2 / 3]); qv = np.quantile(R[:, 1], [1 / 3, 2 / 3])
    gc = np.digitize(R[:, 0], qc); gv = np.digitize(R[:, 1], qv)
    print(f"  {'past day':28s} {'next 24 h':>9} {'next 72 h':>9} {'share':>6}")
    for lab, g in (("choppy (VR < %.2f)" % qc[0], gc == 0), ("middle", gc == 1), ("trending (VR > %.2f)" % qc[1], gc == 2)):
        print(f"  {lab:28s} {R[g, 2].sum() / R[g, 3].sum():9.2f} {R[g, 4].sum() / R[g, 5].sum():9.2f} {g.mean():6.0%}")
    for lab, g in (("calm (var < %.2fx month)" % qv[0], gv == 0), ("normal", gv == 1), ("hot (var > %.2fx month)" % qv[1], gv == 2)):
        print(f"  {lab:28s} {R[g, 2].sum() / R[g, 3].sum():9.2f} {R[g, 4].sum() / R[g, 5].sum():9.2f} {g.mean():6.0%}")
    hc = (gv == 2) & (gc == 0)
    print(f"  {'hot and choppy':28s} {R[hc, 2].sum() / R[hc, 3].sum():9.2f} {R[hc, 4].sum() / R[hc, 5].sum():9.2f} {hc.mean():6.0%}")
    ht = (gv == 2) & (gc == 2)
    print(f"  {'hot and trending':28s} {R[ht, 2].sum() / R[ht, 3].sum():9.2f} {R[ht, 4].sum() / R[ht, 5].sum():9.2f} {ht.mean():6.0%}")
    ct = (gv == 0) & (gc == 2)
    print(f"  {'calm and trending':28s} {R[ct, 2].sum() / R[ct, 3].sum():9.2f} {R[ct, 4].sum() / R[ct, 5].sum():9.2f} {ct.mean():6.0%}")

# ---------------------------------------------------------------- per year, and F4's spread
grid0 = 1502942400 + 3600

def hot_calm(R):
    qv = np.quantile(R[:, 1], [1 / 3, 2 / 3]); gv = np.digitize(R[:, 1], qv)
    f = lambda g, a, b: R[g, a].sum() / R[g, b].sum()
    return [f(gv == 0, 2, 3), f(gv == 2, 2, 3), f(gv == 0, 4, 5), f(gv == 2, 4, 5)]

print("\nper year, real: next-24h VR after calm / hot days, next-72h VR after calm / hot days")
for y in range(2018, 2027):
    a = int((np.datetime64(f"{y}-01-01") - np.datetime64("1970-01-01")).astype("timedelta64[s]").astype(int) - grid0) // 3600
    b = int((np.datetime64(f"{y + 1}-01-01") - np.datetime64("1970-01-01")).astype("timedelta64[s]").astype(int) - grid0) // 3600
    lp = real[max(0, a - 800):min(len(real), b + 80)]
    v = hot_calm(persistence([lp]))
    print(f"  {y}: 24 h {v[0]:.2f} / {v[1]:.2f}   72 h {v[2]:.2f} / {v[3]:.2f}")
vals = np.array([hot_calm(persistence([lp])) for lp in f4])
print("F4 per path (9 years each): median [10-90%]")
for k, lab in enumerate(["24 h after calm", "24 h after hot", "72 h after calm", "72 h after hot"]):
    print(f"  {lab}: {np.median(vals[:, k]):.2f} [{np.percentile(vals[:, k], 10):.2f}, {np.percentile(vals[:, k], 90):.2f}]")
d = vals[:, 2] - vals[:, 3]
rv = hot_calm(persistence([real]))
print(f"  72 h calm minus hot: F4 median {np.median(d):+.2f} [{np.percentile(d, 10):+.2f}, {np.percentile(d, 90):+.2f}], max {d.max():+.2f}; real {rv[2] - rv[3]:+.2f}")
# F4 per year-length slices, to compare with the per-year real spread
dy = []
for lp in f4:
    for y in range(9):
        s = lp[y * 8760:(y + 1) * 8760 + 800]
        v = hot_calm(persistence([s])); dy.append(v[2] - v[3])
dy = np.array(dy)
print(f"  72 h calm minus hot, F4 one-year slices: median {np.median(dy):+.2f} [{np.percentile(dy, 10):+.2f}, {np.percentile(dy, 90):+.2f}], share above +0.3: {np.mean(dy > 0.3):.0%}")
