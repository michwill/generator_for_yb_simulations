"""How stable are the smooth-floor picks? (user request, 2026-12-18) For each smooth-floor run (targets 1.5-5%), its pick
stage's per-path data (finalists-paths.npz: the finalists and live on 4000 fresh F4 v15 paths) is resampled 200 times
(bootstrap) and the pick made again each time, by the run's smooth rule and by a hard floor at the same target (score at
least the target; both with the worst 25% within live's). Reported: how often each rule repeats its own pick on all paths
and how many distinct picks it makes. The picks' values across the floors on the untouched test set are in
test-set/floors/summary.txt. Writes floor-stability.txt.

    cd yb-btc-sim && SCAN_F4=v15 uv run python scans/opt_cma/results/floor_stability.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
from space import mask_stat  # noqa: E402

TAGS = {0.015: "15", 0.02: "20", 0.025: "25", 0.03: "30", 0.035: "35", 0.04: "40", 0.05: "50"}


def picks(T, G, rows, target, w, a, centre):
    t = T[rows]
    mix = mask_stat(t[:, :, None], 65, "geocvar")[:, 0]
    w25 = mask_stat(t[:, :, None], 75, "cvar")[:, 0]
    s = np.nanmedian(G[rows], axis=0)
    n = T.shape[1] - 1  # the last column is live
    cap = [c for c in range(n) if w25[c] <= w25[-1] and np.isfinite(mix[c])]
    mult = 1 + a * np.logaddexp(0, (centre - s) / w)
    soft = min(cap, key=lambda c: mix[c] * mult[c]) if cap else int(np.argmin(mix[:n]))
    ok = [c for c in cap if s[c] >= target]
    hard = min(ok, key=lambda c: mix[c]) if ok else int(np.argmax(s[:n]))
    return soft, hard


def main() -> None:
    L = ["Pick stability: each smooth-floor run's finalists on its 4000 pick-stage paths (F4 v15 6001-10000), 200 bootstrap "
         "resamples, the pick made again each time", "",
         f"{'target':>6s} | {'smooth rule: pick':22s} {'same':>5s} {'distinct':>8s} | {'hard floor: pick':22s} {'same':>5s} "
         f"{'distinct':>8s}"]
    rng = np.random.default_rng(11)
    for target, tag in TAGS.items():
        run = HERE / f"minhold-soft-mix-y2026-v15-f{tag}s-live"
        f = run / "finalists-paths.npz"
        if not f.exists():
            L.append(f"{target:6.1%} | (no finalists-paths.npz)")
            continue
        z = np.load(f, allow_pickle=True)
        cfg = json.loads((run / "config.json").read_text())
        T, G, names = z["T"].astype(float), z["G"].astype(float), [str(x) for x in z["names"]]
        args = (target, cfg["floor_soft"], cfg.get("floor_a", 0.1), cfg["floor"])
        s0, h0 = picks(T, G, np.arange(len(T)), *args)
        bs = [picks(T, G, rng.integers(0, len(T), len(T)), *args) for _ in range(200)]
        cs, ch = Counter(b[0] for b in bs), Counter(b[1] for b in bs)
        nm = lambda c: names[c].split(" (search")[0].replace("best evaluated", "best")[:22]  # noqa: E731
        L.append(f"{target:6.1%} | {nm(s0):22s} {cs[s0] / 200:5.0%} {len(cs):8d} | {nm(h0):22s} {ch[h0] / 200:5.0%} {len(ch):8d}")
    (HERE / "floor-stability.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
