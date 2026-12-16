"""The RPF driver: does setting RPF by volatility beat a static RPF at the same average?

The idea (the user's, 2026-12-08): an off-chain driver with the admin role sets reserved_profit_fraction through
set_fee_parameters (the pool reads it for every profit increment, so a change applies to new profit only; no pool
change). In calm markets it keeps RPF low, so headroom (the re-peg reserve) builds while re-pegs are small and cheap;
once volatility rises it raises RPF, so LPs keep more of the storm's fee income while the reserve built in calm pays for
re-pegs; when calm returns it lowers RPF again to refill. Optionally the calm RPF also depends on a reserve target.

Simulated by the research patch (patches/twocrypto-reserve.patch, pool.hot_rpf and friends): the volatility detector
is the regime gate's (8 h vs 10-day variance rate of ln price_oracle, hot at >= regime_hot x), the driver decides once
an hour (rpf_update_s), and with a reserve (empty at the start, reserve_seed 0) the calm RPF is the dynamic one,
RPF x (1 - s (1 - level / target)).

Candidates, every other parameter at the run's point (f4-gm60-8d best by default):
  static   RPF 0.30 .. 0.72 (the reference line)
  drv      calm RPF x hot RPF x hot threshold, no reserve
  res      calm RPF x hot RPF x threshold x reserve target x refill speed s (empty at the start)
  live     the live pool (its mask statistic at 30 bp is the cap)
Each candidate's base fee is solved on the run's mask as the heatmaps solve it (heatmap.solve), and its objective
compared with static RPF at the same profit-weighted RPF (pool_rpf_profit_avg).

  .venv/bin/python scans/opt_cma/driver.py --run f4-gm60-8d --ids 4001-5000 --hosts blade-a3,... --procs 8 --workers 80
  uv run python scans/opt_cma/driver.py --run f4-gm60-8d --report          # table and figure from the lean file

Output, results/<run>/driver[-<tag>]: .npz (lean: per candidate and fee the aggregates, the solved values, the
driver's own metrics at the solved fee), -paths.npz (per path trd_adj and weekly TRD, not tracked), .txt, .png.
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from space import FEE_KEY, LIVE_FEE, describe, run_candidate, run_live, use_bounds  # noqa: E402
from heatmap import HEAT_FEES, SEC, aggregates, at_fee, paths_of, point, solve  # noqa: E402

# the driver's research keys; every candidate sets all of them (fxopt needs the same keys in every mapping)
OFF = {"pool.regime_short_hl": 0.0, "pool.regime_long_hl": 864000.0, "pool.regime_hot": 1.0, "pool.hot_rpf": 0.0,
       "pool.hot_exit": 0.0, "pool.rpf_update_s": 0.0, "pool.reserve": 0.0, "pool.reserve_seed": 1.0,
       "pool.reserve_gap": 0.0, "pool.reserve_refill": 1.0, "pool.detach_gap": 0.0, "pool.detach_rpf": 0.0}
RPF = "pool.reserved_profit_fraction"
STATIC = [0.20, 0.25, 0.30, 0.36, 0.42, 0.45, 0.48, 0.51, 0.54, 0.57, 0.60, 0.66, 0.72]
CALM = [0.30, 0.36, 0.42, 0.48]
HOT = [0.5, 0.6, 0.7, 0.8, 0.9]
THRESH = [1.5, 2.0, 3.0]
RES = {"calm": [0.42, 0.48], "hot": [0.6, 0.8], "thresh": [1.5, 2.0], "target": [0.001, 0.0025], "s": [0.5, 1.0]}
# beyond the first grid's corner (calm 0.30, hot 0.9 was best on F4)
EDGE = {"calm": [0.20, 0.25, 0.30], "hot": [0.8, 0.9, 0.95], "thresh": [1.5, 2.0, 2.5]}
DON = "pool.donation_apy"
# donation with and against the driver: a candidate above, and the donations added to it
DONATED = [("static 0.42", [0.0025, 0.005, 0.01]), ("drv 0.30/0.90 at 2x", [0.001, 0.0025, 0.005]),
           ("drv 0.36/0.60 at 2x", [0.0025]), ("res 0.42/0.80 at 1.5x, 0.1% s0.5", [0.0025])]
END_TRD = (0.10, 0.20)  # the end-of-window TRD levels whose exceedance shares are kept
# the driver's metrics, medians over paths at the solved fee
POOL = ("pool_rpf_profit_avg", "pool_rpf_eff_avg", "pool_regime_closed_share", "pool_reserve_avg", "n_rebalances",
        "pool_detached_share")


DRV_KEYS = {"pool.regime_short_hl", "pool.regime_long_hl", "pool.regime_hot", "pool.hot_rpf", "pool.rpf_update_s"}


def windows(base: dict) -> dict:
    """A point's detector windows (short and long half-lives), for drv(): searched since mintail-y2026-fg75-f20w."""
    return {"pool.regime_short_hl": base["pool.regime_short_hl"],
            "pool.regime_long_hl": base.get("pool.regime_long_hl", 864000.0)}


def drv(calm: float, hot: float, thresh: float, **extra) -> dict:
    return {RPF: calm, "pool.regime_short_hl": 28800.0, "pool.regime_hot": thresh, "pool.hot_rpf": hot,
            "pool.rpf_update_s": 3600.0, **extra}


def candidates(base: dict) -> tuple[list[str], list[dict]]:
    """(names, fxopt mappings); the last is live."""
    names, cands = [], []
    def add(name: str, over: dict) -> None:
        names.append(name)
        cands.append({**base, **OFF, **over})
    for r in STATIC:
        add(f"static {r:.2f}", {RPF: r})
    for c in CALM:
        for h in HOT:
            if h <= c:
                continue
            for t in THRESH:
                add(f"drv {c:.2f}/{h:.2f} at {t:g}x", drv(c, h, t))
    for c in RES["calm"]:
        for h in RES["hot"]:
            for t in RES["thresh"]:
                for r in RES["target"]:
                    for s in RES["s"]:
                        add(f"res {c:.2f}/{h:.2f} at {t:g}x, {r * 100:g}% s{s:g}",
                            drv(c, h, t, **{"pool.reserve": r, "pool.reserve_seed": 0.0, "pool.reserve_refill": s}))
    for c in EDGE["calm"]:
        for h in EDGE["hot"]:
            for t in EDGE["thresh"]:
                name = f"drv {c:.2f}/{h:.2f} at {t:g}x"
                if name not in names:
                    add(name, drv(c, h, t))
    for name, dons in DONATED:
        for d in dons:
            add(f"{name} + {d * 100:g}% donation", {**cands[names.index(name)], DON: d})
    return names, cands


# --set check: around a driver point (f4-drv's best by default), on held-out seeds, Generator A and the real tapes
CHECK_STATIC = [0.369, 0.421, 0.45]
CHECK_DRV = [(0.385, 0.818, 2.82), (0.378, 0.848, 2.75), (0.396, 0.783, 3.09), (0.378, 0.694, 2.34),  # its plateau
             (0.30, 0.95, 2.0), (0.25, 0.80, 1.5)]  # the best of the driver grid on F4
CHECK_DETACH = {"gap": [0.03, 0.05, 0.10], "rpf": [0.10, None, 0.95]}  # None: the calm RPF
CHECK_DON = [0.001, 0.0025, 0.005]
CHECK_HL = [14400.0, 86400.0]


def check_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """The point itself (a driver point: its calm and storm RPF, threshold and window), static RPF, the point's plateau
    and the driver grid's best, detachment overrides, donation and other volatility windows on the point."""
    names, cands = [], []
    def add(name: str, over: dict) -> None:
        names.append(name)
        cands.append({**base, **OFF, **over})
    c0, h0, k0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"]
    pt = drv(c0, h0, k0, **windows(base))
    tag = f"drv {c0:.3f}/{h0:.3f} at {k0:.2f}x"
    add(tag, pt)
    for r in CHECK_STATIC:
        add(f"static {r:.3f}", {RPF: r})
    for c, h, k in CHECK_DRV:
        add(f"drv {c:.3f}/{h:.3f} at {k:.2f}x", drv(c, h, k))
    for g in CHECK_DETACH["gap"]:
        for r in CHECK_DETACH["rpf"]:
            r = c0 if r is None else r
            add(f"{tag}, detached {g * 100:g}% -> {r:.2f}", {**pt, "pool.detach_gap": g, "pool.detach_rpf": r})
    for d in CHECK_DON:
        add(f"{tag} + {d * 100:g}% donation", {**pt, DON: d})
    for hl in CHECK_HL:
        add(f"{tag}, vol window {hl / 3600:g} h", {**pt, "pool.regime_short_hl": hl})
    return names, cands


# --set ridge: the ridges of f4-drv's four heatmaps (calm x storm, storm x k, calm x k), where the profit-weighted RPF
# stays near 0.45 with the calm RPF below the cliff; each (calm, storm, k)
RIDGE = [(0.33, 0.95, 2.21), (0.316, 0.97, 2.21), (0.342, 0.92, 2.21),  # calm x storm: lower calm, storm up
         (0.369, 0.95, 2.75), (0.369, 0.85, 2.5),  # storm x k: storm up, k up
         (0.33, 0.704, 1.82), (0.277, 0.704, 1.48), (0.226, 0.704, 1.2), (0.20, 0.704, 1.1),  # calm x k: both down
         (0.30, 0.95, 2.0), (0.25, 0.80, 1.5),  # the driver grid's best
         (0.33, 0.95, 2.75), (0.30, 0.95, 2.4), (0.33, 0.85, 2.2)]  # the compensations stacked
RIDGE_STATIC = [0.369, 0.40]


def ridge_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """The point itself, static RPF and the heatmaps' ridge points, on the point's other parameters."""
    names, cands = [], []
    def add(name: str, over: dict) -> None:
        names.append(name)
        cands.append({**base, **OFF, **over})
    c0, h0, k0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"]
    add(f"drv {c0:.3f}/{h0:.3f} at {k0:.2f}x", drv(c0, h0, k0, **windows(base)))
    for r in RIDGE_STATIC:
        add(f"static {r:.3f}", {RPF: r})
    for c, h, k in RIDGE:
        add(f"drv {c:.3f}/{h:.3f} at {k:.2f}x", drv(c, h, k))
    return names, cands


# --set compare: the point (a driver point with its own donation and base fee, as f4-drv-soft searches them) against
# f4-drv's and f4-gm60-8d's best points (their RPF settings, donation and fee; every other parameter the same) and the
# ridge favourite of f4-drv's heatmaps at f4-drv's fee, each read at its own fee (fixed, not solved: own_table)
# each run's pick (chosen.json, finalists.py) where it has one, else its best; the run being compared is skipped (its
# point is the first)
COMPARE_RUNS = ("minmix-ms-y2026-v14-f20w-s0", "minmix-ms-y2026-v14-f20w-s1", "minmix-ms-y2026-v14-f20w-s2", "minmix-ms-y2026-v14-f20w-s3", "minmix-ms-y2026-v14-f25w-s0", "minmix-ms-y2026-v14-f25w-s1", "minmix-ms-y2026-v14-f25w-s2", "minmix-ms-y2026-v14-f25w-s3",
                "minbody-ms-y2026-b85-v14-f20w-s0", "minbody-ms-y2026-b85-v14-f20w-s1", "minbody-ms-y2026-b85-v14-f20w-s2", "minbody-ms-y2026-b85-v14-f20w-s3", "minbody-ms-y2026-b85-v14-f25w-s0", "minbody-ms-y2026-b85-v14-f25w-s1", "minbody-ms-y2026-b85-v14-f25w-s2", "minbody-ms-y2026-b85-v14-f25w-s3",
                "mintail35-ms-y2026-v14-f20w-s0", "mintail35-ms-y2026-v14-f20w-s1", "mintail35-ms-y2026-v14-f20w-s2", "mintail35-ms-y2026-v14-f20w-s3", "mintail35-ms-y2026-v14-f25w-s0", "mintail35-ms-y2026-v14-f25w-s1", "mintail35-ms-y2026-v14-f25w-s2", "mintail35-ms-y2026-v14-f25w-s3",
                "minbody-ms-y2026-b90-v14-f20w-s1", "minbody-ms-y2026-b90-v14-f20w-s2", "minbody-ms-y2026-b90-v14-f20w-s3", "minbody-ms-y2026-b90-v14-f25w-s1", "minbody-ms-y2026-b90-v14-f25w-s2", "minbody-ms-y2026-b90-v14-f25w-s3",
                "mingeo-ms-y2026-v14-f20w-s1", "mingeo-ms-y2026-v14-f20w-s2", "mingeo-ms-y2026-v14-f20w-s3", "mingeo-ms-y2026-v14-f25w-s1", "mingeo-ms-y2026-v14-f25w-s2", "mingeo-ms-y2026-v14-f25w-s3",
                 "minbody-y2026-b90-v14-f4only-f25w", "minbody-y2026-b90-v14-f4only-f20w", "minbody-y2026-b85-v14-f4only-f20w", "minbody-y2026-b85-v8-f4only-f25w", "minbody-y2026-b85-v8-f4only-f20w", "minbody-y2026-b85-v8-f25w", "minbody-y2026-b85-v8-f20w", "minbody-y2026-b85-sq-f25w", "minbody-y2026-b85-sq-f20w", "minbody-y2026-b85-f25w", "minbody-y2026-b85-f20w", "minbody-y2026-f25w", "minbody-y2026-f20w",
                "mintail-y2026-fg75-f25w", "mintail-y2026-fg75-f20w", "mintail-y2026-fg75-f20",
                "mintail-y2026-fg75-f15", "mintail-y2026-fg75", "mintail-y2026-g1", "f4c-drv", "f4-drv", "f4-gm60-8d")
CURRENT_RUN = ""
COMPARE_RIDGE = (0.33, 0.95, 2.21)


def compare_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """The point itself, the other runs' best points and the ridge favourite; FEE_KEY in each is its own fee."""
    names, cands = [], []
    def add(name: str, over: dict) -> None:
        names.append(name)
        o = {k: v for k, v in over.items() if k not in OFF or k in DRV_KEYS}  # OFF's keys stay off unless drv sets them
        cands.append({**base, **OFF, **o})
    c0, h0, k0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"]
    add(f"drv {c0:.3f}/{h0:.3f} at {k0:.2f}x (point)",
        drv(c0, h0, k0, **windows(base)))
    for run in COMPARE_RUNS:
        rd = HERE / "results" / run
        if run == CURRENT_RUN or not (rd / "best.json").exists():  # itself, or a run not there yet
            continue
        rc = json.loads((rd / "config.json").read_text())
        chosen = rd / "chosen.json"
        full = run_candidate(rc, json.loads(chosen.read_text()) if chosen.exists() else point(rd, "best"))
        if chosen.exists() and FEE_KEY in full:  # the pick, with its own (searched) fee
            p, own = full, {DON: full.get(DON, 0.0), FEE_KEY: full[FEE_KEY]}
        else:  # the best, with the fee solved in the search
            b = json.loads((rd / "best.json").read_text())["best"]
            p, own = b["params"], {DON: b["params"].get(DON, 0.0), FEE_KEY: b["fee"]}
        # the run's own settings (its fixed values and dims) over the point's; what it never set is live's (same_keys),
        # not the point's
        mine = {**{k: live_value(k) for k in base if k not in full and k not in OFF and k != FEE_KEY}, **full}
        if "pool.hot_rpf" in p:
            add(f"drv {p[RPF]:.3f}/{p['pool.hot_rpf']:.3f} at {p['pool.regime_hot']:.2f}x ({run})",
                {**mine, **drv(p[RPF], p["pool.hot_rpf"], p["pool.regime_hot"], **own)})
        else:
            add(f"static {p[RPF]:.3f} ({run})", {**mine, RPF: p[RPF], **own})
        if run == "f4-drv":
            c, h, k = COMPARE_RIDGE
            add(f"drv {c:.3f}/{h:.3f} at {k:.2f}x (ridge)", {**mine, **drv(c, h, k, **own)})
    return names, cands


def live_value(key: str) -> float:
    """The live value of an fxopt key of space.PARAMS (the slow half-life in seconds, not the ratio)."""
    from space import DEFAULT_PARAMS
    if key == "policy_params.5":
        return 18000.0
    if key == "pool.hot_donation_apy":  # a run that never set a storm donation rate ran with none (the calm rate)
        return -1.0
    for p in DEFAULT_PARAMS.values():
        if p.key == key and p.name != "slow_ratio":
            return p.live
    raise SystemExit(f"no live value for {key}")


def same_keys(cands: list[dict]) -> list[dict]:
    """Every candidate with the union of their keys, a key one leaves out at its live value (fxopt's mapping axis needs
    the same keys; a run that never set a parameter ran it at live's)."""
    keys = list(dict.fromkeys(k for c in cands for k in c))
    return [{**{k: live_value(k) for k in keys if k not in c}, **c} for c in cands]


# --set years: the per-year runs' best points (results/y<year>, F4 and same-year Generator A of that year) and f4-drv's
# best, each with its own donation and fee: run on each year's held-out paths (SCAN_WINDOW=y<year>), the walk-forward
# check of re-tuning every year
YEAR_RUNS = ("y2024", "y2025", "y2026")


def years_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """The per-year best points that exist, then f4-drv's best; FEE_KEY in each is its own fee."""
    names, cands = [], []
    for run in (*YEAR_RUNS, "f4-drv"):
        f = HERE / "results" / run / "best.json"
        if not f.exists():
            continue
        b = json.loads(f.read_text())["best"]
        p, own = b["params"], {DON: b["params"].get(DON, 0.0), FEE_KEY: b["fee"]}
        names.append(f"drv {p[RPF]:.3f}/{p['pool.hot_rpf']:.3f} at {p['pool.regime_hot']:.2f}x ({run})")
        cands.append({**base, **OFF, **drv(p[RPF], p["pool.hot_rpf"], p["pool.regime_hot"], **own)})
    return names, cands


# a vol_lean point (f4-drv-volfee) with its elasticity replaced: 0 (the gate off: report_lean exactly), 0.01 (the
# control: the fee as at 0 but the arbitrageur's sizing floor at vol_min_fee, as at every e != 0), and stronger gating
VOL_E_KEY = "policy_params.12"
VOLFEE_ES = (0.0, 0.01, 0.5, 1.0)
VOL_MAX_FEE = 0.015  # vol_lean's base_max_fee (gridscan.VOL_LEAN): the sweep stops below it for vol_lean grids


def volfee_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """The vol_lean point, the same with other elasticities, and f4-drv's best (e 0); FEE_KEY in each its own fee."""
    names, cands = [], []
    def add(name: str, over: dict) -> None:
        names.append(name)
        cands.append({**base, **OFF, **over})
    c0, h0, k0, e0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"], base[VOL_E_KEY]
    keep = drv(c0, h0, k0, **windows(base))
    tag = f"drv {c0:.3f}/{h0:.3f} at {k0:.2f}x"
    add(f"{tag}, vol e {e0:+.2f} (point)", keep)
    for e in VOLFEE_ES:
        add(f"{tag}, vol e {e:+.2f}" + {0.0: " (off)", 0.01: " (floor control)"}.get(e, ""), {**keep, VOL_E_KEY: e})
    b = json.loads((HERE / "results" / "f4-drv" / "best.json").read_text())["best"]
    p = b["params"]
    add(f"drv {p[RPF]:.3f}/{p['pool.hot_rpf']:.3f} at {p['pool.regime_hot']:.2f}x (f4-drv)",
        {**drv(p[RPF], p["pool.hot_rpf"], p["pool.regime_hot"]), DON: p.get(DON, 0.0), FEE_KEY: b["fee"], VOL_E_KEY: 0.0})
    return names, cands


# --set fallback: the point with other fallback fees (the fee of every non-corrective swap, of swaps on a report older
# than relax_time, and of liquidity operations; also the cap on the capture fee of a corrective swap), at the point's
# own base fee; that fee is added to the sweep, so the own-fee table reads it exactly (no interpolation)
FALLBACK_KEY = "policy_params.2"
FALLBACKS = (0.005, 0.01, 0.02, 0.03, 0.05, 0.075, 0.10)


def fallback_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """The point, and the same at each of FALLBACKS (never below its base fee); FEE_KEY in each the point's fee."""
    c0, h0, k0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"]
    keep = drv(c0, h0, k0, **windows(base))
    f0 = base[FALLBACK_KEY]
    names, cands = [f"fallback {f0:.2%} (point)"], [{**base, **OFF, **keep}]
    for f in FALLBACKS:
        if f > base.get(FEE_KEY, 0.0) and abs(f - f0) > 1e-4:
            names.append(f"fallback {f:.2%}" + (" (live)" if f == 0.02 else ""))
            cands.append({**base, **OFF, **keep, FALLBACK_KEY: f})
    return names, cands


# --set sweep --param NAME --values a,b,...: the point at other values of one parameter of space.PARAMS (its value
# where the run searched it, else live's), at the point's own base fee, added to the sweep as with --set fallback
SWEEP: tuple[str, list[float]] = ("", [])


def sweep_candidates(base: dict) -> tuple[list[str], list[dict]]:
    from space import PARAMS
    name, values = SWEEP
    par = PARAMS[name]
    c0, h0, k0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"]
    keep = drv(c0, h0, k0, **windows(base))
    v0 = base.get(par.key, par.live)
    names, cands = [f"{name} {v0:.4g} (point)"], [{**base, **OFF, **keep, par.key: v0}]  # every candidate sets it
    for v in values:
        if abs(v / v0 - 1) > 1e-6:
            names.append(f"{name} {v:.4g}" + (" (live)" if abs(v / par.live - 1) < 1e-6 else ""))
            cands.append({**base, **OFF, **keep, par.key: v})
    return names, cands


def static_candidates(base: dict) -> tuple[list[str], list[dict]]:
    """--set static --values r1,r2,...: the point, and the same with the driver off at each static RPF (every other
    setting the point's), at the point's own base fee."""
    c0, h0, k0 = base[RPF], base["pool.hot_rpf"], base["pool.regime_hot"]
    names = [f"drv {c0:.3f}/{h0:.3f} at {k0:.2f}x (point)"]
    cands = [{**base, **OFF, **drv(c0, h0, k0, **windows(base))}]
    for r in SWEEP[1]:
        names.append(f"static {r:.3f}")
        cands.append({**base, **OFF, RPF: r})
    return names, cands


def own_table(npz: Path) -> list[str]:
    """Each candidate read at its own base fee (own_fee; live at 30 bp), whatever its tail risk: the objective, the mask
    statistic against the cap and the secondary metrics, log-linear between sweep fees."""
    from heatmap import OBJ_KEY
    z = np.load(npz, allow_pickle=False)
    names, fees, own = [str(s) for s in z["names"]], list(map(float, z["fees"])), z["own_fee"]
    obj = str(z["objective"])
    at = lambda key, i: at_fee(z[f"cell_{key}"][i], fees, own[i]) if f"cell_{key}" in z.files else np.nan  # noqa: E731
    lv = lambda key: float(z[f"live_{key}"]) * 100 if f"live_{key}" in z.files else np.nan  # noqa: E731
    pf = npz.with_name(npz.stem + "-paths.npz")  # total redemption loss: the share of paths whose highest TRD reaches 1
    tmax = np.load(pf)["trd_max"] if pf.exists() else None
    def loss(i: int, fee: float) -> float:
        if tmax is None:
            return np.nan
        v = tmax[:, i, int(np.argmin(np.abs(np.log(np.asarray(fees)) - np.log(fee))))]
        v = v[np.isfinite(v)]
        return float(np.mean(v >= 1.0)) * 100 if len(v) else np.nan
    lines = ["", f"at each candidate's own base fee (fixed, not solved; live at 30 bp): the objective ({obj}), the mask "
             f"statistic (cap {float(z['cap']) * 100:.1f}%), end>10/20%: paths ending above 10/20% TRD; loss%: paths "
             f"whose redemption value is gone at some point (highest TRD >= 100%, at the sweep fee nearest the own fee)", "",
             f"{'candidate':50s} {'fee bp':>6s} {'objective':>9s} {'mask':>6s} {'gm60':>6s} {'APY':>6s} {'lose60':>6s} "
             f"{'mkt med':>7s} {'mkt p10':>7s} {'wkTRD':>6s} {'end>10%':>7s} {'end>20%':>7s} {'RPF $':>6s} {'loss%':>6s}"]
    for i, s in enumerate(names):
        lines.append(f"{s:50s} {own[i] * 1e4:6.1f} {at(OBJ_KEY[obj], i) * 100:9.2f} {at('q', i) * 100:6.2f} "
                     f"{at('gm60_med', i) * 100:6.2f} {at('apy', i) * 100:6.2f} {at('loss60', i) * 100:6.2f} "
                     f"{at('market_med', i) * 100:7.2f} {at('market_p10', i) * 100:7.2f} {at('trd7_med', i) * 100:6.2f} "
                     f"{at('end10', i) * 100:7.2f} {at('end20', i) * 100:7.2f} "
                     f"{at_fee(z['med_pool_rpf_profit_avg'][i], fees, own[i]):6.3f} {loss(i, own[i]):6.2f}")
    lines.append(f"{'live':50s} {LIVE_FEE * 1e4:6.1f} {lv(OBJ_KEY[obj]):9.2f} "
                 f"{float(z['cap']) / float(z['mask_rel']) * 100:6.2f} {lv('gm60_med'):6.2f} {lv('apy'):6.2f} "
                 f"{lv('loss60'):6.2f} {lv('market_med'):7.2f} {lv('market_p10'):7.2f} {lv('trd7_med'):6.2f} "
                 f"{lv('end10'):7.2f} {lv('end20'):7.2f} {'':6s} {loss(len(names), LIVE_FEE):6.2f}")
    return lines


def kind_of(name: str) -> str:
    return name.split()[0]


def extras(out: Path, ids: list[int], n: int, k: int) -> tuple[dict, np.ndarray]:
    """Per candidate and fee, the median over paths of the driver's metrics (-1, unset, as NaN), and per path the TRD
    left at the end of the window, yb_trd_final [paths, candidates, fees]."""
    acc = {key: [] for key in POOL}
    end = []
    for i in ids:
        z = np.load(out / f"{i:04d}.npz")
        for key in POOL:
            v = z[key].astype(float) if key in z.files else np.full((n, k), np.nan)
            acc[key].append(np.where(v >= 0, v, np.nan))
        end.append(z["yb_trd_final"].astype(float) if "yb_trd_final" in z.files else np.full((n, k), np.nan))
    with np.errstate(invalid="ignore"):
        return {key: np.nanmedian(np.array(v), axis=0) for key, v in acc.items()}, np.array(end)


def report(npz: Path) -> tuple[Path, Path]:
    """The table (.txt) and the figure (.png): each candidate's objective with its fee solved, against static RPF at the
    same profit-weighted RPF, and the share of paths left above 20% TRD at the end of the window."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    z = np.load(npz, allow_pickle=False)
    names = [str(s) for s in z["names"]]
    cands = json.loads(str(z["candidates"]))
    val, fee, rpf = z["value"], z["fee"], z["at_pool_rpf_profit_avg"]
    don = np.array([c.get(DON, 0.0) > 1e-4 for c in cands[:len(names)]])
    st = [i for i, s in enumerate(names) if kind_of(s) == "static" and not don[i] and np.isfinite(val[i])]
    xs, ys = rpf[st], val[st]
    order = np.argsort(xs)
    ref = lambda x: (float(np.interp(x, xs[order], ys[order], left=np.nan, right=np.nan))  # noqa: E731
                     if len(st) else np.nan)  # no static candidate feasible (a tight cap on one tape)
    has_end = "at_end20" in z.files
    live_end = f", {float(z['live_end20']) * 100:.1f}% of paths end above 20% TRD" if has_end else ""
    lines = [f"{npz.stem}: {paths_of(z)}, {int(z['n_paths'])} paths; objective {z['objective']} with the fee solved "
             f"on the mask (cap {float(z['cap']) * 100:.1f}%); live {float(z['live_gm60_adj_med']) * 100:.2f}% "
             f"gm60_adj, {float(z['live_gm60_med']) * 100:.2f}% gm60 at 30 bp{live_end}",
             "vs static: the objective minus static RPF's at the same profit-weighted RPF (interpolated along a curve "
             "with a cliff above RPF 0.42 on F4: read the objective itself); end>10/20%: the share of paths whose TRD "
             "at the end of the window is above 10/20%, at the solved fee", ""]
    has_det = "at_pool_detached_share" in z.files
    head = (f"{'candidate':50s} {'objective':>9s} {'vs static':>9s} {'fee bp':>7s} {'RPF $':>6s} {'RPF t':>6s} "
            f"{'hot':>5s} " + (f"{'det':>5s} " if has_det else "") + f"{'res %':>6s} {'gm60':>6s} {'lose60':>6s} {'mkt med':>7s} {'mkt p10':>7s} {'wkTRD':>6s} "
            + (f"{'end>10%':>7s} {'end>20%':>7s} " if has_end else "") + f"{'rebal':>6s}")
    lines.append(head)
    rows = []
    for i, s in enumerate(names):
        v = val[i]
        d = (v - ref(rpf[i])) * 100 if np.isfinite(v) else np.nan
        rows.append((s, v, d))
        g = lambda key: float(z[f"{key}_at"][i]) if f"{key}_at" in z.files else np.nan  # noqa: E731
        p = lambda key: float(z[f"at_{key}"][i])  # noqa: E731
        lines.append(f"{s:50s} {v * 100:9.2f} {d:9.2f} {fee[i] * 1e4:7.1f} {rpf[i]:6.3f} "
                     f"{p('pool_rpf_eff_avg'):6.3f} {p('pool_regime_closed_share'):5.2f} "
                     + (f"{p('pool_detached_share'):5.2f} " if has_det else "")
                     + f"{p('pool_reserve_avg') * 100:6.3f} {g('gm60_med') * 100:6.2f} {g('loss60') * 100:6.2f} "
                     f"{g('market_med') * 100:7.2f} {g('market_p10') * 100:7.2f} {g('trd7_med') * 100:6.2f} "
                     + (f"{p('end10') * 100:7.2f} {p('end20') * 100:7.2f} " if has_end else "")
                     + f"{p('n_rebalances'):6.0f}")
    best = sorted([r for r in rows if np.isfinite(r[1])], key=lambda r: -r[1])[:12]
    lines += ["", "the twelve highest objectives:"]
    lines += [f"  {s:50s} {v * 100:.2f}%" for s, v, d in best]
    if "own_fee" in z.files and np.isfinite(z["own_fee"]).any():
        lines += own_table(npz)
    txt = npz.with_suffix(".txt")
    txt.write_text("\n".join(lines) + "\n")

    panels = [("value", "objective with the fee solved, %", 100), ("fee", "solved base fee, bp", 1e4)]
    if has_end:
        panels.append(("at_end20", "paths ending above 20% TRD at that fee, %", 100))
    panels.append(("trd7_med_at", "median path's worst-week TRD at that fee, %", 100))
    fig, axes = plt.subplots(1, len(panels), figsize=(6 * len(panels), 5.6))
    marks = {1.5: "o", 2.0: "s", 2.5: "D", 3.0: "^"}
    cmap = plt.get_cmap("viridis")
    hot_lo, hot_hi = 0.5, 0.95
    for ax, (key, label, sc) in zip(axes, panels):
        y = z[key] * sc
        ax.plot(rpf[st][order], y[st][order], "-", color="0.25", lw=2, zorder=3)
        for i, s in enumerate(names):
            c = cands[i]
            if not np.isfinite(val[i]):
                continue
            if kind_of(s) == "static":
                if don[i]:  # static RPF with donation: an open diamond
                    ax.scatter(rpf[i], y[i], marker="D", s=40, facecolor="none", edgecolor="k", lw=1.3, zorder=5)
                continue
            hot = c["pool.hot_rpf"]
            ax.scatter(rpf[i], y[i], marker=marks.get(c["pool.regime_hot"], "o"), s=36,
                       color=cmap((hot - hot_lo) / (hot_hi - hot_lo)),
                       edgecolor="k" if don[i] else ("crimson" if c["pool.reserve"] > 0 else "white"),
                       linewidth=1.6 if don[i] or c["pool.reserve"] > 0 else 0.6, zorder=4)
        ax.set_xlabel("profit-weighted RPF (pool_rpf_profit_avg, median)")
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)
    handles = [Line2D([], [], color="0.25", lw=2, label="static RPF"),
               Line2D([], [], marker="D", ls="", markerfacecolor="none", markeredgecolor="k", label="static + donation")]
    handles += [Line2D([], [], marker=m, ls="", color="0.5", label=f"driver, hot at {t:g}x") for t, m in marks.items()]
    handles += [Line2D([], [], marker="o", ls="", color="0.8", markeredgecolor="crimson", label="with a reserve"),
                Line2D([], [], marker="o", ls="", color="0.8", markeredgecolor="k", label="with donation")]
    handles += [Line2D([], [], marker="o", ls="", color=cmap((h - hot_lo) / (hot_hi - hot_lo)), label=f"hot RPF {h:g}")
                for h in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)]
    axes[0].legend(handles=handles, fontsize=7, loc="best")
    fig.suptitle(f"RPF driver vs static RPF: {paths_of(z)}, {int(z['n_paths'])} paths; every other parameter at "
                 f"{z['at_name']} ({z['describe']})", fontsize=10)
    fig.tight_layout()
    png = npz.with_suffix(".png")
    fig.savefig(png, dpi=110)
    plt.close(fig)
    return txt, png


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--at", default="best")
    ap.add_argument("--source", default="", choices=["", "f4", "gena", "gena2y", "genay"])
    ap.add_argument("--ids", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--workers", type=int, default=80)
    ap.add_argument("--stall", type=float, default=5400.0)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--report", action="store_true", help="only the table and figure from the lean file")
    ap.add_argument("--no-report", action="store_true", help="the lean files only (stress.py collects them)")
    ap.add_argument("--set", default="grid", choices=["grid", "check", "ridge", "compare", "volfee", "years",
                                                      "fallback", "sweep", "static"],
                    help="grid: the driver grid at a static point; check: around a driver point (driver-check[-tag]); "
                         "ridge: the heatmaps' ridge points (driver-ridge[-tag]); compare: the point against the other "
                         "runs' best points, each at its own fee (driver-compare[-tag]); volfee: a vol_lean point with "
                         "other elasticities and f4-drv's best, each at its own fee (driver-volfee[-tag]); years: "
                         "the per-year runs' best points and f4-drv's, each at its own fee (driver-years[-tag]); "
                         "fallback: the point at other fallback fees, at its own base fee (driver-fallback[-tag]); "
                         "sweep: the point at --values of --param, at its own base fee (driver-sweep-<param>[-tag]); "
                         "static: the point with the driver off at --values static RPFs, at its own base fee")
    ap.add_argument("--param", default="", help="with --set sweep: a parameter of space.PARAMS")
    ap.add_argument("--values", default="", help="with --set sweep: its values, comma-separated")
    args = ap.parse_args()
    from optimize import all_ids, days_of, evaluate, summarise
    global CURRENT_RUN
    CURRENT_RUN = args.run
    run = HERE / "results" / args.run
    if args.set in ("sweep", "static"):
        global SWEEP
        SWEEP = (args.param, [float(v) for v in args.values.split(",")])
    sweep_tag = f"-{args.param}" if args.set == "sweep" else ""
    stem = f"driver{'' if args.set == 'grid' else '-' + args.set}{sweep_tag}{'-' + args.tag if args.tag else ''}"
    npz = run / f"{stem}.npz"
    if args.report:
        print(*report(npz))
        return
    cfg = json.loads((run / "config.json").read_text())
    use_bounds(cfg.get("bounds", ""))
    args.source = args.source or cfg["source"]
    args.ids = args.ids or ("all" if args.source == "gena" else "4001-5000")
    dims = cfg["dims"].split(",")
    u0 = point(run, args.at)
    pick = {"grid": candidates, "check": check_candidates, "ridge": ridge_candidates, "compare": compare_candidates,
            "volfee": volfee_candidates, "years": years_candidates, "fallback": fallback_candidates,
            "sweep": sweep_candidates, "static": static_candidates}
    names, cands = pick[args.set](run_candidate(cfg, u0))
    names.append("live")
    cands.append({**run_live(cfg), **OFF, FEE_KEY: LIVE_FEE})
    cands = same_keys(cands)  # e.g. live without the swept parameter, or another run's pick without a newer dim
    # the fee axis sets the base fee: a run that searches it (dims with fee) has it in every candidate, kept as own_fee
    own_fee = np.array([c.pop(FEE_KEY, np.nan) for c in cands], dtype=float)
    # vol_lean (evaluate.policy_of: a candidate sets policy_params.9 or up) rejects base fees above its base_max_fee
    vol = any(k.startswith("policy_params.") and int(k.split(".")[1]) >= 9 for c in cands for k in c)
    fees = [f for f in HEAT_FEES if f <= VOL_MAX_FEE] if vol else HEAT_FEES
    if args.set in ("fallback", "sweep", "static"):  # the point's own fee on the sweep: read exactly
        fees = sorted({*fees, *[float(f) for f in own_fee if np.isfinite(f)]})
    out = run / "eval" / stem
    out.mkdir(parents=True, exist_ok=True)
    gen_file = out / "grid.json"
    gen_file.write_text(json.dumps({"source": args.source, "candidates": cands, "fees": fees}))
    ids = all_ids(args.source, args.ids)
    print(f"{stem}: {len(cands)} candidates x {len(fees)} fees on {len(ids)} paths", flush=True)
    got = evaluate(gen_file, out, ids, args, run / "logs")
    A, T, ext = summarise(out, got, len(cands), len(fees), days_of(args.source))
    pm, E = extras(out, got, len(cands), len(fees))
    np.savez_compressed(run / f"{stem}-paths.npz", ids=np.array(got), trd_adj=A.astype(np.float32),
                        trd7=T.astype(np.float32), trd_final=E.astype(np.float32), fees=np.array(fees),
                        trd_max=np.where(ext["yb_trd_max"] >= 0, ext["yb_trd_max"], np.nan).astype(np.float32))
    with np.errstate(invalid="ignore"):
        ends = {f"end{round(x * 100)}": np.nanmean(np.where(np.isfinite(E), E > x, np.nan), axis=0) for x in END_TRD}
    del E
    q, kind = cfg["mask_q"], cfg.get("mask_stat", "pct")
    agg = aggregates(A, T, ext, q, kind)
    del A, T, ext
    j = fees.index(LIVE_FEE)
    cap = cfg["mask_rel"] * float(agg["q"][-1, j])
    obj = cfg.get("objective", "trd_adj")
    sol = solve(agg, fees, cap, obj)
    n = len(cands) - 1
    at_pool = {f"at_{key}": np.array([at_fee(v[c], fees, sol["fee"][c]) if sol["feasible"][c] else np.nan
                                      for c in range(n)]) for key, v in {**pm, **ends}.items()}
    np.savez_compressed(npz, names=np.array(names[:-1]), candidates=json.dumps(cands), fees=np.array(fees),
                        ids=np.array(got), n_paths=len(got), ids_spec=args.ids, source=args.source,
                        oracle=os.environ.get("SCAN_ORACLE", "binance"), window=os.environ.get("SCAN_WINDOW", "2026"),
                        end=os.environ.get("SCAN_END", "1205"), f4=os.environ.get("SCAN_F4", "cascade"),
                        at_name=args.at, u0=np.array(u0), describe=describe(dims, u0), mask_q=q, mask_stat=kind,
                        mask_rel=cfg["mask_rel"], cap=cap, objective=obj, own_fee=own_fee[:-1],
                        **{f"live_{k}": float(agg[k][-1, j]) for k in ("apr", *SEC)},
                        **{f"cell_{k}": v[:-1].astype(np.float32) for k, v in agg.items()},
                        **{f"med_{k}": v[:-1].astype(np.float32) for k, v in pm.items()},
                        **{f"cell_{k}": v[:-1].astype(np.float32) for k, v in ends.items()},
                        **{f"live_{k}": float(v[-1, j]) for k, v in ends.items()}, **at_pool, **sol)
    shutil.rmtree(out, ignore_errors=True)
    if not args.no_report:
        print(*report(npz))


if __name__ == "__main__":
    main()
