"""Which property of a move makes price_scale stop following? The scenario results (scenarios.py, evaluate.py source
"scen"): for each variant, each group's mean over its six seeds of
  gap7: the worst week's average gap between the market price and price_scale (max_7d_rel_price_diff);
  peak: the peak TRD; avg: the time-average TRD from the event on is not available, so the window's average TRD
  (1 - exp(yb_trd_log_avg)); end: the TRD at the window's end;
against the family's baseline (the same noise seeds, so the differences are the property's).
Run from scans/opt_cma/results/:  python3 scenario_effects.py
"""
import json
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent / "scenarios-y2026"
meta = json.load(open(D / "meta.json"))
labels = json.load(open(D / "labels.json"))
groups = ["ROBUST", "NOT", "HIGH FEE", "LIVE"]
KEYS = {"gap7": "max_7d_rel_price_diff", "peak": "yb_trd_max", "avg": "yb_trd_log_avg", "end": "yb_trd_final"}


def load(i: int) -> dict:
    z = np.load(D / "eval" / f"{i:04d}.npz")
    out = {}
    for k, key in KEYS.items():
        v = np.asarray(z[key], dtype=float).reshape(-1)
        out[k] = -np.expm1(v) if k == "avg" else v  # yb_trd_log_avg: the time average of log(1 - TRD)
    return out


rows = {}
for i, m in enumerate(meta):
    if m is None or not (D / "eval" / f"{i:04d}.npz").exists():
        continue
    rows.setdefault((m["family"], m["property"], str(m["value"])), []).append((m["seed"], load(i)))
gidx = {g: [j for j, (gg, _) in enumerate(labels) if gg == g] for g in groups}


def summary(entries, k):
    """Mean over seeds of each group's mean, and the per-seed values (for pairing)."""
    per_seed = {s: {g: np.mean(v[k][gidx[g]]) for g in groups} for s, v in entries}
    return {g: np.mean([per_seed[s][g] for s in per_seed]) for g in groups}, per_seed


for fam in ("pump", "crash"):
    base = rows[(fam, "baseline", "")]
    print(f"\n=== {fam}s: each group's mean over six seeds, % (ROBUST: 5 picks robust on both real feeds; NOT: 5 that "
          f"failed Pyth; HIGH FEE: the 161 bp single-start; LIVE)")
    for k in ("gap7", "peak", "avg", "end"):
        b, bs = summary(base, k)
        print(f"\n  {k:5s} {'variant':26s} " + " ".join(f"{g:>9s}" for g in groups) + "   | ROBUST - NOT")
        print(f"  {'':5s} {'baseline':26s} " + " ".join(f"{b[g] * 100:9.2f}" for g in groups) + f"   | {(b['ROBUST'] - b['NOT']) * 100:+.2f}")
        for (f, prop, val), ent in rows.items():
            if f != fam or prop == "baseline":
                continue
            v, vs = summary(ent, k)
            # the change from the baseline, paired by seed, for the robust and the other picks
            print(f"  {'':5s} {prop + ' ' + val:26s} " + " ".join(f"{v[g] * 100:9.2f}" for g in groups)
                  + f"   | {(v['ROBUST'] - v['NOT']) * 100:+.2f}")
