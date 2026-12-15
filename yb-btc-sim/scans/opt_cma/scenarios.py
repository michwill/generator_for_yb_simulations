"""Stylised price paths that change one property of a move at a time, to find which property makes the pool's
price_scale stop following the price (user question, 2026-12-16).

Each path is a random walk (hourly, Gaussian) over the scan window with one event at day 150, then the aftermath:
- pumps: from a baseline of 35% volatility, +23% over 48 h as a linear ramp with the base noise on it, then flat;
  variants change the calm before, the cleanness (noise on the ramp), the speed, the size, what follows, and the
  volatility after;
- crashes: from a baseline of -40% over 30 days in 3 legs (two down-legs with 35% bounces, then a 72 h climax carrying
  half the fall), 35% volatility before and after, then flat; variants change the legs, the climax share, the duration,
  the depth, the calm before and what follows.
Six noise seeds per variant. Writes results/scenarios-y2026/paths.npz (row i = path id i, from 1; ln price from 0 and
hourly sigma) and meta.json (each id's family, property, value).

    SCAN_WINDOW=y2026 SCAN_END=1205 uv run python scans/opt_cma/scenarios.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
YEAR_H = 8766
EVENT = 150 * 24
SEEDS = 6


def ann(v: float) -> float:
    return v / np.sqrt(YEAR_H)


def pump(H: int, rng, pre=0.35, size=0.23, dur=48, clean=1.0, after="flat", after_vol=0.35):
    sig = np.full(H, ann(pre))
    sig[EVENT:EVENT + dur] = ann(pre) * max(clean, 0.05)     # downscale needs some intra-hour noise
    sig[EVENT + dur:] = ann(after_vol)
    drift = np.zeros(H)
    drift[EVENT:EVENT + dur] = np.log1p(size) / dur
    if after == "up":
        drift[EVENT + dur:EVENT + dur + 720] = np.log1p(0.20) / 720
    elif after == "revert":
        drift[EVENT + dur:EVENT + dur + 720] = np.log1p(-0.20) / 720
    noise = rng.standard_normal(H) * sig
    noise[EVENT:EVENT + dur] *= clean / max(clean, 0.05)       # the ramp's own noise (0: a clean ramp)
    return np.r_[0.0, np.cumsum(drift + noise)], sig


def crash(H: int, rng, pre=0.35, depth=0.40, days=30, legs=3, climax=0.5, after="flat", after_vol=0.35):
    D = days * 24
    start = EVENT
    total = np.log1p(-depth)                                   # negative
    clim_h = min(72, D)
    pre_h = D - clim_h
    drift = np.zeros(H)
    drift[start + pre_h:start + D] = climax * total / clim_h
    rest = (1 - climax) * total
    if pre_h > 0:
        if legs <= 1:
            drift[start:start + pre_h] = rest / pre_h
        else:  # legs-1 down-legs, each followed by a 35% bounce, the bounces paid back by deeper legs
            n = legs - 1
            seg = pre_h // n
            down = rest / n / (1 - 0.35)
            for k in range(n):
                a = start + k * seg
                d_h, u_h = int(seg * 0.6), seg - int(seg * 0.6)
                drift[a:a + d_h] = down / d_h
                drift[a + d_h:a + seg] = -0.35 * down / u_h
            drift[start + n * seg:start + pre_h] = 0.0
    end = start + D
    if after == "rebound":
        drift[end:end + 336] = -0.5 * total / 336
    elif after == "lower":
        drift[end:end + 720] = np.log1p(-0.15) / 720
    sig = np.full(H, ann(pre))
    sig[start:end] = ann(max(pre, after_vol))
    sig[end:] = ann(after_vol)
    return np.r_[0.0, np.cumsum(drift + rng.standard_normal(H) * sig)], sig


VARIANTS = [("pump", "baseline", "", {})]
VARIANTS += [("pump", "vol before", v, {"pre": v}) for v in (0.15, 0.25, 0.50)]
VARIANTS += [("pump", "noise on the ramp", v, {"clean": v}) for v in (0.0, 2.0)]
VARIANTS += [("pump", "hours", v, {"dur": v}) for v in (4, 12, 168)]
VARIANTS += [("pump", "size", v, {"size": v}) for v in (0.10, 0.35, 0.50)]
VARIANTS += [("pump", "after", v, {"after": v}) for v in ("up", "revert")]
VARIANTS += [("pump", "vol after", v, {"after_vol": v}) for v in (0.15, 0.60)]
VARIANTS += [("crash", "baseline", "", {})]
VARIANTS += [("crash", "legs", v, {"legs": v}) for v in (1, 2, 4)]
VARIANTS += [("crash", "climax share", v, {"climax": v}) for v in (0.2, 0.8, 1.0)]
VARIANTS += [("crash", "days", v, {"days": v}) for v in (7, 14, 60)]
VARIANTS += [("crash", "depth", v, {"depth": v}) for v in (0.20, 0.30, 0.55)]
VARIANTS += [("crash", "vol before", v, {"pre": v}) for v in (0.20, 0.60)]
VARIANTS += [("crash", "after", v, {"after": v}) for v in ("rebound", "lower")]


def main() -> None:
    import gridscan as G
    H = G.H
    out = HERE / "results" / "scenarios-y2026"
    out.mkdir(parents=True, exist_ok=True)
    logp, sigma, meta = [np.zeros(H + 1)], [np.full(H, ann(0.35))], [None]  # row 0: unused (id 0 is the real tape)
    for v_i, (fam, prop, val, kw) in enumerate(VARIANTS):
        for s in range(SEEDS):
            rng = np.random.default_rng([v_i, s, 7919])  # the same seed s gives the same noise across variants
            rng = np.random.default_rng([s, 7919])
            lp, sg = (pump if fam == "pump" else crash)(H, rng, **kw)
            logp.append(lp); sigma.append(sg)
            meta.append({"family": fam, "property": prop, "value": val, "seed": s})
    np.savez_compressed(out / "paths.npz", logp=np.array(logp), sigma=np.array(sigma))
    (out / "meta.json").write_text(json.dumps(meta))
    print(f"{len(meta) - 1} scenario paths ({len(VARIANTS)} variants x {SEEDS} seeds), {H} hours -> {out}")


if __name__ == "__main__":
    main()
