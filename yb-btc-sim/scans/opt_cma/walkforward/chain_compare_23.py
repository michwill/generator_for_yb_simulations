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
print(f"{'chain':8s} | {'fund. Jul 23':>12s} {'Jan 24':>8s} {'Jun 30 24':>10s} | {'redeem Jun 30':>13s} | {'max gap':>8s} {'days 5%+ off':>12s} {'mean TRD':>9s} {'max TRD':>8s}")
for k, w in chains.items():
    b = val(w, t0)
    rows = [(t, val(w, t)) for t in range(t0, t1 + 1, 86400)]
    rows = [(t, r) for t, r in rows if r]
    at = lambda s: next((r for t, r in rows if t == day(s)), None)
    trd = [1 - r[1] / r[0] for _, r in rows]
    gaps = [abs(r[2]) for _, r in rows]
    f = lambda s: f"{100 * (at(s)[0] / b[0] - 1):+.2f}%" if at(s) else "-"
    e = at("2024-06-30")
    print(f"{k:8s} | {f('2023-07-01'):>12s} {f('2024-01-01'):>8s} {f('2024-06-30'):>10s} | {100 * (e[1] / b[1] - 1):+12.2f}% | "
          f"{100 * max(gaps):7.1f}% {100 * sum(g >= 0.05 for g in gaps) / len(gaps):11.1f}% {100 * sum(trd) / len(trd):8.2f}% {100 * max(trd):7.1f}%   ({len(rows)} days)")
