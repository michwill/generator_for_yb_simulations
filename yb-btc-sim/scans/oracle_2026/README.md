# Which oracle feed? Pyth's construction against its level, and crvUSD (cbBTC, 2026)

On chain, arbitrageurs trade against centralised exchanges such as Binance, while the policy reads Pyth. Every scan so
far used one series for both: the tape's Binance BTCUSDT (or an F4 path) also served as the oracle feed. The REPORT's
live-feed run, on the real Pyth feed, tracked the price far better. This experiment asks why.

## Pyth against Binance, second by second (2026-01-01 .. 2026-11-08)

- **Level.** Pyth (BTC/USD) sits a median 5.84 bp below Binance BTC/USDT, sd 5.2 bp, moving slowly (autocorrelation
  0.99 over an hour; monthly medians +1 to −13 bp).
  - Most of it is Binance's USDC/USDT rate: USDC trades a median 4.6 bp above USDT (sd 4.8 bp; monthly −3 to +11 bp).
  - Against BTC in USDC built from Binance (BTC/USDT × USDC/USDT, 60 s mean, the REPORT's tape; Binance's own BTC/USDC
    book is thin), Pyth sits a median 1.3 bp below, sd 1.2 bp, monthly −0.4 to −2.5 bp. Pyth is a USD price; USDC is
    the closer stablecoin.
- **Within an hour** the gap moves little: sd 0.35 bp in calm hours, 0.8 bp in the most volatile 1%.
- **Construction.** Pyth is a cross-venue aggregate.
  - Its 1-s return is 0.84 of Binance's same second, 0.11 of the second before and about 0.03 of the next two (venues
    that move first): R2 0.81.
  - What is left (sd 0.27 bp) reverts within seconds.
  - Binance's last trade is unchanged in 47% of seconds, Pyth in 10%.
  - From 12 s up they are nearly the same (correlation 0.987 at 12 s, 0.997 at a minute).

The synthetic Pyth oracle (`synth/windows.py`, `pyth_filter`) is that aggregation applied to a path's own series:
deterministic, with no noise, gap or level added. Against Binance it gives correlations of 0.23 / 0.99 / 0.13 with
the second before / the same / the second after (real Pyth: 0.20 / 0.89 / 0.12).

## The real 2026 tape with four oracle feeds (`check.py`)

The tape is Binance BTCUSDT 1 s with crvUSD = 1, the setup of the scans. Only the oracle feed changes:
- **binance:** the tape's own series;
- **pyth:** the real Pyth feed;
- **synthetic:** `pyth_filter` of the series;
- **synth-6bp:** the same less 5.84 bp, a diagnostic for the level alone.

| policy | oracle | LP APY | `yb_apy_par` | TRD+pressure | max drawdown (market) | worst 7-day gap | average gap | rebalances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| live `report_lean` | binance | 4.28% | 4.85% | −0.87% | 17.3% | 32.3% | 9.33% | 8,146 |
| live `report_lean` | synthetic | 4.27% | 4.76% | −1.13% | 17.7% | 32.8% | 9.59% | 8,050 |
| live `report_lean` | pyth | 5.04% | 5.42% | 4.19% | 13.3% | 24.4% | 2.44% | 12,570 |
| live `report_lean` | synth-6bp | 5.30% | 5.24% | 5.06% | 1.4% | 6.7% | 0.90% | 17,010 |
| `rate_lean` 1.28%/h, no reserve | binance | 4.52% | 5.99% | 0.54% | 11.3% | 22.8% | 8.12% | 10,089 |
| `rate_lean` 1.28%/h, no reserve | synthetic | 4.58% | 5.63% | 2.23% | 11.3% | 22.1% | 6.67% | 12,738 |
| `rate_lean` 1.28%/h, no reserve | pyth | 4.71% | 4.33% | 3.39% | 6.1% | 18.3% | 3.70% | 17,593 |
| `rate_lean` 0.32%/h, reserve 0.4% | binance | 3.42% | 1.00% | 0.85% | 1.6% | 1.5% | 0.37% | 29,207 |
| `rate_lean` 0.32%/h, reserve 0.4% | synthetic | 3.45% | 1.05% | 0.90% | 1.6% | 1.5% | 0.37% | 28,836 |
| `rate_lean` 0.32%/h, reserve 0.4% | pyth | 3.74% | 1.64% | 1.52% | 1.8% | 1.5% | 0.38% | 26,628 |

- **Pyth's construction does not matter.** Feeding the aggregation of the Binance series gives the live policy what
  Binance itself gives (average gap 9.6% against 9.3%, drawdown 17.7% against 17.3%). With a reserve, every feed gives
  the same.
- **A few bp of systematic offset between the oracle and the price arbitrageurs trade at matters a great deal.**
  - The real Pyth feed raises the pool's LP APY from 4.3% to 5.0% and cuts the live policy's average gap from 9.3% to
    2.4%.
  - A constant 5.84 bp offset alone does more: average gap 0.9%, drawdown 1.4%.
  - On the BTCUSDT tape that offset is a unit mismatch (USD, or USDC, against USDT), not an advantage of Pyth.
  - With consistent units it all but disappears. The REPORT's finalist tape (BTC in USDC from Binance BTC/USDT ×
    USDC/USDT, 1.3 bp above Pyth over 2026) with crvUSD = 1 gives the live policy over 2026 an LP APY of 4.6% and an average gap of 7.5%, close to the
    Binance setup (`scans/rate_policy_2026`, `growth.py --feeds pyth2026c1`).
- **Real crvUSD is the same kind of effect,** though not through the driver's units (next section): the aggregator the
  fee prices the report at sits a few bp off the crvUSD rate arbitrageurs trade at. That is why the live-feed run's
  better tracking looks path-specific, and why crvUSD stays fixed at 1 in synthetic runs.

**What this means for the F4 scans.** Their oracle, the path's own series, is the right neutral setup. A synthetic Pyth
built from the path changes little, and adding an offset would make the results reflect the offset. `SCAN_ORACLE=pyth`
(`scans/lib/gridscan.py`) runs any scan with the synthetic Pyth oracle on the F4 paths and the real Pyth feed on the
real path, writing results/raw<...>-pyth, if wanted.

**Why a few bp matter** is answered in the last section (`offset.py`): the offset makes the fee asymmetric.

## crvUSD on the live feed (`crvusd.py`)

The pool trades in crvUSD. On chain (`YBOraclizedPolicy.vy`, "UNITS"), fees value the Pyth report in crvUSD at the
aggregator's rate, but the price-scale driver "counts coin0 as one USD": `_observation` reads the USD report, and
price_scale is in crvUSD. The live-feed inputs (Pyth, BTC in USDC from Binance BTC/USDT × USDC/USDT, the on-chain aggregator; to 2026-11-29)
are run three ways:
- **on-chain:** as deployed, with the driver reading the USD report;
- **driver-crvusd:** the driver reads the report in crvUSD, like the fee (`driver_crvusd = 1`);
- **crvusd-1:** crvUSD fixed at 1, so the arbitrage price is the USD price and the aggregator reads 1.

The table shows the 2026 span (a fresh pool on 2026-01-01). The live span from 2025-03-24 orders the same way; every
row is in `results/crvusd.npz`.

| policy | variant | LP APY | `yb_apy_par` | TRD+pressure | max drawdown (market) | worst 7-day gap | average gap | rebalances |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| live `report_lean` | on-chain | 5.09% | 5.59% | 4.54% | 12.1% | 22.7% | 1.73% | 16,376 |
| live `report_lean` | driver-crvusd | 5.34% | 5.39% | 5.11% | 0.9% | 4.0% | 0.68% | 18,722 |
| live `report_lean` | crvusd-1 | 4.56% | 6.11% | 2.07% | 11.6% | 22.6% | 7.46% | 8,758 |
| `rate_lean` 1.28%/h, no reserve | on-chain | 4.88% | 4.87% | 3.91% | 6.0% | 18.3% | 3.69% | 20,090 |
| `rate_lean` 1.28%/h, no reserve | driver-crvusd | 4.85% | 4.84% | 3.89% | 5.9% | 18.1% | 3.61% | 20,157 |
| `rate_lean` 1.28%/h, no reserve | crvusd-1 | 4.38% | 5.55% | 1.89% | 11.2% | 21.7% | 6.96% | 13,206 |

- **Giving the driver crvUSD units does not make the run behave like crvUSD = 1.** It tracks the price even more
  closely than on chain. For `rate_lean` the driver's units make no difference.
- **The cause is the crvUSD rate, not the driver's units.**
  - The arbitrage price is BTC in USDC (Binance BTC/USDT × USDC/USDT) over the Curve crvUSD/USDC spot rate q. The fee's report is Pyth over the
    aggregator, and the aggregator is not q.
  - Over 2026, q sits a median 1.5 bp below the aggregator (mean 2.2 bp; 1% of the time more than 8 bp below).
  - With Pyth 1.3 bp below that BTC/USDC price, the fee's report sits about 2–3 bp below the price arbitrageurs trade
    at. The on-chain driver's USD target sits 6–10 bp below, since crvUSD trades a median 5 bp below $1.
- **It is the offset of the first section again.** The average gaps of the live policy line up by offset:

  | inputs | fee's report against the arbitrage price | driver's target | average gap |
  | --- | --- | --- | --- |
  | 2026 Binance tape | 0 | 0 | 9.3% |
  | crvusd-1 | −1.3 bp | −1.3 bp | 7.5% |
  | on-chain | −2 to −3 bp | −6 to −10 bp | 1.7% |
  | driver-crvusd | −2 to −3 bp | −2 to −3 bp | 0.7% |
  | 2026 Binance tape, synth-6bp | −5.8 bp | −5.8 bp | 0.9% |

  The fee's offset is what carries it (next section): the on-chain driver's larger offset tracks worse, not better.
- **So the presumption holds where the units agree.** If the aggregator priced crvUSD where arbitrageurs trade it, a
  crvUSD pool would behave like a USD one. What is left is the aggregator lagging that rate by a few bp, mostly while
  crvUSD drifts down. That depends on the crvUSD market, so synthetic runs keep crvUSD at 1.

## The offset: which way, fee or driver, rising or falling (`offset.py`)

The real 2026 tape (Binance BTCUSDT, crvUSD = 1: no crvUSD anywhere), with the oracle feed set to the tape's own series
times a constant. A negative offset puts the report below the price arbitrageurs trade at, as Pyth (USD) sits against
BTCUSDT.
- **Fee or driver:** the tape rate oracle splits them: the fee reads the report over a constant rate, the driver the
  report itself.
- **Aggregator control:** the same rate also sets the YieldBasis LP oracle's aggregator, so it gets its own control
  run, with fee and driver unchanged.
- **Mirror:** the same tape upside down in log price, so 2026's 32% fall becomes a 47% rise.
- **Base fee:** no offset, with a higher base fee.

The live policy:

| run | LP APY | `yb_apy_par` | TRD+pressure | max drawdown (market) | worst 7-day gap | average gap | rebalances |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **no offset** | **4.28%** | **4.85%** | **−0.87%** | **17.3%** | **32.3%** | **9.33%** | **8,146** |
| −1 bp | 4.77% | 5.66% | 2.61% | 10.9% | 21.5% | 6.28% | 9,756 |
| −3 bp | 4.68% | 5.61% | 2.26% | 11.6% | 22.7% | 6.45% | 10,424 |
| −6 bp | 4.85% | 5.48% | 3.85% | 9.8% | 19.4% | 2.38% | 14,401 |
| −12 bp | 4.81% | 4.22% | 3.59% | 4.6% | 15.7% | 3.21% | 11,362 |
| +1 bp | 4.30% | 5.44% | −0.44% | 17.1% | 31.9% | 7.32% | 10,069 |
| +3 bp | 4.23% | 5.11% | −0.91% | 17.5% | 32.5% | 7.90% | 9,644 |
| +6 bp | 4.02% | 4.48% | −2.08% | 18.0% | 33.2% | 9.23% | 7,470 |
| +12 bp | 4.14% | 3.29% | 1.98% | 14.8% | 26.2% | 1.61% | 15,143 |
| fee only −6 bp | 4.81% | 5.19% | 3.51% | 9.9% | 19.6% | 2.33% | 14,841 |
| fee only +6 bp | 4.10% | 4.96% | −1.00% | 16.6% | 31.1% | 8.56% | 7,670 |
| driver only −6 bp | 5.22% | 5.68% | 4.52% | 6.4% | 19.4% | 4.19% | 14,377 |
| driver only +6 bp | 4.28% | 5.16% | −0.94% | 17.4% | 32.4% | 7.99% | 8,453 |
| aggregator only −6 bp | 4.28% | 4.90% | −0.76% | 17.3% | 32.3% | 9.23% | 8,248 |
| aggregator only +6 bp | 4.22% | 4.59% | −1.36% | 17.9% | 33.1% | 9.65% | 8,126 |
| **mirror, no offset** | **4.30%** | **4.62%** | **0.09%** | **10.6%** | **23.9%** | **8.68%** | **8,159** |
| mirror −6 bp | 4.00% | 3.90% | 1.37% | 11.1% | 24.9% | 7.10% | 8,815 |
| mirror +6 bp | 4.94% | 4.83% | 4.10% | 6.8% | 16.4% | 2.20% | 14,151 |
| mirror, fee only −6 bp | 4.02% | 4.14% | 0.98% | 11.0% | 24.7% | 7.77% | 7,551 |
| mirror, fee only +6 bp | 4.99% | 4.90% | 4.26% | 6.8% | 16.4% | 2.16% | 14,011 |
| base fee 45 bp | 4.84% | 5.48% | 3.33% | 15.3% | 27.3% | 4.19% | 8,350 |
| base fee 70 bp | 3.45% | 0.56% | 0.43% | 0.7% | 2.5% | 0.31% | 14,004 |

Every swap, split by direction (`--actions`; fees and volumes over the year):

| run | swaps that buy BTC (price up): count, fee, gap at start (median) | swaps that sell BTC (price down) | fees in all |
| --- | --- | --- | --- |
| no offset | 10,856, 31.8 bp, 37 bp | 11,482, 31.5 bp, 37 bp | $5.05M |
| −6 bp | 14,740, 30.5 bp, 35 bp | 3,983, 50.0 bp, 67 bp | $5.70M |
| +6 bp | 4,128, 50.4 bp, 66 bp | 18,242, 30.3 bp, 34 bp | $4.91M |
| mirror, no offset | 11,445, 31.5 bp, 37 bp | 10,875, 31.8 bp, 38 bp | $7.34M |
| mirror −6 bp | 17,777, 30.3 bp, 34 bp | 4,022, 50.2 bp, 66 bp | $6.43M |
| mirror +6 bp | 3,991, 49.9 bp, 66 bp | 15,032, 30.5 bp, 35 bp | $8.46M |
| base fee 45 bp | 6,516, 46.9 bp, 53 bp | 7,114, 46.6 bp, 53 bp | $5.70M |

- **The offset makes the fee one-sided.** The fee is 30 bp plus 87.5% of the swap's edge over 30 bp, the edge measured
  against the report, and only for a swap that moves the pool toward the report (otherwise 2%).
  - With the report δ below the market, a swap that lowers the pool's price is charged on an edge δ too large. Its
    arbitrageur keeps 12.5% of the edge over 30 bp and loses 87.5% of δ, so it waits until the pool is about
    30 + 7δ bp off: 67 bp at the median for δ = 6. It then pays 50 bp.
  - A swap that raises the price is charged on an edge δ too small and stops at the report, δ short of the market.
  - A report above the market mirrors this.
- **On this tape, it helps when the expensive side is the side the market moves to** (not general: next section).
  Below the market in the falling year, above
  it in the rising one: the average gap goes from 9.3% to 2.4% and from 8.7% to 2.2%, and drawdowns about halve. The
  other way round it does little.
- **Why that side.** Over a year the pool's buy and sell volumes are about equal. The swaps in the direction of the
  move must happen eventually; the ones against it are oscillation, which a higher fee thins out. Charging the side
  the market moves to collects more, $5.70M against $5.05M (+13%; mirrored +15%). Charging the other side collects
  less ($4.91M; mirrored $6.43M). The extra fees fund price_scale's moves: 14,000 rebalances against 8,100.
- **It is the fee.** The fee's offset alone reproduces it, falling and rising (average gap 2.33% / 2.16%). The
  aggregator's does nothing. The driver's alone gives a partial gain (4.19%), at the edge of the noise.
- **It is not the curve's up/down asymmetry.** The effect mirrors exactly with the tape. Without an offset the
  rising year is the gentler one (drawdown 10.6% against 17.3%), but the offset's effect does not depend on it.
- **A symmetric higher fee gets part of it.** At 45 bp the pool collects the same $5.70M, with an average gap of
  4.2% and `yb_apy_par` 5.48% against 4.85%. At 70 bp it tracks within 0.3% but YB earns almost nothing.
- **rate_lean** (its fee is the same) gains modestly from an offset either way (average gap 8.1% to 5.4–6.2%),
  with no preferred direction.
- **One tape is noisy.** The aggregator-only runs, which should change nothing, move the average gap by up to 0.3
  pp, and +1 bp moves it by 2 pp. The rows that differ by more than that are the ones the swap log explains.

So the live-feed run's tracking came from an offset that happened to point the way the market went in 2026. On chain
the report sits about 2–3 bp low: Pyth 1.3 bp below BTC in USDC, and the crvUSD aggregator 1.5–2 bp off the rate
crvUSD trades at. The 6 bp tested here is what plain BTCUSDT adds through the USDC/USDT rate, a test size rather than
the chain's offset; at 1–3 bp the single tape's gain (average gap 6.3–6.5%) is near its noise.

## On clean paths: the shift on the 101 paths, as they are and mirrored (`shift.py`)

Is the pool's response to a shift itself asymmetric, up against down, on paths with no bias anywhere? The live policy
runs on the 101 paths of the scans (the real 2026 tape and F4 seeds 1–100: one BTC/USD series for trades and oracle,
crvUSD = 1):
- each path as it is and mirrored (`SCAN_MIRROR=1`);
- the oracle shifted by 0, ±3 and ±6 bp (`SCAN_ORACLE=shift<x>`, a diagnostic);
- 1,010 runs in all (`run_scan.py`, `collect.py`, results/scan<suffix>.npz).

If the system answered a fall as it answers the same rise, a path at +x would behave as its mirror at −x. Pooling the
paths with their mirrors cancels their directions, so any difference left between +x and −x is the system's own.

![Oracle shift on clean paths](results/shift.png)

**F4 paths, change from no shift: median (paths and mirrors pooled)**

| shift | average gap | TRD+pressure | `yb_apy_par` | LP APY | max drawdown | paths that depeg | rebalances |
| --- | --- | --- | --- | --- | --- | --- | --- |
| −6 bp | −0.47 pp | −0.64 pp | −0.93 pp | −0.25 pp | −0.62 pp | −4.5 pp | +1,590 |
| −3 bp | −0.21 pp | −0.30 pp | −0.40 pp | −0.14 pp | −0.10 pp | −2.0 pp | +2,320 |
| +3 bp | −0.23 pp | −0.28 pp | −0.44 pp | −0.13 pp | −0.13 pp | −3.0 pp | +2,390 |
| +6 bp | −0.45 pp | −0.74 pp | −0.89 pp | −0.25 pp | −0.50 pp | −5.0 pp | +1,820 |

The paths that depeg are a mean, the rest medians; with no shift the F4 median is a 4.5% average gap, 2.73% TRD+pressure
and 5.19% `yb_apy_par`, with 73% of paths depegging.

- **No systematic asymmetry.** Pooled, +x and −x do the same within 0.1 pp.
  - Each path at +x against its mirror at −x differs by a median of at most 0.1 pp in average gap, 0.05 pp in
    `yb_apy_par` and nothing in LP APY.
  - Path by path they scatter (a median 0.4–0.75 pp in average gap), but as much without a shift as with one. That
    scatter is how differently the system takes a path and its mirror, not anything the shift adds.
- **Without a shift, falls and rises are close.** The mirrored set (62% of paths rising) against the set as it is (62%
  falling): average gap 4.8% against 4.5%, TRD+pressure 2.2% against 2.7%, `yb_apy_par` 5.3% against 5.2%.
- **On a clean path either shift is a small cost.**
  - The pool tracks a little more closely, with 1,600–2,400 more rebalances and a few fewer depegs.
  - LP APY falls by about 0.1–0.25 pp, `yb_apy_par` by 0.4–0.9 pp and TRD+pressure by 0.3–0.7 pp. The expensive side
    thins out more trading than it pays for.
- **Which sign helps a path is not set by its direction.**
  - The gain of −6 over +6 does not follow the path's return over the year (rank correlation −0.02, mirrored −0.04).
    Nor does it follow the direction of the path's biggest move over 3–90 days: weak, and of both signs.
  - The paths that gain most (more than 2 pp of average gap; 16–24% of them) are pools stuck far from the price
    without a shift: a median gap of 9–11% against 4.5–4.8%.
  - About half of them gain from either sign, and the per-path effects of −6 and +6 are positively correlated (rank
    0.27, mirrored 0.42). Any small change to the fee can shake a stuck pool loose.
- **The real tape is an outlier.** Its gain at −6 bp (6.95 pp) is at the F4 paths' 3% quantile, and its mirror's at
  +6 bp at the 2% quantile. The clean directional pattern of the previous section belongs to that one path: stuck in
  the February–April fall, shaken loose by making the falling side dearer.

So a constant shift is not a lever, in either direction: on clean paths it costs a little yield and the direction
does not matter. A trend-following shade, or a higher base fee, would be separate questions.

## Run

```sh
uv run python scans/oracle_2026/check.py      # local, ~20 min; scratch in $SYNTH_SCRATCH
uv run python scans/oracle_2026/crvusd.py     # local, ~30 min
uv run python scans/oracle_2026/offset.py     # local, ~10 min on 6 cores -> results/offset.npz
uv run python scans/oracle_2026/offset.py --actions "0,-6,+6,mirror 0,mirror -6,mirror +6,base 45 bp"   # the swap log split
# the shift on the 101 paths, as they are and mirrored (cluster, from blade-a2; a few minutes):
for m in 0 1; do for s in binance shift-6 shift-3 shift+3 shift+6; do
  SCAN_ORACLE=$s SCAN_MIRROR=$m .venv/bin/python scans/oracle_2026/run_scan.py --ids 0-100 \
      --dispatch blade-b4,blade-b5,blade-b6,blade-b8,blade-b9 --procs 4 --workers 4
done; done
# then the same loop with collect.py, and:
uv run python scans/oracle_2026/shift.py      # results/shift.png and the tables
```
