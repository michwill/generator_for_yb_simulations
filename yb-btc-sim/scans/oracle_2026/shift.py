"""Is there an up/down asymmetry in how the pool responds to an oracle shift, on clean paths? The live policy on the 101
paths (real 2026 tape and F4 seeds 1-100; one BTC/USD series for trades and oracle, crvUSD = 1), each run as it is and
mirrored (2 ln p0 - ln p), with the oracle feed shifted by 0, +-3, +-6 bp (a diagnostic; run_scan.py, collect.py).

If the system (pool, YieldBasis, policy) responded to a fall as it does to the same rise, every path at shift +x would
behave as its mirror at shift -x. So:
  effect     metric(shift x) - metric(no shift), per path, as is and mirrored
  symmetry   metric(path, x) - metric(mirror, -x): zero for a symmetric system, whatever the path's direction
  pooled     the effect of x averaged over the paths and their mirrors, which cancels the paths' directions: a
             difference between +x and -x there is the system's own asymmetry
Writes results/shift.png and prints the tables.

usage: uv run python scans/oracle_2026/shift.py
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import GEN, INK, INK2, MUTED, REAL  # noqa: E402

R = HERE / "results"
SHIFTS = [-6, -3, 0, 3, 6]
DAYS = 7992 / 24


def name(x, mirror):
    return ("scan" + ("" if x == 0 else f"-shift{x:+d}") + ("-mirror" if mirror else "") + ".npz")


def metrics(z):
    g = lambda k: z[k][:, 0, 0].astype(float)  # noqa: E731
    par = g("yb_apy_par")
    trd = np.expm1(np.log1p(par) + g("yb_trd_log_avg") * 365 / DAYS - 0.2 * g("yb_pressure_frac_avg"))
    return {"avg gap": g("avg_rel_price_diff") * 100, "TRD+pressure": trd * 100, "yb_apy_par": par * 100,
            "max drawdown": g("yb_external_max_drawdown_hourly") * 100, "depeg": (g("max_7d_rel_price_diff") > 0.15) * 100.0,
            "LP APY": g("apy") * 100, "rebalances": g("n_rebalances")}


def main():
    M, ids = {}, None
    for mirror in (False, True):
        for x in SHIFTS:
            z = np.load(R / name(x, mirror))
            assert ids is None or np.array_equal(z["ids"], ids), name(x, mirror)
            ids = z["ids"]
            assert (z["status"] == 0).all()
            M[x, mirror] = metrics(z)
    assert list(ids) == list(range(101))
    lp = np.load(R / "paths.npz")["logp"]
    ret = lp[:, -1] - lp[:, 0]  # log return of each path as is (the mirror's is minus this)
    f4 = slice(1, None)
    keys = ["avg gap", "TRD+pressure", "yb_apy_par", "max drawdown", "depeg", "LP APY", "rebalances"]
    unit = {"rebalances": ""}

    print("No shift, F4 paths (median; depeg: share of paths with a 7-day gap above 15%):")
    for mirror in (False, True):
        m = M[0, mirror]
        print(f"  {'mirrored' if mirror else 'as is':9s} " + "  ".join(
            f"{k} {np.mean(m[k][f4]) if k == 'depeg' else np.median(m[k][f4]):.2f}{unit.get(k, '%')}" for k in keys))
    print(f"  F4 paths that fall over 2026: {np.mean(ret[f4] < 0):.0%} as is, {np.mean(ret[f4] > 0):.0%} mirrored")

    print("\nEffect of the shift, metric(x) - metric(0) over the F4 paths: median [mean]")
    print(f"  {'':9s} {'shift':>6s} " + " ".join(f"{k:>18s}" for k in keys))
    for mirror in (False, True, None):
        for x in (-6, -3, 3, 6):
            if mirror is None:  # pooled: the paths and their mirrors
                d = {k: np.concatenate([M[x, False][k][f4] - M[0, False][k][f4], M[x, True][k][f4] - M[0, True][k][f4]])
                     for k in keys}
                lab = "pooled"
            else:
                d = {k: M[x, mirror][k][f4] - M[0, mirror][k][f4] for k in keys}
                lab = "mirrored" if mirror else "as is"
            print(f"  {lab:9s} {x:+5d}  " + " ".join(f"{np.median(d[k]):+8.2f} [{np.mean(d[k]):+7.2f}]" for k in keys))
        print()

    print("Symmetry: metric(path, x) - metric(mirror, -x) over the F4 paths: median [mean], and the median |difference|")
    print(f"  {'shift':>6s} " + " ".join(f"{k:>26s}" for k in keys))
    for x in SHIFTS:
        d = {k: M[x, False][k][f4] - M[-x, True][k][f4] for k in keys}
        print(f"  {x:+5d}  " + " ".join(f"{np.median(d[k]):+8.2f} [{np.mean(d[k]):+7.2f}] |{np.median(np.abs(d[k])):6.2f}|"
                                        for k in keys))
    sd = {k: np.median(np.abs(M[6, False][k][f4] - M[0, False][k][f4])) for k in keys}
    print("  for scale, the median |effect| of +6 bp as is: " + "  ".join(f"{k} {v:.2f}" for k, v in sd.items()))

    # direction: does the gain of a report below (vs above) follow the path's direction?
    print("\nDirection: gain of -6 over +6 bp in average gap (pp, positive = below is better) against the path's return")
    for mirror in (False, True):
        r = -ret[f4] if mirror else ret[f4]
        gain = M[6, mirror]["avg gap"][f4] - M[-6, mirror]["avg gap"][f4]
        fall, rise = r < 0, r > 0
        print(f"  {'mirrored' if mirror else 'as is':9s} falling paths: median {np.median(gain[fall]):+.2f} "
              f"(below better on {np.mean(gain[fall] > 0):.0%}), rising paths: median {np.median(gain[rise]):+.2f} "
              f"(below better on {np.mean(gain[rise] > 0):.0%}); rank correlation with the return "
              f"{np.corrcoef(np.argsort(np.argsort(r)), np.argsort(np.argsort(gain)))[0, 1]:+.2f}")
    print("\nReal 2026 tape (path 0):")
    for mirror in (False, True):
        print(f"  {'mirrored' if mirror else 'as is':9s} " + "  ".join(
            f"{x:+d}: gap {M[x, mirror]['avg gap'][0]:.2f}%" for x in SHIFTS))

    # figure: the gain of -6 over +6 bp against the path's return, as is and mirrored; and the symmetry scatter
    fig, ax = plt.subplots(1, 2, figsize=(12.5, 5.2))
    for mirror, color, lab in ((False, GEN, "F4 paths as they are"), (True, INK2, "the same paths mirrored")):
        r = -ret[f4] if mirror else ret[f4]
        gain = M[6, mirror]["avg gap"][f4] - M[-6, mirror]["avg gap"][f4]
        ax[0].scatter(np.expm1(r) * 100, gain, s=16, color=color, alpha=0.75, label=lab, edgecolors="white", linewidths=0.4)
    for mirror, marker in ((False, "o"), (True, "s")):
        r0 = -ret[0] if mirror else ret[0]
        ax[0].scatter(np.expm1(r0) * 100, M[6, mirror]["avg gap"][0] - M[-6, mirror]["avg gap"][0], s=46, marker=marker,
                      color=REAL, edgecolors="white", linewidths=0.6,
                      label="real 2026" + (" mirrored" if mirror else ""), zorder=3)
    ax[0].axhline(0, color=MUTED, lw=1)
    ax[0].axvline(0, color=MUTED, lw=1)
    ax[0].set_xlabel("the path's change over 2026 (%)")
    ax[0].set_ylabel("average gap at +6 bp minus at −6 bp (pp)")
    ax[0].set_title("Which shift tracks better: above zero, the report below the market", fontsize=10, color=INK, loc="left")
    ax[0].legend(frameon=False, fontsize=8.5)
    a, b = M[6, False]["avg gap"][f4], M[-6, True]["avg gap"][f4]
    c, d = M[0, False]["avg gap"][f4], M[0, True]["avg gap"][f4]
    ax[1].scatter(c, d, s=16, color=MUTED, label="no shift: path vs its mirror", edgecolors="white", linewidths=0.4)
    ax[1].scatter(a, b, s=16, color=GEN, alpha=0.8, label="path at +6 bp vs its mirror at −6 bp", edgecolors="white",
                  linewidths=0.4)
    hi = max(a.max(), b.max(), c.max(), d.max()) * 1.05
    ax[1].plot([0, hi], [0, hi], color=INK2, lw=1)
    ax[1].set_xlim(0, hi)
    ax[1].set_ylim(0, hi)
    ax[1].set_xlabel("average gap, path as is (%)")
    ax[1].set_ylabel("average gap, mirrored with the shift reversed (%)")
    ax[1].set_title("Symmetry: on the line, a fall is handled as the same rise", fontsize=10, color=INK, loc="left")
    ax[1].legend(frameon=False, fontsize=8.5)
    for a_ in ax:
        a_.spines[["top", "right"]].set_visible(False)
        a_.tick_params(colors=INK2, labelsize=8.5)
    fig.suptitle("Oracle shift on clean paths (live policy, 2026, 100 F4 paths and the real tape; one BTC/USD series)",
                 fontsize=11, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(R / "shift.png", dpi=130)
    print("\nwrote", R / "shift.png")


if __name__ == "__main__":
    main()
