# Which oracle feed? Pyth's construction against its level, and crvUSD (cbBTC, 2026)

On chain, arbitrageurs trade against centralised exchanges such as Binance, while the policy reads Pyth. Every scan so
far used one series for both: the tape's Binance BTCUSDT (or an F4 path) also served as the oracle feed. The REPORT's
live-feed run, on the real Pyth feed, tracked the price far better. This experiment asks why.

## Pyth against Binance, second by second (2026-01-01 .. 2026-11-08)

- **Level.** Pyth (BTC/USD) sits a median 5.84 bp below Binance BTC/USDT, sd 5.2 bp, moving slowly (autocorrelation
  0.99 over an hour). This is mostly USDT against USD.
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
  - On the BTCUSDT tape that offset is a unit mismatch (USD against USDT), not an advantage of Pyth.
  - With consistent units it all but disappears. The REPORT's finalist tape (Binance BTC/USDC, about 0.9 bp from
    Pyth) with crvUSD = 1 gives the live policy over 2026 an LP APY of 4.6% and an average gap of 7.5%, close to the
    Binance setup (`scans/rate_policy_2026`, `growth.py --feeds pyth2026c1`).
- **Real crvUSD is the same kind of effect,** though not through the driver's units (next section): the aggregator the
  fee prices the report at sits a few bp off the crvUSD rate arbitrageurs trade at. That is why the live-feed run's
  better tracking looks path-specific, and why crvUSD stays fixed at 1 in synthetic runs.

**What this means for the F4 scans.** Their oracle, the path's own series, is the right neutral setup. A synthetic Pyth
built from the path changes little, and adding an offset would make the results reflect the offset. `SCAN_ORACLE=pyth`
(`scans/lib/gridscan.py`) runs any scan with the synthetic Pyth oracle on the F4 paths and the real Pyth feed on the
real path, writing results/raw<...>-pyth, if wanted.

**Open question.** Why does a 6 bp offset raise the pool's income by about 0.7–1 pp a year and keep price_scale on the
price? The suspects are:
- the report fee: arbitrageurs pay 87.5% of their edge measured against the report, and an offset report overstates
  that edge in one direction;
- the corrective-swap rule: only a swap that moves the pool toward the report gets the low fee;
- the driver's target, a few bp off the market.

Splitting the offset between the fee and the driver would show which. If the effect is real, a deliberate small
offset is a policy lever; if not, the simulator overstates it.

## crvUSD on the live feed (`crvusd.py`)

The pool trades in crvUSD. On chain (`YBOraclizedPolicy.vy`, "UNITS"), fees value the Pyth report in crvUSD at the
aggregator's rate, but the price-scale driver "counts coin0 as one USD": `_observation` reads the USD report, and
price_scale is in crvUSD. The live-feed inputs (Pyth, Binance BTC/USDC blocks, the on-chain aggregator; to 2026-11-29)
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
  - The arbitrage price is Binance BTC/USDC over the Curve crvUSD/USDC spot rate q. The fee's report is Pyth over the
    aggregator, and the aggregator is not q.
  - Over 2026, q sits a median 1.5 bp below the aggregator (mean 2.2 bp; 1% of the time more than 8 bp below).
  - With Pyth's 0.9 bp below Binance BTC/USDC, the fee's report sits about 2–3 bp below the price arbitrageurs trade
    at. The on-chain driver's USD target sits 6–10 bp below, since crvUSD trades a median 5 bp below $1.
- **It is the offset of the first section again.** The average gaps of the live policy line up by offset:

  | inputs | fee's report against the arbitrage price | driver's target | average gap |
  | --- | --- | --- | --- |
  | 2026 Binance tape | 0 | 0 | 9.3% |
  | crvusd-1 | −0.9 bp | −0.9 bp | 7.5% |
  | on-chain | −2 to −3 bp | −6 to −10 bp | 1.7% |
  | driver-crvusd | −2 to −3 bp | −2 to −3 bp | 0.7% |
  | 2026 Binance tape, synth-6bp | −5.8 bp | −5.8 bp | 0.9% |

  The fee's offset looks like what carries it: the on-chain driver's larger offset tracks worse, not better. The split
  under "Open question" would settle it.
- **So the presumption holds where the units agree.** If the aggregator priced crvUSD where arbitrageurs trade it, a
  crvUSD pool would behave like a USD one. What is left is the aggregator lagging that rate by a few bp, mostly while
  crvUSD drifts down. That depends on the crvUSD market, so synthetic runs keep crvUSD at 1.

## Run

```sh
uv run python scans/oracle_2026/check.py      # local, ~20 min; scratch in $SYNTH_SCRATCH
uv run python scans/oracle_2026/crvusd.py     # local, ~30 min
```
