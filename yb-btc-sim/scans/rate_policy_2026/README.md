# A research price-scale policy: the price as target, at a capped speed (cbBTC, 2026)

The live policy, `report_lean`, chases a target built from two EMAs and a trend gate. With a reserve
(`scans/reserve_2026`) that target spends the reserve as fast as the pool is touched. A slower EMA lags the price in
both directions, so after a reversal it pushes price_scale away from the market.

This scan replaces the driver with a research policy, `rate_lean` (`policies/rate_lean.hpp`):
- **Target:** the price itself, i.e. the fresh oracle report, else the pool's spot. It can optionally be smoothed by an
  EMA, and a deadband can stop small moves.
- **Speed:** price_scale moves toward the target at no more than `rate_per_hour`, however often the pool is touched.
  It never moves away from the market.
- **Spending:** with a reserve, the speed cap is what limits how fast the reserve is spent.
- **Fee:** `report_lean`'s, unchanged.

The policy is research only; nothing like it is on chain yet. `scripts/build_pressure_evaluator.sh` builds its own
evaluator (`build/.../rate-lean/arb_evaluator_f64`). The window, paths and metrics are those of `scans/don_rpf_2026`;
the reserve is that of `scans/reserve_2026`. Shared code is in `scans/lib/`.

## Grids

Every pool parameter is live (donation 0.55%, RPF 0.45), and the fee parameters are live.

| grid | first axis | second axis | results |
| --- | --- | --- | --- |
| `reserve` (default) | reserve 0–4% in 0.2% steps (21), refilled by dynamic RPF | speed cap 0.02–20%/h in steps of ×2^(1/2) (21) | `results/scan.npz` |
| `static` | reserve, not refilled | speed cap | `results/scan-static.npz` |
| `smooth` | speed cap | target smoothing half-life, 5 min to 21 h, in steps of ×2^(1/2) (17); no reserve | `results/scan-smooth.npz` |

The live policy, `report_lean` with no reserve, is the reference. The F4 median nets 2.73% at TRD + pressure 20% and
the worst 10% nets −10.86%; 73% of F4 paths depeg (a 7-day gap above 15%); the real tape nets −0.87%.

## Results

![Reserve x speed cap](results/overview.png)

![Reserve not refilled x speed cap](results/overview-static.png)

![Speed cap x smoothing, no reserve](results/overview-smooth.png)

*Rows: A, the APR with TRD and pressure costs at 20%; B, `yb_apy_par`; C, the average gap; D, the lowest reserve
level. Column 4: along the speed cap with no reserve and with a 1% reserve. The black lines are the live policy.*

**`yb_apy_trd_adj` at 20%: F4 median / worst-10% mean, F4 paths that depeg; the real tape**

| policy | no reserve | 1% reserve, refilled | 1% reserve, not refilled |
| --- | --- | --- | --- |
| **live `report_lean`** | **2.73% / −10.9%, 73%; real −0.9%** | **−1.50% / −6.5%, 0%; real −1.2%** | **0.34% / −4.6%, 47%; real 1.0%** |
| `rate_lean`, cap 0.08%/h | 3.46% / −11.8%, 80%; real −1.9% | −0.46% / −8.5%, 29%; real −5.3% | 2.15% / −8.5%, 60%; real 1.1% |
| `rate_lean`, cap 0.16%/h | 3.23% / −10.1%, 83%; real −1.1% | −0.10% / −5.7%, 14%; real 0.4% | 1.54% / −6.2%, 58%; real 3.0% |
| `rate_lean`, cap 0.32%/h | 3.00% / −8.2%, 74%; real −1.2% | −0.40% / −3.9%, 8%; real 0.8% | 1.49% / −6.3%, 52%; real 2.6% |
| `rate_lean`, cap 1.28%/h | 2.49% / −5.8%, 70%; real 0.5% | −0.88% / −4.5%, 2%; real −0.3% | 0.53% / −6.1%, 44%; real 1.3% |
| `rate_lean`, cap 10.2%/h | 2.32% / −8.3%, 61%; real 4.1% | −1.52% / −5.5%, 0%; real −1.1% | −0.37% / −5.0%, 34%; real −0.2% |

The live rows come from `scans/don_rpf_2026` (wide grid, live cell) and `scans/reserve_2026` (`gate` and `static`
grids at the live 42 bp gate).

- **Without a reserve, the new policy matches or beats the live one.**
  - At 0.1–0.5%/h the F4 median is 3.0–3.5%; at 1–2%/h the worst 10% halve (−5.7% against −10.9%) with the median
    near live (2.5–2.9%).
  - The real tape goes from −0.9% to between +0.5% and +4% at 1–10%/h.
  - About 70% of F4 paths still depeg.
- **A slower cap does make the reserve cheaper, as intended.** With a 1% refilled reserve, the median rises from
  −1.5% at 10%/h to −0.1% at 0.16%/h, and the worst 10% improve to about −4 to −6%. Depegs stay rare: 14% at
  0.16%/h, 8% at 0.32%/h.
  - The median is still about 3 pp below no reserve.
  - Dynamic RPF still recycles profit into rebalancing (25,000–29,000 rebalances a year).
- **Not refilled, the reserve is a one-off cost.** A 1% reserve nets 1.5–2.2% at 0.08–0.3%/h (worst 10% about −6%),
  with half the paths depegging.
- **The trade-off is steep on these paths.** Subject to a worst-10% mean of at least −6% and at most 30% of paths
  depegging, the best medians are about 0.6–0.7%:
  - refilled: 0.2% reserve at 0.23%/h, 0.59%;
  - not refilled: 2.4% reserve at 0.23%/h, 0.73%.

  The real tape nets +0.6% in both, against −0.9% live. Getting from about 70% of paths depegging to about 25% costs
  roughly 2.5 pp of median APR.
- **Smoothing the target does not help.** About an hour of smoothing raises the median a little (to about 3.5%) but
  worsens the tail; from 6 h up the tail is much worse (−13 to −16%). The best setting is little smoothing with a
  cap of about 1–2%/h: median about 3.0%, worst 10% about −6%.
- **Caveat:** F4's 2026 paths mostly come back within the year (`scans/don_rpf_2026`), which rewards a lagging
  price_scale and makes following the price look expensive. The window from 2025-01-01, where most paths fall, is
  the obvious check.

## On the real feeds: growth over time (`growth.py`)

The live policy and four `rate_lean` settings, replayed with full traces on two real feeds:
- **2026 tape:** the scans' real tape, 2026-01-01 .. 2026-11-30, crvUSD = 1;
- **live feed:** the REPORT's run, 2025-03-24 .. 2026-11-29, on the Pyth feed and the on-chain crvUSD aggregator.

The data is in `results/growth-<feed>.npz`.

![YB growth on the real feeds](results/growth.png)

| policy | feed | `yb_apy_par` | TRD+pressure | marked at market | max drawdown (market) | worst 7-day gap | rebalances |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **live `report_lean`** | 2026 | **4.85%** | **−0.87%** | **4.85%** | **17.3%** | **32.3%** | **8,146** |
| `rate_lean` 1.28%/h, no reserve | 2026 | 5.99% | 0.54% | 5.98% | 11.3% | 22.8% | 10,089 |
| `rate_lean` 0.32%/h, reserve 0.4% | 2026 | 1.00% | 0.85% | 1.00% | 1.6% | 1.5% | 29,207 |
| `rate_lean` 0.32%/h, reserve 1% | 2026 | 0.94% | 0.78% | 0.93% | 1.6% | 1.5% | 29,252 |
| **live `report_lean`** | live feed | **5.61%** | **4.91%** | **1.55%** | **12.1%** | **22.7%** | **28,498** |
| `rate_lean` 1.28%/h, no reserve | live feed | 4.69% | 4.25% | 4.69% | 6.0% | 18.3% | 35,508 |
| `rate_lean` 0.32%/h, reserve 0.4% | live feed | 1.10% | 0.99% | 1.10% | 1.7% | 1.6% | 52,112 |
| `rate_lean` 0.32%/h, reserve 1% | live feed | 1.06% | 0.95% | 1.06% | 1.7% | 1.6% | 52,154 |

- **Without a reserve, the profit gate is what stops price_scale, not the cap.**
  - On the 2026 tape, the live policy's price_scale stays near $85k from February to April while BTC trades at
    $63–75k.
  - `rate_lean` at 1.28%/h comes down to about $73k over the same months, far slower than its cap. It has more
    budget left because it did not spend it chasing hour-scale swings.
  - Its drawdown is two thirds of the live policy's on the 2026 tape and half on the live feed. On the live feed it
    ends the run tracked, while the live policy ends it detached (market-marked 4.7% against 1.6%).
- **With a reserve, the cap is the only brake, and price_scale follows the price within about 1.5%.**
  - The withdrawal value never falls more than 1.7% on either feed.
  - It barely grows: about 1% a year against 5–6% at fundamental value without a reserve.
  - The fundamental value steps down each time price_scale chases a fast move (August 2026 on both feeds).
  - The reserve itself is not what is spent: 1% never falls below 0.4%. Dynamic RPF diverts profit into paying for
    the 30,000–52,000 moves.

## Through the fall of 2026-12-03 (`growth.py --feeds dec2026`)

The 2026 tape is extended through the fall to 2026-12-04 14:00, the end of the kline cache. BTC went from $59.4k to
$51.4k in nine hours on 2026-12-03, then to $50.2k the next morning. The table covers 2026-12-03 00:00 ..
2026-12-04 14:00:

| policy | worst gap | gap at the end | worst withdrawal value | fundamental value | reserve |
| --- | --- | --- | --- | --- | --- |
| **live `report_lean`** | **4.3%** | **+0.1%** | **−0.17%** | **+0.24%** | — |
| `rate_lean` 1.28%/h, no reserve | 10.9% | +7.7% | −1.53% | +0.30% | — |
| `rate_lean` 0.32%/h, no reserve | 13.5% | +10.2% | −2.29% | +0.36% | — |
| `rate_lean` 1.28%/h, reserve 0.4% | 4.7% | −0.4% | −0.49% | −0.19% | 0.20% → 0.17% |
| `rate_lean` 0.32%/h, reserve 0.4% | 10.5% | +3.2% | −1.91% | −0.79% | 0.26% → 0.01% |
| `rate_lean` 0.32%/h, reserve 1% | 10.5% | +2.8% | −1.91% | −0.85% | 0.57% → 0.28% |

The withdrawal value and the fundamental value are changes from 2026-12-03 00:00.

![YB growth on the 2026 tape through the fall](results/growth-dec2026.png)

- **The live policy followed the fall.** A fast fall pays the arbitrage fees that fund price_scale's moves. The live
  policy's drawdowns come from slow declines (February to April) that do not pay enough.
- **A speed cap brakes in the wrong place.** A cap of 1.28%/h cannot follow −13% in nine hours. Without a reserve,
  `rate_lean` lagged by 11–14% and ends 8–10% detached.
- **With a reserve, `rate_lean` catches up but pays for it.** At 0.32%/h it lost 0.8% of fundamental value in a day
  and a half, and spent the 0.4% reserve to nothing.
- **The live policy's 2026 figures barely change:** `yb_apy_par` 5.17%, TRD+pressure −0.45%, max drawdown still
  17.3% (from February).

The brake that would help binds on slow drifts, which do not pay for the moves, not on fast falls, which do.


```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
scripts/build_pressure_evaluator.sh                          # both evaluators: report_lean and rate_lean
.venv/bin/python scans/rate_policy_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
SCAN_GRID=static .venv/bin/python scans/rate_policy_2026/run_scan.py --ids 0-100 --dispatch blade-b4,blade-b5,blade-b10 --procs 4 --workers 64
SCAN_GRID=smooth .venv/bin/python scans/rate_policy_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9,blade-b4,blade-b5,blade-b10 --procs 4 --workers 64
uv run --no-sync python scans/rate_policy_2026/collect.py    # and SCAN_GRID=static / smooth
uv run --no-sync python scans/rate_policy_2026/overview.py   # and --scan static / smooth
uv run --no-sync python scans/rate_policy_2026/growth.py     # traced runs on the real feeds -> results/growth.png (local, ~1 h)
uv run --no-sync python scans/rate_policy_2026/growth.py --feeds dec2026 --out growth-dec2026.png   # through the fall of 2026-12-03
uv run --no-sync python scans/rate_policy_2026/growth.py --feeds pyth2026,pyth2026c1 --out growth-feeds.png   # the live Pyth feed, on-chain crvUSD / crvUSD = 1 (scans/oracle_2026)
```

## Explore

```sh
uv run python scans/rate_policy_2026/explore.py                  # reserve x speed cap
uv run python scans/rate_policy_2026/explore.py --scan static    # the reserve not refilled
uv run python scans/rate_policy_2026/explore.py --scan smooth    # no reserve: speed cap x smoothing
uv run python scans/rate_policy_2026/explore.py --gap 1500       # with fxopt's 15% mask: panel C, paths that never depeg
```

The star marks a reference cell (no reserve, 1%/h), not the live policy.
