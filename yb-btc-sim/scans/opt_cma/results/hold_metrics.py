"""Do the hold-and-release picks also win on the other objectives we used? (user question, 2026-12-16)

Every pick of all-picks-y2026-v14.json (44, without the hold) and the six hold picks (minhold-mix-y2026-v14-f15w/f20w/
f25w-*), each at its own fee, scored on held-out F4 v14 (4001-5000) and Generator A (2001-2500) with each objective's
statistic of the per-path worst-week TRD (lower is better): best 50 / 85 / 90%, sqrt(best 50 x best 90) ("geo"), worst
25 / 35%, sqrt(worst 35 x best 90) ("mix"); plus the score (gm60 less the peg expense) and net yield from the compare
JSONs. Prints, per metric, live, the best earlier pick, and each hold pick with its rank among all 50.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/hold_metrics.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
import compare_picks as C  # noqa: E402

HOLD = {"minhold-mix-y2026-v14-f15w-live": "hold 1.5% g49c7", "minhold-mix-y2026-v14-f15w-h20pick": "hold 1.5% g39c0",
        "minhold-mix-y2026-v14-f20w-live": "hold 2% mean", "minhold-mix-y2026-v14-f20w-g44c9": "hold 2% g37c1",
        "minhold-mix-y2026-v14-f25w-live": "hold 2.5% g40c11", "minhold-mix-y2026-v14-f25w-g47c2": "hold 2.5% g38c10"}


def stats(w: np.ndarray) -> dict:
    w = np.sort(w)
    n = len(w)
    best = lambda q: w[:int(n * q)].mean()  # noqa: E731
    worst = lambda q: w[n - int(n * q):].mean()  # noqa: E731
    return {"best 50%": best(.5), "best 85%": best(.85), "best 90%": best(.9),
            "sqrt(b50 x b90)": np.sqrt(best(.5) * best(.9)), "worst 25%": worst(.25), "worst 35%": worst(.35),
            "sqrt(w35 x b90)": np.sqrt(worst(.35) * best(.9))}


def main() -> None:
    rows = json.load(open(HERE / "all-picks-y2026-v14.json"))
    entries = [(r["label"], r["run"], r["live"]) for r in rows if not r["live"]]
    entries += [(lab, run, False) for run, lab in HOLD.items()]
    entries.append(("live (30 bp)", rows[[r["live"] for r in rows].index(True)]["run"], True))
    for sfx, src in (("", "F4 held-out"), ("-gena", "Generator A")):
        S = {lab: stats(C.col(run, sfx, live)[0]["trd7"][:, C.col(run, sfx, live)[3], C.col(run, sfx, live)[2]].astype(float))
             for lab, run, live in entries}
        earlier = [lab for lab, _, live in entries if not live and not lab.startswith("hold")]
        hold = list(HOLD.values())
        print(f"\n{src}: lower is better; rank among the {len(earlier) + len(hold)} picks")
        print(f"{'metric':16s} | {'live':>6s} | {'best earlier pick':>30s} | " + " | ".join(f"{h:>17s}" for h in hold))
        for m in S["live (30 bp)"]:
            allv = {lab: S[lab][m] for lab in earlier + hold}
            order = sorted(allv, key=allv.get)
            be = min(earlier, key=lambda lab: S[lab][m])
            print(f"{m:16s} | {S['live (30 bp)'][m] * 100:6.1f} | {be:>22s} {S[be][m] * 100:6.1f} | "
                  + " | ".join(f"{S[h][m] * 100:8.1f} (#{order.index(h) + 1:2d})" for h in hold))


if __name__ == "__main__":
    main()
