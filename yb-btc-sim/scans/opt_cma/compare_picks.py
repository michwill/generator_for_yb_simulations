"""Picks side by side at their exact fees, from each run's validate-chain outputs (no simulation):

    SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/compare_picks.py \
        --runs mingeo-ms-y2026-v14-f20w-s1,mingeo-ms-y2026-v14-f20w-s2 [--out results/<name>.txt]

For each run's pick (and live, at 30 bp, from the first run's files):
  F4 held-out (driver-static-paths.npz, the pick's own fee in the sweep): geo = sqrt(best-50% mean x best-90% mean) of
    the worst-week TRD, the best-90% and worst-25% means, full loss (highest TRD >= 100%), the score (median gm60 less
    the peg expense), the mean APY, the mean APY less the peg expense (from the mean APY and mean pressure share);
    December-like paths (a 72 h fall of 8+ hourly standard deviations of the path's own year): their median peak TRD
    and the share peaking above 30%.
  Generator A held-out (driver-static-gena*): the same, without the December-like split.
  Real tapes (pps-trace/pps-<run>-chosen-y2026-real{,-pyth}.npz and driver-static-real{,-pyth}*): APY from the
    pricePerShare, max and end TRD, days above 2% TRD, peg expense; and the max TRD at the sweep fees either side of the
    pick's fee, at least 10% away (the knife edge: how much the December result depends on the exact fee).
"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
sys.path[:0] = [str(HERE.parent / "lib"), str(HERE.parent.parent / "synth")]
RATE = 0.2  # incentives a year on the uncovered debt (space.gm60_adj)


def speed(job: tuple[int, float]) -> float:
    """The path's worst 72 h fall in units of its own hourly standard deviation x sqrt(72) (the scan's own path)."""
    import gridscan as G
    seed, p0 = job
    lp, _ = G.f4_window_path(int(seed), p0)
    sh = np.std(np.diff(lp))
    return float(-np.min(lp[72:] - lp[:-72]) / (sh * np.sqrt(72)))


def speeds(ids: np.ndarray) -> np.ndarray:
    tag = f"{os.environ.get('SCAN_F4', 'cascade')}-{os.environ.get('SCAN_WINDOW', '2026')}-{ids[0]}-{ids[-1]}-{len(ids)}"
    cache = RES / "december-like" / f"speed-{tag}.npz"
    if cache.exists():
        z = np.load(cache)
        if np.array_equal(z["ids"], ids):
            return z["speed"]
    import gridscan as G
    p0 = G.real_price(G.T0)
    with ProcessPoolExecutor(min(32, os.cpu_count() or 4)) as ex:
        sp = np.array(list(ex.map(speed, [(int(i), p0) for i in ids], chunksize=8)))
    cache.parent.mkdir(exist_ok=True)
    np.savez_compressed(cache, ids=ids, speed=sp)
    return sp


def col(run: str, sfx: str, live: bool):
    """(paths npz, summary npz, the fee column, the candidate column) for the pick or live."""
    P = np.load(RES / run / f"driver-static{sfx}-paths.npz")
    z = np.load(RES / run / f"driver-static{sfx}.npz", allow_pickle=True)
    f = P["fees"]
    c = P["trd7"].shape[1] - 1 if live else 0
    j = int(np.argmin(abs(f - (0.003 if live else z["own_fee"][0]))))
    return P, z, j, c


def paths_stats(run: str, sfx: str, live: bool, dec: np.ndarray | None) -> dict:
    P, z, j, c = col(run, sfx, live)
    w = np.sort(P["trd7"][:, c, j])
    n = len(w)
    mx = P["trd_max"][:, c, j]
    if live:
        apy, pr, sc = float(z["live_apy"]), float(z["live_pressure"]), float(z["live_gm60_adj_med"])
    else:
        apy, pr, sc = float(z["cell_apy"][0, j]), float(z["cell_pressure"][0, j]), float(z["cell_gm60_adj_med"][0, j])
    out = {"fee": float(P["fees"][j]), "geo": np.sqrt(w[:n // 2].mean() * w[:int(.9 * n)].mean()),
           "b90": w[:int(.9 * n)].mean(), "w25": w[int(.75 * n):].mean(), "loss": float(np.mean(mx >= 1)),
           "worst": w[n - int(round(WORST / 100 * n)):].mean() if WORST else np.nan,
           "score": sc, "apy": apy, "net": float(np.expm1(np.log1p(apy) - RATE * pr))}
    if dec is not None:
        m = dec[np.searchsorted(dec_ids, P["ids"])]
        out.update(dec_med=float(np.median(mx[m])), dec_30=float(np.mean(mx[m] >= 0.3)))
    return out


dec_ids = np.array([])
WORST = 0.0


def real_stats(run: str, sfx: str, live: bool) -> dict:
    tr = np.load(RES / "pps-trace" / f"pps-{run}-chosen-y2026-{sfx}.npz", allow_pickle=True)
    k = 1 if live else 0
    t, pps, red = tr[f"c{k}_t"], tr[f"c{k}_pps"], tr[f"c{k}_redeem"]
    trd = 1 - red / pps
    apy = (pps[-1] / pps[0]) ** (365 * 86400 / (t[-1] - t[0])) - 1
    P, z, j, c = col(run, f"-{sfx}", live)
    pr = float(z["live_pressure"]) if live else float(z["cell_pressure"][0, j])
    out = {"apy": apy, "max": trd.max(), "end": trd[-1], "d2": np.sum(trd > .02) / 24,
           "peg": apy - float(np.expm1(np.log1p(apy) - RATE * pr))}
    if not live:  # the max TRD at the sweep fees either side of the pick's own fee (not the own fee itself)
        f, mx = P["fees"], P["trd_max"][0, c, :]
        own = f[j]
        lo = [i for i in range(len(f)) if f[i] < own / 1.1]
        hi = [i for i in range(len(f)) if f[i] > own * 1.1]
        out["edge"] = (mx[lo[-1]] if lo else np.nan, mx[j], mx[hi[0]] if hi else np.nan)
    return out


def main() -> None:
    global dec_ids, WORST
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", required=True)
    ap.add_argument("--labels", default="", help="short labels, comma-separated (default: the run names)")
    ap.add_argument("--out", default="")
    ap.add_argument("--worst", type=float, default=0.0, help="also the worst-x%% mean of the worst week (F4 and Gen A)")
    ap.add_argument("--json", default="", help="also write every row's numbers here (for plots)")
    a = ap.parse_args()
    runs = a.runs.split(",")
    WORST = a.worst
    labels = a.labels.split(",") if a.labels else runs
    ids = np.load(RES / runs[0] / "driver-static-paths.npz")["ids"]
    sp = speeds(ids)
    dec_ids = ids
    dec = sp >= 8
    rows = [(lab, run, False) for lab, run in zip(labels, runs)] + [("live (30 bp)", runs[0], True)]
    lines = [f"Picks at their exact fees. F4: held-out paths {ids[0]}-{ids[-1]} ({dec.sum()} December-like: a 72 h fall "
             f"of 8+ standard deviations); Generator A: its held-out paths; real tapes 2026-01-01 to 2026-12-05.", ""]
    wl = f"w{a.worst:g}" if a.worst else ""
    h1 = (f"{'pick':22s} {'fee':>6s} | {'F4: geo':>7s} {'b90':>5s} {'w25':>5s} " + (f"{wl:>5s} " if wl else "")
          + f"{'loss':>5s} {'score':>5s} {'APY':>5s} "
          f"{'net':>5s} {'Dec med':>7s} {'>30%':>5s} | {'GenA geo':>8s} {'w25':>5s} " + (f"{wl:>5s} " if wl else "")
          + f"{'loss':>5s} {'APY':>5s} {'net':>5s}")
    lines += [h1, "-" * len(h1)]
    data = []
    for lab, run, live in rows:
        F = paths_stats(run, "", live, dec)
        A = paths_stats(run, "-gena", live, None)
        data.append({"label": lab, "run": run, "live": live, "f4": F, "gena": A})
        wf = f"{F['worst'] * 100:5.1f} " if wl else ""
        wa = f"{A['worst'] * 100:5.1f} " if wl else ""
        lines.append(f"{lab:22s} {F['fee'] * 1e4:6.1f} | {F['geo'] * 100:7.2f} {F['b90'] * 100:5.2f} {F['w25'] * 100:5.1f} {wf}"
                     f"{F['loss'] * 100:4.1f}% {F['score'] * 100:5.2f} {F['apy'] * 100:5.2f} {F['net'] * 100:5.2f} "
                     f"{F['dec_med'] * 100:6.1f}% {F['dec_30'] * 100:4.0f}% | {A['geo'] * 100:8.2f} {A['w25'] * 100:5.1f} {wa}"
                     f"{A['loss'] * 100:4.1f}% {A['apy'] * 100:5.2f} {A['net'] * 100:5.2f}")
    lines += ["", "real tapes: APY (pricePerShare), max / end TRD, days above 2% TRD, peg expense a year; edge: the max TRD "
                  "at the sweep fee below, at the own fee, at the sweep fee above"]
    h2 = (f"{'pick':22s} | {'Pyth APY':>8s} {'max':>5s} {'end':>5s} {'d>2%':>4s} {'peg':>5s} {'edge':>14s} | "
          f"{'Binance APY':>11s} {'max':>5s} {'end':>5s} {'d>2%':>4s} {'peg':>5s} {'edge':>14s}")
    lines += [h2, "-" * len(h2)]
    for k, (lab, run, live) in enumerate(rows):
        parts = []
        for sfx in ("real-pyth", "real"):
            R = real_stats(run, sfx, live)
            data[k][sfx] = R
            e = " / ".join(f"{v * 100:.0f}" for v in R["edge"]) if "edge" in R else ""
            parts.append(f"{R['apy'] * 100:{8 if sfx == 'real-pyth' else 11}.2f} {R['max'] * 100:5.1f} {R['end'] * 100:5.1f} "
                         f"{R['d2']:4.0f} {R['peg'] * 100:5.2f} {e:>14s}")
        lines.append(f"{lab:22s} | {parts[0]} | {parts[1]}")
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).write_text(text + "\n")
    if a.json:
        import json
        conv = lambda v: [float(x) for x in v] if isinstance(v, tuple) else (float(v) if isinstance(v, (float, np.floating)) else v)  # noqa: E731
        Path(a.json).write_text(json.dumps([{k: ({kk: conv(vv) for kk, vv in v.items()} if isinstance(v, dict) else v)
                                             for k, v in d.items()} for d in data], indent=1))


if __name__ == "__main__":
    main()
