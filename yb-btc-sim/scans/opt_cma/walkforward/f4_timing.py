"""Does F4 get the timing of events right? (user, 2026-12-31: a metric "at least one moment attached 3 months after the
decision" with forced re-scans every 3 months; "the generator might be not perfect with timings, so it might foresee
something later than these 3 months ... if the probability window is actually wider (spreads a little earlier too) it
could be a nice metric already"). Prices alone, as f4_calib.py: at each monthly cut N continuations conditioned exactly
as the walk-forward conditions them, and the real path after the cut.

1. Events by quarter of the window (days 1-91, 92-182, 183-273): F4's expected count in each quarter summed over cuts
   vs the real count. Calibrated timing: one real / F4 ratio in every quarter; a ratio falling with the quarter means
   real events come earlier than F4 puts them (F4 late), rising: F4 early.
     trig1 / trig3  the walk-forward trigger (5%+ off at 3 daily snapshots in a row, from day 7 of a segment; a new
                    segment after each) against a "scale" following the price as an EMA with a 1-day / 3-day half-life
     up15 / dn15    a 15%+ rise from the 14-day low / fall from the 14-day high (episodes at least 14 days apart)
     d5             days with a 5%+ move either way
2. Days to the first event: the real value's percentile among F4's (none: window + 1; ties split). F4 late: bunched
   low (more than 10% of cuts below the 10th percentile, fewer than 10% above the 90th).
3. Attached at least once: a slow "scale" within 5% (or 3%) of the price at one daily snapshot or more in month 3 (days
   61-91) or months 6-9 (days 183-273). Scales: e21, an EMA with a 21-day half-life; st07 / st15, a "sticky" pool-like
   follower that moves toward the price at most 0.7% / 1.5% a day while within 5% of it and creeps at 0.1% / 0.2% a day
   once 5%+ off (as -gj23's Jan 2024 pick held: followed climbs of ~0.5-0.65% a day, lagged 0.8-1.2% a day ones, then
   crept ~0.1% a day until the price came back).
4. Dispersion: per cut F4's 16.7th / 50th / 83.3rd percentiles of the first-event day and where the real value fell
   (below / inside / above that band; calibrated 16.7 / 66.7 / 16.7%), with the bands' median over cuts. Also for the
   sticky scales the first day 5%+ off, and - on paths off within days 1-91 - the days from there to back within 3%
   (not back by day 273: "never", ranked last). F4's probability of NOT being
   attached vs the real outcome over the cuts: expected vs real count, Brier score and its skill over a constant
   forecast (the real base rate: positive means F4 tells the cuts apart), reliability by forecast bin.

  python walkforward/f4_timing.py [--n 200] [--days 273] [--f4 f4_v18_9] [--procs 32] [--from 2019-01] [--to 2026-03]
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
Q = ((1, 91), (92, 182), (183, 273))
EVENTS = ("trig1", "trig3", "up15", "dn15", "d5")
ATTACH = (("m3", 61, 91), ("m69", 183, 273))
NEVER = 999
SLOW = ("e21", "st07", "st15")
STICKY = {"st07": (0.007, 0.001), "st15": (0.015, 0.002)}
BANDS = (0.05, 0.03)


def ema(X: np.ndarray, hl_d: float) -> np.ndarray:
    a = 1.0 - 0.5 ** (1.0 / (24.0 * hl_d))
    S = np.empty_like(X)
    S[:, 0] = X[:, 0]
    for i in range(1, X.shape[1]):
        S[:, i] = S[:, i - 1] + a * (X[:, i] - S[:, i - 1])
    return S


def sticky(X: np.ndarray, c_att: float, c_det: float) -> np.ndarray:
    S = np.empty_like(X)
    S[:, 0] = X[:, 0]
    ca, cd, band = LN(1 + c_att) / 24.0, LN(1 + c_det) / 24.0, LN(1.05)
    for i in range(1, X.shape[1]):
        c = np.where(np.abs(X[:, i - 1] - S[:, i - 1]) < band, ca, cd)
        S[:, i] = S[:, i - 1] + np.clip(X[:, i] - S[:, i - 1], -c, c)
    return S


def trig_days(g: np.ndarray) -> list[int]:
    out, seg, run = [], 0, 0
    for k in range(1, len(g)):
        if k < seg + 7:
            continue
        run = run + 1 if g[k] >= 0.05 else 0
        if run >= 3:
            out.append(k)
            seg, run = k + 1, 0
    return out


def episode_days(hit: np.ndarray, gap: int) -> list[int]:
    out, last = [], -10 ** 9
    for k in np.flatnonzero(hit):
        if k - last >= gap:
            out.append(int(k))
            last = k
    return out


def path_events(d: np.ndarray, gaps: dict) -> dict:
    """d: daily log closes (day 0 = the cut); gaps: {half-life: daily |scale / price - 1|}."""
    n = len(d)
    lo = np.array([d[max(0, t - 14):t + 1].min() for t in range(n)])
    hi = np.array([d[max(0, t - 14):t + 1].max() for t in range(n)])
    ev = {"trig1": trig_days(gaps[1.0]), "trig3": trig_days(gaps[3.0]),
          "up15": episode_days(d - lo >= LN(1.15), 14), "dn15": episode_days(hi - d >= LN(1.15), 14),
          "d5": [int(k) + 1 for k in np.flatnonzero(np.abs(np.diff(d)) >= LN(1.05))]}
    out = {}
    for e, days in ev.items():
        for j, (a, b) in enumerate(Q):
            out[f"{e}_q{j + 1}"] = sum(a <= k <= b for k in days)
        out[f"{e}_first"] = min(days) if days else n
    for k in STICKY:
        g = gaps[k]
        off = next((i for i in range(1, n) if g[i] >= 0.05), n)
        out[f"{k}_off_first"] = off
        if off <= 91:
            back = next((i for i in range(off + 1, n) if g[i] <= 0.03), None)
            out[f"{k}_back_first"] = NEVER if back is None else back - off
        else:
            out[f"{k}_back_first"] = np.nan
    for hl in SLOW:
        for band in BANDS:
            for name, a, b in ATTACH:
                out[f"off_{name}_{hl}_{band * 100:g}"] = float(not np.any(gaps[hl][a:b + 1] <= band))
    return out


def one_cut(args) -> dict:
    cut, n, days, f4 = args[:4]
    hist, st = W.condition(cut, f4)
    H = days * 24
    c = W.generator(f4).generate_continuations(hist, n_steps=H, n_paths=n, history_end_utc=W.iso(cut), base_seed=1,
                                               initial_state=st, return_stitched=False)
    P = np.log(np.asarray(c["continuation_prices"], dtype=np.float64))[:, :H + 1]
    close, e0, _ = W.klines()
    t = np.arange(cut, cut + H * 3600 + 1, 3600)
    real = np.log(np.asarray(close[t - 1 - e0], dtype=np.float64))
    real = real[np.maximum.accumulate(np.where(np.isfinite(real), np.arange(len(real)), 0))]
    X = np.vstack([real, P - P[:, :1] + real[0]])  # row 0: the real path
    sc = {1.0: ema(X, 1.0), 3.0: ema(X, 3.0), "e21": ema(X, 21.0), **{k: sticky(X, *v) for k, v in STICKY.items()}}
    gaps = {k: np.abs(np.expm1(S[:, ::24] - X[:, ::24])) for k, S in sc.items()}
    if len(args) > 4:  # debug: the real path's scales on the 1st and 15th of each month
        for k in range(0, days + 1, 15):
            print(datetime.fromtimestamp(cut + k * 86400, timezone.utc).strftime("%Y-%m-%d"), f"BTC {np.exp(X[0, k * 24]):7.0f}",
                  " ".join(f"{n_} {100 * (np.exp(sc[n_][0, k * 24] - X[0, k * 24]) - 1):+6.1f}%" for n_ in SLOW))
    rows = [path_events(X[i, ::24], {hl: g[i] for hl, g in gaps.items()}) for i in range(len(X))]
    return {"cut": cut, "real": rows[0], "f4": {k: np.array([r[k] for r in rows[1:]]) for k in rows[0]}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--days", type=int, default=273)
    ap.add_argument("--f4", default="f4_v18_9")
    ap.add_argument("--procs", type=int, default=32)
    ap.add_argument("--from", dest="frm", default="2019-01")
    ap.add_argument("--to", default="2026-03")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    y, m = map(int, a.frm.split("-"))
    y1, m1 = map(int, a.to.split("-"))
    cuts = []
    while (y, m) <= (y1, m1):
        cuts.append(int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp()))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    with Pool(a.procs) as pool:
        res = pool.map(one_cut, [(c, a.n, a.days, a.f4) for c in cuts], chunksize=1)
    yrs = np.array([datetime.fromtimestamp(r["cut"], timezone.utc).year for r in res])
    L = [f"F4 {a.f4}: {len(res)} cuts (the 1st of each month {a.frm} - {a.to}), {a.n} continuations each, {a.days}-day "
         "windows", "", "1. events by quarter of the window: F4's expected count vs the real count, summed over cuts "
         "(calibrated timing: one real/F4 ratio in every quarter)",
         f"{'event':6s} | " + " | ".join(f"days {a_}-{b_}: F4 / real / ratio" for a_, b_ in Q)]
    for e in EVENTS:
        cells = []
        for j in range(3):
            k = f"{e}_q{j + 1}"
            f = sum(float(np.mean(r["f4"][k])) for r in res)
            rc = sum(r["real"][k] for r in res)
            cells.append(f"{f:8.1f} / {rc:5d} / {rc / max(f, 1e-9):4.2f}")
        L.append(f"{e:6s} | " + " | ".join(f"{c:>31s}" for c in cells))
    L += ["", "2. days to the first event: the real value's percentile among F4's (calibrated: mean 50%, 10% below the "
          "10th, 10% above the 90th; F4 late: bunched low)",
          f"{'event':6s} {'mean pct':>9s} {'<10th':>6s} {'>90th':>6s} | {'real median':>11s} {'F4 median':>9s} | "
          f"{'P(first in days 1-91): F4 mean / real share':>44s}"]
    for e in EVENTS:
        k = f"{e}_first"
        q = np.array([np.mean(r["f4"][k] < r["real"][k]) + 0.5 * np.mean(r["f4"][k] == r["real"][k]) for r in res])
        p91 = np.mean([np.mean(r["f4"][k] <= 91) for r in res])
        r91 = np.mean([r["real"][k] <= 91 for r in res])
        L.append(f"{e:6s} {q.mean():9.0%} {np.mean(q < .1):6.0%} {np.mean(q > .9):6.0%} | "
                 f"{np.median([r['real'][k] for r in res]):11.0f} {np.median([np.median(r['f4'][k]) for r in res]):9.0f} | "
                 f"{p91:21.0%} / {r91:.0%}")
    L += ["", "3. NOT attached at any daily snapshot in the window (a slow EMA scale within the band of the price): F4's "
          "probability vs the real outcome", f"{'window':8s} {'scale':>6s} {'band':>5s} | {'F4 exp.':>7s} {'real':>5s} "
          f"| {'Brier':>6s} {'skill':>6s} | reliability (F4 bin: cuts, mean F4 p, real share)"]
    for hl in SLOW:
        for band in BANDS:
            for name, a_, b_ in ATTACH:
                k = f"off_{name}_{hl}_{band * 100:g}"
                p = np.array([np.mean(r["f4"][k]) for r in res])
                o = np.array([r["real"][k] for r in res])
                br = np.mean((p - o) ** 2)
                b0 = np.mean((o.mean() - o) ** 2)
                rel = []
                for lo_, hi_ in ((0, .1), (.1, .3), (.3, .6), (.6, 1.01)):
                    s = (p >= lo_) & (p < hi_)
                    if s.any():
                        rel.append(f"{lo_:.0%}-{min(hi_, 1):.0%}: {s.sum():2d}, {p[s].mean():4.0%}, {o[s].mean():4.0%}")
                sk = f"{1 - br / b0:+6.2f}" if b0 > 1e-9 else "   n/a"
                L.append(f"{f'd{a_}-{b_}':8s} {hl:>6s} {band:5.0%} | {p.sum():7.1f} {int(o.sum()):5d} | {br:6.3f} {sk} | "
                         + "; ".join(rel))
    L += ["", "4. dispersion: F4's 16.7th / 50th / 83.3rd percentile (median over cuts) and the real value's position "
          "against each cut's band (calibrated: 17% below / 67% inside / 17% above)",
          f"{'measure':14s} {'cuts':>4s} | {'F4 p16.7':>8s} {'p50':>5s} {'p83.3':>6s} {'width':>6s} | {'real median':>11s} | "
          f"{'below':>5s} {'inside':>6s} {'above':>5s}"]
    fmt = lambda v, cap: "never" if v >= NEVER else (f">{cap - 1}" if v >= cap else f"{v:.0f}")  # noqa: E731
    for e in (*EVENTS, *(f"{k}_off" for k in STICKY), *(f"{k}_back" for k in STICKY)):
        k = f"{e}_first"
        q17, q50, q83, real, pos = [], [], [], [], []
        for r in res:
            f, x = r["f4"][k], r["real"][k]
            f = f[np.isfinite(f)]
            if not np.isfinite(x) or len(f) < 20:
                continue
            a_, m_, b_ = np.percentile(f, [100 / 6, 50, 500 / 6], method="lower")
            q17.append(a_), q50.append(m_), q83.append(b_), real.append(x)
            pos.append(-1 if x < a_ else (1 if x > b_ else 0))
        if not pos:
            continue
        pos = np.array(pos)
        cap = a.days + 1
        L.append(f"{e:14s} {len(pos):4d} | {fmt(np.median(q17), cap):>8s} {fmt(np.median(q50), cap):>5s} "
                 f"{fmt(np.median(q83), cap):>6s} {np.median(np.array(q83) - np.array(q17)):6.0f} | "
                 f"{fmt(np.median(real), cap):>11s} | {np.mean(pos < 0):5.0%} {np.mean(pos == 0):6.0%} {np.mean(pos > 0):5.0%}")
    L += ["", "by year of the cut: F4 expected / real count of trig1 events in days 1-91 and 183-273, and NOT attached "
          "in month 3 and months 6-9 (st07, 5%): F4 mean p / real share"]
    for yv in sorted(set(yrs)):
        rs = [r for r, yy in zip(res, yrs) if yy == yv]
        f1 = sum(float(np.mean(r["f4"]["trig1_q1"])) for r in rs)
        r1 = sum(r["real"]["trig1_q1"] for r in rs)
        f3 = sum(float(np.mean(r["f4"]["trig1_q3"])) for r in rs)
        r3 = sum(r["real"]["trig1_q3"] for r in rs)
        pm = np.mean([np.mean(r["f4"]["off_m3_st07_5"]) for r in rs])
        om = np.mean([r["real"]["off_m3_st07_5"] for r in rs])
        pm9 = np.mean([np.mean(r["f4"]["off_m69_st07_5"]) for r in rs])
        om9 = np.mean([r["real"]["off_m69_st07_5"] for r in rs])
        L.append(f"{yv}  trig1 days 1-91 {f1:5.1f} / {r1:3d}   days 183-273 {f3:5.1f} / {r3:3d}   off in month 3 "
                 f"{pm:4.0%} / {om:4.0%}   off in months 6-9 {pm9:4.0%} / {om9:4.0%}")
    txt = "\n".join(L) + "\n"
    print(txt)
    if a.out:
        Path(a.out).write_text(txt)


if __name__ == "__main__":
    main()
