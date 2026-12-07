"""The cheapest donation / RPF / base fee for a given tail cost: over every cell of a family of grids, the cell with the
highest mean APR (plain yb_apy) among those whose tail cost is at most a cap. The tail cost is the mean of the worst 10%
of paths' yb_cost (TRD term + 20% x pressure, per year); caps are shares of the live pool's (RPF 0.45, donation 0.55%,
base fee 30 bp). Then the same under the TRD mask: the cells where at least --share of the paths keep their worst 7-day
mean TRD (yb_trd_max_7d) at most 20 / 30 / 40% (--trd). Beside it, for the same cell: the median APR, yb_apy_gm60 (mean) and its worst window, the
market-marked and end-marked APR, P(peak TRD > 10%), and the real tapes. Then the frontier of mean APR against tail cost.

  uv run python scans/donfee_rpf_2026/pick.py --family rfd       # RPF x base fee, one grid per donation (rfd0 .. rfd500)
  uv run python scans/donfee_rpf_2026/pick.py --family dfr       # donation x base fee, one grid per RPF (dfr30 .. dfr75)
  options: --sources gena,f4  --caps 100,90,75,60,50  --trd 20,30,40 --share 0.9  --front 25

Sources: gena (scans/gena_112d: 22 windows x 50 Generator A paths, real = the 22 windows) and f4 (here: F4 2026 to
2026-12-05, 1000 paths, real = the 2026 tape).
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import COST, MKT, TRD_ADJ, Scan, worst_mean  # noqa: E402

G, F = HERE.parent / "gena_112d/results", HERE / "results"
FAMILIES = {
    "dfr": {"gena": [G / f"scan-dfr{r}.npz" for r in (30, 45, 60, 75)],
            "f4": [F / ("scan-to1205.npz" if r == 45 else f"scan-dfr{r}-to1205.npz") for r in (30, 45, 60, 75)]},
    "dfw": {"gena": [G / f"scan-dfw{r}.npz" for r in (25, 35, 45, 60, 75)],
            "f4": [F / f"scan-dfw{r}-to1205.npz" for r in (25, 35, 45, 60, 75)]},
    "rfd": {"gena": [G / f"scan-rfd{d}.npz" for d in (0, 25, 55, 110, 220, 500)],
            "f4": [F / f"scan-rfd{d}-to1205.npz" for d in (0, 25, 55, 110, 220, 500)]},
}
LABELS = {"gena": "Generator A, 22 windows x 50 paths, 112 days", "f4": "F4, 1000 paths, 2026-01-01 .. 2026-12-05"}


def end_marked(s: Scan) -> np.ndarray:
    return np.expm1(np.log1p(s.values(TRD_ADJ, 0.2)) + np.log1p(-np.clip(s.m["yb_trd_final"], 0, 0.99)) * 365 / s.days)


def cells_of(s: Scan, rate: float) -> list[dict]:
    """Every cell of a grid with its RPF, donation and base fee (from the axis keys) and its statistics."""
    xk = s.x.key
    if xk.startswith("pool.donation_apy/rpf"):
        par = lambda x: (int(xk.split("rpf")[1]) / 100, x)  # noqa: E731  (rpf, donation)
    elif xk.startswith("pool.reserved_profit_fraction/don"):
        par = lambda x: (x, int(xk.split("don")[1]) / 1e4)  # noqa: E731
    else:
        raise SystemExit(f"{xk}: not a donation / RPF axis")
    g = s.f4
    reals = list(s.reals) if s.reals is not None else ([s.real] if s.real is not None else [])
    apy, mkt, end = s.m["yb_apy"], s.values(MKT, rate), end_marked(s)
    gm60, gm60w = s.m.get("yb_apy_gm60"), s.m.get("yb_apy_gm60_worst")
    cost = np.where(s.valid(COST, rate), s.values(COST, rate), np.nan)
    t7 = s.m.get("yb_trd_max_7d")
    t7 = np.where(t7 >= 0, t7, np.nan) if t7 is not None and np.isfinite(t7).any() else None
    tail = worst_mean(cost[g], 10, lower_better=True)
    out = []
    for i, x in enumerate(s.x.values):
        rpf, don = par(x)
        for j, fee in enumerate(s.y.values):
            out.append(dict(rpf=rpf, don=don, fee=fee, apr=np.nanmean(apy[g, i, j]), med=np.nanmedian(apy[g, i, j]),
                            mkt=np.nanmean(mkt[g, i, j]), end=np.nanmean(end[g, i, j]),
                            gm60=np.nanmean(gm60[g, i, j]) if gm60 is not None else np.nan,
                            gm60w=np.nanmean(gm60w[g, i, j]) if gm60w is not None else np.nan,
                            tail=tail[i, j], p10=np.mean(s.m["yb_trd_max"][g, i, j] > 0.10),
                            t7=(t7[g, i, j] if t7 is not None else None),
                            t7q90=(np.nanpercentile(t7[g, i, j], 90) if t7 is not None else np.nan),
                            rapr=np.nanmean(apy[reals, i, j]), rmkt=np.nanmean(mkt[reals, i, j]),
                            rend=np.nanmean(end[reals, i, j])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", default="rfd", choices=list(FAMILIES))
    ap.add_argument("--sources", default="gena,f4")
    ap.add_argument("--caps", default="100,90,75,60,50")
    ap.add_argument("--trd", default="20,30,40", help="TRD mask thresholds, %% (worst 7-day mean TRD per path)")
    ap.add_argument("--share", type=float, default=0.9, help="share of paths that must pass the TRD mask")
    ap.add_argument("--front", type=int, default=25, help="frontier cells to print (from the low-tail end up)")
    ap.add_argument("--rate", type=float, default=0.2)
    args = ap.parse_args()
    for src in args.sources.split(","):
        files = FAMILIES[args.family][src]
        missing = [f.name for f in files if not f.exists()]
        if missing:
            print(f"\n{src}: missing {missing}")
            continue
        cells = [c for f in files for c in cells_of(Scan(f), args.rate)]
        live = next(c for c in cells if abs(c["rpf"] - 0.45) < 1e-9 and abs(c["don"] - 0.0055) < 1e-9 and abs(c["fee"] - 0.003) < 1e-9)
        print(f"\n=== {src} ({args.family}): {LABELS[src]}, {len(cells)} cells")
        print(f"live (RPF 0.45, 0.55%, 30 bp): mean APR {live['apr']:.2%} (median {live['med']:.2%}), gm60 {live['gm60']:.2%} "
              f"(worst window {live['gm60w']:.2%}), market {live['mkt']:.2%}, end-marked {live['end']:.2%}, tail cost "
              f"{live['tail']:.1%}/yr, P(peak TRD > 10%) {live['p10']:.0%}; real: APR {live['rapr']:.2%}, market "
              f"{live['rmkt']:.2%}, end {live['rend']:.2%}")
        fmt = lambda c: (f"RPF {c['rpf']:.3f} don {c['don']:6.2%} {c['fee'] * 1e4:5.1f} bp | APR {c['apr'] - live['apr']:+6.2%} "  # noqa: E731
                         f"med {c['med'] - live['med']:+6.2%} gm60 {c['gm60'] - live['gm60']:+6.2%} (worst {c['gm60w'] - live['gm60w']:+6.2%}) "
                         f"mkt {c['mkt'] - live['mkt']:+6.2%} end {c['end'] - live['end']:+6.2%} | tail {c['tail'] / live['tail']:4.0%} "
                         f"P>10% {c['p10']:3.0%} 7dTRD p90 {c['t7q90']:5.1%} | real APR {c['rapr'] - live['rapr']:+6.2%} mkt {c['rmkt'] - live['rmkt']:+6.2%}")
        print("  the cheapest cell under each tail cap (highest mean APR with tail cost <= cap x live's), changes vs live:")
        for cap in map(float, args.caps.split(",")):
            ok = [c for c in cells if c["tail"] <= cap / 100 * live["tail"] + 1e-12]
            print(f"    cap {cap:3.0f}%: " + (fmt(max(ok, key=lambda c: c["apr"])) if ok else "no cell"))
        if live["t7"] is not None:
            print(f"  the cheapest cell under the TRD mask (highest mean APR where >= {args.share:.0%} of paths keep the worst "
                  f"7-day mean TRD <= x; live: {np.mean(live['t7'] <= 0.2):.0%} / {np.mean(live['t7'] <= 0.3):.0%} / "
                  f"{np.mean(live['t7'] <= 0.4):.0%} of paths within 20 / 30 / 40%, p90 {live['t7q90']:.1%}):")
            for thr in map(float, args.trd.split(",")):
                ok = [c for c in cells if np.mean(c["t7"] <= thr / 100) >= args.share - 1e-12]
                print(f"    7-day TRD <= {thr:3.0f}%: " + (fmt(max(ok, key=lambda c: c["apr"])) if ok else "no cell"))
        else:
            print("  (no yb_trd_max_7d in these scans: the TRD mask needs patches/harness-yb-trd7d.patch)")
        front = [c for c in cells if not any(o["apr"] >= c["apr"] and o["tail"] <= c["tail"]
                                             and (o["apr"] > c["apr"] or o["tail"] < c["tail"]) for o in cells)]
        front.sort(key=lambda c: c["tail"])
        near = [c for c in front if c["tail"] <= 1.5 * live["tail"]][:args.front]
        print(f"  the frontier (no other cell has both a higher mean APR and a lower tail cost), tail up to 150% of live's, "
              f"{len(near)} of {len(front)}:")
        for c in near:
            print("    " + fmt(c))


if __name__ == "__main__":
    main()
