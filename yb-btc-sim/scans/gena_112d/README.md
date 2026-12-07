# The reserve, fee and driver grids on Generator A, cbBTC, 22 rolling 112-day windows

This scan re-runs four grids of `scans/chop_2026` on **Generator A** instead of F4:
- `refill` and `refillh`: reserve size × refill speed, without and with a 72 h hold after 3σ shocks;
- `fee2`: donation × base fee;
- `ema2`: driver half-lives × trend gate.
- `lagfee` (added later): a base fee that rises while `price_scale` lags (`policies/lag_lean.hpp`), run here and on F4
  and the real tape to Dec 5. Results are in `scans/lagfee_2026/README.md`.
- `volfee`, `volfeen`, `volfeei`, `volfeeni`, `volup` (added later): volatility-keyed base fees (`policies/vol_lean.hpp`).
  Results are in `scans/volfee_2026/README.md`.
- `dfr*`, `rfd*` (added later): donation × base fee at fixed RPF, and RPF × base fee at fixed donation. The scan files are
  lean (float32, the plotted metrics only). Results are in `scans/donfee_rpf_2026/README.md`; browse them with
  `explore.py --donation 0.25 ...`.

Generator A (`generator_a/calendar_blocks`) is a block bootstrap of real 1 s Binance BTC/ETH weeks, joined by matching
the market state before each join. Each window also has its real tape, so the real-tape check is a distribution of 22
windows instead of one path.

Setup (`common.py`):
- **Windows:** 22 Mondays 00:00 UTC every 28 days, 2024-11-04 .. 2026-06-15, each 112 days. The last ends 2026-10-05.
- **Why only these:** Generator A supports 112-day before-start windows only from 2024-11-04 to 2026-07-06, because
  its history ends 2026-11-01. The November 2026 slide and the 2026-12-04/05 crash can't be in any window.
- **Paths per window:**
  - the real tape (crvUSD = 1);
  - 50 Generator A seeds, using before-start donors (only history completed before the window's start), opening at
    the real price at the start.
- **Path details:** Generator A's own 1 s texture (no downscaling); the oracle feed is the path itself. Every other
  parameter is live, and the pool opens as in every scan.
- **Ids:** 100·k + s, where k is the start and s = 0 is the real tape. Seeds 0–19 are exactly the paths of the
  realism check below.
- **Metric:** `yb_apy_trd_adj` at a 20% pressure rate, annualised over the 112 days. A one-off cost or gain therefore
  shows about 3.3 times larger than over a year: a never-refilled 0.1% reserve costs 0.33% of equity per window, on
  Generator A and on F4's 2026 window alike, which is −1.16 pp here against −0.35 pp there.

## Generator A against real BTC and F4

From `realism/` (`gen_hourly.py` on the cluster, then `compare.py`; output in `realism/compare.txt`). Same 22 windows,
hourly closes, 20 seeds per generator. F4 is the conditional continuation from each window's start.

| | real | Generator A | F4 |
| --- | --- | --- | --- |
| annualized volatility, 1 h / 24 h / 168 h | 45% / 43% / 41% | 52% / 51% / 51% | 47% / 45% / 47% |
| VR at any time, 24 h / 168 h | 0.94 / 0.85 | 0.94 / 0.96 | 0.88 / 0.96 |
| after a 4 h 3σ move: VR over the next 24 h / 72 h | 0.70 / 0.71 | 0.66 / 0.72 | 0.56 / 0.59 |
| after a 4 h 3σ move: share retraced at 72 h | +2% | −5% | −14% |
| after a 1 h 3σ move: share retraced at 72 h | −46% | −20% | +2% |
| autocorrelation of size of hourly moves, lag 24 h / 168 h | 0.14 / 0.14 | 0.12 / 0.10 | 0.06 / 0.03 |
| 112-day move, mean / worst 7-day drop, 90th percentile | −3.7% / 29.7% | +2.0% / 34.1% | −17.1% / 23.4% |

**Where Generator A is closer to real than F4:**
- volatility clustering over days to weeks;
- behaviour after shocks, with no F4-style over-continuation.

**Its departures:**
- **Volatility** is about 1.15–1.2 times real (its README: variance 1.38 times).
- **Drift** is removed by design: +52%/yr on average for these starts.
- **Multi-day choppiness** is partly lost at the weekly joins.
- **Real 1 h spikes** keep going more than in Generator A.
- **Seeds** reshuffle the same real weeks: the largest single source week makes up a median 11% of a path, at most 24%.
- **Early starts** have only the range-bound 2024 history to draw from.

## Results (results/summary.txt; summary-end/-apy/-market.txt for the other metrics)

**Nothing beats live on both the median and the worst 10%** on any grid, under `trd_adj`, under the end-marked metric
or under the market mark. Only plain `yb_apy`, which charges no TRD or pressure, prefers less donation everywhere.

**Reserves are tail insurance bought at a median cost:**
- **No start's median improves.** No reserve cell improves the Generator A median in any of the 22 starts.
- **The cost:** a never-refilled reserve loses about 3.3 times its size in equity per window. In annualised terms:

  | reserve, never refilled | median change | worst-10% change |
  | --- | --- | --- |
  | 0.1% | −1.16 pp | +3.9 pp |
  | 0.2% | −2.3 pp | +7.4 pp |
  | 0.5% | −5.7 pp | +13 pp |
  | 1% | −9.1 pp | +15 pp |

- **Payoff shape:** 0.1–0.2% reserves roughly break even on average per window (mean +0.05 / −0.01 pp): a loss in
  about 4 of 5 paths, a large gain in the fifth. Larger reserves lose on average.
- **Refill speed:** a faster refill always costs more and buys little extra tail protection. Dynamic RPF (s = 1)
  costs −9.6 pp at 0.1%.
- **The reserve is spent in ordinary trading:** a 0.1% reserve is below a quarter of its target 84% of the time, so
  it is usually gone before a crash arrives.
- **The 72 h hold** only moves along the same trade-off. At 0.1% never refilled it gives −1.00 pp against −1.16 pp on
  the median, and +2.3 pp against +3.9 pp on the tail.
- **Real tapes agree with Generator A here, unlike with F4:**
  - each window's real change falls at a mean 50–70th percentile of its own start's Generator A changes;
  - 59–86% of real changes fall inside that start's Generator A 10–90% band (80% if consistent);
  - per start, the correlation over cells is +0.84 (refill) / +0.79 (refillh).
- **What drives the real gains:** they come from a few strong trends, measured on the 0.1% never-refilled reserve:
  - the November 2024 rally (window 2024-11-04, +40%): +8.9 pp per window;
  - the April–August 2025 rally (2025-04-21, +40%): +3.9 pp;
  - the fall to $63k in February 2026 (2025-12-01 and 2025-12-29): +3.3 and +8.1 pp.

  Generator A's mean on the same starts is about 0. The October–November 2025 falls (−30%, −39%) gained little.
  - Real mean change +0.88 pp per window, median −0.35 pp; 5 of 22 windows better.

**Fees (`fee2`, live 0.55% donation / 30 bp):**
- **No donation:** +1.37 pp median, better in all 22 starts' Generator A medians and in 17 of 22 real windows. The
  worst 10% changes by −0.8 pp (5% bound −2.2 pp).
- **A higher base fee** (55–60 bp) is the same insurance trade as a reserve: −1 to −1.6 pp median for +3.7 to +5.7 pp
  on the tail.
- **Under the end-marked metric,** base-fee cells take the whole tail end of the front: cheaper insurance than any
  reserve.
- **Real consistency:** over the cells it's weak (correlation −0.09). Within a start, the real change still sits at
  the 39–59th percentile of Generator A's.

**Driver (`ema2`):**
- **Faster half-lives with a higher trend gate** (×0.25–0.5, 84–119 bp): +0.8 to +1.0 pp median, better in 20 of 22
  starts and 11–17 of 22 real windows. The worst 10% changes by about −3 pp (5% bound about −5 pp).
- **Real consistency** is weak (per-start correlation +0.12).

The same directions as F4's 2026 window for fees and the driver.

## Running it

```sh
# on the cluster (Generator A's source arrays are under /home/george, readable there):
.venv/bin/python scans/gena_112d/run_scan.py --ids all --dispatch blade-a4,blade-a5,... --procs 4 --workers 8
# then locally, after rsyncing results/raw-* and results/logs back:
uv run python scans/gena_112d/collect.py
uv run python scans/gena_112d/summary.py [--metric trd_adj|end|apy|market]
```

**Run notes:**
- **Path build:** one build per path runs every grid.
- **Grouping:** a dispatch hands each host whole starts, since Generator A fits once per start and process, in about
  10 s.
- **Cost:** with 8 hosts × 4 paths × 2 evaluators, the four grids took 11 minutes.
- **Environment:** the repo venv's NumPy 2.5.5 gives Generator A paths bit-identical to its reference NumPy 2.5.3 env.
- **Shared code:** the scan reuses `scans/lib` (fxopt config, evaluator wrapper) unchanged.
- **Explorer:** `explorer.py` can open `results/scan-<grid>.npz`, but treats only id 0 as the real tape.
