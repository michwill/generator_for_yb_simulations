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
| H1 2023 | -1.7% | 19.2% | 19.2% | 29% behind | -0.2% / 41.5% / 41.4% |

- H2 2021: F4 v17 forecast about 55% APY from the June 2021 vote; the band took the highest-yield finalist, with a 20%
  rally limit, which trailed the real Oct-Nov run (28% behind on 1 January at only 7% TRD).
- H2 2022: the pick g73c12 (A 175,000; fee 190 bp and a 6% donation, both at the range tops; RPF 0.14 / storm 0.44;
  fast EMAs and re-peg steps) rode the FTX crash on the price. A bear half-year like H1 2022: part of its 41.9% is
  likely crash-week tracking gain (to be traced). Compounded 2020-2022 in BTC terms at fundamental value: chain about
  +114% (2020 +8.6%, 2021 +22.9%, 2022 +60.6%), live about +9% (detached since late 2020).
- H1 2021 was first run on stale cached inputs (a killed run's cache under the same run name; fixed in 92c1f26) and
  re-run; the numbers above are the re-run's.

## H2 2022 / H1 2023: A ramps as a re-peg budget pump, and the bill (2026-12-20)

- H2 2022: the pick raised A 3.3x (53k -> 175k over 7 days). On a pool slightly off peg that raised the virtual price,
  and half of it became re-peg headroom: the budget (vp_boosted / lp_xcp_profit - 1) went from 0.9% to 9.9% in the
  first week and ended the year at 12.6%. The same settings from a fresh pool made about 11% annualised (pricePerShare
  +5.7%) against the carried pool's 41.9% (+19.8%); the rest came from the inherited state (also under-1x exposure in
  the Aug-Sep slide).
- H1 2023, from that state: on F4's paths ordinary settings (the incumbent, live, any A below ~250k) re-peg 5,000-17,000
  times in nine months and lose 10-25% a year of fundamental value; the search escaped by raising A again (343k).
  Real H1 2023 (trace: `wf_trace.py` with WF_TRACE_INCUMBENT=1): the pick spent the 12.5% budget in ten weeks chasing
  the January rally (~1,000 re-pegs, pricePerShare -5%), froze from mid-March (budget 0.1%; the scale stuck at 21,551
  while BTC went to 30,000), ending 29% behind with withdrawable value -20%. The incumbent (6% donation) kept the budget
  near 11%, re-pegged 3,771 times, stayed on the price and lost 12% of pricePerShare and 7% of withdrawable BTC.
- The user's point: a big budget earns, then spending it can mean months of nothing (or losses). A remedy for a later
  run: limit A's move per decision (e.g. 2x instead of 10x) so A cannot act as a budget pump.

## The LevAMM ran out of crvUSD in H2 2020: the chain from 2021 on is an artefact (2026-12-20)

- The harness pays every re-lever up (more debt) and the debt interest out of the LevAMM's spare crvUSD
  (`yb_2l.hpp`: `stable_balance`, a fresh pool's = its debt) and refills it only by deleveraging. The chain lent all of it
  re-levering through the H2 2020 rally (debt $48M -> $139.3M, spare $91M -> $1,348) and from then on the debt stayed at
  $139.3M: no re-lever after any rise, leverage 1.61-1.99 at the switches, holders near 0.8x BTC, losing in every rally
  and gaining in every fall. H1 2022's 81.7% "crash-tracking gain" is mostly this; H1 2023's frozen pick too.
- In H1 2023 the settings that followed F4's rally lost about a third of the rally's log move a year (-22% APY,
  re-leverage trades 0 on the traced paths, the loss spread over the up days). Lowering the LevAMM fee changed nothing.
- With the spare crvUSD topped up to 2x the debt at the start (same 32 paths, same states): the incumbent +7.5% APY (from
  -22.1%; re-leverage trades 4,266 per path, the slope on BTC's move ~0), R +2.8% (from -28.7%); the freezing pick R
  -22.0%. The walk-forward now tops up every carried state (WF_CASH_TOPUP=2, wf_paths.carry "cash_topup"), as
  governance keeps the allocation ahead of the debt. Fresh pools (the first decision, every scan) start with spare =
  debt, which a rally above ~2x inside one run would also exhaust.

- Other work: fresh pools start with spare crvUSD at 3x the debt (the live config), which runs dry near 4x the starting
  price. Highest price over the start, 200 F4 v17 paths per set: 2026 (v14 and v17) and y2025 / y2026 never above 3.42x
  (none above 4x); y2024 max 3.57x, y2021 3.49x (none above 4x); y2020 15% above 4x (the old H1 2020 fit). The real-tape
  replays (from Nov 2024 / Mar 2025) never pass 1.5x. Unlimited from now on (evaluate.YB_CASH, WF_CASH_TOPUP = 1000x the
  debt); the chain reruns from 2020 (started 17:00 UTC; old results in results/old-wf-v17-nocash-20261220).

## The rerun with unlimited crvUSD and the zero-value rule, 2020 to 2024 (stopped 2026-12-21)

Same objective as before (R = net - mean TRD - 0.1 worst week - the lag term, worst 35% of paths; net floor 1.25%;
band 1 point; incumbent margin 1 point; F4 v17, 9-month fits). Real half-years (pick / live):

| half-year | pick | APY | worst week | mean TRD | TRD at end | scale / price at end | leverage | live: worst week / TRD at end |
|---|---|---|---|---|---|---|---|---|
| H1 2020 | g47c12 | +15.5% | 4.4% | | 0% | 0.99 | 2.01 | 15% / 2% |
| H2 2020 | g34c14 (A 9.2k, slow steps) | -0.4% | 1.3% | | 2.3% | 0.82 | 1.90 | 47% / 50% |
| H1 2021 | g170c5 (A 19.8k, rally 1%) | +6.3% | 9.1% | 0.8% | 0% | 1.01 | 2.02 | 70% / 53% |
| H2 2021 | g79c2 (A 20.8k, rally 13.7%) | +5.7% | 16.7% | 7.0% | 1.7% | 0.86 | 1.89 | 70% / 61% |
| H1 2022 | g53c13 (A 40k, rally 19.7%) | +39.5% | 5.1% | 1.5% | 0% | 0.99 | 1.98 | 60% / 26% |
| H2 2022 | g131c14 (A 41.5k, rally 1%) | -0.2% | 0.1% | 0.0% | 0% | 1.01 | 2.03 | 34% / 15% |
| H1 2023 | g88c15 (A 26.8k, rally 1%) | +2.6% | 1.5% | 0.1% | 1.4% | 0.89 | 1.95 | 42% / 41% |
| H2 2023 | g83c8 (frontier net >= 2%) | -0.1% | 6.4% | 1.3% | 4.5% | 0.80 | 1.90 | 54% / 53% |
| H1 2024 | H2 2023's kept | -0.6% | 23.2% | 15.0% | 15.7% | 0.62 | 1.81 | 67% / 64% |
| H2 2024 | g49c13 (frontier net >= 2%) | +0.8% | 35.1% | 19.3% | 30.7% | 0.45 | 1.73 | 75% / 73% |

- 2020-2022 went well: attached through every crash, leverage near 2x, H1 2022's +39.5% is pool fee income (the
  scale follows declines at once and sells the bounces at 128 bp; Luna and 3AC weeks paid most).
- From 2023 the pool fell behind each half-year and never caught up (H1 2025's search: R -81%, 78% of paths detached).
  H1 2023 trace: on the price until mid-June; the reserve empty from late March; re-pegs then run only as fast as fees
  and the 0.7% donation fund them and stall in a fast move (+15% in the ETF-filing week): 12% behind on 1 July. Every
  later search, held to the 1.25% net floor, would not pay for catching up.
- User: the objective is bad; chain stopped during the H1 2025 search (08:39 UTC). An external simulation with live
  settings from 2023 and "gm60 less expenses" as the objective had multi-month detachments but ended attached.

## The LevAMM's zero-value point (2026-12-20)

- The first rerun with unlimited crvUSD reported mean net yields of +586% .. +3,044% in the H1 2020 search: single
  paths with APY up to 1,440,000% (one 2020 F4 path falls 90%, to $1,002, with the pool's scale left ~3x above it).
  User: the position goes through the LevAMM quadratic's zero-value point, where x0 switches root; a real effect, but
  it must be avoided. The 3x crvUSD limit had capped the blow-up (debt stopped at 4x the start), unlimited lets it run.
- New metric yb_debt_ratio_max (patches/harness-yb-debt-ratio.patch; every other metric bit-identical): blow-ups peak
  at 0.545-0.561 of debt / collateral value, healthy runs up to 0.5615, so it does not separate them. The maximum TRD
  does: all 16 blow-ups of 8,000 runs (2,000 paths x 4 settings) had TRD max 154-429%, i.e. market-marked equity below
  zero; every other run with APY above 50% had at most 133%.
- Rule (optimize.wipe, applied as per-path results load): a path whose market-marked equity reaches zero (TRD max >=
  100%) is a total loss for the holder (APY -100%, every TRD term 100%). On the 2,000 paths, 8-71 paths per setting
  touch it; mean nets fall back to +2.1% .. +13.1% and R drops by 2 to 18 points for the settings that touch it most.
- Widened the same day: the relaunched search met a blow-up at TRD max 96.5% (APY 614,900%, debt ratio 0.5622). A
  path is now a total loss if TRD max >= 100%, or the debt ratio max >= 0.56 (within 0.4% of 9/16), or APY >= 1000%.

## The chain stopped after H1 2024; the reserve is not what froze H1 2023 (2026-12-20)

- After H1 2023 the scale stayed at 21,551: 0.71 of the price on 1 July 2023, 0.51 on 1 January 2024, 0.34 on 1 July
  2024 (end TRD 55%); H2 2023 and H1 2024 kept the frozen setting (real APY +2.2% and +1.9%). Stopped during the H2 2024
  search (15:24 UTC).
- The holders' reserve (1 - lp_xcp_profit / virtual_price) at the real switches: under 0.1% to the end of 2021, 0.9% on
  1 July 2022, 10.1% on 1 January 2023 (fee income H2 2022 held as headroom: vp +12.9%, lp_xcp_profit +2.4%), 0.4% on
  1 July 2023. The A ramps themselves add little: over their first 14 days the H2 2022 ramp (53k -> 175k) added ~1.2% of
  vp against the same settings without it, the H1 2022 and H1 2023 ramps under 0.6%.
- A net floor crediting the reserve a window inherits and spends (optimize.floor_apy, --floor-reserve, WF_FLOOR_RESERVE;
  off by default), tested on 32 of the old chain's H1 2023 paths:

  | setting | mean APY | reserve start -> end | floor APY |
  |---|---|---|---|
  | old pick (A 343k, froze) | -2.8% | 10.1% -> 0.3% | +28.3% |
  | incumbent (A 175k, donation 6%) | -22.1% | 10.1% -> 13.2% | -22.0% |
  | incumbent without donation | -20.5% | 10.1% -> 12.6% | -20.2% |
  | live (A 50k) | -23.7% | 10.1% -> 9.2% | -21.4% |

  The settings that follow F4's 2023 rally do not spend the reserve; it grows. They lose 20-22% a year of fundamental
  value on the holder side while the pool itself gains (the mirror of H1 2022's crash gain, most likely: re-leveraging
  lags a rally). The frozen pick is the one that spends the reserve. The floor on fundamental APY passes a setting that
  freezes (its loss shows only as TRD) and fails every one that follows a rally, so in a rally forecast it forces
  freezing; R (with the TRD terms) ranked the incumbent best (-29.6% vs -37.8%), and in real H1 2023 the incumbent kept
  more withdrawable value (-7% vs -20%).

## Oracle sensitivity, 2020-2022 (2026-12-20)

The chain runs the real tape with the raw Binance per-second series as its oracle (Pyth exists only from 2025). The
chain's own picks, chained from a fresh pool on 1 January 2020 (each half-year from the previous one's end state),
rerun under four feeds: raw Binance (as the chain), the BTC Pyth lag filter (`synth/windows.py` `pyth_filter`: 84% of
the current second, 11% of the previous), and that filter shifted by +2 and -2 bp (a stand-in for the unknown
USD/USDT basis of those years). Script: `walkforward/oracle_sensitivity.py`. APY / worst week / TRD at the end / scale
over price at the end:

| half-year | raw Binance | Pyth lag filter | lag filter +2 bp | lag filter -2 bp |
|---|---|---|---|---|
| H1 2020 | 18.0% / 6.4% / 0.0% / 1.00 | 16.6% / 8.4% / 0.0% / 1.00 | 17.7% / 7.7% / 0.0% / 1.00 | 16.7% / 7.7% / 0.0% / 1.00 |
| H2 2020 | -0.1% / 0.0% / -0.3% / 1.00 | 0.1% / 0.0% / -0.3% / 1.00 | 0.3% / 0.0% / -0.3% / 0.99 | -0.1% / 0.0% / -0.4% / 1.00 |
| H1 2021 | 33.9% / 0.0% / -4.7% / 1.01 | 34.7% / 1.0% / -4.5% / 1.00 | 38.1% / 2.8% / -4.0% / 0.98 | 16.9% / 0.0% / -9.9% / **1.22** |
| H2 2021 | 12.7% / 25.0% / 7.0% / 0.72 | 12.0% / 24.8% / 6.7% / 0.72 | 10.5% / 24.6% / 6.4% / 0.72 | 8.9% / 8.5% / -9.9% / 1.00 |
| H1 2022 | 81.7% / 5.2% / -0.1% / 0.95 | 81.9% / 4.9% / 0.0% / 0.96 | 84.0% / 4.6% / -0.2% / 0.96 | 129.1% / 1.4% / -0.3% / 0.96 |
| H2 2022 | 41.9% / 0.0% / 0.0% / 1.00 | 56.0% / 0.0% / 0.0% / 1.00 | 53.1% / 0.0% / -0.1% / 1.00 | 48.1% / 0.0% / -0.1% / 1.00 |
| compounded 2020-2022 | +114% | +124% | +125% | +124% |

- The Pyth-like feed changes single half-years by a few points of APY, mostly upward: the raw Binance oracle is if
  anything slightly pessimistic. Raw, lag and +2 bp follow the same path (the same 28% lag after H2 2021).
- -2 bp is a knife edge in H1 2021: the scale ends 22% above the price after the May crash, so H2 2021 starts from
  another state and does not trail the Oct-Nov run (worst week 8.5% instead of 25%). The three-year total barely moves.
- The picks were made under raw Binance and not re-optimised per feed.

## Arbitrage calibrated on chain; Phil's simulator reproduced (2026-12-21)

The chain detached for good from 2023 on, and Phil's engine (github phil-svg/yb-sim) kept today's setup attached over
the same four years. The difference is the arbitrageur's entry threshold: the base config made him wait for 1.5 bp of
edge after the pool's fee (`entry_edge_bps`). On chain, the calm-time bots keep about nothing (Nov 21 - Dec 21 2026,
median edge kept against the report: cbBTC 0.00 bp, WBTC 0.00, WETH 0.01, tBTC 3.1 bp; against Binance with the feed
basis removed, cbBTC 0.08 bp). From the real cbBTC state of block 26,465,258 to Dec 5, entry 0 with the newest report
and $1.20 of gas a trade gives 107 trades a day of $36k, as the bots do (98 a day, $32k); the sim pool still earns
about 13% less per dollar traded (fee/volume 0.329% against 0.379%).

`sim/cbbtc-live-pyth.toml` is now entry_edge_bps 0, arb_report_offset 0, gas_coin0 1.2, and `space.py` gains
`capture` (policy_params.1, 0 to 0.99, live 0.875), added to the walk-forward's searched set.

Fresh pools, live settings, the new arbitrage, unlimited crvUSD, real tape to Dec 5 2026 (position growth / share of
the time within 2% of the price): from Jan 2020 1.109 / 1%, Jan 2021 1.623 / 59%, Jan 2022 1.310 / 58%,
Dec 18 2022 1.192 / 71%, Jan 2023 1.006 / 1%, Feb 2023 1.212 / 75%, Jan 2024 1.188 / 78%, Jan 2025 1.117 / 50%. The
system is bistable: it stays attached when it starts attached into enough volume, and a start just before a rally
(Jan 2020, Jan 2023) falls off for good.

Our 1.19 from Dec 18 2022 against Phil's 1.394 is a difference in what is measured:

- On his minute tape with his settings, our harness reproduces his pool: $25.0B volume and $97.5M fees (his $25.0B,
  $97.6M), the same pool value growth.
- His "pricePerShare" is the LT contract's per-share price for an unstaked holder, with 61.1% of the supply staked (as
  on chain). Staked tokens give up their yield (part of them is burned) and the DAO takes
  f_a = 1 - 0.9 * sqrt(1 - staked) ~ 44% of the gain, so an unstaked share grows about 1.44 times the position in log
  terms. Our yb_growth_par / yb_apy measure the whole position (nobody staked, no admin fee): 1.1654 at Dec 2025
  becomes 1.247 per unstaked share, against his 1.2426.
- The rest is the end date (ours stops at the Dec 5 crash low, his runs to Dec 17) and our smoother per-second tape
  (1.194 on ours against 1.232 on his).
- crvUSD limited to 3x scores higher (1.34 on his tape) only through an artefact: once the crvUSD runs out, leverage
  drifts down to 1.5, and the late-2026 crash then counts as a gain in BTC.

The position measure stays the optimisation basis: the staked share is outside the pool's settings, and it scales
every setting alike.

## The chain with on-chain arbitrage and the capture searched, 2020 to 2023 (stopped 2026-12-21)

Entry 0, newest report, $1.20 gas; capture searched (H1 2020 0 .. 0.99, then capped at 0.9); otherwise the holder
objective R as before. Launched 12:24 UTC, restarted from H2 2020 at 13:06 with the cap, stopped 19:24 UTC in the H1
2024 search. Real tape, APY at fundamental value annualised over each half-year:

| half-year | capture | fee | pick APY | worst week | 60-day windows <= 0 | live APY | live TRD at the end |
|---|---|---|---|---|---|---|---|
| H1 2020 | 0.56 | 180 bp | 14.4% | 3.8% | 35% | 21.1% | 1.0% |
| H2 2020 | 0.68 | 188 bp | 1.7% | 0.0% | 14% | 2.8% | 46.5% |
| H1 2021 | 0.57 | 153 bp | 3.8% | 0.1% | 0% | 0.2% | 50.0% |
| H2 2021 | 0.77 | 152 bp | -4.2% | 0.8% | 81% | -0.8% | 57.9% |
| H1 2022 | 0.77 (kept) | 152 bp | 6.2% | 0.7% | 39% | 0.1% | 21.7% |
| H2 2022 | 0.03 | 166 bp | 1.7% | 0.0% | 41% | 0.8% | 9.7% |
| H1 2023 | 0.13 | 189 bp | -8.0% | 0.1% | 59% | 0.4% | 37.2% |
| H2 2023 | 0.13 (kept) | 189 bp | 2.9% | 0.0% | 39% | -0.9% | 49.2% |

- Compounded +8.8% over four years with the pool on the price at every half-year's end; live +11.5% at fundamental
  value but 49% TRD at the end of 2023. The picks' gm60 is 0 in seven of eight half-years.
- User: zero TRD bought with zero yield is not an acceptable compromise; the chain stopped. Next: TRD as a soft limit,
  optimise gm60 less expenses or the net, first on selected half-years.
- TRD near zero is real, not a missing-sample artefact: TRD is quadratic in the scale-to-price gap (a 2% gap is a
  0.01-0.04% TRD); on the H1 2021 F4 paths the median worst-week gap was ~2%, and every path had TRD samples.
- Capture: F4 slices of each pick (results/walkforward/capture-slice-<half>/slice.txt) show the mean APY rising with
  the capture in 2020 and H2 2022 (+2.9 pt at 0.99 in H2 2022), peaking near 0.8 in 2021-22 and falling in 2023; the
  weekly TRD rises with it in every half-year, so R never preferred 0.99. On the real tape the APY is chaotic at
  about +/-1 pt (a 0.0001 change of the capture moved real H1 2021 from 3.8% to 4.7%); real-tape slices with their
  noise bands are in results/walkforward/capture-evidence-real-<half>/slice.txt.
- The fee pinned at 180-190 bp (the range's top) in four of eight half-years.

## Choosing the objective: zero-reserve starts, the RPF controller (2026-12-22)

Every half-year from the R chain's real state with no spendable reserve (lp_xcp_profit at the virtual price) and the
on-chain RPF controller on every setting (RPF 100% from a reserve gap of 0.4% until 0.2%, 600 s; the YB WETH pool's,
patches/*rpf-harvest.patch). Each objective searched on the chain's own F4 v17 continuations (80 generations at most),
its pick chosen on 4000 fresh paths and run on the real half-year with the chain's R pick and live under the same
conditions (walkforward/yield_exp.py --prefix yz; results/yz-*, results/walkforward/yield-exp-yz/). Real APY per
half-year (H1 2021 / H2 2021 / H1 2022 / H1 2023), compounded (indicative: each half-year starts from the R chain's
state), worst week and TRD at the end (the half-year maxima), forecast total-loss paths (maximum):

| objective | real APY | compounded | worst week | TRD at end | forecast total loss |
|---|---|---|---|---|---|
| A gm60 less expenses, soft cap on the worst-35% weekly TRD at 5% | 8.3 / -4.7 / 11.0 / 2.1% | +8.2% | 7.6% | 6.6% | 0.0% |
| D gm60 less expenses - 0.3 mean TRD, re-attachment required | 37.1 / 12.3 / 43.7 / 8.1% | +54.7% | 29.6% | 22.0% | 2.8% |
| N net - 0.3 mean TRD, re-attachment required | 43.0 / -3.8 / 47.7 / 3.9% | +45.3% | 25.3% | 22.3% | 3.2% |
| B net, soft cap as A | 13.1 / 10.7 / 50.6 / -0.4% | +37.0% | 30.9% | 12.9% | 2.8% |
| **G worst-35% mean of the exit value, net x (1 - TRD at the end)** | **9.6 / 1.2 / 28.5 / 1.3%** | **+20.1%** | **7.9%** | **6.8%** | **0.3%** |
| R pick (the chain's) | 5.3 / -5.1 / 6.2 / 7.6% | +6.8% | 31.6% | 31.6% | 0.1% |
| live | 50.3 / 4.3 / 17.0 / 4.2% | +38.2% | 42.9% | 44.5% | 15.8% |

- G (user, 2026-12-22: "a fairly simple measure, yet effective") is the only objective with no losing half-year on the
  real tape, holders never more than 7.9% below value in a week and only at the H1 2023 end below value at all
  (6.8%), with at most 0.3% forecast total-loss paths. Real gm60 8.0 / 0 / 22.1 / 0% (2-month windows <= 0: 0 / 34 /
  0 / 36%): good without targeting it.
- D, N, B take 2.6-3.2% forecast ruin paths and 10-47% of paths not re-attaching; on the real tape great in H1 2021
  and H1 2022 (37-51%), then holders 13-22% below value at a half-year's end. B's soft cap stops binding when forecast
  net yields reach tens of percent (H2 2021: forecast 62% at a 45% tail).
- Re-scoring the 26 settings per half-year the pick steps scored (rescore.json; metrics E-J): the tail-respecting
  metrics (A, E hard limits, G) vs the yield-chasing ones (B, F exit mean, H steady, I net - tail, J net / downside),
  which all converge on the same aggressive settings.
- H1 2023 from zero reserve: nothing follows the January rally (every pick 7-32% below value at the end); a real
  chain enters it with a reserve. H2 2021 was a tail draw for F4 (drift at the 93rd percentile, 30-day VR at the
  88th); over 2017-2026 BTC is close to a random walk at 1-4 weeks and the real half-years sit at F4's 50-59th
  percentile across nine decisions.
- Losses in H2 2021 under A and the R pick come on rally days with price_scale 12-20% behind: the pool's virtual price
  still grew (5% a year), the holders' value fell where the scale moved after re-levering.

## The G chain 2020-2026 with the A-ramp fix (2026-12-23)

The chain (walkforward.py, WF_TAG=-g2): objective G (WF_OBJECTIVE=gexit), the on-chain RPF controller, the state
carried from half-year to half-year (reserve and imbalance included), F4 v17 continuations, 80 generations at most,
18 blades; the evaluator with patches/twocrypto-a-ramp-d.patch (7653784, build-rampfix). The first G chain
(results/old-wf-g-rampbug-20261222) froze in H2 2023: during the 7-day A ramp the pool's quotes read D at the old A,
so on an imbalanced pool no arbitrage traded during or after the ramp. Summary: results/walkforward-g2-summary.txt
(log results/walkforward-g2.log, real runs results/walkforward-g2/, searches results/wf-g2-fit-*).

Real tape per half-year (H2 2026 to the tape's end, 2026-12-05): APY at fundamental value, the worst week, TRD at the
end, price_scale against the pool's price at the end, the pick's A and fee, the forecast G (worst-35% exit) and its
share of paths not re-attaching; live run from its own chain state; the first (ramp-bug) chain:

| half | APY | worst week | TRD end | scale / pool at end | A | fee | forecast G / no re-attach | live APY / TRD end | old chain |
|---|---|---|---|---|---|---|---|---|---|
| H1 2020 | 15.6% | 4.2% | 0.0% | 9,150 / 9,089 | 7,435 | 157 bp | -1.4% / 0.4% | 21.1% / 1.0% | 15.6% |
| H2 2020 | -0.8% | 0.1% | 0.0% | 28,845 / 28,891 | 5,427 | 96 bp | -12.9% / 9.3% | 2.8% / 46.5% | -1.0% |
| H1 2021 | 7.2% | 0.1% | 0.0% | 34,203 / 34,572 | 7,711 | 175 bp | -2.1% / 0.6% | 0.2% / 50.0% | 5.1% |
| H2 2021 | 1.2% | 0.1% | 0.0% | 46,840 / 46,314 | 8,173 | 145 bp | -1.3% / 0.4% | -0.8% / 57.9% | 0.6% |
| H1 2022 | 31.8% | 4.9% | 0.2% | 18,962 / 19,699 | 32,752 | 138 bp | +2.7% / 14.8% | 0.1% / 21.7% | 31.2% |
| H2 2022 | -0.3% | 0.0% | 0.0% | 16,568 / 16,572 | 16,099 | 182 bp | -5.0% / 4.3% | 0.8% / 9.7% | 0.7% |
| H1 2023 | 2.3% | 3.9% | 2.0% | 25,135 / 30,518 | 9,530 | 72 bp | -12.4% / 22.1% | 0.4% / 37.2% | 0.5% |
| H2 2023 | -0.4% | 1.9% | 0.6% | 37,673 / 42,284 | 5,009 | 54 bp | -24.7% / 39.0% | -0.9% / 49.2% | 1.0% (stranded) |
| H1 2024 | 0.5% | 0.8% | 0.0% | 61,790 / 62,743 | 6,128 | 48 bp | -12.2% / 29.6% | -0.6% / 61.1% | |
| H2 2024 | 1.9% | 1.1% | 0.0% | 94,564 / 94,389 | 11,654 | 182 bp | -2.5% / 4.3% | -0.4% / 70.5% | |
| H1 2025 | 4.9% | 3.1% | 2.1% | 91,048 / 107,092 | 21,978 | 159 bp | -0.2% / 7.5% | -0.9% / 72.9% | |
| H2 2025 | 14.6% | 10.7% | 0.0% | 87,632 / 88,479 | 70,503 | 189 bp | +1.8% / 7.1% | -0.8% / 68.4% | |
| H1 2026 | 2.5% | 1.1% | 0.0% | 58,900 / 58,833 | 13,474 | 134 bp | -2.3% / 4.7% | -0.1% / 57.4% | |
| H2 2026 | 4.9% | 9.2% | 27.4% | 75,548 / 43,379 | 13,750 | 142 bp | -4.1% / 8.5% | -2.1% / 45.8% | |

- Compounded at fundamental value +48.5% over the seven years (about 5.8% a year), every half-year's end at value
  except H1 2023 (2.0%), H1 2025 (2.1%) and the tape's end inside the December 2026 crash (27.4%, peak 32.2%: the
  H2 2026 pick has adjustment_step_max at its floor, 0.0005, so price_scale stays at $75.5k as the price falls to
  $43.4k). Live: +8.7% at fundamental value with holders 46-73% below value from H2 2020 on.
- 2023 recovers. H1 2023 ends behind the rally (scale $25.1k against $30.5k; the old chain $22.3k), the forecasts for
  H2 2023 and H1 2024 are the worst of the chain (G -24.7% and -12.2%, 30-39% of paths not re-attaching) and the picks
  defensive (A 5,000-6,100, fees 48-54 bp, no donation). With arbitrage working through the ramp the pool tracks the
  market in July 2023 while price_scale creeps from $25.1k to $25.9k, re-attaches on the August 17 drop (August 19:
  scale $26.2k, price $26.1k), stays at value through September and October, falls 5-13% behind in the late-October
  and December rallies and is back at value by July 2024 (scale $61.8k, price $62.7k). The user's expectation (the
  real price touching ~$25k soon after the H1 2023 end would allow the re-peg with settings that are not too extreme)
  holds once the simulator arbitrages during ramps. Trace: results/old-trace-g2-2023-07.
- A moves freely where the pool is at balance (7,435 to 70,503), and the searches keep it low (5,000-9,500) through the
  imbalanced 2023-H1 2024 stretch, where a ramp costs virtual price.

## The G chain with the step caps fixed at live's (2026-12-23)

User (2026-12-23): the policy's step_cap and the pool's adjustment_step_max are per-touch caps on the same price_scale
move, interchangeable in the simulator; on chain many transactions fit in a block, so neither should set the speed,
the policy should. -g2 kept one of them near its 0.05% floor in 11 of 14 half-years and could not follow the December
2026 crash. Chain -g3: as -g2 with WF_DROP_DIMS=step_cap,adj_step_max (2fc606f), both held at live's 0.3% / 0.6%, the
speed left to the policy (fast / slow EMA half-lives, trend gate). Summary: results/walkforward-g3-summary.txt (log
results/walkforward-g3.log, real runs results/walkforward-g3/, searches results/wf-g3-fit-*).

| half | APY | worst week | TRD end | gm60 | scale / pool at end | fast / slow EMA, gate | -g2 APY / TRD end |
|---|---|---|---|---|---|---|---|
| H1 2020 | 12.3% | 2.8% | 0.0% | 0 | 9,056 / 9,115 | 3.0 / 3.0 h, 2.7% | 15.6% / 0.0% |
| H2 2020 | 0.8% | 0.0% | 0.0% | 0 | 28,992 / 28,774 | 1.1 / 1.7 h, 0.15% | -0.8% / 0.0% |
| H1 2021 | 9.7% | 0.7% | 0.0% | 6.3% | 34,608 / 34,730 | 2.7 / 3.3 h, 3.0% | 7.2% / 0.0% |
| H2 2021 | -0.5% | 0.0% | 0.0% | 0 | 45,946 / 46,101 | 0.3 / 0.4 h, 1.0% | 1.2% / 0.0% |
| H1 2022 | 28.0% | 4.1% | 0.2% | 23.8% | 18,935 / 19,747 | 0.8 / 15.2 h, 1.6% | 31.8% / 0.2% |
| H2 2022 | -1.2% | 0.0% | 0.0% | 0 | 16,544 / 16,463 | 0.5 / 0.5 h, 2.9% | -0.3% / 0.0% |
| H1 2023 | 3.9% | 2.7% | 0.0% | 3.1% | 30,395 / 30,476 | 0.8 / 4.7 h, 1.2% | 2.3% / 2.0% |
| H2 2023 | -0.1% | 0.7% | 0.0% | 0 | 42,183 / 42,453 | 5.7 / 5.9 h, 1.5% | -0.4% / 0.6% |
| H1 2024 | 1.2% | 0.4% | 0.0% | 0 | 61,909 / 62,470 | 0.5 / 0.6 h, 1.0% | 0.5% / 0.0% |
| H2 2024 | 2.8% | 5.9% | 2.7% | 0 | 75,155 / 94,123 | 16.4 / 33.1 h, 1.6% | 1.9% / 0.0% |
| H1 2025 | 2.5% | 6.0% | 0.0% | 0 | 107,247 / 106,088 | 0.3 / 2.8 h, 0.26% | 4.9% / 2.1% |
| H2 2025 | 10.2% | 1.7% | 0.0% | 11.8% | 87,328 / 88,295 | 2.0 / 5.4 h, 1.2% | 14.6% / 0.0% |
| H1 2026 | 4.7% | 1.1% | 0.0% | 0 | 59,009 / 59,071 | 1.4 / 12.0 h, 0.06% | 2.5% / 0.0% |
| H2 2026 | 4.3% | 1.0% | 6.7% | 0 | 56,867 / 43,598 | 12.2 / 12.3 h, 0.40% | 4.9% / 27.4% |

- Compounded at fundamental value +44.2% (-g2 +48.5%, live +8.7%). Every half-year's end at value except H2 2024
  (2.7%, 20% behind the November rally) and the tape's end inside the December 2026 crash (6.7%, peak 9.2%; -g2 27.4%,
  peak 32.2%). gm60 positive in H1 2021, H1 2022, H1 2023 and H2 2025.
- 2023 no longer falls behind: H1 2023 ends at value (scale $30.4k; -g2 $25.1k) with a better yield (3.9% vs 2.3%)
  although its forecast was poor (G -17.7%, 31% of paths not re-attaching).
- The search now slows price_scale with the policy: slow EMAs (12-33 h) in H2 2024 and H2 2026, wide trend gates (2.7-3.0%)
  in 2020-2021. H2 2024's chop costs nothing (2.8%; -g2's pick at live's caps -2.2%), but the slow EMAs lag the
  November 2024 rally and the December 2026 crash. Capture 0.16-0.90; fee up to the 190 bp bound in 2026; the re-lever
  fee 0.8-4.9%, highest in volatile half-years (user: as it should be). Convergence: 9 of 14 searches stopped on
  patience (40-78 generations), 5 reached 80 (user: no restart).

## F4 v18.7 on H2 2026 (test, 2026-12-23)

The -g3 chain's H2 2026 decision redone on F4 v18.7 continuations (synth/f4_frozen/f4_v18_7.py, WF_F4=f4_v18_7): H1
2026 copied from -g3, the vote week before July and the search on v18.7, the real tape extended to 2026-12-23 19:00
(SCAN_KLINES=~/data/gena-native-ext-1223, WF_TAPE_END=1798052400); otherwise -g3's settings (WF_TAG=-g3v187).

| H2 2026 to Dec 23 19:00 | APY | worst week | peak TRD | TRD end | scale / pool at the end | forecast G / APY / no re-attach |
|---|---|---|---|---|---|---|
| v18.7 pick | -1.3% | 2.8% | 3.5% | 0.0% | 46,483 / 46,632 | -1.0% / 1.3% / 3.5% |
| v17 pick (-g3) | 4.9% | 3.2% | 9.2% | 1.6% | 53,926 / 47,031 | -7.0% / 1.7% / 15.0% |
| live settings, -g3 state | 3.3% | 0.1% | 0.8% | 0.0% | 46,924 / 46,950 | |

- The search on v18.7 sees a much milder half-year (the best G -2.8% at the first generation, -1.0% at the end, against
  -12.5% and -7.1% on v17) and converges cleanly. Its pick is fast and lets declines through at once: EMAs 0.4 / 2.6 h,
  trend gate 0.35%, rallies held up to 19.6% (hold_up), A 13,356, 106 bp, capture 0.68, RPF 0.50 / 0.64, donation
  0.08%. v17's pick was slow (EMAs 12 h) with a 190 bp fee and capture 0.16.
- On the real tape v18.7's pick follows the December crash (peak TRD 3.5%, at value on Dec 23) but loses 1.3% a year over
  the half-year: its fast settings pay for the July-October rally and chop. v17's pick earns 4.9% and lags the crash
  (peak 9.2%, 1.6% left on Dec 23). Live's settings do best here (3.3%, at value). One half-year; the forecast missed
  in opposite directions (v18.7 1.3% forecast against -1.3% real, v17 1.7% against 4.9%).
- Crash statistics of the two versions side by side: yb_checks README, "v17 against v18.7: crashes that keep going".

## Objectives on H2 2026 with F4 v18.9 (2026-12-24)

User (2026-12-24): go with F4 v18.9 and compare metrics on H2 2026, one of them with gm60. New objective K (optimize.py
base gmexit, a9ca09d): per path the geometric mean of 1 + gm60 less the peg expense and 1 + G's exit APR (the net APR
times 1 - TRD at the window's end), the mean of the worst 35% of paths. All from -g3's 2026-07-01 state on v18.9
continuations (synth/f4_frozen/f4_v18_9.py): G as the chain step (WF_TAG=-g3v189), A (gcap), D (gmean) and K
(gmexit) with yield_exp.py from the same vote states; the real tape to 2026-12-23 19:00.

| H2 2026 to Dec 23 | APY | worst week | peak TRD | TRD end | 60-day windows <= 0 | worst 60 days | forecast APY |
|---|---|---|---|---|---|---|---|
| G | 0.0% | 3.1% | 3.8% | 0.0% | 44% | -7.4% | 1.3% |
| A (gm60, cap on the weekly TRD tail) | -2.1% | 3.8% | 4.6% | 0.5% | 96% | -12.7% | 3.2% |
| D (gm60 - 0.3 mean TRD, re-attach) | 0.3% | 12.8% | 14.4% | 0.6% | 95% | -10.3% | 7.3% |
| K (geometric mean of gm60 and G's exit) | 0.3% | 4.2% | 4.9% | 0.0% | 43% | -5.6% | 1.7% |
| live settings | 3.3% | 0.1% | 0.8% | 0.0% | 55% | -2.3% | |

- No objective beats live's settings on this half-year: every pick earns -2% to 0.3% and ends at value (D after a 14% peak
  TRD); live earns 3.3% with holders never more than 0.8% below value. The picks share a rally hold of 15-20%
  (hold_up; live 10%) and RPF / A / fee choices around G's (A 14-15k, 142-153 bp) except D (A 96.5k, 63 bp, capture 0.90).
- The gm60 objectives A and D have the worst real gm60 profile (95-96% of 60-day windows <= 0, the worst 60 days at
  -10 to -13%): what they forecast (3-7% APY, gm60 1-2%) is not what the real half-year gave. K behaves like G (43% of
  windows <= 0, at value at the end) with a slightly better worst 60 days (-5.6% against -7.4%) and 0.3% against 0.0%.
- v18.9's paths from the June 2026 cut were calmer than the real half-year (forecast APY 1.3-7.3% against -2.1-0.3%;
  the real fell from $58.6k to $47k with the December crash). One half-year: the earlier comparisons (H1 2021 - H1
  2023) favoured G; K needs those half-years too before it can replace G.

## The base fee on generated paths and on the real tape, H2 2026 (2026-12-24)

User (2026-12-24): the searches converge to a high base fee while gm60 is better with a low one; live's settings came
from fitting gm60, and their TRD on the real tape is surprisingly small; are the generated paths' statistics different
there? Only the base fee varied, everything else fixed, from the same states: 500 of the v18.9 search paths (the vote
states, 273 days; means over paths) and the real tape to 2026-12-23 19:00 (results/old-fee-sweep{,-live}-2026-07-v189).

| fee | G's pick: paths APY / gm60 / worst week, G | G's pick: real APY | live's settings: paths APY / gm60 / worst week / end TRD, G | live's settings: real APY / peak TRD |
|---|---|---|---|---|
| 30 bp | 0.43% / 0.04% / 1.24%, -1.64% | -2.38% | 0.88% / 0.27% / 2.86% / 1.36%, -4.90% | 3.33% / 0.77% |
| 45 bp | 0.55% / 0.06% / 1.16%, -1.28% | -2.70% | 0.07% / 0.02% / 1.42% / 0.86%, -3.45% | 0.74% / 0.46% |
| 60 bp | 0.66% / 0.06% / 1.20%, -1.18% | -2.65% | -0.16% / 0.01% / 1.11% / 0.73%, -2.85% | 0.09% / 0.37% |
| 80 bp | 0.89% / 0.09% / 1.27%, -0.98% | -1.54% | -0.30% / 0.01% / 0.45% / 0.14%, -1.60% | -0.19% / 0.17% |
| 105 bp | 1.03% / 0.10% / 1.44%, -1.00% | -1.52% | -0.47% / 0.00% / 0.48% / 0.12%, -1.78% | -0.37% / 0.16% |
| 140 bp | 1.25% / 0.12% / 1.53%, -0.86% | -1.54% | -0.59% / 0.00% / 0.34% / 0.12%, -1.95% | -0.02% / 0.11% |
| 190 bp | 1.38% / 0.10% / 1.69%, -0.99% | -1.18% | -0.79% / 0.00% / 0.20% / 0.03%, -2.03% | 0.74% / 0.11% |

- The generated paths and the real tape agree on the fee's direction for each setting: with G's other settings a
  higher fee pays on both; with live's a low one does on both (live + 30 bp: the best APY and gm60 of either sweep on
  the paths, 0.88% / 0.27%; 3.33% on the real tape). The paths do not undervalue live's kind of setting on yield.
- What keeps the searches away from it is the TRD in the paths' tail: live + 30 bp has a worst week of 2.9% and an end
  TRD of 1.4% on average there (its G -4.90%, the worst of both sweeps), while on this real half-year its peak TRD was
  0.8%. On the earlier real half-years live had large TRD from zero-reserve starts (worst weeks 28.5% in H2 2021 and
  42.9% in H1 2022), so the tail is not a generator artefact in general; it was absent in H2 2026.
- One real half-year is bumpy: G's pick at 150 / 152.7 (its own) / 160 / 170 bp gives -0.38% / +0.04% / -0.59% / -1.48%.

## Gentler objectives on H2 2026 with F4 v18.9 (2026-12-24)

User (2026-12-24): the penalty over the paths should be less severe. M (optimize.py base mix, trd end; e8771ea): per
path the plain mean of the net APR and gm60, both less the peg expense, less the end TRD above 3%, the mean over all
paths; K over all paths (gmexit, share 1); G over the worst 70% (exit, share 0.7). From the same -g3v189 vote states;
the real tape to 2026-12-23 19:00.

| H2 2026 to Dec 23 | APY | worst week | peak TRD | TRD end | gm60 (60-day windows <= 0) | forecast APY / no re-attach / wiped |
|---|---|---|---|---|---|---|
| K over all paths | 30.7% | 16.0% | 17.4% | 3.1% | 3.9% (0.6%) | 22.3% / 43% / 0.5% |
| M | 30.3% | 16.0% | 17.4% | 2.1% | 3.9% (0.6%) | 21.9% / 46% / 0.4% |
| G over the worst 70% | 2.4% | 13.6% | 14.8% | 0.0% | 0 (80%) | 8.6% / 17% / 0.0% |

- K over all paths and M find the same setting: A about 124,000, 36-41 bp, capture 0.90, EMAs 0.2-0.3 h, rallies held to
  20% (hold_up at its bound), the re-lever fee at its 5% bound, RPF 0.60 with a storm RPF of 0.97, no donation; about 200
  re-pegs in the half-year (live 17,500).
- The yield is the AMM's, not a fee artefact: with the re-lever fee at 1.8% or 1% the real APY is unchanged (30.7%,
  31.0%); A at 50,000 gives 20.1%; the rally hold at 10% 29.6%; the base fee at 30 bp 30.5%. A concentrated pool whose
  price_scale barely moves collects fees as the price swings through it and back ($58.6k -> $85k -> $43k -> $47k) and
  hardly pays for re-pegs; the storm RPF keeps it alive (live's RPF without it: 5,569 re-pegs, peak TRD 61%, 40.8% at
  the end, 8.7%). results/old-kall-decomp-2026-07.
- The cost is the tail its own forecast shows (43-46% of paths not re-attaching, 0.4-0.5% wiped, the worst-35% weekly
  TRD about 25%) and a 17% peak TRD in the real December crash: the regime of D and N in the zero-reserve comparison
  (37-48% in H1 2021 and H1 2022, holders 13-22% below value at other half-years' ends). H2 2026's swing that came back
  suits it; a sustained trend strands a static price_scale. Not to be judged on one half-year.

## All objectives on H1 2026 with F4 v18.9, and the settings (A) of both halves (2026-12-24)

From -g3's 2026-01-01 state (WF_TAG=-g3v189h1: H2 2025 copied from -g3, the vote week and G's search on v18.9, the real
tape to 2026-07-01; the six others with yield_exp.py from the same vote states). H1 2026 slid from about $88k to $59k.

| H1 2026 | A | fee | capture | rally hold | RPF / storm | APY | worst week | peak TRD | TRD end | gm60 | forecast: no re-attach / wiped |
|---|---|---|---|---|---|---|---|---|---|---|---|
| G | 31,419 | 64 bp | 0.90 | 19.9% | 0.36 / 0.37 | 10.4% | 1.7% | 2.2% | 0.0% | 9.3% | 6.6% / 0.0% |
| K (worst 35%) | 60,826 | 27 bp | 0.88 | 10.4% | 0.60 / 0.97 | 22.0% | 3.8% | 4.6% | 0.0% | 17.1% | 24.5% / 0.1% |
| A | 17,829 | 123 bp | 0.89 | 20.0% | 0.10 / 0.42 | 9.4% | 2.1% | 2.7% | 0.0% | 7.6% | 4.8% / 0.0% |
| D | 104,870 | 63 bp | 0.85 | 5.1% | 0.30 / 0.30 | 20.6% | 4.1% | 5.1% | 0.0% | 15.9% | 11.6% / 0.4% |
| G70 | 191,606 | 31 bp | 0.88 | 17.9% | 0.42 / 0.63 | 48.3% | 9.9% | 11.1% | 0.0% | 27.5% | 34.5% / 0.5% |
| K over all paths | 378,402 | 30 bp | 0.90 | 19.9% | 0.60 / 0.97 | 83.8% | 12.9% | 14.3% | 0.0% | 37.3% | 42.2% / 1.9% |
| M | 376,891 | 27 bp | 0.89 | 19.7% | 0.56 / 0.69 | 57.9% | 15.1% | 21.1% | 0.0% | 35.2% | 41.7% / 1.8% |
| live settings | 50,000 | 30 bp | 0.88 | 10% | 0.45 / - | 1.0% | 0.0% | 0.5% | 0.0% | 0 | |

H2 2026's A for comparison: G 13,664, K 14,738, A 14,364, D 96,505, G70 81,692, K over all paths 124,323, M 124,141.

- A rises as the tail loosens, and K over all paths and M sit at the search's bound in both halves (10x the previous
  half-year's A, one ramp: 382,570 for H1 2026, 124,330 for H2 2026). The gentlest objectives take the most
  concentrated pools and the largest TRD peaks (14-21%).
- The lazy setting does not strand in the slide: K over all paths and M re-peg about 1,100-1,200 times, end at value and
  earn 58-84%. Their forecasts were riskier than in H2 2026 (1.8-1.9% of paths wiped, the worst-35% weekly TRD about
  34%, 42% not re-attaching); both real half-years fell on their good side (the 81st-96th percentile of their own paths).
- K (worst 35%) ends at value in both halves with peaks of 4.6-4.9% and A 15-61k, ahead of G (22.0% against 10.4%; 0.3%
  against 0.0%).
- Forecast bands (the 17th-83rd percentile of each pick's 4000 paths, 273 days): the real half-year falls in the same
  part of every band (H2 2026 about the 5th-25th percentile, H1 2026 about the 80th-96th): the market's draw, common to
  all settings on one tape. The bands are for 273 days and so somewhat narrow for a half-year.

## A capped at 100,000, H1 and H2 2026 with F4 v18.9 (2026-12-24)

User (2026-12-24): a sensible upper limit on A is 100,000 (walkforward.py WF_A_HI, 5d15922). The objectives whose pick
had gone above it, rerun from the same vote states (yield_exp prefixes h1?c, g9?c):

| | A | APY | worst week | peak TRD | TRD end | gm60 | forecast APY / weekly tail / no re-attach / wiped |
|---|---|---|---|---|---|---|---|
| H1 2026 D | 104,870 | 20.6% | 4.1% | 5.1% | 0.0% | 15.9% | 11.3% / 17.0% / 11.6% / 0.4% |
| H1 2026 D, A <= 100k | 51,603 | 16.2% | 1.5% | 2.3% | 0.0% | 13.3% | 8.0% / 11.1% / 9.9% / 0.0% |
| H1 2026 G70 | 191,606 | 48.3% | 9.9% | 11.1% | 0.0% | 27.5% | 29.9% / 26.0% / 34.5% / 0.5% |
| H1 2026 G70, A <= 100k | 97,121 | 36.8% | 5.9% | 6.9% | 0.0% | 25.8% | 21.7% / 20.6% / 27.9% / 0.3% |
| H1 2026 K over all paths | 378,402 | 83.8% | 12.9% | 14.3% | 0.0% | 37.3% | 38.6% / 34.8% / 42.2% / 1.9% |
| H1 2026 K over all paths, A <= 100k | 99,901 | 38.1% | 8.5% | 9.6% | 0.0% | 25.4% | 23.9% / 22.3% / 33.7% / 0.4% |
| H1 2026 M | 376,891 | 57.9% | 15.1% | 21.1% | 0.0% | 35.2% | 38.5% / 34.0% / 41.7% / 1.8% |
| H1 2026 M, A <= 100k | 99,058 | 37.5% | 7.9% | 8.9% | 0.0% | 23.5% | 23.6% / 21.7% / 34.7% / 0.3% |
| H2 2026 K over all paths | 124,323 | 30.7% | 16.0% | 17.4% | 3.1% | 3.9% | 22.3% / 25.0% / 43.1% / 0.5% |
| H2 2026 K over all paths, A <= 100k | 99,884 | 28.5% | 14.9% | 16.2% | 2.7% | 4.6% | 20.2% / 23.1% / 44.7% / 0.4% |
| H2 2026 M | 124,141 | 30.3% | 16.0% | 17.4% | 2.1% | 3.9% | 21.9% / 24.3% / 46.0% / 0.4% |
| H2 2026 M, A <= 100k | 99,924 | 30.2% | 14.9% | 16.2% | 0.5% | 4.5% | 19.6% / 22.3% / 44.0% / 0.3% |

- The gentle objectives still take A at the cap (K over all paths, M and G70 at 97-100k); D settles at 51.6k.
- In H1 2026 the cap halves the extreme cases (K over all paths 83.8% -> 38.1%, M 57.9% -> 37.5%) and the TRD peaks
  (14-21% -> 9-10%); the forecast wipes fall from 1.8-1.9% to 0.3-0.4%. In H2 2026 (A was 124k) it changes little: the
  same 28-30% with a 16% peak; the near-static price_scale, not A alone, carries the swing.

## Peg expense against APY, H1 and H2 2026 (v18.9 picks, 2026-12-25)

Peg expense = 0.2 x the time-average pressure (max(debt - crvUSD in the pool, 0) / fundamental value), net =
expm1(log1p(APY) - 0.2 x pressure), as in the objectives. The APYs quoted in the sections above are before it.

| | H1 real APY | pressure | peg expense | H2 real APY | pressure | peg expense |
|---|---|---|---|---|---|---|
| G | 10.38% | 0.13% | 0.03% | 0.04% | 0.05% | 0.01% |
| K (worst 35%) | 22.00% | 0.07% | 0.02% | 0.28% | 0.08% | 0.02% |
| A | 9.36% | 0.11% | 0.02% | -2.05% | 0.09% | 0.02% |
| D | 20.60% | 0.28% | 0.07% | 0.33% | 0.13% | 0.03% |
| G70 | 48.31% | 0.12% | 0.04% | 2.44% | 0.14% | 0.03% |
| K over all paths | 83.85% | 1.03% | 0.38% | 30.66% | 6.05% | 1.57% |
| K over all paths, A <= 100k | 38.05% | 0.15% | 0.04% | 28.52% | 5.51% | 1.41% |
| M | 57.86% | 35.29% | 10.76% | 30.33% | 5.61% | 1.45% |
| M, A <= 100k | 37.45% | 0.10% | 0.03% | 30.23% | 1.99% | 0.52% |
| live | 0.98% | 0.43% | 0.09% | 3.33% | 0.67% | 0.14% |

- Negligible (under 0.1% a year) for every pick except the gentle objectives. M uncapped in H1 2026 is the outlier:
  debt above the pool's crvUSD by 35% of the value on average, 10.8% a year, a fifth of its APY (its debt ratio
  reached 0.53, but so did G's and live's in March 2020: 0.53 is where big falls take it, not a near-wipe); with A <= 100k 0.03%. In H2 2026 K over all paths and M pay 1.4-1.6% (5% of APY), capped
  M 0.5%.
- Forecast (mean over the pick paths that were not wiped): G and A 0.02-0.04%, K 0.05-0.20%, D and G70 0.07-0.50%,
  K over all paths and M 0.5-1.2% (capped 0.25-0.54%), live 0.25-0.38%.

## M chain on F4 v18.9, A <= 100k (-m189), 2020 to Dec 23 2026 (2026-12-25)

User (2026-12-25): run M only overnight on v18.9, A capped at 100,000; step caps at live's, the RPF controller, the
A-ramp-fixed evaluator, the real tape to 2026-12-23. Per half-year: results/walkforward-m189-summary.txt
(walkforward/chain_summary_m.py). Stopped at 03:40 UTC on Dec 25 in H2 2021 and restarted with the scoring fix (d57d621)
and the net floor as a penalty (WF_HOLDER_SOFT=1:1); the hard-floor H2 2021 search is in
results/old-wf-m189-fit-2021-07-hardfloor.

| half-year | APY at value | peak TRD | end TRD | scale / price at end | A | G (-g3) APY | live end TRD |
|---|---|---|---|---|---|---|---|
| H1 2020 | 85.2% | 52.1% | 0.2% | 1.03 | 99,872 | 12.3% | 1.0% |
| H2 2020 | 5.6% | 0.4% | 0.0% | 1.01 | 77,975 | 0.8% | 46.5% |
| H1 2021 | 162.7% | 58.4% | 31.8% | 1.52 | 99,374 | 9.7% | 50.0% |
| H2 2021 | 36.5% | 56.8% | 1.0% | 0.94 | 99,989 | -0.5% | 57.9% |
| H1 2022 | 75.1% | 12.4% | 2.1% | 0.91 | 99,997 | 28.0% | 21.7% |
| H2 2022 | 42.8% | 11.1% | 0.6% | 0.95 | 99,423 | -1.2% | 9.7% |
| H1 2023 | -3.7% | 3.6% | 0.0% | 1.00 | 41,954 | 3.9% | 37.2% |
| H2 2023 | 10.9% | 18.1% | 15.3% | 0.70 | 99,975 | -0.1% | 49.2% |
| H1 2024 | -4.4% | 37.9% | 30.3% | 0.49 | 54,631 | 1.2% | 61.1% |
| H2 2024 | 3.2% | 51.8% | 46.6% | 0.33 | 53,602 | 2.8% | 70.5% |
| H1 2025 | 6.9% | 54.1% | 52.6% | 0.31 | 99,545 | 2.5% | 72.9% |
| H2 2025 | 0.9% | 58.1% | 44.6% | 0.39 | 99,569 | 10.2% | 68.4% |
| H1 2026 | 2.7% | 48.9% | 25.5% | 0.58 | 99,519 | 4.7% | 57.4% |
| H2 2026 | 4.5% | 43.9% | 12.7% | 0.73 | 99,182 | 4.3% | 47.6% |

- Compounded at fundamental value: M +362.5%, G +44.2%, live +7.7%; at market value at the end (x (1 - end TRD))
  M about +304%, G about +35%, live about -44%. All of M's lead is 2020-2022.
- Detached at a half-year's end in 2 of the 7 half-years it began attached (H1 2021, H2 2023); its forecasts gave
  8-52% of paths never re-attaching (33% on average over those 7). H1 2021 recovered with the rally (H2 2021); the
  H2 2023 rally stranding was permanent: price_scale near $30,000 from late 2023 while BTC rose to $100,000, TRD
  30-53% through 2024-2025, closing to 12.7% only as BTC fell in late 2026. Every search after it found no way back.
- User (2026-12-25): the settings were too risky all along; it worked by luck in 2021, the detach probability was
  real. Next: a smooth penalty on not re-attaching (T90 = the lowest daily TRD of the last 90 days), screened offline
  by re-ranking already-simulated candidates (walkforward/offline_t90.py, results/offline-t90-2026.txt).

## The re-attach penalty screened on the M chain's windows (2026-12-25)

User: a smooth penalty on not re-attaching (T90 = the lowest daily TRD of the window's last 90 days), worried that a
1-in-4,000 path near 100% dominates a per-path average. Each M-chain half-year's 7 candidates (the pick step's 6
finalists + live, all from M's state, forecasts on the 4,000 pick paths) also run on the real tape
(walkforward/real_finalists.py -> walkforward-m189/fin-real-<lab>; the chosen picks reproduce the chain exactly);
each variant chooses on the forecasts alone (walkforward/offline_t90_m.py, results/offline-t90-m189.txt). Y = (net +
gm60_adj) / 2 per path (wiped -100%); penalty lam (e^(T90/tau) - 1), lam set so T90 = 10% costs X. Score: the sum over
the 14 half-years of log(1 + the real market-value change) of the choice (one step from M's state each, not a chain).

| choice | sum log market | H1 2021 | H2 2023 |
|---|---|---|---|
| the chain's pick (M) | +1.39 | +10% (detached 32%) | -11% (detached 15%) |
| best in hindsight | +2.14 | +89% | 0% (live) |
| live every time | -0.21 | +21% | 0% |
| per path, tau 5% | +0.99 to +1.03 | live +21% | -5% or live 0% |
| per path, tau 10%, X 25% | +1.35 | live +21% | live 0% |
| per path floored at -100%, tau 5-10%, X 50% | **+1.81** | **+78% (at value)** | **live 0%** |
| per path floored, tau 10%, X 25% | +1.75 | +78% | -6% (detached 11%) |
| after averaging, tau 20%, X 50% | +1.81 | +78% | live 0% |
| after averaging, other settings | +1.35 to +1.79 | mostly +77-78% | -6% to -11% |

- H1 2021: four of the six finalists ended at value (+59% to +89% in market value); M chose one of the two that
  stranded. T90 sees the difference on the forecasts; M's end-TRD term does not.
- H2 2023: all six finalists ended 9-17% detached; only the stronger penalties (X 50%) choose live and avoid it.
- Raw per path at tau 5% is tail-dominated (the user's worry): it chooses live in the good windows too.
- Floored per path at X 50%: a path still about 17% or more below value in its last 90 days counts as wiped.
- 2024-2026 start from M's stranded state, where every candidate does the same; they don't discriminate.

## Hard half-years from -g3's states: three objectives on H1 2021 and H2 2023 (2026-12-25)

User: test other metrics on the most challenging half-years. Each from G's (-g3) real state at the decision (at value),
F4 v18.9, A <= 100k, net floor soft; yield_exp prefixes y21s/u/g and y23s/u/g (results/hard-halves-2021-2023.txt).
Objectives: saturating per-path T90 penalty (mixt90s), the user's multiplicative metric (mixumul: s = (T90/3%)^2,
floored), the user's gm60 with quantile constraints (gq: max mean gm60_adj, q16.7(net APY) >= 1%, q83.3(T90) <= 5%).
The stranding-probability constraint on max(T90, end TRD) was stopped (user: that throws T90 away).

| H1 2021, real | APY | gm60 | peak TRD | end TRD | A | fee | capture | EMAs | storm RPF |
|---|---|---|---|---|---|---|---|---|---|
| gm60 + quantiles | **93.4%** | 62.6% | **5.8%** | **0.2%** | 99,998 | 151 bp | 0.48 | 0.6 / 6.8 h | 0.63 |
| saturating per-path | 155.0% | 108.3% | 59.0% | 33.0% | 99,462 | 116 bp | 0.39 | 0.2 / 2.3 h | 0.97 |
| multiplicative | 55.7% | 33.9% | 8.7% | 0.0% | 50,757 | 134 bp | 0.61 | 16 / 163 h | 0.96 |
| G (reference) | 8.9% | 2.9% | 2.4% | 0.0% | 30,054 | 154 bp | 0.90 | 3.7 / 25 h | 0.87 |

| H2 2023, real | APY | gm60 | peak TRD | end TRD | A | fee |
|---|---|---|---|---|---|---|
| gm60 + quantiles | 4.7% | 5.0% | 8.4% | 6.0% (scale 24% below the price) | 24,844 | 30 bp |
| saturating per-path | -0.3% | 0.0% | 0.1% | 0.0% | 5,000 | 37 bp |
| multiplicative | 1.0% | 0.0% | 0.4% | 0.0% | 56,769 | 37 bp |
| G (reference) | -0.4% | 0.0% | 0.1% | 0.0% | 27,724 | 25 bp |
| M chain (its own state) | 10.9% | 11.7% | 18.1% | 15.3% | | |

- gm60 + quantiles, H1 2021: forecast APY 15.9% [7.4, 34.8] -> 93.4% (98th percentile), peak 22.7% [5.1, 53.2] ->
  5.8% (18th): it took the yield through the May crash and ended at value; the saturating pick at the same A stranded.
- gm60 + quantiles, H2 2023: forecast APY 9.1% [5.5, 14.8] -> 4.7% (11th), P(T90 >= 5%) 17.1% (at its limit). Held
  through Q1 2024 on the real tape (walkforward-g3v189y23/y23g-9m-real): scale $31,958 vs $42,206 on Jan 1 (0.76),
  $32,756 vs $70,919 by April (0.46, TRD 27%); real T90 over Jan-Mar 3.3%. The rally stranding again, milder at the
  half-year's end; the other objectives did nothing in H2 2023 and ended at value.

## The gm60 objective with the T90 bar at 3% (gq3) on H1 2021 and H2 2023 (2026-12-26)

User: what if the T90 bar is 3% instead of 5%? Same start states (-g3's), prefixes y21h / y23h, 9 blades each, 80 gens.

| | real APY | gm60 | worst week | peak TRD | end TRD | A | fee | capture | EMAs | gate | RPF calm/storm |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 2021, 5% bar | 93.4% | 62.6% | 1.2% | 5.8% | 0.2% | 99,998 | 151 bp | 0.48 | 0.6 / 6.8 h | 0.05% | 0.42 / 0.63 |
| H1 2021, 3% bar | 67.0% | 44.0% | 3.0% | 9.8% | 0.0% | 98,480 | 183 bp | 0.45 | 0.2 / 3.7 h | 0.26% | 0.41 / 0.57 |
| H2 2023, 5% bar | 4.7% | 5.0% | 7.3% | 8.4% | 6.0% (scale 0.76) | 24,844 | 30 bp | 0.85 | 20.8 / 61.4 h | 1.53% | 0.50 / 0.96 |
| **H2 2023, 3% bar** | **5.6%** | 5.4% | 0.5% | **1.1%** | **0.0% (scale 1.00)** | 55,571 | 19 bp | 0.82 | 0.6 / 0.9 h | 0.08% | 0.34 / 0.74 |

- H2 2023 with the 3% bar tracked the late-October and December rallies (scale $34,447 vs $34,589 on Nov 1, $42,973 vs
  $43,036 on Dec 15) and ended attached; held into 2024 it kept up until February and was left behind by the Feb-Mar
  rally to $71,000 (scale $46,219 on Mar 31, 0.65; the 5% pick 0.46). Forecast: APY 10.1% [5.9, 16.5] -> 5.6% (15th
  percentile), gm60 8.3% [4.3, 13.5] -> 5.4% (24th), peak 12.5% [5.0, 28.3] -> 1.1% (0th); q83(T90) 3.41%.
- H1 2021 with the 3% bar: still A near 100,000, less yield than with 5% (67% against 93%), still at value at the end.

## The gm60 objective chain, T90 bar 3% (-gq3189), 2020 to Dec 23 2026 (2026-12-26)

User: run the gm60 objective with the 3% bar as a full chain (gq3: max mean gm60_adj, q16.7(net APY) >= 1%,
q83.3(T90) <= 3%), F4 v18.9, A <= 100k, the net floor soft, else as -m189. Per half-year with M and G:
results/walkforward-gq3189-summary.txt (walkforward/chain_compare.py).

- Totals: at fundamental value +127.0% (M +360.4%, G +43.6%); at market value at the end +125.8% (M +301.7% with 12.7%
  TRD at the end, G +33.9%).
- 2020-2022 went well: H1 2020 13.2% (a 57% March peak, back by April), H2 2020 -1.7% (a catch-up setting that kept up
  with the 3x rally), H1 2021 28.8% at value where M stranded 32%, H2 2021 8.5% but left behind by November's rally
  (scale 0.74, recovered in H1 2022), H1 2022 77.8%, H2 2022 23.6%.
- H2 2023 stranded again (3.9%, scale 0.79 at the end; the single-half-year test from G's state had ended at value) and
  stayed behind through the 2024-2025 rally (scale 0.60 / 0.45 / 0.42 / 0.62, end TRD 10-22%, yields 0-2%, searches
  at A ~5,500) until BTC fell back in 2026 (H1 2026 18.0% at value, H2 2026 23.0%).
- Against M: shallower (peak TRD at most 29% after 2020, M's 52-58%) and it recovered, but the same rally strandings,
  and M's 2020-2021 yields keep it ahead in total market value.

## H2 2023 from the gq3 chain's state: lower T90 bars, swaps, and the detach override (2026-12-26)

User: run H2 2023 (where the gq3 chain stranded) with lower T90 bars, and find what decides it.
- Bars (yield_exp q23b 2%, q23a 1%): the 2% pick kept up (4.6%, end 0.0%, scale 1.01; held to Apr 2024: 0.71), the 1%
  pick stranded like the chain's 3% (4.5%, end 5.3%, scale 0.82; 0.51 by April). Their forecasts were alike (17.5% of
  paths not re-attached; the 1% pick even had the lowest forecast upside lag, lag_tail90_min P>=5% 17.7% vs 24.6%):
  no forecast metric tried separates them.
- Swaps on the real tape (stranded chain 3% pick vs the 2% pick, one group at a time; walkforward-gq3189/swap23-*):
  the trend gate, averages, capture, A, re-lever fee and donation don't decide it; giving the 2% pick the chain pick's
  storm-detector settings (end 10.2%), holds (8.4%), calm/storm RPF (4.7%) or fee (2.8%) breaks it: the profit
  reserved for LPs (RPF, raised by the storm detector in a volatile rally) and the fee earned decide whether there is
  profit to pay for re-pegs.
- The detach override (pool.detach_gap / detach_rpf: while |price_oracle / price_scale - 1| >= gap, RPF = detach_rpf;
  not a walk-forward dimension so far; walkforward-gq3189/detach23-*): the 1% pick with gap 2-5% stays attached through
  H2 2023 and through the Feb-Mar 2024 rally to $71,000 (end TRD 0.0% in April); gap 5%, rpf 0.2: H2 2023 5.2% (as
  picked 4.5%), gm60 4.5%, peak 1.9%; to April 6.5%. The chain's 3% pick (A 18,265) only with gap 2%, rpf 0, at 1.5%.
- The detach override searched (q23d, WF_ADD_DIMS, 3% bar): the search used it the other way, gap 20% with RPF 0.76
  (LPs keep the profit when far detached), not to catch up. (Its first real run had the override off: pps_trace
  .candidates reset it through D.OFF; fixed 6507764.) With it: real H2 2023 5.3%, end 5.2%; to April end 27.7%.
- Why, on the 4,000 pick paths (walkforward-gq3189/q23d-forecast-override): the catch-up override (gap 5%, RPF 0.2)
  shrinks the stranding tail a little (1% pick: P(T90 >= 5%) 10.2% -> 8.4%, q83 1.30% -> 0.32%) and costs yield
  (APY 8.6% -> 7.1%, gm60 6.8% -> 5.1%); the search's 20% / 0.76 adds 0.6 points of yield. Every candidate is already
  under the 3% bar at the 83rd percentile, so the tail it trims is invisible to the objective, and only the yield counts.
  On the real tape the catch-up override was decisive (attached through Q1 2024, and more yield): the forecasts
  underrate the H2 2023-type rally.
- G90 (yb_gap_tail90_min: the lowest daily mean of |log(price_scale / price)| over the last 90 days; harness patch
  046e473, evaluator build-gapmin, bit-identical otherwise; real H2 2023 picks to April 2024: stranded 14.5% / 10.7%,
  kept-up 0.24%, where T90 read 1.6% / 1.8% / 0.0%). H2 2023 search with it (gg5: q83(G90) <= 5%) and the override
  searched (q23g): the pick (A 83,005, 83 bp, capture 0.87, EMAs 0.5 / 5.3 h, RPF 0.33 / 0.55) took the override the
  LP-protecting way again, gap 16.6% with RPF 0.77. Real: the scale froze at $28,602-28,865 from November 2023 (once
  17% detached, RPF 0.77 left no profit for re-pegs): 4.8%, end TRD 16.1% (scale 0.68), 41% by April 2024. Its forecast
  sat at the limit (q83(G90) 5.6%, 17% of paths >= 5%), and on the held-out paths live scored higher than every finalist
  (+0.8% against -6.3% to +0.1%; search +2.7% to +3.3%).
- G90 with the override searched catch-up only (gap 2-10%, RPF 0-0.3; 7982c33; q23c, 50 gens): the pick, A 82,554,
  50 bp, capture 0.85, EMAs 0.55 / 0.69 h, trend gate 0.06%, RPF 0.25 / 0.44, override gap 5.35% with RPF 0.24.
  Real H2 2023: 6.0% (the best of all H2 2023 picks), gm60 5.3%, peak 2.4%, end 0.0%, scale on the price throughout
  ($34,352 vs $34,545 on Nov 1, $42,608 vs $42,272 on Jan 1); held to April 2024 it kept closest to the Feb-Mar rally
  (scale $61,271 vs $70,868 on Mar 31, 0.87; others 0.41-0.71), 9 months 7.1%, end TRD 4.1%, T90 0. Forecast: APY
  7.2% [4.4, 11.5], gm60 5.8% [1.7, 9.7], G90 P >= 5% 14.8%.

| H2 2023 from the gq3 chain's state | real APY | end TRD | scale/price Jan 1 | scale/price Mar 31, 2024 |
|---|---|---|---|---|
| chain's pick, T90 3% | 3.9% | 3.8% | 0.79 | 0.46 |
| T90 2% | 4.6% | 0.0% | 1.01 | 0.71 |
| T90 1% | 4.5% | 5.3% | 0.82 | 0.51 |
| G90 5%, override searched freely | 4.8% | 16.1% | 0.68 | 0.41 |
| **G90 5%, override catch-up only** | **6.0%** | **0.0%** | **1.01** | **0.87** |

## Chains with G90 and the catch-up-only override, stopped in H2 2020 (2026-12-26)

- -gc189 (G90 at 5%, override gap 2-10% with RPF 0-0.3; 5d90869): H1 2020 pick A 99,986, 125 bp, capture 0.90, EMAs
  0.2 / 1.0 h, RPF 0.30 / 0.57, override 9.1% -> RPF 0.25 (barely under the calm 0.30). Real H1 2020: 17.1%, gm60
  15.2%, peak 55.4%, end 3.9%, scale 0.82 of the price at the vote and 0.87 at the end (13% behind). H2 2020's search
  from there saturated near -282% (83-88% of paths stranded). Stopped (user: 5% too loose).
- -gd189 (G90 at 3%, the override's RPF = detach_frac (0-0.5) x the calm RPF; 68ccff7): the H1 2020 search used the
  override hard (gap 2-3%, RPF 0.02-0.06) at A near 100,000. Pick A 99,776, 122 bp, capture 0.51, EMAs 0.6 / 2.2 h,
  RPF 0.60 / 0.97, override 2.6% -> RPF 0.07. Real H1 2020: attached at the vote (0.999) and the end (0.986), but 1.3%
  APY, gm60 0, worst week 41.4%, peak TRD 87.5%, max debt ratio 54.8% (the wipe line 56%), peg pressure 18.1%: catching
  up downward through the March crash realised the losses. Its forecast (walkforward/pick_bands_h1_2020.py): peak TRD
  19.3% [6.7, 42.5], 90th 50.6%, 95th 62.5%, 99th 107.8% (real at the 98th); 10.4% of paths >= 50%, 2.2% >= 80%, 1.2%
  wiped. The objective had no limit on peak TRD. Stopped (user: "not workable ... the reason is the peak TRD").

## Re-decisions within a half-year (-gi189, -gr189), stopped in H1 2020 (2026-12-26/27)

User design (06438f5, d5b4b6c, afe26aa): when the real pool is 5%+ off the price at the daily snapshot 3 days in a row
(after a segment's 7-day A ramp, not in the half-year's last 15 days), re-decide: the current settings run an 8-day
delay (vote + calculation) on continuations cut at that day; a search from each path's state then, A ramping 7 days,
windows to the half-year's end + 90 days for G90; the pick takes over on the real tape. After a catch-up re-decision:
re-attachment (within 2%, 3 days) re-decides on the regular objective; 5%+ off on the other side re-decides as a
catch-up again. At most 4 a half-year (WF_INTERVENE=0.05:3:4:8, WF_REATTACH=0.02). Objectives: regular gg5p (gm60, G90
at q83.3 <= 5%, peak TRD q90 <= 40%), catch-up gg3p (G90 3%). keep_compare.py: a re-decision against keeping the
settings it replaced.

-gr189, H1 2020 (the regular pick A 23,336, 55 bp, RPF 0.47, reused from -gi189):

| segment (2020) | settings | real APY | peak TRD | end TRD |
|---|---|---|---|---|
| Jan 1 - Mar 19 | regular pick | 22.1% | 49.4% (Mar 13) | 14.6% |
| Mar 19 - Apr 21 | m1 catch-up (cut Mar 11; A 63,104, 77 bp, RPF 0.44) | 56.4% | 16.5% | 0.0% |
| Apr 21 - May 8 | m2 re-attachment (cut Apr 13; A 20,194, 107 bp, RPF 0.59) | 7.7% | 7.5% | 7.5% |
| from May 8 | m3 catch-up (cut Apr 30, scale 20% below) | stopped in its search | | |

- m1 (catch-up, from 6.9% above): the trigger was the Mar 9 drop, before the crash; the pick took over at 44% above
  the price, re-attached by Mar 27. Keeping the regular pick over Mar 19 - Apr 21: 15.6% APY (also re-attached).
- m2 (re-attachment, regular objective): the forecast-safest finalist (G90 q83.3 1.7%, peak q90 39%; keeping m1:
  peak q90 55.7%, 3.2% wiped) froze in the late-April rally: the scale 6,946 -> 7,100 while BTC rose 30% (0.713 on May
  8). Keeping m1 would have tracked within 1%. RPF 0.59 sat at the walk-forward's 0.6 cap: low A with most profit
  locked starves the profit-paid re-peg; G90 sees only July-September, so a stranding inside the window cost it little.
- m3 (catch-up from ~21% below on the forecast paths, 29% on the real tape): the outcome bimodal - ~70% of paths caught
  up fully, ~28% (26-34% by candidate) never within 1% in July-September, most 10%+ off. G90's 83rd percentile fell
  inside the stranded group (~20%), so the objective (-56%) measured how deep, not how likely: the search drifted to
  A 100k, fee 190 bp and RPF 0.10 (all limits) for noisy gains, at 3-5% APY.
- Stopped for pcongp (a2f7be5): the smoothed share of paths not caught up (G90 > 5% regular, > 3% re-decisions),
  2 points of gm60 per point of probability, net floor and peak limit kept; chain -gp189 from scratch.

## Chain -gs189: re-decisions within half-years, the not-caught-up penalty strict only when detached (2026-12-27/28)

Code 2ddd67c .. 5e197ec (resumed once from the H1 2020 April switch with the cap raised to 8 and the detached peak limit
as a probability). Regular decisions and re-attachment re-decisions on pg5a (gm60 less 2 x max(0, P(G90 > 5%) - 1/6),
net floor, peak q90 <= 40%); catch-up / other-side re-decisions and regular decisions 5%+ off at the vote on pg3d (2 x
P(G90 > 3%), the peak limit as 2 x max(0, P(peak >= 40%) - 10%)); triggers 5% off for 3 days / back within 2% for 3
days, 8-day delay, 7-day A ramp; F4 v18.9, A <= 100k. Full table: walkforward-gs189-summary.txt (walkforward/
chain_total.py).

- 2020 - 2026-12-23 (2549 days): earning +165% (15.0%/yr) at fundamental value, peg expense 3.7% (0.53%/yr), net
  +156% (14.4%/yr). Live's settings on their own chain: +7.8% at fundamental value, stranded from Q4 2020 (end TRD
  47-73% every half-year after). Every half-year ended attached or close (largest end gaps: +16% end 2022 after FTX,
  -13% mid-2023 after the ETF-filing rally, -8% at the 2026 tape end).
- Strong: H1 2020 +12.5% (crash fees, 6 re-decisions), H1 2021 +9.4%, H2 2021 +13.9%, H1 2022 +27.5% (LUNA months at
  197% / 103% annualised, on the price), H1 2026 +11.7%. Q4 2023 (+44%) followed within +-2% by the Aug 2023
  re-attachment pick (A 50.8k); H2 2024 (+75% to $100k) by one pick at calm RPF 0.21.
- Weak: 2023 net +2.1%/yr, 2024 -1.5%/yr. The two large losses were detached decisions ramping A 100k -> 10k under a
  10-25% gap (Jul 2023 -3.9%, Mar 2024 -9.5%; replayed with A held: Mar-Jun 2024 -0.7% vs -7.3%). Attached picks at
  calm RPF 0.5-0.6 kept freezing in rallies (Sep 2021, Jun 2023, Apr 2026); a calm-RPF cap fixed H1 2024 in replay
  (never detached) but not June-Dec 2023 (A 80-100k lagged ~30% whatever the RPF; A 50.8k followed).
- Next: chain A (WF_CATCHUP_A_FLOOR=1, WF_MID_FIT_DAYS=273, WF_DETACHED_SIDE=1, cap 99), tested first on 2023 - H1
  2024 from -gs189's end-2022 state (-gf23, code copy yb-dd); possibly chain B (the same, A <= 50k).

## Chain-A test -gf23: 2023 - H1 2024 from -gs189's end-2022 state (2026-12-28/29)

Code copy yb-dd (a990c66 + ee5b154 + e216e74): WF_CATCHUP_A_FLOOR=1 (detached decisions never lower A),
WF_MID_FIT_DAYS=273 (every re-decision looks 9 months ahead), WF_DETACHED_SIDE=1 (a regular decision detached at the
vote starts in catch-up mode, so a re-attachment decision follows), no re-decision cap; otherwise as -gs189 (pg5a /
pg3d). -gs189's H2 2022 replayed from its cache. Value per unit in BTC from the same 2023-01-01 state
(walkforward/chain_compare_dates.py):

| end of | -gs189 fundamental / redemption / scale:price | -gf23 fundamental / redemption / scale:price |
|---|---|---|
| H1 2023 | +3.70% / -0.71% / 0.866 | +1.66% / +1.66% / 1.004 |
| H2 2023 | +2.12% / +2.12% / 1.003 | +4.08% / +4.08% / 1.001 |
| H1 2024 | -2.78% / -2.87% / 0.979 | **+8.86% / +8.86% / 1.003** |

- H1 2023: April's catch-up put the donation at its 6% maximum (A pinned at 99.6k) and re-attached by May 25 (-gs189
  Jun 8) at ~2.5 points of fundamental value; the June re-attachment (switch Jun 4, 9-month window: A 96.8k, 94 bp,
  RPF 0.38/0.54) followed the ETF rally (max -3.2% vs -gs189's -13.6%), so H2 2023 started attached.
- H2 2023: the July pick (A 99.6k, 83 bp, RPF 0.29/0.47) tracked the whole Q4 2023 rally within 1% at A ~100k from an
  attached start (correcting "A 80-100k lagged ~30%": those replays started from the June freeze). Only the Dec 5-6
  spike lagged, closed by itself on Dec 12.
- H1 2024: the January pick (A 98.4k, 89 bp, RPF 0.49/0.59; -gs189's had storm RPF 0.81) followed to Feb 28, lagged the
  Feb 29 - Mar 14 spike by 5-12% (-gs189 16-27%); the catch-up (A held, RPF 0.15/0.16, donation 5.8%) was back on the
  price by Mar 17 as BTC fell back; the re-attachment pick (A 98.8k, 129 bp, RPF 0.37/0.38) held to Jul 1. +4.6% vs
  -4.8%; 2 re-decisions vs 4.
- Hypothesis from the picks: the storm RPF (locking in volatile regimes) is what freezes a pool in a sharp rally
  (-gs189's June 2023 pick 0.97, the January 2024 one 0.81), not the calm RPF. Catch-ups under the A floor lean on the
  donation (6% maximum twice): a cap on the donation in detached decisions is the next knob if needed.
- Next: -ge23, the same years event-driven (forced re-decisions only after 182 days without a switch) with the attached
  objective's free level at 10% (pg5b).

## Event-driven test -ge23: the same years, forced re-decisions only after 182 days, attached free level 10% (2026-12-29)

Code copy yb-dd2 (38e4c4c): from 2023-01 no half-yearly decisions - re-decisions on the triggers, plus a forced one
after 182 days without a switch (WF_EVENT_FROM, WF_FORCE_DAYS); attached objective pg5b (2 x max(0, P(G90 > 5%) -
10%)); otherwise as -gf23. The Jan 1 2023 decision copied from -gf23 (identical). 7 re-decisions (1 forced).

| from 2023-01-01 | -gs189 | -gf23 (chain A) | -ge23 (event-driven, 10%) |
|---|---|---|---|
| fundamental / redemption, Jul 1 2024 | -2.78% / -2.87% | **+8.86% / +8.86%** | +5.61% / +5.57% |
| TRD max / mean (daily, Jan 2023 - Jun 2024) | 11.3% / 1.24% | 9.5% / 0.83% | 9.8% / **0.80%** |
| days 5%+ off the price | 29.4% | 18.6% | **16.7%** |
| H1 2024 TRD max / days off | 11.3% / 18.8% | 4.0% / 8.3% | **1.6% / 3.8%** |

- H1 2023 the same path (the triggers on the same days); the June 2023 re-attachment (pg5b) picked a more mobile
  A 99.7k, 74 bp, RPF 0.27/0.41 and stayed within +-2.2% from Jun 4 to Dec 3 (no trigger, 182 days) but earned less
  than -gf23's settings (+1.7% vs +2.7% over that span).
- The forced re-decision (switch Dec 3 2023): A 97.2k, 64 bp, calm RPF 0.11, storm 0.51 - followed the Feb-Mar 2024 run
  (0.992 on Mar 12, where -gf23 was 0.879 and -gs189 0.730); first trigger only May 6 2024; catch-up (donation 5.2%)
  and a re-attachment on May 31 at A 31.8k (a ramp down while attached).
- Steadier, a little less TRD, ~3.3 points less yield than -gf23 over the 18 months: the shortfall spread over the
  quiet stretches (lower fees and locking). Both changes at once (the free level and the schedule).
- Charts: ge23-price-scale.png, ge23-pps-redemption.png (-gf23 overlaid), trd-3way.png.

## Full chain -ga189 (chain A + event-driven, free level 1/6): stopped in Dec 2020 (2026-12-29)

From 2020-01 event-driven (WF_EVENT_FROM, forced re-decisions after 182 days), A floor, 273-day windows, re-attachment
follow-up, pg5a / pg3d. To Nov 16 2020 it led -gs189 by +1.1 points (value per unit in BTC, both from the same start;
walkforward/chain_compare_ga.py): the March 2020 crash met the Feb re-attachment pick (A 39.5k, 74 bp, RPF 0.38/0.81)
with the scale 13% above the price (-gs189: 57%), redemption -0.4% vs -19%, no catch-down needed; the May pick (A 59k,
RPF 0.38/0.46) stayed attached to Nov 16. The forced re-decision (cut Nov 16, switch Nov 24; attached, A 53k, 151 bp,
RPF 0.35/0.56) then lagged the December breakout: -15% by Dec 22, -32% by Jan 2 2021; the catch-up was held at A >=
53k by the floor while the price does not return to the scale's ~$19.5k until mid-2022 (-gs189's A 5k tracked Q4
2020). Stopped (user: a fail); rerun with the attached free level at 10% (pg5b) as -gb189.

## The storm RPF decides whether a pool follows a sharp move (March 2020 in -gs189 / -ga189 / -gb189)

On the March 12-13 2020 crash the three chains' picks: -ga189 (A 39.5k, 74 bp, RPF 0.38 / storm 0.81) moved the scale
$7,909 -> $5,467 within the day (scale/price 1.130, then 0.915 on Mar 14; hourly peak TRD 10.4%, redemption -0.4%);
-gs189 (A 18.5k, 177 bp, 0.59 / 0.95) 1.574, peak TRD 34.8%; -gb189 (A 63.9k, 142 bp, 0.48 / 0.97) 1.468, peak TRD
42.4%. All three reached a debt ratio ~0.53 (the wipe line 0.56). Not a stored cushion: the headroom above the LP floor
on Mar 12 was 0.078% (-ga189) vs 0.331% (-gb189); the crash itself raised the virtual price 2-4% in two days in all
three (walkforward/chain_headroom.py). -ga189 spent that crash income on re-pegs (headroom -> ~0), -gb189's storm RPF
0.97 locked it into the floor. A storm RPF near 1 bets on reversal ("bank the fees, don't chase"): it froze the pool
in March 2020, June 2023 (0.97) and early 2024 (0.81); chasing also earned more here (+12.2% vs +10.4% by Mar 31).
Candidate knob: cap the storm RPF (~0.85).

## hold_up decides whether an attached pick follows a calm rally (2026-12-30)

The hold-and-release driver holds upward re-pegs until the oracle is hold_up above the scale (unless the regime is hot).
Picks with hold_up ~1% followed their rallies (-gb189 Nov 2020: Q1 2021 $19k -> $63k within 1.3%; -gs189 Jan 2021; -gs189
Jul 2024: +75% to $100k within 0.5%); picks with hold_up 10-17.5% lagged every calm rally of 5%+ and fired the 5%
trigger (-gb189 May 2021 16.6%, Oct 2021 15.0%, Dec 2021 15.1%, Jan 2022 10.3%, Mar 2022 17.5% - the last at RPF
0.10 / 0.10; -gs189 Sep 2021 10.1%). Exception: -ga189's Nov 2020 pick (hold_up 1.1%) lagged with very slow price EMAs
(16.7 h / 82 h half-lives). The searches like a high hold_up (holding re-pegs saves money in F4's choppy paths), but
with the walk-forward's 5% trigger a hold_up above it all but guarantees a detachment in any calm rally. In hot regimes
the hold is released, which is where the storm RPF matters (the crashes). Candidate knob, ahead of the storm-RPF cap:
cap hold_up below the trigger (~3-4%). walkforward/pick_holds.py lists the picks' hold and driver settings.

## The stop objective on -gb189's hard decisions (2026-12-30)

walkforward/rerank_stop.py: each decision's 10 best distinct search settings, the pick, the pick without donation,
without donation at RPF 0.3 / 0.5, and the settings before (hold), re-run on 2,000 of its pick paths with the
stop-growth evaluator; ranked by the decision's objective and its stop version (results/rerank-stop-gb189.txt).
- Catch-ups 2021 (m9 Aug 4, m11 Oct 22): the ranking flips - hold 14th -> 1st, no donation at RPF 0.3 13th -> 2nd, the
  chain's chase (RPF 0.10, donation 0-1.45%) 2nd -> 7th / 4th -> 13th. Over its own ~50-80 day life the chase earns
  0.5-1.7%/yr and loses on 1 path in 6 (q16.7 -2.7 / -4.4%/yr): the net floor over the life charges it 11-16 points
  (walkforward/rerank_terms.py); holding earns 6-10%/yr; its extra not-caught-up penalty is 4-16 points.
- Catch-ups 2023 (m23 Jan 25, m25 Apr 2): no change - the 6% donation chase stays first. Waiting leaves 46-60% of the
  paths not caught up vs ~31% (2 points per 1%, no free level when detached: 60-120 points) and a peak-TRD term; the
  chase's own-life yield is -11.5%/yr. In 2023 the not-caught-up penalty drives the donation, not the yield horizon.
- Re-attachments (m10, m16, m24, m26): the same top picks (at most an adjacent swap). Lives ~28-33 days in 2021-22
  (every path triggers within a month), ~155-160 days in 2023.
- Real tape (walkforward/hold_vs_chase.py, from the day after the switch): Oct 23 - Dec 15 2021 hold +2.45% vs the
  chase +1.49% (end gap -4.8% vs -3.3%); Aug 5 - Oct 5 2021 hold +1.00% vs -0.14% but it ends 23.6% below the price
  vs 13.1% (redemption -3.0% vs -0.7%): the state handed to the next decision is worse.
- How "caught up" is measured (walkforward/caught_up.py on the same runs): G90 > 3% (the lowest daily-mean gap in months
  6-9, under the catch-up settings kept the whole window) vs the trigger (the price back within 2% for 3 days, or 5%
  past the scale, within 182 days). They agree: only 2-8% of paths reach the price and drift off again by months 6-9.
  Jan 25 2023: chase 31.5% not caught up / 65.5% reached (38.9% within 30 days); hold 60.3% / 45.5% (27.4%). Apr 2
  2023 alike. Oct 22 2021: chase 8.3% / 87.6%, hold 16.4% / 79.7%. In 2023 F4 has the price never coming back within 6
  months on ~half the paths unless the pool chases; at 2 points per 1% the 20-30 point difference outweighs the
  chase's cost (~3% of value over its life in the forecast, ~2% each on the real tape, where both came back by
  themselves, Mar 8 and May 27).
- The not-caught-up paths never come back at all (walkforward/never_back.py, Jan 25 and Apr 2 2023): a median 100% of
  days 5%+ off from day 7, 87-91% of them off every single day, the closest gap in months 6-9 a median 40-48% (log),
  the price above the scale on ~100% - runaway rallies (the price ~1.5-1.6x the scale). The paths that come back do so
  early (median day 20-28) and stay. Hold: 54.5-55.5% runaway, chase 34.2-34.5%: the chase rescues the middle band of
  ~20% of paths, at ~3% of value. The real tape was a come-back path both times (after ~6 and ~8 weeks).
- Why attached decisions keep A high (walkforward/rerank_a.py, results/rerank-a-gb189.txt; the re-attachments of Oct 9
  2022, Mar 16 and Jun 4 2023, the pick with A alone replaced): from an attached start F4 has few runaways at A ~100k
  (1.5-2.2% of paths; P(G90 > 5%) 9-12%, mostly partial lags). Lower A is far easier to keep - P(G90) 5-7% at 70k,
  3.5-4.4% at 50k, 1.3-2.1% at 30k, ~0.2% at 15k; peak TRD q90 25-28% -> 17-20% -> 10-13% -> 0.5-2% - but the yield
  goes with it: net over 9 months 4.4-5.4% at ~100k, 2.4-3.0% at 70k, 1.0-1.4% at 50k, ~0% at 30k, slightly negative
  at 15k. With the first 10% free, high A pays 0-4 points for its risk and keeps 4-5 points of yield. The searches'
  own re-tuned low-A settings (A 30-38k) either earn little or, tuned to earn (Jun 2023: 54 bp, net 4.45%), are
  caught up no more often (13%). Jan 2022 (volatile): A 70k ~ the pick. The real Mar 2023 lag was the delay: the
  rally (Mar 13-18, $20.4k -> $27.4k) came between the cut (Mar 8) and the switch (Mar 16) on the catch-up settings;
  the re-attachment pick took over a pool already 6.7% behind.
- Does F4 detach less than reality? (walkforward/detach_calib.py: the picks of six -gb189 attached decisions on their
  pick paths vs the real trigger day). 2021-22 (Oct 5 2021, Jan 19 and Mar 7 2022): F4 median day 14-16, ~80% within
  30 days; real 9-12 days (F4's P by then 28-41%) - a little faster than forecast. 2023: F4 2% within 30 days, 34-40%
  within 182 (Mar 16, Jun 4) - real 9 and 22 days (F4's P by then 0% and 1%); Oct 9 2022: real 100 days (26%). Three
  of six real detachments came on day 9, the earliest the trigger allows (day 7 + 3 snapshots): the move came during
  the 8-day delay or the A ramp week, which the forecast (attached at the switch) never sees. Neither metric sees what
  the following catch-up spends (the full window keeps the pick's own settings after detaching; base stop ends there);
  with the A floor that cost depends on the A picked now. Candidate: charge each path's stop state (e.g. the TRD at
  the stop, which re-pegging realises and which grows with A), or a 1-day switch for the delay part.

## Max pain for re-attachment scoring (user idea, 2026-12-30)

patches/harness-yb-pain.patch (evaluator build-pain, code copy yb-dd4): on each forecast path the chain runs with fixed
policies - after each detachment trigger (+ 8-day delay) the catch-up at 6% donation, RPF 0.10 calm and storm,
hold_up 1% (A, fee and the rest kept) until back within 2% (+ delay), then the settings again. Validated on the real
tape (walkforward/pain_validate.py, the Mar 16 2023 re-attachment settings): pain off - 33 metrics identical; pain on
- the switches on the trigger rule's days (catch-up Apr 2, back Jun 18, catch-up Nov 3 2023 that never ends in the
runaway Q4 2023 - 2026 rally); the first catch-up -1.98% (the chain's real Apr 2023 catch-up -2.13%).
Re-scoring four re-attachments (results/rerank-pain-gb189.txt vs rerank-a-gb189.txt): the high-A picks stay first.
Pain costs the picks 1.5-2 points of net 9-month yield (Oct 2022 5.42 -> 3.67%, Mar 2023 4.37 -> 2.48%, Jun 2023 4.61
-> 3.05%; 0.6-0.85 catch-ups per path over 9 months, ~30 days in pain) and lowers their not-caught-up share (the
pain chase brings them back: 9.2 -> 5.9%, 11.9 -> 8.4%), while A 30-50k earns ~0-1% with or without it; Mar 2023 even
flips from A 70k ahead (-1.67 vs -3.08) to the pick ahead (-2.67 vs -3.87). F4's detachment rate decides it: 2% of
paths detach within a month in 2023 vs 9 and 22 days on the real tape.

## Why -gt23's Jan 2023 pick lagged the January rally that -gs189's followed (2026-12-30)

walkforward/replay_jan23.py: January 2023 on the real tape from the same state (-gs189's end 2022), -gt23's pick (A 60k,
188 bp, RPF 0.10 / 0.24, trend gate 0.0028, donation 0.9%) with -gs189's settings swapped in one or more at a time.
Both started with ~no headroom (vp / lp_xcp_profit - 1 ~0.02-0.06%). Gap on Jan 26 / fundamental over January: the
pick -11.4% / -1.66%; with -gs189's A -13.4%, RPF -14.1%, trend gate -9.0%, A + RPF -14.2%, donation 3.23% -2.8% /
-2.49%; A + RPF + trend gate +0.4% / +0.62%; -gs189's pick -1.1% / -0.06%, at A 60k +0.2% / -1.71%, with donation 0.9%
-1.1% / +0.37%. High storm RPF (0.91) with a low trend gate (0.0012) follows as a pair: the storm keeps the jump's
fee income as headroom (-gs189's rose to 0.2-0.36% after Jan 13) and the low gate spends it on re-pegs as the trend
shows; A is not the reason. The ramp 96.4k -> 60k while 17% above the price cost ~1.7 points in January (a one-off
of starting -gt23 from -gs189's high-A state).
- How much cheaper is a lower A to catch up with? (walkforward/replay_a.py: -gt23's Jan 18 2023 catch-up - A 6.0k, 24 bp,
  RPF 0.10 / 0.40, donation 1.2%, from 6% below - re-run to Mar 8 with A alone replaced, ramped from the pool's 60k):
  A 6k back within 2% by Jan 30, fundamental -1.65%; 10k Feb 2, -1.65%; 20k Feb 14, -1.45%; 40k Feb 12, -0.79%; 60k (no
  ramp) Feb 12, -0.35%. Below ~10k A no longer matters; the 10x ramp-down bought re-attachment two weeks early for ~1.3
  points - and the Feb 10-13 dip brought even the unramped pool back by Feb 12.
- -gt23's losses Jan 2 - Apr 29 2023 (fundamental -6.75%; -gs189 +3.17%, -ge23 +1.43%, -gf23 +2.28%), by segment
  (walkforward/replay_seg.py: each segment re-run as chosen, with A held at the carried A, and with no donation; points):
  Jan 1-18, A 96.4k -> 60k with the pool 17% above: -1.78% (ramp -1.34, donation -0.09, rest -0.36); Jan 18-31, 60k ->
  6k from 6-10% below: -1.60% (ramp -1.47); Jan 31 - Mar 16, 6k -> 18.7k attached: +0.52% (ramp +1.27, donation -0.26,
  rest -0.49); Mar 16 - Apr 30, 18.7k -> 5k from 15-20% below: -4.17% (ramp -3.30, donation -1.07, rest +0.21).
  Ramp-downs while off the price ~6.1 points (growing with the gap), the ramp-up while attached +1.3, donations ~1.4.
  Held A the Mar-Apr catch-up would have stayed 15-20% behind to May-June: the ramp bought 1-2 months for 3.3 points.
  With or without the A floor the cost of catching up lands somewhere (ramps, 6% donations, or months stranded); ramps
  are cheap while attached - keep A low, or lower it while still on the price.

## F4 v18.9 calibration on prices alone (2026-12-30)

walkforward/f4_calib.py: at each cut, 200 continuations conditioned as the walk-forward conditions them, and the real
path; the real value's percentile among them (calibrated: mean 50%, 10% / 10% outside 10-90%).
- 87 monthly cuts 2019-01 - 2026-03, 9-month windows (results/f4-calib-v18.9-monthly.txt): nearly calibrated on average
  - fast moves a little rare (1-day 5%+ moves 1.14x, 3-day 10%+ rises 1.18x, falls 1.24x the forecast count; mean
  percentiles 61-66%), volatility a little low (63%, 14% above the 90th), F4's daily returns too fat-tailed (kurtosis
  4.7 vs real 3.0: fewer, bigger jumps). Strongly regime-dependent: too calm in the post-bear recoveries (2019 cuts:
  vol 87%, counts ~80%; 2023: 1-day moves 77%, 30-day rise 79%) and in 2022, too violent in 2024-2025 (14-45%).
- The chains' 37 real re-attachment cuts 2020-2026, 90-day windows (results/f4-calib-v18.9-reattach90.txt): calibrated
  except the early-2023 ones - Jan 15, Jan 27, Jan 30, Mar 6, Mar 8 2023 all at the 94-100th percentile for the
  largest 3- and 14-day rise, the rise from a running low, 3-day 10% rallies, 1-day 5% moves and volatility (F4 gave
  ~0-5% to what followed) - and Jan / Feb 2020 (85-100th). Where the chains' 2023 detachments came from: F4 carries a
  calm post-bear state forward and misses the recovery's rallies; 2024-25 cuts sit at the 10-30th.

## Test -gt23: -gs189's rules + event-driven, 9-month searches, 1-day switch, no A floor, A <= 60k (2026-12-30)

Code copy yb-dd4 (3e2f845, walkforward/launch_gt23.sh), 2023 - H1 2024 from -gs189's end-2022 state; 9 re-decisions.
Jan 2 2023 - Jun 30 2024 (walkforward/chain_compare_23.py; same start for all four):

| chain | fundamental | redemption | largest gap | days 5%+ off | mean / max TRD |
|---|---|---|---|---|---|
| -gt23 | -10.01% | -4.11% | 24.2% | 20.5% | 0.43% / 6.2% |
| -gs189 | -2.82% | +3.19% | 28.8% | 29.5% | 1.23% / 11.3% |
| -ge23 | +5.60% | +12.15% | 22.2% | 16.5% | 0.79% / 9.8% |
| -gf23 | +8.85% | +15.60% | 21.8% | 18.2% | 0.81% / 9.5% |

- Decisions: Jan 1 A 60k (cap), RPF 0.10 / 0.24, lagged the Jan rally (trend gate 0.0028; replay_jan23.py); Jan 18
  catch-up A 6.0k back by Jan 30; Jan 31 A 18.7k lagged the Mar 13-18 rally (trend gate 0.0100); Mar 16 catch-up A 5k
  back by Apr 29; Apr 30 A 6.3k, RPF 0.60 / 0.97 held 182 days; Oct 29 A 22.5k followed the Q4 2023 rally, detached Jan
  15 2024 (+12%, the post-ETF drop); Jan 16 catch-up A 59.9k back Feb 1; Feb 2 A 56.6k detached Feb 12; Feb 13 catch-up
  A 5.75k back Mar 20 (-4.4 points); Mar 21 A 55k, RPF 0.33 / 0.92 to Jul.
- ~6 points went to the early-2023 ramp-downs (replay_seg.py), ~4.4 to the Feb-Mar 2024 one; the low-A stretches
  (6-22k) stayed attached through H2 2023 incl. Q4 but earned ~nothing. Lowest TRD, worst value: not for the full
  chain as is. The A-floor variants from -gs189's state (-gf23, -ge23) did best here - attached at ~100k when Q4 came.

## Earlier triggers (2026-12-31)

On -gs189's real daily gaps 2020-2026 (33 excursions reaching today's trigger, 5% at 3 daily snapshots; the gap is
nearly all-or-nothing): lower daily thresholds barely move the trigger - 3% x 3 snapshots fires the same day in 20 of
33 (mean 0.5 days earlier, gap then 8.6% vs 8.3%), 2% x 3 a day earlier (7.7%); one snapshot at 5% ~2 days earlier
(6.3%, excursions firing 7.6 / yr vs 4.7). Hourly (walkforward/hourly_trigger.py: the settings in force re-run on the
real tape with hourly snapshots; results/hourly-trigger-gs189.txt): 3% held 6 h fires 3.0 days earlier (median; 1.8 -
8.7, earlier in all 33) at a 5.0% gap (median); 2% x 12 h 3.2 days at 3.6%; 5% x 6 h 2.1 days at 6.7%. False starts
(episodes the daily rule never reaches) not counted yet; the daily 3% x 1 count suggests ~2-3x more re-decisions.

## Test -gk23: -gf23 exactly with a 1-day switch (2026-12-31)

walkforward/launch_gk23.sh. Jan 2 2023 - Jun 30 2024 (fundamental / redemption; largest gap; days 5%+ off; mean / max
TRD): -gk23 -3.21% / -22.04%; 53.2%; 62.6%; 10.1% / 37.1% - vs -gf23 +8.85% / +15.60%; 21.8%; 18.2%; 0.8% / 9.5%.
- H1 2023 better than -gf23 (earlier, lighter catch-ups: back by May 12 at -1.28% vs May 27 at -1.96%; fundamental
  +2.93% vs +1.38% at Jun 30) but its May 13 re-attachment (A 99.4k, RPF 0.41 / 0.70, slow EMA 34 h, hot_k 3.4) lagged
  the Jun 22 jump (-11% at the vote; triggers are blocked in a half-year's last 15 days) -> Jul 1 catch-up (6%
  donation) back Jul 21 -> Jul 22 re-attachment A 99.7k, RPF 0.50 / 0.51 held Aug - Oct but lagged the Oct 23
  breakout (-gf23's July pick, RPF 0.29 / 0.47, tracked Q4 within 1%) -> Oct 27 and Jan 2024 catch-ups at the A floor
  never caught up (-25% Dec 31, -53% Mar 14 2024, -40% Jun 30).
- Even with -gf23 through Oct 20 2023. The A-floor rule set's outcome hinges on whether the pick in force when a
  runaway starts follows it: +15.6% or -22% redemption from the same start. Not the 1-day switch as such.

## F4 v18.9 event timing; is "attached at least once in month 3" forecastable? (2026-12-31)

User idea: an attached-decision check "at least one moment attached 3 months after the decision" with forced re-scans
every 3 months - if F4 gets timing right. walkforward/f4_timing.py (results/f4-timing-v18.9.txt), 87 monthly cuts
2019-01 - 2026-03, 200 continuations each, prices only; "st07" / "st15" a pool-like sticky scale (follows at most
0.7% / 1.5% a day while within 5%, creeps 0.1% / 0.2% a day once off; st07 reproduces -gj23's held Jan 2024 pick:
-35% mid-March, back mid-September 2024).
- F4 spreads events over the whole window, not late: event counts by quarter within ~10% of each other. But its first
  quarter is ~10% calmer than reality relative to later ones (real / F4: 3-day-EMA triggers 1.19 / 1.08 / 1.07, 15%
  falls in 14 days 1.22 / 1.18 / 1.13, 5% days 1.19 / 1.13 / 1.11; 15% rises 0.98 / 0.87 / 0.88), and the first
  fall / fast move comes later in F4 (medians: 3-day-EMA trigger 40 vs real 31 days, 15% fall 59 vs 37; real first
  events below F4's 10th percentile in 14-20% of cuts, above the 90th in 2-6%). Rallies' timing fine (38 vs 32).
- Not attached in month 3 (days 61-91): F4 under-predicts it - st07 30.6 expected vs 41 real of 87 cuts, st15 17.8 vs
  31 - and has no skill telling the cuts apart (Brier skill -0.02 / -0.04); its low forecasts miss most (F4 7-19% ->
  real 24-41%). Months 6-9 (days 183-273, G90's window): calibrated (st07 42.2 vs 38, st15 24.2 vs 22) with skill
  +0.16 / +0.19. Worst in the post-bear recoveries (2023 cuts: F4 18% vs real 50% off in month 3; 2021 46% vs 75%).
- So a month-3 check on F4 as is would be lenient (real failures 1.3-1.7x F4's) and noisy; months 6-9 is the window
  F4 forecasts. Cuts overlap (a real event sits in 3 cuts' windows): ~30 independent cuts.
- Dispersion (section 4): F4's [16.7-83.3%] band of the first-event day is wide (3-day-EMA trigger 15-95 days, 15%
  fall 19-134, 15% rise 13-80, sticky st07 first 5% off 3-22) and about the right width - the real value inside it in
  60-78% of cuts (calibrated 67%) - but shifted late: real below F4's band in 17-25% of cuts, above in 3-13% (15%
  rises 22% / 18%: a little narrow both ways). Returns (days from a detachment within days 1-91 to back within 3%):
  st07 F4 band 2-50 days, real inside 70% / below 13% / above 17% (calibrated); st15 2-28 days, real above 26%
  (returns slower than F4 says for the more agile pool). So F4 is not too narrow in time; the month-3 shortfall comes
  from detachments a little earlier / more often early and, for agile pools, slower returns.
- Real chains for scale (daily gaps, every start day): never within 5% in days 61-91 for 7.9% of start days (-gf23,
  2023 - H1 2024), 8.6% (-ge23), 11.3% (-gs189 same span; 8.0% over 2020-2026: by year 0 / 9 / 9 / 14 / 0 / 0 / 29%),
  7.1% (-gb189 2020 - Sep 2022). Working chains, catch-ups included, fail a month-3 check about 1 quarter in 12.
  User question (free level for a month-3 check): 1/6 on F4 is ~22-28% real for held settings (1.3-1.7x), looser than
  any working chain; 10% ~13-17%, 5% ~7-8%. Untested: no harness metric for a days 61-91 window yet.

## Test -gw23 queued: 3-month windows, month-3 check (2026-12-31)

User: "a test run ... with your proposed values, A floor, A=100k max, 3-month windows, event-driven, at least once in
3 months recheck if nothing happened, 1 day for decision". patches/harness-yb-tail-days.patch: pool.tail_days, the tail
metrics (T90 / G90) over the run's last N days (90 unless set); build-tail (BUILD_SUFFIX=-tail) identical to build-pain
on all 39 metrics with it unset; with 30 on a 91-day window only the tail metrics change (-gj23's Jan 2024 pick held:
G90 over days 61-91 0.276 log = 24% off, vs 0.001 over days 2-91). WF_TAIL_DAYS -> the wf spec's "tail_days" ->
pool.tail_days (evaluate.with_stop). walkforward/launch_gw23.sh (code copy yb-dd5): WF_FIT_DAYS = WF_MID_FIT_DAYS = 91,
WF_TAIL_DAYS=30, pg5b (free level 10%) / pg3d, WF_EVENT_FROM=2023-01, WF_FORCE_DAYS=91, 1-day switch, A floor,
A <= 100k; queued after -gu23. The triggers unchanged (5% x 3 days off, 2% x 3 days back); 5% is the check's bar.

## Test -gj23 done: -gk23 with A <= 60k (2026-12-31 13:04 UTC)

Jan 2 2023 - Jun 30 2024 (fundamental / redemption; largest gap; days 5%+ off; mean / max TRD): -gj23 -1.22% /
+5.26%; 32.8%; 23.3%; 1.3% / 15.5% - between -gs189 (-2.82% / +3.19%) and -ge23 (+5.60% / +12.15%); -gf23 +8.85% /
+15.60%, -gk23 -3.21% / -22.04%.
- 2023: followed the Mar 2023 rally (A 57k catch-up) and the whole Q4 2023 rally (Sep 18 pick A 59k, RPF 0.37 / 0.80,
  trend gate 0.0015) that stranded -gk23; Dec 31 2023 +1.65% / +8.31%, earning ~2 points less than the 100k chains.
- H1 2024: the Jan 1 pick (A 56.6k, RPF 0.28 / 0.70, trend gate 0.0068, EMAs 13.8 h / 65.6 h) lagged the Feb rally
  (F4 expected it: run-up 42nd percentile; the objective accepted lagging on 9.3% of paths under the 1/6 free level);
  Feb 16 catch-up (A 59.5k floor-capped, RPF 0.10, 6% donation) still 32.8% behind Mar 14, back by May 5 on the
  pullback; May 6 re-attachment A 52.4k, RPF 0.49 / 0.75, +0.4% at Jun 30. H1 2024 cost ~2.9 points of fundamental.

## Catch-ups re-scored: TRD-adjusted yield vs the re-peg weight (2026-12-31)

walkforward/rerank_catchup.py (results/rerank-catchup-23.txt): 9 catch-ups (-gk23 Jul 1 / Oct 27 / Mar 22 2023, -gv23 Mar 14
/ Jul 1 2023, -gj23 Jul 1 2023 / Feb 16 2024, -gf23 Mar 20 / Apr 6 2023); the finalists, live and the search's best per
donation band on 2000 pick paths; V(k, lam) = V - k x mean TRD + (2 - lam) x P(not back within 3% in months 6-9).
- The TRD weight barely moves the picks: on F4 chasing lowers the mean TRD (chase ~2-3%, fee route ~5-7%), so k pushes,
  if anything, toward chasing. The re-peg weight lam is what decides: at lam 0.5 (k 0) 8 of 9 pick less donation.
- Real tape, chain pick vs the lam 0.5 pick (back within 2% day; fundamental value change at day 120):
  -gk23 Jul 1 23: 6.0% d20 -1.34% vs 0.1% d35 +0.38%;  -gj23 Jul 1 23: 5.8% d19 -1.41% vs 0.6% d26 -0.52%;
  -gk23 Mar 22 23: 3.8% d51 -1.85% vs 1.6% d52 -1.69%;  -gf23 Mar 20 23: 1.7% d80 -0.69% vs 0.5% d85 +1.02%;
  -gf23 Apr 6 23: 6.0% d51 -3.15% vs 3.7% d59 -2.51%;  -gv23 Jul 1 23: both ~0% d26;  -gk23 Oct 27 23: same pick, not
  back by d150 (A floor); deep gaps: -gv23 Mar 14 23: 5.8% d95 -3.31% vs 1.1% not back by d150 -0.35% (mean gap 19% vs
  13%); -gj23 Feb 16 24: 6.0% d79 -3.68% vs 0.5% not back +0.44% (mean gap 24% vs 14%).
  Fundamental at day 120 better in 8 of 8 differing cases (+0.1 to +4.1, ~+12 points summed); back 0-15 days later in
  the moderate gaps, not back at all in the two deep ones.

## Test -gx23 queued after -gw23 (2026-12-31)

User: "yes do that next test also". -gw23 with catch-ups scored at re-peg weight 0.5 (OBJ_SPECS pg3d-l05; the same weight
scales the peak-TRD term, which rarely binds) and re-checked: WF_RECHECK=5:30 - in the event-driven chain a catch-up
segment that no trigger or forced re-decision ended first is re-decided 5 days after its switch (on the regular
objective if back within the re-attach band, else the detached one on its side), and a catch-up a re-check started every
30 days while detached. Mock-tested (walkforward/test_recheck.py: re-check day 5, then day 30, a re-attach trigger
first, then forced every 91 days). Code copy yb-dd6, build-tail, launch_gx23.sh.
The day-5 re-check replays at the chains' own weight 2 (all three still chasing at generation 61: -gv23 Mar 19 2023
6.0%, -gk23 Nov 1 2023 2.3%, -gj23 Feb 21 2024 6.0%) - a re-check changes the answer only with the lighter weight.
- Day-5 re-check replays done (results/recheck-rc{v,k,j}-23.log), at the chains' weight 2: the same catch-up again
  (-gv23 Mar 19 2023: 6.00% vs 5.78%; -gk23 Nov 1 2023: 2.20% vs 1.57%; -gj23 Feb 21 2024: 5.98% vs 6.00%), back on the
  same day (Jun 14 2023; May 2 vs May 3 2024; -gk23 not by Dec 31 2023), fundamental within 0.5 points (-0.36, -0.13,
  +0.25 at the end). With weight 2 a re-check changes nothing; -gx23 tests it with weight 0.5.

## F4 v18.9 after sharp moves (2026-12-31)

walkforward/f4_bounce.py (results/f4-bounce-v18.9.txt): 44 cuts, the first day of every 15%+ move within 14 days
2019-2026 (25 rallies, 19 falls), 200 continuations, 90 days. The return to the move's start level (within 5%) in 90
days is about calibrated with skill (rallies F4 10.0 vs real 12 of 25, falls 12.7 vs 14 of 19; Brier skill +0.22 to
+0.30) - F4 is not blind to bounces; the three day-5 re-check cases had none, and F4 gave 15-28%. The shapes are too
central: after falls V-recoveries above F4's 90th percentile in 21% of cuts (FTX Nov 2022, SVB Mar 2023, Jan 2024);
after rallies bimodal - 20% held (give-back below F4's 10th: Jan / Mar / Oct 2023, Nov 2024) and several full
reversals; the next 30 days' rise above F4's 90th in 32% of rallies. Added with the timing results as an addendum to
the F4 agent's FORECAST_CALIBRATION.md (kit scripts forecast_timing.py / forecast_bounce.py, reproduce the cluster).

## F4 v19.0 checked (2026-12-31)

The F4 agent's v19.0 (container repo ea131fe, "calibrate walk-forward timing/kurtosis/bounce & 1.5-1.9x speedup")
frozen as synth/f4_frozen/f4_v19_0.py (synont_v19_0.py verbatim, sha256 d6d07556...). Our checks, same cuts as v18.9
(results/f4-calib-v19.0-monthly.txt, -reattach90.txt, f4-timing-v19.0.txt, f4-bounce-v19.0.txt):
| | v18.9 | v19.0 |
|---|---|---|
| vol, mean percentile (>90th) | 63% (14%) | 53% (6%) |
| kurtosis, F4 median (real 2.98) | 4.73 | 3.84 |
| real / F4 counts: 5% days, 3-day 10% rises / falls | 1.14, 1.18, 1.24 | 1.00, 1.04, 1.09 |
| timing real / F4 by quarter, 3-day-EMA trigger | 1.19 / 1.08 / 1.07 | 1.03 / 0.98 / 0.99 |
| timing, 15% falls / 5% days | 1.22-1.13 / 1.19-1.11 | 1.04-1.03 / 1.00-1.01 |
| timing, 15% rises | 0.98 / 0.87 / 0.88 | 0.84 / 0.80 / 0.82 (over-forecast, first one too early: median 24 vs real 38 days) |
| not attached in month 3, F4 vs real of 87 (st07 / st15) | 30.6 / 17.8 vs 41 / 31 | 33.2 / 20.7 vs 41 / 31; skill +0.05 / +0.02 |
| months 6-9 (st07 / st15) | 42.2 / 24.2 vs 38 / 22 | 43.2 / 25.8 vs 38 / 22 |
| after rallies: give-back below F4's 10th / follow-through above 90th | 20% / 32% | 8% / 4% |
| after falls: give-back above F4's 90th | 21% | 5% |
| back to the start level in 90 days, rallies / falls | 10.0 vs 12 / 12.7 vs 14 | 9.4 vs 12 / 14.4 vs 14 |
Still off: early-2023 post-bear rallies (14-day rise at the 95-97th percentile on the Jan-Mar 2023 re-attachment cuts),
2025 cuts too violent (vol 31%, 14-day rise 12%), 15% rallies over-forecast by ~20%, month 3 still under-forecast
(1.2-1.5x) with little skill, further falls after a fall a little under-forecast (median 0.04 vs real 0.10).

## Test -gv23 done: -gk23 with an hourly trigger and withdrawal (2026-12-31 23:52 UTC)

Jan 2 2023 - Jun 30 2024 (fundamental / redemption; largest gap; days 5%+ off; mean / max TRD): -gv23 +4.21% / +10.66%;
25.9%; 25.6%; 1.4% / 12.5% - third after -gf23 (+8.85 / +15.60) and -ge23 (+5.60 / +12.15); -gk23 (the same rules on
the daily trigger) -3.21 / -22.04.
- 2023: a false start in Feb (-0.23); March: its Feb 26 re-attachment followed the SVB dip down and the V-rebound left
  it 22-26% behind (the trigger fired at 4.6% but the gap grew to 11% by the 1-day switch); the catch-up at the A floor
  took to Jun 15 (-2.88). Q4 2023: the Oct 25 trigger withdrawn (back at the switch), followed the breakout within 1%;
  Dec 5 jump caught at 3%, back in 8 days.
- H1 2024 +3.8 points (-gf23 +4.8, -ge23 +3.6, -gs189 -4.9, -gj23 -2.9): the Jan 1 pick (A 99.6k, RPF 0.39 / 0.65)
  followed the first leg ($42k -> $52k) within 0.7% earning +1.85%; the trigger fired at 3% on Feb 28 at the second
  leg; the catch-up (A 99.99k, RPF 0.10 / 0.87, 5.95% donation) kept within 7.9% (Mar 14; -gf23 11.5%, -gs189 29%)
  and earned +0.54% to Mar 16 (fees from the rally); re-attachment Mar 17 +1.34% to Jul 1; an Apr 19 trigger withdrawn.
- The hourly trigger + withdrawal works when the pick in force follows (Q4 2023, 2024); it can't undo a pick that
  follows a dip down into a V (March 2023).

## F4 v19.1 checked (2027-01-01)

Container cacb2a7, frozen as synth/f4_frozen/f4_v19_1.py (synont_v19_1.py, sha256 90d46f49...). Results
f4-calib-v19.1-*.txt, f4-timing-v19.1.txt, f4-bounce-v19.1.txt; the comparison table v18.9 / v19.0 / v19.1 is in the F4
agent's FORECAST_CALIBRATION.md ("v19.1 re-checked"). Better: month 3 not back 38.5 / 25.9 vs real 41 / 31 (v19.0 33.2
/ 20.7) via longer detachments, 3-day rise size, follow-through after falls. Worse: falls 15-26% too big (3/14/30-day),
kurtosis 4.60 (v19.0 3.84, real 2.98), fast 1-day-EMA detachments 1.5x too many and early, months 6-9 "not back"
over-forecast a little. Unchanged: 15% rallies ~20% too many, early 2023 in the tail, 2025 too violent.
- Correction (2027-01-01): by percentile (the calibration test) v19.1's falls and kurtosis are only mildly shifted
  (largest 3/14/30-day fall 41/46/45%, max drawdown 47%, kurtosis 41% with 10/10 tails; v19.0 45/50/50/52%, 44%) - the
  "15-26% too big" came from medians across cuts and overstated it. The clear regressions: fast (1-day-follower)
  detachments 1.5x too many (real/F4 0.66), months 6-9 "not back" a little over-forecast. Written up for the F4 agent
  in yb_checks/V19_1_REVIEW.md (the FORECAST_CALIBRATION.md section now points to it).

## F4 v19.2 checked (2027-01-01)

Container 7aca6c7, frozen as synth/f4_frozen/f4_v19_2.py (synont_v19_2.py). Best-balanced so far: v19.1's regressions
fixed (fast detachments real/F4 0.84, kurtosis 49% with F4 median 3.17 vs real 2.98, falls 48/52/49%, vr7 52%, 3-day
rise 52%); month 3 mostly kept (36.9 / 23.3 vs real 41 / 31; v19.0 33.2 / 20.7); give-backs: 3-day 10% moves
under-forecast again (1.15 / 1.17); still open: 15% rallies early, early 2023 (94-97th), 2025 too violent. Review for
the F4 agent: yb_checks/V19_2_REVIEW.md.

## -gu23's ramp-downs: useful? (2027-01-01)

walkforward/ramp_useful.py: each catch-up that lowered A, replayed on the real tape from the same state with A held at
the A before (everything else as picked), 30 days. Gap at the switch; back within 2% (3 days); fundamental at the next
switch, ramp vs held:
  Feb 17 2023 -2.7%  100k->10k  day 3 vs 5   -0.73 vs -0.04   (30 d: -1.24 vs -0.23)
  Mar 14 2023 -9.3%  13.7k->5k  day 9 vs 1   -0.94 vs -0.14
  Jul 1 2023  -7.6%  10.2k->5k  day 6 vs 8   -0.52 vs -0.40
  Aug 19 2023 +3.5%  50k->37k   day 4 vs 4   -0.08 vs -0.05
  Aug 30 2023 -2.2%  93k->9.3k  day 1 vs 3   +0.04 vs -0.00
  Oct 25 2023 -3.0%  91k->9.2k  day 2 vs 2   -0.15 vs -0.02   (30 d: -0.11 vs +0.15)
  Feb 29 2024 -3.0%  100k->10k  day 5 vs 6   -0.86 vs +0.13   (30 d: -0.78 vs +1.01)
  Mar 26 2024 -3.7%  99k->63k   day 4 vs 1   -0.23 vs +0.11
  Apr 24 2024 -3.5%  100k->26k  day 1 vs 1   (30 d: -0.26 vs -0.08)
Only Aug 30 2023 (2 days sooner, no cost) and Jul 1 2023 (2 days for 0.12) helped; in the rest A held got back as
fast or faster and cheaper - about 3 points at the next switches, 4 at 30 days. A ramp slows the catch-up while it runs
(Mar 14 2023: 9 days vs 1). Path effect: the Feb 17 2023 ramp left the pool at 13.7k, which made the March 2023 V
cheap (held at 13.7k it was back in a day; -gv23 at 99k took to June).

## Test -gu23 done: -gv23 with no A floor and 3-day ramps (2027-01-01 18:15 UTC)

Jan 2 2023 - Jun 30 2024: fundamental +3.85% / redemption +10.25%; days 5%+ off 7.9% (-gv23 25.6%, -ge23 16.5%, -gf23
18.2%); mean / max TRD 0.16% / 5.8% (the lowest of all runs); worst gap after the start -11% (Mar and Jun 2023); no
stretch 10%+ off (every other run had 38-84 days, -gk23 stranded). APR: whole window 2.56% (-gv23 2.80, -ge23 3.72,
-gf23 5.84); 2023 +1.95%; H1 2024 +3.78% a year (-gv23 7.72, -ge23 7.15, -gf23 9.47).
- 10 re-decisions in H1 2024 alone; catch-ups ramped 1.4-10x down and re-attachments back to ~99k (eight round trips
  since Feb 2023). walkforward/ramp_useful.py: 2 of 9 ramp-downs helped a little; with A held they got back as fast
  and ~3 points cheaper. What helped: a low standing A when the March 2023 V hit (13.7k), a low storm RPF in rallies.
- The yield given up grows with the yield on offer: fine in thin 2023, half the floor runs' rate in 2024.
Scripts: chain_compare_23.py (value / TRD), chain_apr_23.py (APR by period), chain_strand_23.py (longest detachments).

## F4 big-rally probabilities: calibrated, but not concentrated on the breakouts (2027-01-02)

walkforward/f4_rally.py (results/f4-rally-v18_9-{273,91}.txt, f4-rally-v19_2-*.txt): 87 monthly cuts, the largest
rise from a running low. 9 months: P(>=+50%) expected 69.9 / 69.1 vs real 69; +100% 43.7 / 41.8 vs 35; +150% 27.6 /
26.1 vs 21; +200% 17.7 / 16.7 vs 14 (v18.9 / v19.2) - slightly too many big 9-month rallies, skill +0.4-0.6. 3 months:
+50% 32.4 / 34.0 vs 33, +70% 17.7 / 18.8 vs 19 - calibrated, skill +0.06 / +0.16 (+50%). At the pre-breakout cuts F4
gave at least the real size 4-11% (2020 Jun-Oct, real +500-575%: P(>=+200%) 56-73%) and 4-11% (2023 Jun-Oct, real
+148-190%: P(>=+150%) 11-18% in v19.2). So the rally odds are right overall; F4 just can't tell which calm summer breaks
out (the 25-50% bin for +150% happened 0-5% of the time). v19.2 ~ v18.9 (a little more skill). The pool's protection
must come from how the objective treats the tail / detection, not from F4 flagging breakouts.

## "Stuck through the last 14 days" vs today's check, on six pre-breakout attached decisions (2027-01-02)

walkforward/attach_rerank.py (results/rerank-attach-stuck14.txt; the first pass was invalid - an old evaluate.py dropped
the wf tail_days, both checks used the whole window). 91-day windows, 1000 pick paths; finalists + best per A band.
- On F4 the new check is discriminating: ~99k picks are stuck through the last 14 days on 8-21% of paths (today's
  once-in-days-61-91 fails 3-12%); lower-A bands 0-12%.
- Winners on the real tape, today's check (10% free) vs stuck-14d (5% free), 150 days (worst gap; days 10%+ off;
  fundamental at day 150):
  -gk23 Jul 22 2023: A 100k -31.4% 56 d +3.12% vs A 98.6k -8.9% 0 d +3.14% (better, same value)
  -gw23 Aug 21 2023: A 97.5k -36.8% 87 d vs A 69.5k (storm RPF 0.94) -39.9% 87 d (no help)
  -gj23 Sep 18 2023: A 59.7k +1.8% 0 d +1.55% vs A 59.1k -14.0% 3 d +1.62% (slightly worse)
  -ge23 Dec 3 2023: same pick (+4.21%, 0 d); at 2.5% / 0% free A 99.9k -1.8% 0 d +1.81% (lower value)
  -gf23 Jan 1 2024: same pick both, A 97.4k -33.9% 94 d (the chain's own pick -12.9%)
  -gj23 Jan 1 2024: A 59.5k -34.0% 94 d +2.75% vs A 36.9k -9.6% 0 d +2.26% (better); 0% free: A 12.8k, -1.94%
  Two clear wins with no value cost, one small loss, one no help, two the same. Finalists differ by ~1 point of stuck
  share (1000 paths: about the noise), so single winners are partly luck; a search optimising the check would push
  further. Yield still dominates at 0% free in -gf23's case (the 38k / 66k candidates earn 0.3% / 4.0%).
- Its cost in calm / high-yield stretches (results/rerank-attach-stuck14-calm.txt; eight attached decisions away from
  the breakouts): at 5% free the winner is today's in 4 of 8; in the other 4 a different one (F4 APY -0.5 to -0.6 points
  in three, +0.3 in -gf23 Jul 2023), real tape at day 150: -gk23 May 13 2023 +2.01% vs +2.96% (but 0 days 5%+ off vs 45),
  -gf23 Jul 1 2023 +1.58% vs +2.05%, -gu23 Mar 7 2024 +2.92% vs +4.08% (2 vs 11 days off), -gv23 Mar 17 2024 +4.98% vs
  +5.22% - about -0.7 points where it differs (-0.35 over all 8). At 2.5% one more switch, for the better (-gv23 Jan 14
  2023: +7.32% vs +5.22%, 23 vs 89 days 10%+ off). At 0% it overshoots (A 16.5k at -gk23 May 2023: +0.00%; A 52.7k at
  -ge23 Jun 2023: -17.8%). So 5% (or 2.5%) looks right: modest cost in calm stretches, large gain before breakouts.
  Tally over all 14 decisions, fundamental at day 150 vs today's winner: 5% free -0.24 points per decision (calm -0.35,
  breakouts -0.09), strandings (10%+ off 50+ days) avoided 2, none added; 2.5% free -0.27 (adds the -gv23 Jan 2023 save,
  +2.10, but -ge23 Dec 2023 A 99.9k RPF 0.12/0.42 -2.40). Near-identical settings end very differently on the real tape
  (-gk23 May 2023: A 99.4k vs 97.1k, same RPF -> -11.7% / 45 days 5%+ off vs +4.0% / 0), so single decisions are noisy;
  the chain run is the real test.

## "Never within 2% at any point in days 78-91" (2027-01-02)

walkforward/attach_thresholds.py (results/attach-thresholds.txt, -real.txt), recounted from the 14 stored decisions.
- F4 share for the chain picks: 3.9-25.9%, median ~11% (calm early / mid 2023 4-6%; most 10-15%; -gf23 Jul 2023 17%,
  -gw23 Aug 2023 26%). Within a decision the finalists differ by 1-3 points; only a much lower A moves it 4-6 points
  (36.9k at -gj23 Jan 2024: 8.9 vs 14.5%, APY 2.5 vs 5.4%). The share mostly reads the market forecast, not the settings.
- 2% vs 5% on F4 is nearly the same event: +0.5 to +2.5 points (5.6 at -gw23 Aug 2023), median ~1.5 - attached pools
  sit ~0.1-0.3% from the price, detached ones far off. Smoothing width for a 2% threshold: 0.2% (0.5% puts a ~3% floor
  under every candidate).
- Real tape, days 78-91 after the switch: the chain pick was never within 2% at -gw23 Aug 2023 (16.8%), -gj23 Jan 2024
  (23.1%), -gv23 Jan 2023 (10.3%), -gk23 May 2023 (2.6% - the one case where 2% and 5% differ); F4 gave them 26 / 15 /
  5 / 11% (1.6 events expected over the 14, 4 seen; the 14 are partly picked for preceding breakouts, so only a hint).
- CORRECTION to the stuck-14d result above: -gk23 Jul 22 2023's stranding starts after day 91 (the Oct 23 breakout is
  day 93); on the real tape every candidate was on the price in days 78-91. So its "save" (g61c8) was luck among
  near-identical settings, not the check; likewise -gj23 Sep 2023's drift is at day ~150. Only -gj23 Jan 2024 (a
  markedly lower A) is a save attributable to a 3-month check.
- 2% check winners (pcongp, lam 2, w 0.2%) on the real tape vs today's, 150 days: at 10% free -0.09 points per decision
  (9 of 14 picks change, mostly noise-level reshuffles among near-identical finalists): save -gj23 Jan 2024 (A 36.9k,
  -9.6% / 0 d vs -34.0% / 94 d), no help at -gk23 Jul / -gw23 Aug / -gf23 Jan 2024, worse at -gj23 May 2024 (g24c11
  -18.6% / 16 d vs -5.3% / 0 d, +1.88 vs +0.54%) and -gj23 Sep 2023 (-13.8% at day 150 vs +1.8%). 5% free about the
  same (-0.10); 15%+ mostly today's winners (changes only at -gw23 Aug, -gj23 Sep, -gf23 Jul).
- Penalty 1 vs 2 per 1% (results/attach-thresholds-lam1.txt), 2% check at 10% free: the same winner in 11 of 14. At 1:
  -gk23 Jul 2023 g61c8 (real -8.9% / 0 d, but the stranding is after day 91 - luck), -gj23 May 2024 g28c2 (-5.3% / 0 d;
  a noise-level swap), and the one structural save lost - -gj23 Jan 2024 g74c7 (A 59.8k, like the two that stranded)
  instead of A 36.9k. So -gy23's pg2e keeps 2 points.

## -gw23 stopped (2027-01-02 01:29 UTC)

Stranded from the Oct 23 2023 breakout: the Aug 21 2023 re-attachment (A 99.1k, storm RPF 0.97) lagged it, the Oct 27
catch-up (A floor 99.6k, no donation) and the forced Jan 26 2024 catch-up (A 99.7k, 151 bp, no donation) never chased:
-14.6% (Oct 27) -> -29.7% (Dec 31) -> -24.9% (Jan 25) -> -52.9% at the Apr 25 2024 cut. Value from Jan 2 2023 (fundamental
/ redemption): +4.78 / +11.26% on Oct 20 2023, +6.16 / -4.82% on Dec 31, +5.92 / -0.87% on Jan 25 2024 - the best
fundamental of all runs, among the worst redemption. Stopped by the user at the Apr 26 2024 forced re-decision (search
interrupted at generation 24; nothing replayed after Apr 25). Lesson: a month-3 "once within 5%" check at 10% free lets a
~100k / high storm RPF pick into a breakout, and no-chase catch-ups then keep value but strand. -gy23 started 01:33 UTC.

## Search speed: the head's result reading (2027-01-02)

A search generation (16 settings x 2,000 paths) took ~33 s for 3-month and 9-month windows alike: blades ~5 s to start
and first results, ~10 s simulating and writing, then idle ~17 s while the head read the 2,000 result files (44 small
arrays each, ~3.7 ms of GIL-bound parsing per file; optimize.py's 32 reader threads took ~25 s for a generation, 1
thread 6.8 s, 16 processes 0.8 s). Not ceph (files visible 1-2 s after the write, 28 ms to open), not stragglers
(hosts within 6-11 s), not blade start-up (~1 s). optimize.py READERS is now a 16-process fork pool: a test generation
15 s, identical results to plain reads; -gy23 restarted on it (17-18 s per generation), -gx23's copy has it too.
Left: per path the simulation run has ~1 s of fixed start-up (1 setting 1 s, 16 settings 1-2 s on an idle blade;
~5 s under the search's load), and each generation starts a fresh process per blade (~2 s).
- Profile of one path's simulation run (prof_path.py; 16 settings, 91 days, 2 evaluators, on the head - idle-ish):
  fxopt run ~2.1-2.2 s = Python start + fxopt imports + orchestration ~0.6 s (0.4-1.8 s: the venv sits on ceph), the
  evaluator reading feed.npz / tape.npz (stored, not compressed; minizip reads 8 kB at a time) ~0.1-0.2 s, building its
  structures from the 7.9 M per-second points ~0.85 s (feed ~0.35, tape ~0.5), simulating the 16 settings ~0.47 s.
  So the simulation is ~22% of a path's run, and the same path's inputs are re-read and re-built every generation.
  Under the search's full load a path takes ~5 s (2,000 paths on 18 x 128 threads, plus other users' jobs).
- Persistent per-path sessions (persist.py, OPT_PERSIST=1; fabca69): one daemon per host and search keeps a simulator
  session per path (loaded and built once), each generation's candidates sent as a point batch (the evaluator takes
  one registered grid per session), each host's results in one bundle per generation (per-path npz files with an
  fsync each on ceph took 0.5-1.5 s a file - longer than the simulation). Tested: identical results to the
  per-generation route on 2,000 paths x 16 settings (all keys but elapsed_ms). -gy23 moved to yb-dd8 at 02:58 UTC
  (decisions to 2023-01-m1 reused; the Jan 22 catch-up searched again): generations 3 s (33 s this morning, 17 s with
  the reader fix); ~60% of each host's slots simulating. The pick (4,000 paths, once per decision) keeps the
  per-generation route. -gx23's copy (yb-dd6) has it too.

## -gy23 result (done 2027-01-02 04:15 UTC; F4 v19.2; -gu23's detection, 3-month windows, pg2e / pg3d)

12 decisions (02:58-04:15 on the persistent route). Attached picks hugged the price (RPF 0.10-0.12, A 90-100k, APY
forecasts 0.3-2.4%); catch-ups waited (no donation, A ~100k). Jan 2023: three cheap round trips (Jan 16 / 22 / 27,
Feb 19 / 24). Stranded at the SVB rally: the trigger (3% x 6 h) fired Mar 13 04:00, the 1-day switch came at -14.7%
(BTC +20% in 3 days); the catch-up (A 99,981, 58 bp, RPF 0.10/0.31, no donation; F4: 17.2% not back within 3% in
days 61-91, live 18.2%) never chased: -24% by Mar 31, -28% Jun 30, -46% Dec 31, -67% Mar 2024; five forced catch-ups
(every 91 days) all no-chase, A ~99k, RPF up to 0.60. Value from Jan 2 2023 to Jun 30 2024: fundamental +4.44%,
redemption -40.6% (-gu23 +3.85 / +10.25, -gw23 +7.60 / -24.2, -gv23 +4.21 / +10.66). Worst stranding of all runs.
Both 3-month-window runs (-gw23, -gy23) stranded the same way: on 91-day windows a catch-up sees chasing as not worth
its cost (the price often comes back by itself on F4), so A stays ~100k with no donation; -gu23 (9-month catch-up
windows, months 6-9 check) chased - low A by March 2023 - and never stranded.

## -gx23 result (done 2027-01-02 06:49 UTC; F4 v18.9; -gw23 + pg3d-l05 catch-ups + re-checks 5 / 30 days)

Stranded from Jan 24 2023 (a catch-up after the January rally, 5%+ below by Jan 23) to the end: every catch-up and
30-day re-check (19 re-decisions) chose no donation, A ~100k, storm RPF 0.97; -11% Jan 29, -22% Apr 1, -34% Nov 4,
-46% Dec 31, -67% Mar 2024. Value to Jun 30 2024: fundamental +10.56% (the highest of all runs - fees collected,
nothing spent on re-pegs), redemption -36.9%. With -gw23 and -gy23: all three 3-month-catch-up runs stranded for
good, on both F4 versions; -gu23 (9-month catch-up windows) did not.

## F4's odds of the SVB V from -gz23's Feb 22 2023 re-attachment (2027-01-02; f4_vcheck.py, f4_realbase.py)

results/f4-vcheck-gz23-2023-02-22.txt - the decision's own 2,000 continuations from the switch, against the real tape
(a fall of 18.6% by Mar 10, a 32% rebound from the low within 21 days, a 29% 3-day rise):
- F4 v19.2: P(fall >= 18.6% within 21 d) 1.4%, P(V with the real rebound) 0.1-0.2%, P(3-day rise >= 29%) 0.4%,
  >= 20% 1.5%; v18.9 ~3-4x thinner still (0.3%, 0.0-0.1%, 0.1%, 0.4%).
- Real history, 30-day windows starting in a similar realised-vol regime (46% +- 10): fall >= 18.6% in 21 d 12.6%,
  that fall then a 32% rebound 1.8%, 3-day rise >= 29% 3.8%, >= 20% 10.1% (all starts: 16.2 / 2.6 / 4.8 / 17.1%).
- So from this point F4's tails of fast 3-week moves are ~7-10x too thin on v19.2 (25-40x on v18.9). A stuck term can
  only see what the paths contain: the V was 0.1-0.4% of them, so valuing the stuck probability more barely changes
  what the search protects against here.
- Systematic check (2027-01-02, the F4 kit's forecast_tails.py, 427 weekly cuts 2018-09 - 2026-11, 100 paths each;
  results/f4-tails-v19.2-calib.txt, report F4_FAST_MOVE_TAILS.md = the kit's FAST_MOVE_TAILS.md): v19.2's fast-move
  probabilities are right on average (real / predicted 0.7-1.1) but too regime-steep - calm cuts (prior 30-day vol
  < 46%) under-forecast 3-day 20% rises x3.3, 3-day 20% falls x1.8, 15% drawdowns / 20% rallies in 3 weeks x1.4-1.5;
  volatile cuts (>= 61%) over-forecast (x0.5-0.7). CORRECTION to the "7-10x" above: that was this one point against
  regime base rates; systematically the calm-regime gap is ~1.4-3.3x.

## -gz23's SVB-rally catch-up: the 3-day ramp vs 1 day (2027-01-02; walkforward/ramp_replay.py)

The Mar 15 2023 07:00 catch-up (A 98.7k -> 10,011, 30 bp, RPF 0.10/0.33, donation 2.56%) replayed on the real tape.
3-day ramp (as run; the replay matches the monitor): gap -10.5% at the switch, -12% after 2 days, -19.7% at the ramp's
end (Mar 18); fundamental -3.18% over the ramp, ~2 of it in the last day (gap -12% -> -20%); still -14% off on Apr 13
(back only Apr 23), fundamental -4.60% by then. 1-day ramp (same settings): A at 10k by Mar 16 07:00 with the gap
-10.5% -> -8%; fundamental -1.74% at the ramp's end; the gap peaks -15.4% (Mar 18); back within ~1% by Apr 3-4;
fundamental -3.14% by Apr 13 (1.5 points better), the chain would have re-attached ~3 weeks earlier.
- Without the ramp (results/ramp-replay-gz23-svb.txt; the same catch-up with A held at 99,989, with and without its
  2.56% donation): it would have stranded - the gap -18.5% by Mar 18, -18 to -20% through April, -24 to -26% in mid
  April, still -14% on May 29 (75 days), never within 9%; fundamental only -0.4% by Apr 24 (-1.1% by late May; +0.2%
  without the donation - the donation is worth ~1 point of gap at A 100k). So the A cut is what brings it back: -5.25%
  (3-day ramp) / -3.20% (1-day) by Apr 24 against a stranding (-gy23: -21% by Oct 2023, -46% by Dec 2023). The trigger
  fired at 3% x 6 h on Mar 14 07:00; with the 1-day switch the chase started 10.5% behind.
  (The 3 / 1-day columns stop at Apr 24: their 40-day replays were reused.)
- The no-ramp catch-up held to the tape's end (results/ramp-replay-gz23-svb-hold-long.txt; hypothetical - the chain
  re-decides every 91 days): not stranded for good. With its donation (A 100k, RPF 0.10/0.33, 2.56%) back on the
  price Jul 29 2023 (day 136; fundamental -1.93% then), then attached through the Q4 2023 rally (-0.2% Oct 28, +0.7%
  Nov 28, -0.2% Dec 28), -5.2% Feb 28 2024; within 2% on 263 of 466 days. Without the donation back Aug 20 (day 158;
  -0.15%), attached through Q4 2023, -18.3% by Feb 2024. So: the A cut buys ~3 months (back Apr 23 vs Jul 29) for ~3.3
  points (1-day ramp ~1.3); the low RPF held through rallies kept it attached in Q4 2023 where -gy23 (RPF 0.60 from
  the forced catch-ups) and -gw23 (storm RPF 0.97) stranded.
- Cutting A only 2x / 3x (user, 2027-01-02: "limiting ramp of A here to 2-3x instead of 10x"; results/ramp-replay-gz23-
  svb-div.txt, the same catch-up otherwise): the gap still widens to -22 to -25% by Apr 14 (no cut: -26%; 10x: -20%
  with a 3-day ramp, -15% with 1 day), first back within 1% May 13 (3x, 1-day ramp), May 19 (3x, 3 days), May 26
  (2x, 1 day), Jun 8 (2x, 3 days) - no cut Jun 16, settled Jul 29; 10x Apr 3 (1 day) / Apr 23 (3 days). Fundamental
  by Jul 29 (all back): 2x -2.3 / -2.7%, 3x -2.8 / -3.8%, no cut -1.9%; 10x by Apr 24 -3.2% (1 day) / -5.25% (3 days).
  So in this episode a 2-3x cut is cheaper but barely better than no cut (3-6 weeks sooner than no cut's touch); only
  the deep cut keeps up during the rally. It was enough here only because the price plateaued after April 2023.
- Slow ramp-ups (user, 2027-01-02: "what if all ramp ups of A were really slow, like weeks or a month"; results/ramp-
  replay-gz23-feb22-up.txt): -gz23's Feb 22 2023 re-attachment (A 10k -> 99.8k, RPF 0.31/0.58) replayed with its
  ramp-up over 3 (as run) / 14 / 30 days, settings held: at 30 days A was ~58k at the Mar 10 low and the pool rode the
  dip (gap ~0% vs +7.5% at A 99.8k), but then trailed the rally by more (-11.5% on Mar 13 22:00 vs -8.6%; -22% vs -20%
  by Mar 31): a pool that follows the dip down starts the rally from the low. A V is the case where a slower ramp-up
  does not help; what followed the rally was A ~10-14k (-gu23) or -gj23's settings at A <= 60k.

## -gz23 result (2027-01-02): 9-month catch-ups never strand, but the chases cost ~10 points vs -gu23

-gy23's rules (3-month attached windows with 'never within 2% in days 78-91', 10% free, 2 pts; hourly 3% x 6 h
trigger, re-attach within 1.5% x 24 h, withdrawal, 1-day switch, 3-day A ramps, A <= 100k, F4 v19.2) with catch-ups
searched on 273-day windows (gu23's months 6-9 check). 17 re-decisions in 2023 - H1 2024; attached at the end.

Value per unit from Jan 2 2023, fundamental / redemption / gap at Jun 30 2024:

| run | fundamental | redemption | gap |
|---|---|---|---|
| **-gz23** | **-6.49%** | **-0.68%** | -0.2% |
| -gu23 | +3.85% | +10.25% | +0.3% |
| -gv23 | +4.21% | +10.66% | +0.3% |
| -gj23 | -1.22% | +5.26% | +0.4% |
| -gy23 / -gx23 / -gw23 (stranded) | +4.44 / +10.56 / +7.60% | -40.6 / -36.9 / -24.2% | -62 / -62 / -50% |

Where -gz23 lost the 10.3 points to -gu23 (fundamental, points):

| window | -gz23 | -gu23 | why |
|---|---|---|---|
| Jan 2 - Mar 9 2023 | -1.04 | +0.18 | starts 14.5% detached; the first catch-up |
| SVB, Mar 9 - Apr 24 | -4.82 | -0.83 | A ~96k at the jump (gu23 had 13.7k left over, by luck); 3-day ramp through the widest gap |
| Apr 24 2023 - Feb 14 2024 | +2.74 | +3.85 | attached; ~3.6%/y vs ~4.8%/y |
| 2024 rally, Feb 14 - Mar 14 | -4.03 | -0.08 | see below |
| Mar 14 - Jun 30 | +0.66 | +0.73 | |

The 2024 rally: -gz23's Feb 20 re-attachment (A 98.6k, 52 bp, RPF 0.11/0.47, no donation) was 4.7% behind by Feb 27
02:00 (BTC 51.4k -> 56.4k), when -gu23's settings (A 99.7k, 90 bp, RPF 0.32/0.72, donation 0.10) were 0.5% behind.
So -gz23 triggered ~41 h earlier, switched Feb 28 02:00 (gap -6.5%) right before the Feb 28 jump, and the jump came
during its 3-day A ramp: gap -12.7% d1, -17.8% d6, fundamental -3.4 in 8 days (catch-up A 9.9k, 37 bp, RPF 0.10/0.30,
donation 2.14%; back Mar 18). -gu23 triggered after the jump (Feb 28 19:00), switched at -4.0% with almost the same
catch-up settings (A 10.0k, RPF 0.10/0.10, donation 0.70%) and lost 0.9, back Mar 7. The Feb 2 settings (with a 0.80%
donation) held through the rally within ~3.4% in replay, so the no-donation re-attachment is the likely weak point; the
profit-buffer difference is not the reason (gz23's xcp_profit headroom was larger than gu23's).

Takeaways: (1) 9-month catch-ups are what stops stranding; keep them. (2) The 3-day A ramp costs most when a jump lands
inside it - -gr23 (1-day catch-up ramps, running) tests this on both SVB and Feb 28. (3) The 3-month attached picks give
up ~1 point a year and fall behind faster in rallies than gu23's 9-month ones.

## -gr23's Jan 20 2023 re-attachment: low A is a missed optimum, not the state (2027-01-02)

-gr23 re-attached at A 25k (47 bp, RPF 0.40/0.97, no donation); -gz23 at ~100k six days earlier. The same settings scored
from both pool states on 4,000 pick paths (walkforward/why_low_a.py, results/why-low-a.txt): from -gr23's own state
-gz23's Jan 14 settings score +1.84 and its April ones +2.22 (APY 5.5%) against the pick's -2.76 (APY 2.0%); the ranking
is the same from -gz23's state. So the search missed it. Searches start at the carried A (9.8k after a chase against
96k), low A favours a high storm RPF, and raising A with that RPF kept scores -67.67 (33% of paths stuck): the way to
high A needs a lower storm RPF at the same time. The stop rule (40 generations minimum, 15 without improvement) ended it
at generation 40; -gz23's Apr and Sep 2023 searches from the same start crossed over only at generations 40-60.
Real tape from that state, no re-decisions (walkforward/jan20real.py): widest SVB gap -30.7% for the pick, -20.2% / -22.5% for
-gz23's Jan 14 / April settings - low A with storm RPF 0.97 does not protect.
Next run: also start from high A (or seed the previous attached pick), at least 60 generations.

## F4 v19.5 and the saved decisions (2027-01-02)

f4_choices.py re-scores ~30 settings of a decision's own search on other F4 versions (delay day re-run, 2,000 pick paths);
choices_real.py replays each version's winner on the real tape, no re-decision.

-gz23's attached decisions: v19.2's winner breaks the 10% stuck allowance on v19.5 at all six (5.5-6.7% -> 10.2-11.7%) and is no
longer the best at any of them; A stays 97-100k, mostly with a lower storm RPF. Real tape, 45 days: Feb 20 2024 widest -4.6% (v19.5's
choice) vs -24.7% as run; Feb 2 2024 +6.8% vs -32% (v19.2's winner; the chain's own pick is v19.5's); Feb 22 2023 (SVB) -20.3%
vs -24.0%: not protected. Chases: the same choice on every version (A 10k, RPF 0.10, donation 1.3-2.5%).

-gy23's chases (3-month windows): its searches started at A ~100k and never tried A below 20k (0 of 3,376 settings). Chase settings
-gz23 / -gu23 picked elsewhere, added at the lowest A one ramp could reach (~10k), on -gy23's own objective (best own vs best added):

| decision | v19.2 | v19.5 | real tape, 75 days: as run vs added |
|---|---|---|---|
| Mar 14 2023 | -38.9 vs -41.5 | -42.5 vs -42.5 | +0.4%, ends 20% behind vs -5.7%, ends 1% behind |
| Jun 13 | -117.6 vs -103.4 | -97.4 vs -100.8 | -0.2%, 15% behind vs -6.0%, caught up |
| Sep 12 | -99.9 vs -82.5 | -86.8 vs -80.7 | +0.8%, 40% behind vs -6.6%, 21% behind |

So the objective itself was close to indifferent in March, and the search missed a better chase in June (on v19.2) and September.
The added settings were not tuned for these decisions. Both the 3-month window and the missed low A contributed; which one
stranded -gy23 is not settled. (A first version of this test let A 5k in, which one ramp from ~97k cannot reach: dropped.)

The pick that met SVB (Feb 24 2023): every high-A setting rode to ~31% behind, v19.5's choice too. A 10k, 33 bp, RPF 0.10/0.12,
donation 0.8% stayed within 6.5% and ended 75 days at -0.52% fundamental (as run +0.67%, 23% behind), but scores -6.7 vs +0.2 (v19.5).

-gy23's four earlier decisions: v19.5 keeps the same winner on Jan 16 and Jan 22, changes little on Jan 27 (A 99k, RPF 0.16/0.27) and
Feb 19 (0.14/0.23); the borrowed A 10k settings score 9-38 points lower on v19.2 and 3-25 lower on v19.5 (closest on Feb 19: -28.1
vs -25.5). Real tape, 45 days: A 10k, 33 bp, RPF 0.10/0.12, donation 0.8% is 3%+ off at most 2% of the time (widest 3.4-5.8%) from
Jan 16, Jan 27 and Feb 19, at -0.03% / -0.46% / -0.30% fundamental; as run -0.25% / -0.08% / +1.10%, the last one 17% behind at the end.
One setting, one episode: not yet evidence that holding low A pays over a year.
