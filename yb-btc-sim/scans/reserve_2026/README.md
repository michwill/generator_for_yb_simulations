# A reserve for price_scale moves, cbBTC, 2026

The idea: give the pool a reserve it can spend on moving price_scale, and use the policy to decide when to spend it.
With a reserve, depegs become rare: yb-WETH (market 10) shows this on chain. But the reserve is part of LPs'
withdrawable deposits, so spending it is a loss to them, and it should only be spent when necessary. Dynamic RPF
refills it.

The window, paths and metrics are those of `scans/don_rpf_2026`: 2026 on the real tape and 100 F4 variants, the
TRD-discounted APR net of the pressure cost at 20%, and so on. Shared code is in `scans/lib/`.

## The mechanism in the simulator

Two research patches add the mechanism. With the reserve off (the default), every metric is identical to the
unpatched evaluator.
- `patches/twocrypto-reserve.patch`: the pool.
- `patches/harness-yb-reserve.patch`: its fields and metrics.

`scripts/build_pressure_evaluator.sh` builds both.

- **The reserve** (`pool.reserve` = r): spendable headroom of the LP value above the LP-protected floor,
  1 − `lp_xcp_profit` / `virtual_price`.
  - The pool starts with level r: the same balances, with the supply smaller by (1 − r). This is what accumulated
    wash-trading fees with nothing reserved would leave.
  - It is LPs' money and part of the YB position's value from the start, so whatever is spent lowers `yb_apy_par`.
- **Dynamic RPF** (on; `pool.dynamic_rpf` = 0 turns it off): the share of new profit added to the floor is
  RPF × min(1, level / r). An emptied reserve is refilled first; a full one runs at the live RPF (0.45).
- **When it may be spent:**
  - by default, on any price_scale move, as with the pool's ordinary headroom;
  - with `pool.reserve_gap` = g > 0, only on a move made while |price_oracle / price_scale − 1| ≥ g. Routine moves
    stop at the floor `lp_xcp_profit` / (1 − r).

  On chain, g would be a policy parameter that the pool reads.
- **Metrics:** `pool_reserve_avg`, `_min` and `_final` (the level), `pool_reserve_low_share` (time below r/4) and
  `pool_rpf_eff_avg` (the effective RPF).

## Grids

Every other parameter is live. Reserve 0 is the live pool, and the star in the figures marks it.

| grid | first axis | second axis | results |
| --- | --- | --- | --- |
| `gate` (default) | reserve 0–4% in 0.2% steps (21) | trend gate 5.25–475 bp in steps of ×2^(1/2) (14) | `results/scan.npz` |
| `fast` | reserve | fast EMA half-life 0.18–4 h in steps of ×2^(1/2) (10) | `results/scan-fast.npz` |
| `gap` | reserve | reserve gap 0.5–32% in steps of ×2^(1/2) (13) | `results/scan-gap.npz` |
| `ema1` | reserve | a single EMA target (fast = slow half-life; the trend gate then has no effect), 0.25–128 h in steps of ×2^(1/2) (19) | `results/scan-ema1.npz` |
| `emax` | reserve | the live driver (2 h / 5 h, 42 bp gate) with both half-lives scaled ×0.25–×32 in steps of ×2^(1/2) (15) | `results/scan-emax.npz` |
| `static` | reserve, not refilled (static RPF) | trend gate, as `gate` | `results/scan-static.npz` |

`ema1`, `emax` and `static` each set two parameters from one axis value, using fxopt's mapping values. On `ema1`
the star marks no reserve with a 2 h single EMA, not the live driver.

## Results

![Reserve x trend gate](results/overview.png)

![Reserve x gap from which it may be spent](results/overview-gap.png)

![Reserve x fast EMA half-life](results/overview-fast.png)

*Rows: A, the APR with TRD and pressure costs at 20%; B, `yb_apy_par` (the reserve spent included); C, the average gap
between price_scale and the price; D, the lowest reserve level. Columns: the real tape, the F4 median, the mean of the
worst 10% of F4 paths, and a profile along the reserve.*

**Selected cells**

APRs are at fundamental value, with TRD and pressure at 20%. "Depeg" means the 7-day gap exceeds 15%, as in fxopt's
mask.

| | TRD+pressure, F4 median | worst 10% | `yb_apy_par`, F4 median | F4 median gap | F4 paths that depeg | rebalances | real TRD+pressure |
| --- | --- | --- | --- | --- | --- | --- | --- |
| live: no reserve | 2.73% | −10.86% | 5.19% | 4.50% | 73% | 12,716 | −0.87% |
| no reserve, fast half-life 0.5 h (`fast`) | 2.65% | −5.07% | | | 65% | | |
| reserve 0.2%, any move | −1.42% | −5.51% | −1.34% | 0.22% | 4% | 23,004 | −1.12% |
| reserve 1–4%, any move | −1.50% | −6.5 to −6.7% | −1.43% | 0.21% | 0% | 23,580 | −1.16% |
| reserve 0.4%, gap 1.4% | −1.41% | −5.14% | −1.07% | 0.83% | 14% | 2,336 | −1.49% |
| reserve 1%, gap 2% | −2.11% | −6.82% | −1.73% | 1.10% | 5% | 1,836 | −1.30% |
| reserve 2%, gap 4% | −3.21% | −9.76% | −2.46% | 2.09% | 9% | 2,455 | −4.84% |
| reserve 2%, gap 16% | 0.72% | −14.54% | 2.15% | 4.56% | 62% | 10,180 | −8.28% |

- **A reserve all but removes depegs.** With any reserve spendable on any move, 0–4% of the F4 paths ever have a 7-day
  gap above 15%, against 73% live. The average gap is about 0.2%.
- **The typical year pays about 6.5 pp of `yb_apy_par` for it** (−1.4% against 5.2%). Net of TRD and pressure, the
  F4 median goes from +2.7% to −1.5%, and the worst 10% improve from −10.9% to about −6%.
  - On the real 2026 tape it is close to neutral: −1.1% against −0.9%.
- **The reserve is not used "only when necessary": dynamic RPF turns it into a standing rebalancing budget.**
  - Every move spends headroom, so the level sits just under r and the effective RPF drops (0.29–0.37 against 0.45).
    Profit that would have gone to LPs funds rebalancing on almost every touch: about 23,000 rebalances a year,
    against 12,700.
  - This is the low-RPF regime of the donation × RPF scans. Its size hardly matters: from about 0.4% up, it rarely
    empties and every reserve size behaves the same.
  - With a reserve, the driver settings (trend gate, fast half-life) hardly matter either: the pool moves at nearly
    every touch.
- **Gating the reserve on a large gap lowers the number of moves, not their cost.**
  - With gap 2–4%, rebalances fall to about 2,000–3,500 a year, and the pool still keeps within 1–2% of the price
    (5–26% of paths depeg).
  - Each time the reserve is spent, the floor stops routine moves until dynamic RPF has refilled it. The pool then
    waits for the next large gap and catches up at once, and the refills are spent again: over the year it spends
    more than the reserve itself.
  - The median falls with the reserve's size (−2.1% at 1% / gap 2%, −3.2% at 2% / gap 4%), and the worst 10% stay at
    −7 to −11%.
  - With wide gaps (16–32%) it behaves like the live pool.
- **The driver alone does better on these paths.** With no reserve, a fast half-life of 0.18–0.7 h keeps the median
  at 2.5–2.7% and brings the worst 10% to −5 to −7.6%, against −1.7% and −6.3% with a 1% reserve. Depegs stay
  frequent (64–69%), but by this metric most of them are cheap.
- **Caveat:** F4's 2026 paths mostly come back within the year (scans/don_rpf_2026: from 2025-01-01), which favours
  not paying to follow the price. On the real tape the reserve costs about nothing.

### Moderating the spending by the target's speed (`ema1`, `emax`)

The pool cannot decide when the reserve may be spent: any headroom gets used. So the only lever is how fast the
price_scale target moves. These two grids slow the target down.

![Reserve x single-EMA half-life](results/overview-ema1.png)

![Reserve x scaled driver](results/overview-emax.png)

**F4 medians, `yb_apy_trd_adj` at 20%: no reserve / 1% reserve (worst-10% mean in brackets)**

| target | no reserve | 1% reserve | F4 paths that depeg, 1% reserve | rebalances, 1% reserve |
| --- | --- | --- | --- | --- |
| live driver ×1 (2 h / 5 h, 42 bp) | 2.73% (−10.9%) | −1.50% (−6.5%) | 0% | 23,600 |
| live driver ×16 (32 h / 80 h) | 2.03% (−8.5%) | −1.64% (−6.9%) | 0% | 22,500 |
| single EMA 0.25 h | 3.40% (−7.3%) | −1.26% (−5.3%) | 0% | 25,800 |
| single EMA 4 h | 3.04% (−12.8%) | −0.59% (−4.6%) | 3% | 29,200 |
| single EMA 16 h | 3.00% (−15.5%) | −0.74% (−6.7%) | 20% | 28,500 |
| single EMA 128 h | 2.09% (−17.3%) | −2.12% (−14.7%) | 58% | 25,000 |

- **Scaling the live driver does not slow it.** With longer EMAs, the fast and slow ones split by more than the 42 bp
  trend gate in almost any move. The target then jumps to the current price, and every scale from ×0.25 to ×32
  gives the same tight tracking.
- **A slow target spends the reserve in smaller steps, not less of it.** With a reserve, the profit gate is always
  open and the pool moves price_scale on almost every touch: 25,000–30,000 rebalances at any half-life.
  - A slower EMA only leaves price_scale further behind the price.
  - After a reversal, a lagging target keeps moving price_scale the old way, away from the market. That costs more,
    not less.
  - The median is best at a 3–11 h EMA, still negative (−0.6%). From a day up it falls again, and depegs return.
- **Without a reserve, a single fast EMA does better than the live driver:** 3.4–3.6% median at 0.25–1 h, against
  2.7%.

### Not refilled (`static`)

![Reserve not refilled x trend gate](results/overview-static.png)

| reserve, not refilled | TRD+pressure, F4 median | worst 10% | `yb_apy_par`, F4 median | F4 paths that depeg | spent in the year, median | real TRD+pressure |
| --- | --- | --- | --- | --- | --- | --- |
| 0 (live) | 2.73% | −10.86% | 5.19% | 73% | | −0.87% |
| 0.4% | 1.89% | −7.12% | 3.76% | 59% | 0.39% | 3.13% |
| 0.8% | 1.00% | −6.50% | 2.52% | 52% | 0.79% | 1.81% |
| 1.2% | −0.15% | −4.07% | 1.11% | 45% | 1.18% | 0.35% |
| 2.0% | −0.70% | −5.43% | −0.47% | 23% | 1.80% | −1.16% |
| 4.0% | −1.44% | −4.08% | −1.36% | 4% | 1.85% | −1.16% |

- **The pool spends a reserve as fast as following the price demands, until it is gone.** Following the price
  closely all year costs about 1.8% of LP value in 2026 (the median spend of a large reserve).
- **Each 1% of LP value spent costs YB about 3.5 pp of `yb_apy_par`.** YB's equity is about half the LP value, so 1%
  of LP value is about 2% of its equity.
- **The refill is not the main cost.** Refilled or not, staying close to the price costs about the same. Dynamic RPF
  just keeps paying for it all year, from LP profit.
- **The real 2026 tape gains from a small one-off reserve** (3.1% at 0.4% against −0.9% live): a reserve that lasts
  through its depeg is worth more than it costs there.

**Possible next steps**
- A target that moves slowly but only toward the current price: the move capped per unit of time (bp per hour),
  not per touch as the current step cap is. Hour-scale swings would then cost little, and it would never move
  price_scale away from the market (needs a policy change in the simulator).
- A slower refill: a floor on the effective RPF (e.g. at least 0.3), or refill only from donations.
- Spend the reserve on the redemption discount instead of the gap: only while TRD exceeds a threshold.
- The same grids from 2025-01-01, where most F4 paths fall.

## Run

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
scripts/build_pressure_evaluator.sh                          # the evaluator with the reserve
.venv/bin/python scans/reserve_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
SCAN_GRID=gap .venv/bin/python scans/reserve_2026/run_scan.py --ids 0-100 --dispatch blade-b4,blade-b5,blade-b10 --procs 4 --workers 64
SCAN_GRID=fast .venv/bin/python scans/reserve_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
# likewise SCAN_GRID=ema1 / emax / static
uv run --no-sync python scans/reserve_2026/collect.py        # and SCAN_GRID=gap / fast / ema1 / emax / static
uv run --no-sync python scans/reserve_2026/overview.py       # and --scan gap / fast / ema1 / emax / static
```

## Explore

```sh
uv run python scans/reserve_2026/explore.py                  # reserve x trend gate
uv run python scans/reserve_2026/explore.py --scan gap       # reserve x the gap from which it may be spent
uv run python scans/reserve_2026/explore.py --scan fast --stat worst --pct 10
uv run python scans/reserve_2026/explore.py --scan ema1      # reserve x a single EMA target's half-life
uv run python scans/reserve_2026/explore.py --scan static    # the reserve not refilled
uv run python scans/reserve_2026/explore.py --gap 1500 --share 0.9   # with fxopt's 15% mask
uv run python scans/reserve_2026/explore.py --metric pool_reserve_min   # how low the reserve gets
```

The metric list includes the reserve's level (average, lowest). With the 1,500 bp mask, panel C shows the share of
paths that never depeg.
