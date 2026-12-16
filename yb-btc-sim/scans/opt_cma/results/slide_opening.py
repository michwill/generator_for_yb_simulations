"""When did TRD start opening, for the slides that froze? (user question, 2026-12-16)

From slide_onset.py's traces (131 December-like held-out F4 paths; g38c11, g18c14, live). For each frozen slide (downside
peak TRD >= 30%): the last time before the peak that TRD was under x (1%, 2%, 5%): when the final detachment began,
in days before the worst 72 h fall's start, and how far the price had fallen from the slide's high by then. For the
held slides: whether TRD had opened as far before the fall, to see if an early opening warns. The real Pyth tape
(slide-onset/real) for reference.

    cd yb-btc-sim && SCAN_WINDOW=y2026 uv run python scans/opt_cma/results/slide_opening.py
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth")]
RUNS = {"g38c11": "minmix-ms-y2026-v14-f20w-s0", "g18c14": "minmix-ms-y2026-v14-f20w-s1"}
XS = (0.01, 0.02, 0.05)


def series(z, k):
    t, p, s = z[f"c{k}_t"], z[f"c{k}_price"], z[f"c{k}_scale"]
    return ((t - t[0]) // 3600).astype(int), p, s, 1 - z[f"c{k}_redeem"] / z[f"c{k}_pps"]


def opening(h, p, s, trd, t_fall):
    i_f = np.searchsorted(h, t_fall)
    i_lo = np.searchsorted(h, t_fall - 24 * 60)
    on = i_lo + int(np.argmax(p[i_lo:i_f + 1]))
    end = min(int(np.searchsorted(h, t_fall + 72 + 24 * 30)), len(h) - 1)  # the year's end at the latest
    w = np.arange(on, end + 1)
    dn = p[w] < s[w]
    trd_dn = np.where(dn, trd[w], 0.0)
    k = int(np.argmax(trd_dn))
    pk = w[k]
    out = {"peak": float(trd_dn[k]), "peak_lead": (t_fall - h[pk]) / 24}
    for x in XS:
        below = np.flatnonzero(trd[on:pk + 1] < x)
        i = on + (below[-1] + 1 if len(below) else 0)
        out[f"open{x}"] = (t_fall - h[i]) / 24                      # days before the fall's start (negative: after)
        out[f"dd{x}"] = 1 - p[i] / p[on]                            # the price's fall from the slide's high by then
    # held slides: the largest TRD reached by 3 days before the fall, while the scale is above the price
    pre = w[(h[w] <= t_fall - 72)]
    out["pre_max"] = float(np.where(p[pre] < s[pre], trd[pre], 0).max()) if len(pre) else 0.0
    return out


def main() -> None:
    F = np.load(HERE / "december-like" / "premove-v14-y2026-4001-5000.npz")
    ids = np.arange(4001, 5001)
    sel = (F["speed"] >= 8) & (F["t0_days"] >= 90)
    tf = (F["t0_days"][sel] * 24).round().astype(int)
    for name, run, k in (("g38c11", RUNS["g38c11"], 0), ("g18c14", RUNS["g18c14"], 0), ("live", RUNS["g38c11"], 1)):
        R = []
        for i, t_f in zip(ids[sel], tf):
            z = np.load(HERE / "slide-onset" / "traces" / f"pps-{run}-chosen-y2026-f4{i}.npz")
            R.append(opening(*series(z, k), t_f))
        A = {key: np.array([r[key] for r in R]) for key in R[0]}
        fz = A["peak"] >= 0.3
        print(f"\n{name}: {fz.sum()} of {len(fz)} slides froze; for those, the final detachment began "
              f"(days before the worst 72 h; the price's fall from the slide's high by then):")
        for x in XS:
            d, dd = A[f"open{x}"][fz], A[f"dd{x}"][fz]
            print(f"  TRD last under {x:.0%}: median {np.median(d):5.1f} days before (quartiles {np.percentile(d, 25):5.1f} .. "
                  f"{np.percentile(d, 75):5.1f}); {np.mean(d >= 7):.0%} a week or more before; price down "
                  f"{np.median(dd):.0%} from the high")
        print(f"  the peak itself: median {-np.median(A['peak_lead'][fz]):.1f} days after the fall's start")
        for thr in (0.02, 0.05):
            warned = A["pre_max"] >= thr
            print(f"  TRD >= {thr:.0%} by 3 days before the fall: {warned[fz].mean():.0%} of the frozen slides, "
                  f"{warned[~fz].mean():.0%} of the held ones -> frozen if warned {fz[warned].mean():.0%}, "
                  f"if not {fz[~warned].mean():.0%}")
    # the real Pyth tape, the same measures
    import datetime as dt
    t_fall_real = int((dt.datetime(2026, 12, 2, 6, tzinfo=dt.timezone.utc).timestamp() - dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc).timestamp()) // 3600)
    print("\nthe real Pyth tape (worst 72 h from about Dec 2):")
    for name, run in RUNS.items():
        z = np.load(HERE / "slide-onset" / "real" / f"pps-{run}-chosen-y2026-real-pyth.npz")
        for k, who in ((0, name), (1, "live")):
            if who == "live" and name != "g38c11":
                continue
            o = opening(*series(z, k), t_fall_real)
            print(f"  {who:7s} peak {o['peak']:.0%}; TRD last under 1% / 2% / 5%: "
                  + " / ".join(f"{o[f'open{x}']:.1f} d before (price -{o[f'dd{x}']:.0%})" for x in XS))


if __name__ == "__main__":
    main()
