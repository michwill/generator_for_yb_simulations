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
def apr(w, a, b):
    ra, rb = val(w, day(a)), val(w, day(b))
    if not (ra and rb): return None
    yrs = (day(b) - day(a)) / 86400 / 365
    return 100 * ((rb[0] / ra[0]) ** (1 / yrs) - 1), 100 * ((rb[1] / ra[1]) ** (1 / yrs) - 1), 100 * (rb[0] / ra[0] - 1)
print(f"{'chain':8s} | Jan 2 2023 - Jun 30 2024: fund. APR / redeem APR | 2023 (to Dec 31): fund. APR | Dec 31 2023 - Jun 30 2024: fund. APR (change)")
for k, w in chains.items():
    a1, a2, a3 = apr(w, "2023-01-02", "2024-06-30"), apr(w, "2023-01-02", "2023-12-31"), apr(w, "2023-12-31", "2024-06-30")
    f = lambda x, i: f"{x[i]:+6.2f}%" if x else "   n/a"
    print(f"{k:8s} | {f(a1, 0):>22s} / {f(a1, 1):>8s} | {f(a2, 0):>14s} | {f(a3, 0):>14s} ({f(a3, 2)})")
