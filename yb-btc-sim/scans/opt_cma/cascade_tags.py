"""Where F4's deleveraging cascades fall in each scan path (SCAN_F4=cascade): the paths gridscan.crop_path builds, with
the generator's cascade phase kept (0 idle, 1 the waterfall, 2 the refill), cropped to the window.

Per path: the number of cascades whose waterfall starts in the window, the deepest waterfall (its fall from start to
bottom) and the fall already behind it when it starts (its start against the 30-day high before it), the hours from
the last bottom to the window's end, and the phase at the end (1 or 2: the window ends inside a cascade, as the real
tape ends inside the fall of 2026-12-02 .. 12-05).

  SCAN_WINDOW=2026 uv run python scans/opt_cma/cascade_tags.py --ids 4001-5000   -> results/f4-cascade/tags-2026.npz
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import multiprocessing as mp  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from gridscan import EXT_H, EXT_SEED, F4_CONFIG, H, H_2Y, K0, T_2Y, WINDOW, real_price  # noqa: E402
from runner import parse_ids  # noqa: E402
from f4_paths import P_BASE, F4StepOscillatorGenerator, hours_into_cycle  # noqa: E402


def tags(seed: int) -> dict:
    g = F4StepOscillatorGenerator(F4_CONFIG)  # SCAN_F4's variant (cascade by default)
    out = g.generate(n_steps=H_2Y, initial_price=real_price(T_2Y), hours_into_cycle=hours_into_cycle(T_2Y), seed=seed,
                     base_price=P_BASE)
    ph, lp = out["cascade_phase"].astype(int), np.log(out["prices"])
    if EXT_H > 0:  # as crop_path: a fresh continuation past 2026-11-30
        t1 = T_2Y + 3600 * H_2Y
        ext = g.generate(n_steps=EXT_H, initial_price=float(np.exp(lp[-1])), hours_into_cycle=hours_into_cycle(t1),
                         seed=EXT_SEED + seed, base_price=P_BASE)
        e = np.log(ext["prices"])
        ph, lp = np.concatenate([ph, ext["cascade_phase"].astype(int)]), np.concatenate([lp, e[1:] - e[0] + lp[-1]])
    full = lp
    ph, lp = ph[K0:K0 + H], lp[K0:K0 + H + 1]
    w = np.flatnonzero(ph == 1)
    runs = np.split(w, np.flatnonzero(np.diff(w) > 1) + 1) if len(w) else []
    runs = [r for r in runs if r[0] > 0 or ph[0] != 1]  # a waterfall that starts in the window
    falls = [float(np.expm1(lp[r[-1] + 1] - lp[r[0]])) for r in runs]
    # the fall already behind the deepest waterfall when it starts: its start price against the 30-day high before it
    # (from the uncropped path, so a waterfall early in the window has its history)
    j = K0 + runs[int(np.argmin(falls))][0] if runs else None
    pre = float(np.expm1(full[j] - full[max(0, j - 720):j + 1].max())) if runs else 0.0
    return {"n": len(runs), "deepest": min(falls) if falls else 0.0, "pre": pre,
            "since": (H - (runs[-1][-1] + 1)) if runs else -1, "end_phase": int(ph[-1])}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", default="4001-5000")
    args = ap.parse_args()
    ids = parse_ids(args.ids)
    with mp.Pool(max(1, mp.cpu_count() - 2)) as pool:
        res = pool.map(tags, ids)
    out = HERE / "results/f4-cascade"
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"tags-{WINDOW}.npz"
    np.savez_compressed(f, ids=np.array(ids), window=WINDOW, end=os.environ["SCAN_END"],
                        **{k: np.array([r[k] for r in res]) for k in res[0]})
    n = np.array([r["n"] for r in res])
    print(f"{f.name}: {len(ids)} paths; with a cascade in the window {np.mean(n > 0):.0%} (mean {n.mean():.2f}); "
          f"ending inside one {np.mean([r['end_phase'] > 0 for r in res]):.1%}; "
          f"last bottom within 14 days of the end {np.mean([0 <= r['since'] <= 336 for r in res]):.1%}")


if __name__ == "__main__":
    main()
