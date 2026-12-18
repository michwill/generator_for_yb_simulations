"""The worst-week TRD of every test path against its percentile, for the smooth-floor picks at each score target (1.5-5%)
and live (user request, 2026-12-19), on the untouched test set (F4 v15 30001-32000, test-set/floors/f4-trd7.npz, each
pick at its own fee). Left: all paths; right: the worst 10%. The legend gives each pick's net yield and mixed metric
there (test-set/floors/summary.log). Writes results/trd7-percentile-targets-v15.png.

    cd yb-btc-sim && uv run python scans/opt_cma/results/trd7_percentile_targets.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
INK, INK2, GRID, BAND = "#191919", "#666666", "#e4e3df", "#f3f2ef"
RAMP = ["#a9c8ec", "#86b0e2", "#6497d6", "#437dc6", "#2b63ad", "#1b4a8c", "#0e3266"]  # light -> dark as the target rises
LIVE = "#e8772e"
TARGETS = ["1.5%", "2%", "2.5%", "3%", "3.5%", "4%", "5%"]


def test_rows() -> dict:
    """name -> (net, mixed) from the F4 section of the test-set summary."""
    rows, on = {}, False
    for line in (HERE / "test-set" / "floors" / "summary.log").read_text().splitlines():
        if line.startswith("F4 v15"):
            on = True
            continue
        if on and line.startswith("Gen A"):
            break
        tok = line.split()
        if on and "|" in tok and tok[tok.index("|") - 3].endswith("%"):
            k = tok.index("|")
            rows[line[:40].strip()] = (float(tok[k - 3].rstrip("%")), float(tok[k - 2].rstrip("%")))
    return rows


def main() -> None:
    z = np.load(HERE / "test-set" / "floors" / "f4-trd7.npz")
    names = [str(x) for x in z["names"]]
    T = z["trd7"].astype(float) * 100
    rows = test_rows()
    series = [(f"target {t}: {names[i].split(' (')[0]}", i, RAMP[i]) for i, t in enumerate(TARGETS)]
    series.append(("live, 30 bp", names.index("live (30 bp)"), LIVE))
    n = T.shape[0]
    x = (np.arange(n) + 0.5) / n * 100
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 6.4), gridspec_kw={"width_ratios": [1.6, 1], "wspace": 0.16})
    for ax, (x0, y1) in ((a1, (0, 60)), (a2, (90, 160))):
        ax.axvspan(max(x0, 65), 100, color=BAND, lw=0, zorder=0)
        for label, i, col in series:
            net, mix = rows.get(names[i][:40].strip(), (np.nan, np.nan))
            lab = f"{label}  (net {net:.1f}%, mixed {mix:.1f}%)"
            ax.plot(x, np.sort(T[:, i]), color=col, lw=2.2 if col == LIVE else 1.8, label=lab, zorder=3)
        ax.set_xlim(x0, 100)
        ax.set_ylim(0, y1)
        ax.grid(color=GRID, lw=0.8, zorder=0)
        ax.tick_params(colors=INK2, labelsize=9)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
        ax.set_xlabel("percentile of paths, sorted from the mildest to the worst", fontsize=10, color=INK2)
    a1.text(65.8, 58.5, "worst 35% of paths", fontsize=9, color=INK2, va="top")
    a1.set_ylabel("worst-week TRD over the year, %", fontsize=10, color=INK2)
    a2.set_title("the worst 10% of paths", fontsize=10, color=INK2, loc="left")
    leg = a1.legend(loc="upper left", fontsize=8.8, frameon=False, labelcolor=INK, handlelength=2.2)
    for t in leg.get_texts():
        t.set_color(INK)
    fig.suptitle("Worst-week redemption discount by path percentile at each score target (smooth floor): the targets bunch "
                 "together, a little higher in the body as the target rises, mixed in the tail; live far above\nuntouched test set, F4 v15 paths 30001-32000 (2000), each pick "
                 "at its own fee; net yield and mixed metric on the same paths", x=0.06, ha="left", fontsize=11.5,
                 color=INK, y=0.995)
    out = HERE / "trd7-percentile-targets-v15.png"
    fig.savefig(out, dpi=130, bbox_inches="tight")
    print(out)
    for label, i, _ in series:
        w = np.sort(T[:, i])
        print(f"{label:28s} median {w[n // 2]:5.1f}  90th {w[int(.9 * n)]:5.1f}  99th {w[int(.99 * n)]:5.1f}  worst {w[-1]:6.1f}")


if __name__ == "__main__":
    main()
