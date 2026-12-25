"""Variant 2 on the M chain's windows: each half-year's 7 candidates (the pick step's 6 finalists + live, all from M's
state; forecasts on the 4,000 pick paths; real runs in walkforward-m189/fin-real-<lab>), chosen by M as run, by the
T90 penalty per path, per path floored at -100%, and after averaging; the choice's real outcome."""
import json, sys
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib")]
import optimize as O
RES = R / "scans/opt_cma/results"
IDS = list(range(6001, 10001))
LABS = [f"{y}-{m}" for y in range(2020, 2027) for m in ("01", "07")]
nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)
W = {}
for k, lab in enumerate(LABS):
    fit = RES / f"wf-m189-fit-{lab}"
    rows = [l for l in (fit / "pick.txt").read_text().splitlines()[2:] if l.strip()]
    ch = next(i for i, l in enumerate(rows) if l.startswith("->"))
    n = len(json.loads((fit / "pick/gen.json").read_text())["candidates"])
    A, T, e = O.summarise(fit / "pick/eval", IDS, n, 1, 273.0, keys=("pool_harvest_share",))
    col = lambda key: e[key][:, :, 0].astype(float)
    pr, g, a = nz(col("yb_pressure_frac_avg")), col("yb_apy_gm60"), col("yb_apy")
    with np.errstate(invalid="ignore", divide="ignore"):
        gadj = np.where(g >= 0, np.expm1(np.log1p(np.where(g >= 0, g, 0)) - 0.2 * pr), -1.0)
        net = np.where(np.isfinite(a), np.expm1(np.log1p(np.maximum(a, -0.999999)) - 0.2 * pr), np.nan)
    w = e["wiped"][:, :, 0] > 0
    Y = np.where(w, -1.0, 0.5 * (net + gadj)); t90 = np.where(w, 1.0, np.minimum(nz(col("yb_trd_tail90_min")), 1.0))
    te = np.where(w, 1.0, np.minimum(nz(col("yb_trd_final")), 1.0))
    wf = json.loads((RES / f"walkforward-m189/wf-real-{lab}/gen.json").read_text())["wf"]; days = wf["H"] / 24
    z = np.load(RES / f"walkforward-m189/fin-real-{lab}/eval/0000.npz")
    apy, end = np.ravel(z["yb_apy"]).astype(float), np.maximum(np.ravel(z["yb_trd_final"]).astype(float), 0)
    ts = 0.0 if k == 0 else max(float(np.ravel(np.load(RES / f"walkforward-m189/wf-real-{LABS[k - 1]}/eval/0000.npz")["yb_trd_final"])[0]), 0)
    mkt = (1 + apy) ** (days / 365) * (1 - end) / (1 - ts) - 1  # market value over the half-year (not annualised)
    W[lab] = dict(Y=Y, t90=t90, te=te, w=w, ch=ch, apy=apy, end=end, mkt=mkt, n=n, ts=ts)
    print(f"{lab}: start TRD {ts:5.1%}; real market change per candidate " + " ".join(f"{x:+6.1%}" for x in mkt)
          + "  (last = live; chain's pick #%d)" % ch, flush=True)
def choose(lab, kind, tau=None, X=None):
    d = W[lab]; Y, t, te, w = d["Y"], d["t90"], d["te"], d["w"]
    if kind == "M":
        v = np.mean(np.where(w, -1.0, Y - np.maximum(0, te - 0.03)), axis=0)
        return int(np.argmax(v[:-1]))  # as run: among the finalists only
    lam = X / np.expm1(0.10 / tau); pen = np.where(w, 0.0, lam * np.expm1(t / tau))
    if kind == "path": v = np.mean(Y - pen, axis=0)
    elif kind == "floor": v = np.mean(np.maximum(Y - pen, -1.0), axis=0)
    else: v = np.mean(Y, axis=0) - lam * np.expm1(np.mean(np.where(w, 0, t), axis=0) / tau)
    return int(np.argmax(v))
def row(name, picks):
    m = np.array([W[l]["mkt"][c] for l, c in zip(LABS, picks)]); e = np.array([W[l]["end"][c] for l, c in zip(LABS, picks)])
    tags = "".join("L" if c == W[l]["n"] - 1 else str(c) for l, c in zip(LABS, picks))
    print(f"{name:28s} {tags}  sum log market {np.sum(np.log1p(m)):+6.3f}  ended >5% detached {int(np.sum(e > 0.05)):2d}  "
          + " ".join(f"{x:+5.0%}" for x in m), flush=True)
print("\nchoice per half-year (0-5 finalist, L live) | real market-value change per half-year, 2020-01 ... 2026-07")
row("chain's pick (as run)", [W[l]["ch"] for l in LABS])
row("M rescored (fixed code)", [choose(l, "M") for l in LABS])
row("best in hindsight", [int(np.argmax(W[l]["mkt"])) for l in LABS])
row("live", [W[l]["n"] - 1 for l in LABS])
for kind in ("path", "floor", "avg"):
    for tau in (0.05, 0.10, 0.20):
        for X in (0.10, 0.25, 0.50):
            row(f"{kind:5s} tau {tau:3.0%} X {X:3.0%}", [choose(l, kind, tau, X) for l in LABS])
