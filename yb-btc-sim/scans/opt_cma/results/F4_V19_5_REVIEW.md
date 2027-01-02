# v19.5 review from the YieldBasis side (2027-01-02, container b7fd380)

Same scripts and cuts as V19_4_REVIEW.md. Results in `results/v19.5-forecast-*.txt` and `results/v19.5-tails-2023-02-22.txt`.

## Summary

**The best version so far on balance.** The body of downside moves that v19.4 had thinned is mostly back, the far tail is kept,
and the regime calibration is the closest to history yet. Two small steps back: fast detachments (0.82 -> 0.79) and 15%
rallies (0.93 -> 0.90) are slightly too frequent again. Month 3 for the faster scale barely moved.

## What was asked after v19.4

| asked | real | v19.4 | **v19.5** | |
|---|---|---|---|---|
| keep the far tail (from 2023-02-22: a 3-day rise of 29%+) | 3.8% base | 2.1-2.8% | 1.8-2.9% | kept |
| ... a rise of 46%+ after a 10% fall | | 0.6-1.3% | 0.8-1.2% | kept |
| 3-day 10% falls per 9 months, real / F4 | | 1.31 | **1.18** | half-way |
| 15% falls by quarter, real / F4 | | 1.14 / 1.19 / 1.17 | **1.05 / 1.09 / 1.05** | fixed |
| 5% days, real / F4 | | 1.13 | **1.05** | fixed |
| after rallies: back within 5% in 90 days, real / F4 | | 1.34 | **1.18** | better |
| month 3 not back, pool-like / faster scale | 41 / 31 | 36.6 / 23.6 | 36.8 / 24.1 | no change |
| months 6-9 not back, slower / faster | 38 / 22 | 45.0 / 27.8 | 43.1 / 26.8 | slightly better |
| fast detachments, real / F4 | | 0.82 | 0.79 | slightly worse |
| days to the first one, F4 median | 226 | 191 | 181 | slightly worse |
| 15% rallies by quarter, real / F4 | | 0.93 / 0.91 / 0.95 | 0.90 / 0.87 / 0.91 | slightly worse |

## By regime (427 weekly cuts), real / predicted

| event | calm (< 46%) | 46-61% | volatile (>= 61%) | all: v19.4 -> v19.5 |
|---|---|---|---|---|
| 3-day rise 20%+ | x1.6 | x0.9 | x1.1 | x1.1 -> x1.1 |
| 3-day fall 20%+ | x0.8 | x0.7 | x1.2 | x1.1 -> x0.9 |
| 3-day fall 10%+ | x1.0 | x1.1 | x1.1 | x1.2 -> **x1.1** |
| 15% fall within 21 days | x1.0 | x1.1 | x0.9 | x1.1 -> **x1.0** |
| 20% rise within 21 days | x1.2 | x0.5 | x0.7 | x0.8 -> x0.8 |
| V: 10% fall then 20% up | x0.3 | x0.7 | x1.2 | x0.9 -> x0.8 |

## Levels

Nine-month medians, real vs v19.4 -> v19.5: volatility 54.1% vs 56.2% -> 57.8% (now a little high), return 34% vs 42% -> 36%
(better), max drawdown 0.50 vs 0.43 -> 0.47 (better), largest 3-day fall 18.5% vs 18.7% -> 21.9% (a little large), 7-day
variance ratio 0.956 vs 0.950 -> 0.958, daily kurtosis 2.98 vs 3.20 -> 3.17.

## What would help us most next

1. **Keep** the downside body, the far tail and the regime balance.
2. **Month 3 detachments for the faster scale** (24 -> ~31 of 87) - asked twice, not moved yet by the slower T_102 clock.
3. **Fewer fast detachments** (0.79 -> ~1.0, the first one near day 226) and fewer 20% rallies in the middle regime (x0.5).
4. Overall volatility back to ~54% while keeping 2023-02-22-like falls: a fall of 18.6%+ within 30 days has 5-6% there,
   while it happened in ~17% of windows from similar volatility (38-54%).
