"""The v15 hold picks across score floors (user request, 2026-12-17): for each floor's run, the pick's settings and, each
at its own fee, on held-out F4 v15 (4001-5000) and Gen A 2026 (2001-2500): the score, APY, the peg expense (the cost
of the peg pressure, APY less the net yield), the net yield, the mixed metric
and the year's max TRD by path percentile; on the real 2026 tape (both feeds): the APY, the peg expense and the max / end TRD. Writes
results/floor-compare-v15.txt.

    cd yb-btc-sim && SCAN_F4=v15 uv run python scans/opt_cma/results/floor_compare.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
import compare_picks as C  # noqa: E402
from space import describe, use_bounds  # noqa: E402

RUNS = [(f, f"minhold-en-mix-y2026-v15-f{t}w-live") for f, t in
        ((1.5, "15"), (2.0, "20"), (2.5, "25"), (3.0, "30"), (3.5, "35"), (4.0, "40"), (5.0, "50"))]
RUNS[2] = (2.5, "minhold-mix-y2026-v15-f25w-live")  # g48c4: the same search, picked by the lowest mixed metric


def pick_desc(run: str) -> str:
    cfg = json.loads((HERE / run / "config.json").read_text())
    use_bounds(cfg.get("bounds", ""))
    d = describe(cfg["dims"].split(","), json.loads((HERE / run / "chosen.json").read_text()))
    keep = ("RPF ", "fee ", "hold_up", "adj_step_max", "LevAMM fee")
    name = next(l[3:].split("  ")[0].split(" (search")[0].strip() for l in (HERE / run / "finalists.txt").read_text().splitlines()
                if l.startswith("->"))
    return name + ": " + ", ".join(p.strip() for p in d.split(", ") if p.strip().startswith(keep))


def main() -> None:
    done = [(f, r) for f, r in RUNS if (HERE / r / "driver-static-real-pyth-paths.npz").exists()]
    rows = [(f"{f:g}%", r, False) for f, r in done] + [("live", done[0][1], True)]
    L = ["F4 v15 hold picks across score floors (score = median gm60 less the peg expense), each at its own fee", ""]
    for f, r in done:
        L.append(f"  {f:g}%: {pick_desc(r)}")
    for sfx, src in (("", "F4 v15 held-out 4001-5000"), ("-gena", "Gen A 2026 2001-2500")):
        L += ["", f"{src}: score, APY, peg expense, net; mixed metric of the weekly TRD; the year's max TRD by path percentile",
              f"{'floor':>6s} {'fee bp':>6s} {'score':>6s} {'APY':>6s} {'peg':>6s} {'net':>6s} {'mixed':>6s} | {'max TRD: med':>12s} {'p90':>6s} "
              f"{'p99':>6s} {'worst':>6s} {'>=30%':>6s} {'>=50%':>6s}"]
        for lab, r, live in rows:
            P, z, j, c = C.col(r, sfx, live)
            s = C.paths_stats(r, sfx, live, None)
            m = np.sort(P["trd_max"][:, c, j].astype(float)); n = len(m)
            w = np.sort(P["trd7"][:, c, j].astype(float))
            mix = np.sqrt(w[int(.65 * n):].mean() * w[:int(.9 * n)].mean())  # sqrt(worst 35% x best 90%), the objective
            L.append(f"{lab:>6s} {s['fee'] * 1e4:6.0f} {s['score']:6.2%} {s['apy']:6.2%} {s['apy'] - s['net']:6.2%} {s['net']:6.2%} {mix:6.1%} | "
                     f"{m[n // 2]:12.1%} {m[int(.9 * n)]:6.1%} {m[int(.99 * n)]:6.1%} {m[-1]:6.1%} {np.mean(m >= .3):6.1%} "
                     f"{np.mean(m >= .5):6.1%}")
    L += ["", "real 2026 tape: APY (pricePerShare), peg expense and max / end TRD; Binance feed | Pyth feed"]
    for lab, r, live in rows:
        a, b = C.real_stats(r, "real", live), C.real_stats(r, "real-pyth", live)
        L.append(f"{lab:>6s}  APY {a['apy']:6.2%} peg {a['peg']:5.2%}  TRD max {a['max']:5.1%} end {a['end']:5.1%} | "
                 f"APY {b['apy']:6.2%} peg {b['peg']:5.2%}  TRD max {b['max']:5.1%} end {b['end']:5.1%}")
    (HERE / "floor-compare-v15.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
