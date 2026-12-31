"""Does F4 see bounces after sharp moves? (user, 2026-12-31: a catch-up re-decided 5 days into a sharp move kept chasing
on F4 - "if it doesn't see bounces - would be nice to add for the Generator agent report"). Prices alone, as
f4_calib.py: at each sharp move of the real tape, N continuations conditioned exactly as the walk-forward conditions
them, and the real path after it.

Cuts: every day (00:00 UTC) whose 14-day move reaches 15% (a rally: the close 15%+ above its 14-day low; a fall: 15%+
below its 14-day high), the first of each episode (the next one at least 30 days later), from --from to --to.
The move's start level ("pre"): the 14-day low before a rally, the 14-day high before a fall - roughly where a pool's
scale lags behind. After the cut (daily closes, 90 days):
  back30 / back90   the price back within 5% of pre within 30 / 90 days (a lagging scale re-attached by the price)
  half90            half the move or more given back within 90 days
  giveback          the largest share of the move given back within 90 days (can exceed 1)
  follow30          the largest further move the same way within 30 days
For the shares and moves the real value's percentile among the continuations (calibrated: mean 50%, 10% / 10% outside
10-90); for the yes / no ones F4's probability against the real outcome (expected vs real count, Brier skill against a
constant forecast at the real base rate).

  python walkforward/f4_bounce.py [--n 200] [--f4 f4_v18_9] [--procs 32] [--from 2019-01-01] [--to 2026-09-01]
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
H_D = 90


def daily_real(t0: int, t1: int) -> tuple[np.ndarray, np.ndarray]:
    close, e0, _ = W.klines()
    t = np.arange(t0, t1, 86400)
    x = np.log(np.asarray(close[t - 1 - e0], dtype=np.float64))
    x = x[np.maximum.accumulate(np.where(np.isfinite(x), np.arange(len(x)), 0))]
    return t, x


def cuts(frm: int, to: int) -> list[tuple[int, int, float, float]]:
    """(cut, sign, the move's start level (log), the 14-day move) per sharp-move episode."""
    t, x = daily_real(frm - 30 * 86400, to)
    out, last = [], {1: -10 ** 12, -1: -10 ** 12}
    for i in range(14, len(t)):
        if t[i] < frm:
            continue
        lo, hi = x[i - 14:i + 1].min(), x[i - 14:i + 1].max()
        for sg, mv, pre in ((1, x[i] - lo, lo), (-1, hi - x[i], hi)):
            if mv >= LN(1.15) and t[i] - last[sg] >= 30 * 86400:
                out.append((int(t[i]), sg, float(pre), float(mv)))
                last[sg] = int(t[i])
            elif mv >= LN(1.15):
                last[sg] = int(t[i])  # the same episode goes on: the 30 days count from its last day
    return out


def measures(d: np.ndarray, sg: int, pre: float) -> dict:
    """d: daily log closes, d[0] at the cut."""
    p0, mv = d[0], abs(d[0] - pre)
    out = {}
    for h in (30, 90):
        w = d[1:h + 1]
        out[f"back{h}"] = float((w.min() <= pre + LN(1.05)) if sg > 0 else (w.max() >= pre - LN(1.05)))
    w = d[1:H_D + 1]
    gb = (np.expm1(p0) - np.expm1(w.min())) if sg > 0 else (np.expm1(w.max()) - np.expm1(p0))
    out["giveback"] = float(gb / abs(np.expm1(p0) - np.expm1(pre)))
    out["half90"] = float(out["giveback"] >= 0.5)
    w = d[1:31]
    out["follow30"] = float((w.max() - p0) if sg > 0 else (p0 - w.min()))
    return out


def one_cut(args) -> dict:
    (cut, sg, pre, mv), n, f4 = args
    hist, st = W.condition(cut, f4)
    H = H_D * 24
    c = W.generator(f4).generate_continuations(hist, n_steps=H, n_paths=n, history_end_utc=W.iso(cut), base_seed=1,
                                               initial_state=st, return_stitched=False)
    P = np.log(np.asarray(c["continuation_prices"], dtype=np.float64))[:, :H + 1]
    _, real = daily_real(cut, cut + (H_D + 1) * 86400)
    rp = measures(real, sg, pre)
    fp = [measures(P[j, ::24] - P[j, 0] + real[0], sg, pre) for j in range(len(P))]
    return {"cut": cut, "sign": sg, "move": mv, "real": rp, "f4": {k: np.array([f[k] for f in fp]) for k in rp}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--f4", default="f4_v18_9")
    ap.add_argument("--procs", type=int, default=32)
    ap.add_argument("--from", dest="frm", default="2019-01-01")
    ap.add_argument("--to", default="2026-09-01")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    ts = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())  # noqa: E731
    cs = cuts(ts(a.frm), ts(a.to))
    with Pool(a.procs) as pool:
        res = pool.map(one_cut, [(c, a.n, a.f4) for c in cs], chunksize=1)
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
    L = [f"F4 {a.f4}: {len(res)} sharp-move cuts {a.frm} - {a.to} (a 15%+ move within 14 days, the first day of each "
         f"episode, the next at least 30 days later), {a.n} continuations each, {H_D} days after"]
    for sg, name in ((1, "after rallies"), (-1, "after falls")):
        rs = [r for r in res if r["sign"] == sg]
        if not rs:
            continue
        L += ["", f"{name} ({len(rs)} cuts)",
              f"  {'measure':10s} {'mean pct':>8s} {'<10th':>6s} {'>90th':>6s} | {'real median':>11s} {'F4 median':>9s}"]
        for k in ("giveback", "follow30"):
            q = np.array([np.mean(r["f4"][k] < r["real"][k]) + 0.5 * np.mean(r["f4"][k] == r["real"][k]) for r in rs])
            L.append(f"  {k:10s} {q.mean():8.0%} {np.mean(q < .1):6.0%} {np.mean(q > .9):6.0%} | "
                     f"{np.median([r['real'][k] for r in rs]):11.2f} {np.median([np.median(r['f4'][k]) for r in rs]):9.2f}")
        L.append(f"  {'yes / no':10s} {'F4 expected':>11s} {'real':>5s} {'real/F4':>7s} {'Brier':>6s} {'skill':>6s}")
        for k in ("back30", "back90", "half90"):
            p = np.array([np.mean(r["f4"][k]) for r in rs])
            o = np.array([r["real"][k] for r in rs])
            br, b0 = np.mean((p - o) ** 2), np.mean((o.mean() - o) ** 2)
            sk = f"{1 - br / b0:+6.2f}" if b0 > 1e-9 else "   n/a"
            L.append(f"  {k:10s} {p.sum():11.1f} {int(o.sum()):5d} {o.sum() / max(p.sum(), 1e-9):7.2f} {br:6.3f} {sk}")
    L += ["", "per cut: date, move (14 days), real back within 5% of the start level in 90 days (F4's probability), real "
          "give-back in 90 days (F4's [16.7 / 50 / 83.3%])"]
    for r in res:
        gb = np.percentile(r["f4"]["giveback"], [100 / 6, 50, 500 / 6])
        L.append(f"  {day(r['cut'])} {'rally' if r['sign'] > 0 else 'fall ':5s} {100 * np.expm1(r['move']):+5.0f}%  back90 "
                 f"{'yes' if r['real']['back90'] else 'no ':3s} (F4 {np.mean(r['f4']['back90']):4.0%})  give-back "
                 f"{r['real']['giveback']:5.2f} (F4 {gb[0]:.2f} / {gb[1]:.2f} / {gb[2]:.2f})")
    txt = "\n".join(L) + "\n"
    print(txt)
    if a.out:
        Path(a.out).write_text(txt)


if __name__ == "__main__":
    main()
