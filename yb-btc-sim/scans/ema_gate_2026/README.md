# Price-scale driver scan: fast EMA half-life × trend gate, cbBTC, 2026

cbBTC with its live parameters, except two of the policy's price-scale driver: the fast EMA half-life and the trend
gate. The window, paths and metrics are those of `scans/don_rpf_2026` (see its README: the TRD-discounted APR, the
price-pressure cost, the market-marked APR). The code shared by the scans (windows, paths, runner, collector,
explorer) is in `scans/lib/`; this directory defines its grid in `common.py`.

## The scan and its results

The policy chooses where price_scale should go. It keeps two EMAs of the price:
- **in a range** (the EMAs close together), the target is the fast EMA, which smooths out noise;
- **in a trend** (the EMAs `trend_gate` apart or more), the target is the current price.

A shorter fast half-life or a smaller gate makes the pool follow the price sooner.

The scan covers 2026 on the same 101 paths as `scans/don_rpf_2026` (the real tape and F4 seeds 1–100, cropped to
2026; crvUSD = 1):
- `fast_half_life_s` from 636 to 17,125 s (0.18–4.8 h), 20 values (live 7,200 s; it must stay below the slow
  half-life);
- `trend_gate` from 5.25 to 475 bp, 27 values (live 42 bp);
- both axes in steps of ×2^(1/4), drawn on log scales;
- everything else live: donation 0.55%, RPF 0.45, slow half-life 18,000 s, step cap 30 bp.

The live cell gives the same values as `don_rpf_2026`'s wide grid at its live cell in all 37 metrics, on all 101
paths.

![Fast EMA half-life x trend gate](results/overview.png)

*Rows: A, the APR with TRD and pressure costs at 20%; B, the APR net of the pressure cost; C, marked at the market
over BTC; D, the average gap between price_scale and the price. Columns: the real tape, the F4 median, the mean of the
worst 10% of F4 paths, and a profile along the trend gate at the live fast half-life.*

**`yb_apy_trd_adj` at 20%, selected cells**

| fast half-life / gate | real | F4 median | mean | p10 | worst-10% mean | F4 median gap | real gap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| live, 2.00 h / 42 bp | −0.87% | 2.73% | 2.15% | −4.80% | −10.86% | 4.50% | 9.33% |
| 0.30 h / 6 bp | 3.58% | 2.46% | 2.88% | −0.27% | −3.92% | 2.38% | 3.29% |
| 0.42 h / 18 bp | 4.40% | 2.76% | 2.77% | −0.08% | −5.10% | 3.29% | 0.99% |
| 0.50 h / 10 bp | 3.63% | 2.21% | 2.07% | −1.55% | −7.94% | 3.71% | 2.29% |
| 1.00 h / 21 bp | −1.11% | 2.45% | 1.95% | −2.14% | −9.70% | 4.20% | 7.13% |
| 0.71 h / 119 bp | 5.17% | 2.73% | 2.53% | −1.61% | −8.48% | 4.88% | 3.47% |

- **The driver changes the tail, not the median.** The F4 median is 2.2–3.8% across the whole map. It is a little
  higher with wide gates (3.4% at 1.41 h / 475 bp after 3×3 smoothing, against 2.8% at the live cell), where the pool
  follows less and keeps more yield.
- **Faster following cuts the depegs** (fast half-life up to about 0.5 h, gate up to about 20 bp):
  - the median gap drops from 4.5% to 2.4–3.3%;
  - p10 rises from −4.8% to about 0;
  - the worst-10% mean improves from −10.9% to −4 to −5% at single cells, −6.3% after 3×3 smoothing (live
    −9.5% smoothed).

  The price is a slightly lower typical year: `yb_apy_par` 4.5% against 5.2% live, from more rebalancing. At
  0.42 h / 18 bp, 64–73% of the paths do a little worse than at the live cell, by a median 0.6–0.7 pp, while the
  worst ones do much better.
- **The real 2026 tape gains most:**
  - in that corner it nets 3.6–4.4% against −0.9% live, with an average gap of 1–3% against 9.3%;
  - its 3×3-smoothed best is 0.71 h / 9 bp (4.2%).

  Its map is noisy from cell to cell: 0.71 h / 21 bp gives −1.5% and 0.71 h / 119 bp gives 5.2%. One tape's
  outcome turns on whether the pool gets stuck in a single episode (REPORT.md section 6).
- **The trend gate alone, at the live 2 h, does less.** The worst-10% mean is −6 to −9% at gates of 5–25 bp, against
  −10.9% at 42 bp, and the median does not move. Most of the gain needs the shorter fast half-life too.

## Run

On the cluster (blade-a2, workspace `~/generator_for_yb_simulations`; the evaluator is built by
`scripts/build_pressure_evaluator.sh`, as for `don_rpf_2026`):

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
.venv/bin/python scans/ema_gate_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
uv run --no-sync python scans/ema_gate_2026/collect.py       # results/raw/<id>/ -> results/scan.npz, results/paths.npz
uv run --no-sync python scans/ema_gate_2026/overview.py      # results/overview.png and the tables
# from 2025-01-01 (698 days): results/raw-2025-26 -> results/scan-2025-26.npz -> results/overview-2025-26.png
SCAN_WINDOW=2025-26 .venv/bin/python scans/ema_gate_2026/run_scan.py --ids 0-100 --dispatch ...
```

Each path takes about 30 s on a blade (540 cells, 16 evaluators).

## Explore

```sh
uv run python scans/ema_gate_2026/explore.py                 # interactive; click a cell to inspect it
uv run python scans/ema_gate_2026/explore.py --stat worst --pct 10   # the mean of the worst 10% of F4 paths
uv run python scans/ema_gate_2026/explore.py --save out.png --metric yb_apy_par_adj
```

The explorer is `don_rpf_2026`'s (`scans/lib/explorer.py`): the same metrics, statistics, incentive rate and mask,
with both axes on log scales here. The star is the live cell, 2 h / 42 bp.
