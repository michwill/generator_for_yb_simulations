"""Which price properties does F4 under-predict? (user, 2026-12-30: "for the F4 gen itself - which price properties are
not well predicted / having too low probability? Without involving the simulator"). A calibration test on prices
alone: at each cut (the first of every month), N history-conditioned continuations over the next H days exactly as the
walk-forward draws them (wf_paths.continuation's conditioning), and the real path after the cut; for each property,
where the real value falls among the continuations. Calibrated: real percentiles uniform (mean 50%, 10% above the 90th,
10% below the 10th); bunched high: F4 under-predicts the property. For counts also the forecast's expected count vs the
real count over all cuts.

Properties (daily closes from the hourly path, log returns):
  vol            realised volatility (hourly returns, annualised)
  kurt           kurtosis of daily returns (fat tails)
  ret            the return over the window
  up1/dn1        the largest 1-day rise / fall;  up3/dn3, up14/dn14, up30/dn30 likewise
  runup / dd     the largest rise from a running low / fall from a running high
  vr7            variance ratio of 7-day vs 1-day returns (trend persistence: > 1 trending, < 1 mean-reverting)
  n1d5           1-day moves of 5%+ (either way)
  n3d10u/n3d10d  episodes of a 3-day rise / fall of 10%+ (at least 3 days apart)
  trig1/trig3    detachment proxy: the walk-forward's trigger (5%+ off at 3 daily snapshots in a row, from day 7 of a
                 segment; a new segment after each trigger) against a "scale" that follows the price as an EMA with a
                 1-day / 3-day half-life - how often a move outruns a following pool
  first1         days to the first trigger1 (window length + 1 if none)

  python walkforward/f4_calib.py [--n 200] [--days 273] [--f4 f4_v18_9] [--procs 32] [--from 2019-01] [--to 2026-03]
(run from scans/opt_cma with SCAN_KLINES set)"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import wf_paths as W  # noqa: E402

LN = np.log
COUNTS = ("n1d5", "n3d10u", "n3d10d", "trig1", "trig3")


def episodes(r: np.ndarray, thr: float, gap: int = 3) -> int:
    n, last = 0, -10 ** 9
    for i in np.flatnonzero(r >= thr):
        if i - last >= gap:
            n, last = n + 1, i
    return n


def triggers(x: np.ndarray, half_life_d: float) -> tuple[int, int]:
    """(triggers, the first trigger's day) of the 5% x 3 rule against an EMA of the hourly log price."""
    a = 1.0 - 0.5 ** (1.0 / (24.0 * half_life_d))
    s = np.empty_like(x)
    s[0] = x[0]
    for i in range(1, len(x)):
        s[i] = s[i - 1] + a * (x[i] - s[i - 1])
    g = np.abs(np.expm1(s[::24] - x[::24]))
    n, first, seg, run = 0, len(g) + 1, 0, 0
    for k in range(1, len(g)):
        if k < seg + 7:
            continue
        run = run + 1 if g[k] >= 0.05 else 0
        if run >= 3:
            n += 1
            first = min(first, k)
            seg, run = k + 1, 0
    return n, first


def props(x: np.ndarray) -> dict:
    d = x[::24]
    r = lambda k: d[k:] - d[:-k]  # noqa: E731
    r1 = r(1)
    out = {"vol": float(np.std(np.diff(x)) * np.sqrt(24 * 365)), "ret": float(d[-1] - d[0])}
    z = (r1 - r1.mean()) / (r1.std() + 1e-12)
    out["kurt"] = float(np.mean(z ** 4) - 3)
    for k in (1, 3, 14, 30):
        rk = r(k)
        out[f"up{k}"], out[f"dn{k}"] = float(rk.max()), float(-rk.min())
    out["runup"] = float(np.max(d - np.minimum.accumulate(d)))
    out["dd"] = float(np.max(np.maximum.accumulate(d) - d))
    r7 = r(7)
    out["vr7"] = float(r7.var() / (7 * r1.var() + 1e-12))
    out["n1d5"] = int(np.sum(np.abs(r1) >= LN(1.05)))
    out["n3d10u"] = episodes(r(3), LN(1.10))
    out["n3d10d"] = episodes(-r(3), LN(1.10))
    out["trig1"], out["first1"] = triggers(x, 1.0)
    out["trig3"], _ = triggers(x, 3.0)
    return out


def one_cut(args) -> dict:
    cut, n, days, f4 = args
    hist, st = W.condition(cut, f4)
    H = days * 24
    c = W.generator(f4).generate_continuations(hist, n_steps=H, n_paths=n, history_end_utc=W.iso(cut), base_seed=1,
                                               initial_state=st, return_stitched=False)
    P = np.log(np.asarray(c["continuation_prices"], dtype=np.float64))[:, :H + 1]
    close, e0, _ = W.klines()
    t = np.arange(cut, cut + H * 3600 + 1, 3600)
    real = np.log(np.asarray(close[t - 1 - e0], dtype=np.float64))
    real = real[np.maximum.accumulate(np.where(np.isfinite(real), np.arange(len(real)), 0))]
    rp = props(real)
    fp = [props(P[i] - P[i, 0] + real[0]) for i in range(len(P))]
    return {"cut": cut, "real": rp, "f4": {k: np.array([f[k] for f in fp]) for k in rp}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--days", type=int, default=273)
    ap.add_argument("--f4", default="f4_v18_9")
    ap.add_argument("--procs", type=int, default=32)
    ap.add_argument("--from", dest="frm", default="2019-01")
    ap.add_argument("--to", default="2026-03")
    ap.add_argument("--out", default="")
    ap.add_argument("--cuts", default="", help="explicit cut dates YYYY-MM-DD,... (instead of the monthly ones)")
    a = ap.parse_args()
    y0, m0 = map(int, a.frm.split("-"))
    y1, m1 = map(int, a.to.split("-"))
    cuts = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        cuts.append(int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp()))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if a.cuts:
        cuts = [int(datetime.fromisoformat(x).replace(tzinfo=timezone.utc).timestamp()) for x in a.cuts.split(",")]
    with Pool(a.procs) as pool:
        res = pool.map(one_cut, [(c, a.n, a.days, a.f4) for c in cuts], chunksize=1)
    keys = list(res[0]["real"])
    pit = {k: np.array([np.mean(r["f4"][k] < r["real"][k]) + 0.5 * np.mean(r["f4"][k] == r["real"][k]) for r in res])
           for k in keys}
    L = [f"F4 {a.f4}: {len(cuts)} cuts ({'given dates' if a.cuts else f'the 1st of each month {a.frm} - {a.to}'}), {a.n} continuations each, "
         f"{a.days}-day windows; the real value's percentile among them (calibrated: mean 50%, 10% / 10% outside 10-90)",
         "", f"{'property':8s} {'mean pct':>9s} {'>90th':>6s} {'<10th':>6s} | {'real median':>12s} {'F4 median':>10s}"
         f" | {'F4 exp. count':>13s} {'real count':>10s} {'real/F4':>8s}"]
    for k in keys:
        q = pit[k]
        rmed = np.median([r["real"][k] for r in res])
        fmed = np.median([np.median(r["f4"][k]) for r in res])
        line = f"{k:8s} {q.mean():9.0%} {np.mean(q > .9):6.0%} {np.mean(q < .1):6.0%} | {rmed:12.3f} {fmed:10.3f}"
        if k in COUNTS:
            e = sum(float(np.mean(r["f4"][k])) for r in res)
            rc = sum(r["real"][k] for r in res)
            line += f" | {e:13.1f} {rc:10d} {rc / max(e, 1e-9):8.2f}"
        L.append(line)
    L += ["", "by year of the cut (mean percentile):", f"{'year':6s} " + " ".join(f"{k:>7s}" for k in keys)]
    yrs = np.array([datetime.fromtimestamp(r["cut"], timezone.utc).year for r in res])
    for yv in sorted(set(yrs)):
        L.append(f"{yv:<6d} " + " ".join(f"{pit[k][yrs == yv].mean():7.0%}" for k in keys))
    L += ["", "per cut (percentile of: up3 dn3 up14 runup trig1 n3d10u n1d5 vol):"]
    for r, i in zip(res, range(len(res))):
        L.append(f"{datetime.fromtimestamp(r['cut'], timezone.utc):%Y-%m-%d} " + " ".join(
            f"{pit[k][i]:5.0%}" for k in ("up3", "dn3", "up14", "runup", "trig1", "n3d10u", "n1d5", "vol")))
    txt = "\n".join(L) + "\n"
    print(txt)
    if a.out:
        Path(a.out).write_text(txt)


if __name__ == "__main__":
    main()
