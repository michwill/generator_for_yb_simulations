# Walk-forward 2020-2026: notes on the half-years

The chain: half-yearly decisions (1 January, 1 July), each fit on F4 v17 continuations from its vote over the next 9
months (`WF_FIT_DAYS=273`, the first decision too: `WF_FIRST=cont`). The holder objective R = net yield - mean TRD -
0.1 x worst week - 0.03 x (exp(L / 0.2) - 1), L the lowest daily lag of the scale behind the price over the window's
last 90 days (linear beyond 0.3), averaged over the worst 35% of paths. The net yield is a hard floor (1.25% in the
search, 1% at the pick); the tail cap is soft. The pick is the highest net yield within 1 point of the best R among the
finalists (the search's best and its stability-gain frontier). The previous pick stays unless a finalist beats it by
more than 1 point. The real tape carries the pool across decisions; live runs the same chain with its own settings.
Results on the cluster: `results/wf-fit-<decision>/`, `results/walkforward/`.

## H1 2022: the 81.7% APY is mostly crash-week tracking gain (2026-12-20)

Real H1 2022, the chain's pick g100c13 (A 53,231, fee 190 bp, rally limit 20%): APY 81.7% annualised, i.e. +33.6% in
pricePerShare (BTC terms) over the half-year, with a 5.2% worst week and the pool 4.5% behind the price on 1 July.

The weekly trace (`walkforward/wf_trace.py 2022-01 ...`; pricePerShare and redemption value in BTC, relative to 1 January):

| week (2022) | price | scale | pricePerShare | redemption |
|---|---|---|---|---|
| Jan 1 | 46,221 | 33,321 | 1.000 | 1.000 |
| Apr 30 | 38,596 | 38,825 | 1.012 | 1.181 |
| May 7 -> 14 (Luna) | 36,010 -> 29,287 | 36,019 -> 28,312 | 1.041 -> 1.145 | 1.204 -> 1.281 |
| Jun 11 -> 18 (3AC) | 29,092 -> 20,471 | 28,312 -> 20,633 | 1.175 -> 1.294 | 1.322 -> 1.417 |
| Jun 25 | 21,235 | 18,716 | 1.336 | 1.407 |

- January: the price fell onto the scale (the 28% gap left by H2 2021 closed in three weeks); January to early May
  flat.
- Nearly all of the half-year's gain came in the two crash weeks (about +10% in BTC terms each), when BTC fell 20-30%
  in days and the scale was re-pegged down with it.
- It is withdrawable: a holder in from 1 January to 30 June redeemed about 41% more BTC.
- Where it comes from (inferred from the trace): during a crash the leveraged position holds less than 1x BTC exposure
  for a few days (leverage is rebuilt more slowly than the price falls), which in BTC terms is a gain. In a fast rally
  the same lag costs (part of why H2 2021 earned only 12.7%). So it is real P&L on this path, but market-path tracking
  rather than carry; over a cycle with both crashes and rallies much of it should net out. Live, stuck far below the
  price and mostly crvUSD, shows the extreme: its redemption value in BTC rose 79% in the same half-year.

## Earlier half-years (the same chain)

| half-year | APY | worst week | TRD at the end | scale vs price at the switch | live: APY / worst week / end TRD |
|---|---|---|---|---|---|
| H1 2020 | 18.0% | 6.4% | 0.0% | on the price | 19.4% / 15.1% / 2.3% |
| H2 2020 | -0.1% | 0.0% | -0.3% | on the price | 1.8% / 46.6% / 49.5% |
| H1 2021 | 33.9% | 0.0% | -4.7% | on the price | -0.1% / 69.7% / 53.0% |
| H2 2021 | 12.7% | 25.0% | 7.0% | 28% behind | -1.0% / 69.5% / 60.5% |
| H1 2022 | 81.7% | 5.2% | -0.1% | 4.5% behind | -0.7% / 60.1% / 25.9% |
| H2 2022 | 41.9% | 0.0% | 0.0% | on the price | 0.5% / 34.4% / 14.5% |

- H2 2021: F4 v17 forecast about 55% APY from the June 2021 vote; the band took the highest-yield finalist, with a 20%
  rally limit, which trailed the real Oct-Nov run (28% behind on 1 January at only 7% TRD).
- H2 2022: the pick g73c12 (A 175,000; fee 190 bp and a 6% donation, both at the range tops; RPF 0.14 / storm 0.44;
  fast EMAs and re-peg steps) rode the FTX crash on the price. A bear half-year like H1 2022: part of its 41.9% is
  likely crash-week tracking gain (to be traced). Compounded 2020-2022 in BTC terms at fundamental value: chain about
  +114% (2020 +8.6%, 2021 +22.9%, 2022 +60.6%), live about +9% (detached since late 2020).
- H1 2021 was first run on stale cached inputs (a killed run's cache under the same run name; fixed in 92c1f26) and
  re-run; the numbers above are the re-run's.
