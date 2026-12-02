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

## Price pressure: the APR net of incentives (`pressure.py`)

Instead of a mask, the cost of poor price tracking can be charged to the APR. The YB position puts pressure on crvUSD
when its debt exceeds the crvUSD in the pool: that crvUSD was borrowed into the pool and has left it. The protocol pays
incentives on that amount, about 20% APR, and nothing while the pool holds more crvUSD than the debt.

- **Measured in the simulator.** A patch to the harness (`patches/harness-yb-pressure.patch`, built by
  `scripts/build_pressure_evaluator.sh` into a separate evaluator; the curve-fx-sim checkout is untouched) records
  P = max(debt − crvUSD in the pool, 0) every hour, as a share of the YB position's fundamental value (the value
  behind `yb_apy_par`). New metrics: `yb_pressure_frac_avg` and `_max` (that share, time average and maximum),
  `yb_pressure_usd_avg` (P in crvUSD), `yb_pressure_time_share` (time with P > 0) and `yb_pressure_signed_frac_avg`.
  The patch only adds metrics: all 27 metrics of the first scan are identical in all 161,499 cell-runs.
- **Net APR.** Incentives at rate r on P lower YB's continuous growth rate by r·P/V at each moment, so over the year
  `yb_apy_par_adj = expm1(log1p(yb_apy_par) − r · yb_pressure_frac_avg)`. This includes the lost compounding on
  what is paid out. It is an overlay: the run itself pays nothing.

![YB APR net of the price-pressure cost](results/pressure.png)

*No mask; incentives at 20%. A–C: the net APR on the real tape, the F4 median, and the F4 p10 (10% of paths below).
Circle: the best cell; star: the live cell. D: along RPF at the live donation, before and after the cost.*

**The live cell (0.55%, 0.45) at 20%**

| | real 2026 | F4: median [10–90%] |
| --- | --- | --- |
| pressure, average share of the YB value | 13.9% (84th percentile) | 2.4% [0.6, 19.8] |
| `yb_apy_par` | 4.85% | 5.19% |
| net of incentives | 1.97% | 4.18% (p10 0.89%) |
| cost | 2.88 pp | median 0.52 pp, p90 4.17 pp |

**Best cells of the net APR over the F4 paths, no mask** (`pressure.py` prints the full table)

| incentive rate | median: best cell | median | p10: best cell | p10 | live: median / p10 |
| --- | --- | --- | --- | --- | --- |
| 0% | 0.10% / 0.60 | 11.33% | 0.10% / 0.60 | 6.79% | 5.19% / 2.37% |
| 10% | 0.10% / 0.60 | 10.33% | 0.10% / 0.60 | 4.95% | 4.49% / 1.40% |
| 20% | 0.10% / 0.60 | 9.00% | 0.45% / 0.58 | 2.44% | 4.18% / 0.89% |
| 30% | 0.10% / 0.60 | 8.14% | 0.65% / 0.57 | 0.45% | 3.91% / −0.54% |

- **The cost is small in most years and large in falling ones.** Pressure builds when BTC falls and the pool lags:
  debt then exceeds the crvUSD left in the pool. At 0.10% / 0.60 the cost is a median 6.5 pp in the 17 paths where
  BTC fell more than 20%, against 1.5 pp in the 38 where it rose. The median cost understates the risk; the low
  percentiles show it.
- **Real 2026 is such a year.** BTC fell 31.5%, and the real tape's pressure is at the 84th–93rd percentile of the F4
  paths in these cells. At 0.10% / 0.60 its APR drops from 9.47% to 0.85% net; at the live cell from 4.85% to 1.97%.
- **The median net APR favours the corner of the grid** (lowest donation, highest RPF), and it is still rising at the
  edge: 8.71% at RPF 0.59, 9.00% at 0.60. The grid needs to extend past RPF 0.60 and below 0.10% donation to find the
  peak. Against the live cell it is +3.5 to +4.7 pp (bootstrap 90% interval over paths excludes zero).
- **The 10%-worst level moves the optimum inward as incentives get dearer,** to 0.45% / 0.58 at 20% and
  0.65% / 0.57 at 30%. With 100 paths it is noisy: p10 rests on about 10 paths. At 20% the best cells beat the live
  cell's p10 by about 1.5 pp, but the bootstrap 90% interval includes zero (the improvement is positive in 76–90% of
  resamples), and the best cell wanders over donation 0.10–0.65%, RPF 0.50–0.60. More paths would pin it down.
- **The mask-based pick does worse here.** The real tape's best cell under the 15% mask (1.90% / 0.56) has an F4
  median of 3.74% net and a p10 of −0.43%, both below the live cell.

## Run

On the cluster (blade-a2, workspace `~/generator_for_yb_simulations`; the evaluator is built by
`scripts/cluster_build.sh`):

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
scripts/build_pressure_evaluator.sh                          # the evaluator with the yb_pressure_* metrics
uv run --no-sync python scans/don_rpf_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
uv run --no-sync python scans/don_rpf_2026/collect.py        # results/raw/<id>/ -> results/scan.npz
uv run --no-sync python scans/don_rpf_2026/pressure.py       # results/pressure.png and the best-cell table
```

The current results come from the second run (with the pressure metrics). blade-b7 hung reading the shared /home
(`results/logs/blade-b7-hung.log` is empty); its 25 paths were rerun on b6, b8 and b9. `SCAN_RAW` sends a run to
another directory, on the remote hosts too.

Each path builds its feed and tape (about 0.35 GB, deleted afterwards), runs the 1,599-cell grid with fxopt in
local mode, and keeps `run.json`, `results.npz` and its hourly path under `results/raw/<id>/`. Finished ids are
skipped on a restart.

## Explore

```sh
uv run python scans/don_rpf_2026/explore.py        # interactive: net APR, percentile, incentive rate, optional mask
uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par_adj --rate 0.2 --pct 10
uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par --gap 1500 --share 0.9 --stat median
```

- **Metric:** the net APR `yb_apy_par_adj` (default), `yb_apy_par`, the pressure share (average, maximum) and others.
- **Statistic over the F4 paths:** the percentile x, the value that x% of the paths fall below (slider; 50 = the
  median, 10 = the 10%-worst level), or the mean.
- **Incentive APR:** the rate r in the net APR (slider, default 20%).
- **Mask, optional** (gap threshold 0 = off, the default): fxopt's heatmap mask, applied path by path. A cell passes
  on a path when its worst 7-day price_scale gap (`max_7d_rel_price_diff`) is at most the threshold (fxopt's YB
  heatmaps use 1,500 bps); an optional limit on the final gap can be added. A cell is shown when at least the
  required share of paths pass, and its statistic is over all paths or over the passing ones only.

Panel C shows the share of paths passing; panel D one cell's distribution over paths against the real value, with
the pressure cost for the net APR. With no mask, panel C shows instead the share of paths below zero, the chance
that the year loses money (`results/yb_apy_par_adj-rate20-p10.png`). Panels A and B use jet: low and negative values blue, high red, zero mid-scale.
