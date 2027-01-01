"""Are F4's probabilities of big rallies right? (user, 2027-01-01: "are probabilities of such rallies in the recent F4
version correct now or no?"). At each monthly cut, N continuations conditioned as the walk-forward conditions them and
the real path; the event "the largest rise from a running low reaches x" (daily closes, over the next `days`) for
several x: F4's probability (the share of its paths) against the real outcome - summed over cuts (expected vs real
count), Brier skill against a constant at the real base rate, reliability by forecast bin, and the probabilities F4
gave at each cut where the event happened.

  python walkforward/f4_rally.py [--f4 f4_v19_2] [--days 273] [--n 200] [--procs 32] [--out ...]  (from scans/opt_cma, SCAN_KLINES set)"""
import argparse
import sys
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import wf_paths as W  # noqa: E402

LN = np.log


def runup(d: np.ndarray) -> float:
    return float(np.max(d - np.minimum.accumulate(d)))


def one_cut(args):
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
    return cut, runup(real[::24]), np.array([runup(p[::24]) for p in P])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--f4", default="f4_v19_2")
    ap.add_argument("--days", type=int, default=273)
    ap.add_argument("--n", type=int, default=200)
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
    xs = (1.5, 2.0, 2.5, 3.0) if a.days > 120 else (1.2, 1.3, 1.5, 1.7)
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m")  # noqa: E731
    L = [f"F4 {a.f4}: {len(res)} monthly cuts {a.frm} - {a.to}, {a.n} continuations, {a.days} days: the largest rise from "
         f"a running low (daily closes) reaching x", "",
         f"{'x':>6s} | {'F4 expected':>11s} {'real':>5s} {'real/F4':>7s} | {'Brier':>6s} {'skill':>6s} | reliability (F4 bin: cuts, mean p, real share)"]
    for x in xs:
        p = np.array([float(np.mean(f >= LN(x))) for _, _, f in res])
        o = np.array([float(r >= LN(x)) for _, r, _ in res])
        br, b0 = np.mean((p - o) ** 2), np.mean((o.mean() - o) ** 2)
        rel = []
        for lo, hi in ((0, .1), (.1, .25), (.25, .5), (.5, .75), (.75, 1.01)):
            s = (p >= lo) & (p < hi)
            if s.any():
                rel.append(f"{lo:.0%}-{min(hi, 1):.0%}: {s.sum()}, {p[s].mean():.0%}, {o[s].mean():.0%}")
        sk = f"{1 - br / b0:+6.2f}" if b0 > 1e-9 else "   n/a"
        L.append(f"{100 * (x - 1):+5.0f}% | {p.sum():11.1f} {int(o.sum()):5d} {o.sum() / max(p.sum(), 1e-9):7.2f} | {br:6.3f} {sk} | "
                 + "; ".join(rel))
    L += ["", "per cut: the real largest rise, and F4's probability of at least that much / of each x"]
    for cut, r, f in res:
        L.append(f"  {day(cut)} real {100 * np.expm1(r):+5.0f}%  P(F4 >= real) {np.mean(f >= r):4.0%}  | "
                 + "  ".join(f"P(>={100 * (x - 1):.0f}%) {np.mean(f >= LN(x)):4.0%}" for x in xs))
    txt = "\n".join(L) + "\n"
    print(txt)
    if a.out:
        Path(a.out).write_text(txt)


if __name__ == "__main__":
    main()
