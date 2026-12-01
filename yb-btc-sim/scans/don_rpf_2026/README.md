# Donation APY × RPF scan, cbBTC, 2026

cbBTC with its live parameters, except donation APY and RPF, which are scanned. It runs on the real 2026 tape and on
100 F4 variants of the same year.

- **Window:** 2026-01-01 .. 2026-11-30, 333 days: the part of 2026 that has real prices. crvUSD is fixed at 1.
- **Grid:**
  - `pool.donation_apy` 0.10% .. 2.00% in 0.05% steps (39 values).
  - `pool.reserved_profit_fraction` 0.20 .. 0.60 in 0.01 steps (41 values).
  - That makes 1,599 cells. The live cell (0.55%, 0.45) is on the grid, and every other parameter is live
    (`sim/cbbtc-live-pyth.toml`).
- **Paths:**
  - **id 0, the real tape:** Binance 1 s klines → feed and 12 s tape, as in REPORT.md section 6.
  - **ids 1..100, F4 seeds 1..100:** the two-year continuations from the real price on 2024-11-30 (REPORT.md
    section 6; seeds 1–40 are exactly those paths), cropped to 2026 and rescaled to open at the real 2026-01-01
    price ($87,648). The sub-hour texture comes from 2026's own real hours.

## Windowing check (`verify_window.py`)

![2026 window check](results/verify.png)

- **The crops are the stored paths.** Seeds 1–40 match the stored two-year paths to float32 rounding.
- **Real 2026 sits in the middle of the crops** (55–62nd percentile) on:
  - hourly and daily volatility (44% / 45% against an F4 median of 42%);
  - volatility at 1 h, 4 h, 1 day and 1 week;
  - kurtosis, max drawdown, the largest hourly move and the share of 5 sd hours.
- **Fresh continuations agree.** F4 continued directly from the real price on 2026-01-01 gives the same picture.
- **The real year's fall is at the edge.** Real 2026 fell 32%, at the 5–6th percentile of both sets.
  - The crops fall a median 5%.
  - The fresh continuations fall a median 13%, because they start at the real price, 17% above F4's $75k
    equilibrium.
- **The simulator inputs are aligned.**
  - The tape starts at T0 + 11 s with prices at slot + 0..4 s, and the feed runs every second from T0.
  - The template opens at the first price at T0 − 5 s, and the hourly closes are pinned.
  - The real feed equals the kline cache at probes through the year.
  - The ratio of 12 s to 1 h volatility is 0.96 for the crops against 0.99 real, the same as in the two-year runs.

## Results

101 paths × 1,599 cells, about 160,000 simulated pool-years. It took 12 minutes on four blades (64 evaluators each,
nice 19) and about 11 core-hours, with no failed cells. The cluster build gives bit-identical results to the local
build on paths 0 and 1.

![Yield vs price tracking](results/frontier.png)

*A: every cell's F4 median `yb_apy_par` against the share of the 100 F4 paths whose worst 7-day gap stays within
15%. The lines are the best median yield reachable at each required share, for gap limits of 15%, 20% and 30%; the
star is the live cell. B: yield along RPF at the live donation, F4 band and real 2026. C: the share of paths within
each limit along the same line.*

**The live cell (donation 0.55%, RPF 0.45)**

| | real 2026 | F4: median [10–90%] | real's rank |
| --- | --- | --- | --- |
| `yb_apy_par` (fundamental, annualized) | 4.85% | 5.19% [2.37, 10.35] | 44% |
| worst 7-day gap | 32.3% | 23.2% [7.8, 52.8] | 70% |
| redemption-value drawdown | 17.4% | 9.3% [1.9, 29.2] | 77% |
| F4 paths with gap ≤ 15% / 20% / 30% | real fails all three | 27% / 42% / 67% | |

**Findings**

- **The real 2026 yield is typical, and its stress is on the high side.** Along RPF, the real yield follows the F4
  median closely (panel B). Its gap and drawdown are at the 70–77th percentile of the F4 variants.
- **Yield and price tracking pull in opposite directions.** Yield rises with RPF and falls with donation; the share
  of paths within a gap limit does the reverse. At the live donation, moving RPF from 0.20 to 0.60 takes the F4
  median yield from −1.2% to 9.9%, while the share within 15% falls from 90% to 9%.
- **The frontier.** The best F4 median `yb_apy_par` reachable when at least a given share of paths keeps the gap
  within a limit:

  | required share of paths | gap ≤ 15% | gap ≤ 20% | gap ≤ 30% |
  | --- | --- | --- | --- |
  | 25% | 7.4% | 9.6% | 11.3% |
  | 50% | 2.9% | 4.8% | 10.8% |
  | 75% | 0.2% | 1.2% | 4.4% |
  | 90% | −1.0% | −0.5% | 0.2% |

- **fxopt's 15% mask at 90% confidence leaves no positive yield in this plane.** Only low-RPF cells pass it
  (`results/yb_apy_par-gap15-share90.png`). With the other live parameters fixed, donation and RPF alone cannot
  give both. A looser mask, or changes to other parameters (fees, EMAs, step cap, adjustment step), would be needed.
- **Choosing on the real tape alone lands on an edge again.** With the 15% mask on the real 2026 tape, the best
  cell is donation 1.90%, RPF 0.56: 5.34%, with a real gap of 2.4%. Only 30% of the F4 paths keep that cell within
  15% (median yield 4.77%).

## Run

On the cluster (blade-a2, workspace `~/generator_for_yb_simulations`; the evaluator is built by
`scripts/cluster_build.sh`):

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
uv run --no-sync python scans/don_rpf_2026/run_scan.py --ids 0-100 --dispatch blade-a2,blade-a3 --procs 4 --workers 64
uv run --no-sync python scans/don_rpf_2026/collect.py        # results/raw/<id>/ -> results/scan.npz
```

Each path builds its feed and tape (about 0.35 GB, deleted afterwards), runs the 1,599-cell grid with fxopt in
local mode, and keeps `run.json`, `results.npz` and its hourly path under `results/raw/<id>/`. Finished ids are
skipped on a restart.

## Explore

```sh
uv run python scans/don_rpf_2026/explore.py                  # interactive: metric, statistic, mask sliders, click a cell
uv run python scans/don_rpf_2026/explore.py --save results/yb_apy_par.png --metric yb_apy_par --gap 1500 --share 0.9
```

The mask is fxopt's heatmap mask, applied path by path: a cell passes on a path when its worst 7-day price_scale
gap (`max_7d_rel_price_diff`) is at most the threshold (fxopt's YB heatmaps use 1,500 bps). An optional limit on
the final gap can be added, and `yb_apy_par` also needs `yb_par_valid`. Over the F4 paths:

- a cell is shown when at least the required share of paths pass;
- its value is a statistic (median, mean, p10, p25, p75) over all paths, or over the passing paths only.

Panel C shows the share of paths passing. Panel D shows one cell's distribution over paths against the real value.
