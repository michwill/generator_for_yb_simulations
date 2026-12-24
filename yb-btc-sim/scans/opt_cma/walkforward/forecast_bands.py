"""Forecast bands for every metric: each pick's per-path outcomes on its 4000 pick paths (the 273-day fit window): the
median and the middle two thirds (16.7th-83.3rd percentile), the real half-year's value and its percentile among them.
(a) every objective on H1 and H2 2026 (F4 v18.9); (b) the -g3 G chain's pick in all 14 half-years (F4 v17), with how
often the real value falls inside the band (two thirds when calibrated)."""
import json
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
MET = [("APY", "yb_apy"), ("gm60", "yb_apy_gm60"), ("2-mo<=0", "yb_apy_gm60_floor_share"), ("wk TRD", "yb_trd_max_7d"),
       ("peak TRD", "yb_trd_max"), ("end TRD", "yb_trd_final"), ("exit", "exit")]
RAW = ("yb_apy", "yb_apy_gm60", "yb_apy_gm60_floor_share", "yb_trd_max_7d", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg", "yb_debt_ratio_max")
def chosen(pick_txt):
    rows = [l for l in pick_txt.read_text().splitlines()[2:] if l.strip()]
    return next(i for i, l in enumerate(rows) if l.startswith("->")), len(rows)
def exit_of(a, years):
    wiped = (a["yb_trd_max"] >= 1) | (a["yb_debt_ratio_max"] >= 0.56) | (a["yb_apy"] >= 10)
    net = np.expm1(np.log1p(np.maximum(a["yb_apy"], -0.999999)) - 0.2 * np.nan_to_num(a["yb_pressure_frac_avg"]))
    te = np.clip(np.nan_to_num(a["yb_trd_final"]), 0, 1)
    return np.where(wiped, -1.0, np.expm1(np.log1p(np.maximum(net, -0.999999)) + np.log(np.maximum(1 - te, 1e-9)) / years))
def paths(d, j):
    out = {k: [] for k in RAW}
    for f in sorted((d / "eval").glob("[0-9]*.npz")):
        z = np.load(f)
        for k in RAW:
            out[k].append(float(np.ravel(z[k])[j]) if k in z.files else np.nan)
    a = {k: np.array(v) for k, v in out.items()}
    a["exit"] = exit_of(a, 273 / 365)
    return a
def real(f, j, days):
    z = np.load(f); a = {k: np.array([float(np.ravel(z[k])[j])]) if k in z.files else np.array([np.nan]) for k in RAW}
    a["exit"] = exit_of(a, days / 365)
    return {k: float(v[0]) for k, v in a.items()}
def bands(a, r):
    out = {}
    for n, k in MET:
        x = a[k][np.isfinite(a[k])]; lo, md, hi = np.percentile(x, [16.7, 50, 83.3])
        out[n] = (md, lo, hi, r[k], 100 * np.mean(x < r[k]) + 50 * np.mean(x == r[k]))
    return out
def show(name, b):
    print(f"{name:16s} " + "  ".join(f"{n} {m:.1%} [{lo:.1%},{hi:.1%}] {rv:.1%}({pc:.0f})" for n, (m, lo, hi, rv, pc) in b.items()))
cover = {n: [0, 0, 0] for n, _ in MET}  # below, inside, above
def tally(b):
    for n, (m, lo, hi, rv, pc) in b.items():
        cover[n][0 if rv < lo else 2 if rv > hi else 1] += 1
print("(a) every objective, 2026 (v18.9): metric median [17th, 83rd] real(percentile)")
for lab, tag, days, objs in (("2026-01", "-g3v189h1", 181, [("K (worst 35%)", "h1k", "gmexit"), ("A", "h1a", "gcap"), ("D", "h1d", "gmean"), ("G70", "h1o", "g70"), ("K all paths", "h1n", "kall"), ("M", "h1m", "mixend")]),
                             ("2026-07", "-g3v189", 176, [("K (worst 35%)", "g9k", "gmexit"), ("A", "g9a", "gcap"), ("D", "g9d", "gmean"), ("G70", "g9o", "g70"), ("K all paths", "g9n", "kall"), ("M", "g9m", "mixend")])):
    W = R / f"walkforward{tag}"; print(f"== {lab}")
    fit = R / f"wf{tag}-fit-{lab}"; j, _ = chosen(fit / "pick.txt")
    show("G", bands(paths(fit / "pick", j), real(W / f"wf-real-{lab}/eval/0000.npz", 0, days)))
    for n, p, o in objs:
        d = W / f"yield-exp-{p}" / f"{o}-{lab}"; j, nrows = chosen(d / "pick.txt")
        show(n, bands(paths(d, j), real(d / "real/eval/0000.npz", 0, days)))
    show("live", bands(paths(d, nrows - 1), real(d / "real/eval/0000.npz", 2, days)))
print("\n(b) the -g3 G chain's pick, every half-year (v17 paths): metric median [17th, 83rd] real(percentile)")
W = R / "walkforward-g3"
for f in sorted(W.glob("wf-real-*/eval/0000.npz")):
    lab = f.parts[-3][8:]; fit = R / f"wf-g3-fit-{lab}"
    if not (fit / "pick.txt").exists():
        continue
    j, _ = chosen(fit / "pick.txt")
    days = 157.8 if lab == "2026-07" else 181.5
    b = bands(paths(fit / "pick", j), real(f, 0, days)); show(lab, b); tally(b)
print("\nthe real value below / inside / above the middle two thirds, over the 14 half-years (calibrated: about 2.3 / 9.3 / 2.3):")
for n, c in cover.items():
    print(f"   {n:9s} {c[0]:2d} / {c[1]:2d} / {c[2]:2d}")
