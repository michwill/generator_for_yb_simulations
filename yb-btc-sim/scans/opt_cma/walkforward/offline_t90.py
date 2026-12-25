"""Variant 2 offline: M's yield part Y = (net + gm60_adj) / 2 per path (wiped -100%), less an exponential penalty on
the lowest daily TRD of the window's last 90 days (T90; re-attached at least once near the end?), per path or after
averaging over paths; each window's candidates (same start state, 4,000 forecast paths, a real run) ranked by it."""
import json, re, sys
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib")]
import optimize as O
RES = R / "scans/opt_cma/results"
IDS = list(range(6001, 10001))
def chosen(p):
    rows = [l for l in Path(p).read_text().splitlines()[2:] if l.strip()]
    return next(i for i, l in enumerate(rows) if l.startswith("->")), len(rows)
CACHE = {}
def paths(ev, c):
    if ev not in CACHE:
        n = len(json.loads((ev.parent / "gen.json").read_text())["candidates"])
        A, T, ext = O.summarise(ev, IDS, n, 1, 273.0, keys=("pool_harvest_share",))
        CACHE[ev] = ext
    e = CACHE[ev]; col = lambda k: e[k][:, c, 0].astype(float)
    nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)
    pr, g, a = nz(col("yb_pressure_frac_avg")), col("yb_apy_gm60"), col("yb_apy")
    with np.errstate(invalid="ignore", divide="ignore"):
        gadj = np.where(g >= 0, np.expm1(np.log1p(np.where(g >= 0, g, 0)) - 0.2 * pr), -1.0)
        net = np.where(np.isfinite(a), np.expm1(np.log1p(np.maximum(a, -0.999999)) - 0.2 * pr), np.nan)
    w = e["wiped"][:, c, 0] > 0
    Y = np.where(w, -1.0, 0.5 * (net + gadj))
    t90 = np.where(w, 1.0, np.minimum(nz(col("yb_trd_tail90_min")), 1.0))
    te = np.where(w, 1.0, np.minimum(nz(col("yb_trd_final")), 1.0))
    return Y, t90, te, w
def real(f, j, days):
    z = np.load(f); v = lambda k: float(np.ravel(z[k])[j])
    apy, te = v("yb_apy"), max(v("yb_trd_final"), 0.0)
    return {"apy": apy, "end": te, "peak": v("yb_trd_max"), "exit": (1 + apy) * (1 - te) ** (365 / days) - 1}
WIN = [("H1 2026", "-g3v189h1", "2026-01", 181.0, [("K", "h1k", "gmexit"), ("A", "h1a", "gcap"), ("D", "h1d", "gmean"), ("D cap", "h1dc", "gmean"),
        ("G70", "h1o", "g70"), ("G70 cap", "h1oc", "g70"), ("K all", "h1n", "kall"), ("K all cap", "h1nc", "kall"), ("M", "h1m", "mixend"), ("M cap", "h1mc", "mixend")]),
       ("H2 2026", "-g3v189", "2026-07", (1798052400 - 1782864000) / 86400, [("K", "g9k", "gmexit"), ("A", "g9a", "gcap"), ("D", "g9d", "gmean"), ("G70", "g9o", "g70"),
        ("K all", "g9n", "kall"), ("K all cap", "g9nc", "kall"), ("M", "g9m", "mixend"), ("M cap", "g9mc", "mixend")])]
TAUS, XS = (0.05, 0.10, 0.20), (0.10, 0.25, 0.50)
for wn, tag, lab, days, objs in WIN:
    W = RES / f"walkforward{tag}"; C = []
    fit = RES / f"wf{tag}-fit-{lab}"; j, _ = chosen(fit / "pick.txt")
    C.append(("G", paths(fit / "pick" / "eval", j), real(W / f"wf-real-{lab}/eval/0000.npz", 0, days)))
    for n, p, o in objs:
        d = W / f"yield-exp-{p}" / f"{o}-{lab}"
        if not (d / "real/eval/0000.npz").exists(): continue
        j, nr = chosen(d / "pick.txt")
        C.append((n, paths(d / "eval", j), real(d / "real/eval/0000.npz", 0, days)))
    d0 = W / f"yield-exp-{objs[0][1]}" / f"{objs[0][2]}-{lab}"; _, nr = chosen(d0 / "pick.txt")
    C.append(("live", paths(d0 / "eval", nr - 1), real(d0 / "real/eval/0000.npz", 2, days)))
    print(f"\n===== {wn}: {len(C)} candidates; forecast on 4,000 paths | real")
    print(f"{'':10s} {'mean Y':>7s} {'wiped':>6s} {'T90 mean':>8s} {'T90>5%':>6s} {'T90>20%':>7s} {'T90>50%':>7s} {'M':>7s} | {'APY':>7s} {'peak':>6s} {'end':>6s} {'exit':>7s}")
    for n, (Y, t, te, w), r in C:
        M = np.mean(Y - np.where(w, 0, np.maximum(0, te - 0.03)))
        print(f"{n:10s} {Y.mean():7.1%} {w.mean():6.1%} {t.mean():8.2%} {(t > .05).mean():6.1%} {(t > .2).mean():7.1%} {(t > .5).mean():7.2%} {M:7.1%} | "
              f"{r['apy']:7.1%} {r['peak']:6.1%} {r['end']:6.1%} {r['exit']:7.1%}")
    print(f"--- picks: ({'per path':>40s}) | ({'after averaging':>40s})")
    for tau in TAUS:
        for X in XS:
            lam = X / np.expm1(0.10 / tau)
            pp = [np.mean(Y - np.where(w, 0, lam * np.expm1(t / tau))) for _, (Y, t, te, w), _ in C]
            aa = [np.mean(Y) - lam * np.expm1(np.mean(np.where(w, 0, t)) / tau) for _, (Y, t, te, w), _ in C]
            a, b = int(np.argmax(pp)), int(np.argmax(aa))
            ra, rb = C[a][2], C[b][2]
            print(f"tau {tau:4.0%} X {X:4.0%}: {C[a][0]:9s} APY {ra['apy']:6.1%} end {ra['end']:5.1%} exit {ra['exit']:6.1%} | "
                  f"{C[b][0]:9s} APY {rb['apy']:6.1%} end {rb['end']:5.1%} exit {rb['exit']:6.1%}")
    # the tail: how much of the per-path penalty comes from the worst paths (tau 10%, X 25%)
    lam = 0.25 / np.expm1(1.0)
    print("--- per-path penalty at tau 10%, X 25%: total, and the share from the worst 0.1% / 1% / 5% of paths")
    for n, (Y, t, te, w), r in C:
        p = np.sort(np.where(w, 0, lam * np.expm1(t / 0.10)))[::-1]; s = p.sum()
        if s > 0:
            print(f"   {n:10s} penalty {p.mean():7.2%}  worst 0.1% {p[:4].sum() / s:5.0%}  1% {p[:40].sum() / s:5.0%}  5% {p[:200].sum() / s:5.0%}"
                  f"  | after averaging {lam * np.expm1(np.mean(np.where(w, 0, t)) / 0.10):7.2%}")
