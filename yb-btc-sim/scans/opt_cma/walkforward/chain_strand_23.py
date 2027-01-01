import json, glob
from pathlib import Path
from datetime import datetime, timezone
H = Path.home() / "generator_for_yb_simulations"
def row(f):
    d = json.loads(Path(f).read_text()); h, y = d["historical_state"], d["yb_state"]
    ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    b = [float(x) / 1e18 for x in h["balances"]]
    ef = (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps
    em = ((b[0] + b[1] * p) * sh - float(y["debt"]) / 1e18) / p
    return ef, em, ps / p - 1
cache = {}
def mons(w):
    if w not in cache:
        out = []
        for m in glob.glob(str(w / "mon-*")):
            try:
                out.append((int(json.loads((Path(m) / "gen.json").read_text())["wf"]["T0"]), Path(m)))
            except Exception:
                pass
        cache[w] = sorted(out)
    return cache[w]
def val(w, t):
    for t0, m in reversed(mons(w)):
        if t0 <= t:
            f = m / "dumps" / f"0000-{t}.json"
            return row(f) if f.exists() else None
    return None
day = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())
chains = {"-gu23": H / "yb-dd4/scans/opt_cma/results/walkforward-gu23", "-gv23": H / "yb-dd4/scans/opt_cma/results/walkforward-gv23", "-gj23": H / "yb-dd4/scans/opt_cma/results/walkforward-gj23", "-gk23": H / "yb-dd4/scans/opt_cma/results/walkforward-gk23", "-gt23": H / "yb-dd4/scans/opt_cma/results/walkforward-gt23", "-gs189": H / "yb-btc-sim/scans/opt_cma/results/walkforward-gs189",
          "-ge23": H / "yb-dd2/scans/opt_cma/results/walkforward-ge23", "-gf23": H / "yb-dd/scans/opt_cma/results/walkforward-gf23"}
t0, t1 = day("2023-01-02"), day("2024-06-30")
print(f"{'chain':8s} | fundamental APR  redemption APR | {'max gap':>8s} (date)        | longest run 5%+ off (dates)              | longest run 10%+ off | gap at end")
for k, w in chains.items():
    rows = [(t, val(w, t)) for t in range(t0, t1 + 1, 86400)]
    rows = [(t, r) for t, r in rows if r]
    d = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
    def longest(th):
        best, cur, start, bs = 0, 0, None, None
        for t, r in rows:
            if abs(r[2]) >= th:
                cur += 1
                start = start or t
                if cur > best:
                    best, bs = cur, (start, t)
            else:
                cur, start = 0, None
        return best, bs
    tm, rm = max(rows, key=lambda x: abs(x[1][2]))
    l5, s5 = longest(0.05)
    l10, s10 = longest(0.10)
    yrs = (rows[-1][0] - rows[0][0]) / 86400 / 365
    fa = 100 * ((rows[-1][1][0] / rows[0][1][0]) ** (1 / yrs) - 1)
    ra = 100 * ((rows[-1][1][1] / rows[0][1][1]) ** (1 / yrs) - 1)
    print(f"{k:8s} | {fa:+15.2f}% {ra:+14.2f}% | {100 * rm[2]:+7.1f}% ({d(tm)}) | {l5:4d} d ({d(s5[0]) + ' - ' + d(s5[1]) if s5 else '':23s}) | {l10:4d} d ({d(s10[0]) + ' - ' + d(s10[1]) if s10 else '':23s}) | {100 * rows[-1][1][2]:+6.1f}% ({d(rows[-1][0])})")
