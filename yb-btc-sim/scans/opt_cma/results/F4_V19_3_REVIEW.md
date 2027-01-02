# v19.3 review from the YieldBasis side (2027-01-02, container ce0e2ae)

Same scripts and cuts as V19_2_REVIEW.md, plus `forecast_tails.py` (FAST_MOVE_TAILS.md). Results in
`results/v19.3-forecast-*.txt` and `results/v19.3-tails-2023-02-22.txt`. Percentiles are the calibration test
(calibrated: mean 50%, 10% / 10% outside 10-90); counts and probabilities as real / F4.

## Summary

**The regime fix worked.** The fast-move tails are no longer much steeper across volatility regimes than the real tape:
calm-regime 20% moves went from ~2-3x under-forecast to within ~1.5x, the volatile-regime over-forecast is gone, and
the all-cuts averages stayed right. Nothing that v19.2 fixed regressed badly. Two things remain: **the far tail** (an
SVB-sized move - a 29% 3-day rise, a 40%+ rebound right after an 18% fall - is still 10-20x rarer than history says
from a calm / moderate start), and **fast detachments came back a little** (real / F4 0.84 -> 0.78, the first one
earlier).

## The fast-move tails by regime (FAST_MOVE_TAILS.md's table) - mostly fixed

427 weekly cuts 2018-09 - 2026-11, 100 continuations each. Real / predicted (x1.0 = calibrated):

| event | calm (prior 30-day vol < 46%) v19.2 -> v19.3 | 46-61% | volatile (>= 61%) | all cuts |
|---|---|---|---|---|
| 3-day rise 20%+ | x3.3 -> **x1.5** (7.7% vs 12.0%) | x1.1 -> x0.9 | x0.7 -> x0.9 | x1.1 -> x1.0 |
| 3-day fall 20%+ | x1.8 -> **x1.1** | x0.8 -> x1.0 | x0.5 -> **x1.2** | x0.7 -> x1.1 |
| 15% fall within 21 days | x1.4 -> x0.9 | x1.1 -> x1.1 | x0.6 -> x0.9 | x0.9 -> x1.0 |
| 20% rise within 21 days | x1.5 -> x1.2 | x0.5 -> x0.5 | x0.7 -> x0.7 | x0.8 -> x0.8 |
| 3-day rise / fall 10%+ | x1.1 / x1.4 -> x0.9 / x1.1 | x0.8 / x1.2 -> same | x0.9 / x1.0 -> x0.9 / x1.1 | unchanged |
| V: 10% fall, then 20% up from the low | x0.4 -> x0.3 | x0.7 -> x0.8 | x0.8 -> x1.2 | x0.7 -> x0.9 |

(The real shares have standard errors of ~3-9 points per tercile; the remaining calm x1.5 for 3-day 20% rises is
within that.) Still off: 20% rallies in the middle tercile (x0.5, unchanged) and the V in calm regimes (over-forecast,
unchanged).

## The far tail - not yet

At the 2023-02-22 re-attachment (the case that started this; prior 30-day vol 46%), two seed sets - the YieldBasis
walk-forward's own 2,000 paths and the kit's `--point` run:

| from 2023-02-22 10:00 | real | v19.2 | v19.3 | real base rate, windows starting in a similar regime |
|---|---|---|---|---|
| 3-day rise of 20%+ (30 days) | yes | 1.5-2.2% | **4.2-4.9%** | 10.1% |
| 15% fall within 21 days | yes | 3.6% | **5.9%** | above 12.6% (the rate for 18.6%+) |
| a fall of 18.6%+ within 21 days | -18.6% | 1.3-1.4% | **3.1-3.2%** | 12.6% |
| **a 3-day rise of 29%+** | +29.1% | 0.4-0.45% | **0.2-0.45%** | 3.8% |
| **a rise of 32-46% after a 10%+ fall** | +32% (21 d) / +46% (30 d) | 0.1-0.2% | **0.1-0.25%** | 1.8% |

The moderate fast moves roughly doubled here and are now within ~2x of the base rate; the SVB-sized ones did not move.
So the size distribution of fast moves still thins out too quickly beyond ~20-25%: the frequency of breaks out of calm
is now about right, their largest sizes are not. (Base rates from 2017-2026 hourly prices, 30-day windows starting on
days whose prior 30-day realised vol was 46% +- 10 points; overlapping windows, so rough.)

## Regression checks (the v19.2 review's scripts) - small moves only

| check | real | v19.2 | v19.3 |
|---|---|---|---|
| fast detachments (1-day follower), real / F4 count, 87 monthly cuts | | 0.84 | **0.78** |
| the same on the 37 re-attachment cuts (90 days) | | 0.64 | **0.57** |
| days to the first one, F4 median | 226 | 248 | **183** |
| P(the first one within 91 days): F4 / real | 23% | 26% | 29% |
| daily kurtosis: mean percentile; F4 median | 2.98 | 49%; 3.17 | 52%; **2.93** |
| 7-day variance ratio: mean percentile; F4 median | 0.956 | 52%; 0.939 | 44%; 0.987 |
| 3-day 10%+ rises / falls, counts per 9 months, real / F4 | | 1.15 / 1.17 | 1.20 / 1.19 |
| 5% days, real / F4 count | | 1.06 | 1.09 |
| 15% rallies by quarter, real / F4 | | 0.87 / 0.85 / 0.89 | 0.90 / 0.87 / 0.91 |
| month 3 not back, pool-like / faster scale (of 87 cuts) | 41 / 31 | 36.9 / 23.3 | **38.0 / 25.2** |
| months 6-9 not back, slower / faster | 38 / 22 | 43.9 / 27.1 | 44.2 / 27.9 |
| after rallies / falls: back within 5% in 90 days, real / F4 | | 1.28 / 1.08 | 1.25 / 1.07 |
| 37 re-attachment cuts: largest 3-day rise above F4's 90th percentile | 10% (calibrated) | 19% | **5%** |
| early-2023 cuts: 14-day rise percentile | 50% (calibrated) | 94-97% | 90-94% |
| 2025 (by year, monthly cuts): vol / 3-day rise / 14-day rise percentile | 50% (calibrated) | 33 / 22 / 17% | 30 / 20 / 17% |

A note on the 3-day 10% moves: the chance of at least one within 30 days is now right in every regime (table above),
but the number of them per 9 months is ~20% short. So the real ones come in tighter clusters - several within an
episode - than the continuations make them.

## What would help us most in v19.4

1. **Keep the regime flattening** - it is the main thing this version got right for us.
2. **The far tail:** fast moves beyond ~25% (a 3-day rise of 25-30%+; a 15-20% fall followed by a 30-45% rebound within
   three weeks) ~10x more likely from calm / moderate states - heavier tails in the size of the breaks, not more of them.
   Check with `forecast_tails.py --point 2023-02-21T10 --offset-h 24 --n 2000` (the largest 3-day rise and the
   rebound after a 10% fall, "share of paths at least as large") and the base rates in FAST_MOVE_TAILS.md.
3. **Fast detachments back to ~v19.2** (real / F4 0.84+, the first one around day 226, not 183) - the flattening
   seems to have added some extra 1-day-follower detachments.
4. Then, as before: more clustering of 3-day 10% moves, month 3 for the faster scale (25.2 -> ~31), 20% rallies in the
   middle regime, early 2023 and 2025.
