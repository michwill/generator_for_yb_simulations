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
- **The percentile counts the bad paths but not their depth; averaging them moves the optimum to the real tape's.**
  p10 is the APR of about the 10th-worst path, whatever the nine below it lost. The mean of the worst 10% of paths
  (`explore.py --stat worst --pct 10`) peaks at 1.05% / 0.54 at 20%, next to the real tape's best (1.35% / 0.52),
  though it is negative in every cell (−0.94% there, −1.93% at the live cell): in the worst tenth of years YB loses
  money whatever the donation and RPF. Averaging more of the paths brings the corner back: the mean of the worst 25%
  and the plain mean of all 100 peak at 0.10% / 0.60 at 20%. The mean leaves the corner only when incentives cost
  75%/yr or more (1.25% / 0.52), while the real tape's best cell is interior at every rate from 20% up. In most F4
  years the pressure that low donation and high RPF create is cheap at 20% next to the yield it adds; about one path
  in ten looks like the real 2026 map, with a ridge inside the grid.
- **The mask-based pick does worse here.** The real tape's best cell under the 15% mask (1.90% / 0.56) has an F4
  median of 3.74% net and a p10 of −0.43%, both below the live cell.

## Out to RPF 1 and donation 0 (`wide.py`)

The best cells sat at the corner of the first grid, so a second grid goes to the end of both ranges: donation 0 ..
2.00% in 0.05% steps (41) × RPF 0.20 .. 1.00 in 0.025 steps (33), the same 101 paths (`SCAN_GRID=wide`,
`results/scan-wide.npz`). With RPF 1 all profit is reserved for LPs, so only donations fund rebalancing. On the 351
cells shared with the first grid every metric is identical. This run also records `yb_external_growth_eth`: the YB
equity marked at the market price (the pool's balances at the CEX price, less the debt), in BTC. `yb_market_apy` is
its annualised return over holding BTC. Unlike the pressure cost, it charges a pool that lags the price in either
direction.

![Wide grid](results/wide.png)

*A: the net APR at 20% incentives; B: the market-marked APR over BTC. 1: the real tape; 2: the F4 median; 3: the mean of
the worst 10% of F4 paths; 4: along RPF with no donation. Dashed box: the first grid.*

- **The corner stays hot on F4, by both measures.** At donation 0 and RPF 1 the F4 median is 17.0% net at 20% and
  16.9% market-marked (live: 4.2% and 4.0%); the mean is best there too. Rebalancing is where the profit goes:
  with no donation, rebalances fall from about 19,600 a year at RPF 0.20 to 224 at RPF 1 (only rarely does the pool's
  profit beat the LP floor), and `yb_apy_par` rises from −0.5% to 21%.
- **The pressure cost cannot make the corner cold, even on the real tape.** The pressure levels off as the pool runs
  out of crvUSD: about 20% of the YB value in the F4 median and 45% on the real tape at the corner, so at 20% it costs
  at most about 9 pp while the yield keeps rising. The real tape nets 9.7% at the corner, and its best cell moves out
  to 1.95% / 0.875 (11.1%).
- **Marked at the market, the real tape loses at the corner:** −9.4% over BTC, against +4.8% at the live cell. The
  pressure cost understated what 2026 cost there by about 19 pp: it is capped by the debt, while the market loss grows
  with how far the price runs from `price_scale`.
- **The F4 tail agrees, by the market-marked measure.** The mean of the worst 10% of paths is best at 0.40% / 0.25
  (−1.4%), against −8.0% at the live cell and −12.7% at the corner. 17% of the F4 paths do worse at the corner than at
  the live cell, and in the 17 paths where BTC fell more than 20%, a median 6.7 pp worse. The 20% pressure cost misses
  this: its worst-10% mean is best at the corner.
- **Why most F4 years reward not rebalancing.** A pool that does not rebalance holds crvUSD after the price rises and
  BTC after it falls: it sells high and buys low, which pays when the price comes back. The P&L of that exposure
  (`yb_exposure_return`) at the corner is +16% in the F4 median and −8% on the real tape. 2026 trended over weeks:
  its variance ratio is 1.29 at two weeks and 1.46 at 30 days, against F4 medians of 1.06 and 1.14 (the 74th–76th
  percentile). Over 2024-11 .. 2026-11 the real 30-day ratio was 0.96 against F4's 1.13 (REPORT.md section 6), so
  this looks like a trending year rather than F4 lacking trend.

### Paths that look like the real map (`lookalikes.py`)

![F4 paths like the real map](results/lookalikes.png)

*Net APR at 20%. The real map and the 11 F4 paths with a dip at least half as deep as the real one whose valley lies
closest to it; each map has its own colour scale. Bottom: along RPF at the live donation, and the price paths.*

On the wide grid the real map has three bands along RPF: a ridge, a valley above it, and a hot top.

- **About one F4 path in ten shares them.** The score is the deepest dip along RPF at each donation (the smaller of
  the highest values on either side, less the value there), taken as the median over donation. Real 2026 scores
  4.1 pp. 10 F4 paths are at least as deep and 20 at least half as deep; 8 of those 20 have their valley within
  0.10 RPF of the real one on average. Ids 7 and 88 are the closest. Id 60 (BTC −33%) has the cold top: 5.0% at RPF
  0.45, −2.2% in the valley and −1.5% at RPF 1.
- **The valley is where the pressure switches on.** On the real tape at 0.55% donation the pressure is 1% of the YB
  value at RPF 0.40, 16% at 0.50 and 38% at 0.60, then stays near 41%, while `yb_apy_par` rises from 4.0% to 19.2% at
  RPF 1. The net APR goes 3.8% → 0.0% → 9.9%. Across the F4 paths the dip correlates 0.81 with how sharply the
  pressure jumps within 0.1 RPF.
- **Why the percentile maps do not show it.** Each path's valley is a cliff at the RPF where its pool loses track of
  the price, and that RPF differs from path to path: 0.275 to 0.825 at the live donation among the 20 paths with a
  clear dip. At any one RPF only 3–7 of the 100 paths are near their valley. The percentile is taken cell by cell, so
  the boundary is a different path from one cell to the next, and the few paths in their valley barely move it.
  Aligned on their valleys, the 20 paths drop about 5 pp within one RPF step and climb back over the next 0.2; not
  aligned, the cliffs fall in different places and blur. Only the bottom of the distribution keeps a trace: dips of
  2–3 pp at p1–p2, 1 pp at p5, 0.7 pp at p10 and none from p20 up (1.9 pp in the mean of the worst 5%). Even there the
  valley wanders (RPF 0.30–0.75 across donations at p2) instead of tracing a line.

## Run

On the cluster (blade-a2, workspace `~/generator_for_yb_simulations`; the evaluator is built by
`scripts/cluster_build.sh`):

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
scripts/build_pressure_evaluator.sh                          # the evaluator with the yb_pressure_* metrics
uv run --no-sync python scans/don_rpf_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
uv run --no-sync python scans/don_rpf_2026/collect.py        # results/raw/<id>/ -> results/scan.npz
uv run --no-sync python scans/don_rpf_2026/pressure.py       # results/pressure.png and the best-cell table
# the wide grid (to RPF 1 and donation 0): results/raw-wide -> results/scan-wide.npz -> results/wide.png
SCAN_GRID=wide uv run --no-sync python scans/don_rpf_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
SCAN_GRID=wide uv run --no-sync python scans/don_rpf_2026/collect.py
uv run --no-sync python scans/don_rpf_2026/wide.py
uv run --no-sync python scans/don_rpf_2026/lookalikes.py     # results/lookalikes.png
```

The current results come from the second run (with the pressure metrics). blade-b7 hung reading the shared /home
(`results/logs/blade-b7-hung.log` is empty); its 25 paths were rerun on b6, b8 and b9. `SCAN_RAW` sends a run to
another directory, on the remote hosts too.

Each path builds its feed and tape (about 0.35 GB, deleted afterwards), runs the 1,599-cell grid with fxopt in
local mode, and keeps `run.json`, `results.npz` and its hourly path under `results/raw/<id>/`. Finished ids are
skipped on a restart.

## Explore

```sh
uv run python scans/don_rpf_2026/explore.py        # interactive, the wide grid (RPF to 1, donation from 0)
uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par_adj --rate 0.2 --pct 10
uv run python scans/don_rpf_2026/explore.py --save out.png --stat worst --pct 10    # mean of the worst 10% of paths
uv run python scans/don_rpf_2026/explore.py --save out.png --metric yb_apy_par --gap 1500 --share 0.9 --stat median
uv run python scans/don_rpf_2026/explore.py --scan base     # the first grid, RPF 0.20 .. 0.60 in finer steps
```

- **Metric:** the net APR `yb_apy_par_adj` (default), the market-marked APR over BTC `yb_market_apy` (wide grid
  only), `yb_apy_par`, the pressure share (average, maximum) and others.
- **Statistic over the F4 paths**, with x on the slider:
  - the percentile x, the value that x% of the paths fall below (50 = the median, 10 = the 10%-worst level). It
    counts the paths beyond the boundary but not how far beyond;
  - the mean of the worst x% of the paths, which also weighs how bad they are (for the pressure, drawdown and gap
    metrics the worst are the highest values);
  - the mean of all paths.
- **Incentive APR:** the rate r in the net APR (slider 0–150%, default 20%).
- **Mask, optional** (gap threshold 0 = off, the default): fxopt's heatmap mask, applied path by path. A cell passes
  on a path when its worst 7-day price_scale gap (`max_7d_rel_price_diff`) is at most the threshold (fxopt's YB
  heatmaps use 1,500 bps); an optional limit on the final gap can be added. A cell is shown when at least the
  required share of paths pass, and its statistic is over all paths or over the passing ones only.

Panel C shows the share of paths passing; panel D one cell's distribution over paths against the real value, with
the pressure cost for the net APR. With no mask, panel C shows instead the share of paths below zero, the chance
that the year loses money (`results/yb_apy_par_adj-rate20-p10.png`). Panels A and B use jet: low and negative values blue, high red, zero mid-scale.
