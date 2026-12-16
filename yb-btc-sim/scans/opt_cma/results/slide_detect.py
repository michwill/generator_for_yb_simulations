"""How early can a slide be detected, and how often would the detector be on otherwise? (user question, 2026-12-16)

The user's idea: while TRD (or the pool's imbalance) is slightly open but the storm regime has not kicked in, set RPF 0,
so all new profit goes to re-pegging. Two downside signals from slide_onset.py's traces (g38c11, g18c14, live; 131
December-like held-out F4 paths, full years, hourly):
  TRD x   TRD >= x while price_scale is above the price
  gap y   price_scale / price - 1 >= y (the pool's imbalance toward BTC: the scale above the market)
each counted once it has held 6 hours in a row, and only while the storm regime is off (the user's rule).
  detection  on the frozen slides: the first firing between the slide's high and the crash's end, in days before the
             worst 72 h, and before the point of no return (TRD 5%: no held slide ever got there before its crash)
  cost       the share of hours the rule would hold RPF at 0: all, and in normal times (before the year's first TRD
             of 5%, i.e. not counting a frozen stretch); and the share of cleanly held slides (peak < 10%) it fires on
             before their crash
The real Pyth tape (slide-onset/real) for reference.

    cd yb-btc-sim && SCAN_WINDOW=y2026 uv run python scans/opt_cma/results/slide_detect.py
"""
import datetime as dt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUNS = {"g38c11": "minmix-ms-y2026-v14-f20w-s0", "g18c14": "minmix-ms-y2026-v14-f20w-s1"}
SIGNALS = [("TRD", x) for x in (0.0025, 0.005, 0.01, 0.02)] + [("gap", y) for y in (0.01, 0.02, 0.03, 0.05)]
HOLD = 6


def held(b, n=HOLD):
    """True where b has been true for the last n hours."""
    c = np.convolve(b.astype(int), np.ones(n, int))[:len(b)]
    return c >= n


def analyse(z, k, t_fall):
    t, p, s = z[f"c{k}_t"], z[f"c{k}_price"], z[f"c{k}_scale"]
    trd = 1 - z[f"c{k}_redeem"] / z[f"c{k}_pps"]
    hot = z[f"c{k}_hot"] == 1 if f"c{k}_hot" in z.files else np.zeros(len(t), bool)
    h = ((t - t[0]) // 3600).astype(int)
    dn = s > p
    i_f = np.searchsorted(h, t_fall)
    i_lo = np.searchsorted(h, t_fall - 24 * 60)
    on = i_lo + int(np.argmax(p[i_lo:i_f + 1]))
    end = min(int(np.searchsorted(h, t_fall + 72 + 24 * 30)), len(h) - 1)
    w = np.arange(on, end + 1)
    trd_dn = np.where(dn[w], trd[w], 0.0)
    peak = float(trd_dn.max())
    i_ce = min(int(np.searchsorted(h, t_fall + 72)), len(h) - 1)
    nr = np.flatnonzero((trd[on:i_ce + 1] >= 0.05) & dn[on:i_ce + 1])   # the point of no return
    t_nr = h[on + nr[0]] if len(nr) else None
    first_nr = np.flatnonzero((trd >= 0.05) & dn)
    calm_end = first_nr[0] if len(first_nr) else len(h)  # normal times: before the year's first TRD of 5%
    out = {"peak": peak}
    for kind, x in SIGNALS:
        sig = ((trd >= x) & dn) if kind == "TRD" else (s / p - 1 >= x)
        rule = held(sig) & ~hot
        f = np.flatnonzero(rule[on:i_f])  # before the crash
        t_det = h[on + f[0]] if len(f) else None
        out[(kind, x)] = {"lead": (t_fall - t_det) / 24 if t_det is not None else np.nan,
                          "before_nr": (t_nr - t_det) / 24 if (t_det is not None and t_nr is not None) else np.nan,
                          "on_share": float(rule.mean()), "on_normal": float(rule[:calm_end].mean()) if calm_end else 0.0,
                          "normal_h": int(calm_end)}
    return out


def main() -> None:
    F = np.load(HERE / "december-like" / "premove-v14-y2026-4001-5000.npz")
    ids = np.arange(4001, 5001)
    sel = (F["speed"] >= 8) & (F["t0_days"] >= 90)
    tf = (F["t0_days"][sel] * 24).round().astype(int)
    for name, run, k in (("g38c11", RUNS["g38c11"], 0), ("g18c14", RUNS["g18c14"], 0), ("live", RUNS["g38c11"], 1)):
        R = [analyse(np.load(HERE / "slide-onset" / "traces" / f"pps-{run}-chosen-y2026-f4{i}.npz"), k, t_f)
             for i, t_f in zip(ids[sel], tf)]
        pk = np.array([r["peak"] for r in R])
        fz, ok = pk >= 0.3, pk < 0.1
        print(f"\n{name}: {fz.sum()} frozen (peak >= 30%), {ok.sum()} cleanly held (< 10%); rule = signal held {HOLD} h, "
              f"storm regime off; firing counted from the slide's high to the crash's start")
        print(f"  {'signal':10s} | {'frozen: fired':>13s} {'lead (median)':>13s} {'>= 7 d':>6s} {'>= 3 d':>6s} "
              f"{'>= 3 d before TRD 5%':>20s} | {'held: fired':>11s} | {'hours on: all':>13s} {'normal times':>12s}")
        for sg in SIGNALS:
            lead = np.array([r[sg]["lead"] for r in R])
            bnr = np.array([r[sg]["before_nr"] for r in R])
            share = np.array([r[sg]["on_share"] for r in R])
            nh = np.array([r[sg]["normal_h"] for r in R])
            normal = np.sum(np.array([r[sg]["on_normal"] for r in R]) * nh) / nh.sum()
            det = np.isfinite(lead)
            nr_ok = np.where(np.isfinite(bnr), bnr >= 3, False)
            lab = f"{sg[0]} {sg[1]:.2%}".replace(".00%", "%")
            print(f"  {lab:10s} | {np.mean(det[fz]):13.0%} {np.nanmedian(lead[fz]):10.1f} d {np.mean(lead[fz] >= 7):6.0%} "
                  f"{np.mean(lead[fz] >= 3):6.0%} {np.mean(nr_ok[fz]):20.0%} | {np.mean(det[ok]):11.0%} | "
                  f"{np.mean(share):13.1%} {normal:12.1%}")
    t_fall_real = int((dt.datetime(2026, 12, 2, 6, tzinfo=dt.timezone.utc).timestamp()
                       - dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc).timestamp()) // 3600)
    print("\nthe real Pyth tape (crash from about Dec 2): days of warning before it / hours on in normal times")
    for name, run, k in (("g38c11", RUNS["g38c11"], 0), ("g18c14", RUNS["g18c14"], 0), ("live", RUNS["g38c11"], 1)):
        o = analyse(np.load(HERE / "slide-onset" / "real" / f"pps-{run}-chosen-y2026-real-pyth.npz"), k, t_fall_real)
        print(f"  {name:7s} (peak {o['peak']:.0%}): " + ", ".join(
            f"{sg[0]} {sg[1]:.2%}".replace(".00%", "%") + f" {o[sg]['lead']:.0f} d / {o[sg]['on_normal']:.1%}"
            for sg in SIGNALS))


if __name__ == "__main__":
    main()
