# v19.4 review from the YieldBasis side (2027-01-02, container 5c442cf)

Same scripts and cuts as V19_3_REVIEW.md. Results in `results/v19.4-forecast-*.txt` and `results/v19.4-tails-2023-02-22.txt`.

## Summary

**The far tail is fixed, and that is the thing that mattered most to us.** From the 2023-02-22 re-attachment an
SVB-sized 3-day rise and V are now ~10x more likely than in v19.3 and within ~1.5-2.5x of the historical base rate.
v19.3's regime flattening is kept, fast detachments are mostly back (real / F4 0.78 -> 0.82) and 15% rallies are
closer (0.90 -> 0.93). The cost: **the body got thinner** - moderate falls and 3-day 10% moves are now 15-30% too few,
month 3 for the faster scale lost v19.3's gain, and after rallies the return to the start level is under-forecast more.
For us a net improvement: we would switch to v19.4.

## The far tail - fixed

From 2023-02-22 10:00 (prior 30-day vol 46%); two seed sets (the walk-forward's 2,000 paths / the kit's `--point`):

| | real | v19.3 | **v19.4** | real base rate, similar regime |
|---|---|---|---|---|
| a 3-day rise of 29%+ | +29.1% | 0.2-0.45% | **2.1-2.8%** | 3.8% |
| a rise of 46%+ after a 10% fall (30 days) | +46% | 0.1-0.25% | **0.6-1.3%** | |
| a rise of 32%+ after the fall (21 days) | +32% | 0.1% | **0.7%** | 1.8% |
| a 30%+ rise after a 10%+ fall (30 days) | yes | 1.0% | 2.1% | |
| a 3-day rise of 20%+ | yes | 4.2-4.9% | 4.7-6.0% | 10.1% |
| a fall of 18.6%+ within 21 days | -18.6% | 3.1-3.2% | 2.65-3.2% | 12.6% |

The big fall itself did not move (still ~4x under at this point).

**Real V episodes, for targets** (`results/real-v-episodes.txt`, BTC hourly Nov 2017 - Nov 2026): a fall of 15%+
within 21 days, then a rebound of 30%+ from the low within 21 days happened **12 times in 9 years (~1.3 a year)**;
four of them at a stage like Feb 2023 (65-85% below the all-time high, near the prior year's low: Apr 2018, Dec 2018,
Mar 2020, Mar 2023), none since SVB. The smaller kind (10%+ then 20%+) happened 33 times (~3.7 a year, five in 2024).
So a large V starts in a given month with a ~10% chance - it should not be a sub-1% event from any cut.

## By regime (427 weekly cuts) - flattening kept

Real / predicted, v19.3 -> v19.4:

| event | calm (< 46%) | 46-61% | volatile (>= 61%) | all cuts |
|---|---|---|---|---|
| 3-day rise 20%+ | x1.5 -> x1.5 | x0.9 -> x0.9 | x0.9 -> x1.0 | x1.0 -> x1.1 |
| 3-day fall 20%+ | x1.1 -> x1.0 | x1.0 -> x0.9 | x1.2 -> x1.3 | x1.1 -> x1.1 |
| 15% fall within 21 days | x0.9 -> x1.1 | x1.1 -> x1.2 | x0.9 -> x1.0 | x1.0 -> x1.1 |
| 20% rise within 21 days | x1.2 -> x1.3 | x0.5 -> x0.5 | x0.7 -> x0.8 | x0.8 -> x0.8 |
| **3-day fall 10%+** | x1.1 -> **x1.2** | x1.2 -> **x1.3** | x1.1 -> **x1.2** | x1.1 -> **x1.2** |
| 3-day rise 10%+ | x0.9 -> x1.0 | x0.8 -> x0.8 | x0.9 -> x1.0 | x0.9 -> x0.9 |
| V: 10% fall then 20% up | x0.3 -> x0.3 | x0.8 -> x0.8 | x1.2 -> x1.3 | x0.9 -> x0.9 |

## Regression checks

| check | real | v19.2 | v19.3 | v19.4 |
|---|---|---|---|---|
| fast detachments, real / F4 (87 monthly cuts) | | 0.84 | 0.78 | **0.82** |
| days to the first one, F4 median | 226 | 248 | 183 | 191 |
| by quarter of the window, real / F4 | | 0.75 / 0.81 / 0.96 | 0.74 / 0.74 / 0.86 | 0.77 / 0.78 / 0.92 |
| 15% rallies by quarter, real / F4 | | 0.87 / 0.85 / 0.89 | 0.90 / 0.87 / 0.91 | **0.93 / 0.91 / 0.95** |
| **15% falls by quarter, real / F4** | | 1.03 / 1.09 / 1.07 | 1.05 / 1.08 / 1.06 | **1.14 / 1.19 / 1.17** |
| **3-day 10%+ rises / falls, counts per 9 months** | | 1.15 / 1.17 | 1.20 / 1.19 | **1.26 / 1.31** |
| 5% days, real / F4 count | | 1.06 | 1.09 | 1.13 |
| 3%-trigger detachments (trig3), real / F4 | | 1.05 | 1.03 | 1.14 |
| daily kurtosis, F4 median | 2.98 | 3.17 | 2.93 | 3.20 |
| 7-day variance ratio, F4 median | 0.956 | 0.939 | 0.987 | **0.950** |
| max drawdown, mean percentile; F4 median | 50%; 0.503 | 52%; 0.458 | 51%; 0.451 | 55%; 0.433 |
| month 3 not back, pool-like / faster scale | 41 / 31 | 36.9 / 23.3 | 38.0 / 25.2 | **36.6 / 23.6** |
| months 6-9 not back, slower / faster | 38 / 22 | 43.9 / 27.1 | 44.2 / 27.9 | 45.0 / 27.8 |
| after rallies: back within 5% in 90 / 30 days, real / F4 | | 1.28 / 0.94 | 1.25 / 0.97 | **1.34 / 1.08** |
| after falls: back within 90 days, real / F4 | | 1.08 | 1.07 | 1.07 |

So mass moved from the body of fast moves into the far tail: the largest moves are now about right, the moderate ones
(10% in 3 days, 15% in 3 weeks, 5% days - especially on the way down) are rarer than they should be.

## What would help us most in v19.5

1. **Keep the far tail and the regime flattening.**
2. **Put back the body of fast downside moves:** 3-day 10% falls and 15% falls to ~1.0 (now 1.2-1.3 / 1.14-1.19), 5%
   days to ~1.0 - without taking mass from the far tail.
3. Month 3 for the faster scale (23.6 -> ~31) and the return after rallies (back90 1.34 -> ~1.0), which likely go with 2.
4. Then, as before: fast detachments to ~1.0 (the first one near day 226), 20% rallies in the middle regime (x0.5).
