"""What was RPF inside the slides? (user question, 2026-12-16)

From slide_onset.py's traces with the RPF in force (patches/harness-trace-rpf.patch; pps_trace.py's c<k>_rpf, c<k>_hot),
for g38c11 and g18c14 (live's RPF is 0.45 throughout: its storm RPF equals its calm one). Each December-like slide is
put in one of three groups:
  frozen early   the downside peak TRD >= 30% and TRD past 2% a week or more before the worst 72 h
  frozen late    the rest of the frozen ones (the detachment opened with the crash)
  held           peak under 30%
and in each, the share of hours at the storm RPF and the mean RPF in four stretches:
  before     the 30 days before the slide's high
  slide      from the high to the opening (TRD last under 1% before the peak; for held slides, to the fall)
  opening    from the opening to the worst 72 h's start (frozen early only)
  crash      the worst 72 h
The real Pyth tape (slide-onset/real, re-traced with RPF when present) for reference.

    cd yb-btc-sim && SCAN_WINDOW=y2026 uv run python scans/opt_cma/results/slide_rpf.py
"""
import datetime as dt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUNS = {"g38c11": "minmix-ms-y2026-v14-f20w-s0", "g18c14": "minmix-ms-y2026-v14-f20w-s1"}


def stretches(z, k, t_fall):
    t, p, s = z[f"c{k}_t"], z[f"c{k}_price"], z[f"c{k}_scale"]
    trd = 1 - z[f"c{k}_redeem"] / z[f"c{k}_pps"]
    hot, rpf = z[f"c{k}_hot"], z[f"c{k}_rpf"]
    h = ((t - t[0]) // 3600).astype(int)
    i_f = np.searchsorted(h, t_fall)
    i_lo = np.searchsorted(h, t_fall - 24 * 60)
    on = i_lo + int(np.argmax(p[i_lo:i_f + 1]))
    end = min(int(np.searchsorted(h, t_fall + 72 + 24 * 30)), len(h) - 1)
    w = np.arange(on, end + 1)
    trd_dn = np.where(p[w] < s[w], trd[w], 0.0)
    pk = w[int(np.argmax(trd_dn))]
    below = np.flatnonzero(trd[on:pk + 1] < 0.01)
    op = on + (below[-1] + 1 if len(below) else 0)
    below2 = np.flatnonzero(trd[on:pk + 1] < 0.02)
    op2 = on + (below2[-1] + 1 if len(below2) else 0)
    peak = float(trd_dn.max())
    early = peak >= 0.3 and (t_fall - h[op2]) / 24 >= 7
    pre = np.searchsorted(h, h[on] - 24 * 30)
    i_ce = np.searchsorted(h, t_fall + 72)
    seg = {"before": slice(pre, on), "slide": slice(on, op if peak >= 0.3 else i_f),
           "opening": slice(op, i_f) if early else slice(0, 0), "crash": slice(i_f, i_ce)}
    out = {"group": "frozen early" if early else ("frozen late" if peak >= 0.3 else "held")}
    for name, sl in seg.items():
        n = len(hot[sl])
        out[name] = (float(np.mean(hot[sl] == 1)) if n else np.nan, float(np.mean(rpf[sl])) if n else np.nan, n / 24)
    return out


def main() -> None:
    F = np.load(HERE / "december-like" / "premove-v14-y2026-4001-5000.npz")
    ids = np.arange(4001, 5001)
    sel = (F["speed"] >= 8) & (F["t0_days"] >= 90)
    tf = (F["t0_days"][sel] * 24).round().astype(int)
    for name, run in RUNS.items():
        R = []
        for i, t_f in zip(ids[sel], tf):
            z = np.load(HERE / "slide-onset" / "traces" / f"pps-{run}-chosen-y2026-f4{i}.npz")
            R.append(stretches(z, 0, t_f))
        rp = np.unique(np.round(z["c0_rpf"], 3))
        print(f"\n{name} (RPF {' / '.join(f'{x:.3f}' for x in rp)}): share of hours at the storm RPF, mean RPF, median length")
        print(f"  {'group':13s} {'n':>3s} | " + " | ".join(f"{s:^22s}" for s in ("before (30 d)", "slide", "opening", "crash (72 h)")))
        for g in ("frozen early", "frozen late", "held"):
            G = [r for r in R if r["group"] == g]
            cells = []
            for s in ("before", "slide", "opening", "crash"):
                a = np.array([r[s] for r in G])
                ok = np.isfinite(a[:, 0]) & (a[:, 2] > 0) if len(a) else np.array([], bool)
                cells.append(f"{np.mean(a[ok, 0]):4.0%} {np.mean(a[ok, 1]):.3f} {np.median(a[ok, 2]):5.1f} d" if ok.any() else f"{'-':^22s}")
            print(f"  {g:13s} {len(G):3d} | " + " | ".join(f"{c:^22s}" for c in cells))
    t_fall_real = int((dt.datetime(2026, 12, 2, 6, tzinfo=dt.timezone.utc).timestamp()
                       - dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc).timestamp()) // 3600)
    print("\nthe real Pyth tape:")
    for name, run in RUNS.items():
        f = HERE / "slide-onset" / "real" / f"pps-{run}-chosen-y2026-real-pyth.npz"
        z = np.load(f)
        if "c0_rpf" not in z.files:
            print(f"  {name}: no RPF in the trace (re-trace with the trace patch)")
            continue
        o = stretches(z, 0, t_fall_real)
        print(f"  {name} ({o['group']}): " + "; ".join(f"{s} {o[s][0]:.0%} storm, RPF {o[s][1]:.3f} ({o[s][2]:.1f} d)"
                                                     for s in ("before", "slide", "opening", "crash") if o[s][2] > 0))


if __name__ == "__main__":
    main()
