"""Post-shock choppiness per calendar year, real BTC hourly 2018..2026 (scripts/fetch_hourly_history.py, then the 1 s
close cache): for shocks |4 h move| > k sigma of the trailing 30 days (k = 3 and 2.5, 24 h apart), the VR (net move^2
/ realized variance) over the next 24 h and 72 h against any time in that year, the volatility over the next 72 h
against before, and the share of the shock retraced after 72 h.

usage: uv run python scans/regime_2026/peryear.py > scans/regime_2026/results/peryear.txt
"""
import numpy as np
E0, E1 = 1730419200, 1796392800
old = np.load("data/btc-1h-history.npz")
t_old, p_old = old["t"] + 3600, old["close"]
grid = np.arange(t_old[0], E1, 3600)
c = np.memmap("data/klines-cache/btcusdt-1s-close.f64", mode="r", dtype=np.float64, shape=(E1 - E0,))
p = np.full(len(grid), np.nan)
idx = np.searchsorted(grid, t_old); p[idx] = p_old
m = grid > E0; p[m] = c[grid[m] - 1 - E0]
for i in range(1, len(p)):
    if not np.isfinite(p[i]): p[i] = p[i - 1]
lp = np.log(p); r = np.diff(lp); cs2 = np.concatenate([[0], np.cumsum(r * r)])
v = np.full(len(lp), np.nan); v[720:] = (cs2[720:] - cs2[:-720]) / 720
years = np.array([np.datetime64(int(t), "s").astype("datetime64[Y]").astype(int) + 1970 for t in grid])

def events(k, L=4, gap=24, H=168):
    ev, last = [], -10**9
    for t in range(720 + L, len(lp) - H - 1):
        s = lp[t] - lp[t - L]
        if abs(s) > k * np.sqrt(L * v[t - L]) and t - last >= gap:
            ev.append((t, s)); last = t
    return ev

for k in (3.0, 2.5):
    ev = events(k)
    print(f"\nshocks: |4 h move| > {k} sigma of the trailing month; VR after the shock vs any time in that year; vol after vs before")
    print(f"  {'year':>5} {'n':>4} {'VR 24h after':>12} {'any':>5} {'VR 72h after':>12} {'any':>5} {'vol 72h':>8} {'retraced 72h':>12}")
    for y in range(2018, 2027):
        e = [(t, s) for t, s in ev if years[t] == y]
        if not e: continue
        row = []
        for H in (24, 72):
            N = np.array([lp[t + H] - lp[t] for t, s in e]); RV = np.array([cs2[t + H] - cs2[t] for t, s in e])
            yy = np.where(years[:-H] == y)[0]; Nu = lp[yy + H] - lp[yy]; RVu = cs2[yy + H] - cs2[yy]
            row += [np.sum(N ** 2) / np.sum(RV), np.sum(Nu ** 2) / np.sum(RVu)]
        vol = np.mean([(cs2[t + 72] - cs2[t]) / 72 / v[t - 4] for t, s in e]) ** 0.5
        retr = -np.sum([np.sign(s) * (lp[t + 72] - lp[t]) for t, s in e]) / np.sum([abs(s) for t, s in e])
        print(f"  {y:5d} {len(e):4d} {row[0]:12.2f} {row[1]:5.2f} {row[2]:12.2f} {row[3]:5.2f} {vol:7.2f}x {retr:12.0%}")
