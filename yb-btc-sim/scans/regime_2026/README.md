# A reserve that is not spent in aftershocks, cbBTC, 2026 and 2025–26

The idea: after a big move, BTC stays volatile for days, but that volatility mostly goes back and forth. The pool
earns well from it, and price_scale hardly needs to move. So a reserve should be spent on following the price
outside those aftershocks, and kept during them. How fast it is spent is then set by how fast the price_scale target
moves.

The reserve, windows, paths and metrics are those of `scans/reserve_2026` and `scans/fee_don_2026`:
- the real tape and F4 seeds 1–100;
- crvUSD = 1;
- `yb_apy_trd_adj` at 20% (APR at fundamental value, discounted by TRD and net of the pressure cost).

Shared code is in `scans/lib/`.

## 1. Is the premise true? (`aftershock.py`, `traces.py`)

**On real BTC, yes; on F4, hardly; and in 2025–26 it was weak.** The test is the variance ratio over H hours: the net
move squared over the realized variance (the sum of squared hourly returns). It is 1 for a random walk, below 1 when
the price comes back, and above 1 when it trends.

| | real BTC 2017-08 .. 2026-12 | real 2024-11 .. 2026-12 | F4, 40 paths, same hours |
| --- | --- | --- | --- |
| shocks (4 h move above 3σ of the trailing month) | 488 | 117 | 19,906 |
| volatility in the next 24 h / week, vs before | 1.77× / 1.45× | 1.49× / 1.30× | 1.47× / 1.29× |
| VR over the next 6 h / 24 h / 72 h / week after a shock | **0.77 / 0.79 / 0.67 / 0.78** | **0.83 / 0.72 / 0.71 / 0.74** | 0.94 / 0.94 / 0.90 / 0.93 |
| VR at any time, same horizons | 0.88 / 0.90 / 0.86 / 0.90 | 0.97 / 0.95 / 0.91 / 0.93 | 0.96 / 0.95 / 0.96 / 0.99 |
| share of the shock retraced after 24 h / a week | −6% / −28% (it continues) | +5% / −18% | +4% / +7% |

- **After a big move, real BTC is choppy:** the variance ratio drops from about 0.88 to 0.67–0.79. The move itself
  does not come back; on average it continues over the week. F4 reproduces the volatility clustering but not the
  choppiness.
- **The recent past tells, on real data:**

  | the past day | 2017–26 real, VR of the next 24 h / 72 h | F4 |
  | --- | --- | --- |
  | calm (variance below 0.43× the trailing month's) | 1.15 / 1.19 (trends) | 0.98 / 0.99 |
  | hot (above 0.94×) | 0.75 / 0.75 (choppy) | 0.93 / 0.93 |
  | hot and trending (the past day's VR above 0.87) | 0.65 / 0.64 | 0.93 / 0.92 |

  - Over 2017–26, the next three days' VR is 0.44 lower after a hot day than after a calm one. In F4 it is
    +0.08 [−0.05, +0.16] over 9-year paths; real is outside F4's range.
  - The past day's own choppiness predicts little; its heat predicts a lot.
- **By year, the effect is strong in 2018–21 and 2024, and weak in 2025 and 2026.** Next-72-hour VR after calm / hot
  days:

  | year | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | after calm / hot | 1.27 / 0.62 | 1.39 / 0.75 | 1.18 / 0.78 | 1.02 / 0.69 | 1.19 / 0.82 | 0.98 / 1.26 | 1.07 / 0.84 | 0.90 / 0.75 | 0.87 / 0.90 |

  The 2025 and 2026 gaps are well inside F4's one-year spread ([−0.23, +0.35]).

**Where following the price costs money, on the real feeds** (`traces.py`, on the traced runs of
`scans/rate_policy_2026/growth.py`). Hours are split into thirds by the past day's variance against the past month's.
The close follower is rate_lean at 1.28%/h with a 1% reserve, compared with live report_lean and no reserve:

| | calm | normal | hot |
| --- | --- | --- | --- |
| live, fundamental growth (2026 tape / live feed), % | +1.21 / +1.80 | +1.26 / +2.02 | **+1.84 / +5.37** |
| follower, fundamental growth, % | +0.78 / +0.73 | +0.15 / +0.41 | **−1.15 / −1.02** |
| the follower's reserve, change (% of LP) | +0.30 / +0.44 | +0.07 / +0.24 | **−0.86 / −1.07** |
| following minus live, pp | −0.43 / −1.08 | −1.11 / −1.60 | **−2.99 / −6.39** |

- **Without a reserve, the pool earns most in hot hours.** A close follower spends its reserve almost entirely in hot
  hours, and refills it in calm ones.
- **About two thirds of what following costs falls in hot hours.** On the 2026 tape most of that is in trending hot
  hours, the big moves themselves (−2.35 of −2.99 pp); on the live feed most is in choppy ones (−4.22 of −6.39).

## 2. The gate in the simulator

`patches/twocrypto-reserve.patch` adds a research gate to the reserve; `patches/harness-yb-reserve.patch` adds its
fields (`pool.regime_*`) and a metric. It is off by default. With it off, results are bit-identical to the earlier
evaluator; this was checked on the real tape, live and with a 1% reserve.

- **Per block, from x = ln price_oracle:**
  - EMAs of the variance rate dx²/dt, with a short half-life (`regime_short_hl`; 8 h unless the grid varies it) and a
    long one (10 days);
  - z², the distance of x from its short EMA in units of a random walk's spread.
- **Closed** while short variance ≥ `regime_hot` × long variance (hot), unless z² ≥ `regime_trend` > 0 (a trending
  move; 0 means no override).
- **While closed,** a move may not take the reserve below the level it had when the gate closed (capped at the
  target). The pool spends only what it earns meanwhile.
- **Both EMAs start at 45% a year.**
- **Metric:** `pool_regime_closed_share`, the share of time the gate is closed.

On chain, this would be a policy reading its own oracle reports. Here, for simplicity, the pool computes it from
`price_oracle`.

| grid | first axis | second axis | results |
| --- | --- | --- | --- |
| `hot` (default) | reserve 0–2.4% in 0.2% steps (13) | `regime_hot` 0.5–4× in ×2^(1/2) steps, and off (8) | `results/scan.npz` |
| `trend` | `regime_hot` (8) | trend override z² none, 1, 2, 4, 8, 16 (6); 1% reserve | `results/scan-trend.npz` |
| `hl` | short half-life 2–32 h in ×2 steps (5) | `regime_hot` (8); 1% reserve | `results/scan-hl.npz` |
| `rate` | rate_lean's speed cap 0.04–10.24%/h in ×2 steps (9) | `regime_hot` (8); 1% reserve | `results/scan-rate.npz` |

The 2025–26 window adds `-2025-26` to each name. Every grid ran on the real tape and F4 seeds 1–100.

## 3. Results on 100 F4 paths (`paired.py` → `results/paired.txt`)

Each cell is compared with live on the same paths: the median of the per-path differences, the change in the mean of
the worst 10%, and bootstrap 90% intervals.

Live: F4 median 2.73% and worst 10% −10.86% over 2026, with 73% of paths depegging (a 7-day gap above 15%). Over
2025–26: 2.97% and −11.34%, 93%. On the real tape: −0.87% (2026) and +5.54% (2025–26).

**Change against live, pp: median / worst 10%, and the share of F4 paths that depeg**

| cell | 2026 | 2025–26 |
| --- | --- | --- |
| reserve 1%, no gate (`scans/reserve_2026`) | −4.17 / +4.34, 0% | −4.63 / +7.12, 0% |
| reserve 1%, gate at 1× | −3.04 / +6.26, 7% | −3.68 / +7.30, 18% |
| reserve 0.4%, gate at 1× | −2.94 / +6.30, 16% | −3.36 / +6.37, 40% |
| reserve 0.2%, gate at 0.5× | −2.17 / +5.31, 35% | −2.82 / +5.71, 65% |
| rate_lean 0.32%/h, reserve 1%, no gate | −2.94 / +7.01, 8% | −3.19 / +8.51, 18% |
| rate_lean 0.32%/h, reserve 1%, gate at 1× | −2.80 / +5.25, 15% | −2.44 / +6.80, 37% |
| rate_lean 1.28%/h, reserve 1%, gate at 1× | −2.69 / +6.49, 8% | −3.17 / +7.63, 20% |
| for scale: base fee 42 bp, no reserve (`scans/fee_don_2026`, 500 paths) | −0.92 / +2.75 | −0.68 / +3.62 |

- **The gate makes a reserve cheaper, as intended.**
  - Against the same reserve ungated, it raises the median by 0.5–2 pp in both windows. The gain is largest for small
    reserves and a gate that closes often.
  - It keeps nearly all of the reserve's tail benefit: the worst 10% move by ±1–2 pp. The gate closing most often
    costs 1–2 pp of tail over 2025–26.
  - It cuts the cost of a 1% reserve by about a quarter, and of 0.2–0.4% by up to 45%.
- **It does not make a reserve worth it on F4 paths.** No cell in any grid beats live on both the median and the tail.
  - A reserve, gated or not, costs 2.2–4.8 pp of median for 3–8 pp of tail, and brings depegs down from 73–93% to
    0–65%.
  - Per pp of median given up, the base fee still buys more tail (3.0× over 2026 and 5.3× over 2025–26, against
    1.9–2.4× for the gated reserve).
- **The gate and a slow speed cap are substitutes.** rate_lean at 0.16–0.32%/h with no gate is about as good as any
  gated cell. With the gate on top, the median gains up to 0.7 pp and the tail loses up to 4 pp.
- **The trend override does not help.**
  - On F4 it opens the gate in more moves, and the result moves back toward the ungated reserve.
  - On the real 2026 tape, gate 0.5× with override z² ≥ 16 and a 1% reserve nets +0.95% against −0.87% live. Its F4
    median is the worst of that row (−1.79%), so that is one lucky path.
- **The short half-life matters little** from 2 to 8 h. From 16 h, a gate at 0.5× costs 2–7 pp of tail against
  the ungated reserve.
- **This is what section 1 predicts.** F4's aftershocks are not choppier than other times, so waiting through them
  saves little. The gate still saves something, because chasing costs most where volatility is highest. Real BTC in
  2018–24 had the property the idea relies on, and these paths do not.

## 4. What came next: anchor on shocks, not on hot days

- **Post-shock choppiness persists into 2025–26; what faded is the hot-day signal** (`peryear.py` →
  `results/peryear.txt`). VR after a shock against any time, 24 h / 72 h:

  | | 2024 | 2025 | 2026 |
  | --- | --- | --- | --- |
  | after a shock | 0.64 / 0.77 | 0.63 / 0.70 | 0.87 / 0.78 |
  | any time | 0.95 / 0.97 | 0.91 / 0.79 | 1.01 / 1.02 |

- **On the real feeds, following costs money almost only in shocks and the 72 h after them** (`shocktrace.py` →
  `results/shocktrace.txt`). The comparison is the close follower against live, with the shock counted from 4 h
  before it, then 4–76 h after it:

  | | the shock | 4–76 h after | the rest |
  | --- | --- | --- | --- |
  | share of hours | 3% | 40% | 56% |
  | live, fundamental growth (2026 tape / live feed), % | +0.17 / +0.27 | **+3.11 / +5.71** | +1.02 / +3.22 |
  | following minus live, pp | −1.73 / −2.92 | **−2.82 / −4.37** | +0.03 / −1.79 |

- **That motivates a shock-anchored gate:** follow the price during the shock, then keep the reserve for the next few
  days. That gate is tested in `scans/shock_2026`.
- **The generator now has the property.** F4 gained post-shock choppiness and breakout drift
  (`enable_post_shock_chop`, on by default). `aftershock.py` therefore reproduces section 1's F4 column only with that
  flag off. With it on, see `results/aftershock-chop.txt`: VR after a shock is 0.72 / 0.67 / 0.69 / 0.80, and the
  72 h gap between calm and hot days is +0.25 (real +0.44). The scans above ran on the earlier F4.

## Run

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
scripts/build_pressure_evaluator.sh                          # both evaluators, with the gate
H=blade-a4,blade-a5,blade-a8,blade-b6,blade-b9,blade-a3,blade-a6,blade-a7
for w in 2026 2025-26; do for g in hot trend hl rate; do
  SCAN_GRID=$g SCAN_WINDOW=$w .venv/bin/python scans/regime_2026/run_scan.py --ids 0-100 --dispatch $H --procs 2 --workers 16
done; done
# then, locally (after copying results/raw* back): collect each, and the tables
SCAN_GRID=trend SCAN_WINDOW=2025-26 uv run --no-sync python scans/regime_2026/collect.py   # likewise each grid / window
uv run --no-sync python scans/regime_2026/paired.py > scans/regime_2026/results/paired.txt
uv run --no-sync python scripts/fetch_hourly_history.py      # once: data/btc-1h-history.npz
uv run --no-sync python scans/regime_2026/aftershock.py > scans/regime_2026/results/aftershock.txt
uv run --no-sync python scans/regime_2026/traces.py > scans/regime_2026/results/traces.txt
uv run --no-sync python scans/regime_2026/peryear.py > scans/regime_2026/results/peryear.txt
uv run --no-sync python scans/regime_2026/shocktrace.py > scans/regime_2026/results/shocktrace.txt
```

## Explore

```sh
uv run python scans/regime_2026/explore.py                   # reserve x the gate's variance ratio
uv run python scans/regime_2026/explore.py --scan trend      # the ratio x the trend override, 1% reserve
uv run python scans/regime_2026/explore.py --scan rate-2025-26 --stat worst --pct 10
uv run python scans/regime_2026/explore.py --metric pool_regime_closed_share
```
