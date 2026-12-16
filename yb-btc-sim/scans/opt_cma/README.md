# CMA-ES: the highest mean adjusted APR under the weekly TRD mask (cbBTC)

## Question

Which pool parameters give the highest **mean `yb_apy_trd_adj`** (20% pressure rate), given that the weekly TRD's tail
(`yb_trd_max_7d`, the worst 7-day mean TRD) is no worse than the live pool's? Run `f4-ema` capped its 90th percentile;
run `f4-cvar` caps the mean of its worst 10% (below). The scan
`scans/donfee_rpf_2026` answered this on 2D grids. This one searches more dimensions at once.

## Method

- **Search space** (`space.py`):
  - RPF 0.20–0.80;
  - donation 0–6%, on a square-root scale (finer near 0);
  - the driver's fast EMA half-life, 10 min to 1 day, on a log scale;
  - the slow/fast half-life ratio, 1–20, on a log scale. Searching the ratio keeps slow ≥ fast.

  Capture and every other parameter stay live. More dimensions (trend gate, step cap, relax time, report lifetime)
  are in the table and can be switched on with `--dims`.
- **The base fee is solved, not searched.**
  - Every candidate runs over a fixed sweep of 10 fees, 23.8–190 bp in steps of 2^(1/3); 30 bp is on the sweep.
  - The mask statistic is fitted non-increasing in the fee.
  - The candidate's value is its mean APR where that fit crosses the cap. If the cap holds already at the lowest fee,
    it's the best feasible sweep point.

  The mask then stops being a constraint with a jagged boundary, and the search has one dimension fewer.
- **Common random numbers.** Every candidate runs on the same F4 paths (2026-01-01 .. 2026-12-05): seeds 1–500 in
  `f4-ema`, 1–1500 in `f4-cvar`.
  The comparison between candidates then carries almost none of the sampling noise. What remains is overfitting to
  these 500 paths, which `validate.py` checks on paths the search never saw.
- **CMA-ES** (`pycma`), population 12, started at live with a step of 0.15 in the [0, 1] coordinates.
  - **Each generation** is one fxopt grid per path (12 candidates × 10 fees), dispatched over the blades.
  - **Cost:** about 2 minutes per generation on 14 blades with 500 paths, about 3.7 minutes with 1,500 paths and
    twice the evaluators.
  - **Infeasible candidates** (no fee on the sweep meets the cap) score their APR at the top fee, less a penalty in
    proportion to the excess, which pulls the search back.

## Results: run `f4-ema` (60 generations × 12 candidates, about 2 h on 14 blades)

**1. The search.**
- **Reference:** live scores 1.78% on the 500 search paths; the cap is 23.13%.
- **The best:** +3.10 pp at RPF 0.64, donation 0.89%, both half-lives 0.19 h, 47.6 bp.
- **The top is a broad plateau, not a peak.** The 60 best candidates are within 0.4 pp of each other, across RPF
  0.55–0.79, donation 0–0.95%, fast half-life 0.17–1.0 h, slow 0.17–3.1 h and fee 52–118 bp.
- **CMA-ES wandered on it,** with a growing step for 50 generations, and only converged at the end, in the corner
  where fast ≈ the 10-minute bound and slow = fast.
- **The mask binds** at every top point.

What the good points share against live:
- RPF about 0.6–0.7 (live 0.45);
- a driver 3–10× faster (live 2 h / 5 h);
- a base fee of 50–110 bp (live 30 bp);
- donation at most about 1%.

**2. On 1,000 fresh F4 seeds (501–1500; `validate-f4.txt`), the search's gains shrink to about a third.** Live scores
1.74% there, and the cap is 22.85%.

| point (RPF / donation / fast / slow) | search: gain, fee | fresh: gain, fee | Generator A: gain, fee |
| --- | --- | --- | --- |
| #1 0.64 / 0.89% / 0.19 h / 0.19 h | +3.10 pp, 48 bp | +0.76 pp, 74 bp | +4.32 pp, 66 bp |
| #2 0.68 / 0.26% / 0.20 h / 0.29 h | +2.98, 74 | +0.99, 98 | +3.04, 97 |
| #3 0.70 / 0.54% / 0.27 h / 0.34 h | +2.88, 79 | **+1.62**, 92 | +4.15, 96 |
| #4 0.66 / 0.09% / 0.20 h / 0.42 h | +2.78, 74 | +1.11, 92 | +3.05, 88 |
| #5 0.68 / 0.35% / 0.48 h / 0.86 h | +2.78, 79 | +1.05, 94 | +4.09, 89 |
| #6 0.69 / 0.08% / 0.32 h / 0.52 h | +2.67, 90 | +1.26, 107 | +3.27, 106 |
| #7 0.60 / 0.17% / 0.19 h / 0.19 h | +2.67, 64 | +1.01, 84 | +3.87, 74 |
| #8 0.68 / 0.52% / 0.39 h / 0.99 h | +2.63, 66 | +0.99, 84 | +3.35, 82 |
| #9 0.66 / 0.25% / 0.28 h / 0.29 h | +2.63, 85 | +0.95, 109 | +3.75, 100 |

**The fresh gains are real.** On the same paths, the paired error of a gain is ±0.25 pp, and P(gain > 0) ≥ 0.99 for
every point in a bootstrap over paths that re-solves the fee.

**The optimism comes from the mask.**
- **How noisy it is:** with the fee re-solved, the 90% bootstrap interval of a gain is about ±0.65 pp on 1,000 paths,
  and about ±0.9 pp on 500. The mask's 90th percentile rests on the worst ~10% of paths.
- **How the search used it:** it found low-fee points that clear the cap on those particular tail paths. On fresh
  paths the same points need about 20–25 bp more fee.

**3. Generator A (1,100 paths of 112 days; `validate-gena.txt`).** Every point gains +3.0 to +4.3 pp over live's 4.24%,
at fees of 66–106 bp. Annualised over 112 days, a one-off effect shows about 3.3× larger than over a year.
- The market-marked mean rises by +2.3 to +4.8 pp.
- The median of `yb_apy_gm60` rises from 9.5% to 11.6–15.4%.
- On the 22 real windows: adjusted APR 3.6–6.0% (live 2.0%), market-marked 3.1–6.3% (live 0.5%).

**4. The slices through #3, on 1,000 seeds used by neither the search nor the check** (1501–2500;
`slice-*-fresh.png`):

| slice | what it shows |
| --- | --- |
| RPF × fee | The mask's boundary rises steadily, from about 52 bp at RPF 0.56 to 125 bp at RPF 0.80. Along it the gain is flat at about +1.5 to +2 pp. |
| donation × fee | Donation substitutes for fee: the boundary falls from about 115 bp at 0.06% to 66 bp at 1.5%. The gain stays flat at about +1.5 to +2 pp, fading toward +1 pp at 1.5%. |
| fast half-life × fee | A faster driver needs a lower fee: about 85 bp at 0.2 h against 120 bp at 1.2 h. The gain is about +2 pp at 0.17–0.45 h and about +1.5 pp at 1.2 h. The 10-minute bound isn't costing much. |
| fast × slow; RPF × donation (fee solved per cell) | Every cell gains +1 to +2.7 pp, with no sharp optimum. Cell-to-cell noise is about ±0.5 pp, mostly from re-solving the fee against the noisy cap. |

The large gains below the boundaries all break the mask.

**The oracle's construction doesn't matter.** With the synthetic Pyth feed (`SCAN_ORACLE=pyth`, Pyth's aggregation
of the path, which lags by a second or two) on the same fresh seeds, live scores 1.84% and the cap is 23.46%. The
points gain +0.79 to +1.53 pp (#3: +1.53 at 93 bp), at fees within about 10 bp of before (`validate-f4-pyth.txt`).

**5. Caveats.**
- **gm60 disagrees between the generators.** `yb_apy_gm60` counts any losing 60-day window as 1e-20 in a geometric
  mean. On fresh F4 its median falls from 2.98% (live) to 0.00–1.63% for these points: most paths have at least one
  losing 60-day stretch at fundamental value. On Generator A it rises.
- **Market-marked APR on F4:** the median drops slightly (3.5–4.0% against 4.18%) for most points, though not for
  #6–#8 (4.5–5.4%). The 10th percentile is better: about 0% against −1.75%.
- **The real 2026 tape to Dec 5,** each point at its fee from the fresh F4 check:
  - **Oracle = the tape:** live ends +5.9% at market; the points end between −40% (#6) and +7.5%.
  - **Oracle = the real Pyth feed:** live ends −40% at 30 bp, where its re-peg stalls. Any base fee of 48 bp or more
    avoids that and ends between −1% and +3%. Eight of the nine points end between −1% and +8%; #6 ends at −37%
    (re-run on the corrected feed, see "The Pyth feed" below).
  - It's one path, and as before the fee is what decides the freeze.

**6. A better second run.** The search's own ranking can't be trusted to better than about ±1 pp. Three things would
make a second run better:
- a smoother mask statistic: the mean weekly TRD of the worst 10% of paths, rather than the 90th percentile, which is
  set by the few paths near it;
- more search paths (1,500–2,000);
- picking the final point on held-out paths, as here, rather than taking the search's best.

Since the plateau is wide, the secondary metrics (gm60, market-marked APR, Generator A) can choose within it. Run
`f4-cvar` does all three.

## Results: run `f4-cvar` (CVaR mask, 1,500 paths, held-out choice; 60 generations, about 3.8 h on 14 blades)

**What changed from `f4-ema`.**
- **The mask** caps the mean weekly TRD of the worst 10% of paths (`--mask-stat cvar`). Every tail path counts, so
  the cap moves less with the few paths near the percentile. Live's value is about 40%, against about 23% for the
  90th percentile.
- **Paths:** the search runs on 1,500 F4 paths (seeds 1–1500).
- **Secondary metrics:** every candidate also records `yb_apy_gm60_floor_share`, the share of 60-day windows that
  lose money at fundamental value ("losing windows" below), plus gm60 and the market-marked APR.
- **The final choice is made on 1,500 held-out seeds (2501–4000)** by `validate.py`:
  1. Points: the search's 9 best (distinct), plus 6 from its plateau (within 1 pp of its best) with the fewest losing
     windows.
  2. A paired bootstrap over paths, with the fee and cap re-solved in every draw, finds which points can't be told
     apart from the best.
  3. Among those, the one with the fewest losing windows is chosen.

**1. The search.** On the search paths live scores 1.76%, with 5.6% of 60-day windows losing.
- **Convergence:** the step size fell from 0.22 to 0.017.
- **Where it ended:** RPF 0.755, donation 0.11%, fast half-life 10 min (the policy's lower bound), slow half-life
  2.5 h (×14.5), about 92 bp.
- **Value there:** +2.6 pp, but with 12% losing windows and a gm60 median of 0.5% (live 2.9%).
- **The best single candidate,** g10c0, scored +3.15 pp in generation 10.

**2. Held-out F4 seeds 2501–4000 (`validate-f4.txt`): the search's gains hold up.** Live scores 1.84% there, and the
cap is 37.9%.
- **The gains:** all 15 points gain **+2.05 to +2.68 pp**, against +2.1 to +3.15 pp in the search. In `f4-ema` the
  gains shrank from +3.1 to +0.8–1.6.
- **The intervals:** every point's 90% bootstrap interval is above zero.
- **No point can be told apart from the best,** so the losing windows decide.

| point | RPF / donation / fast / slow | gain [90%], fee | losing windows | gm60 median | market mean / median / p10 |
| --- | --- | --- | --- | --- | --- |
| live | 0.45 / 0.55% / 2 h / 5 h | 1.84%, 30 bp | 5.9% | 3.01% | 3.29 / 4.26 / −2.98% |
| g10c0 (search best) | 0.745 / 0% / 0.27 h / 5.2 h | +2.35 [+1.46, +3.24], 105 bp | 14.0% | 1.13% | 6.00 / 5.33 / −0.03% |
| g24c5 (held-out best) | 0.724 / 0.31% / 0.17 h / 3.4 h | +2.68 [+1.71, +3.53], 79 bp | 12.9% | 0.71% | 6.17 / 5.70 / −0.03% |
| **g25c1 (the choice)** | **0.692 / 0.07% / 0.18 h / 3.2 h** | **+2.65 [+1.79, +3.33], 79 bp** | **9.6%** | **2.71%** | **6.13 / 5.87 / −0.21%** |
| g8c0 | 0.690 / 0.02% / 0.20 h / 1.2 h | +2.11 [+1.12, +3.12], 88 bp | 11.5% | 1.71% | 5.40 / 5.22 / −0.87% |
| the other 11 (ten at RPF 0.75–0.80, g11c2 at 0.70) | | +2.05 to +2.68, 87–131 bp | 11.8–20.3% | 0.04–1.84% | |
| `f4-ema`'s #3, g33c8 (`validate-f4-vs-ema.txt`) | 0.698 / 0.54% / 0.27 h / 0.34 h | +1.84 [+1.02, +3.30], 91 bp | 15.7% | 0.32% | 5.25 / 4.51 / 0.00% |

- **The choice, g25c1,** keeps the gain and almost all of live's gm60. Its plain APY median is 7.8% against 5.3%.
- **The losing windows** rise with RPF and donation. The search drifted toward RPF 0.75–0.80, where gm60 collapses,
  because it maximised adjusted APR alone.
- **Against `f4-ema`:** on the same paths, `f4-ema`'s best held-out point gains 0.8 pp less than g25c1, with
  1.6 times the losing windows.

**3. Generator A (1,100 paths, 22 real windows; `validate-gena.txt`): the same choice, by a wider margin.** Live
scores 4.24% and the cap is 19.4%.

| | live | the 11 high-RPF points | the 4 plateau points at RPF 0.69–0.72 | **g25c1** |
| --- | --- | --- | --- | --- |
| gain | — | +0.6 to +1.8 pp (most intervals include 0), 125–165 bp | +2.0 to +3.6 pp, 94–110 bp | **+3.57 pp, 94 bp** |
| losing windows | 0.1% | 9–16% | 1.3–5.0% | **1.3%** |
| gm60 median | 9.5% | 5.0–8.2% | 9.4–12.6% | **12.6%** |
| market median / p10 | 8.2 / −19.1% | 5.2–6.8% / −4 to −10% | 7.4–9.3% / −11 to −15% | **9.3 / −14.9%** |
| the 22 real windows: adjusted / market | 2.0 / 0.5% | −1.5 to +2.4 / −3.6 to +0.8% | 2.2–5.5 / 0.0–4.7% | **5.5 / 4.7%** |

The high-RPF corner the F4 search drifted into doesn't carry over to Generator A. g25c1 is the best on every column
there, at a fee about 15 bp higher than on F4.

**4. Slices through g25c1, on 1,000 seeds used nowhere else** (4001–5000, live 1.34%, cap 41.2%;
`slice-*-fresh.png`):

| slice | what it shows |
| --- | --- |
| RPF × fee | The mask's boundary rises from about 50 bp at RPF 0.56 to 125 bp at 0.80. Along it the gain is flat at about +2 to +3 pp. |
| donation × fee | Donation substitutes for fee: the boundary falls from about 90 bp at 0% to 55 bp at 1%. The gain falls too, from about +2.5 pp to +1 pp. |
| fast half-life × fee | Flat: the boundary at 78–90 bp and the gain at about +2 pp, from 10 min to 1.2 h (slow = 17.9 × fast). |
| slow/fast ratio × fee | Flat: about 80 bp and +2 pp from ×6 to ×20. |
| fast × slow; RPF × donation (fee solved per cell) | Every cell gains +1 to +2.9 pp. RPF × donation is weaker only at RPF 0.56; there the fee runs from 40 bp (low RPF, high donation) to 140 bp (RPF 0.8, no donation). |

Around g25c1, RPF and the fee are the levers. Donation slightly hurts, and the EMA half-lives hardly matter between
10 min and a day. They do matter against live's 2 h / 5 h, though: the run moved there from live.

**5. The real 2026 tape to Dec 5 is a knife edge.**
- **The tape as oracle:** live ends +5.9% at market. The points end between −68% and +17% depending on the fee
  (`validate-f4.npz`, id 0).
- **The real Pyth feed** (`validate-f4-pyth-real.*`, local; re-run on the corrected feed): live at 30 bp ends −40%,
  where its re-peg stalls.
  - At the sweep fees nearest the solved ones (76 and 95 bp), the points end between −62% and +9%, depending on
    whether that path freezes; g25c1 ends +1% at 76 bp and −39% at 95 bp.
  - At 120 bp, 12 of the 15 points end between +1% and +7%, about where live ends at any fee of 48 bp or more
    (−1% to +3%).
- **The adjusted APR on the tape** (real Pyth feed) flips between −12% and +18% from one sweep fee to the next.

It's one path whose outcome changes every few bp. It argues for the upper half of the fee range rather than for one
point.

**6. A 64 × 64 heatmap of RPF (0.2–0.9) × donation (0–1%) through g25c1** (`heatmap-rpf-donation.png`, `.npz`).
- **Setup:** the same 1,000 seeds as the slices (4001–5000, live 1.34%, cap 41.2%), every other parameter at g25c1
  (fast 0.18 h, slow 3.15 h), the fee solved per cell on a 15–190 bp sweep.
- **Cost:** about 49M simulations, 6 h on 14 blades (about 4.5 h with the batch fix below from the start).

Averaged over donation, by RPF (live: 5.8% losing windows, gm60 median 2.84%, market median 4.15%, p10 −3.55%):

| RPF | gain vs live | fee at the cap | losing windows | gm60 median | market median vs live | market p10 vs live |
| --- | --- | --- | --- | --- | --- | --- |
| 0.20–0.29 | −1.4 pp | 150–190 bp (the cap never binds) | 46–50% | 0.0% | −4.0 pp | +2.6 pp |
| 0.38 | −0.6 pp | 26 bp | 15.2% | 0.6% | −1.7 pp | +1.7 pp |
| 0.42 | −0.2 pp | 29 bp | 12.4% | 1.0% | −1.1 pp | +1.5 pp |
| 0.51 | +0.9 pp | 36 bp | 9.0% | 2.2% | +0.2 pp | +1.2 pp |
| 0.60 | +2.0 pp | 43 bp | 7.4% | 3.1% | +1.5 pp | +1.9 pp |
| 0.64 | +2.3 pp | 51 bp | 8.9% | 2.6% | +1.7 pp | +2.6 pp |
| 0.69 | +2.3 pp | 64 bp | 12.5% | 1.1% | +1.3 pp | +3.1 pp |
| 0.73 | +2.2 pp | 78 bp | 16.1% | 0.4% | +0.8 pp | +3.3 pp |
| 0.78 | +2.1 pp | 92 bp | 18.8% | 0.1% | +0.4 pp | +3.4 pp |
| 0.87 | +2.3 pp | 122 bp | 22.4% | 0.0% | +0.1 pp | +3.4 pp |

- **RPF is the lever.** The gain crosses zero at RPF 0.43 and reaches a plateau of +2.0 to +2.5 pp from about 0.6 to
  0.9. On the plateau neighbouring cells differ by about 0.27 pp of noise, so the best single cell (+3.6 pp) is noise.
- **Donation hardly matters above RPF 0.6:** within ±0.2 pp from 0 to 1%. Between RPF 0.45 and 0.6, 1% costs about
  0.7 pp. Donation lowers the fee at the cap, by about 20–25 bp at 1% on the plateau.
- **The fee follows RPF:** about 30 bp at RPF 0.45, 50 bp at 0.64, 80 bp at 0.73 and 120 bp at 0.87.
- **The plateau's low end is better on everything else.**
  - At RPF 0.6–0.65, losing windows are at their lowest (7–9%, live 5.8%) and gm60 at its highest (2.6–3.1%,
    live 2.8%).
  - The market median is best there too, +1.5 to +1.7 pp over live.
  - Above 0.7 the adjusted APR stays flat, but losing windows double and gm60 falls to zero. Only the market p10
    keeps improving.
- **Below RPF 0.3** the cap never binds, the best fee is the highest, and half of all 60-day windows lose.
- **g25c1 sits at RPF 0.69, where gm60 starts to fall.** Its cell here gains +2.05 pp at 82 bp, with 12.4% losing
  windows and a gm60 median of 1.2%. On the held-out seeds it had 2.7%: gm60 is steep there, so it moves with the
  path set.

**7. The heatmap's band, RPF 0.58–0.64, checked on independent paths** (`validate-*-band*.txt`).
- **Points:** RPF 0.58, 0.60, 0.62, 0.64, 0.70 and 0.76 at g25c1's EMAs and donation 0.05% (`--point`), with live,
  g25c1 and the search's best, g10c0.
- **Gain vs live, fee:**

| point | search seeds 1–1500 | held-out 2501–4000 | Generator A |
| --- | --- | --- | --- |
| RPF 0.58 | +1.34 pp, 58 bp | +1.95 pp, 53 bp | +2.85 pp, 55 bp |
| RPF 0.60 | +1.67 pp, 61 bp | +2.19 pp, 57 bp | +2.56 pp, 65 bp |
| RPF 0.62 | +1.78 pp, 64 bp | +2.33 pp, 61 bp | +2.34 pp, 74 bp |
| RPF 0.64 | +1.50 pp, 72 bp | +2.39 pp, 65 bp | +2.77 pp, 78 bp |
| RPF 0.70 | +2.01 pp, 86 bp | +2.32 pp, 86 bp | +1.16 pp, 119 bp |
| RPF 0.76 | +2.28 pp, 103 bp | +2.66 pp, 103 bp | +0.87 pp, 148 bp |
| g25c1 (0.692, 0.07%) | +2.22 pp, 81 bp | +2.65 pp, 79 bp | +3.57 pp, 94 bp |
| g10c0 (search best) | +3.15 pp, 91 bp | +2.35 pp, 105 bp | +0.88 pp, 145 bp |

- **Losing windows and gm60 median:**

| point | held-out | Generator A |
| --- | --- | --- |
| live | 5.9%, 3.0% | 0.1%, 9.5% |
| RPF 0.58–0.64 | 4.9–6.8%, 3.9–4.4% | 0.1–0.9%, 11.2–12.6% |
| g25c1 | 9.6%, 2.7% | 1.3%, 12.6% |
| RPF 0.76 | 13.7%, 1.1% | 10.2%, 6.2% |

- **Why the search didn't stop at RPF 0.6:** on its own paths, at the same EMAs, the gain rises with RPF, from
  +1.8 pp at 0.62 to +2.3 pp at 0.76. Its objective had no other term.
  - It also passed RPF 0.6 in generations 2–7, while its fast EMA was still 0.5–2 h, and reached the fast EMA only
    once RPF was 0.74–0.79.
  - On the held-out seeds the RPF advantage shrinks to about 0.3 pp. On the heatmap's seeds it reverses.
- **Held out, the band ties with g25c1 on the gain** (−0.3 to −0.7 pp, inside every interval). It has live's losing
  windows instead of 1.6 times them, more gm60 than live, and a fee 15–25 bp lower. Its market 10th percentile is
  about 1 pp lower than g25c1's (−0.9 to −1.7% against −0.2%, live −3.0%).
- **On Generator A g25c1's lead is fragile.** RPF 0.70, nearly the same point, gains +1.16 pp there at 119 bp against
  g25c1's +3.57 pp at 94 bp, because its mask meets the cap at a much higher fee.
- **The real tape with the real Pyth feed is a coin flip for every point.** At the four sweep fees from 48 to 95 bp,
  the number of fees at which a point ends below −30% at market:
  - RPF 0.60: none of the four;
  - RPF 0.58 and 0.64: one;
  - RPF 0.62 and g10c0: two;
  - g25c1, RPF 0.70 and 0.76: three.

  It's one path.

**What to take from the two runs.**
- **The answer:** RPF about 0.7, no donation, a fast driver (10–20 min) with a slow EMA 10–20× longer, and a base fee
  of about 80–95 bp. On F4 this gains about +2.6 pp of mean adjusted APR over live, and on Generator A +3.6 pp.
- **The refinement (heatmap, then held-out checks):** RPF 0.60–0.62 with no donation and a fee of about 55–60 bp
  ties g25c1 on held-out adjusted APR. It keeps losing windows at live's level and gm60 above live's, at a fee
  15–25 bp lower. It's the better choice unless the market 10th percentile matters most. The search missed it
  because only adjusted APR counted, and on its own paths that favoured RPF 0.75.
- **The cost:** a little gm60 on F4 (2.7% against 3.0%), with more of it on Generator A.
- **The method fix:** the CVaR mask with three times the paths cut the search's optimism from about 2 pp to about
  0.3 pp.

## Results: run `f4-gm60-8d` (median gm60 less the peg expense, 8 dims; 120 generations, about 5.5 h on 14 blades)

The objective (`--objective gm60_adj`) is the median over paths of `expm1(log1p(yb_apy_gm60) − 0.2 × p)`, where
p is the path's average pressure share: the peg expense over the whole path, not per window. It replaces adjusted
APR, which under the cap is flat from RPF 0.6 to 0.9. The cap is unchanged. The search adds the trend gate, the step
cap (0.05–0.6%, within the contract's 60 bp limit), the pool's `adjustment_step_max` and the fallback fee to RPF,
donation and the two EMAs. It started from the band (RPF 0.60, donation 0.05%, g25c1's EMAs), seeds 1–1500.

- **The best point (generation 105):**
  - RPF 0.42, no donation;
  - EMAs 1.34 h and 1.37 h with a trend gate of 0.027, so the trend weight stays near zero: the trend lean is off;
  - step cap 0.12% and `adjustment_step_max` 0.16%, so each re-peg moves about 12 bp instead of 30;
  - fallback fee 3%, base fee 44 bp.
- **On the search's paths:** median gm60 less the peg expense 4.34% against live's 2.03% (+2.31 pp). At the nearest
  sweep fee (48 bp):
  - losing windows 0.3% (live 5.7%), median gm60 5.6% (2.9%);
  - market median 5.7% (4.1%), market 10th percentile −1.6% (−1.8%);
  - adjusted APR +0.92 pp;
  - average pressure share 9.2% (7.3%).
- **It converged.** The best improved by 0.005 pp after generation 60, and the last generations' candidates all scored
  +3.6 to +4.3%.

**The slice through it** (`heatmap-rpf-donation.png`: 64 × 64, fresh seeds 4001–5000, the other six parameters at
the best point, each cell's fee solved for the objective). On these seeds live is 1.76%, the cap 41.3%.

| RPF (no donation) | fee, bp | objective vs live, pp | adjusted APR vs live, pp | losing windows | gm60 median | market median vs live, pp |
|---|---|---|---|---|---|---|
| 0.30 | 19 | +0.40 | −1.05 | 2.7% | 2.9% | −0.9 |
| 0.37 | 29 | +1.51 | −0.11 | 0.9% | 4.5% | +0.5 |
| 0.40 | 42 | +1.93 | +0.63 | 0.5% | 5.1% | +1.0 |
| 0.42, donation 0.03% (the slice's highest cell) | 48 | +2.24 | +1.04 | 0.4% | 5.3% | +1.3 |
| 0.42 (the best point) | 76 | +0.67 | +0.85 | 2.4% | 3.9% | +0.5 |
| 0.47 | 89 | +1.08 | +1.10 | 2.2% | 4.6% | +1.1 |
| 0.50 | 122 | −0.45 | +0.83 | 5.0% | 3.6% | +0.7 |
| 0.60 | 175 | −0.98 | +1.38 | 7.7% | 2.6% | +1.4 |
| 0.63 and above | — | no fee up to 190 bp meets the cap | | | | |

- **The optimum holds on fresh seeds** (+2.24 pp at the highest cell; +1.94 pp averaged over a 3 × 3 block around
  RPF 0.41, donation 0.05%).
- **It sits on a cliff edge.** Just past RPF 0.42 the fee needed to meet the cap jumps from about 45 to 75–90 bp, and
  the objective falls by more than 1 pp. The best point's own cell went over it on these seeds (76 bp, +0.67 pp),
  while its neighbour at donation 0.03% did not. To the left the decline is gentle: RPF 0.37 still gains +1.5 pp at
  29 bp.
- **Donation:** flat up to about 0.15%, then hurts.
- **The cost:** adjusted APR gains only +0.6 to +1.0 pp near the peak, against +2 to +2.5 for the band under the old
  settings. The median path's worst week is 7.7–7.9% (live 6.6%), and the peg expense is about 2.0% a year against
  1.6%. The market 10th percentile is at live's level.
- **The slow re-peg narrows the feasible range:** above RPF 0.62 no fee up to 190 bp meets the cap. With live's
  re-peg, every RPF up to 0.9 was feasible.

**The worst-week distribution at the best point** (`worstweek.png`, `worstweek.py`): each path's worst 7-day mean TRD
by percentile of paths, against live at 30 bp, at the two sweep fees around the solved 44 bp.
- **The best 90% of paths are worse than live:** on fresh seeds at 47.6 bp the gap is +0.7 pp at the 10th percentile,
  +1.6 pp at the median (8.2% against 6.6%) and +1.8 pp at the 90th. The search seeds show the same, about 1 pp less.
- **The worst 10% track live**, which is what the cap enforces. From the 90th to the 95th percentile the point is
  1.2–2.4 pp worse. Beyond that it's level with live on fresh seeds and 2–11 pp better on the search seeds. For both,
  about 4% of paths have a worst week above the cap level.
- **The fee hardly moves the tail between 38 and 76 bp.** On fresh seeds the worst-10% mean is 43.3% at 37.8 bp,
  42.2% at 47.6, 42.3% at 60 and 41.4% at 75.6 bp (cap 41.3%). The fee shifts the body of the distribution instead.
  So a small change in the tail moves the solved fee a long way, which is the cliff in the slice.
- The fresh-seed curves come from `worstweek-fresh.npz`, cut on the cluster from the heatmap's per-path file.

**Why mean adjusted APR is below median gm60 less the peg expense** (`validate-f4-decomp.*`: the best point and live
on fresh seeds 4001–5000, every part kept per path; `heatmap-rpf-donation-chain.png`: the four maps on one scale).

| at 47.6 bp (live at 30 bp) | mean over paths | median over paths |
|---|---|---|
| yb_apy (equal to yb_apy_par here, crvUSD = 1) | 7.29% (live 5.60%) | 6.59% (5.07%) |
| TRD term, mean log(1 − TRD) × 365/days | −3.02 pp (−2.79) | −1.17 pp (−0.83) |
| peg expense, 0.2 × pressure share | −2.05 pp (−1.64) | −1.06 pp (−0.59) |
| yb_apy_trd_adj | 2.24% (1.34%) | 3.74% (2.88%) |
| yb_apy_par less the peg expense, no TRD term | 5.15% (3.91%) | 5.04% (3.91%) |
| yb_apy_gm60 | 5.91% (3.38%) | 5.38% (2.84%) |
| gm60 less the peg expense | 3.80% (1.73%) | 3.96% (1.76%) |

- **The TRD term is the biggest cut.** It charges each path's time-average market discount as a haircut on its final
  value, annualised over the window: about 3 pp a year on the mean.
- **Mean against median.** Both costs fall mostly on a minority of paths (the mean TRD term is 2.6 times the median),
  so the mean of adjusted APR is pulled down much more than its median. The medians of the two objectives nearly
  agree (3.74% and 3.96%).
- **gm60 is below whole-window APY** by about 1 pp on the median path: it is a geometric mean of 60-day rates, and a
  losing window counts as 1e-20. For live, half the paths have at least one losing window, which is why live's gm60
  is so low (2.84%) and why the gm60 objective rewards the point's few losing windows (0.3%).
- **Median yb_apy keeps rising with RPF** to about 7% at RPF 0.6–0.65, at fees near 190 bp. gm60 peaks at RPF 0.40
  and falls above it, as the higher fee brings losing windows back.

**TRD left at the end of the window** (`validate-f4-recovery.*`, fresh seeds 4001–5000; one-year windows, so a
lower bound on "not recovered"):
- At each point's solved fee, 85–90% of paths end with TRD under 5% and about 2% above 20% (live 2.2%, best 2.0%,
  a g25c1-like point 2.3%).
- Of the paths whose worst week passed 30% (6–8%), about 60% are back under 5% by the end, and 12–22% are still
  above 20% (the g25c1-like point the most).
- **Donation is the recovery budget, but the cap spends it on a lower fee.** At a fixed 75.6 bp, 1% donation cuts the
  paths ending above 20% from 2.0% to 0.8% and the worst-week-above-30% paths from 7.9% to 3.0%. Solved on the cap,
  the donation variants drop to 38 and 24 bp and end up where the best point is. The cap limits the worst week, not
  how long a discount lasts, and gm60 has no TRD term, so nothing in this objective prices persistence.
- The paths still deep at the end mostly differ between points (one of about 20 is common to all four), so being
  stuck depends on the policy's dynamics, not only on where the price ended.

**The same slice on Generator A** (`heatmap-rpf-donation-gena*.png`: the same point, grid and fees, 1,100 paths of
112 days, the cap at live's level on these paths, 19.1%; the worst-week row in `worstweek.png`). Live: objective 8.74%,
adjusted APR 4.27%, mean yb_apy 9.90%, losing windows 0.1%.

| RPF (no donation) | fee, bp | objective vs live, pp | adjusted APR vs live, pp | losing windows | gm60 median | market median vs live, pp |
|---|---|---|---|---|---|---|
| 0.30 | 15 | −3.32 | −2.62 | 0.1% | 6.0% | −2.6 |
| 0.38 | 53 | −0.56 | −0.13 | 0.0% | 9.0% | −0.1 |
| 0.42 (the best point) | 75 | +0.65 | +1.09 | 0.0% | 10.4% | +1.1 |
| 0.48 | 123 | +1.15 | +1.68 | 0.1% | 10.7% | +1.0 |
| 0.53 | 156 | +1.94 | +2.77 | 0.2% | 11.6% | +1.6 |
| 0.57 | 188 | +2.20 | +3.07 | 0.4% | 11.9% | +2.0 |
| 0.58 and above | — | no fee up to 190 bp meets the cap | | | | |

- **No peak and no cliff.** Every metric rises with RPF up to the edge of the fee sweep. The F4 peak at RPF 0.40–0.42
  doesn't exist here, so the best point is a modest gain (+0.65 pp, about level with live at RPF 0.41). The fee the
  cap needs rises smoothly with RPF; at RPF 0.42 it is 75 bp on both sets of paths.
- **Losing 60-day windows stay at about 1% or less from RPF 0.4 up, at any donation** (at most 1.2%). On F4, 1%
  donation brings them to 9–15% over the same range. So the gm60 penalty on donation is an F4 effect.
- **Donation lowers the fee the cap needs** (at RPF 0.42: 75, 64 and 45 bp at 0, 0.5% and 1%) and moves the edge up
  (RPF 0.57, 0.61, 0.64). At a given RPF it costs 0.4–1 pp of the objective per 0.5%; along the edge, about 0.5 pp
  in all.
- **The peg expense is small:** 0.8–0.9% a year, about 8% of mean yb_apy (F4: about 28%). Live is at 8% too.
- **The worst-week distribution has the same shape as F4's**, at half the level: at the solved 75.6 bp the median
  path's worst week is 2.8% (live 2.6%), the worst-10% mean 19.0%.
- **The market 10th percentile is −12 to −17% from RPF 0.35 up** (live −18.6%): BTC's move over 112 days dominates it.

**The same slice on the real 2026 tape alone** (`heatmap-rpf-donation-real*.png`: the tape as its own feed, cap 12.4%;
`-real-pyth*`: the real Pyth feed, cap 14.6%; one path, so each cap is live's single worst week; `-abs-scale-f4.png`
on F4's colour scales; `compare-*.png`: F4, Generator A and both at 30, 48, 76 and 120 bp and at the solved fee).
- **At fixed fees, gm60 falls with donation as on F4, not Generator A.** At 47.6 bp and RPF 0.42 the tape-as-feed
  gm60 goes 5.8, 4.3, 2.4% for 0, 0.5 and 1% donation (F4 5.4, 3.1, 0.2%; Generator A 11.3, 9.8, 8.3%). The yield level
  is the reason: at 6–7% (F4 and 2026) a cut in yield pushes 60-day windows under zero, which the geometric mean
  floors; at 11% (Generator A) it only lowers gm60 by the same amount.
- **At the solved fee the tilt is F4's, without the fade.** The low-fee wedge (15–45 bp) and the lower edge of the gm60
  band climb with donation (edge RPF 0.28 to 0.42 with the Pyth feed, F4 0.27 to 0.43), but gm60 stays around 5% or
  more to 1% donation, where F4's peak falls to 2.6%. Above RPF 0.5 one path breaks into infeasible strips and an
  island at RPF 0.7–0.9 meeting the cap at 140–190 bp.
- **One path shows the re-peg threshold as a step.** At fixed fees, gm60 jumps from about 6% to 12% or more at RPF
  0.62–0.75 (where depends on the fee). F4's 1,000 paths each have their own step, which averages to a gradient.
- **With the Pyth feed, market-marked APR at the solved fee is near zero:** a median of −0.9% over the cells (10th to
  90th percentile −14% to +2%), negative in 55% of them; live −40%.

**The same slice over two years** (`compare-2y-*.png`: the four sets at 30, 48, 76 and 120 bp and at the solved fee;
`heatmap-rpf-donation-{2y,gena2y,real2y,real2y-pyth}*`; 32 × 32 cells, the same point and fees; `-abs-scale-2y.png`
on F4-2y's colour scales; `compare-real-1y-2y-*.png`: the real tape over one and two years):
- **The paths:**
  - F4: seeds 4001–4500 over 2025-01-01 .. 2026-12-05 (`SCAN_WINDOW=2025-26`).
  - Generator A: its full-record calendar (from 2024-01-02, full-history donors, so in-sample) cropped to
    2025-01-01 .. 2026-10-31, where its history ends (668 days), seeds 0–499 (`--source gena2y`).
  - The real tape over the F4 window, as its own feed and with the real Pyth feed (from 2025-03-24, gaps filled).
- **Each cap is live's own worst-10% weekly TRD on its paths:** 70.5% (F4), 117% (Generator A), 12.1% and 14.6% (the
  tape, one path: its worst week). Live has gm60 0.50% on F4 (7.9% losing windows), 5.55% on Generator A (6.3%),
  4.95% and 4.31% on the tape.

| paths | best point's cell (RPF 0.43, no donation) | peak at the solved fee, no donation (3-cell mean) | 0.5% donation | highest RPF under the cap |
|---|---|---|---|---|
| F4, 500 | gm60 4.9% at 59 bp | 4.7% at RPF 0.43 | 2.0% | 0.54 |
| Generator A, 500 | 5.9% at 94 bp | 6.6% at RPF 0.47 | 6.9% | 0.56 |
| real tape, feed = tape | 6.0% at 76 bp | 8.2% at RPF 0.58 | about 8% | 0.70 |
| real tape, Pyth feed | 6.4% at 48 bp | 9.1% at RPF 0.65 | about 8% | 0.67 |

- **Over two years only F4 has the flame, and it is sharper.** Its peak stays at RPF 0.43, falls to 2% at 0.5%
  donation and to about zero at 1%.
- **Generator A and the real tape have stripes:** gm60 at the solved fee rises with RPF until the cap binds, and
  donation changes it little.
- **The real two years look like Generator A, not F4,** with the best RPF around 0.6–0.7. So the F4 peak at RPF 0.42
  is an F4 result over both horizons.

**The Pyth feed (corrected 2026-12-09).** Every real-Pyth result above was re-run on
`data/extended/btcusd-feed-20250324-20261205.npz`, real Pyth Pro to 2026-12-05 (`scripts/fetch_pyth_pro.py`,
`scripts/build_pyth_feed.py`).
- **The first runs' feed** ended at 2026-11-29, with a Binance-based stand-in from 2026-11-09. Its last price was held
  through the −28% fall of Dec 3–5.
- **What moved:** gm60, the fees and the caps hardly changed (cap 14.3% → 14.6%). The end-of-window market marks of
  paths that keep re-pegging rose by about 10–15 pp. Paths that freeze end where they did.

**The heatmap figures (redrawn 2026-12-09)** put every cell at the point's own base fee, so only the two scanned
parameters change: 44.2 bp for f4-gm60-8d, 80.5 bp for f4-cvar and 47.6 bp for f4-drv. The comparison figures'
last column is that fee too.
- Numbers in the text above marked "at the solved fee" or "at the cap" come from each cell's fee solved within the
  tail cap.
- `heatmap.py --fee solved` redraws those views. It works with `--plot`, `--chain`, `--peg`, `--driver` and
  `--compare`.

## Results: the RPF driver under a tighter tail, the real-crash stress set, a volatility-gated fee (2026-12-09/10)

Both runs use `--fee-mode searched`: the fee is a dimension, each candidate runs at its own fee (one cell per path),
and the tail cap is a penalty, the objective (median gm60 less the peg expense) less 1 × the excess of the worst-10%
weekly TRD mean over the cap. Dimensions: calm RPF, storm gap, trigger, donation and fee; trend lean off and the rest
at f4-drv's fixed values. F4 seeds 1–3000, 80 generations × 16. Validation tables read each candidate at its own
fixed fee (live at 30 bp); cells are score / gm60 median / mean APY at fundamental value, %.

**`f4-drv-soft`: the cap at 0.8× live** (`results/f4-drv-soft/launch.sh`). Best: calm 0.273, storm 0.871, trigger
2.42×, 43.3 bp. Validation `driver.py --set compare` (`compare-chain.sh`):

| Set | f4-drv-soft (0.27 / 0.87) | f4-drv best (0.37 / 0.70) | live |
| --- | --- | --- | --- |
| F4 held-out, 4001–5000 | 2.64 / 3.63 / 5.66 | 4.36 / 5.86 / 7.76 | 1.76 / 2.84 / 5.60 |
| F4 2025–26, 4001–4500 | 1.77 / 3.08 / 5.97 | 3.55 / 5.63 / 8.02 | −0.21 / 0.50 / 5.66 |
| Generator A | 6.69 / 7.10 / 7.67 | 10.31 / 11.21 / 11.43 | 8.74 / 9.51 / 9.90 |

- **The tighter cap buys one number,** the worst-week tail on F4 (0.82× live), and costs return on every set; losing
  60-day windows rise from 0.3% to 2.2%.
- **The tail is set mostly by calm RPF.** In f4-drv's calm × storm heatmap at 43 bp, calm 0.43 → 0.28 takes the tail
  from about 1.05× to 0.66–0.90× live, while storm 0.42 → 0.95 adds only 0.04–0.24×. So the optimiser lowered calm
  RPF and raised storm RPF to win back return.

**The stress set** (`stress.py`): the four real tapes cut at every day from Nov 10 to Dec 5 (and 12:00 on Dec 3–5,
and 20:00 on Dec 5, the end of the data), 116 windows. It is a check, not a target: one crash seen through two feeds.
- **Only the final leg separates policies** (Dec 3–5, −28% in three days). Share of those windows ending above 20%
  TRD: f4-drv-soft 21%, f4-drv best 0%, the ridge point 0.33/0.95 17%, static 0.42 6%, live 25%.
- **The generated paths order them the other way:** at F4 and Generator A path ends, f4-drv-soft ends above 20% less
  often than f4-drv's best (1.3% vs 2.3% on F4 held-out).

**`f4-drv-volfee`: a volatility-gated base fee, cap at 1.0× live** (`results/f4-drv-volfee/launch.sh`). The research
policy vol_lean: base fee × (volatility / 50%/yr)^e, clamped to 15–150 bp, the volatility from the reports at a
half-life of 1 h–7 d (searched), e from −2 to 2 (searched). Best: calm 0.371, storm 0.747, trigger 2.26×, 48.3 bp,
**e +0.17**, half-life 47 h (the top 30: e 0.05–0.28). Validation `driver.py --set volfee` (`validate-chain.sh`):

| Policy | F4 held-out | F4 2025–26 | Generator A | real tapes (mean of 4) |
| --- | --- | --- | --- | --- |
| best, e +0.17 | 4.52 / 6.05 / 8.03 | 3.67 / 5.92 / 8.31 | 10.58 / 11.60 / 11.79 | 4.94 / 6.52 / 9.75 |
| the same, e 0 | 4.48 / 6.02 / 7.97 | 3.54 / 5.86 / 8.23 | 10.57 / 11.42 / 11.70 | 5.23 / 6.57 / 9.80 |
| the same, e +0.01 (floor control) | 4.47 / 6.01 / 7.97 | 3.55 / 5.82 / 8.22 | 10.57 / 11.48 / 11.72 | 5.24 / 6.59 / 9.80 |
| the same, e +0.5 | 4.58 / 6.23 / 8.14 | 3.92 / 5.99 / 8.37 | 10.60 / 11.64 / 11.93 | 4.79 / 6.51 / 9.79 |
| the same, e +1 | 4.58 / 6.24 / 8.12 | 3.73 / 5.99 / 8.39 | 10.71 / 11.72 / 11.97 | 3.84 / 6.16 / 9.28 |
| f4-drv best | 4.36 / 5.86 / 7.76 | 3.55 / 5.63 / 8.02 | 10.31 / 11.21 / 11.43 | 5.24 / 6.43 / 9.54 |
| live | 1.76 / 2.84 / 5.60 | −0.21 / 0.50 / 5.66 | 8.74 / 9.51 / 9.90 | 2.67 / 4.21 / 6.32 |

- **The gate is nearly a wash.** On the generated sets a lower fee in calm adds 0.1–0.3 pp to gm60 and APY at e
  0.5–1, and 0.0–0.4 to the score; the weekly tail rises from 1.02× to 1.03–1.05× live. On the real tapes e ≤ 0.5
  leaves gm60 and APY unchanged and costs 0.3–0.4 in score (peg expense); e 1 costs on all three.
- **The arbitrageur's sizing floor** drops to 15 bp at any e ≠ 0 (no on-chain counterpart). The e +0.01 control is
  within 0.06 of e 0 on the generated sets; on a single real tape it moves the score by up to ±0.8.
- **The real-crash ending is no worse with the gate:** in the stress set's final leg, 0% of windows end above 20% TRD
  at e ≥ 0.17, 8% at e 0, 0% for f4-drv's best.
- **The edge over f4-drv's best is the RPF settings:** at e 0, storm 0.75 at 2.26× beats storm 0.70 at 2.21× by 0.12 on
  F4 held-out and 0.26 on Generator A, and ties on the other two sets.

**F4 with deleveraging cascades (2026-12-10).** The generator's fifth version adds cascades: 48–96 h waterfalls of
about 25–48%, about 0.5 a year, each followed by a partial refill (REPORT.md section 4). `SCAN_F4=cascade` selects
it (the default since the f4c-drv run below); `chop` switches cascades off, and reproduces the earlier F4 tables
exactly. The question was whether
it could replace the real-crash stress set, so the stress set's policies ran on held-out seeds 4001–5000, with and
without cascades (`results/f4-cascade/check-chain.sh`). Score / gm60 / mean APY at each own fixed fee, %; the weekly
tail (worst-10% mean of each path's worst week) as × live on the same paths:

| Policy | without cascades | with cascades | weekly tail without → with |
| --- | --- | --- | --- |
| f4-drv-soft (0.27 / 0.87) | 2.64 / 3.63 / 5.66 | 2.84 / 3.99 / 6.47 | 0.82× → 0.86× |
| f4-drv best (0.37 / 0.70) | 4.36 / 5.86 / 7.76 | 4.62 / 6.21 / 8.45 | 1.00× → 0.97× |
| ridge (0.33 / 0.95) | 4.69 / 6.20 / 8.30 | 4.89 / 6.63 / 9.20 | 0.99× → 0.98× |
| static 0.42 | 4.01 / 5.49 / 7.37 | 4.21 / 5.71 / 7.74 | 1.03× → 1.01× |
| live | 1.76 / 2.84 / 5.60 | 1.77 / 2.85 / 5.94 | 41.3% → 44.4% |

- **35% of the held-out 2026 paths hold a cascade** (0.43 a path; 61% over 2025–26). Only 0.8% end inside one, and
  2.1% within 14 days of its bottom (`cascade_tags.py`).
- **Every tail rises, and the order stays.** The weekly tail and the peak TRD (each path's deepest moment) rise for
  every policy, and the ranking of the policies does not change.
- **On the 352 paths with a cascade, the 0.27/0.87 point is shallower than f4-drv's best:**
  - its peak TRD is 2.5 pp lower on average (5.7 pp over 2025–26);
  - it is more than 5 pp shallower on 21% of those paths and more than 5 pp deeper on 6%;
  - on the 21 paths that end within 14 days of a cascade's bottom, 21% end above 10% TRD, against 29%.
- **That holds whatever came before the cascade.** With 20% or more already fallen in the 30 days before the waterfall
  (35 paths, the closest to the real Dec 2–5 second leg), its peak TRD is 23.3% against 27.6%. The difference does not
  depend on the fall behind it (correlation −0.02).
- **Only the ridge point (storm 0.95) is deeper than f4-drv's best on cascades** (+1.3 pp on average; 13% of paths
  more than 5 pp deeper, 5% shallower). That is the direction the real tapes showed.
- **The vol-gated fee is still a wash on cascades.** At e +0.17 the score is 4.78 against 4.70 at e 0, and the
  weekly tail is 43.9% against 43.4%.

**So F4 with cascades cannot replace the real-crash check.** Optimised under its weekly-tail cap, it would still favour
calm 0.27 / storm 0.87, the setting that ended about 25% deep on the Binance tapes. Either the real ending turns on
something F4 does not generate (the tape's own sub-hour moves; on the Pyth 2026 tape the two points tied), or it is
one event. As an optimisation set, it is more realistic in crash frequency and changes the scores by +0.0–0.3.

**Run `f4c-drv`: the driver re-optimised on F4 with cascades (2026-12-10).** Cascades are now gridscan's default
(`SCAN_F4=cascade`; optimize.py records the variant in config.json, and a run without one ran on `chop`). The run:
- dims rpf, hot_gap, hot_k, donation and fee (searched), the rest fixed at f4-drv's;
- weekly tail capped at 1.0× live (44.9% on seeds 1–3000 with cascades; live scores 2.05% there);
- 80 generations × 16 from f4-drv's best, about 3 h on 14 blades (`results/f4c-drv/launch.sh`).

Best: **calm 0.359 / storm 0.853, hot at 2.53×, no donation, 46.9 bp**, 4.74% on the training paths with its weekly
tail at 44.7% (at the cap). The top 30 are all within calm 0.354–0.369, storm 0.82–0.87, 2.45–2.63×, 45.6–48.3 bp,
and all sit at the cap (44.1–44.9%). Validation (`validate-chain.sh`), each policy at its own fixed fee, live at
30 bp; score / gm60 median / mean APY at fundamental value, %:

| Set | f4c-drv (0.36 / 0.85, 46.9 bp) | f4-drv best (0.37 / 0.70, 47.6 bp) | ridge (0.33 / 0.95, 47.6 bp) | static 0.42 (44.2 bp) | live |
| --- | --- | --- | --- | --- | --- |
| F4 held-out 2026, with cascades | 4.59 / 6.14 / 8.46 | 4.62 / 6.21 / 8.45 | 4.89 / 6.63 / 9.20 | 4.21 / 5.71 / 7.74 | 1.77 / 2.85 / 5.94 |
| weekly tail, × live | 0.97× | 0.97× | 0.98× | 1.01× | 44.4% |
| F4 2025–26, with cascades | 3.61 / 5.92 / 8.69 | 3.70 / 6.02 / 8.70 | 4.00 / 6.36 / 9.46 | 3.28 / 5.59 / 7.78 | −0.31 / 0.55 / 6.04 |
| Generator A | 9.78 / 10.68 / 10.99 | 10.31 / 11.21 / 11.43 | 10.35 / 11.29 / 11.58 | 10.20 / 11.29 / 11.56 | 8.74 / 9.51 / 9.90 |
| real 2026, Binance | 3.58 / 5.94 / 8.99 | 3.72 / 5.89 / 9.07 | 3.75 / 6.08 / 10.37 | 1.44 / 5.16 / 7.15 | 1.14 / 3.98 / 6.04 |
| real 2026, Pyth | 5.79 / 5.98 / 10.83 | 5.75 / 6.00 / 10.06 | 5.82 / 6.49 / 11.24 | 2.72 / 5.24 / 7.55 | 2.64 / 3.60 / 5.99 |
| real 2025–26, Binance | 5.65 / 7.12 / 9.46 | 4.76 / 6.72 / 9.07 | 5.87 / 7.30 / 10.42 | 2.91 / 5.48 / 7.29 | 3.26 / 4.95 / 6.84 |
| real 2025–26, Pyth | 6.50 / 7.00 / 9.89 | 6.72 / 7.12 / 9.97 | 6.90 / 7.59 / 10.89 | 4.50 / 5.98 / 8.12 | 3.65 / 4.31 / 6.42 |
| stress set: windows ending > 20% TRD | 1.7% | 0.0% | 3.4% | 1.3% | 5.2% |
| stress set, Dec 3–5 ends: > 20% / mean end TRD | 8.3% / 6.6% | 0.0% / 4.3% | 16.7% / 7.7% | 6.2% / 6.2% | 25.0% / 13.5% |

- **It is the f4-drv point again, traded along a flat line.** A higher storm RPF with a stricter trigger (hot 6% of
  the time against 8%) gives the same profit-weighted RPF (0.441 for both on the held-out paths) and the same weekly
  tail (0.97× live). On cascade F4 the two are 0.03 apart (held-out) and 0.09 apart (2025–26), less than the
  training-to-held-out drop (4.74 → 4.59).
- **Elsewhere it is no better.** It is 0.5 lower on Generator A, mixed on the real tapes (+0.9 on 2025–26 Binance,
  −0.1 to −0.2 on two others), and ends deeper on the real Dec 3–5 fall: more than 5 pp deeper than f4-drv's best in
  4.3% of the stress windows, never more than 5 pp shallower.
- **The ridge still scores higher (+0.3 held-out) and ends deeper on the real crash.** The run never went there (one
  candidate in 1,280 had a storm RPF above 0.9): on the training paths its weekly tail is over the cap
  (`driver-compare-train`, seeds 1–3000, each at its own fee; live 44.5% at 30 bp):

  | Seeds 1–3000 | score / gm60 / mean APY, % | weekly tail | × live |
  | --- | --- | --- | --- |
  | f4c-drv (46.9 bp) | 4.69 / 6.32 / 8.58 | 45.8% | 1.03× |
  | f4-drv best (47.6 bp) | 4.77 / 6.40 / 8.56 | 46.2% | 1.04× |
  | ridge (47.6 bp) | 4.96 / 6.79 / 9.33 | 47.4% | 1.06× |
  | static 0.42 (44.2 bp) | 4.34 / 5.83 / 7.79 | 46.9% | 1.05× |

  At λ 1 its 2.5 pp over the cap costs more than its +0.3. The ridge's weekly tail less the f4c-drv point's: +1.6 pp
  here, +0.65 held-out, +2.9 over 2025–26, −0.6 on Generator A.
- **The weekly tail is jittery, and the cap selects the lucky draws.** On the same paths, the 680 candidates within
  0.01 RPF, 0.03 storm RPF, 0.1 in k and 1.5 bp of the best range 44.1–46.0% (sd 0.3 pp, unrelated to the fee); 32%
  are under the cap. The best's 44.7% is one of the low draws: the neighbourhood's typical value is about 45.1%, and the
  check measures 45.8%. So a 1.0× cap holds about 1.01–1.03× in practice. The live pool's 44.9% (the optimizer's, with
  the driver's hourly update on, RPF unchanged) against 44.5% here (the driver off) is the same jitter.
- **So cascades do not move the optimum.** f4-drv's best (0.37 / 0.70 at 2.21×, 47.6 bp) stays the pick: equal on
  cascade F4, better on Generator A and on the real crash's ending.

**Run `f4c-drv97`: the same at a 0.97× cap (2026-12-10).** The 1.0× cap held about 1.01–1.03× in a fresh
evaluation because the cap keeps the low draws of a jittery statistic, so this run caps at 0.97× live (43.6%),
otherwise as f4c-drv and started at its best (`results/f4c-drv97/launch.sh`; 80 generations, about 3.2 h). Best:
**calm 0.293 / storm 0.855, hot at 2.11×, no donation, 44.5 bp** (4.27% in sample; top 30 within calm 0.289–0.295,
storm 0.84–0.89, 2.09–2.17×, 43.0–44.5 bp). Each policy at its own fixed fee, live at 30 bp; score / gm60 / mean APY
at fundamental value, %; the weekly tail as × live; peak TRD (each path's deepest moment) as average / worst-10% mean:

| Set | f4c-drv97 (44.5 bp) | f4c-drv (46.9 bp) | f4-drv best (47.6 bp) | live (30 bp) |
| --- | --- | --- | --- | --- |
| F4 held-out 2026 | 4.13 / 5.60 / 7.98 | 4.59 / 6.14 / 8.46 | 4.62 / 6.21 / 8.45 | 1.77 / 2.85 / 5.94 |
| weekly tail; peak TRD | 0.94×; 15.9 / 52.0 | 0.97×; 17.0 / 53.6 | 0.97×; 17.1 / 53.8 | 44.4%; 15.8 / 54.1 |
| training seeds, fresh | 4.15 / 5.65 / 8.07 | 4.69 / 6.32 / 8.58 | 4.77 / 6.40 / 8.56 | 2.06 / 2.99 / 6.02 |
| weekly tail; peak TRD | 0.985×; 16.7 / 56.5 | 1.03×; 17.7 / 59.1 | 1.04×; 17.7 / 59.5 | 44.5%; 15.8 / 56.9 |
| F4 2025–26 | 3.08 / 5.22 / 8.28 | 3.61 / 5.92 / 8.69 | 3.70 / 6.02 / 8.70 | −0.31 / 0.55 / 6.04 |
| weekly tail; peak TRD | 0.97×; 29.7 / 80.3 | 1.00×; 32.2 / 82.9 | 1.02×; 32.1 / 85.6 | 71.9%; 29.3 / 83.9 |
| Generator A | 8.74 / 9.43 / 9.77 | 9.78 / 10.68 / 10.99 | 10.31 / 11.21 / 11.43 | 8.74 / 9.51 / 9.90 |
| weekly tail; peak TRD | 0.96×; 6.7 / 21.3 | 1.05×; 7.7 / 24.0 | 1.08×; 7.8 / 24.7 | 19.1%; 7.3 / 22.8 |
| stress set, Dec 3–5 ends: > 20% / mean end TRD | 25.0% / 10.2% | 8.3% / 6.6% | 0.0% / 4.3% | 25.0% / 13.5% |

- **It does what the cap asks.** In a fresh evaluation on its own training paths the weekly tail is 0.985× live
  (the jitter now +0.26 pp), and 0.94–0.97× elsewhere. Peak TRD matches live's on average and is lower in the
  worst 10% on every set.
- **It costs about 0.5 of score against the 1.0× points** (0.5 pp of mean APY), and on Generator A its gain over
  live is gone (8.74 against 8.74).
- **The tighter tail lowers the calm RPF again** (0.29, profit-weighted 0.42 against 0.44), as the 0.8× run did, and
  that is again what ends deep on the real Dec 3–5 fall: 25% of those windows end above 20% TRD, as live's do; it
  ends more than 5 pp deeper than f4-drv's best in 12.9% of the stress windows and never more than 5 pp shallower.

Tooling: `evaluate.py` runs vol_lean when a candidate sets `policy_params.9` or up (space.py `vol_e`, `vol_hl`,
`vol_min_fee`), padding the others at e 0, report_lean bit for bit (checked on two paths); vol_lean grids in
`driver.py` sweep fees to 120 bp (vol_lean refuses a base fee above its 150 bp ceiling). `SCAN_END` takes `MMDD[HH]`
(scans/lib/gridscan.py), which the stress windows use.

## Results: by calendar year, time in discount, total loss, and the lowest weekly tail at a score floor (2026-12-10/11)

### Windows by calendar year

`SCAN_WINDOW=y2018` .. `y2026` with `SCAN_KLINES=$HOME/data/gena-native-ext` (the extended Binance 1 s source, on the
cluster):
- F4 runs fresh from the real price on 1 January (`gridscan.f4_window_path`).
- The real tape is cropped to the year. `y2026` ends on 2026-12-05 20:00, like the `2026` window.
- `--source genay` is Generator A on its extended source with same-year donors (generator_a/extended/README.md),
  cropped to the window and opened at the real price.

`optimize.py --source2 genay --ids2 ...` optimises the mean of the two sources' objectives; the cap stays on F4.

The per-year runs (`results/years/launch.sh`: y2026, y2025, y2024; `driver.py --set years`; `years_table.py` for the
walk-forward table) were stopped before they finished, for the questions below. A year's parameters are judged on that
year's tapes only.

### How often and how long TRD is on (`trd_time.py`, `results/trd-time/`)

This compares f4-drv best with live on 2026, from hourly traces. The share of hours with TRD above 5%:

| | f4-drv best | live |
|---|---|---|
| real tape | 13% | 18% |
| F4 median | 5% | 5% |
| Generator A median | 30% | 10% |

On Generator A, f4-drv best stays in discount longer: the median longest stretch above 5% is 58 days against 26.
About half of that gap comes from its EMAs and trend gate; its step limits and fee add little.

`pps_trace.py` (`results/pps-trace/`) draws pricePerShare and redemption value hour by hour for a run's best point
against live. It works on the real 2026 tape (`SCAN_ORACLE=pyth` for the real Pyth feed), an F4 seed or a
Generator A seed.

### Total loss: redemption value gone at some point on the path (`loss_probe.py`, `results/loss-probe/`)

The share of 2026 paths whose highest TRD reaches 100%:

| setting | F4 | Generator A |
|---|---|---|
| live | 0.5% | 5.0% |
| f4-drv best | 0.8% | 10.3% |

Bringing Generator A under 1% took static RPF 0.30 or a 3% donation. Either one leaves the score below 0 and mean APY
near 1%. The `driver.py` tables now carry this share as `loss%`. `optimize.py --loss-cap` (a hard cap per source) is
built but no run has used it; the run below replaced it.

### `mintail-y2026-g1`: the lowest weekly tail with the score at least 1%

**Method:**
- `--minimize-tail --floor 0.01`: a candidate's value is minus its weekly tail (the mean of the worst 10% of paths'
  worst-week mean TRD) when its score (the median gm60 less the peg expense) is at least 1%.
- Below the floor the value is −10 − 10 × the shortfall, so every candidate at the floor ranks above every one below
  it.
- 11 dimensions: RPF, the driver (storm gap and threshold), donation, fee, fallback fee, fast EMA, slow/fast ratio,
  trend gate, step cap and the pool's step limit.
- 16 candidates × 90 generations on cascade F4 2026 seeds 1–2000, about 2.7 h on 14 blades.

**The pick on fresh paths (`finalists.py`).** The candidates were:
- the best evaluation;
- the final CMA-ES mean;
- the 5 best distinct feasible candidates (at least 0.1 apart in the search coordinates).

Each ran at its own fee on F4 seeds 6001–7000, which neither the search nor the checks used. The pick is the lowest
tail with the score at least 1%. It was the best evaluation, g88c4 (`finalists.txt`):

| on seeds 6001–7000 | tail | score | gm60 | APY | total loss |
|---|---|---|---|---|---|
| the pick (g88c4) | 31.6% | 1.09% | 1.81% | 4.21% | 0.1% |
| live, 30 bp | 44.5% | 2.18% | 3.29% | 6.25% | 0.3% |

The pick's settings:
- RPF 0.336, storm RPF 0.358 at 2.28× (the driver is nearly off), donation 0.
- Fee 50.9 bp. The fallback fee is 8%, the top of its range; it is the fee on any swap that doesn't move toward the
  report.
- Fast EMA 0.93 h, slow 1.19 h, trend gate 0.41%.
- Step cap 0.115%, pool step limit 0.25%.

**Checks.** `driver.py --set compare --at "$(cat chosen.json)"`, at own fees (the pick 50.9 bp, live 30 bp):

| | tail | score | gm60 | APY | total loss |
|---|---|---|---|---|---|
| F4 held-out (4001–5000), the pick | 36.6% | 0.93% | 1.68% | 4.13% | 0.3% |
| F4 held-out, live | 45.1% | 2.05% | 3.11% | 6.16% | 0.3% |
| Generator A 2026 (2001–2500), the pick | 50.2% | 3.08% | 3.61% | 5.61% | 2.6% |
| Generator A 2026, live | 66.4% | 4.42% | 5.06% | 8.09% | 3.8% |
| real tape (Binance), the pick | 7.8%* | 2.39% | 2.94% | 4.34% | 0 |
| real tape (Binance), live | 12.4%* | 1.14% | 3.98% | 6.04% | 0 |
| real tape (Pyth feed), the pick | 3.2%* | 1.76% | 1.87% | 4.45% | 0 |
| real tape (Pyth feed), live | 14.6%* | 2.64% | 3.60% | 5.99% | 0 |

\* the path's single worst week.

**Each path's worst week by percentile.** All at 47.6 bp, f4-drv best's own fee and the sweep fee nearest the pick's;
live at 30 bp (`trd-percentile.png`):

| | p50 | p90 | p99 | tail | paths above 50% |
|---|---|---|---|---|---|
| F4: the pick | 3.2 | 21.8 | 55.5 | 37.5 | 1.8% |
| F4: f4-drv best | 8.9 | 30.5 | 67.0 | 46.0 | 2.5% |
| F4: live | 7.6 | 28.5 | 67.5 | 45.1 | 2.7% |
| Generator A: the pick | 7.1 | 27.2 | 85.3 | 50.8 | 3.0% |
| Generator A: f4-drv best | 15.9 | 58.9 | 180.7 | 107.0 | 12.8% |
| Generator A: live | 8.6 | 34.4 | 101.4 | 66.4 | 4.8% |

**Findings:**
- **On F4 most of the gain is the fee.** Live at the same 47.6 bp has an F4 tail of 34.9%, against the pick's 37.5%.
  On Generator A the pick is better than live at that fee (50.8% against 60.8%). Live's score above 30 bp has not been
  measured: the compare scores live at 30 bp only.
- **The tail is noisy.** The same point gave 31.6% and 36.6% on two fresh sets of 1,000 paths (bootstrap ±4 pp).
  Differences from live on the same paths are steadier.
- **Total loss on Generator A is 2.6%**, still above 1%. In the fee sweep both the pick and live go under 1% only near
  75 bp, where their scores are unknown.
- **On the real tape** (`results/pps-trace/pps-mintail-y2026-g1-y2026-real{,-pyth}.png`):
  - The pick avoids live's February–April discount (up to 18% on the Binance feed).
  - Both carry 3–6% from mid-August to November.
  - The last days are a coin flip, set by when each pool moved its price scale before the tape ends mid-crash: on the
    Binance feed the pick ends at 26.8% TRD and live at 6.9%; on the Pyth feed the pick ends at 0 and live at 41%.
  - pricePerShare ends at 1.040–1.042 against live's 1.055–1.056.
- **Search progress** (`progress.png`): the best tail on the search paths fell from 36.6% (generation 0) to 29.6%.
  The population's median converged to about 31.5%.

### `mintail-y2026-fg75`: the lowest weekly tail on F4 and Generator A together

**Method** (`results/mintail-y2026-fg75/launch.sh`). As `mintail-y2026-g1`, with these changes:
- Two sources in every generation: cascade F4 2026 seeds 1–2000 and same-year Generator A 2026 seeds 1–1000.
- A wider tail: the mean of the worst 25% of the paths' worst-week mean TRD (CVaR75). The value is the mean of the two
  sources' tails (`--tail-both`).
- The score (the median gm60 less the peg expense) must be at least 1% on each source (`--floor-each`).
- The fallback fee's range is widened to 10%, because g1 ended at its 8% bound.
- 16 candidates × 80 generations from live, about 230 s each (5.1 h on 14 blades).

**The pick on fresh paths** (`finalists.py`, F4 6001–7000 and Generator A 3001–3500, each at its own fee). The best
evaluation (g75c2, 21.7% on the search paths) came back at 24.3% / 22.2%. The pick is g61c11 (22.6% in the search),
whose tail held on fresh paths:

| on fresh paths | F4 tail | F4 score | F4 APY | Gen A tail | Gen A score | Gen A APY |
|---|---|---|---|---|---|---|
| the pick (g61c11) | 23.9% | 1.23% | 3.65% | 21.1% | 2.48% | 4.02% |
| live, 30 bp | 29.9% | 2.18% | 6.25% | 40.8% | 4.43% | 7.69% |

The pick's settings:
- RPF 0.273 in calm and 0.553 in storms (the 8 h variance rate at least 2.05× the 10-day one). Donation 0.01%.
- Fee 25.8 bp, fallback fee 2.09%.
- Fast EMA 1.19 h, slow 3.14 h, trend gate 0.18%.
- Step cap 0.28%, pool step limit 2.23%.

**Checks.** `driver.py --set compare --at "$(cat chosen.json)"`, at own fees (the pick 25.8 bp, g1 50.9 bp, live 30 bp):

| | tail | score | gm60 | APY | ends above 20% | total loss |
|---|---|---|---|---|---|---|
| F4 held-out (4001–5000), the pick | 24.2% | 0.97% | 1.53% | 3.55% | 1.9% | 0.2% |
| F4 held-out, g1's pick | 22.7% | 0.93% | 1.68% | 4.13% | 1.7% | 0.3% |
| F4 held-out, live | 30.8% | 2.05% | 3.11% | 6.16% | 2.2% | 0.3% |
| Generator A 2026 (2001–2500), the pick | 20.6% | 2.41% | 2.54% | 4.14% | 3.1% | 1.0% |
| Generator A 2026, g1's pick | 32.3% | 3.08% | 3.61% | 5.61% | 19.4% | 2.6% |
| Generator A 2026, live | 42.3% | 4.42% | 5.06% | 8.09% | 14.8% | 3.8% |
| real tape (Binance), the pick | 3.5%* | 2.21% | 2.27% | 3.48% | 0 | 0 |
| real tape (Binance), g1's pick | 7.8%* | 2.39% | 2.94% | 4.34% | 1 path | 0 |
| real tape (Binance), live | 12.4%* | 1.14% | 3.98% | 6.04% | 0 | 0 |
| real tape (Pyth feed), the pick | 1.2%* | 1.01% | 1.09% | 3.65% | 0 | 0 |
| real tape (Pyth feed), g1's pick | 3.2%* | 1.76% | 1.87% | 4.45% | 0 | 0 |
| real tape (Pyth feed), live | 14.6%* | 2.64% | 3.60% | 5.99% | 1 path | 0 |

\* the path's single worst week. The tails here are this run's (CVaR75), so g1's and live's differ from the table
above. The search's best points at gens 49 and 75 on the real tape (`real-now.sh`, `driver-compare-real{,-pyth}-g{49,75}.txt`):
worst week 1.6% / 1.6% (Binance) and 2.1% / 1.1% (Pyth).

**Each path's worst week by percentile.** At the sweep fee nearest each pick's own (`trd-percentile.png`):

| | p50 | p90 | p99 | tail | paths above 50% |
|---|---|---|---|---|---|
| F4: the pick, 23.8 bp | 5.4 | 24.0 | 54.4 | 25.7 | 1.4% |
| F4: g1's pick, 47.6 bp | 3.2 | 21.8 | 55.5 | 23.5 | 1.8% |
| F4: live, 30 bp | 7.6 | 28.5 | 67.5 | 30.8 | 2.7% |
| F4: live, 23.8 bp | 9.1 | 31.4 | 72.7 | 33.5 | 3.0% |
| Generator A: the pick, 23.8 bp | 3.4 | 20.3 | 50.1 | 22.1 | 1.2% |
| Generator A: g1's pick, 47.6 bp | 7.1 | 27.2 | 85.3 | 32.6 | 3.0% |
| Generator A: live, 30 bp | 8.6 | 34.4 | 101.4 | 42.3 | 4.8% |
| Generator A: live, 23.8 bp | 12.5 | 44.2 | 148.7 | 52.3 | 8.0% |

**Findings:**
- **The gain is the settings, not the fee.** The pick's fee is below live's, and live at the same fee is worse on both
  sources (F4 33.5%, Generator A 52.3%). g1's F4 gain was its higher fee.
- **Generator A gains most:** the tail halves, paths ending above 20% TRD fall from 14.8% to 3.1%, the market mark's
  p10 is +1.6% (live −29.9%) and total loss is 1.0%.
- **On F4 alone it doesn't beat g1's pick,** which was tuned on F4 only and is slightly better there on the tail and
  the median worst week.
- **The cost is yield:** about half of live's gm60 and APY on every set. The F4 score sits at the 1% floor (0.97% on
  held-out paths), so the floor is what binds.
- **The storm RPF works:** it is on only 3–8% of the time, but lifts the profit-weighted RPF from 0.273 to 0.32–0.37.
  g1's pick (0.336 / 0.358) was effectively static.
- **Search progress** (`progress.png`): the best tail on the search paths fell from 32.3% (generation 0) to 21.7%;
  the population's median converged to about 25%.
- **On the real tape with the Pyth feed** (`pps_trace.py --at chosen`,
  `results/pps-trace/pps-mintail-y2026-fg75-chosen-y2026-real-pyth.png`): pricePerShare ends at 1.033 (live 1.055),
  redemption at 1.012 (live 0.623); TRD peaks at 4.1% (live 47%). Half of the year's +3.3% came in the
  November–December crash, which led to the next run.

### `mintail-y2026-fg75-f15`: the same with the score at least 1.5%

**Method** (`results/mintail-y2026-fg75-f15/launch.sh`): `mintail-y2026-fg75` with the floor raised from 1% to 1.5%
on each source, because fg75's pick earned little on the real tape outside the late crash. The same seed, start (live),
paths, bounds and 80 generations. The blades kept each path's built inputs for the run (`--cache-inputs f4,genay`):
76 s a generation instead of about 230 s, 1.8 h in all.

**The pick on fresh paths** (F4 6001–7000 and Generator A 3001–3500, each at its own fee) is g67c8 (25.1% in the
search):

| on fresh paths | F4 tail | F4 score | F4 gm60 | F4 APY | Gen A tail | Gen A score | Gen A gm60 | Gen A APY |
|---|---|---|---|---|---|---|---|---|
| the pick (g67c8) | 21.9% | 1.61% | 2.26% | 3.80% | 24.6% | 3.02% | 3.27% | 3.92% |
| live, 30 bp | 29.9% | 2.18% | 3.29% | 6.25% | 40.8% | 4.43% | 5.22% | 7.69% |

The pick's settings:
- Static RPF 0.336: the storm RPF is the same (0.336 at 5.52×), so the search turned the driver off.
- Fee 32.7 bp, fallback fee 9.4%. Donation 0.
- Fast EMA 0.55 h, slow 1.06 h, trend gate 0.25%.
- Step cap 0.18%, pool step limit 0.21%.

It is close to g1's pick (RPF 0.336 / 0.358, short EMAs, small steps) at a much lower fee (32.7 against 50.9 bp).

**Checks.** `driver.py --set compare`, at own fees (the pick 32.7 bp, fg75's 25.8 bp, g1's 50.9 bp, live 30 bp):

| | tail | score | gm60 | APY | ends above 20% | total loss |
|---|---|---|---|---|---|---|
| F4 held-out (4001–5000), the pick | 23.1% | 1.37% | 2.07% | 3.72% | 1.8% | 0.3% |
| F4 held-out, fg75's pick | 24.2% | 0.97% | 1.53% | 3.55% | 1.9% | 0.2% |
| F4 held-out, g1's pick | 22.7% | 0.93% | 1.68% | 4.13% | 1.7% | 0.3% |
| F4 held-out, live | 30.8% | 2.05% | 3.11% | 6.16% | 2.2% | 0.3% |
| Generator A 2026 (2001–2500), the pick | 27.0% | 3.00% | 3.24% | 4.63% | 5.3% | 1.8% |
| Generator A 2026, fg75's pick | 20.6% | 2.41% | 2.54% | 4.14% | 3.1% | 1.0% |
| Generator A 2026, g1's pick | 32.3% | 3.08% | 3.61% | 5.61% | 19.4% | 2.6% |
| Generator A 2026, live | 42.3% | 4.42% | 5.06% | 8.09% | 14.8% | 3.8% |

The own-fee values are log-linear between the sweep fees around each fee (30 and 37.8 bp for the pick), and that is
not exact. The fallback sweep below runs the pick at exactly 32.7 bp on the same paths: F4 tail 24.2%, score 1.57%,
gm60 2.29%, APY 3.73% (above the 1.5% floor, unlike the 1.37% here); Generator A tail 26.4%, score 3.02%, gm60 3.29%,
APY 4.34%, ends above 20% 5.0%, total loss 2.0%.

**Each path's worst week by percentile.** At the sweep fee nearest each pick's own (`trd-percentile.png`):

| | p50 | p90 | p99 | tail | paths above 50% |
|---|---|---|---|---|---|
| F4: the pick, 30 bp | 4.3 | 23.5 | 52.4 | 25.0 | 1.3% |
| F4: fg75's pick, 23.8 bp | 5.4 | 24.0 | 54.4 | 25.7 | 1.4% |
| F4: g1's pick, 47.6 bp | 3.2 | 21.8 | 55.5 | 23.5 | 1.8% |
| F4: live, 30 bp | 7.6 | 28.5 | 67.5 | 30.8 | 2.7% |
| Generator A: the pick, 30 bp | 4.1 | 22.7 | 69.3 | 25.5 | 2.2% |
| Generator A: fg75's pick, 23.8 bp | 3.4 | 20.3 | 50.1 | 22.1 | 1.2% |
| Generator A: g1's pick, 47.6 bp | 7.1 | 27.2 | 85.3 | 32.6 | 3.0% |
| Generator A: live, 30 bp | 8.6 | 34.4 | 101.4 | 42.3 | 4.8% |

**On the real tape** at the pick's exact fee (`pps_trace.py --at chosen`,
`results/pps-trace/pps-mintail-y2026-fg75-f15-chosen-y2026-real{,-pyth}.png`):

| | earned to 1 November | earned in the crash | end pricePerShare / redemption | TRD peak |
|---|---|---|---|---|
| the pick, Pyth feed | +2.3% | +0.8% | 1.031 / 1.031 | 2.5% |
| fg75's pick, Pyth feed | +1.6% | +1.7% | 1.033 / 1.012 | 4.1% |
| live, Pyth feed | +3.8% | +1.7% | 1.055 / 0.623 | 47% |
| the pick, Binance feed | +2.5% | +0.8% | 1.034 / 1.034 | 5.8% |
| live, Binance feed | +3.7% | +1.9% | 1.056 / 0.983 | 18.2% |

The compare's real-tape rows are less reliable: on one path, its own-fee values are interpolated between the sweep fees
around each pick's fee, and those differ sharply. The pick's worst week on the Pyth feed is 4.6% at 30 bp and 5.2% at
37.8 bp, against a 2.5% peak at its own 32.7 bp. On the Binance feed it ends at 0% TRD at 30 bp and at 27% at 37.8 bp.
Mid-run, generation 9's best (g9c10, RPF 0.372 / storm 0.546, 35.1 bp) ran the same compare
(`driver-compare-real{,-pyth}-g9c10.txt`): worst week 5.3% (Binance) and 1.0% (Pyth), gm60 3.19% and 2.50%.

**Findings:**
- **The higher floor buys yield where the last run took it.** Against fg75's pick: about 0.5–0.7 pp more gm60 on F4,
  Generator A and the real tape, and a slightly better F4 tail. Generator A gives back part of fg75's gain (tail 27%
  against 21%, total loss 1.8% against 1.0%), still far ahead of live (42%, 3.8%).
- **Earnings no longer hang on the crash.** On the real tape with the Pyth feed, three quarters of the pick's return
  came before November; fg75's pick made half of its return in the crash.
- **The driver isn't used at this floor.** Every best-so-far candidate from generation 34 on has the storm RPF
  within 0.005 of the calm one; fg75's pick relied on its storm RPF (0.273 calm, 0.553 in storms).
- **Search progress** (`progress.png`, and against fg75 `progress-vs-mintail-y2026-fg75.png`): the best tail on the
  search paths fell from 32.3% to 24.6%. From generation 5 on, its best's F4 gm60 stays 0.3–0.9 pp above fg75's.
- **The 9.4% fallback fee does nothing** (below): anything from 1% to 10% gives the same results. The fallback fee
  stays at live's 2% from here on, which drops a 9.4% fee on stale-feed swaps and imbalanced liquidity operations.

**The fallback fee** (`driver.py --set fallback`, `fallback-chain.sh`, `driver-fallback{,-gena,-real,-real-pyth}.txt`).
In this policy the fallback fee is the fee on every swap that doesn't move the price toward the report, on every swap
once the report is older than the 90 s relax time, and on imbalanced liquidity operations. It is also the cap on the
fee of a corrective swap (the base fee plus 0.875 × the edge above it). The pick at other fallback fees, all at its
own 32.7 bp (read exactly):

| fallback | F4 score | F4 gm60 | F4 APY | F4 tail | Gen A score | Gen A gm60 | Gen A tail | real, Pyth: score / worst week | real, Binance: score / worst week |
|---|---|---|---|---|---|---|---|---|---|
| 0.5% | 0.18% | 0.71% | 2.80% | 22.6% | 2.04% | 2.29% | 24.1% | 1.29% / 1.0% | 2.01% / 4.1% |
| 1% | 1.50% | 2.29% | 3.69% | 23.0% | 3.00% | 3.26% | 27.0% | 2.02% / 2.8% | 2.57% / 5.0% |
| 2% (live) | 1.60% | 2.36% | 3.74% | 23.5% | 3.06% | 3.31% | 25.7% | 2.09% / 1.1% | 2.73% / 4.7% |
| 3% | 1.60% | 2.36% | 3.74% | 23.6% | 3.05% | 3.28% | 29.7% | 2.08% / 1.1% | 2.71% / 4.7% |
| 5% | 1.62% | 2.33% | 3.75% | 23.0% | 3.04% | 3.30% | 26.1% | 2.08% / 1.1% | 2.75% / 4.7% |
| 7.5% | 1.58% | 2.30% | 3.73% | 23.7% | 3.09% | 3.32% | 25.3% | 1.90% / 1.1% | 2.71% / 4.6% |
| 9.4% (the pick) | 1.57% | 2.29% | 3.73% | 24.2% | 3.02% | 3.29% | 26.4% | 2.07% / 1.1% | 2.64% / 4.6% |
| 10% | 1.60% | 2.30% | 3.74% | 23.7% | 3.07% | 3.31% | 26.4% | 1.52% / 1.1% | 2.69% / 4.8% |

- From 1% to 10% the score, gm60 and APY move by less than 0.1 pp on F4 and Generator A. The tails move by about
  ±1 pp (F4) and ±2 pp (Generator A) with no trend: path noise. The search drifted to 9.4% along a flat direction,
  as g1 drifted to its 8% bound.
- At 0.5% the score collapses (F4 0.18%): the cap leaves the pool almost none of a large move's arbitrage edge.
- The real tape is one path: on the Pyth feed 10% scores 1.52% but 9.4% scores 2.07%, and Binance shows no pattern.

**The LevAMM fee and the relax time** (`driver.py --set sweep --param relev_fee|relax_time`, `sweep-chain.sh`,
`driver-sweep-{relev_fee,relax_time}{,-gena,-real,-real-pyth}.txt`). Neither was searched so far. The pick at other
values, all at its own 32.7 bp (read exactly):

| LevAMM fee | F4 score | F4 gm60 | F4 APY | F4 tail | Gen A score | Gen A gm60 | Gen A tail | real, Pyth: score / worst week | real, Binance: score / worst week |
|---|---|---|---|---|---|---|---|---|---|
| 0.2% | 0.89% | 1.60% | 2.79% | 25.4% | 2.13% | 2.49% | 29.9% | −0.10% / 5.7% | 2.06% / 5.6% |
| 0.5% | 1.52% | 2.14% | 3.31% | 24.1% | 2.56% | 2.86% | 27.6% | 0.95% / 5.1% | 2.51% / 4.9% |
| 1% | 1.79% | 2.40% | 3.61% | 24.2% | 2.86% | 3.14% | 26.5% | 1.91% / 5.5% | 2.61% / 4.0% |
| 1.8% (live) | 1.57% | 2.29% | 3.73% | 24.2% | 3.02% | 3.29% | 26.4% | 2.07% / 1.1% | 2.64% / 4.6% |
| 3% | 0.49% | 1.39% | 3.73% | 23.8% | 2.64% | 2.88% | 26.0% | 2.04% / 3.6% | 2.37% / 4.5% |
| 5% | −0.17% | 0.07% | 3.67% | 23.5% | 0.03% | 0.22% | 26.5% | −0.09% / 0.7% | −0.07% / 4.6% |

- The score is flat between about 1% and 1.8% and falls on both sides: by 0.8–0.9 pp at 0.2% and to zero at 5%.
  Above 3% the median gm60 collapses while the mean APY holds. The tails barely move.
- The relax time (10, 30, 90, 300, 900 s) changes nothing up to 300 s, to the last digit, on every set. At 900 s the
  F4 tail moves by 0.4 pp. Every simulated swap has a fresh report (reports up to 6 s ahead count as age 0), so the fee
  never relaxes toward the fallback. The relax time matters only when nobody brings a report, which the simulation
  doesn't model, so it stays at live's 90 s.

### `mintail-y2026-fg75-f20`: score at least 2%, the LevAMM fee searched

**Method** (`results/mintail-y2026-fg75-f20/launch.sh`): fg75's setup with the floor at 2% on each source.
- The LevAMM releverage fee joins the search (0.2–5%, log scale, from live's 1.8%).
- The fallback fee is fixed at 2% and the relax time at 90 s (both above).
- 11 dimensions: RPF, the driver (storm gap and threshold), donation, fee, fast EMA, slow/fast ratio, trend gate,
  step cap, the pool's step limit and the LevAMM fee.
- 80 generations, about 1.7 h with the input cache.

**The pick on fresh paths** (F4 6001–7000 and Generator A 3001–3500, each at its own fee) is the best evaluation,
g78c2 (24.0% in the search):

| on fresh paths | F4 tail | F4 score | F4 gm60 | F4 APY | Gen A tail | Gen A score | Gen A gm60 | Gen A APY |
|---|---|---|---|---|---|---|---|---|
| the pick (g78c2) | 24.0% | 2.14% | 2.99% | 4.83% | 22.1% | 3.79% | 4.00% | 5.43% |
| live, 30 bp | 29.9% | 2.18% | 3.29% | 6.25% | 40.8% | 4.43% | 5.22% | 7.69% |

The pick's settings:
- RPF 0.326 in calm and 0.465 in storms. The storm is on at 1.30× (8 h against 10 d windows), 21–24% of the time.
- Fee 35.8 bp; LevAMM fee 1.49%. Donation 0.
- Fast EMA 0.79 h, slow 1.34 h, trend gate 0.11%.
- Step cap 0.27%, pool step limit 0.25%.

**Checks at the pick's exact fee** (`static-chain.sh`: `driver.py --set static` adds the pick's own fee to the sweep;
`driver-static{,-gena,-real,-real-pyth}.txt`). The static rows are the same point with the driver off:

| | tail | score | gm60 | APY | ends above 20% | total loss |
|---|---|---|---|---|---|---|
| F4 held-out (4001–5000), the pick | 25.9% | 1.92% | 2.88% | 4.77% | 2.0% | 0.3% |
| F4 held-out, static 0.390 | 27.1% | 2.13% | 3.04% | 4.75% | 2.2% | 0.3% |
| F4 held-out, live | 30.8% | 2.05% | 3.11% | 6.16% | 2.2% | 0.3% |
| Generator A 2026 (2001–2500), the pick | 24.7% | 3.74% | 4.03% | 5.95% | 5.4% | 2.0% |
| Generator A 2026, static 0.390 | 30.1% | 3.77% | 4.16% | 6.09% | 7.0% | 2.6% |
| Generator A 2026, live | 42.3% | 4.42% | 5.06% | 8.09% | 14.8% | 3.8% |

- **The storm RPF earns its place here.** A static RPF at the same score (between the static rows, interpolated) has
  a 0.6 pp worse F4 tail and a 5.2 pp worse Generator A tail.
- **The score is under the floor on held-out F4** (1.92% against 2.14% on the fresh paths): the floor holds only
  within the path noise.

**On the real tape** at the exact fee (`pps_trace.py --at chosen`):

| | earned to 1 November | earned in the crash | end pricePerShare / redemption | TRD peak | days above 2% TRD |
|---|---|---|---|---|---|
| the pick, Pyth feed | +2.0% | +1.5% | 1.035 / 1.035 | 2.0% | 0 |
| live, Pyth feed | +3.8% | +1.7% | 1.055 / 0.623 | 47% | 22 |
| the pick, Binance feed | +2.9% | +1.7% | 1.046 / 1.046 | 6.6% | 68 |
| live, Binance feed | +3.7% | +1.8% | 1.056 / 0.983 | 18.2% | 135 |

The pick's 68 days on the Binance feed all fall between 19 August and early November. The next section explains why
they don't appear on the Pyth feed.

### `mintail-y2026-fg75-f20w` and `-f25w`: the storm detector's windows searched too, floors 2% and 2.5%

**Method** (`results/<run>/launch.sh`; both ran in one night, `results/night-2026-12-12.sh`):
- f20's setup with the storm detector's two windows searched too:
  - the short window (half-life 1 h–1 d, live 8 h);
  - the long window (2–60 d, live 10 d).
- The trigger (hot at k×, 1.2–6) and the storm RPF were already searched.
- 13 dimensions, 100 generations, floor 2% (f20w) and 2.5% (f25w), each about 2.2 h.
- The pick and the checks are as in f20, at exact fees (`validate-chain.sh`: finalists, then `driver.py --set compare`
  and `--set static`, then the real-tape traces).

**The picks** (`finalists.txt`; on the fresh paths, each at its own fee):

| on fresh paths | F4 tail | F4 score | F4 gm60 | F4 APY | Gen A tail | Gen A score | Gen A gm60 | Gen A APY |
|---|---|---|---|---|---|---|---|---|
| f20w: g99c4 (26.9% in the search) | 23.7% | 2.03% | 2.85% | 4.48% | 25.7% | 3.25% | 3.48% | 5.50% |
| f25w: g64c4 (28.6% in the search) | 25.9% | 2.80% | 3.62% | 4.95% | 26.7% | 3.66% | 3.92% | 4.97% |
| f20's pick (g78c2) | 24.0% | 2.14% | 2.99% | 4.83% | 22.1% | 3.79% | 4.00% | 5.43% |
| live, 30 bp | 29.9% | 2.18% | 3.29% | 6.25% | 40.8% | 4.43% | 5.22% | 7.69% |

| setting | f20w pick | f25w pick | f20's pick | live |
|---|---|---|---|---|
| RPF calm / storm | 0.313 / 0.627 | 0.352 / 0.653 | 0.326 / 0.465 | 0.45 |
| trigger | 2.09× | 3.53× | 1.30× | |
| short / long window | 15.9 h / 13.7 d | 4.0 h / 11.7 d | 8 h / 10 d | 8 h / 10 d |
| storm on (F4 held-out) | 7% | 2% | 22% | |
| fee | 37.8 bp | 33.5 bp | 35.8 bp | 30 bp |
| LevAMM fee | 0.51% | 0.96% | 1.49% | 1.8% |
| fast EMA / slow EMA / trend gate | 17.1 h / 101 h / 0.055% | 0.36 h / 5.5 h / 1.03% | 0.79 h / 1.34 h / 0.11% | |
| step cap / pool step limit | 0.10% / 0.21% | 2.6% / 0.15% | 0.27% / 0.25% | |

- **The two runs found different basins, and neither is f20's.**
  - f20w has slow EMAs with a trend gate so small that the target is always the observed price (the report).
  - f25w has a fast EMA and a 1% gate, a rarely firing storm and a large step cap.
- **f20w's search ends above f20's on f20's own paths:** 26.3% (F4 23.0%, Generator A 29.6%) against f20's 24.0%
  (23.6%, 24.3%), with two more dimensions. This is a local optimum of CMA-ES, not a limit of the setup
  (`progress-vs-mintail-y2026-fg75-f20.png`).

**Checks at each pick's exact fee** (`driver-static*.txt`; f20's pick from its own run):

| | tail | score | gm60 | APY | ends above 20% | total loss |
|---|---|---|---|---|---|---|
| F4 held-out, f20w's pick | 23.7% | 1.98% | 2.70% | 4.45% | 2.0% | 0.2% |
| F4 held-out, f25w's pick | 26.3% | 2.63% | 3.50% | 4.93% | 2.1% | 0.3% |
| F4 held-out, f20's pick | 25.9% | 1.92% | 2.88% | 4.77% | 2.0% | 0.3% |
| F4 held-out, live | 30.8% | 2.05% | 3.11% | 6.16% | 2.2% | 0.3% |
| Generator A 2026, f20w's pick | 30.0% | 3.10% | 3.40% | 6.57% | 6.6% | 2.0% |
| Generator A 2026, f25w's pick | 28.1% | 3.57% | 3.81% | 6.08% | 4.6% | 1.8% |
| Generator A 2026, f20's pick | 24.7% | 3.74% | 4.03% | 5.95% | 5.4% | 2.0% |
| Generator A 2026, live | 42.3% | 4.42% | 5.06% | 8.09% | 14.8% | 3.8% |

- **Storm against static.** At the same score (interpolated between the static rows), a static RPF's tail is worse by
  1.0 pp (f20w) and 1.9 pp (f25w) on F4, and by 0.9 and 1.2 pp on Generator A. In f20 it was 0.6 and 5.2 pp: the new
  picks lean less on the storm on Generator A.

**On the real tape** at the exact fee (`pps_trace.py --at chosen`, `results/pps-trace/`):

| | earned to 1 November | earned in the crash | end pricePerShare / redemption | TRD peak | days above 2% TRD | end TRD |
|---|---|---|---|---|---|---|
| f20w's pick, Pyth feed | +3.2% | +2.1% | 1.054 / 0.857 | 23.0% | 74 | 18.7% |
| f25w's pick, Pyth feed | +3.3% | +2.4% | 1.058 / 1.027 | 6.7% | 69 | 2.9% |
| f20's pick, Pyth feed | +2.0% | +1.5% | 1.035 / 1.035 | 2.0% | 0 | 0% |
| live, Pyth feed | +3.8% | +1.7% | 1.055 / 0.623 | 47% | 22 | 41.0% |
| f20w's pick, Binance feed | +2.8% | +1.8% | 1.046 / 0.807 | 27.6% | 76 | 22.8% |
| f25w's pick, Binance feed | +3.2% | +1.2% | 1.044 / 1.044 | 6.9% | 70 | 0.1% |
| f20's pick, Binance feed | +2.9% | +1.7% | 1.046 / 1.046 | 6.6% | 68 | 0% |
| live, Binance feed | +3.7% | +1.8% | 1.056 / 0.983 | 18.2% | 135 | 6.9% |

**The August pump decides the real-tape ranking.** On 19 August BTC rose 5.7% in a few hours, and about 21% by 22 August.
- **When price_scale stopped.** On the Binance feed every pick's price_scale stopped at the first jump, f20's and
  f15's too. It then sat 11–21% below the price until the price came back in November (2–6% TRD for about 70 days).
- **On the Pyth feed f20's and f15's picks followed the first jump.** They stalled only at the second jump, with a
  smaller gap, and had re-pegged by mid- to late September.
- **f20w's and f25w's picks stalled at the first jump on both feeds.**
- **This is the stalled re-peg** (the "freeze" in earlier sections): moving price_scale costs profit above the LP
  floor, and once the gap is too large the pool can't pay for a single step.
- **The real tape mostly measures luck at one threshold.** f20's Pyth result depends on a few hours in August.
  - Still, f20's pick escaped on one feed and the two new picks on neither.
  - f20w's pick also ends the year deep in discount on both feeds (19–23%): its December-crash discount hasn't
    closed by the end of the window.

**Findings:**
- **f20's pick stays the reference at the 2% floor.** On held-out paths it has the best Generator A tail (24.7%
  against 28–30%), and its F4 tail is within noise of the others. It is the only pick that avoids the August stall on
  any feed.
- **Searching the storm windows didn't help.** f20w found a worse local optimum than f20 had without them. Its pick
  ends the real year at 19–23% TRD.
- **The 2.5% floor costs about 3 pp of Generator A tail** against f20's pick (28.1% against 24.7%) and buys 0.7 pp of
  F4 score (2.63% against 1.92%), with a little less Generator A score (3.57% against 3.74%). Its tails are still far
  below live's (30.8% and 42.3%).
- **The LevAMM fee doesn't settle:** 0.5% (f20w), 1.0% (f25w) and 1.5% (f20). The f15 sweep above is flat from 1% to
  1.8%.

### `minbody-y2026-f20w` and `-f25w`: the best 80% of paths instead of the worst 25%

**Why:** the worst-25% mean is driven by its largest values, so the search spends itself on a few hopeless paths. The
mean of the best 80% asks instead for no discount on most paths.

**Method** (`results/<run>/launch.sh`; both ran in the second night, `results/night2-2026-12-12.sh`):
- The searches minimise the mean, over F4 and Generator A, of the best 80% of paths' worst-week mean TRD
  (`--mask-q 80 --mask-stat body`).
- The score floor is 2% (f20w) and 2.5% (f25w) on each source, as before.
- **The tail cap:** each source's worst-25% mean may not exceed live's on the same paths (`--tail-cap-q 75
  --tail-cap-rel 1`). The excess counts as a shortfall, and `finalists.py` enforces the same cap.
- The 13 dimensions of f20w and f25w, 100 generations, about 2.2 h each.

**The picks on fresh paths** (`finalists.txt`; each at its own fee; "best 80%" and "worst 25%" are of the paths'
worst-week mean TRD):

| on fresh paths | F4 best 80% | F4 worst 25% | F4 score | F4 gm60 | F4 APY | Gen A best 80% | Gen A worst 25% | Gen A score | Gen A gm60 | Gen A APY |
|---|---|---|---|---|---|---|---|---|---|---|
| f20w: g78c11, the best evaluation (3.4% in the search) | 3.9% | 24.2% | 2.12% | 2.85% | 4.19% | 3.0% | 25.8% | 3.05% | 3.28% | 4.82% |
| f25w: g74c1 (4.0% in the search) | 4.5% | 26.1% | 2.55% | 3.51% | 5.32% | 3.2% | 24.2% | 4.00% | 4.36% | 6.08% |
| live, 30 bp | 6.2% | 29.9% | 2.18% | 3.29% | 6.25% | 8.1% | 40.8% | 4.43% | 5.22% | 7.69% |

| setting | body f20w pick | body f25w pick | f20's pick | live |
|---|---|---|---|---|
| RPF calm / storm | 0.296 / 0.482 | 0.343 / 0.518 | 0.326 / 0.465 | 0.45 |
| trigger | 1.60× | 1.75× | 1.30× | |
| short / long window | 8.9 h / 8.2 d | 10.9 h / 13.9 d | 8 h / 10 d | 8 h / 10 d |
| storm on (F4 held-out) | 12% | 10% | 22% | |
| fee | 30.2 bp | 33.4 bp | 35.8 bp | 30 bp |
| LevAMM fee | 1.04% | 1.68% | 1.49% | 1.8% |
| fast EMA / slow EMA / trend gate | 0.45 h / 4.3 h / 0.55% | 0.32 h / 1.47 h / 0.53% | 0.79 h / 1.34 h / 0.11% | |
| step cap / pool step limit | 0.18% / 0.25% | 0.79% / 0.24% | 0.27% / 0.25% | |

- **Both runs land near f20's pick:** a calm RPF of 0.30–0.34, a storm RPF near 0.5, and windows near live's.
  They also have fast EMAs of a few hours or less and a LevAMM fee of 1–1.7%. The worst-25% runs with free windows
  (above) went elsewhere.
- **The cap doesn't bind at either pick:** their worst-25% means are 13–41% below live's.

**All five picks on held-out paths, at their exact fees** (`driver-static*.txt` of each run; the statistics recomputed
from `driver-static{,-gena}-paths.npz`):

| | F4 best 80% | F4 worst 25% | F4 score | F4 gm60 | F4 APY | Gen A best 80% | Gen A worst 25% | Gen A score | Gen A gm60 | Gen A APY |
|---|---|---|---|---|---|---|---|---|---|---|
| body f20w (g78c11, 30.2 bp) | 4.31% | 25.1% | 2.13% | 2.78% | 4.14% | **3.03%** | **23.9%** | 3.07% | 3.26% | 5.34% |
| body f25w (g74c1, 33.4 bp) | 4.93% | 24.9% | 2.43% | **3.45%** | **5.30%** | 3.40% | 27.1% | **3.99%** | **4.34%** | **7.19%** |
| f20 (g78c2, 35.8 bp) | 4.51% | 25.9% | 1.92% | 2.88% | 4.77% | 3.14% | 24.7% | 3.74% | 4.03% | 5.95% |
| f20w (g99c4, 37.8 bp) | **4.26%** | **23.7%** | 1.98% | 2.70% | 4.45% | 5.09% | 30.0% | 3.10% | 3.40% | 6.57% |
| f25w (g64c4, 33.5 bp) | 5.00% | 26.3% | **2.63%** | 3.50% | 4.93% | 4.91% | 28.1% | 3.57% | 3.81% | 6.08% |
| live (30 bp) | 6.57% | 30.8% | 2.05% | 3.11% | 6.16% | 8.05% | 42.3% | 4.42% | 5.06% | 8.09% |

- **body f25w pays the most of all the picks.** Its F4 gm60 is above live's (3.45% against 3.11%), and on Generator
  A it keeps nine tenths of live's APY. Its best-80% and worst-25% statistics are still a fifth to a quarter below
  live's on F4 and 36–58% below on Generator A.
  - Its F4 score (2.43%) is under its 2.5% floor on these paths (2.55% on the fresh ones).
- **body f20w has the lowest Generator A statistics** and ties f20w and f20 on F4, at the lowest yield.
- **Storm against static.** At the same score (interpolated between the static rows), a static RPF is worse:

  | | F4 best 80% | F4 worst 25% | Gen A best 80% | Gen A worst 25% |
  |---|---|---|---|---|
  | body f20w | +0.6 pp | +2.0 pp | +0.8 pp | +2.5 pp |
  | body f25w | +0.2 pp | +2.2 pp | +1.7 pp | +5.1 pp |

**How much is noise.** On the same paths, f20w's pick at 37.798 bp (a sweep fee) and at its own 37.815 bp moved 11–12%
of the paths' worst weeks by more than 5 pp. Its Generator A worst-25% went from 28.8% to 30.0%. Whether a path's
re-peg stalls is a threshold, so a tiny change flips some paths. The bootstrap standard errors at f20w's pick:
- worst 25%: 1.1 pp on F4 (1,000 paths) and 2.4 pp on Generator A (500);
- best 80%: 0.19 and 0.35 pp.

The comparisons are on the same paths, so they are tighter than this, but differences under about 1 pp (worst 25%)
or 0.2 pp (best 80%) don't rank picks.

**On the real tape** at the exact fee (`pps_trace.py --at chosen`, `results/pps-trace/pps-minbody-*`):

| | APY (pricePerShare) | end pricePerShare / redemption | TRD peak | worst week | days above 1% / 2% / 5% TRD | end TRD |
|---|---|---|---|---|---|---|
| body f25w, Pyth feed | 5.27% | 1.049 / 1.023 | 4.7% | 1.3% | 15 / 1 / 0 | 2.5% |
| body f20w, Pyth feed | 4.51% | 1.042 / 1.022 | 5.3% | 4.1% | 71 / 50 / 0 | 1.9% |
| f20's pick, Pyth feed | 3.79% | 1.035 / 1.035 | 2.0% | 1.2% | 10 / 0 / 0 | 0% |
| f25w's pick, Pyth feed | 6.23% | 1.058 / 1.027 | 6.7% | 5.5% | 78 / 69 / 13 | 2.9% |
| live, Pyth feed | 5.99% | 1.055 / 0.623 | 47% | 14.8% | 33 / 22 / 17 | 41% |
| body f25w, Binance feed | 5.64% | 1.052 / 1.052 | 2.9% | 2.0% | 38 / 5 / 0 | 0% |
| body f20w, Binance feed | 4.46% | 1.041 / 1.041 | 6.3% | 5.0% | 76 / 66 / 6 | 0% |
| f20's pick, Binance feed | 4.95% | 1.046 / 1.046 | 6.6% | 5.4% | 77 / 68 / 11 | 0% |
| f25w's pick, Binance feed | 4.79% | 1.044 / 1.044 | 6.9% | 5.7% | 82 / 70 / 15 | 0.1% |
| live, Binance feed | 6.03% | 1.056 / 0.983 | 18.2% | 12.4% | 154 / 135 / 62 | 6.9% |

- **body f25w's pick is the only one that gets through the August pump on the Binance feed.**
  - On Binance its price_scale was within 0.1% of the price six hours after the first jump on 19 August, against
    1.4–3% for the others. On Pyth it followed too (0.3%), as did f20's, body f20w's and live's.
  - On Binance it fell behind later: 11% under the price in late September, against 17–20% for the others.
  - The discount grows roughly with the square of the gap, so that is under 3% TRD rather than 5–6%.
- **body f20w's pick followed the first jump on Pyth too, but stalled later with a larger gap** (16% in late
  September): 50 days above 2%. Following the first jump is necessary, not enough.

**Findings:**
- **The best-80% objective found better all-round points than the worst-25% one.** Both picks sit near f20's pick
  rather than in the worst-25% runs' basins.
  - body f20w matches f20 on the held-out statistics at a lower fee (30.2 bp) and lower yield.
  - body f25w trades a little statistic for much more yield.
- **body f25w (g74c1) is the strongest candidate so far.**
  - It earns the most of all the picks on the paths, close to live's yield.
  - Its best-80% and worst-25% statistics are a fifth to three fifths below live's.
  - It has the cleanest real year on both feeds: 1 and 5 days above 2% TRD, against live's 22 and 135, and 5.3–5.6% a
    year against live's 6.0%.
- **Its real-tape result is still partly luck** at the August threshold, as with f20's on Pyth.

### `minbody-y2026-b85-f20w` and `-f25w`: the best 85%

**Why (user):** the best-80% picks behaved differently on the real tape, and 2.5% looked the safer floor. Raising the
share of paths in the objective might add a safety margin.

**Method:** as `minbody-y2026-f20w` / `-f25w` with `--mask-q 85`: the mean over F4 and Generator A of the best 85% of
paths' worst-week mean TRD, the worst-25% cap at live's, floors 2% and 2.5%. Both ran in the third night
(`results/night3-2026-12-12.sh`), 100 generations, about 2.3 h each.

**The picks on fresh paths** (`finalists.txt`; "best 85%" and "worst 25%" are of the paths' worst-week mean TRD):

| on fresh paths | F4 best 85% | F4 worst 25% | F4 score | F4 APY | Gen A best 85% | Gen A worst 25% | Gen A score | Gen A APY |
|---|---|---|---|---|---|---|---|---|
| b85 f20w: g97c3 (4.5% in the search) | 3.8% | 22.1% | 2.08% | 4.38% | 4.8% | 24.6% | 3.29% | 5.22% |
| b85 f25w: g83c0 (4.7% in the search) | 5.7% | 26.9% | 2.59% | 5.15% | 3.4% | 29.3% | 3.70% | 6.82% |
| live, 30 bp | 7.0% | 29.9% | 2.18% | 6.25% | 9.1% | 40.8% | 4.43% | 7.69% |

| setting | b85 f20w (g97c3) | b85 f25w (g83c0) | body f20w (g78c11) | body f25w (g74c1) |
|---|---|---|---|---|
| RPF calm / storm | 0.279 / 0.492 | 0.352 / 0.479 | 0.296 / 0.482 | 0.343 / 0.518 |
| trigger | 1.59× | 1.76× | 1.60× | 1.75× |
| short / long window | 7.6 h / 6.1 d | 10.1 h / 26.8 d | 8.9 h / 8.2 d | 10.9 h / 13.9 d |
| fee | 43.1 bp | 31.2 bp | 30.2 bp | 33.4 bp |
| LevAMM fee | 0.75% | 1.20% | 1.04% | 1.68% |
| fast EMA / slow EMA | 0.17 h / 1.84 h | 0.77 h / 3.49 h | 0.45 h / 4.3 h | 0.32 h / 1.47 h |

**On held-out paths at the exact fees** (`driver-static{,-gena}` of each run; F4 4001–5000, Generator A 2001–2500):

| | F4 best 85% | F4 worst 25% | F4 score | F4 gm60 | F4 APY | Gen A best 85% | Gen A worst 25% | Gen A score | Gen A gm60 | Gen A APY |
|---|---|---|---|---|---|---|---|---|---|---|
| b85 f20w (g97c3, 43.1 bp) | **4.14%** | **23.2%** | 1.96% | 2.60% | 4.33% | 5.19% | 29.0% | 3.20% | 3.47% | 5.65% |
| b85 f25w (g83c0, 31.2 bp) | 5.81% | 26.8% | **2.51%** | 3.37% | 5.10% | 4.01% | 25.4% | 3.66% | 4.06% | 5.64% |
| body f20w (g78c11, 30.2 bp) | 4.98% | 25.1% | 2.13% | 2.78% | 4.14% | **3.65%** | **23.9%** | 3.07% | 3.26% | 5.34% |
| body f25w (g74c1, 33.4 bp) | 5.63% | 24.9% | 2.43% | **3.45%** | **5.30%** | 4.07% | 27.1% | **3.99%** | **4.34%** | **7.19%** |
| live (30 bp) | 7.42% | 30.8% | 2.05% | 3.11% | 6.16% | 9.09% | 42.3% | 4.42% | 5.06% | 8.09% |

**On the real tape** at the exact fee (`pps_trace.py --at chosen`; the best-80% picks and live as in the section above):

| | APY (pricePerShare) | TRD peak | worst week | days above 1% / 2% / 5% TRD | end TRD |
|---|---|---|---|---|---|
| b85 f20w, Pyth feed | 5.55% | 8.8% | 4.3% | 72 / 54 / 1 | 5.8% |
| b85 f25w, Pyth feed | 4.79% | 6.6% | 5.4% | 81 / 69 / 12 | 2.3% |
| b85 f20w, Binance feed | 5.03% | 6.6% | 5.4% | 80 / 69 / 12 | 2.8% |
| b85 f25w, Binance feed | 5.30% | 6.2% | 5.0% | 76 / 64 / 5 | 0% |

**Findings:**
- **The best 85% did not give safer picks.**
  - At 2%, g97c3 has the lowest F4 statistics of all the picks but is worse than g78c11 on Generator A, with its F4
    score just under the floor (1.96%).
  - At 2.5%, g83c0 ties g74c1 on F4 and Generator A at a lower yield (Gen A APY 5.6% against 7.2%).
- **On the real tape both stall after the August pump** like the best-80% f20w pick: a 4–5% worst week, 54–69 days
  above 2%.
- **g74c1's clean real year doesn't repeat.** g83c0 has almost the same RPFs, trigger and fee; it differs in a longer
  long window (26.8 d against 13.9 d), slower EMAs and a lower LevAMM fee.
- **The real tape is a noisy judge.** On the one path, the worst week moves by several points between neighbouring
  fees: g83c0 has 12.7% at 30 bp, 5.0% at its own 31.2 bp and 5.3% at 37.8 bp (`driver-compare-real-paths.npz`);
  g74c1 has 5.5% at 30 bp. Its 2% at 33.4 bp is partly this.

### F4's sixth version: the picks on it

**Method:** F4's sixth version (`SCAN_F4=squeeze`, REPORT.md section 4) adds squeezes out of calm months and
phase-modulated cascades. `results/f4-squeeze/check-chain.sh` ran `driver.py --set compare` from `minbody-y2026-b85-f25w`
on held-out F4 4001–5000 with it (`driver-compare-squeeze.*`), paired with the same seeds on the fifth version
(`driver-compare.*`). Generator A and the real tapes don't change. `results/f4-squeeze/tags-4001-5000.npz` marks each
path: 28% are identical in both versions, 34% have a squeeze (22% a 72-hour rise of 20% or more after a calm month),
38% changed only through the cascades.

| mean worst-week TRD, change from the fifth version | g83c0 | g97c3 | g74c1 | g78c11 | live |
|---|---|---|---|---|---|
| paths with a squeeze | +4.2 pp | +4.8 pp | +4.1 pp | +4.1 pp | +4.3 pp |
| paths with only changed cascades | +2.8 pp | +2.7 pp | +2.9 pp | +2.8 pp | +2.7 pp |
| unchanged paths | 0 | 0 | 0 | 0 | 0 |

- **Every design takes about the same hit.** Over all 15 designs in the comparison (RPF 0.27–0.47 profit-weighted,
  fees 19–104 bp, static and driver), the best-85% mean rises 1.7–2.0 pp and the worst 25% about 5 pp. Scores rise
  0.1–0.2 pp; the share of paths with a total loss goes from 0.1–0.7% to 0.5–1.4%.
- **The ranking doesn't move.** The designs' order on the best-85% mean is the same on both versions (rank
  correlation 1.00). Its agreement with Generator A (0.66) and the real tape (0.47) is unchanged.
- **None of the searched settings changes how a pool handles a fast pump.** A search on the sixth version should land
  near the same picks; `minbody-y2026-b85-sq-f20w` / `-f25w` test that (`results/night4-2026-12-12.sh`).

### `minbody-y2026-b85-sq-f20w`: the best 85% at 2% on F4's sixth version

**Method:** as `minbody-y2026-b85-f20w` with F4's sixth version (`SCAN_F4=squeeze`) and Generator A as before
(`results/night4-2026-12-12.sh`, 2026-12-12 17:25-19:45 UTC). Its 2.5% twin `-sq-f25w` ran after it (below); both are
followed by the same searches on F4's eighth version (`minbody-y2026-b85-v8-f20w` / `-f25w`, `results/night5-2026-12-12.sh`).

**The pick** is the final CMA-ES mean: calm RPF 0.315, storm 0.479 at 1.78×, **windows 1.9 h / 12.7 d**, 33.6 bp,
LevAMM fee 1.02%, fast / slow EMA 0.42 h / 5.0 h. It is g78c11's region except for the short window: every earlier pick
had 7-11 h, and this search went to 1-2 h from about generation 45 on (as did its 2.5% twin).

| held-out paths, each at its own fee | F4 v6 best 85% | score | APY | Gen A best 85% | score | APY | real worst week, Binance / Pyth | days above 2%, Binance / Pyth |
|---|---|---|---|---|---|---|---|---|
| **b85-sq-f20w** (33.6 bp, exact) | 6.74% | 2.11% | 4.51% | 3.26% | 3.22% | 6.07% | **0.7% / 0.4%** | **0 / 0** |
| body f20w (g78c11) | 6.77% | 2.25% | 4.35% | 3.94% | 3.05% | 5.98% | 5.0% / 4.1% | 66 / 50 |
| b85 f20w (g97c3) | 6.09% | 1.98% | 4.41% | 5.80% | 3.13% | 5.90% | 5.4% / 4.3% | 69 / 54 |
| body f25w (g74c1) | 7.69% | 2.66% | 5.59% | 6.15% | 3.98% | 6.84% | 2.0% / 1.3% | 5 / 1 |
| live (30 bp) | 9.32% | 2.05% | 6.27% | 9.09% | 4.42% | 8.09% | 12.4% / 14.8% | 135 / 22 |

The other picks' rows are read between sweep fees (`driver-compare{,-gena}.txt`); the pick's own Generator A best-85%
read that way is 4.54% instead of 3.26%, which shows how much a few basis points move it. On fresh paths
(`finalists.txt`): F4 best 85% 6.6% (live 9.2%), score 2.16% (live 1.53%); Generator A 2.8% (live 9.1%), score 3.19%.

**Findings:**
- **On the paths it ties g78c11**: training on the sixth version did not find a better point by these statistics.
- **On the real tape it has the cleanest year of all the picks**: it follows the August pump, with no day above 2%
  discount on either feed (`pps-trace/pps-minbody-y2026-b85-sq-f20w-chosen-*`).
- **That depends on the exact fee.** The same settings' real-tape worst week (`driver-static-real{,-pyth}-paths.npz`):
  Binance 5.4% at 30 bp, 0.7% at 33.6 bp, 2.2% at 37.8 bp, 13.3% at 47.6 bp; Pyth 4.7%, 0.4%, 0.3%, 0.5%. g74c1 flips
  between 30 and 33.4 bp in the same way. All the picks tend to stall in August at 30 bp and less often from about
  34 bp up, as if the fee income is what lets price_scale catch up after a pump.
- **Its yield is the cost:** about 70-75% of live's mean APY on the paths, like g78c11, and the lowest real-tape APY on
  Pyth (3.5%, against 4.7% on Binance; the other picks lose at most 0.5 pp between feeds).

### `minbody-y2026-b85-sq-f25w`: the best 85% at 2.5% on F4's sixth version

**Method:** as `-sq-f20w` with the 2.5% floor (`results/night4-2026-12-12.sh`, 19:45-22:07 UTC). The search settled
over its last 30 generations (best-85% mean 5.66% at generation 70, 5.36% from 93 on; step size 0.07 at 40, 0.02 at
the end); its late gains came from Generator A while F4 got slightly worse.

**The pick** is the best evaluation, g82c11: calm RPF 0.347, storm 0.551 at 2.90×, **windows 1.8 h / 14.0 d**, 33.9 bp,
LevAMM fee 1.33%, fast / slow EMA 0.72 h / 2.31 h. Like the 2% pick it has a short window; its trigger is much higher.

| held-out paths, each at its own fee | F4 v6 best 85% | score | APY | Gen A best 85% | score | APY | real worst week, Binance / Pyth | days above 2%, Binance / Pyth |
|---|---|---|---|---|---|---|---|---|
| **b85-sq-f25w** (g82c11, 33.9 bp, exact) | 7.44% | 2.57% | 5.14% | 3.56% | 3.76% | 5.57% | 5.1% / 5.7% | 66 / 71 |
| b85-sq-f20w (33.6 bp, exact) | 6.74% | 2.11% | 4.51% | 3.26% | 3.22% | 6.07% | 0.7% / 0.4% | 0 / 0 |
| body f25w (g74c1) | 7.69% | 2.66% | 5.59% | 6.15% | 3.98% | 6.84% | 2.0% / 1.3% | 5 / 1 |
| body f20w (g78c11) | 6.77% | 2.25% | 4.35% | 3.94% | 3.05% | 5.98% | 5.0% / 4.1% | 66 / 50 |
| live (30 bp) | 9.32% | 2.05% | 6.27% | 9.09% | 4.42% | 8.09% | 12.4% / 14.8% | 135 / 22 |

On fresh paths (`finalists.txt`): F4 best 85% 7.2% (live 9.2%), score 2.54% (live 1.53%); Generator A 3.5% (live 9.1%),
score 3.83%; worst 25% 30.0% / 24.9% (live 35.3% / 40.8%).

**Findings:**
- **Against g74c1 it ties on F4 and roughly halves the Generator A statistic** (3.6% against 6.2%), at about half a
  point less APY on both.
- **On the real tape it stalls after the August pump** (66-71 days above 2%), like most picks; real-tape APY 5.3% /
  4.9%. Its worst week again depends on the exact fee: Pyth 0.9% at 30 bp, 5.7% at its 33.9 bp, 0.4% at 37.8 bp;
  Binance 14.0%, 5.1%, 5.6%. So the two v6 picks' real years (one clean, one stalled) say little about which is safer.
- **Both v6 runs moved the short window to about 2 h**, the one consistent change the sixth version made to the picks.

### `minbody-y2026-b85-v8-f20w` and `-f25w`: the best 85% on F4's eighth version

**Method:** as the `-sq-` runs with F4's eighth version (`SCAN_F4=v8`) and Generator A as before
(`results/night5-2026-12-12.sh`, 2026-12-12 22:08 to 12-13 02:49 UTC). On v8 paths live's best-85% mean is 9.21%
(9.03% on v6).

**The picks:**
- **2% (g88c13):** calm RPF 0.291, storm 0.464 at 1.64×, windows 1.5 h / 21.5 d, 31.3 bp, LevAMM fee 1.41%, fast /
  slow EMA 1.1 h / 2.6 h.
- **2.5% (g89c15):** calm RPF 0.302, storm 0.557 at 1.50×, **windows 24 h / 6.2 d**, **41.3 bp**, LevAMM fee 0.71%, fast /
  slow EMA 1.75 h / 12.9 h, and price_scale steps capped at about 0.09% (step cap and pool limit), a slow mover.

| held-out paths, each at its own fee | F4 v8 best 85% | score | APY | loss | Gen A best 85% | score | APY | loss |
|---|---|---|---|---|---|---|---|---|
| **v8 2%** (31.3 bp, exact) | 6.87% | 2.05% | 4.72% | 0.5% | **2.12%** | 3.17% | 4.87% | 2.0% |
| **v8 2.5%** (41.3 bp, exact) | 6.59% | 2.65% | 5.21% | 0.4% | 5.52% | 3.51% | 5.85% | 2.4% |
| v6 2.5% (g82c11) | 6.54% | 1.91% | 4.58% | 0.2% | 4.73% | 2.97% | 4.92% | 1.4% |
| body f25w (g74c1) | 7.66% | 2.73% | 5.84% | 0.9% | 6.15% | 3.98% | 6.84% | 3.6% |
| live (30 bp) | 8.97% | 2.04% | 6.48% | 0.8% | 9.09% | 4.42% | 8.09% | 3.8% |

"loss": paths whose redemption value is gone at some point. Rows other than the two picks are read between sweep fees
(`driver-compare{,-gena}.txt` of `-v8-f25w`).

| real tape, at the exact fee | APY Pyth / Binance | max TRD Pyth / Binance | worst week Pyth / Binance | days above 2% | end TRD Pyth | peg expense Pyth |
|---|---|---|---|---|---|---|
| v8 2% | 4.21% / 4.41% | 4.4% / 5.4% | 3.4% / 4.3% | 32 / 53 | 2.2% | 0.06 pp |
| v8 2.5% | **6.31%** / 5.58% | 9.6% / 6.7% | 4.6% / 5.4% | 61 / 69 | 6.5% | 0.17 pp |
| g74c1 | 5.27% / 5.65% | 4.7% / 2.9% | 1.3% / 2.0% | 1 / 5 | 2.5% | 0.08 pp |
| live | 5.99% / 6.04% | 47.0% / 18.2% | 14.8% / 12.4% | 22 / 135 | 41.0% | 0.96 pp |

**Findings:**
- **On F4 the picks tie again** (best 85% 6.5-7.7% on v8 for every pick since the best-80% runs): the generator version
  moves all of them alike.
- **The 2% pick pushes Generator A's statistic to 2.1%, far below any other pick, at a lower yield** (Generator A
  APY 4.9%). Generator A is built from 2026's own weeks, so part of this is hindsight; the F4-only runs
  (`-v8-f4only-`) take it out.
- **The 2.5% pick earns the most of all the picks on the live feed** (6.3% on Pyth, above live's 6.0%), and its
  real-tape worst week hardly depends on the fee (Pyth 4.1-5.9% and Binance 4.6-6.7% from 15 to 47.6 bp), unlike the
  earlier picks'. But it stalls after the August pump (61-69 days above 2%) and ends the Pyth tape 6.5% under in the
  December fall. Its settings are a different region: a day-long short window, slow EMAs and small price_scale steps
  at a 41 bp fee.
- **Peg expenses stay at 0.1-0.2 pp a year for all the picks:** their remaining discount is mostly the August stall,
  an upward depeg with no debt left uncovered.

### `minbody-y2026-b85-v8-f4only-f20w` and `-f25w`: F4 v8 alone in the search

**Why (user):** the coming year cannot be bootstrapped (and bootstrapping the year before would mislead), so a
forward-looking setup has F4 only. These are the v8 searches without Generator A: what such a setup would pick, with
Generator A and the real tapes as checks it never trained on.

**Method:** as `-v8-f20w` / `-f25w` with one source (`--ids 1-2000`, no `--source2`, `--tail-both` or
`--floor-each`): the best-85% mean of F4 v8's worst-week TRD, its worst 25% within live's, the score at least 2% /
2.5% (`results/night6-2026-12-12.sh`, 2026-12-13 02:49-07:21 UTC; slower from about 04:00, with another user's jobs on
the blades). On F4 v8 alone live's score is 1.92%, under the 2% floor.

**The picks:**
- **2% (g98c12):** calm RPF 0.238, storm 0.451 at 1.25×, windows 7.2 h / 6.0 d, 46.7 bp, LevAMM fee 0.93%, fast / slow
  EMA 0.63 h / 1.36 h, a large pool step limit (1.2%).
- **2.5% (g86c2):** calm RPF 0.360, storm 0.628 at 2.65×, windows 20.3 h / 21.8 d, 55.1 bp, LevAMM fee 0.64%.

| each at its exact fee | F4 v8 best 85% | score | APY | loss | Gen A best 85% | score | APY | loss |
|---|---|---|---|---|---|---|---|---|
| **F4-only 2%** (46.7 bp) | **5.84%** | 2.06% | 5.02% | 0.5% | 6.64% | 3.28% | 7.28% | 3.4% |
| **F4-only 2.5%** (55.1 bp) | 6.93% | 2.59% | 5.81% | 0.8% | 8.69% | 3.78% | 8.02% | 3.6% |
| combined 2% (v8, 31.3 bp) | 6.87% | 2.05% | 4.72% | 0.5% | **2.12%** | 3.17% | 4.87% | 2.0% |
| combined 2.5% (v8, 41.3 bp) | 6.59% | 2.65% | 5.21% | 0.4% | 5.52% | 3.51% | 5.85% | 2.4% |
| live (30 bp) | 8.97% | 2.04% | 6.48% | 0.8% | 9.09% | 4.42% | 8.09% | 3.8% |

| real tape, exact fee | APY Pyth / Binance | max TRD Pyth / Binance | worst week Pyth / Binance | days above 2% | end TRD Pyth / Binance | peg expense Pyth / Binance |
|---|---|---|---|---|---|---|
| F4-only 2% | 5.34% / 5.22% | 7.6% / 12.3% | 4.3% / 5.6% | 55 / 74 | 4.8% / 8.7% | 0.12 / 0.56 pp |
| F4-only 2.5% | 6.44% / 6.82% | **25.7%** / 13.5% | 5.6% / 6.0% | 73 / 84 | **21.2%** / 9.9% | 0.52 / 0.79 pp |
| combined 2% | 4.21% / 4.41% | 4.4% / 5.4% | 3.4% / 4.3% | 32 / 53 | 2.2% / 0% | 0.06 / 0.07 pp |
| combined 2.5% | 6.31% / 5.58% | 9.6% / 6.7% | 4.6% / 5.4% | 61 / 69 | 6.5% / 2.8% | 0.17 / 0.10 pp |
| live | 5.99% / 6.04% | 47.0% / 18.2% | 14.8% / 12.4% | 22 / 135 | 41.0% / 6.9% | 0.96 / 2.84 pp |

**Findings:**
- **On F4, the forward-looking measure, the F4-only picks are as good or better** (2%: 5.8% against 6.9%) and pay more,
  as they should.
- **What Generator A adds is protection against deep crash sequences.** It replays 2026's February and December
  crashes in most of its paths; F4 v8's crash years are shallower than real ones (REPORT.md section 4). Trained on F4
  alone, the picks barely improve on live's Generator A full-loss risk (3.4-3.6% against 3.8%; combined 2.0-2.4%), and
  on the real tape they end the December fall deeper: the 2% pick 8.7% under on Binance (combined 0%), the 2.5% pick
  21% under on Pyth with a 25.7% peak on 2026-12-05 (combined 6.5% / 9.6%).
- **The higher floor makes it worse:** to earn a 2.5% score on F4 the F4-only search moves toward live (RPF 0.36 /
  storm 0.63, 55 bp), which pays well (6.4-6.8% on the real tape) but is nearly as exposed as live on Generator A
  (8.7% best-85%, against 9.1%).
- **At 2% the gap is moderate** (the F4-only pick earns about a point more on the real tape, with a deeper December
  end); at 2.5% the combined scan is clearly safer at about the same yield.
- Part of Generator A's advantage is hindsight on 2026, but real crash years are deeper than F4's in general, so the
  F4 fix (crash-year depth, the check kit's priority 2) is what would let F4-only training stand alone.

### `minbody-y2026-b85-v14-f4only-f20w` and `minbody-y2026-b90-v14-f4only-f20w` / `-f25w`: F4 v14 alone, best 85% and 90%

**Why (user):** F4's fourteenth version (`SCAN_F4=v14`, REPORT.md section 4) is calibrated out of sample and forecasts
2027 sensibly. Does an optimum found on it alone hold up on Generator A and the real feeds?

**Method:** as the v8 F4-only runs (`results/night7-2026-12-13.sh`, then `night8`).
- The best-85% 2.5% run was stopped at generation 22 (`STOPPED.txt`; no pick). The user switched to the best 90%: a
  fast, deep crash like March 2020 or December 2026 comes about one year in six, so the objective should see it.
- On v14 paths live's best-85% mean is 12.6% (v8 9.3%) and its best-90% mean 14.0%.

**How rare the December crash is.**
- In units of each year's own volatility, the real 72 h falls are 9.6 sigmas in 2020 and 8.9 in 2026; every other year
  2018-2026 is 3.4-5.8.
- v14 has a 72 h fall of 8+ sigmas in 15% of years, and in 28% of its held-out 2026 paths (a fragile year in its terms).
- So v14 has December-like crashes at about the real rate, but a best-85% objective leaves a third of those paths out.

**The picks:**
- **b85 2% (g82c9):** 0.414 / 0.545 at 2.60x, windows 2.2 h / 42 d, 65.4 bp, LevAMM fee 1.13%.
- **b90 2% (g75c14):** 0.425 / 0.473 at 1.92x, windows 2.8 h / 10.8 d, **161.5 bp**, LevAMM fee 0.25%, price_scale steps
  capped at about 0.05-0.11%.
- **b90 2.5% (g95c11):** 0.410, storm 0.970 but at a 5.93x trigger (rarely on), windows 2.6 h / 4.0 d, 59.5 bp, LevAMM
  fee 1.42%.

| each at its own fee | v14 best 90% / score / APY / loss | Gen A best 90% / score / APY / loss | v14 December-like paths: max TRD / loss | real Pyth: APY / max TRD / end | real Binance: APY / max TRD / end |
|---|---|---|---|---|---|
| b85 v14 2% | 10.27 / 2.26 / 5.09 / 0.9% | 10.84 / 3.62 / 7.56 / 4.2% | 37.9 / 3.2% | 4.7 / **46.4 / 40.5%** | 6.6 / 12.8 / 9.3% |
| **b90 v14 2%** | 10.39 / 2.11 / 5.30 / **0.6%** | 11.25 / 3.49 / 7.45 / 3.2% | **34.7** / 2.1% | **5.7 / 5.3 / 0.5%** | **6.9** / 9.6 / 3.3% |
| **b90 v14 2.5%** | 10.98 / 2.47 / 5.11 / 1.2% | 9.93 / 3.52 / 7.11 / 4.2% | 39.9 / 4.2% | 5.5 / 6.2 / 0.0% | 5.8 / 7.1 / 1.8% |
| combined v8 2% | 11.01 / 1.46 / 3.59 / 0.9% | **3.33** / 2.59 / 4.86 / 2.2% | 38.1 / **1.4%** | 4.2 / 4.4 / 2.2% | 4.4 / 5.4 / 0% |
| combined v8 2.5% | 13.03 / 3.05 / 5.36 / 1.5% | 8.98 / 4.26 / 7.94 / 3.2% | 42.4 / 3.5% | 6.3 / 9.6 / 6.5% | 5.6 / 6.7 / 2.8% |
| live | 14.50 / 2.58 / 6.10 / 1.4% | 10.28 / 4.42 / 8.09 / 3.8% | 46.5 / 4.2% | 6.0 / 47.0 / 41.0% | 6.0 / 18.2 / 6.9% |

Held-out v14 4001-5000 and Generator A 2001-2500. "December-like" means a 72 h fall of 8+ sigmas (284 of the 1000 v14
paths). The three v14 picks and live are at their exact fee (each run's `driver-static{,-gena}-paths.npz`); the combined
picks are read between sweep fees (the `-b90-v14-f4only-f25w` run's comparison tables). Real feeds come from the pps
traces at the exact fee. `trd-percentile-picks.png` in `-b90-v14-f4only-f25w` plots the two best-90% picks and live, path
by path, with the real tapes placed at their percentile.

**Findings:**
- **On the real feeds the best-90% picks pass the December test that broke the best-85% one.**
  - Pyth peaks are 5.3% and 6.2% (best 85%: 46%; live: 47%), ending at 0-0.5%.
  - The 2% pick also has the best real-tape yield of all the picks (5.7% on Pyth, 6.9% on Binance).
- **At 161 bp the December result is robust to the fee.** The 2% pick's real-tape maximum TRD stays at 5-11% on both
  feeds for every sweep fee from 120 bp up. Below 120 bp it flips between 17% and 51%, the knife edge seen with every
  pick at 30-65 bp. The 2.5% pick at 59.5 bp is on a calm stretch (48-60 bp: 6-7%) but next to a 45% spike at 76 bp on
  Pyth.
- **On v14's own December-like paths the 2% pick is the most protective** (maximum TRD 35% against 38-46%).
- **On the paths the best-85% and best-90% picks are almost the same.** v14 best-90% means are 10.3-11.0%; Generator A
  9.9-11.3%.
- **Generator A disagrees:** all three v14 picks are no better than live on its best-90% mean (9.9-11.3% against 10.3%).
  Their full-loss shares are 3.2-4.2%, against 2.2-3.2% for the combined picks. Generator A, built from 2026's own
  weeks, still favours the low-RPF combined region.
- **The cost:**
  - the 2% pick stalls longer on Binance (98 days above 2%, peg expense 1.05 pp a year), on its tiny price_scale steps;
  - its v14 score sits at the floor (2.11%);
  - the 161 bp fee is far outside every earlier pick.
- **The December difference is mostly where each fee falls on the real tape's knife edge,** not the percentile. The
  best-85% pick's 65.4 bp is inside a bad stretch on Pyth (60-76 bp: 12-15% worst week, 46% peak). The best-90% 2.5%
  pick's 59.5 bp is just below it. The 2% pick's 161.5 bp is in the stable region above 120 bp.


### Global scan for `sqrt(trd_50 x trd_90)`: `mingeo-map-y2026-v14` and `mingeo-ms-y2026-v14-*`

**Why (user):** the objective `sqrt(best-50% mean x best-90% mean)` of the worst-week TRD (`--mask-stat geobody`) keeps
the calm-year discounts small and still penalises the hard ones. A single CMA-ES run explores one basin. The user
wants the whole space explored, so the search was restarted as a two-stage global scan.

**The single-start runs** (`results/night9-2026-12-13.sh`) were stopped. The 2% run (`mingeo-y2026-v14-f4only-f20w`)
had reached 6.33% at generation 71, against live's 9.62% (score 2.01%, RPF 0.377 / 0.452, 54 bp); the 2.5% run had not
started. The 2% run's `validate-chain.sh` was run afterwards, so its pick (g72c8) is in the comparison below.

**Stage 1, the map** (`optimize.py --design sobol`, `results/mingeo-map-y2026-v14/launch.sh`, 17 min on 14 blades):
- 2048 points of a scrambled Sobol sequence over the whole box of the 13 settings, each scored on F4 v14 paths 1-500
  exactly as the search scores them. No search.
- `map_basins.py --plot` reads it: `map.png`, the basins, the sensitivities and the start points
  (`starts-0.02.json`, `starts-0.025.json`).

**What the map shows:**
- **The feasible region is small:** 59 points (2.9%) pass the 2% floor and live's worst-25% cap; 40 (2.0%) the 2.5%
  floor.
- **Donation decides feasibility:** it explains 22% of the score's variance, more than any other setting, and every
  feasible point has a donation of about 1% or less (live 0.55%). RPF comes next (14%).
- **Among the feasible points no setting dominates:** the fast EMA (27%), the fee and the long hot window (18%), the
  step cap (16%) each explain only part of the objective.
- **The best points are far apart:** the best 9 feasible points at 2% are 0.84-1.46 apart in the [0, 1] coordinates
  (the box's diagonal is 3.6), each its own basin. They range over RPF 0.31-0.55 and fees 33-79 bp.
- **The trade-off is visible:** along the feasible band, more score costs more TRD (`map.png`, left). Live (9.94% on
  these 500 paths, score 2.40%) is not on that frontier: points at the same score reach 7.7%.

**Stage 2, the searches** (`results/make_stage2.py`, `results/night10-2026-12-14.sh`, 00:00-05:17 UTC): one CMA-ES
run from each of the 3 best basins at each floor (`--start-u`), sigma0 0.1, 50 generations, 2000 paths, each followed by
the usual `validate-chain.sh`. Basin 1 (q 7.66% on the map, RPF 0.552 / 0.678 at 5.44x, 60 bp) passes both floors and
starts a run at each.

**The picks** (each run's fresh-path choice, `finalists.txt`):

| pick | RPF / storm, trigger | windows | fast / slow EMA | fee | LevAMM fee | other |
|---|---|---|---|---|---|---|
| 2% s1 g24c0 | 0.484 / 0.850, 5.99x (storm off) | 11.2 h / 3.6 d | 4.71 h / 26.1 h | 66.8 bp | 1.22% | |
| 2% s2 g49c3 | 0.349 / 0.640, 2.76x | 1.4 h / 3.5 d | 0.27 h / 2.50 h | 63.8 bp | 1.24% | trend gate 0.026 |
| 2% s3 g26c7 | 0.393 / 0.499, 2.66x | 3.9 h / 8.3 d | 1.07 h / 4.32 h | 62.5 bp | 1.45% | |
| 2% single g72c8 | 0.388 / 0.487, 1.37x | 13.0 h / 7.8 d | 0.87 h / 1.73 h | 64.1 bp | 1.19% | |
| 2.5% s1 g36c13 | 0.481 / 0.513, 5.50x (storm off) | 12.9 h / 2.1 d | 0.64 h / 11.8 h | 60.8 bp | 1.09% | |
| 2.5% s2 g48c3 | 0.360 / 0.944, 3.41x | 4.5 h / 7.7 d | 0.20 h / 0.75 h | 59.3 bp | 1.34% | trend gate 0.024 |
| 2.5% s3 g39c6 | 0.388 / 0.795, 1.45x | 22.9 h / 4.9 d | 2.53 h / 19.7 h | 46.9 bp | 1.45% | |

**At their exact fees** (`compare_picks.py`, `results/mingeo-ms-y2026-v14-compare.txt`; held-out F4 v14 4001-5000 and
Generator A 2001-2500; "net" is the mean APY less the peg expense; "Dec" the 284 December-like F4 paths, a 72 h fall of
8+ standard deviations):

| pick | F4: geo / worst 25% / loss | F4: score / APY / net | Dec: median peak / >30% | Gen A: geo / worst 25% / loss | Gen A: APY / net |
|---|---|---|---|---|---|
| 2% s1 | 6.85 / 35.4 / 1.1% | 1.97 / 5.29 / 3.67 | 31.0 / 52% | 7.73 / 43.7 / 4.8% | 6.92 / 5.39 |
| **2% s2** | **6.60** / 35.3 / 0.9% | 2.15 / 4.86 / 3.32 | 31.0 / 52% | 5.46 / 36.1 / 3.6% | 7.87 / 6.88 |
| 2% s3 | 7.16 / 36.6 / 1.1% | 2.09 / 4.81 / 3.15 | 32.0 / 54% | 6.76 / 44.7 / 5.0% | 7.71 / 6.15 |
| **2% single** | **6.59** / 34.6 / 1.0% | 2.20 / 4.79 / 3.28 | 31.3 / 51% | 5.83 / 37.5 / 4.2% | 6.58 / 5.42 |
| 2.5% s1 | 7.30 / 37.3 / 1.2% | 2.52 / 5.56 / 3.80 | 32.4 / 56% | 7.82 / 47.8 / 4.6% | 8.41 / 6.80 |
| **2.5% s2** | 7.25 / 37.3 / 1.2% | **2.70** / 5.52 / 3.80 | 31.4 / 53% | 5.73 / **35.5 / 2.8%** | 7.21 / 6.22 |
| **2.5% s3** | 7.76 / 38.6 / 1.0% | 2.55 / 5.98 / **4.17** | 34.0 / 57% | **5.20** / 40.1 / 4.8% | 8.75 / **7.70** |
| b90 2% | 7.20 / **32.6 / 0.6%** | 2.11 / 5.30 / 3.77 | **29.1 / 47%** | 7.50 / 42.5 / 3.2% | 7.45 / 5.96 |
| b90 2.5% | 7.16 / 36.8 / 1.2% | 2.47 / 5.11 / 3.45 | 32.9 / 54% | 6.30 / 41.4 / 4.2% | 7.11 / 5.86 |
| live | 9.94 / 44.8 / 1.4% | 2.58 / 6.10 / 3.60 | 37.8 / 69% | 6.39 / 42.3 / 3.8% | 8.09 / 6.59 |

| pick | Pyth: APY / max / end / peg | Pyth max at fee -10%+ / own / +10%+ | Binance: APY / max / days >2% / peg | Binance max at the three fees |
|---|---|---|---|---|
| 2% s1 | 6.38 / 44.6 / 38.7 / 3.81 | 15 / 45 / 41 | 6.99 / 17.4 / 136 / 2.87 | 19 / 17 / 12 |
| 2% s2 | 4.49 / 45.2 / 39.3 / 0.86 | 12 / 45 / 45 | 5.74 / 11.3 / 68 / 0.14 | 11 / 11 / 47 |
| 2% s3 | 4.96 / 44.9 / 39.0 / 0.86 | 7 / 45 / 42 | 5.46 / 34.5 / 75 / 0.65 | 10 / 35 / 48 |
| 2% single | 4.53 / 46.2 / 40.3 / 0.86 | 7 / 46 / 46 | 5.59 / 10.2 / 68 / 0.13 | 10 / 10 / 5 |
| 2.5% s1 | 7.32 / 17.5 / 2.6 / 2.91 | 17 / 17 / 19 | 6.15 / 13.6 / 76 / 0.19 | 18 / 14 / 10 |
| 2.5% s2 | 6.09 / 47.8 / 41.7 / 0.87 | 12 / 48 / 46 | 7.27 / **6.1** / 65 / 0.29 | 45 / 6 / 5 |
| **2.5% s3** | **8.12 / 9.6 / 6.5 / 0.10** | **7 / 10 / 10** | **9.23** / 12.7 / 127 / 1.92 | 31 / 13 / 28 |
| b90 2% | 5.71 / 5.3 / 0.5 / 0.11 | 6 / 5 / 5 | 6.88 / 9.6 / 98 / 1.08 | 11 / 10 / 9 |
| b90 2.5% | 5.45 / 6.2 / 0.0 / 0.07 | 7 / 6 / 45 | 5.74 / 7.1 / 74 / 0.15 | 7 / 7 / 5 |
| live | 5.99 / 47.0 / 41.0 / 0.98 | | 6.03 / 18.2 / 135 / 2.90 | |

The real tapes run 2026-01-01 to 2026-12-05; APY there is from pricePerShare. The "three fees" are the nearest sweep
fees at least 10% below and above the pick's fee, and the fee itself.

**Findings:**
- **The global scan found no better optimum on F4 itself, but several equally good, very different designs.**
  - At 2%, the single-start run from live (6.59) and basin 2 (6.60) tie on held-out paths; basin 1 (6.85) is close.
  - At 2.5%, none of the three beats the best-90% pick on the geometric mean (7.25-7.76 against 7.16). That pick sits
    slightly under the 2.5% floor on these paths (score 2.47), though.
  - The F4 objective is a broad ridge across designs. Other sources have to choose among them.
- **Generator A separates them:**
  - The storm-off designs (2% s1, 2.5% s1: RPF about 0.48, trigger 5.5-6x) are the worst there (7.7-7.8 against live's
    6.4).
  - The designs with the storm mode in use are better than live there: 2% s2, 2.5% s2 (loss 2.8%, the lowest of all),
    2.5% s3 and 2% single.
- **2.5% s3 (g39c6, 46.9 bp) is the best on yield and the real feeds:**
  - the highest net yield on every source (F4 4.17% against live's 3.60%, Generator A 7.70% against 6.59%);
  - it passes December on Pyth at its fee and both neighbours (7-10%), with 0.10% peg expense;
  - the best Generator A geometric mean (5.20).
  - Its costs: the weakest F4 objective of the new picks (7.76, still far below live's 9.94), Generator A loss 4.8%
    (live 3.8%), and 127 days above 2% on Binance.
- **2.5% s2 (g48c3, 59.3 bp) is the most balanced on risk:** the highest score (2.70), the lowest Generator A tail and
  loss (35.5%, 2.8%), and the best Binance tape (6.1% peak). It fails December on Pyth at its own fee (48%), but peaks
  at 12% 10% lower: a knife edge, not its design.
- **The 2% geometric-mean picks all fail December on Pyth** (45-46%). For 2% s3 and single the fee 10% lower passes (7%);
  for s2 it peaks at 12%.
- **The best-90% 2% pick stays the most crash-protective on F4** (the lowest tail, loss 0.6%, and the lowest December-like
  peaks), at a 161.5 bp fee.

### Global scan for the best 90%: `minbody-map-y2026-v14-b90` and `minbody-ms-y2026-b90-v14-*`

**Why (user):** the best-90% objective did at least as well as `sqrt(trd_50 x trd_90)` on F4, and it aims at the
crashes that matter. The geometric-mean scan showed F4 has a broad ridge of equally good designs that differ a lot on
Generator A. So run the same two-stage global scan with the best-90% objective.

**Stage 1, no new simulation:** `map_basins.py --derive-from mingeo-map-y2026-v14 --mask-stat body --mask-q 90`
rescored the 2048 map points from their saved per-path worst weeks (the gitignored `gen-*.npz` on the cluster). The
score and the worst-25% cap don't depend on the objective. Rescoring with the map's own objective reproduces its logged
values to 6e-10.
- Live scores 14.29% on the map's 500 paths; the best feasible points 11.6% (2%) and 12.0% (2.5%).
- The basins are mostly the same as the geometric-mean map's, in another order. At 2% the three start points are the
  same three as before. At 2.5% the first two are the same and the third is new (RPF 0.429 static, 2.28x, 39.5 bp).
  The runs still differ, because the objective steers them.

**Stage 2** (`results/make_stage2.py --map minbody-map-y2026-v14-b90 --prefix minbody-ms-y2026-b90-v14 ...`,
`results/night11-2026-12-14.sh`, 08:11-15:29 UTC, about 80 min a run): as in the geometric-mean scan, 3 runs per floor,
sigma0 0.1, 50 generations, 2000 paths, each validated. The bar: the single-start best-90% runs reached 9.96% (2%) and
10.29% (2.5%) on the same paths (live 14.03%).

**No run beat the single-start on the search objective:** at 2%, 10.02 / 10.14 / 10.24%; at 2.5%, 10.95 / 10.57 /
11.34%.

**The picks at their exact fees** (`compare_picks.py`, `results/minbody-ms-y2026-b90-v14-compare.txt`; held-out F4 v14
4001-5000 and Generator A 2001-2500; "net" the mean APY less the peg expense; "w30" the worst-30% mean, which the user is
weighing as an objective):

| pick | settings | F4: best 90% / worst 25% / w30 / loss | F4: score / net | Gen A: best 90% (geo) / worst 25% / w30 / loss | Gen A net |
|---|---|---|---|---|---|
| 2% s1 g44c9 | 0.368 / 0.613 at 4.84x, 50.6 bp | 10.35 / 34.4 / 31.6 / 1.0% | 2.07 / 2.73 | 4.70 / 31.8 / 28.7 / 2.4% | 4.33 |
| 2% s2 g3c3 | 0.431 / 0.533 at 4.19x, 56.0 bp | 10.66 / 35.0 / 32.2 / 0.9% | 2.14 / 3.21 | 6.74 / 40.3 / 36.4 / 4.0% | 5.43 |
| 2% s3 g47c2 | 0.434 / 0.472 at 2.09x, 49.6 bp | 10.57 / 35.6 / 32.6 / 0.8% | 2.13 / 3.22 | 5.49 / 34.1 / 30.9 / 3.0% | 5.84 |
| 2% single g75c14 | 0.425 / 0.473 at 1.92x, 161.5 bp | **10.39 / 32.6 / 30.0 / 0.6%** | 2.11 / 3.77 | 7.50 / 42.5 / 38.6 / 3.2% | 5.96 |
| 2.5% s1 g48c13 | 0.415 / 0.482 at 4.60x, 50.6 bp | 11.37 / 36.5 / 33.5 / 1.1% | 2.55 / 3.19 | 6.28 / 44.0 / 39.5 / 4.0% | 7.18 |
| **2.5% s2 g31c14** | 0.355 / 0.950 at 4.18x, 51.7 bp | **11.00 / 35.2 / 32.4 / 0.6%** | **2.66** / 3.44 | **5.59 / 36.4 / 32.9 / 3.0%** | 5.69 |
| 2.5% s3 g29c13 | 0.444 / 0.537 at 1.21x, 54.3 bp | 11.86 / 38.3 / 35.3 / 1.2% | 2.56 / 4.02 | 9.45 / 57.1 / 51.9 / **7.4%** | 8.03 |
| 2.5% single g95c11 | 0.410 / 0.970 at 5.93x, 59.5 bp | 10.98 / 36.8 / 33.8 / 1.2% | 2.47 / 3.45 | 6.30 / 41.4 / 37.2 / 4.2% | 5.86 |
| live | 0.45, 30 bp | 14.50 / 44.8 / 41.4 / 1.4% | 2.58 / 3.60 | 6.39 / 42.3 / 38.3 / 3.8% | 6.59 |

| pick | Pyth: APY / max / end / peg | Pyth max at fee -10%+ / own / +10%+ | Binance: APY / max / end / peg | Binance max at the three fees |
|---|---|---|---|---|
| 2% s1 | 5.03 / 4.7 / 1.9 / 0.12 | 33 / 5 / 39 | 4.44 / 33.5 / 28.2 / 0.60 | 7 / 33 / 45 |
| 2% s2 | 5.01 / 46.5 / 40.6 / 3.03 | 9 / 47 / 18 | 6.64 / 10.7 / 6.1 / 1.38 | 7 / 11 / 5 |
| 2% s3 | 5.75 / 15.4 / 5.6 / 2.43 | 41 / 15 / 15 | 5.46 / 11.4 / 8.0 / 0.15 | 19 / 11 / 11 |
| 2% single | 5.71 / 5.3 / 0.5 / 0.11 | 6 / 5 / 5 | 6.88 / 9.6 / 3.3 / 1.08 | 11 / 10 / 9 |
| 2.5% s1 | 5.75 / 6.8 / 2.3 / 0.11 | 5 / 7 / 41 | 6.26 / 8.6 / 1.3 / 0.99 | 7 / 9 / 6 |
| **2.5% s2** | 7.38 / 12.8 / 9.5 / 0.24 | 33 / 13 / 24 | 6.03 / 6.9 / 1.5 / 0.09 | 7 / 7 / 12 |
| 2.5% s3 | 7.13 / 46.4 / 40.5 / 0.90 | 18 / 46 / 5 | 8.88 / 12.5 / 6.9 / 2.19 | 47 / 12 / 12 |
| 2.5% single | 5.45 / 6.2 / 0.0 / 0.07 | 7 / 6 / 45 | 5.74 / 7.1 / 1.8 / 0.15 | 7 / 7 / 5 |
| live | 5.99 / 47.0 / 41.0 / 0.98 | | 6.03 / 18.2 / 6.9 / 2.90 | |

**Findings:**
- **2.5% s2 (g31c14) improves on the 2.5% single-start pick at a realistic fee.**
  - Settings: RPF 0.355, storm 0.950 at 4.18x, windows 2.9 h / 12.2 d, 51.7 bp, LevAMM fee 1.27%, fast / slow EMA
    1.64 h / 32.5 h, step cap 1.28%.
  - F4: it ties on the best-90% mean (11.00 against 10.98) and is better on the tail (worst 25% 35.2 against 36.8),
    total loss (0.6% against 1.2%) and score (2.66 against 2.47), at the same net yield.
  - Generator A: clearly better (worst 25% 36.4 against 41.4, loss 3.0% against 4.2%; live 42.3, 3.8%).
  - Real tapes: robust on Binance (6.9% peak, 7-12% across the fees). On Pyth it peaks at 12.8% but ends December
    9.5% under, with 24-33% at the neighbouring fees.
- **The 2% scan found nothing better than the single-start on F4.** The single-start (161.5 bp, LevAMM fee 0.25%)
  keeps the best F4 tail and the steadiest real tapes. Of the realistic-fee picks, s3 (g47c2, 49.6 bp) is the most
  balanced, and s1 (g44c9) the safest on Generator A at the lowest yield.
- **2.5% s3 (g29c13)** is the worst pick on Generator A (worst 25% 57%, loss 7.4%), with the storm mode on at 1.21x.
- **Over both global scans, F4 v14 alone has a broad ridge of equal designs.** The search's best value is reached about
  equally from live and from the map's basins. The picks differ mainly on Generator A and on the real tapes, which the
  F4 objective doesn't see.

### Global scan for the worst 35%: `mintail35-map-y2026-v14` and `mintail35-ms-y2026-v14-*`

**Why (user):** a tail-only objective. On the picks so far, the worst-30-40% mean separates them most cleanly (median
paired z about 2.3), and about half of the paths in it are December-like. Here the objective is the mean of the worst
35% of the weekly TRD (`--mask-stat cvar --mask-q 65`), with the same score floors (2%, 2.5%) and the worst-25% cap.

**Stage 1:** the map rescored again, with no new simulation (`map_basins.py --derive-from mingeo-map-y2026-v14
--mask-stat cvar --mask-q 65`). Live scores 39.2% on the map's 500 paths; the best feasible points 32.5% (2%) and 33.6%
(2.5%).
- At 2% the start points are the same three basins as in the earlier scans.
- At 2.5% two repeat. The new one is RPF 0.413 / 0.452 at 2.72x, 90.9 bp, LevAMM fee 0.22% (the high-fee, low-LevAMM
  regime).

**Stage 2** (`results/make_stage2.py ... --mask-stat cvar --mask-q 65 --with-live`, `results/night12-2026-12-14.sh`,
launched 15:45 UTC): the best-90% runs as templates with the objective replaced. 3 basin runs per floor (sigma0 0.1) and
a run from live (s0, sigma0 0.2), because in both earlier scans the run from live tied or beat the basin runs. 50
generations each, 2000 paths, each validated. Live's worst-35% mean on the search paths is 37.91%.

**Search results** (15:45-02:21 UTC, 60-100 min a run; worst-35% mean on the search paths, live 37.91%):
- 2%: from live 29.20, basins 28.44 / **28.08** / 28.82.
- 2.5%: from live 31.73, basins 29.41 / **28.09** / 29.51.
- This time the basin starts beat the run from live, which was still improving at generation 50.

**The picks at their exact fees** (`compare_picks.py --worst 35`, `results/mintail35-ms-y2026-v14-compare.txt`;
held-out F4 v14 4001-5000 and Generator A 2001-2500):

| pick | settings | F4: worst 35% / worst 25% / loss | F4: score / APY / net | Gen A: worst 35% / loss / net | Pyth: peak / end (fees -10% / own / +10%) | Binance: peak / end |
|---|---|---|---|---|---|---|
| 2% from live g49c1 | 0.319 / 0.667 at 2.51x, 75.7 bp | 29.3 / 34.0 / 0.8% | 2.28 / 4.78 / 3.09 | 36.9 / 4.8% / 7.30 | 31 / 26 (11 / 31 / 44) | 14.2 / 10.6 |
| 2% s1 g49c1 | 0.339 / 0.753 at 4.08x, 49.8 bp | 28.5 / 33.3 / 0.8% | 2.16 / 4.21 / 2.67 | 31.0 / 3.6% / 5.07 | 45 / 40 (8 / 45 / 47) | 6.4 / 0.0 |
| 2% s2 g33c12 | 0.432 / 0.552 at 4.40x, 66.0 bp | 29.5 / 34.8 / 1.0% | 2.00 / 4.66 / 3.14 | 33.8 / 3.6% / 6.61 | 46 / 40 (40 / 46 / 14) | 12.1 / 0.6 |
| **2% s3 g23c5** | 0.351 / 0.713 at 4.48x, 61.4 bp | 30.3 / 35.5 / 1.2% | 2.12 / 4.55 / 2.88 | 30.5 / 3.4% / 5.85 | **9 / 6** (10 / 9 / 44) | **5.4 / 0.0** |
| 2.5% from live g37c1 | 0.371 / 0.624 at 4.33x, 74.2 bp | 31.5 / 36.7 / 0.9% | 2.71 / 5.25 / 3.40 | 42.9 / 6.2% / 6.49 | 34 / 29 (26 / 34 / 14) | 14.4 / 10.7 |
| **2.5% s1 g47c2** | 0.308 / 0.965 at 4.76x, 47.5 bp | 30.9 / 36.1 / 1.1% | 2.57 / 4.53 / 2.76 | **28.3 / 2.6%** / 4.78 | **10 / 7** (11 / 10 / 30) | **6.5 / 0.0** |
| **2.5% s2 g36c15** | 0.464 / 0.660 at 5.14x, **161.2 bp, LevAMM 0.23%** | **28.4 / 33.1 / 0.6%** | 2.42 / 5.96 / **4.33** | 36.9 / 3.0% / 6.43 | **9.5 / 0.0 (7 / 9 / 5)** | 11.1 / 4.1 |
| 2.5% s3 g44c5 | 0.320 / 0.970 at 5.66x, 52.5 bp | 29.7 / 34.9 / 0.9% | 2.64 / 4.58 / 2.89 | 31.3 / 3.2% / 4.94 | 33 / 28 (11 / 33 / 50) | 26.1 / 21.5 |
| b90 2% single g75c14 | 0.425 / 0.473 at 1.92x, 161.5 bp, LevAMM 0.25% | 27.9 / 32.6 / 0.6% | 2.11 / 5.30 / 3.77 | 35.4 / 3.2% / 5.96 | 5 / 0.5 (6 / 5 / 5) | 9.6 / 3.3 |
| b90 2.5% s2 g31c14 | 0.355 / 0.950 at 4.18x, 51.7 bp | 30.1 / 35.2 / 0.6% | 2.66 / 5.11 / 3.44 | 30.0 / 3.0% / 5.69 | 13 / 9.5 (33 / 13 / 24) | 6.9 / 1.5 |
| live | 0.45, 30 bp | 38.5 / 44.8 / 1.4% | 2.58 / 6.10 / 3.60 | 35.0 / 3.8% / 6.59 | 47 / 41 | 18.2 / 6.9 |

**Findings:**
- **Two objectives now find the same high-fee region independently.** The worst-35% 2.5% basin-2 run (g36c15) ended
  at 161.2 bp with a 0.23% LevAMM fee, as the best-90% 2% single-start did (161.5 bp, 0.25%).
  - g36c15 has the highest F4 net yield of any pick (4.33% against live's 3.60%) with the lowest tail of the scan.
  - It passes December on Pyth at its own fee and both neighbours (5-9%), with a real-tape APY of about 7.5%.
  - Generator A rates it worse than live (worst 35% 36.9 against 35.0), as it does the best-90% single-start.
  - The user: "very very nice"; robustness to the optimisation method is good news. The open question is whether the
    0.23% LevAMM fee is realistic.
- **The realistic-fee picks that pass both real feeds** are 2% s3 g23c5 and 2.5% s1 g47c2. Both are among the best on
  Generator A (g47c2: worst 35% 28.3, loss 2.6%, the second-lowest of any pick). Both give up about 0.7-0.8 points of
  F4 net yield against live, and both push the slow-EMA ratio to its bound (20).
- **The run from live was the weakest start at both floors:** with sigma0 0.2 it hadn't converged in 50 generations.
- **On held-out paths the best worst-35% mean is still the best-90% 2% single-start's** (27.9, against g36c15's 28.4;
  within noise).

### Global scan for the best 85%: `minbody-map-y2026-v14-b85` and `minbody-ms-y2026-b85-v14-*`

**Why (user):** best-85% only ever ran as single-start searches (on v14: the 2% run g82c9; the 2.5% run stopped at
generation 22). This is the same multi-basin scan with the best-85% objective.

**Setup:** the map rescored without simulation (`--derive-from ... --mask-stat body --mask-q 85`).
- Live scores 12.92% on the map's 500 paths; the best feasible points 10.36% (2%) and 10.62% (2.5%).
- The start points are the same basins as in the best-90% scan.
- 3 basin runs plus a run from live per floor, as in the worst-35% scan.

`results/night13-2026-12-15.sh` (queued 19:12 UTC on 2026-12-14) waits for night12 to finish. It then installs the
staged `driver.py` (`~/generator_for_yb_simulations/staged-night13`, the comparison list with these runs), so the
running chain's code is not changed under it.

**Results** (02:22-11:52 UTC on 2026-12-15, 55-100 min a run; best-85% mean on the search paths, live 12.64%):
- 2%: from live 8.90, basins 8.84 / 9.01 / **8.73** (the old single-start reached 8.64 in 100 generations).
- 2.5%: from live 9.44, basins **9.32** / 9.44 / 9.51.
- Every pick is at a realistic fee (54-65 bp, LevAMM fee 0.9-1.6%); best 85% never reached the 161 bp region.
- The 2% basin-2 run never left its start, the same point as best-90% basin 2 (g3c3).
- Two stand out (full numbers in the cross-scan comparison below):
  - **2.5% basin 3, g41c12** (58.1 bp): the highest F4 net yield of any pick, with Pyth and Binance passed at its fee.
  - **2% basin 3, g44c2** (53.8 bp): one day above 2% on Pyth all year.

### All global-scan picks compared (`results/all-picks-y2026-v14.sh`)

**What:** every pick of the four F4-v14-only scans (`sqrt(best50 x best90)`, best 90%, worst 35%, best 85%; 2% and
2.5% floors), the single-start picks and live, 32 in all, each at its exact fee. The script reads the runs' outputs, so
no simulation is needed. It writes `all-picks-y2026-v14-compare.txt` (the full table, both generators and both real
feeds), `.json` and `.png`.

**The chart** (`all-picks-y2026-v14.png`): the worst-35% mean against the net yield (mean APY less the peg expense), on
F4 and Generator A. Colour is the scan, a square marks a fee of 120 bp and up.

**The shortlist** (held-out F4 4001-5000 and Generator A 2001-2500; real 2026 tapes; "w35" the worst-35% mean of the
worst week; "net" the mean APY less the peg expense):

| pick | settings | F4: w35 / loss / net | Gen A: w35 / loss / net | Pyth: peak / end (fees -10% / own / +10%) | Binance: peak / end |
|---|---|---|---|---|---|
| g36c15 (worst 35%) | 0.464 / 0.660 at 5.14x, **161 bp, LevAMM 0.23%** | 28.4 / 0.6% / **4.33** | 36.9 / 3.0% / 6.43 | **9.5 / 0 (7 / 9 / 5)** | 11.1 / 4.1 |
| g75c14 (best 90%) | 0.425 / 0.473 at 1.92x, **161.5 bp, LevAMM 0.25%** | **27.9 / 0.6%** / 3.77 | 35.4 / 3.2% / 5.96 | **5.3 / 0.5 (6 / 5 / 5)** | 9.6 / 3.3 |
| **g41c12 (best 85%)** | 0.456 / 0.608 at 1.63x, 58.1 bp, LevAMM 1.23% | 32.0 / 0.7% / **4.35** | 37.0 / 4.0% / **7.76** | 10.1 / 6.8 (11 / 10 / 18) | 14.2 / 10.7 |
| g31c14 (best 90%) | 0.355 / 0.950 at 4.18x, 51.7 bp, LevAMM 1.27% | 30.1 / 0.6% / 3.44 | 30.0 / 3.0% / 5.69 | 12.8 / 9.5 (33 / 13 / 24) | 6.9 / 1.5 |
| g44c2 (best 85%) | 0.452 / 0.517 at 3.65x, 53.8 bp, LevAMM 1.14% | 30.1 / 0.7% / 3.30 | 31.0 / 2.8% / 5.63 | 9.1 / 6.2 (10 / 9 / 45), 1 day >2% | 10.5 / 7.3 |
| g23c5 (worst 35%) | 0.351 / 0.713 at 4.48x, 61.4 bp, LevAMM 1.25% | 30.3 / 1.2% / 2.88 | 30.5 / 3.4% / 5.85 | 9.3 / 6.2 (10 / 9 / 44) | **5.4 / 0** |
| g47c2 (worst 35%) | 0.308 / 0.965 at 4.76x, 47.5 bp, LevAMM 1.18% | 30.9 / 1.1% / 2.76 | **28.3 / 2.6%** / 4.78 | 10.1 / 6.9 (11 / 10 / 30) | 6.5 / 0 |
| live | 0.45, 30 bp | 38.5 / 1.4% / 3.60 | 35.0 / 3.8% / 6.59 | 47 / 41 | 18.2 / 6.9 |

**Findings:**
- **Every pick beats live on the F4 tail** (worst 35%: 27.9-33.0 against 38.5). The scans disagree on what they give
  up for it: yield, the Generator A tail, or robustness on the real tapes.
- **The high-fee region** (g36c15, g75c14) has the lowest F4 tails and the steadiest real tapes, at all three fees on
  Pyth. Generator A rates it about like live. It needs a LevAMM fee of about 0.23-0.25%.
- **g41c12 (best 85%, 2.5%) is the realistic-fee pick closest to beating live on every count.**
  - F4: net 4.35% against 3.60%, worst 35% 32.0 against 38.5.
  - Generator A: net 7.76% against 6.59%, with total losses about the same (4.0% against 3.8%), but a slightly
    worse tail (37.0 against 35.0).
  - Real feeds: it passes both (peaks 10% and 14%, against live's 47% and 18%).
- **The balanced realistic picks** (g31c14, g44c2, g23c5) have tails around 30 on both generators and pass the real
  feeds at their fee, at 0.2-0.7 points of F4 net yield below live. g47c2 is the safest on Generator A, at a lower
  yield.
- **The slow-to-fast EMA ratio is at its bound (20)** in g41c12, g23c5 and g47c2. A wider bound may be worth a try.
- **Across objectives, F4 v14 alone has a broad ridge of equally good designs.** Starting from live finds it about as
  well as the map's basins. Generator A and the real tapes are what separate the picks.

### Global scan for sqrt(worst 35% x best 90%): `minmix-map-y2026-v14` and `minmix-ms-y2026-v14-*`

**Why (user, 2026-12-15):** the worst-35% and best-90% scans gave the most robust picks. Combine them:
`--mask-stat geocvar --mask-q 65`, the geometric mean of the worst-35% mean and the best-90% mean of the weekly TRD, with
the 2% and 2.5% floors and the worst-25% cap.

**How it weighs the paths** (live on held-out F4; each path's share of the objective's sensitivity):
- the calm half: 40%;
- the 50-65% band: 12%;
- the 65-90% band, in both factors: 40%;
- the worst 10%: 8%;
- December-like paths: 32%.

That is more even than any objective before: best 90% gave December-like paths 25%, worst 35% about 53%, and
sqrt(best 50% x best 90%) 15%.

**Setup:**
- The map rescored with no new simulation. Live scores 23.68% on the map's 500 paths; the best feasible points 19.42%
  (2%) and 20.03% (2.5%).
- The start points are the worst-35% scan's, including the 90.9 bp start that led there to g36c15.
- 3 basins and a run from live per floor; `results/night14-2026-12-15.sh`, launched 12:24 UTC. Live's value on the
  search paths is 23.07%.

**Results** (12:24 UTC on 2026-12-15 to 01:02 on 12-16, about 100 min a run under a heavily shared cluster):
- On the search paths (live 23.07%): at 2%, 17.86 / 16.68 / 16.90 / 17.08 (live start, basins); at 2.5%, 18.78 / 17.71
  / 17.58 / 17.17.
- Two 2.5% picks went to the high-fee region (g41c7 at 166.9 bp and g37c5 at 148.3 bp, LevAMM fee about 0.2-0.3%). That
  makes this the third objective to find it.
- All picks are in `all-picks-y2026-v14-compare.txt` (now 40 picks, `all-picks-y2026-v14.sh`).

**The metric scorecard** (`results/metric_scorecard.py`; each scan's picks at both floors, single-starts included,
realistic fees below 120 bp only; held-out F4 and Generator A; real 2026 tapes):

| objective | picks | F4 worst 35% median / net | Gen A: picks better than live / loss / net | Pyth under 20% at own fee | both feeds | band fees, both feeds | design spread |
|---|---|---|---|---|---|---|---|
| sqrt(best 50 x best 90) | 7 | 31.2 / 3.67 | 57% / 4.6% / 6.22 | 29% | 29% | 40% | 1.20 |
| best 90% | 7 | 30.2 / 3.22 | 71% / 4.0% / 5.84 | 71% | 57% | 40% | 1.01 |
| worst 35% | 7 | 29.7 / 2.89 | 71% / 3.6% / 5.85 | 29% | 29% | 33% | 1.06 |
| best 85% | 9 | 30.5 / 3.58 | 67% / 3.8% / 6.12 | 33% | 33% | 40% | 1.18 |
| **sqrt(worst 35 x best 90)** | 6 | 30.2 / 2.85 | **100% / 3.2%** / 4.99 | **83%** | 50% | **60%** | 1.22 |
| live | | 38.5 / 3.60 | - / 3.8% / 6.59 | no (47%) | no | | |

"Design spread" is the median distance between a scan's picks in the [0, 1] coordinates of the 13 settings; the box's
diagonal is 3.6.
- **The mixed metric's picks are the most robust off their training set:** every realistic one beats live's Generator A
  tail, with the lowest total losses (3.2%). Five of six hold the Pyth December at their own fee.
- **They also earn the least:** net yield 2.85% on F4 and 4.99% on Generator A, against live's 3.60% and 6.59%.
- **The rankings mostly track a robustness-yield trade-off.** sqrt(best 50 x best 90) and best 85% earn the most and are
  the least robust on Generator A and the real feeds; the mixed metric is the opposite.
- **The real-feed columns rest on 6-9 picks per objective,** and earlier analysis showed a pick's real-tape result is
  largely a knife edge. 5/6 against 2/7 is suggestive, not conclusive.
- **No objective converges on one design** (spread 1.0-1.2 in every scan): F4 v14 has a broad ridge of equally good
  settings.

### A storm donation rate: `mindon-mix-y2026-v14-*` (2026-12-16)

**The idea (the user's):** calm and storm regimes each get their own RPF and their own donation rate.
- The storm rate is `pool.hot_donation_apy` (patches/harness-yb-hot-donation.patch). It switches the YB actor's debt
  rate while the pool's regime detector reads hot; unset, or equal to the calm rate, the result is bit-identical.
- Searched together with everything else (14 settings), minimising sqrt(worst 35% x best 90%), the metric whose picks
  held the real Pyth December best. Floors 2% and 2.5%; from live and from g28c0 / g41c7 (`results/make_hotdon.py mix`,
  `results/night16-2026-12-16.sh`; a worst-35% version, night15, was stopped after 6 generations for this).

**What the search chose:** no calm donation (0.00%) and a small storm one, 0.12-0.64% a year while hot.

| pick | fee | storm donation | held-out objective (start's) | F4 worst 35% / net | Gen A worst 35% / net | Pyth max TRD | Binance |
|---|---|---|---|---|---|---|---|
| 2% from live, g45c2 | 65.9 bp | 0.12% | 16.5% (g38c11 17.5%) | 28.8 / 3.60 | 36.0 / 6.29 | **47.4%** | 13.5% |
| 2% from g28c0, g46c12 | 63.7 bp | 0.21% | 16.6% (16.5%) | 28.9 / 3.21 | 32.9 / 5.20 | 17.8% | 12.0% |
| 2.5% from live, g44c11 | 55.9 bp | 0.64% | 17.6% (g37c5 18.1%) | 31.1 / 3.42 | 31.6 / 7.78 | 23.2% | 14.6% |
| 2.5% from g41c7, g49c8 | 53.4 bp | 0.13% | 17.7% (17.5%) | 31.2 / 3.21 | 39.2 / 7.50 | 35.3% | 11.4% |
| live | 30 bp | - | - | 38.5 / 3.60 | 35.0 / 6.59 | 47.0% | 18.2% |

- **No better objective:** the best held-out values at each floor (16.5% at 2%, 17.5% at 2.5%) are the mixed scan's.
  The live starts caught up with its basin starts; the basin starts did not improve.
- **More yield on F4:** net 3.21-3.60% against 2.72-3.27% for the mixed scan's realistic picks, at similar tails.
- **Generator A is mixed:** g44c11 is among the best realistic picks there (worst 35% 31.6, net 7.78); g49c8 and g45c2
  are worse than live on the tail.
- **The real Pyth December: 1 of 4 under 20%** (g46c12, and only just: 47% at the next sweep fee up). g45c2 froze as
  live did. All four hold on Binance.
- **The metric's 83% on Pyth did not repeat** in these four searches with it. With 4-6 picks a group and knife-edge
  outcomes, both figures are within luck of each other.
- Whether the storm donation itself, rather than the search's other moves, causes the yield gain or the Pyth failures
  needs an ablation: the same picks with the storm rate set to the calm one. Not run.

### Can simulated paths predict which picks hold up on the real Pyth feed? (2026-12-15: no)

**Why (user):** some picks come through the real 2026 on Pyth (the oracle the pool uses) and others don't, with
little visible difference on F4. Is there a metric to minimise, or a kind of path, that would separate them?

**What was tried** (34 picks, each at its exact fee; all scripts in `results/`):
- `predict_real.py`: 51 statistics of held-out F4 and Generator A (tails, percentiles, peaks, end-of-year discounts,
  December-like paths, tails across the fee band) against each pick's real-tape robustness, the mean peak TRD over the
  sweep fees within /1.6..x1.6 of its own fee. Best |rho| 0.21; chance gives 0.49.
- **Consistency of the target itself:** Pyth against Binance rho +0.13 (band) and -0.17 (own fee); within Pyth, the
  fees below against the fees above +0.12. So it is mostly knife edge.
- `predict_pyth_new.py`: per-path fee stability on the simulated paths (how often a path's peak swings across the band)
  and a recovery ratio. Fee stability fails with the sign reversed. Lingering end-of-year discounts on F4 come closest
  (rho about 0.4-0.46, under chance): the slow re-peg trade-off.
- `band_search.py`: every percentile-band mean [a%, b%] of the worst-week, peak and end-of-year TRD on both generators,
  330 metrics. Nothing above chance (0.52).
  - **Every F4 worst-week band points the wrong way** (rho -0.13 to -0.35): minimising F4 TRD further, among picks
    already far better than live, slightly favours designs that do worse on Pyth.
  - Generator A's calmer bands point the right way, weakly (+0.2), and partly by leakage: it is built from real weeks.
- `pyth_robust_curves.py` (`pyth-robust-curves.png`): worst-week TRD against path percentile for two robust and two
  non-robust picks.
  - The curves are nearly the same. On F4 the robust ones run 0.5-4 points higher.
  - The real year lands at about the 21st percentile of the robust picks' distributions and about the 65th of the
    others'.
- `abrupt_paths.py`: the largest 1/6/24/72 h falls and rises of each F4 path, in units of its typical move, and each
  pick's damage on the 10% and 25% most abrupt paths. Nothing above chance; the robust picks are slightly worse on F4's
  most abrupt paths.
  - The real 2026 is ordinary in hourly abruptness; only its 72 h fall (18x typical) is at the 91st percentile.
- `discriminating_paths.py`: path by path, the picks robust on both real feeds against those failing Pyth.
  - There is a weak but consistent path-level signal (split-half r +0.25).
  - The paths where the robust picks do better look like the other extreme paths.
- **A stress set** (`f4_year_stats.py`, `stress_eval.py`, `results/stress-drop-y2026/`): 30,000 fresh v14 paths
  described, and 500 drawn from the 13% whose max drawdown and 72 h fall are both at least 2026's (57.7%, 31.1%). Every
  pick and live evaluated on them.
  - The robust group is no better: mean peak 54.8% against 53.2%, total loss 7.8% against 6.9%. Live: 66.0%, 12.2%.
  - Across all picks, rho with Pyth robustness is -0.23 to +0.06.
  - The two 161 bp picks are best there (48.6%, 49.3%). g41c12 is the worst pick on the stress set, though robust on
    both real feeds.

**What F4 v14 does and doesn't produce** (30,000 paths, 2026): the real year's drops are inside its range.
- max drawdown 57.7%: 81st percentile;
- worst 90-day drawdown: 62nd;
- worst 72 h fall: 74th.

Only persistence is rare: ending the window 51% below the start happens in 0.23% of paths. The user: the size of the
drop matters, not where the year ends. Feedback for the F4 agent is in `yb_checks/CRASHES.md`: drop depth fine,
persistence a side note.

**Conclusion:** among picks that beat live on simulated paths, the real 2026 tape cannot rank them, and no statistic of
the simulated paths predicts which ones it favours.
- Choose on both generators, yield and realism rules, such as the user's idea of a base fee below 2x the LevAMM fee.
- Use the real tape as a sanity check that a pick is not broken.
- The one untested idea is a realistic oracle on F4: a feed residual drawn from the real Pyth against Binance. It targets
  what differs between the feeds; it needs a small code change.

**Rechecked with 44 picks (2026-12-16, after the storm-donation searches; `results/separate_pyth.py`).**
- 22 picks hold the Pyth December at their exact own fee and 22 don't. 67 candidates: the F4 and Generator A statistics
  above, plus every setting (the storm donation included).
- **Held or not:** nothing clears chance (best AUC 0.24, Generator A's recovery; chance 0.27).
- **The softer target** (the share of band fees that hold): Generator A's recovery is right at the line (rho -0.49,
  chance 0.47), and below it among the 40 realistic-fee picks (-0.39, chance 0.50). That statistic is the mean
  end-of-year TRD over the peak, on paths peaking above 20%: picks whose Generator A drawdowns recover hold Pyth more
  often.
- **The storm donation setting separates nothing** (AUC 0.46).
- **A hint against squeezing F4's tail,** also within chance: among realistic picks, the better half on F4's worst 35%
  held 7 of 20, the worse half 11 of 20 (rho +0.47, chance 0.50).
- **Worth a pre-registered test:** Generator A's recovery, predicted for the next scan's picks before their real-tape
  runs are read.

### Does volatility before a fall help the pool follow it? (2026-12-16: on F4, the opposite)

**The user's idea:** what keeps price_scale attached is a re-peg reserve built before the move, so a volatile run-up
might leave a bigger one than a calm one.

**Test** (`results/premove_vol.py`): the outcome only, not the reserve itself.
- Paths: the 131 December-like held-out F4 paths whose worst 72 h fall starts at least 90 days in.
- Predictor: the volatility before the fall.
- Outcome: the share of the 45 settings (44 picks and live) that froze, meaning a peak TRD of 30% or more.

**Result: more volatility before the fall goes with more freezing,** not less. This holds given the fall's size and
timing, and for every one of the 45 settings.

| 30 days before the fall | paths | live frozen | picks frozen (median) | mean fall |
|---|---|---|---|---|
| calm (< 49% a year) | 44 | 57% | 34% | 41.4% |
| middle | 43 | 70% | 58% | 44.2% |
| volatile (>= 57%) | 44 | 86% | 68% | 45.8% |

- Rank correlation with the frozen share: 30-day volatility +0.42, or +0.30 given the fall size and timing (chance
  0.18). The last week against the quarter before (vol7 / vol90) shows nothing (+0.06).
- The real 2026 December came after a fairly lively month: its 30-day volatility sits at the 69th percentile of these
  paths, its 90-day one at the 28th.
- **Caveat:** the outcome is the year's peak TRD. A volatile month can make its own peak before the fall, and there is
  no per-path timing to separate the two. Settling that, and measuring the reserve at the fall's start, needs full
  traces of a sample of these paths (pps_trace.py --source f4 --id). Not run.

**Correction: the real December's detachment started in early November** (the user, 2026-12-16).
- The frozen picks' price_scale stopped following at about 77k around Nov 6-12. The price had dropped through 80k on
  Oct 28. By the worst 72 h (Dec 2-5) their gap was already about 31%.
- So keying on the worst 72 h tests the wrong moment, on the real tape and probably on F4 too. Above, "before the fall"
  partly measured the slide itself.

**What separated held from frozen on the real tape** (`results/pyth_onset_gap.py`, the 44 picks' full Pyth traces):
where price_scale sat when the slide began.
- In August-September the price rallied from 63k to 87k.
- Most picks that held never followed that rally: their scale stayed at 69-72k, 10-15% below the price, through
  September and October.
- The frozen picks and live followed it up to 78-84k.

| date | median gap, held | median gap, froze | rank correlation with the December peak |
|---|---|---|---|
| Sep 15 | -10.3% | -5.5% | +0.63 |
| Oct 1 | -15.1% | -8.4% | +0.64 |
| Oct 28 | -11.1% | -0.2% | +0.61 |
| Nov 12 | +0.3% | +3.2% | +0.86 |

- The October correlation is measured before the slide, so it is not circular.
- **Reading:** when the slide came, the price fell to a lagging scale without any re-peg. Those picks then had to follow
  only from about 74k, with the budget they never spent chasing the rally.
- In the user's terms, the reserve was built by restraint on the way up, not by volatility.
- **One path:** whether this generalises needs F4 traces (gap and re-peg budget at the onset of a slide). Not run.

**Does it generalise? Traced on F4 (2026-12-16, `results/slide_onset.py`): no.**
- Paths: the 131 December-like held-out F4 paths with the fall 90+ days in. Settings: g38c11 (held on the real tape),
  g18c14 (froze there) and live, all fully traced with the re-peg budget (pps_trace.py now records it).
- The slide's onset: the high of the 60 days before the worst 72 h, a median 36 days before it; the median depth from
  there is 51%, the same as the real one (84k to 41k).
- The outcome: the peak TRD while the scale is above the price, from the onset to 30 days after the fall; frozen means
  30% or more.

| | g38c11 | g18c14 | live |
|---|---|---|---|
| frozen, all slides | 50% | 50% | 69% |
| scale >= 10% below the price at the onset | 41% (29 slides) | 52% (23) | 68% (41) |
| within -2..+1% | 53% (73) | 48% (79) | 68% (47) |
| AUC of the onset gap for freezing | 0.52 | 0.50 | 0.56 |
| AUC of the slide's depth | 0.84 | 0.83 | 0.84 |
| frozen: shallow / middle / deep slides (46 / 51 / 59%) | 11 / 60 / 80% | 14 / 56 / 80% | 36 / 79 / 91% |

- **The scale's position at the onset does not predict freezing on F4,** not even at matched depth, and not when the
  scale lags 10% or more. The rally into the high predicts nothing either.
- **The slide's depth is what predicts.** The real slide (51%) is in the middle tercile, where the picks freeze 56-60%
  of the time: a coin flip, as 22 of the 44 picks found.
- **The re-peg budget is never stored:** about 0.01-0.02% of the virtual price at the onset for every setting, on F4 and
  on the real tape alike (local re-traces in results/slide-onset/real). The pool re-pegs whenever vp_boosted exceeds
  lp_xcp_profit, so it spends the budget as soon as it earns it. The only reserve there can be is an unspent re-peg
  (a lagging scale), and on F4 that does not reliably help.
- **So the real December's split** (held picks had not followed the autumn rally) looks like a property of that one
  path, consistent with the earlier finding that which picks froze there is close to luck.

**When does TRD start opening on the slides that froze?** (the user, 2026-12-16; `results/slide_opening.py`, the same
traces)
- The final detachment begins with the price about 25% down from the slide's high. That is when TRD last sits under
  1%: a median 3-7 days before the worst 72 h.
- About half the frozen slides open a week or more before: 43-51% with TRD past 1%, 32-39% past 2%. The rest open with
  the crash itself.
- The real December was an early one: live's and g18c14's TRD left 1% 19 days before (price down 19% from 84k) and
  passed 5% 8.6 days before.

| by 3 days before the fall | g38c11 | g18c14 | live |
|---|---|---|---|
| TRD >= 2%: frozen slides / held slides | 73% / 17% | 69% / 11% | 73% / 22% |
| frozen once TRD >= 2% | 81% | 87% | 88% |
| TRD >= 5%: frozen slides / held slides | 53% / 0% | 49% / 0% | 50% / 0% |
| frozen once TRD >= 5% | 100% | 100% | 100% |

- **An opening TRD warns:** no held slide ever reached 5% before the crash. About half the bad detachments show it days
  to weeks ahead, while the price is down only 20-30%.
- So a response keyed to TRD (or the scale's gap), rather than to the volatility regime, would have time to act in
  about half the bad cases. Not tested.

**What was RPF inside the slides?** (the user, 2026-12-16; `results/slide_rpf.py`)
- Measured exactly: patches/harness-trace-rpf.patch (trace only) records the RPF in force and the driver's regime;
  pps_trace.py keeps them as c<k>_rpf / c<k>_hot. Live sits at 0.45 throughout.

| | before the high (30 d) | the slide | the opening (frozen early) | the crash (72 h) |
|---|---|---|---|---|
| g38c11 (0.284 / 0.476): frozen early (24) | 20% storm, mean 0.322 | 24%, 0.328 | 30%, 0.341 | 51%, 0.381 |
| frozen late (42) | 20%, 0.321 | 26%, 0.333 | - | 61%, 0.400 |
| held (65) | 20%, 0.322 | 25%, 0.331 | - | 61%, 0.400 |
| g18c14 (0.329 / 0.687): frozen early (21) | 4%, 0.342 | 5%, 0.346 | 5%, 0.348 | 25%, 0.419 |
| frozen late (44) | 4%, 0.342 | 4%, 0.345 | - | 33%, 0.452 |
| held (66) | 4%, 0.342 | 4%, 0.344 | - | 31%, 0.441 |

- **Through the slides RPF sat at the calm level.** A gradual slide is a trend, not a variance spike, so the
  volatility detector barely fires; it comes on in the crash itself.
- **RPF was the same in the slides that froze and the ones that held.** If anything, the early-frozen ones spent
  slightly more time at the storm RPF during the opening, which is the wrong way (more profit kept from re-pegs).
- The real tape agrees: g18c14 sat at about 0.35 (5% storm) through its 19-day opening.
- **The pool already has a response keyed to the gap:** detach_gap / detach_rpf (patches/twocrypto-reserve.patch).
  - It was tested on 2026-12-08 (f4-drv driver-check): |oracle / scale - 1| >= 3, 5 or 10% sets RPF 0.10.
  - It halved the weekly TRD (8.0 to 4.1) but collapsed the yield (gm60 5.9% to 0.35%, 15% of paths losing over 60
    days).
  - The reason: the gap trigger counts lags both ways and fires 16-23% of the time.
- A downside-only trigger keyed to TRD (2-5%) would fire far less: no held slide reached 5% before its crash. Not
  tested.

**How early can a slide be detected?** (the user's idea, 2026-12-16: RPF 0 while TRD or the imbalance is slightly
open and the storm regime has not kicked in; `results/slide_detect.py`, the same traces)
- The rule: the signal held 6 h, with the storm regime off. Firing is counted from the slide's high to the crash's
  start. "Normal times" means before the year's first TRD of 5%, so a frozen stretch is not counted.

| signal (downside) | frozen slides fired | median lead | >= 7 d ahead | >= 3 d before TRD 5% | hours on, normal times |
|---|---|---|---|---|---|
| TRD 0.5% | 82-86% | 15-17 d | 65-74% | 58-66% | 3-6% |
| TRD 1% | 77-82% | 12-16 d | 58-67% | 50-58% | 2-4% |
| TRD 2% | 68-72% | 10-15 d | 45-54% | 32-37% | 0.7-1.8% |
| gap 2% (scale above price) | 92-94% | 17-21 d | 77-86% | 74-86% | 6-11% |
| gap 3% | 89-92% | 16-19 d | 76-83% | 71-81% | 5-9% |

The ranges run over g38c11, g18c14 and live.
- **The real tape:** TRD 1% would have fired on Nov 13, 19 days before the crash, for both g18c14 and live (on 0.5% of
  the year's hours before that). It never fired for g38c11, which held.
- **The cost is not measured here:** RPF 0 gives LPs no share of new profit while it is on.
  - The detach test of 2026-12-08 was on 16-23% of all hours and collapsed the yield.
  - A downside TRD rule is on 2-4% of normal hours. Once a pool freezes it stays on through the frozen stretch (12-24%
    of all hours in these December-like years), unless it is capped.
- **False alarms can't be measured well:** only 4-6 slides per setting stayed under 10% TRD.

**The TRD trigger: RPF 0 while TRD is open and the storm regime is off** (the user's idea, 2026-12-16; it fails).
- **Implementation:** `pool.trd_detach` = x (patches/twocrypto-trd-detach.patch, harness-yb-trd-detach.patch; 0 is
  off, bit-identical). At each hourly TRD sample the harness flags the pool when TRD >= x and the scale is above the
  oracle. At its next decision the driver then sets RPF 0, unless the regime is hot (storm RPF) or gap-detached. The
  time on is reported as pool_detached_share.
- **Local check** (`results/trd_trigger_check.py`): the 131 December-like held-out F4 slides plus 200 other held-out
  paths. Live runs with its driver on, storm RPF = calm RPF, so it behaves as live until the trigger fires.

| setting | slides frozen | median peak TRD | slides APY | other paths APY | hours on (other) |
|---|---|---|---|---|---|
| g38c11, off | 55% | 32.4% | 5.13% | 4.25% | 0% |
| g38c11, TRD 0.25% | 53% | 31.7% | 4.06% | 3.55% | 10% |
| g38c11, TRD 1% | 54% | 31.8% | 4.24% | 3.72% | 9% |
| g38c11, TRD 2% | 56% | 32.2% | 4.34% | 3.82% | 8% |
| live, off | 72% | 38.0% | 7.65% | 5.62% | 0% |
| live, TRD 0.25% | 69% | 36.1% | 5.70% | 4.16% | 16% |
| live, TRD 1% | 69% | 36.1% | 6.07% | 4.43% | 14% |
| live, TRD 2% | 72% | 38.0% | 6.27% | 4.66% | 12% |

- **Freezing barely changes** (at most 3 points), and the APY falls 0.4-2 points.
- **Why, from a traced slide (F4 path 4037, g38c11):**
  - RPF 0 redirects only new profit. During a slide that profit is tiny next to what catching up costs: the price fell
    69k to 40k while the scale moved 68.8k to 63.3k with the trigger, against 63.7k without.
  - TRD also lags the gap. At a 6% gap TRD was still 0.6%.
  - An earlier gap trigger (detach_gap 1-5%, RPF 0) did no better on that path: peak TRD 46-47% against 49%, and
    pricePerShare 1.6-2.6 points lower.
- **The re-peg budget is a flow, not a stock:** the pool spends it as earned (about 0.01% of vp at any time). So
  redirecting the flow can't fund a 40% catch-up. That would take a stock built before the slide, or money brought in
  during it.

**Hold-and-release: earn a re-peg reserve on peg, spend it only on a trigger** (the user's idea, 2026-12-16;
`results/hold_check.py`, the cluster, the 1000 held-out F4 v14 paths; `results/hold-check/summary.txt`)
- **Driver-only in the real contract:** apply_new_parameters sets adjustment_step_min / adjustment_step_max at once,
  with no ramp. With step_min = step_max the pool cannot move price_scale, so the re-peg budget (vp_boosted -
  lp_xcp_profit) accumulates. The live pool's step_min is 1e-10: it chases every wiggle, which is why its budget stays
  near 0.01%.
- **(a) a static band**, adjustment_step_min = b/5: no re-peg while |oracle / scale - 1| < b, in both directions.
- **(b) hold-and-release**, pool.hold_gap = b (patches/twocrypto-hold.patch + harness-yb-hold.patch): the driver holds
  unless the regime is hot, the scale is >= b above the oracle, or the oracle is >= 10% above the scale (hold_up).

| setting | APY | worst 35% (week) | frozen (peak >= 30%) | December-like frozen | Dec-like median peak | re-pegs a year |
|---|---|---|---|---|---|---|
| g38c11 | 4.42% | 30.5% | 26% | 58% | 33.0% | 11450 |
| g38c11 (a) 0.5-3% | 6.3-6.5% | 37.4-38.1% | 36-38% | 71-73% | 41-42% | 35-188 |
| **g38c11 (b) 0.5%** | **5.94%** | **26.7%** | **19%** | **44%** | **27.4%** | 4287 |
| g38c11 (b) 1% | 6.03% | 28.2% | 21% | 45% | 28.1% | 3893 |
| g38c11 (b) 2% | 6.05% | 32.2% | 26% | 52% | 31.2% | 3536 |
| g38c11 (b) 3% | 6.17% | 34.8% | 30% | 57% | 33.2% | 3378 |
| live | 6.10% | 38.5% | 34% | 69% | 37.8% | 10747 |
| live (a) 0.5-3% | 6.4-7.0% | 39.6-41.8% | 37-41% | 73-76% | 40-44% | 33-3914 |
| **live (b) 0.5%** | **7.18%** | **30.3%** | **24%** | **52%** | **30.8%** | 3986 |
| live (b) 1% | 7.25% | 33.1% | 28% | 58% | 34.0% | 3668 |
| live (b) 2% | 7.16% | 38.5% | 35% | 66% | 37.0% | 3407 |

Live runs with its RPF driver on (storm RPF = calm RPF), which is the same as live until the driver acts.
- **(a) raises the APY** (much less re-pegging) **and worsens every tail:** frozen 26% -> 36-38% for g38c11.
- **(b) at a small gap improves both.** g38c11 at 0.5%: APY +1.5 points, worst 35% 30.5 -> 26.7, December-like frozen
  58% -> 44%. Live at 0.5%: APY +1.1 points, worst 35% 38.5 -> 30.3, December-like frozen 69% -> 52%.
- **The smaller the release gap, the more robust;** the APY gain is about the same at every gap.
- The pool is released about half the time. Re-pegs fall to about a third.
- **Not checked yet:** gaps below 0.5%, the 10% rally limit, Generator A, and the real tapes.

**Hold-and-release, round 2** (`results/hold_round2.py`; `results/hold-round2/summary.txt`)
- Six settings: live with its driver on, g38c11, g18c14, g41c12, g44c9 and g47c2. Each runs without the hold, and with
  release gaps of 0.1, 0.25 and 0.5% x rally limits (hold_up) of 5, 10 and 20%.
- Data: held-out F4, Generator A 2001-2500, and both real 2026 tapes at the fee x0.9 / x1 / x1.1.
- **It helps nearly everywhere at small gaps with a 5% rally limit.**

| setting | F4 APY | gm60 | worst 35% | frozen | Dec-like frozen | Gen A worst 35% | Pyth peak (fee x0.9/1/1.1) | Binance peak |
|---|---|---|---|---|---|---|---|---|
| live | 6.10% | 4.11% | 38.5% | 34% | 69% | 35.0% | 47 / 47 / 47% | 35 / 18 / 36% |
| live, 0.1% / 5% | 6.91% | 4.90% | 29.1% | 21% | 46% | 33.3% | 15 / 12 / 14% | 16 / 16 / 49% |
| g44c9 | 4.22% | 3.03% | 29.3% | 22% | 51% | 26.2% | 6 / 5 / 46% | 7 / 33 / 6% |
| g44c9, 0.1% / 5% | 6.60% | 4.41% | 23.8% | 13% | 31% | 25.1% | 8 / 7 / 7% | 8 / 8 / 8% |
| g47c2 | 4.53% | 3.62% | 30.9% | 26% | 57% | 28.3% | 10 / 10 / 10% | 7 / 7 / 9% |
| g47c2, 0.1% / 5% | 6.35% | 3.66% | 23.9% | 13% | 32% | 24.2% | 8 / 8 / 8% | 7 / 7 / 7% |
| g41c12 | 6.08% | 3.66% | 32.0% | 26% | 56% | 37.0% | 9 / 10 / 18% | 14 / 14 / 12% |
| g41c12, 0.25% / 5% | 9.42% | 7.54% | 29.0% | 21% | 46% | 38.2% | 8 / 8 / 8% | 9 / 12 / 8% |

- **F4:** for every setting the worst 35% falls by 3-10 points, the frozen share roughly halves, and the APY rises
  1.5-3.7 points.
- **Real tapes:** both feeds hold at all three fees far more often. Live goes from 47% on Pyth to 12-15%.
- **Generator A** improves for most picks. For live and g41c12 it gets worse at the 0.5% gap; smaller gaps are safer.
- **The caveat is the rally limit.** At 10-20%, gm60 (the median 60-day return of the LT valued by the LP oracle, which
  the score is built on) collapses for several picks: g47c2 3.62 -> 0.20-1.05%, g18c14 2.97 -> 0.54-1.79%. The mean
  APY still rises. Holding through a large rally makes the 60-day returns swing. At 5% gm60 rises for every setting.
- **The pool is released 53-69% of the time** at a 5% rally limit.

### Searches with hold-and-release free: `minhold-mix-y2026-v14-*` (2026-12-16)

**Setup** (`results/make_hold.py`, `results/night17-2026-12-16.sh`, 13:14-17:03 UTC, about 57 min a run on an idle
cluster):
- The mixed metric, sqrt(worst 35% x best 90%), at the 2% and 2.5% floors.
- 15 settings: the 13 of the global scans, plus hold_gap (0-2%) and hold_up (1-20%).
- Each floor from live and from round 2's best pick there; all starting with the hold at 0.1% / 5%.

**All four converged on the same policy:** hold_gap about 0 (0.00-0.05%) and hold_up 4.1-5.4%.
- In effect the pool does not chase a rally until it is 4-5% above the scale, and follows any decline at once: an
  asymmetric re-peg.
- The fees came out higher: 84-127 bp.
- Search-path objective: 13.4-13.9%, against the mixed scan's best of 16.7% and live's 23.1%.

**At exact fees** (`results/minhold-compare.txt`, .json):

| pick | fee | F4 worst 35% | F4 net | Dec-like frozen | loss | Gen A worst 35% / net | Pyth peak (edge) | Binance peak (edge) |
|---|---|---|---|---|---|---|---|---|
| hold 2%, from live (CMA mean) | 97 bp | 21.9% | 5.37% | 28% | 0.3% | 26.5% / 6.31% | 8.7% (9/9/7) | 8.5% (9/9/9) |
| hold 2%, from g44c9: g37c1 | 84 bp | 21.8% | 4.70% | 25% | 0.3% | 26.6% / 5.79% | 8.7% (8/9/6) | 8.3% (8/8/4) |
| **hold 2.5%, from live: g40c11** | 127 bp | **21.0%** | **6.16%** | **21%** | 0.2% | 28.6% / **8.86%** | 7.0% (9/7/9) | 9.4% (9/9/10) |
| hold 2.5%, from g47c2: g38c10 | 107 bp | 22.3% | 5.17% | 27% | 0.4% | 28.2% / 7.59% | 13.9% (13/14/7) | 7.0% (4/7/11) |
| earlier picks (g38c11, g44c9, g47c2, g41c12, g36c15) | 48-161 bp | 28.4-32.0% | 2.7-4.4% | 48-58% | 0.6-1.1% | 26.2-37.0% / 4.3-7.8% | 4.7-10.1%, edges to 39% | 6.5-33.5%, edges to 45% |
| live | 30 bp | 38.5% | 3.60% | 69% | 1.4% | 35.0% / 6.59% | 47.0% | 18.2% |

- **Every hold pick beats every earlier pick** on the F4 tail, net yield, December-like freezing and losses.
- **On Generator A,** the tails are as good as the best earlier pick's, and losses are a quarter of theirs.
- **On the real tapes,** all four stay under 14% on both feeds at all three fees. The knife-edge is gone.
- **g40c11 is the strongest overall:** F4 net 6.16% against live's 3.60%; Generator A net 8.86%; the best tails.
  - Its storm RPF equals its calm one (0.487 / 0.491), so the storm regime acts only as a release trigger.
  - Its base fee (1.27%) is 1.08x its LevAMM fee (1.17%).

### Note: defining a December-like crash (for a possible metric; not used yet)

**Why:** on F4 v14's fast-crash paths no pick handles the crash well: the median peak TRD is 29-33% (live 38%), and
2-4% of those paths stay below 10%. The real December tape cannot settle it either, because its peak flips between
about 10% and 45% from one fee to the next. A metric for such crashes needs a definition first.

**What set the two real events apart** (Binance 1 h closes, 2018-2026; each year's worst fall against the 90 days
before it):

| year | std, 72 h | MAD, 72 h | x typical 72 h move | x 99th-pct 72 h fall |
|---|---|---|---|---|
| 2018 | 5.0 | 11.8 | 12.5 | 1.7 |
| 2019 | 3.0 | 6.0 | 6.9 | 2.2 |
| **2020** (Mar 13) | **14.6** | **23.0** | **23.0** | **6.0** |
| 2021 | 4.3 | 6.3 | 6.7 | 2.4 |
| 2022 (FTX) | 6.4 | 11.1 | 13.9 | 2.4 |
| 2023 | 4.2 | 7.5 | 9.8 | 2.5 |
| 2024 (Aug 5) | 6.7 | 10.3 | 11.5 | 2.9 |
| 2025 | 4.0 | 5.7 | 6.6 | 2.4 |
| **2026** (Dec 5) | **9.5** | **16.9** | **21.4** | **3.2** |

The yardsticks: std, the hourly standard deviation scaled by sqrt(72); MAD, 1.4826 x the median absolute deviation of
hourly returns, scaled the same way; the typical 72 h move, the median absolute 72-hour log move; the 99th percentile of
72-hour falls.
- **Not depth:** December fell 31% in 72 h, no more than the worst three days of 2018, 2021 or 2022. It came in a quiet
  year (hourly volatility about half of 2018's), and the settings are tuned per year to that year's regime.
- **Persistence:** December was as fast over 72 h as over 24 h (9.5 and 9.3 standard deviations). August 2024 was as
  fast over one day (8.8) but stopped (6.7 over 72 h): a flash crash that reverses gives the pool time.
- **Not sigma as a probability:** hourly returns are fat-tailed (excess kurtosis 8-125 by year, Gaussian 0), so a
  standard deviation only serves as a unit, and a poor one: earlier spikes inflate it. sqrt(time) scaling also assumes
  independent hours, and crashes trend.

**The definition:** a path has a December-like crash if somewhere **its 72-hour fall is at least about 18 times the
median absolute 72-hour move of the preceding 90 days**.
- It assumes no distribution and no sqrt(time) scaling: how many ordinary 3-day moves the price fell in 3 days.
- It is measured against the bulk of the moves, which is what the pool's settings (EMA windows, step caps, fee) are
  tuned to.
- On 2018-2026 it flags exactly March 2020 (23x) and December 2026 (21x); nothing else exceeds 14x (FTX). That is 2
  years in 9, close to the user's estimate of one in six.
- It depends on the price path alone, so every candidate is scored on the same paths.

**A metric on those paths** would measure damage: the median peak TRD, the share of paths peaking above 30%, and perhaps
the days above 10% afterwards. It would serve as a cap or a third factor in the objective. Averaged over hundreds of
synthetic crashes, it does not depend on the fee knife edge the one real tape has.

**Before using it:**
- The threshold rests on two events: keep it round and check that results do not hinge on it (16x against 20x).
- Count how often F4 v14 produces such crashes. The earlier rule (72 h fall of 8+ standard deviations of the whole
  year) flags 28% of its 2026 paths, probably too many.
- Synthetic paths need 90 days before a crash for the scale; crashes earlier in a path need a fallback (the path's own
  typical move, excluding the event).
- How rare such a fall is (extreme value theory) cannot be fitted on nine years with two events; that belongs on the
  generator side.

## Running it

On the cluster head node (blade names resolve there):

```sh
H=blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9,blade-b10
setsid -f nice -n 10 .venv/bin/python scans/opt_cma/optimize.py --run f4-cvar --ids 1-1500 --hosts $H --procs 8 \
    --workers 48 > scans/opt_cma/results/f4-cvar/driver.log 2>&1 < /dev/null
V=".venv/bin/python scans/opt_cma/validate.py --run f4-cvar --top 8 --top-loss 6 --sep 0.08 --within 0.01 --hosts $H"
$V --ids 0,2501-4000                 # held-out F4 seeds + the real tape: the choice
$V --source gena --ids all           # Generator A, with its 22 real windows
$V --top 0 --ids 2501-4000 --tag vs-ema --extra f4-ema/g33c8,f4-cvar/g25c1,f4-cvar/g24c5   # points side by side
# the real tape (id 0) with the real Pyth feed (data/extended/btcusd-feed-*.npz; on the cluster too since 2026-12-08):
SCAN_ORACLE=pyth uv run python scans/opt_cma/validate.py --run f4-cvar --top 8 --top-loss 6 --sep 0.08 --within 0.01 \
    --ids 0 --tag real --local --draws 0
S=".venv/bin/python scans/opt_cma/slices.py --run f4-cvar --at g25c1 --ids 4001-5000 --tag fresh --hosts $H"
$S --pair rpf,fee; $S --pair donation,fee; $S --pair fast_hl,fee; $S --pair slow_ratio,fee
$S --pair fast_hl,slow_ratio --n 7; $S --pair rpf,donation --n 7
# 64 x 64 RPF x donation, the fee solved per cell (15-190 bp); about 45 min per path at 12 paths per blade
setsid -f nice -n 10 .venv/bin/python scans/opt_cma/heatmap.py --run f4-cvar --at g25c1 --ids 4001-5000 --hosts $H \
    --procs 12 --workers 120 > scans/opt_cma/results/f4-cvar/heatmap.log 2>&1 < /dev/null
# f4-gm60-8d: median gm60 less the peg expense, 8 dims, started from the band; then the slice through its best
setsid -f nice -n 10 .venv/bin/python scans/opt_cma/optimize.py --run f4-gm60-8d --objective gm60_adj \
    --dims rpf,donation,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,fallback_fee --bounds step_cap=0.0005:0.006 \
    --start rpf=0.60,donation=0.0005,fast_hl=636,slow_ratio=17.85 --sigma0 0.2 --popsize 12 --generations 120 \
    --ids 1-1500 --hosts $H --procs 12 --workers 120 > scans/opt_cma/results/f4-gm60-8d/driver.log 2>&1 < /dev/null
setsid -f nice -n 10 .venv/bin/python scans/opt_cma/heatmap.py --run f4-gm60-8d --at best --ids 4001-5000 --hosts $H \
    --procs 12 --workers 120 > scans/opt_cma/results/f4-gm60-8d/heatmap.log 2>&1 < /dev/null
# the same slice on Generator A (about 2.5 h), then its worst-week row
setsid -f nice -n 10 .venv/bin/python scans/opt_cma/heatmap.py --run f4-gm60-8d --at best --source gena --tag gena \
    --hosts $H --procs 12 --workers 120 > scans/opt_cma/results/f4-gm60-8d/heatmap-gena.log 2>&1 < /dev/null
.venv/bin/python scans/opt_cma/worstweek.py --run f4-gm60-8d --cut gena
# the same slice on the real tape alone (one path, one blade, about 5 min each): the tape as its own feed, and the
# real Pyth feed
R=".venv/bin/python scans/opt_cma/heatmap.py --run f4-gm60-8d --at best --ids 0 --hosts blade-a5 --procs 1 --workers 112"
$R --tag real; SCAN_ORACLE=pyth $R --tag real-pyth
# on this machine: the sets side by side at fixed fees, and a heatmap on F4's colour scales
uv run python scans/opt_cma/heatmap.py --run f4-gm60-8d --compare ,gena,real,real-pyth
uv run python scans/opt_cma/heatmap.py --run f4-gm60-8d --tag real --plot --abs --scale-like ''
# two years, 32 x 32: F4 over 2025-01-01 .. 2026-12-05, Generator A's full record over 2025-01-01 .. 2026-10-31 (about
# 3 h together on 14 blades), and the real tape over the F4 window (24 workers each: 112 on loaded blades timed out)
HM=".venv/bin/python scans/opt_cma/heatmap.py --run f4-gm60-8d --at best --n 32 --hosts $H --procs 6 --workers 60"
SCAN_WINDOW=2025-26 $HM --ids 4001-4500 --tag 2y; $HM --source gena2y --ids 1-500 --tag gena2y
R2=".venv/bin/python scans/opt_cma/heatmap.py --run f4-gm60-8d --at best --n 32 --ids 0 --procs 1 --workers 24"
SCAN_WINDOW=2025-26 $R2 --hosts blade-a5 --tag real2y; SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth $R2 --hosts blade-b5 --tag real2y-pyth
uv run python scans/opt_cma/heatmap.py --run f4-gm60-8d --compare 2y,gena2y,real2y,real2y-pyth --compare-name 2y
# f4-drv-soft, f4-drv-volfee: results/<run>/launch.sh; their validation (driver.py --set compare / volfee on F4
# held-out, the four real tapes, Generator A and F4 2025-26; then the stress set): results/f4-drv-soft/compare-chain.sh,
# results/f4-drv-volfee/validate-chain.sh. The stress set alone, 116 one-path windows (about 10-20 min on 14 blades):
.venv/bin/python scans/opt_cma/stress.py --run f4-drv-volfee --set volfee --hosts $H
# F4 with deleveraging cascades: the default (SCAN_F4=cascade, passed on to the blades; SCAN_F4=chop for the earlier
# F4), e.g. results/f4-cascade/check-chain.sh; f4c-drv, f4c-drv97: results/<run>/launch.sh, then validate-chain.sh.
# Where each path's cascades fall (on this machine, about a minute):
SCAN_WINDOW=2026 uv run python scans/opt_cma/cascade_tags.py --ids 4001-5000
# by calendar year (F4 from 1 January, the real tape cropped, --source genay): SCAN_WINDOW=y2026 and
# SCAN_KLINES=$HOME/data/gena-native-ext on every command (Generator A's extended source is cluster-only)
# mintail-y2026-g1: results/mintail-y2026-g1/launch.sh, then validate-chain.sh (finalists.py on fresh seeds, then
# driver.py --set compare --at the pick on F4 held-out, the real tape with both feeds and Generator A 2026)
# mintail-y2026-fg75, mintail-y2026-fg75-f15: the same, launch.sh then validate-chain.sh; fg75's real-now.sh ran the
# search's best points on the real tape; f15's fallback-chain.sh: its pick at other fallback fees (--set fallback,
# about 3 min on 14 blades); f15's sweep-chain.sh: the LevAMM fee and the relax time (--set sweep --param P --values V)
# mintail-y2026-fg75-f20, -f20w, -f25w: launch.sh then validate-chain.sh (f20w and f25w also run static and the
# real-tape traces; f20's static-chain.sh); results/night-2026-12-12.sh ran f20w then f25w
# minbody-y2026-f20w, -f25w (the best 80%, --mask-stat body --tail-cap-q 75): the same, run by
# results/night2-2026-12-12.sh after the first night
# minbody-y2026-b85-f20w, -f25w (the best 85%, --mask-q 85): the same, run by results/night3-2026-12-12.sh;
# minbody-y2026-b85-sq-f20w, -f25w (the same on F4's sixth version, SCAN_F4=squeeze): results/night4-2026-12-12.sh
# minbody-y2026-b85-v8-f20w, -f25w (on F4's eighth version, SCAN_F4=v8): results/night5-2026-12-12.sh, which waits for
# night4 and then installs code staged in ~/generator_for_yb_simulations/staged-night5
# minbody-y2026-b85-v8-f4only-f20w, -f25w (F4 v8 alone, no --source2): results/night6-2026-12-12.sh after night5
# minbody-y2026-b85-v14-f4only-f20w (F4 v14 alone): results/night7-2026-12-13.sh (its -f25w stopped);
# minbody-y2026-b90-v14-f4only-f20w, -f25w (the best 90%): results/night8-2026-12-13.sh
# mingeo-map-y2026-v14 (the global map: --design sobol --design-n 2048, no search), then
# uv run python scans/opt_cma/map_basins.py --run mingeo-map-y2026-v14 --floors 0.02,0.025 --plot (basins, start
# points), results/make_stage2.py (the mingeo-ms-* runs, --start-u) and results/night10-2026-12-14.sh
# the best-90% map rescored from it (no simulation): map_basins.py --run minbody-map-y2026-v14-b90 --derive-from
# mingeo-map-y2026-v14 --mask-stat body --mask-q 90 --plot; its runs: results/make_stage2.py (see its docstring)
# and results/night11-2026-12-14.sh
# the worst-35% scan: map_basins.py --run mintail35-map-y2026-v14 --derive-from mingeo-map-y2026-v14 --mask-stat
# cvar --mask-q 65 --plot; results/make_stage2.py (its docstring) and results/night12-2026-12-14.sh
# the best-85% scan: results/night13-2026-12-15.sh (see make_stage2.py); every pick of the four scans side by
# side, with the chart: bash scans/opt_cma/results/all-picks-y2026-v14.sh
# the sqrt(worst 35% x best 90%) scan (--mask-stat geocvar --mask-q 65): results/night14-2026-12-15.sh
# picks side by side at their exact fees, from the runs' validate-chain outputs (no simulation; caches the
# December-like split of the held-out F4 paths in results/december-like/):
SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/compare_picks.py \
    --runs mingeo-ms-y2026-v14-f20w-s1,minbody-y2026-b90-v14-f4only-f25w --labels "s1,b90 2.5%"
# the picks on F4's sixth version against the fifth, on the same held-out seeds (about 2 min on 14 blades):
bash scans/opt_cma/results/f4-squeeze/check-chain.sh
# the search's progress and the worst-week percentiles (needs the gitignored driver-compare{,-gena}-paths.npz); --vs
# adds the best so far of two runs side by side
uv run python scans/opt_cma/mintail_plots.py --run mintail-y2026-fg75-f15 --vs mintail-y2026-fg75
# pricePerShare and redemption on the real tape, a run's point (--at best, chosen or g67c8) against live (one blade, a
# few minutes)
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext [SCAN_ORACLE=pyth] .venv/bin/python scans/opt_cma/pps_trace.py \
    --run mintail-y2026-fg75-f15 --at chosen --source real
# time in discount and total loss: see the docstrings of trd_time.py and loss_probe.py
```

Run `f4-ema` was the same with `--mask-stat pct`, 500 paths (`--ids 1-500`), 24 workers, and validation without
`--top-loss` on seeds 501–1500.

- **Options:**
  - `--source gena --ids all` optimises on Generator A instead.
  - `--mask-stat` (`cvar`, the default since `f4-cvar`; `pct`; `body`; `geobody`), `--mask-q`, `--mask-rel` and
    `--mask-abs` set the mask.
  - `--bounds rpf=0.2:0.9` overrides bounds for a run (kept in its config). The policy refuses a fast half-life
    below 600 s.
  - `--local` evaluates on this machine.
  - `--design sobol --design-n N` maps the space instead of searching: N Sobol points over the whole box,
    `--popsize` at a time. `--start-u` starts a search at given [0, 1] coordinates (a map point).
  - `--cache-inputs f4,genay` keeps each path's built inputs (about 0.7 GB per 2026 path) in RAM-backed /tmp on each
    blade for the whole run, instead of rebuilding them every generation; they are removed at the end, and anything
    left idle for 12 h is swept. Both sources of a generation go out in one dispatch, and results are read as they
    land.
- **Slices and checks** recompute live, and the cap, on their own paths. `--at` takes `best`, a history candidate
  (`g33c8`: generation 33, candidate 8) or coordinates.
- **The choice in `validate.py`:** `--top-loss` and `--within` add plateau points with few losing windows. `--extra`
  adds points from any run with the same dimensions. `--draws` sets the bootstrap.
- **Resuming:** a restarted run resumes from `cma.pkl`, and redoes only the generation that was interrupted.
- **Looking at results interactively** (on this machine, from `yb-btc-sim/`):
  - `uv run python scans/opt_cma/heatmap.py --run f4-cvar --show` opens the heatmap in a window. The status bar shows
    every metric of the cell under the cursor, and a click on a cell opens its fee sweep: the APR, the mask against
    the cap, and losing windows, gm60 and market median at each fee.
  - `--abs` (with `--show` or `--plot`) shows the metrics themselves instead of their differences from live; `--plot
    --abs` writes `heatmap-<pair>-abs.png`. A new heatmap run writes both.
  - The heatmaps put the pair's first dimension up and its second across (RPF up, donation across);
    `--first-on-x` swaps them back.
  - `uv run python scans/opt_cma/slices.py --run f4-cvar --pair rpf,fee --tag fresh --show` does the same for a slice,
    without the click.
  - The toolbar zooms and pans. Any PNG also opens in `feh`.
- **Throughput:** fxopt sends each evaluator one batch at a time and waits for all of it. `evaluate.py` now sends 16
  cells per evaluator. The runs above used 8, which left half of them idle. Check the per-blade CPU after launching.
  The blades have 64 cores with two threads each. With 112 busy threads per blade a path took as long as with 40,
  so the gain came from running 12 paths per blade instead of 8 (about 225 paths an hour on 14 blades).

`results/<run>/`:
- `config.json`;
- `history.jsonl`: every candidate with its parameters, value, solved fee, mask statistic, and at the nearest sweep
  fee its plain APY, gm60, losing windows (`f4-cvar` on) and market-marked APR;
- `gen-XXXX.npz`: per path, adjusted APR and weekly TRD for every candidate × fee, and `gen-XXXX.json`, the
  generation's candidates. Both are gitignored: the npz are 26–226 MB a run, and `history.jsonl` holds the candidates;
- `best.json` and `cma.pkl` (the optimizer's state, for resuming);
- `validate-*.txt` (`.npz`: per path, point and fee) and `slice-*.png` (`.npz`).
- `heatmap-*.png`: the gain and its fee; at that fee losing windows and gm60, the market median and 10th percentile,
  and the worst-10% and median worst-week TRD. With an objective other than adjusted APR, also adjusted APR and the
  peg expense. `-abs.png` shows the metrics themselves, `-chain.png` goes from median yb_apy to the objectives,
  `-peg.png` shows the peg expense, plain APR and their ratio.
- `heatmap-*.npz`: per cell and sweep fee, and each cell's solved values. Mean yb_apy is kept from the Generator A
  slice on; older files have only the median. The per-path arrays,
  `heatmap-*-paths.npz` (0.3 GB), stay on the cluster and are gitignored.
