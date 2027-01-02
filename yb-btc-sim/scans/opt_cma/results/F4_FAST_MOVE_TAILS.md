# Fast-move tails by volatility regime (v19.2, 2027-01-02)

From the YieldBasis side. Script: `forecast_tails.py` (kit loader, conditioned exactly as the walk-forward conditions:
the last 4 years of real hourly prices, `infer_state_from_history`, base seed 1). Output:
`results/v19.2-forecast-tails.txt` (427 cuts) and `results/v19.2-tails-2023-02-22.txt` (one cut, 2,000 paths).

**In short:** averaged over all cuts, v19.2's probabilities of big fast moves are about right (real / predicted
0.7 - 1.1). But they depend on the volatility regime at the cut much more steeply than the real tape does. After calm
30 days, fast 20% moves come ~2-3x more often than the continuations say; after volatile 30 days, ~1.5-2x less often.
Many of the walk-forward's decisions - re-attachments and settings tuned for yield - are made in calm or moderate
regimes, so the under-forecast is the side that costs us most.

## Why it matters to us

Our walk-forward scores each candidate setting on the decision's continuations, including the share of paths on which
the pool ends up stuck away from the price. At the 2023-02-22 re-attachment (cut 2023-02-21 10:00 UTC, settings in
force from 02-22 10:00) the continuations saw little stranding risk (~3% for the live settings), so the search took
a setting tuned for yield. Sixteen days later the SVB V came: -18.6% to 03-10, then +32% from the low within 21
days, with a 29% 3-day rise. One of our test runs stranded on it for the rest of 2023 - 2024. A stranding check
can only weigh the scenarios the continuations contain, and this one was almost absent:

| from 2023-02-22 10:00 (prior 30-day vol 46%) | real | v19.2: share of paths at least as big |
|---|---|---|
| largest 3-day rise (30 days) | +29.1% | 0.45% |
| largest fall within 21 days | -18.6% | 1.30% |
| rise after a 10% fall, within 30 days (the V) | +46.0% | 0.10% |
| event: a 3-day rise of 20%+ | yes | 2.2% |
| event: a 15%+ fall within 21 days | yes | 3.6% |

(v18.9, checked on the YieldBasis side with the same seeds: 3-4x thinner still.)

## The systematic check: 427 weekly cuts, 2018-09 - 2026-11, 100 continuations each

Per event: the mean predicted probability over the cuts against the share of cuts at which the real tape did it,
by the cut's prior 30-day realised volatility (terciles over the cuts). `xN` = real / predicted.

| event (30 days after the cut; dd15 / ru20: 21 days) | all cuts | calm: vol < 46% | 46 - 61% | volatile: >= 61% |
|---|---|---|---|---|
| rise3_10: a 3-day rise of 10%+ | 61.9% vs 55.5% x0.9 | 39.1% vs 43.7% x1.1 | 65.4% vs 51.7% x0.8 | 81.1% vs 71.1% x0.9 |
| **rise3_20: a 3-day rise of 20%+** | 13.6% vs 14.3% x1.1 | **3.7% vs 12.0% x3.3** | 10.0% vs 11.2% x1.1 | 27.1% vs 19.7% x0.7 |
| fall3_10: a 3-day fall of 10%+ | 46.9% vs 52.0% x1.1 | 23.0% vs 32.4% x1.4 | 46.0% vs 53.8% x1.2 | 71.6% vs 69.7% x1.0 |
| **fall3_20: a 3-day fall of 20%+** | 11.8% vs 8.0% x0.7 | **3.1% vs 5.6% x1.8** | 9.1% vs 7.7% x0.8 | **23.3% vs 10.6% x0.5** |
| dd15: a 15%+ fall within 21 days | 20.5% vs 18.0% x0.9 | 8.8% vs 12.0% x1.4 | 18.9% vs 20.3% x1.1 | **33.8% vs 21.8% x0.6** |
| ru20: a 20%+ rise within 21 days | 23.1% vs 18.5% x0.8 | 13.3% vs 20.4% x1.5 | **23.7% vs 12.6% x0.5** | 32.3% vs 22.5% x0.7 |
| v: a 10%+ fall then a 20%+ rise from the low | 19.2% vs 14.3% x0.7 | 7.4% vs 2.8% x0.4 | 17.2% vs 12.6% x0.7 | 33.0% vs 27.5% x0.8 |

The real shares' uncertainty is sizeable: the cuts' 30-day windows overlap, so each tercile has ~33 independent
windows (binomial standard errors ~3-9 points, in the results file). The pattern is consistent across events, though:
calm regimes under-forecast (rise3_20, fall3_20, dd15, ru20, fall3_10: x1.4 - 3.3), volatile regimes over-forecast
(fall3_20 x0.5, dd15 x0.6, rise3_20 / ru20 x0.7). The one exception is the V, over-forecast in every regime (x0.4 -
0.8) - the continuations bounce back from falls more often than the tape did, except in 2021 and 2024 (by year in the
results file).

By year (rise3_20): under-forecast in 2019 (20.0% vs 34.6%), 2023 (4.0% vs 9.6%) and 2026 (2.3% vs 9.1%),
over-forecast in 2021 (30.8% vs 17.3%) and 2025 (3.9% vs 0.0%) - the same regime pattern, year by year.

The walk-forward point above is an extreme case of the calm side: 2.2% predicted for a 3-day 20% rise where calm and
moderate cuts saw it 11-12% of the time, and its prior volatility (46%) sits right at the calm tercile's edge.

## What would help

- **Make fast big moves less dependent on the preceding volatility.** The size and frequency of 3-day 20% moves and
  15-20% three-week drawdowns / rallies scale with the recent regime about twice as steeply as they should. One way: a
  component of fast moves whose intensity does not scale (or scales weakly) with recent realised volatility - breaks
  out of calm - with the volatile regimes' own fast moves toned down so that the all-cuts averages, which are right
  now, stay right.
- **Targets:** the table's real columns, especially the calm tercile: rise3_20 ~12% (now 3.7%), fall3_20 ~5-6% (3.1%),
  dd15 ~12% (8.8%), ru20 ~20% (13.3%); and the volatile tercile: fall3_20 ~11% (23.3%), dd15 ~22% (33.8%).
- **Keep:** the all-cuts averages, the 10% 3-day move rates (roughly right in every regime), and v19.2's month-3 and
  bounce calibration (V19_2_REVIEW.md).
- Lower priority: the V (a 10% fall followed by a 20% rebound) comes out too often everywhere; the rebound from falls
  may be too reliable.

## Running it

    uv run --with numpy --with scipy python forecast_tails.py --gen adapters/synont --calib --n 100 --procs 14 --out results/vX-forecast-tails.txt   # ~3 min on 14 cores
    uv run --with numpy --with scipy python forecast_tails.py --gen adapters/synont --point 2023-02-21T10 --offset-h 24 --n 2000 --out results/vX-tails-2023-02-22.txt   # ~1 min

`--step` (days between cuts, 7), `--from` / `--to` (2018-09-01 .. 2026-11-01; a cut needs 30 days of real data after
it). The regime terciles are over the cuts of the run, so runs with the same cuts are directly comparable.
