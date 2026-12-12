# BTC YieldBasis pools under the live policies, and synthetic BTC paths from the F4 oscillator

*2026-11-30, updated 2026-12-01 for the third version of the F4 generator (`f4_oscillator_generator.py`, sha256
`e8c0a47d…d9a4`; its docstring-only revision `803a1e70…7bf7` reproduces the same paths). The yb-llamalend setup
(curve-fx-sim, the live `YBOraclizedPolicy`) configured for the BTC markets, run over history, then fed with generated
BTC paths to see whether trajectory generation reproduces the historical returns. Results of the first two generator
versions are kept in `results/f4-v1/` and `results/f4-v2/`.*

## Summary

- **The BTC pools run in the simulator with the live parameters.** On the finalist history (2025-03-24 ..
  2026-11-08), the LevAMM earns **cbBTC 4.68%** a year (5.20% at crvUSD par), WBTC 4.35%, tBTC 4.25%; yb-WETH earned
  8.33% on the same history.
- **Through the November drop (history extended to 2026-11-29), the fundamental value keeps growing.** BTC fell from
  $75k to a $55k low (−20% over 11-09 .. 11-29). The cbBTC LevAMM's fundamental value (at price_scale, what the
  yb_apy metrics and LT.pricePerShare measure) rose 0.9% over those weeks; its worst drawdown in the whole run is 0.5%.
  Only the redemption value (balances marked at the market) fell, by up to 12%, because price_scale fell behind: the
  simulated pool ends 22% above the market.
- **Generating paths works as a method, with two conditions.**
  1. **Sub-hour texture has to come from real data.** F4 is hourly; with each hour filled from a real hour of similar
     volatility, the real hourly path reproduces the historical return to within 0.4 pp. A Gaussian bridge loses
     about 1.4 pp.
  2. **F4 is continued from its 2016 anchor** ($650 on 2016-07-09: the damped halving equilibrium is $75,015 for
     2024–28). Continuing from the real price (`base_price=650`) gets both the price trajectory and the volatility
     of 2024–26 right.
- **Over the two years to today (2024-11-30 .. 2026-11-30), F4 is close to history for the pool and reads a little
  low.**
  - **Return:** cbBTC earns a fundamental 6.85% a year on the real two years. 40 F4 continuations from the real price
    give a median 5.42% (10–90%: 3.4–7.7%), and 40 slices from 2016 give 5.91% (4.2–9.2%). Real is at their 85th and
    68th percentiles.
  - **Matched for volatility,** F4 gives 5.8–5.9% where the real hourly path, re-textured the same way, gives 6.5%.
  - **Volatility:** hourly volatility is 45% real against 43% for the continuations and 45% for the slices.
  - **Price:** the continuations fall a median 26% where BTC fell 38% (at their 10th percentile).
  - **Across generator versions,** the slices gave 8.16% at 54% volatility (first version), 6.21% at 46% (second)
    and 5.91% at 45% (third). The last step is at the edge of sampling noise (each median's standard error is
    0.3 pp).
- **The return distributions now match from 1 hour to 1 week, over 2017–26 and over 2024–26** (section 4; re-run on
  2026-12-10 with the fifth version, which adds deleveraging cascades).
  - **The multi-hour tails that were too thin are fixed.** Over 2017–26 the 4-hour kurtosis is 21 real against F4's
    15 [12, 24] (9 with the second version).
  - **Every calendar year 2018–26 is inside F4's volatility band.** 2021 is the widest gap (86% real against 68%).
  - **Two small differences remain.** Real BTC has slightly more moderate (3 sd) moves at 4–12 hours. In 2024–26,
    F4 has more hourly and daily extremes than that calm period had: 0.43% of hours beyond 5 sd against 0.35%, and a
    1-day kurtosis of 4–6 against 2.8.
  - **Fast crashes are now about half as frequent as in real BTC, up from a third.** In 2017–26, 72-hour falls of
    30% or more come 0.33 times a year (0.18 without cascades) against 0.65 real. 24% of the 2024–26 continuations now
    hold one, against 2% before.
- **The pool is still stressed about twice as much on F4 paths as on the real two years. The generator update did
  not change that.**
  - The worst 7-day price_scale gap is 37–40% against 20% real (35–38% with the second version), and the redemption
    drawdown is 19–21% against 10%.
  - The cause is neither the return distributions nor bigger moves. Real BTC's largest 7-day drop, 30%, is bigger
    than the F4 median, 23–26%.
  - The real stress is still well inside F4's range: 18–30% of paths have a redemption drawdown at or below the
    real tape's.
- **The live parameters are overfit to the tape they were chosen on, at its edge.**
  - With its real crvUSD, the 2025-03 .. 2026-11-08 tape gives a 2.1% redemption drawdown and a 5.5% gap, below
    nearly every F4 path.
  - Its close neighbours give 3–12% and 12–24%: the same tape with crvUSD = 1, other sub-hour texture, or a start
    28 days later. So do the three weeks after the fitting range ends.
  - Among 64 parameter sets within ±15%, about half share the low stress and half fall to 4–19%. The live point is
    next to the edge: RPF 10% higher gives 17.3%.
  - Higher yield comes with higher stress. The live point is where maximizing yield under a gap cap on this one tape
    lands.
  - The larger stress on F4 paths may well be realistic (section 6).
- **Over 2026, donation and RPF trade yield against price tracking (section 7).**
  - fxopt's 15% gap mask, required on 90% of 100 F4 variants, leaves no positive yield.
  - Charging the price pressure (debt above the pool's crvUSD) at a 20% incentive APR instead: the live cell nets
    4.18% at the F4 median and 0.89% for the worst 10%, and 1.97% on the real tape (4.85% before the cost).
  - The cost is small in most years and large in falling ones such as 2026. Lower donation and higher RPF raise the
    median net APR up to the edge of the grid (9.00% at 0.10% / 0.60).

The rest of this report is cbBTC with crvUSD fixed at 1, unless it says otherwise.

## 1. Setup: live parameters and data

Parameters are read on chain at block 26530756 (2026-11-30). They agree with Curve ownership vote 1525, which attached
the policies, and YieldBasis proposal 62 (rates and releverage fees), whose script is
`yb-core/scripts/voting/create_vote_weth_btc_rate_fee_after_curve_1525.py`. Policy configs are in twocrypto-ng
`24cb25e:scripts/deploy_yb_oraclized_policy.py`.

| market | pool | policy | trend gate | RPF | donation APY (rate at 2×) | releverage fee |
| --- | --- | --- | --- | --- | --- | --- |
| 7 yb-WBTC | `0x3136…729A` | `0x8c8C…ff2D` | 28 bp | 48.75% | 0.85% (1.70%) | 180 bp |
| 8 yb-cbBTC | `0x862C…c6A0` | `0xe28A…c044` | 42 bp | 45% | 0.55% (1.10%) | 180 bp |
| 9 yb-tBTC | `0x4F52…9c2e` | `0x4Eac…a86C` | 28 bp | 48.75% | 0.85% (1.70%) | 180 bp |

The three markets share the rest of the parameters:

- **Fee:** base 30 bp, capture 0.875, fallback 200 bp, relax 90 s.
- **Driver:** EMA half-lives 7200 / 18000 s, step cap 30 bp, report lifetime 5400 s.
- **Pool:** A = 5, ma_time 600 s, adjustment step max 0.006.
- **Feeds:** WBTC and tBTC are priced as BTC/USD times a Curve basis rate against cbBTC; cbBTC is priced as BTC.

Configs: `sim/{cbbtc,wbtc,tbtc}-live-pyth.toml`.

**Data fetched**

- **Finalist BTC sources:** the BTC part of curve-fx-optimization's 2026-11-13 finalist inputs, via `git lfs pull`
  (0.65 GB): Pyth Pro BTC/USD per second, Binance BTC/USDC per 12 s slot, the WBTC/BTC factor, and the Curve
  cbBTC/WBTC pool states.
- **BTC inputs built from them:** `scripts/build_btc_inputs.py`. Both block tapes match the manifest byte for byte.
  The WBTC feed differs only in its hash, because the manifest was hashed on macOS and `np.exp` rounds differently here.
- **The extension to 2026-11-29:** Binance public 1 s klines (BTCUSDT and USDCUSDT, checksums verified) and the crvUSD
  aggregator read on chain, built by `scripts/build_extended_inputs.py`. Pyth Pro needs a token, so the extension's
  feed is Binance less the 0.93 bp median Binance-minus-Pyth basis.
- **A date correction:** the finalist inputs end at 2026-11-08 23:59:48, not 11-09 as the yb-llamalend WETH config's
  comment says.

## 2. The historical trajectory

These runs use the tape's real crvUSD series. The YB returns (`yb_apy`, `yb_apy_par`) are of the **fundamental
value**: the LevAMM valued after arbitrage to its target (x0), its LP at CryptopoolLPOracle (2 vp √price_scale), in BTC
at price_scale; this is what LT.pricePerShare and the LL lending oracle's fundamental track. The last column is the
harness's research valuation instead (`yb_external_max_drawdown_hourly`): the LP's balances marked at the market,
roughly what an emergency withdrawal pays. It dips whenever price_scale lags and recovers when it catches up.

| run | yb_apy | at crvUSD par | LP APY | worst 7-day price_scale gap | redemption-value drawdown in BTC (hourly) |
| --- | --- | --- | --- | --- | --- |
| cbBTC, to 2026-11-08 | 4.68% | 5.20% | 4.76% | 5.5% | 2.1% |
| WBTC, to 2026-11-08 | 4.35% | 4.86% | 4.96% | 7.5% | 2.3% |
| tBTC, to 2026-11-08 (as BTC, WBTC parameters) | 4.25% | 4.78% | 4.93% | 5.7% | 2.2% |
| cbBTC, to 2026-11-29 | 5.24% | 5.61% | 4.84% | **22.7%** | 12.1% |
| tBTC, to 2026-11-29 | 4.87% | 5.23% | 5.03% | **24.9%** | 13.4% |
| yb-WETH, to 2026-11-08 (yb-llamalend) | 8.33% | 8.90% | 10.0% | 8.6% | 2.3% |

With crvUSD fixed at 1, the cbBTC run to 2026-11-08 gives **5.43%**. That is the reference for everything below.
The return barely moves, but the stress metrics do: with crvUSD = 1 the worst 7-day gap is 22.5% and the redemption
drawdown 11.6%, against 5.5% and 2.1%. Section 6 shows that this tape's low stress is an outlier among its close
neighbours.

**The November drop** (`scripts/fundamental_vs_redemption.py`, from the run's 300 s trace):

![cbBTC: fundamental vs redemption value](runs/cbbtc-live-pyth-to-20261129/fundamental-vs-redemption.png)

*A: BTC and the pool's price_scale. B: the LevAMM's equity in BTC, fundamental and redemption, relative to 2026-10-01.
C: price_scale above the market.*

| cbBTC LevAMM equity in BTC | worst drawdown, whole run | worst drawdown, from 2026-11-09 | 2026-11-09 .. 11-29 |
| --- | --- | --- | --- |
| fundamental (at price_scale) | **0.51%** | **0.26%** | **+0.94%** |
| redemption (balances at the market) | 12.3% | 12.3% | −5.4% |
| BTC | | | −19.8% |

- **The fundamental value does not drop.** It grows faster through the crash, because volatility raises fee income,
  and 5.61% a year over the whole run.
- **The redemption value is noise around it.** It follows the price_scale gap (panel C), which reaches 33% and ends at
  22%: the pool holds balances priced at 73.2k while BTC trades at 60.0k. It converges back to the fundamental as
  price_scale catches up.
- **The live pools are no reference for these parameters.** They have run them for only 9 days, so their state
  (cbBTC's price_scale is 29% above price_oracle today) mostly reflects the previous policy. The evidence for these
  parameters is the simulation on long real tapes, compared with generated paths of the same length.

**WBTC open item.** Over the extension, its gap and drawdown stay unchanged while pool NAV vs hold drops from +0.2% to
−11.3%. That does not fit cbBTC and tBTC and is not investigated here; the WBTC factor and basis are held flat over the
extension.

## 3. From hourly paths to simulator inputs

The harness needs a Pyth report every second and a Binance price per 12 s slot. F4 gives hourly closes and the hourly
volatility it drew. Two ways to fill an hour (`synth/downscale.py`):

- **Bootstrap.** Take a real hour from 2025-03 .. 2026-11 among the 20 nearest in (log realized volatility, return /
  volatility), and use its one-second Pyth path scaled to the generated volatility. Add a straight line so the hour
  closes where the generator says. The tape adds that hour's real Binance-minus-Pyth basis (median 0.9 bp, sd 1 bp, no
  lead or lag).
- **Bridge.** Gaussian steps per second, pinned to the hourly closes.

**The control.** Feed in the real hourly path, so only the inside of the hours changes. Each hour borrows texture from
other real hours, never one within 3 days of its own:

| sub-hour model on the real hourly path | cbBTC yb_apy_par |
| --- | --- |
| the real tape | 5.43% |
| bootstrap, 3 replicates | 4.89–5.11% |
| Gaussian bridge, 6 replicates (real crvUSD, vs 5.20% there) | 3.64–4.09% |

**What the control shows**

- **The bridge loses about 1.4 pp** even though its 12 s volatility is higher. Within-hour bursts and quiet stretches
  matter to the pool.
- **The bootstrap keeps most of it.** It reads about 0.4 pp low, a bias to keep in mind for generated paths.

## 4. Using the F4 generator

**Generator versions.** This report has run three versions of `f4_oscillator_generator.py`, all between 2026-11-30
and 12-01.

- **Second version** (sha256 `2270ce34…25dd`), against the first:
  - **Continuation API.** `generate()` takes a `base_price` (default $650) that anchors the halving staircase
    whenever `hours_into_cycle > 0`. Before, passing today's price as `initial_price` re-anchored the staircase:
    $86,082 × 115.4 = $9.9M, with paths rising 240–490%. Only a first exploratory call here was affected.
  - **Volatility driver.** It is no longer standardized within each path. It became a slow log-normal regime cascade
    (starting at its stationary distribution) times a fast Inverse-Gamma burst, with the burst's variance multiplier
    capped at 3² = 9 (it was 28²).
  - **Volatility level.** `sigma0_hourly` went from 0.01035 to 0.00925, stepping down per halving epoch. From the
    2024 epoch on, the speculative part of volatility is damped ("post-ETF"). A quiet dip was added late in each
    cycle.
- **Third version** (sha256 `e8c0a47d…d9a4`, used for everything below; the later `803a1e70…7bf7` changes only
  docstrings and reproduces the same paths), against the second:
  - **The volatility driver is split by time scale.** The 16- and 91-day rungs alone drive the slow log-normal
    regime. The bursts are driven by 1-hour noise, a 4-hour rung and a 36-hour rung, with weights 1/2, 0.37 and 0.13;
    the cap is unchanged. Before, most of the burst variance was 1-hour white noise, which averages out over 4 hours to
    a day. That is why the multi-hour tails were thin.
  - **Base volatility decays smoothly.** It follows σ₀[x* + (1 − x*) 2^(−t/T_H)] with σ₀ = 0.01240, instead of stepping
    at each halving.
  - **The mania pulse is narrower.** It no longer spills the late-2017 and late-2021 manias into 2018 and 2022.
- **Fourth version** (2026-12-05, commit `4af1923`): post-shock choppiness and breakout drift
  (`enable_post_shock_chop`). Every scan from `scans/chop_2026` to 2026-12-10 ran on it.
- **Fifth version** (2026-12-10): **deleveraging cascades** (`enable_deleveraging_cascade`).
  - **Arming:** a Poisson clock arms a cascade about 0.5 times a year, with a 30-day cooldown between cascades.
  - **Waterfall:** the next sharp down-shock starts it. Over 48–96 h the price takes a heavy-tailed fall of about
    25–48%, with volatility boosted.
  - **Refill:** over the next 48–108 h the price regains 15–80% of the fall. In 11% of cascades it only gets a
    dead-cat bounce of under 12%.
  - **Same seeds otherwise:** cascades draw from their own random stream. With the flag off, the paths are the fourth
    version's bit for bit, so a path matches the fourth version's until its first cascade.
  - **In the scans:** `SCAN_F4=cascade` selects the fifth version. The default, `chop`, now switches cascades off
    explicitly, so earlier scans reproduce (checked on 1,000 paths).
- **Sixth version** (2026-12-12, commit `1bde7ae`): **squeezes and phase-modulated cascades.**
  - **Squeezes** (`enable_squeeze_cascade`): upward runs of about +20–30% over 24–52 h, then a shelf that holds most
    of the gain. The clock runs at 0.075 a year, 16 times faster while the last 30 days sit within a 15% range.
  - **Cascades:** 0.58 a year, times 1.0 / 1.6 / 0.35 by the halving cycle's phase (1.6 over most of 2026) and 1.6
    after a 10% monthly fall or 0.5 when calm. Waterfalls are shorter (24–56 h) and front-loaded.
  - **In the scans:** `SCAN_F4=squeeze` selects it. `cascade` is pinned to the fifth version (`synth/f4_paths.F4_V5`,
    bit for bit on 400 seeds) and stays the default; `chop` and `nochop` switch squeezes off too.
- **Seventh version** (2026-12-12): squeezes smaller, slower (36–64 h with two short pauses) and calmer inside; in
  the base model the 4-hour bursts and the 1-hour noise swap weights, and the cycle's bumps become Lorentzians. The base
  model changed, so no setting of it gives the earlier versions back.
- **Eighth version** (2026-12-12, commit `f71e853`), the current one: the seventh with cascades that can cluster (a
  5-day cooldown and a 2.2× hazard once the price is 10% down over 30 days), and the waterfall and squeeze timings as
  settings again (with the cooldown at 720 h and the boost at 1.6 it is the seventh, bit for bit).
- **Frozen copies.** So that a scan's paths never change under it, the scans take each version from a frozen copy
  (`synth/f4_frozen/f4_v6.py`, `f4_v7.py`, `f4_v8.py`; the fifth and earlier are settings of the sixth):
  `SCAN_F4=v8`, `v7`, `squeeze` (the sixth), `cascade` (the fifth, still the default), `chop`, `nochop`; `latest` is
  the generator file as it is. Each was checked against the commit it names on 200 seeds.

**The tables in this section were re-run on 2026-12-10 with the fifth version**, the Dec fall with data to
2026-12-05 20:00. Their previous numbers came from the third version, so the differences include both the chop and
the cascades; the crash table below isolates the cascades. Sections 5–7 still use the third version.

The model is anchored at the start of its history: $650 on 2016-07-09. From there the damped halving staircase
(steps (x₂ − x*)(6/π²)^k ln 2) puts the equilibrium at $75,015 for 2024–28. A window in 2024–26 is a continuation of
that, in one of two ways (`synth/f4_paths.py`):

- **Continuation from the real price** ("conditional"): `generate(initial_price=p_start, hours_into_cycle=…,
  base_price=650)`. The equilibrium stays at $75,015 and the path starts at the real price; the oscillator and the
  volatility regime start fresh, the regime at its stationary distribution. On 2024-11-30 real BTC was 30% above
  equilibrium, and the model pulls it back down.
- **Slice:** run from 2016-07-09 at $650 and cut the window out. Each path starts wherever the model had BTC on that
  date. Rescaling the cut to open at the real price changes neither returns, volatility, drawdowns nor the pool's
  fundamental return.

Over 2024-11-30 .. 2026-11-30 (40 paths each, hourly prices):

| | real | continuation: median [10–90%] | slice: median [10–90%] |
| --- | --- | --- | --- |
| start vs the $75,015 equilibrium | +30% | +30% | 0% [−15, +25] |
| total return | −38% | −29% [−38, −6]; real at the 10th percentile | −6% [−28, +28]; 2% below −38% |
| max drawdown | 56% | 55% [49, 61] | 52% [44, 62] |
| hourly volatility | 45% | 45% [39, 51] | 46% [42, 54] |

- **The continuation is right on both counts.**
  - In the slices, a path's starting position against equilibrium explains most of its two-year return
    (correlation −0.69). Starting from BTC's real position, the model expects a fall.
  - The continuation's volatility band includes the real 45%, at its median (60th percentile with the third version).
    With the first version it was 50–59% and excluded it.
  - The continuations' max drawdown rose from 51% to 55%, closer to the real 56%.

**Volatility vs history, per year** (`synth/yearly_compare.py`): Binance hourly against 40 F4 paths from 2016.

| year | hourly vol: real / F4 median [10–90%] | median 30-day vol: real / F4 | hours > 5% per year: real / F4 | largest hourly move: real / F4 median |
| --- | --- | --- | --- | --- |
| 2018 | 97% / 95% [77, 115] | 67% / 86% | 50 / 40 | 10.9% / 12.1% |
| 2019 | 66% / 63% [52, 79] | 60% / 55% | 16 / 10 | 9.4% / 8.9% |
| 2020 | 75% / 70% [53, 86] | 52% / 66% | 18 / 13 | 20.1% / 8.9% |
| 2021 | 86% / 68% [58, 93] | 71% / 60% | 16 / 14 | 11.6% / 9.0% |
| 2022 | 64% / 68% [49, 79] | 65% / 59% | 6 / 12 | 7.2% / 8.5% |
| 2023 | 43% / 50% [36, 58] | 40% / 46% | 5 / 3 | 6.4% / 6.6% |
| 2024 | 53% / 51% [39, 60] | 50% / 46% | 0 / 2 | 4.7% / 6.4% |
| 2025 | 44% / 48% [40, 56] | 40% / 44% | 1 / 3 | 5.0% / 6.3% |
| 2026 (to 10-31) | 42% / 45% [35, 55] | 40% / 42% | 0 / 1 | 4.9% / 6.0% |

**What the comparison shows**

- **Every year is inside F4's band.** Against the third version, F4 runs 1–3 pp hotter in every year (2026: 0.8).
  - 2018–21 are 2–18 pp below real: 2021 at 86% real against an F4 median of 68% is the widest gap, now inside the
    band (58–93%).
  - 2022–23 are 4–7 pp above real.
  - 2018's median 30-day volatility is still high (86% against 67%).
- **2024–26 is close.** Hourly volatility is within 2–3 pp, and median 30-day volatility within 2–4 pp. Hours beyond
  5% are a little above real, and the largest hourly move (6.0–6.4% against 4.7–5.0%) is further above it than with
  the third version (5.3–6.1%).
- **The bands are wider than with the second version** (2023: 36–58% against 44–67%). The volatility regime now
  wanders more from path to path.
- **Per-year hourly kurtosis.** F4's 10–90% band is about 13–31. Real years with one extreme event sit above it: 2020
  (128, the March crash's 20% hour), 2019 and 2023 (29). In 2018–21 F4 has fewer hours beyond 5% than real; from 2022
  on it has more.

**Return distributions, 1 hour .. 1 week** (`synth/distribution_compare.py`). This is the comparison of the F4
report's Figure 4: the distribution of log returns over 1 h, 4 h, 12 h, 1 day, 3 days and 1 week. The report used one
F4 path (seed 42); here there are 40, with a 10–90% band across them. Returns overlap (one per hour). Two spans:

- **2017-08-17 .. 2026-10-31:** Binance hourly against F4 run from 2016.
- **2024-11-30 .. 2026-11-30:** real against F4 slices and F4 continuations from the real price.

![Return distributions 2017-2026](results/distributions/history.png)

![Return distributions 2024-2026](results/distributions/2y.png)

*Probability density of log returns per horizon, log scale. Blue: real. Orange: F4 slices from 2016 (all paths
pooled; band: 10–90% of paths). Green: F4 continuations from the real price. Titles give each sd (F4: the median
path).*

Volatility level, the sd of log returns (F4: median [10–90%] of paths):

| horizon | real 2017–26 | F4 2017–26 | real 2024–26 | F4 slice 2024–26 | F4 continuation 2024–26 |
| --- | --- | --- | --- | --- | --- |
| 1 hour | 0.76% | 0.73% [0.68, 0.80] | 0.48% | 0.49% [0.45, 0.57] | 0.48% [0.42, 0.54] |
| 1 day | 3.52% | 3.38% [3.12, 3.76] | 2.25% | 2.35% [2.05, 2.71] | 2.28% [2.00, 2.62] |
| 1 week | 9.31% | 9.43% [8.76, 10.55] | 5.74% | 6.47% [5.71, 7.69] | 6.34% [5.61, 7.40] |

Shape, in units of each path's own sd (so level differences drop out):

| | real 2017–26 | F4 2017–26 | real 2024–26 | F4 slice 2024–26 | F4 continuation 2024–26 |
| --- | --- | --- | --- | --- | --- |
| 1-hour moves beyond 3 sd | 1.94% | 1.90% [1.83, 1.96] | 1.85% | 1.89% [1.79, 1.98] | 1.88% [1.73, 1.97] |
| 1-hour moves beyond 5 sd | 0.48% | 0.48% [0.45, 0.52] | **0.35%** | 0.43% [0.36, 0.50] | 0.43% [0.36, 0.52] |
| 4-hour moves beyond 3 sd | **1.98%** | 1.86% [1.74, 1.95] | 1.92% | 1.76% [1.59, 1.88] | 1.75% [1.62, 1.94] |
| 1-day moves beyond 5 sd | 0.24% | 0.28% [0.18, 0.37] | 0.05% | 0.16% [0.06, 0.32] | 0.22% [0.05, 0.45] |
| 99.9th-percentile 1-day move | 6.1 sd | 6.4 sd [5.7, 7.1] | 4.7 sd | 5.4 sd [4.7, 7.7] | 6.1 sd [4.7, 8.0] |
| excess kurtosis, 1 hour | 37.1 | 25.0 [18.9, 39.6] | 11.4 | 16.7 [11.5, 23.6] | 18.0 [12.1, 28.0] |
| excess kurtosis, 4 hours | 21.2 | 14.7 [11.5, 23.9] | 6.7 | 8.6 [6.2, 19.7] | 10.8 [7.4, 18.3] |
| excess kurtosis, 1 day | 9.7 | 8.8 [5.3, 16.3] | 2.8 | 3.9 [2.3, 16.3] | 5.7 [2.5, 15.6] |

Every horizon and statistic is in `results/distributions/distribution_compare.csv`. With the second version, the
4-hour and 1-day kurtosis over 2017–26 were 9.3 [7.5, 13.6] and 4.8 [3.5, 7.9]; with the third, 14.0 [10.0, 23.8] and
7.3 [4.7, 15.1].

**What the distributions show**

- **Similar: the core and the scaling across horizons.** The central parts overlap at every horizon, and volatility
  builds up from hours to weeks at the right rate.
- **Similar: the level.**
  - 2017–26: F4 is within 1–4% of real at every horizon (4% low hourly and daily, 1% high at a week), with real inside
    the band.
  - 2024–26: slices and continuations match real at 1 hour to 1 day to within 0–4%, and are 10–13% high at a week
    (real at the 12th–17th percentile).
- **Similar: the multi-hour tails over 2017–26.** Real's kurtosis is inside F4's band at every horizon (4 hours: 21
  against 15 [12, 24]; 1 day: 9.7 against 8.8). The 99.9th-percentile daily move is 6.4 sd against 6.1 sd real.
- **What remains: the multi-hour shoulder.** Real BTC has slightly more moderate moves (beyond 3 sd) at 4–12 hours:
  1.98% against 1.86% at 4 hours, with real at the 97th percentile over 2017–26.
- **2024–26 (to 2026-11-30, before the Dec 2–5 fall) was calmer in the tails than F4, and the cascades widen the gap.**
  - Real BTC's hourly kurtosis in these two years is 11, against 37 over its whole history. F4 at the same dates has
    17–18 (14–15 with the third version), with real at the 5th–10th percentile.
  - F4 has more hourly moves beyond 5 sd (0.43% against 0.35%, real at the 0–3rd percentile), more daily moves
    beyond 5 sd (0.16–0.22% against 0.05%), and a larger 99.9th-percentile daily move (5.4–6.1 sd against 4.7).
  - The kurtosis is still inside F4's band at every horizon, with real at the 5th–25th percentile.

**The fall of 2026-12-02 .. 12-05** (`synth/dec2026_move.py`, `results/dec2026_move/`, with data to 2026-12-05
20:00, the end of the kline cache).
- **The event:** BTC fell 31.1% over 72 hours and 20.5% over 24, with a worst hour of −5.1% on Dec 3. It came out of a
  month at 67% volatility and ended at $43.2k.
- **What it is set against:** episodes at least as deep (merged within 7 days) in the real history since 2017, in 300
  F4 paths from 2016 over the same dates, and in 2,000 F4 continuations from 2024-11-30.

![The fall of 2026-12-02 .. 05 against F4](results/dec2026_move/move.png)

- **The 72-hour fall is in F4's tail, about half as frequent as in real BTC.**
  - **72 hours:** falls this deep come 0.54 times a year in real BTC since 2017 (four before: 2017-09, 2017-12,
    2018-02, 2020-03). F4 has 0.28 a year from 2016, and 0.12 a year in its continuations' calmer 2024–26 regime.
  - **24 hours:** real 0.75, F4 0.57, continuations 0.16.
  - **4 and 9 hours:** F4 has as many as real or more (9 hours: 0.91 against 0.54).
  - **Against the volatility of the month before:** F4 has two thirds of real's rate at 1–9 hours, and under half at
    24–72 hours (72 hours: 0.15 against 0.32 a year).
- **The price level is at the edge.**
  - $43.2k is at the 0.1% quantile of the continuations (median $75k, 10–90% $62–90k; the lowest path $41.5k).
  - It is at the 0.3% quantile of the F4 paths from 2016.
  - Since 2026-01-01, BTC is down 51% against an F4 median of −6%, at the 0.1% quantile.
  - This is F4's pull toward its $75k equilibrium (section 6). Cascades are short and do not change it.
- **The scans' windows run to 2026-12-05 20:00** (`SCAN_END=1205`). Past 2026-11-30 their F4 paths continue with
  fresh seeds: F4 does not keep a seed's path when the run is longer.

**Fast crashes: the fifth version's cascades** (`synth/cascade_compare.py`, `results/cascade_compare/`). This counts
crash episodes per year (merged within 14 days) in real BTC and in F4 with and without cascades, on the same seeds:
200 paths from 2016 over 2017-08-17 .. 2026-12-05, and 1,000 continuations from 2024-11-30. A 30-day drop is the
price against its trailing 30-day high; on 2026-12-05 it was −48%. For F4 continuations, the brackets give the share
of paths with at least one.

| | 72 h fall ≥20% | ≥25% | ≥30% | ≥40% | 30-day drop ≥30% | ≥40% |
| --- | --- | --- | --- | --- | --- | --- |
| real, 2017–26 | 1.61 | 1.08 | 0.65 | 0.11 | 1.40 | 0.75 |
| F4 from 2016, with cascades | 1.28 | 0.63 | 0.33 | 0.07 | 1.65 | 0.68 |
| F4 from 2016, without | 1.02 | 0.42 | 0.18 | 0.02 | 1.50 | 0.59 |
| real, 2024-11-30 .. 2026-12-05 | 0.99 | 0.50 | 0.50 | 0 | 0.99 | 0.50 |
| F4 continuations, with cascades | 0.41 (56%) | 0.22 (35%) | 0.14 (24%) | 0.04 (7%) | 0.87 (84%) | 0.20 (34%) |
| F4 continuations, without | 0.15 (25%) | 0.04 (7%) | 0.01 (2%) | 0.00 (0%) | 0.69 (76%) | 0.11 (20%) |

Real 72-hour falls of 20% or more since 2017 (15): 2017-09, 2017-11, 2017-12, 2018-02, 2018-03, 2018-11, 2020-03
(−48%), 2021-01, 2021-02, 2021-05, 2022-06, 2022-11, 2024-08, 2026-02-05 (−20%) and 2026-12-05 (−31%).

![Fast crashes in real BTC and F4](results/cascade_compare/cascades.png)

*Left and middle: crash episodes per year against their depth, real against F4 with and without cascades (log
scale; real 2024–26 had no 40% fall). Right: the share of each 72-hour fall regained at the highest price of the next
5 days, as a cumulative distribution.*

- **Cascades roughly double the fast 25–30% falls, but F4 still has about half of real's rate.** Over 2017–26, falls
  of 25% or more in 72 hours go from 0.42 to 0.63 a year against 1.08 real; falls of 30% or more from 0.18 to 0.33
  against 0.65. The 30-day drops were already close to real and change little.
- **In the scans' span the difference is large:** 24% of continuations now have a 30% fall within 72 hours, against
  2% before. Real BTC had one in these two years.
- **The rebound is somewhat weaker than real's.**
  - After falls of 20% or more, F4 regains a median 46% of the fall by the 5-day high [10–90%: 16–92%]. Real
    regains 55% [27–87%] (11 crashes with 14 days after them).
  - 21% of F4 crashes regain under a quarter, against 9% real (1 of 11).
  - The further fall within 14 days is small in both (median −1% to −3%).
- **There is no second cascade within 30 days** (the cooldown). A second leg like Dec 2–5, two weeks after the fall
  of Nov 10–20, can come only from ordinary volatility.
- **What this does to policy choices** is in `scans/opt_cma/README.md` (F4 with cascades). In short, the policies'
  tails all rise, but their order does not change. The high-storm-RPF driver that ended deep on the real Dec fall is
  shallower than f4-drv's best in F4's cascades, as it is on F4 without them.

**Fast moves by year: the sixth version and Generator A** (`synth/fastmove_years.py`, `results/fastmove_years/`).
Each calendar year 2018–2026 against 400 F4 paths of each version and 100 same-year Generator A paths, built as the
per-year scans build them: F4 from the real price on 1 January, Generator A from the year's own weeks. Episodes are
merged within 14 days; "calm" means the 30 days before the move stayed within a 15% range, so moves in a year's first
30 days are never calm. Means over the nine years, per year:

| | real | F4 eighth | F4 seventh | F4 sixth | F4 fifth | Gen A |
| --- | --- | --- | --- | --- | --- | --- |
| volatility | 64% | 64% | 64% | 62% | 62% | 62% |
| 6 h rises ≥5% / falls ≥5% | 6.9 / 7.2 | 5.7 / 6.0 | 5.7 / 6.0 | 5.6 / 5.7 | 5.4 / 5.7 | 7.4 / 7.3 |
| 72 h rises ≥20% | 2.2 | 1.8 | 1.7 | 1.6 | 1.4 | 2.1 |
| — after a calm month | 0.23 | 0.11 | 0.11 | 0.13 | 0.01 | 0.12 |
| 72 h falls ≥20% / ≥30% | 1.35 / 0.45 | 1.42 / 0.40 | 1.37 / 0.36 | 1.24 / 0.33 | 1.17 / 0.29 | 1.24 / 0.37 |
| largest 72 h rise / fall in the year | 27% / 26% | 27% / 25% | 27% / 25% | 27% / 24% | 25% / 24% | 25% / 23% |
| deepest fall below the 30-day high | 42% | 40% | 40% | 39% | 39% | 37% |

- **Generator A matches each year's counts best,** but it is built from that year's weeks: it cannot miss what
  happened, nor produce what did not.
- **F4 has about 20% too few 6-hour moves, both ways, in almost every year** (the real year is above F4's median in
  7–8 of 9), and about 28% too few 72-hour rises. Volatility, 72-hour falls and the year's largest rise are close.
- **The sixth version brings calm-month pumps** to Generator A's rate (0.13 a year, from 0.01) and the year's
  largest rise to real's.
- **F4 covers the extremes better.** The real year's largest 72-hour rise and fall and its deepest 30-day fall lie
  outside the 5–95% range of the sixth version in 2 of 27 year-checks (about chance), of Generator A in 8: its paths
  reshuffle the same weeks and are too alike. In 2026 the real largest fall (31%) beat every Generator A path.
- **Both are too shallow in crash years:** the 30-day falls of 2020 (60%) and 2026 (48%) sit at the 94–99th
  percentile of both, and March 2020's 48% in 72 hours is beyond F4 (99th percentile).
- With nine years and 0–6 events a year, each year's comparison is coarse. The sixth version's squeezes and cascades
  were calibrated on 2017–26 events.
- **The seventh and eighth versions** raise volatility to real's on average (mostly as a level shift: 2018, 2022, 2023
  and 2025 now run above real, 2021 below), bring 72-hour falls to real's rate, and deepen crash years a little: the
  deepest 30-day fall of 2020 (real 60%) and 2026 (48%) still sits at the eighth version's 95th and 90th percentile.
  The 6-hour moves stay about 17% short.
- **Squeeze shape** (`synth/squeeze_anatomy.py`, `results/squeeze_anatomy/`): against the three real calm-month pumps
  (2019-03-31, 2023-01-11, 2026-08-18), the sixth version's squeezes were too big, too fast over 6–24 hours and too
  choppy. From the seventh on, size, speed and pullbacks bracket the real ones, but the climbs are too straight
  (variance ratio over 72 h: median 11 against 5.4–8.5 real) with too-small hourly candles (largest hour 3.2% against
  4.0–7.6%).

## 5. Generated paths through the pool

The finalist window 2025-03-24 .. 2026-11-08, with the bootstrap downscaling on the Pyth texture, run as cbBTC with
crvUSD = 1:

![F4 sliced from 2016](results/f4slice-trajectories.png)

*A: price paths. B: rolling 30-day volatility, real against the F4 median and 10–90% band. C: tail of hourly moves.
D: cbBTC yb_apy_par against each path's hourly volatility.*

| paths | cbBTC yb_apy_par: median | 10–90% | range | below the real 5.43% | hourly vol: median [10–90%] |
| --- | --- | --- | --- | --- | --- |
| real tape | 5.43% | | | | 41.1% |
| F4 slice from 2016, 40 | 5.72% | 3.75–9.42% | 2.60–18.9% | 40% | 44.3% [40.6, 53.1] |
| F4 continuation from the real price, 20 | 5.88% | 3.89–9.88% | 2.39–11.8% | 40% | 43.2% [38.8, 52.6] |
| *second version: slice, 40* | *6.18%* | *4.82–9.57%* | *3.52–16.3%* | *35%* | *45.5% [42.3, 53.0]* |
| *first version: slice, 40* | *8.48%* | *4.40–15.72%* | *2.74–31.0%* | *30%* | *55.1% [40.3, 70.7]* |

![F4 continued from the real price at 2025-03-24](results/f4-trajectories.png)

- **Return follows volatility, and history sits on the curve.** Correlation 0.90 (slices) and 0.96 (continuations);
  the real tape, at 41% and 5.43%, lies among the generated paths of that volatility.
- **No needles.** The largest hourly move is a median 6.3% in the slices (at most 14%) and 5.6% in the
  continuations (at most 9%), against 7–20% with the first version. The top path earns 19%; with the first version
  it earned 31%.

## 6. Two years to today: 2024-11-30 .. 2026-11-30

The live pools have run these parameters for only 9 days, so the reference is the simulation on a real tape. Here it
is two years long, the 730 days to today, and is compared with F4 paths over the same 730 days (`synth/windows.py`,
`synth/run_windows.py`).

**Inputs for both sides come from Binance 1 s klines**, because the Pyth data starts only in March 2025:

- **Feed and tape:** the feed is the last BTCUSDT trade before each second (Binance and Pyth agree to about 1 bp, with
  no lead or lag). The tape samples the same series at the 12 s slots.
- **crvUSD:** fixed at 1.
- **Pool:** the cbBTC template at the window's opening price, $97,460.
- **Generated paths:** F4 continuations from $97,460 and F4 slices from 2016 (rescaled to $97,460). Each takes its
  sub-hour texture from the window's own hours.

**Checks**

- **Kline inputs vs Pyth:** on the finalist window, the kline-built inputs give 5.02% against 5.43% from the
  Pyth-based ones, so the Binance feed reads about 0.4 pp lower.
- **Downscaling:** the real hourly path with other hours' texture gives 6.48–6.54% against 6.85% on the real tape,
  the same ~0.35 pp low as before.

![Two years to today: continuations](results/windows/2y-f4.png)

*F4 continued from the real price. A: price paths. B: rolling 30-day volatility. C: tail of hourly moves. D: cbBTC
fundamental return against each path's hourly volatility.*

![Two years to today: slices](results/windows/2y-f4slice.png)

*The same for F4 slices from 2016.*

| 2024-11-30 .. 2026-11-30 | real | F4 continuation, 40: median [10–90%] (real's rank) | F4 slice, 40: median [10–90%] (real's rank) |
| --- | --- | --- | --- |
| **cbBTC yb_apy_par (fundamental)** | **6.85%** | **5.42% [3.42, 7.65]** (85%) | **5.91% [4.20, 9.21]** (68%) |
| BTC total return | −38% | −26% [−38, −12] (10%) | −4% [−22, +26] (0%) |
| BTC max drawdown | 56% | 51% [46, 60] (70%) | 49% [39, 58] (82%) |
| hourly volatility, annualised | 45% | 43% [37, 49] (60%) | 45% [41, 53] (48%) |
| median rolling 30-day volatility | 41% | 39% [33, 45] (60%) | 42% [37, 49] (48%) |
| hourly kurtosis | 14 | 18 [15, 28] (8%) | 17 [13, 23] (18%) |
| hours with a move over 5% | 1 | 3 [0, 7] (12%) | 2 [1, 9] (10%) |
| largest hourly move | 5.0% | 6.4% [4.8, 8.5] (12%) | 6.7% [5.0, 8.8] (10%) |
| largest 7-day drop | 30% | 23% [19, 34] (80%) | 26% [20, 40] (60%) |
| worst 7-day price_scale gap | 20% | 40% [18, 72] (15%) | 37% [20, 60] (12%) |
| redemption-value drawdown in BTC (hourly) | 10% | 21% [7, 50] (28%) | 19% [6, 42] (18%) |
| worst 60-day fundamental return, annualised | +1.2% | −1.1% [−4.7, +0.2] (98%) | −1.0% [−3.7, +1.0] (90%) |

*The second version gave 5.96% [3.84, 7.24] (continuations) and 6.21% [5.11, 9.11] (slices), with gaps of 38% and
35% and redemption drawdowns of 19% and 18%. The first version's slices gave 8.16% [4.50, 13.80] at 54% [41, 70]
hourly volatility, 14 hours over 5%, a 43% worst gap and a 25% redemption drawdown. The controls (real hourly path,
other hours' texture) give 18–19%, 6% and +0.6 to +1.0% on the last three rows.*

**What the two years show**

- **The return is in BTC; the price fall is in USD.** The fundamental return is measured in BTC at price_scale, and an
  LT keeps the BTC exposure. Over the two years an LT went from 1 to 1.1416 BTC while BTC fell 38% in USD, so in USD
  it lost 0.616 × 1.1416 − 1 ≈ 30%.
- **The real run ends without a price_scale gap.** price_scale ends at 59,691 against a 60,020 market (−0.5%), and the
  fundamental and redemption values end equal, at 1.1416 BTC per initial BTC. This run followed the November drop
  (gap at most 4.9% after 11-09). The run started in March 2025 ended 22% off on the same tape; this one was stuck
  at 35% on 2026-02-06 instead: the gap is path-dependent.
- **No gap leaves a pending cost to the fundamental value.** In both runs the pool's virtual price sits at its
  LP-protected floor (lp_xcp_profit) all the time. Rebalancing spends the unprotected share of profit and the
  donations as they come, and never goes below that floor. A gap therefore takes longer to close, at no charge to the
  fundamental value, so end-of-window gaps do not bias the fundamental returns compared here.
- **The YB return is close, and F4 reads a little low.**
  - The real 6.85% is at the 85th percentile of the continuations and the 68th of the slices.
  - Matched for volatility, a fit across the paths gives 5.8% (continuations) and 5.9% (slices) at the real 45%. The
    re-textured real path gives 6.5% and the real tape 6.85%.
  - The downscaling explains 0.35 pp of the shortfall. The other 0.6–0.7 pp comes from the F4 paths themselves.
  - Against the second version, the medians moved down 0.3–0.5 pp and the volatility-matched fits 0.1–0.3 pp. Each
    median's standard error is 0.26–0.34 pp, so the change is at the edge of sampling noise.
- **The price trajectory is plausible only for the continuation.** It falls a median 26%, and the real −38% is at
  its 10th percentile. The slices, which ignore where BTC stood against equilibrium, never fall that far.
- **The pool is still stressed about twice as much on F4 paths as on the real tape. The generator update did not
  change that.**
  - The worst 7-day price_scale gap is 37–40% against 20%, with real at the 12–15th percentile. The redemption
    drawdown is 19–21% against 10%.
  - Most F4 paths have a slightly negative 60-day stretch of the fundamental value; the real tape has none.
- **The stress does not come from bigger moves.**
  - Real BTC's largest 7-day drop, 30%, is bigger than the F4 median (23–26%). Its largest 30-day drop, 40%, is close
    to F4's 37–43%. Yet its gap is half of F4's.
  - Across paths, the gap correlates at most 0.5 with any move size checked (largest 7-, 14- and 30-day drops and
    rises, and the sd at those horizons). So it depends mostly on something other than how big the moves are, such
    as their order against price_scale's adjustment.
  - One candidate: F4 trends slightly more over a month. Its 30-day variance ratio is 1.13 against 0.96 real, and
    that ratio correlates 0.23–0.46 with the gap. Real is at the 18–35th percentile there.
**How likely is the real stress?** (`synth/plot_drawdowns.py`, `synth/start_shift.py`)

![Pool stress per path](results/drawdowns.png)

*Each dot is one F4 path; the black bar is the median. Blue dot: the real tape with crvUSD = 1, as the F4 paths have
it. Hollow blue circle: the real tape with the real crvUSD columns, the setup the parameters were chosen on. Aqua
triangles: the real hourly path with other hours' sub-hour texture.*

| redemption-value drawdown | F4 median | F4 10–90% | real tape (crvUSD = 1) | F4 paths at or below real |
| --- | --- | --- | --- | --- |
| 2024-11 .. 2026-11, 40 continuations | 20.6% | 7.5–50.2% | 10.1% | 28% |
| 2024-11 .. 2026-11, 40 slices | 18.9% | 6.2–42.4% | 10.1% | 18% |
| 2025-03 .. 2026-11-08, 20 continuations | 7.9% | 2.2–51.3% | 11.6% | 60% |
| 2025-03 .. 2026-11-08, 40 slices | 19.2% | 8.4–44.1% | 11.6% | 30% |

- **The real stress is well inside the generated distribution.**
  - 18–60% of F4 paths have a redemption drawdown at or below the real tape's; for the gap it is 12–50%.
  - The distributions are wide and skewed: about 7–50% from the 10th to the 90th percentile.
  - A few paths pass 70%. One continuation reaches 107%: its LP marked at the market was briefly worth less than its
    debt, with price_scale at 2.3 times the market.
- **The setup the parameters were chosen on is an outlier.** The fitting range is the finalist inputs'
  2025-03-24 .. 2026-11-09. On it, the real tape with its real crvUSD columns gives a 2.1% drawdown and a 5.5% gap.
  No slice and only 2 of 20 continuations have as low a drawdown. Its close neighbours do not:
  - **The same tape with crvUSD = 1:** 11.3–11.9% and 22–24%, at every start from 0 to 28 days later.
  - **The same hourly path with other hours' texture:** 3–7% and 12–20%, with or without the real crvUSD.
  - **The real tape and crvUSD started 28 days later:** 8.6% and 23.7%. Starts 0–21 days later keep 1.8–2.1%.
  - **The same run carried on to 2026-11-29**, three weeks past the fitting range: 12.1% and 22.7% (section 2).
- **That is what selection on this tape would look like.** The test below confirms it.

**Nearby parameters on the fitting tape** (`synth/param_neighbourhood.py`, `synth/plot_param_neighbourhood.py`). The
same real tape, 2025-03-24 .. 2026-11-08, was run with 121 parameter sets:

- **Candidates:**
  - the live point;
  - each of 14 parameters moved alone by ×0.8, ×0.9, ×1.1 and ×1.25 (capture by −0.10 .. +0.10);
  - 64 points with all 14 parameters moved at once, within ±15% (capture ±0.04).
- **Starts:** 0, 1, 2, 3, 5 and 7 days after 2025-03-24 with the real crvUSD, and day 0 with crvUSD = 1.

![Live parameters vs nearby ones on the fitting tape](results/param_neighbourhood.png)

*A: redemption drawdown with one parameter moved; the blue line is the live point. B: the 64 points moved together,
per start; blue: the live point.*

| fitting tape, 2025-03 .. 2026-11-08 | live: drawdown / gap / yb_apy_par | 64 nearby points: drawdown median [10–90%] | nearby points at ≤ 3% drawdown |
| --- | --- | --- | --- |
| real crvUSD, start +0 d | 2.1% / 5.5% / 5.20% | 2.2% [1.3, 16.9] | 56% |
| real crvUSD, starts +1 .. +7 d | 1.8–2.1% / 5.5–6.9% / 4.97–5.13% | 2.5–3.7% [1.3–1.6, 16.9–17.3] | 47–52% |
| crvUSD = 1, start +0 d | 11.6% / 22.5% / 5.43% | 12.0% [1.4, 19.0] | 23% |

- **Moving the start by up to a week changes little.** Each parameter set keeps nearly the same drawdown
  (correlation 0.9 between start +0 and +7 days), and the live point stays at 1.8–2.1%.
- **The outcome splits.** A parameter set either keeps the drawdown at about 1–3%, or falls to 4–19% (mostly
  about 5–7% or 16–19%), as the pool's price_scale gets stuck behind the market in some episode. About half of the ±15%
  neighbourhood falls into the bad mode.
- **The live point sits next to the edge in several directions.**
  - **No effect within ±25%:** fallback fee, relax time, report lifetime, donation APY, adjustment step max, ma_time.
  - **RPF:** 10% higher (0.495) gives a 17.3% drawdown; 10% lower gives 1.4%.
  - **Base fee:** 20% lower gives 16.6%.
  - **Slow EMA half-life:** 10% shorter gives 5.4%, 20% shorter 16.8%.
  - **Trend gate:** 10% lower or higher gives 4.3–4.9%.
  - **Others:** step cap 10% lower gives 4.6%, capture +0.05 gives 6.4%, fast EMA half-life 10% longer 5.5%, and a
    releverage fee 25% higher 6.2%.
- **RPF decides most of it.** In the 64-point cloud:

  | RPF | at ≤ 3% drawdown, real crvUSD | at ≤ 3% drawdown, crvUSD = 1 |
  | --- | --- | --- |
  | 0.38–0.42 | 90% | 52% |
  | 0.42–0.45 | 75% | 25% |
  | 0.45–0.48 (live 0.45) | 40% | 0% |
  | 0.48–0.52 | 6% | 0% |

- **Yield is bought with stress, and the live point is where a capped search lands.**
  - Across the cloud, yield and drawdown rise together (correlation 0.67 with the log drawdown).
  - Points whose gap stays under 15% earn a median 4.11%; those above it earn 5.55%.
  - The live point earns 5.20%, at the 84th percentile of the points under the cap.
  - Maximizing yield subject to a gap cap on this tape puts the choice on the good side of the edge, right next to it.
- **The edge belongs to the tape.** With crvUSD = 1 the good region shrinks from 56% to 23% of the cloud and moves to
  lower RPF. 14 of its 15 points are also good with the real crvUSD; the live point falls out.
- **So the parameters are overfit in a specific sense.** They are not a lone needle: about half the neighbourhood
  shares their low stress on this tape. But they sit at the edge of a cliff whose position depends on the exact tape.
  Small changes tip the run to a 3–17% drawdown, most of them to 12–17%, close to the F4 medians (19–21%):
  - to the tape: crvUSD fixed at 1, other sub-hour texture, a start four weeks later, or three more weeks of data;
  - to the parameters: RPF +10% or base fee −20%.
- **So the larger stress on F4 paths may well be realistic.** A parameter search on F4 paths will weigh gap and
  drawdown criteria more heavily than the fitting tape did, and it should: a search scored on one tape picks points
  at that tape's edge. Not tested here: pool reserves that already exist at the start (equivalent to trading before
  it).

## 7. Donation APY × RPF over 2026 on 100 F4 variants

The full scan is in `scans/don_rpf_2026/` (README, figures, an interactive explorer). It covers cbBTC with the live
parameters except donation APY (0.10–2.00%) and RPF (0.20–0.60), a 39 × 41 grid. Each cell runs over
2026-01-01 .. 2026-11-30 on the real tape and on 100 F4 variants: the section 6 continuations, cropped to 2026. It
ran on the cluster in 12 minutes.

![Yield vs price tracking, 2026](scans/don_rpf_2026/results/frontier.png)

- **At the live cell, the real 2026 yield is typical, and its stress is on the high side.** The real tape gives
  4.85% against an F4 median of 5.19% (real at the 44th percentile). Its worst gap, 32%, and redemption drawdown,
  17%, are at the 70–77th percentile. The live cell keeps the gap within 15% on 27% of the variants.
- **Yield and price tracking trade off across the whole plane.** Higher RPF and lower donation mean more yield and
  less tracking.
- **The best F4 median yield when 90% of variants keep the gap within 15% is −1.0%.** It rises to 2.9% when 50%
  must keep it within 15%, and to 4.4% when 75% must keep it within 30%. fxopt's default mask, applied with 90%
  confidence, rules out positive yield in this plane. Other parameters would have to move too.
- **The real tape alone picks an edge cell again.** Its best cell under the 15% mask (donation 1.90%, RPF 0.56:
  5.34%) keeps the gap within 15% on only 30% of the variants.

**Price pressure instead of a mask.** The YB position puts pressure on crvUSD when its debt exceeds the crvUSD in the
pool; the protocol pays incentives on that amount (about 20% APR) and nothing otherwise. A harness patch
(`patches/harness-yb-pressure.patch`, a separate evaluator; the other metrics are bit-identical) records it hourly as a
share of the YB value, and the APR net of incentives at rate r is `expm1(log1p(yb_apy_par) − r × average share)`.

![YB APR net of the price-pressure cost, 2026](scans/don_rpf_2026/results/pressure.png)

- **At the live cell, the pressure averages 2.4% of the YB value at the F4 median, 13.9% on the real tape** (84th
  percentile). At 20% the net APR is 4.18% at the F4 median (from 5.19%), 0.89% for the worst 10%, and 1.97% on the
  real tape (from 4.85%).
- **The cost comes from falling years.** At donation 0.10%, RPF 0.60 it is a median 6.5 pp in the paths where BTC
  fell more than 20% and 1.5 pp where it rose. Real 2026 (−31.5%) is such a year: its pressure is at the 84th–93rd
  percentile of the F4 paths.
- **The median net APR is highest at the corner of the grid** (0.10% / 0.60: 9.00% at 20%) and still rising there;
  the grid should extend past it. The 10%-worst level prefers 0.45% / 0.58 at 20% (2.44% against the live 0.89%), but
  with 100 paths that difference is not yet significant (bootstrap 90% interval includes zero).

## What this means for using generated paths

- **The comparison is on the fundamental value.** Every YB return in sections 3–6 is `yb_apy_par`, the fundamental
  value at crvUSD = 1, not the redemption value.
- **The method is sound for this pool.** Returns respond to the volatility a path carries, and history falls where the
  generated paths say it should. Statistics over many generated paths are meaningful; they are statistics over
  volatility regimes.
- **For simulations from today, use continuations from the real price.** They match 2024–26 BTC in volatility,
  return distributions and the direction of the trend, and they carry where BTC stands against the model's
  equilibrium. Slices from 2016 remain useful for the full range of regimes.
- **Crashes (fifth version, 2026-12-10):** F4's deleveraging cascades roughly double its fast 25–30% falls, to about
  half of real BTC's rate, with rebounds a little weaker than real's (section 4). They change how often a path holds a
  crash, not which policies come out shallower in one. On the cascades, the policy that ended deep on the real fall
  of 2026-12-02 .. 05 comes out shallower, so F4 cannot stand in for that check (`scans/opt_cma/README.md`).
- **The generated distribution is F4's, not a forecast.**
  - Over two years its continuations span 37–49% hourly volatility (10–90%).
  - Its tails now match BTC's over 2017–26, and are a little fatter than those of the calm 2024–26.
  - The pool is stressed about twice as much as on the real 2024–26 tape at the median. But the real tapes fall
    inside F4's range (12–60% of paths are below them), and the setup the parameters were chosen on falls below
    nearly all of it.
  - Whether that is the right stress set for choosing parameters is a choice to make before a parameter search, not a
    bug to fix silently. A search that scores only the fitting tape would see much less stress.
- **Biases to remember:**
  - The bootstrap reads about 0.4 pp low, and the F4 paths about another 0.6–0.7 pp at matched volatility.
  - The sub-hour texture comes from the window being compared, so the control is partly in-sample.
  - crvUSD is fixed at 1. That barely moves the return but can move the stress metrics a lot on a single tape
    (section 2).
  - **Generated paths have no clock.** F4 deliberately has no time-of-day or weekday pattern. The bootstrap picks
    real hours by volatility, not by calendar position, so the paths keep none either. Real BTC in 2024–26 has one
    (the F4 report: 2.2× between the busiest and quietest hour of day, 1.7× between weekdays and weekends). The F4
    report suggests applying a calendar multiplier outside the generator if a test needs it; none is applied here.
- **For a parameter search:** fxopt evaluates a grid of policy parameters per run. Generate a fixed set of paths
  once (about 1.3 GB of inputs each, about 15 s per path per worker) and run the grid on every path. Score the
  stress criteria over all paths (a quantile, not one tape): on a single tape a capped search picks a point at that
  tape's edge (section 6).

## Reproduce

```sh
cd ~/Projects/yb-research-scripts/yb-llamalend/curve-fx-sim/curve-fx-optimization
git lfs pull --include="data/market/pyth/btcusd-20261109/reports-20250324-20261109.npz,data/market/primitives-d25-20250324-20261109/btc-usdc.npz,data/market/primitives-d25-20250324-20261109/wbtc-factor.npz,data/market/curve-wrapper-oracles-20261112/cbbtc_wbtc_839d.npz"
cd ~/Projects/generator_for_yb_simulations/yb-btc-sim     # curve-fx-sim is a symlink to yb-llamalend's workspace
uv run --project curve-fx-sim/curve-fx-optimization --no-sync python scripts/build_btc_inputs.py
fx() { uv run --project curve-fx-sim/curve-fx-optimization --no-sync "$@"; }
fx fxopt run sim/cbbtc-live-pyth.toml --output runs/cbbtc-live-pyth                    # historical, ~0.5 s
uv run python scripts/build_extended_inputs.py                                          # needs data/binance-1s, data/crvusd-aggregator-202611.csv
fx fxopt run sim/cbbtc-live-pyth-to-20261129.toml --output runs/cbbtc-live-pyth-to-20261129
uv run python scripts/show_results.py runs/cbbtc-live-pyth runs/cbbtc-live-pyth-to-20261129
scripts/fetch_klines.sh && uv run python scripts/build_klines_cache.py                 # 2024-11 .. 2026-12-04 14:00, ~2 GB
SYNTH_SCRATCH=/some/scratch uv run python synth/run_windows.py --window 2y --gen real --method identity
SYNTH_SCRATCH=/some/scratch uv run python synth/run_windows.py --window 2y --gen real --seeds 1-3 --workers 3
SYNTH_SCRATCH=/some/scratch WORKERS=4 synth/run_f4.sh                                   # F4 pool runs, sections 5-6, ~20 min
uv run python synth/plot_window.py 2y f4 && uv run python synth/plot_window.py 2y f4slice  # section 6
uv run python synth/plot_trajectories.py f4 && uv run python synth/plot_trajectories.py f4slice  # section 5
uv run python synth/yearly_compare.py 40                                                # section 4, per year
uv run python synth/distribution_compare.py                                             # section 4, return distributions
uv run python synth/dec2026_move.py                                                     # section 4, the fall of 2026-12-02 .. 05, ~15 min
uv run python synth/cascade_compare.py                                                  # section 4, fast crashes with and without cascades, ~5 min
SCAN_WINDOW=y2024 SCAN_KLINES=$HOME/data/gena-native-ext .venv/bin/python synth/fastmove_years.py 400 100  # section 4, by year (cluster: Generator A)
uv run python synth/fastmove_years.py --add v8                                          # section 4, another F4 version for every year (local)
uv run python synth/fastmove_years.py --table                                           # section 4, the table of all years
SCAN_WINDOW=y2026 uv run python synth/squeeze_anatomy.py v8 squeeze                    # section 4, squeeze shape (real.json: --real on the cluster)
SYNTH_SCRATCH=/some/scratch uv run python synth/start_shift.py                          # section 6, real tape from later starts, ~2 min
SYNTH_SCRATCH=/some/scratch uv run python synth/param_neighbourhood.py                  # section 6, nearby parameters, ~10 min
uv run python synth/plot_param_neighbourhood.py
uv run python synth/plot_drawdowns.py                                                   # section 6, stress per path
fx fxopt shiftclick runs/cbbtc-live-pyth-to-20261129 --ordinal 0 --trace-interval 25 --output runs/cbbtc-live-pyth-to-20261129/trace
uv run python scripts/fundamental_vs_redemption.py runs/cbbtc-live-pyth-to-20261129
SYNTH_SCRATCH=/some/scratch synth/run_all.sh                                            # section 3 controls (and sections 4-5 again)
```

Files:

- **Configs:** `sim/`, one per market, for the finalist window and the extended one.
- **Input builders:** `scripts/`.
- **Synthetic pipeline (`synth/`):**
  - `f4_paths.py`: F4 over a window, as a continuation from the real price (`base_price`) or a slice from 2016.
  - `gens.py`: the hourly generators, including the calibrated `yb-correlations/price_generator.py` and GBM as
    baselines (not run here).
  - `downscale.py`: hourly paths to feed and tape.
  - `run_mc.py`: the Monte Carlo.
  - `yearly_compare.py`, `distribution_compare.py`, `plot_trajectories.py`, `plot_window.py`, `plot_drawdowns.py`:
    the comparisons and figures.
  - `dec2026_move.py`: the fall of 2026-12-02 .. 05 against the real history and F4 (shock frequency and price level).
  - `cascade_compare.py`: fast crashes (72-hour falls, 30-day drops, rebounds) in real BTC and F4 with and without
    its deleveraging cascades.
  - `start_shift.py`: the real finalist tape from later starts, with real crvUSD and with crvUSD = 1.
  - `param_neighbourhood.py`, `plot_param_neighbourhood.py`: the live parameters against 120 nearby sets on the
    fitting tape.
- **Scans (`scans/`), each with its own README:**
  - `don_rpf_2026/`: donation × RPF over 2026 (section 7), and from 2025-01-01;
  - `ema_gate_2026/`: the policy's fast EMA half-life × trend gate over 2026;
  - `reserve_2026/`: a reserve for price_scale moves, refilled by dynamic RPF, against the driver and against a gap
    from which it may be spent (research pool patch `patches/twocrypto-reserve.patch`);
  - `rate_policy_2026/`: a research policy (`policies/rate_lean.hpp`) whose target is the price at a capped speed,
    with and without the reserve;
  - `oracle_2026/`: which oracle feed (Binance, Pyth, a synthetic Pyth) and crvUSD: how a few bp between the
    report and the arbitrage price change the pool (a one-sided fee; on clean paths no lever in either direction);
  - `fee_don_2026/`: the policy's base fee × the pool's donation APY over 2026 and 2025–26;
  - `regime_2026/`: a reserve kept through aftershocks (a gate closed while short-term volatility is high), and
    whether BTC is choppier after big moves (it is, on real data from 2018 to 2024; F4 does not reproduce it);
  - `chop_2026/`: what works on F4 with post-shock choppiness (`enable_post_shock_chop`): every earlier lever
    re-baselined, a reserve gate anchored on shocks, the same grids with the chop off (an A/B on the generator), and
    whether the real tape is consistent with F4;
  - `lib/`: what they share (windows and paths, the cluster runner, the collector, the interactive explorer).
- **Cluster:** `scripts/cluster_build.sh` builds the evaluator on the NixOS blades.
- **Price-pressure, TRD and reserve extensions:** `patches/harness-yb-pressure.patch` adds the `yb_pressure_*` and
  `yb_trd_*` (temporary redemption discount) metrics to the harness, `patches/twocrypto-reserve.patch` and
  `patches/harness-yb-reserve.patch` the research reserve and its regime and shock gates (off by default);
  `scripts/build_pressure_evaluator.sh` copies the harness out of the curve-fx-sim checkout, patches and builds it
  (locally or on the blades) into `build/` (gitignored).
  - `windows.py`, `run_windows.py`: the two-year window (kline-built inputs, real and generated).
- **Results (`results/`):** one JSON line per path, with fxopt metrics and path statistics; hourly paths in
  `*.paths.npz`. `results/f4-v1/` and `results/f4-v2/` hold the F4 results of the first two generator versions;
  `results/realq/` the earlier runs with the real crvUSD series and both markets.
