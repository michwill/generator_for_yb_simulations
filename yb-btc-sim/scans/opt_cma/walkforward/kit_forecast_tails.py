"""forecast_tails.py: how likely the continuations make big fast moves, against how often they happened.

YieldBasis side (2027-01-02): a walk-forward re-attachment on 2023-02-22 scored its settings on continuations in which
an SVB-like V (the real -18.6% fall to 2023-03-10, then +32% from the low within 21 days, with a 29% 3-day rise)
had a probability of ~0.1-0.4% (v19.2). Real windows starting in a similar volatility regime held such moves several
times more often. This script measures that systematically, at many cuts, on the kit's loader (conditioned exactly as
the walk-forward conditions: the last 4 years of real hourly prices, infer_state_from_history, base seed 1).

Events, per path, from the cut (plus --offset-h), each a yes / no:
  rise3_10 / rise3_20   a 3-day rise of at least 10% / 20% within 30 days
  fall3_10 / fall3_20   a 3-day fall of at least 10% / 20% within 30 days
  dd15                  a fall of at least 15% below the start within 21 days
  ru20                  a rise of at least 20% above the start within 21 days
  v                     a fall of at least 10% below the start, then a rise of at least 20% from that low, within 30 days
--calib: cuts every --step days; per event the mean predicted probability over the cuts against the share of cuts at
which the real tape did it (ratio real / predicted: 1 = calibrated), overall and by the cut's prior 30-day realised
volatility (terciles over the cuts) and by year. The cuts overlap (30-day windows every 7 days), so the real shares
are rough; their binomial standard error is shown with the effective count of non-overlapping windows.
--point CUT: one cut with --n paths: each event's probability and the real outcome, and the real move sizes' percentiles.

  uv run --with numpy --with scipy python forecast_tails.py --gen adapters/synont --calib --n 100 --procs 14
  uv run --with numpy --with scipy python forecast_tails.py --gen adapters/synont --point 2023-02-21T10 --offset-h 24 --n 2000
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from continuation_check import load_generator, real_hourly  # noqa: E402

YEAR_H = 365 * 24
DAYS = 30
EVENTS = ("rise3_10", "rise3_20", "fall3_10", "fall3_20", "dd15", "ru20", "v")
LN = np.log
_G: dict = {}


def continuations(gen_dir: str, cut: int, n: int, H: int) -> tuple[np.ndarray, np.ndarray]:
    """n continuations of H hours from the cut (as forecast_bounce.py) and the real path; log prices."""
    if gen_dir not in _G:
        _G[gen_dir] = (load_generator(gen_dir).F4StepOscillatorGenerator(), real_hourly())
    g, (t, p) = _G[gen_dir]
    i = int(np.searchsorted(t, cut))
    hist = p[max(0, i - 4 * YEAR_H):i + 1]
    iso = datetime.fromtimestamp(int(t[i]), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    st = g.infer_state_from_history(hist, history_end_utc=iso)
    c = g.generate_continuations(hist, n_steps=H, n_paths=n, history_end_utc=iso, base_seed=1, initial_state=st,
                                 return_stitched=False)
    return np.log(np.asarray(c["continuation_prices"], dtype=np.float64))[:, :H + 1], np.log(p[i:i + H + 1])


def moves(x: np.ndarray) -> dict:
    """The sizes behind the events for one path x (log prices from the start, hourly, DAYS days)."""
    r3 = x[72:] - x[:-72]
    lo = np.minimum.accumulate(x)
    reb = np.where(lo <= LN(0.9), x - lo, -np.inf)
    x21 = x[:21 * 24 + 1]
    return {"rise3": float(r3.max()), "fall3": float(-r3.min()), "dd21": float(-x21.min()), "ru21": float(x21.max()),
            "vreb": float(reb.max())}


def events(m: dict) -> dict:
    return {"rise3_10": m["rise3"] >= LN(1.10), "rise3_20": m["rise3"] >= LN(1.20),
            "fall3_10": m["fall3"] >= -LN(0.90), "fall3_20": m["fall3"] >= -LN(0.80),
            "dd15": m["dd21"] >= -LN(0.85), "ru20": m["ru21"] >= LN(1.20), "v": m["vreb"] >= LN(1.20)}


def one_cut(a) -> dict:
    gen_dir, cut, n, off = a
    H = off + DAYS * 24
    c, r = continuations(gen_dir, cut, n, H)
    sim = [events(moves(x[off:] - x[off])) for x in c]
    real = r[off:] - r[off]
    if len(real) < DAYS * 24 + 1:
        return {}
    _, (t, p) = _G[gen_dir]
    i = int(np.searchsorted(t, cut))
    vol = float(np.std(np.diff(LN(p[i - 30 * 24:i + 1]))) * np.sqrt(YEAR_H))
    return {"cut": cut, "vol": vol, "pred": {e: float(np.mean([s[e] for s in sim])) for e in EVENTS},
            "real": events(moves(real)), "real_m": moves(real), "sim_m": [moves(x[off:] - x[off]) for x in c]}


def calib(a) -> None:
    t0 = int(datetime.fromisoformat(a.frm).replace(tzinfo=timezone.utc).timestamp())
    t1 = int(datetime.fromisoformat(a.to).replace(tzinfo=timezone.utc).timestamp())
    cuts = list(range(t0, t1, a.step * 86400))
    with Pool(a.procs) as pool:
        R = [x for x in pool.map(one_cut, [(a.gen, c, a.n, 0) for c in cuts], chunksize=1) if x]
    vols = np.array([x["vol"] for x in R])
    q1, q2 = np.percentile(vols, [100 / 3, 200 / 3])
    groups = [("all cuts", np.ones(len(R), bool)), (f"prior 30-day vol < {q1:.0%}", vols < q1),
              (f"{q1:.0%} - {q2:.0%}", (vols >= q1) & (vols < q2)), (f">= {q2:.0%}", vols >= q2)]
    years = sorted({datetime.fromtimestamp(x["cut"], timezone.utc).year for x in R})
    lines = [f"{len(R)} cuts every {a.step} days {a.frm} .. {a.to}, {a.n} continuations each ({a.gen}); "
             f"events over the 30 days after each cut (dd15 / ru20: 21 days)",
             f"{'event':9s} | " + " | ".join(f"{g[0]:>28s}" for g in groups)]
    eff = lambda m: max(1.0, m.sum() * a.step / DAYS)  # noqa: E731  (non-overlapping 30-day windows)
    for e in EVENTS:
        cells = []
        for _, m in groups:
            pr = np.mean([R[k]["pred"][e] for k in np.flatnonzero(m)])
            re = np.mean([R[k]["real"][e] for k in np.flatnonzero(m)])
            se = np.sqrt(max(re * (1 - re), 1e-9) / eff(m))
            cells.append(f"F4 {100 * pr:5.1f}% real {100 * re:5.1f}+-{100 * se:3.1f}% x{re / pr if pr > 0 else np.inf:4.1f}")
        lines.append(f"{e:9s} | " + " | ".join(f"{c:>28s}" for c in cells))
    lines.append("by year (F4 predicted / real share of cuts):")
    for e in EVENTS:
        cells = []
        for y in years:
            m = np.array([datetime.fromtimestamp(x["cut"], timezone.utc).year == y for x in R])
            pr = np.mean([R[k]["pred"][e] for k in np.flatnonzero(m)])
            re = np.mean([R[k]["real"][e] for k in np.flatnonzero(m)])
            cells.append(f"{y} {100 * pr:4.1f}/{100 * re:4.1f}")
        lines.append(f"  {e:9s} " + "  ".join(cells))
    out = "\n".join(lines)
    print(out)
    if a.out:
        Path(a.out).write_text(out + "\n")


def point(a) -> None:
    cut = int(datetime.fromisoformat(a.point).replace(tzinfo=timezone.utc).timestamp())
    R = one_cut((a.gen, cut, a.n, a.offset_h))
    if not R:
        raise SystemExit("not enough real data after the cut")
    sm = R["sim_m"]
    lines = [f"cut {a.point}, measured from {a.offset_h} h later; {a.n} continuations ({a.gen}); prior 30-day vol "
             f"{R['vol']:.0%}"]
    for e in EVENTS:
        lines.append(f"  {e:9s} F4 {100 * R['pred'][e]:5.1f}%   real: {'yes' if R['real'][e] else 'no'}")
    for k, lab in (("rise3", "largest 3-day rise"), ("fall3", "largest 3-day fall"), ("dd21", "fall within 21 days"),
                   ("ru21", "rise within 21 days"), ("vreb", "rise after a 10% fall")):
        v = np.array([m[k] for m in sm])
        rv = R["real_m"][k]
        size = (-np.expm1(-rv) if k in ("fall3", "dd21") else np.expm1(rv)) if np.isfinite(rv) else float("nan")
        lines.append(f"  {lab:22s} real {100 * size:5.1f}% | "
                     f"share of paths at least as large: {100 * np.mean(v >= rv):5.2f}%")
    out = "\n".join(lines)
    print(out)
    if a.out:
        Path(a.out).write_text(out + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", default="adapters/synont")  # v18 and later: the SYNONT generator in $SYNONT_DIR
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--procs", type=int, default=14)
    ap.add_argument("--calib", action="store_true")
    ap.add_argument("--step", type=int, default=7)
    ap.add_argument("--from", dest="frm", default="2018-09-01")
    ap.add_argument("--to", default="2026-11-01")
    ap.add_argument("--point", default="")
    ap.add_argument("--offset-h", type=int, default=0)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    calib(a) if a.calib else point(a)


if __name__ == "__main__":
    main()
