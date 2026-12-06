# A base fee that rises while price_scale lags, cbBTC: Generator A, F4 and the real tape

## Why

On Generator A and on the real 112-day windows (`scans/gena_112d`), a never-refilled reserve and a higher static
base fee pay off on the same paths. Both pay where the live pool's re-pegs stall and `price_scale` falls far behind the
market:
- the gain correlates +0.64 (fee) and +0.42 (reserve) with live's worst 7-day mean gap;
- it is uncorrelated with volatility or drawdown.

This is the freeze of the real 2025 pools in February and November 2026 (`~/yb/evidence/repeg-cost-...`). Both levers
cost on every other path. The idea tested here is to charge the higher fee only while `price_scale` lags.

## The policy

`policies/lag_lean.hpp`, built as a third evaluator by `scripts/build_pressure_evaluator.sh`. It is `report_lean` with
one change:

```
lag   = |report / price_scale - 1|
base  = base_fee + clamp((lag - lag_start) / lag_start, 0, 1) * (lag_base_fee - base_fee)
```

The base fee rises from the live 30 bp at a lag of `lag_start` to `lag_base_fee` at twice that lag. Everything else is
live, the capture included.

Checks:
- With `lag_base_fee` = 30 bp it is `report_lean` bit for bit, on all 43 metrics (live cells against `chop_2026` and
  `gena_112d`).
- With `lag_start` = 0 it is `report_lean` at that base fee bit for bit, on all 1,122 Generator A paths against `fee2`.
- The arbitrageur sizes its trades from the policy's global fee floor. On the lagging rows that floor stays at 30 bp,
  whereas on the static rows it is the fee itself. The 0.01% row is nearly static but keeps the 30 bp floor, so it
  measures what the floor alone does:
  - −0.1 to −0.5 pp on average on Generator A;
  - −0.4 to +0.15 pp on F4;
  - up to a few pp on single paths, in both directions.

  Lagging rows sit at the base fee most of the time, so for them the effect is smaller.

## The grid

`lag_start` takes 7 values: static, 0.01% (the control), 1, 2, 4, 6 and 10%. `lag_base_fee` takes 6 values: 30, 42.4,
60, 84.9, 120 and 170 bp. The 30 bp column is live.

It runs on three sources:
- **Generator A:** 22 windows × 50 paths plus the 22 real windows, 112 days each (`scans/gena_112d`, grid `lagfee`).
- **F4:** 500 paths plus the real tape, over 2026 and over 2025–26, both to 2026-12-05 20:00 (this directory,
  `SCAN_END=1205`). The real tape therefore includes the November 2026 fall and the Dec 4–5 crash.

`compare.py` puts the lag cells, the static row and the never-refilled reserves (0.1 / 0.2 / 0.5%, from the refill
grids on the same paths) side by side. The output is in `results/compare-{trd_adj,end,market}.txt`.

## Results

**1. The lag fee does not prevent the freeze.** On freezing paths (live worst 7-day gap above 24%) it leaves the gap
where live has it. A static fee closes it.

| freezing paths, median worst 7-day gap | live | lag 1% / 60 bp | lag 4% / 120 bp | static 60 bp | static 84.9 bp |
| --- | --- | --- | --- | --- | --- |
| Generator A (220 paths) | 31.5% | 30.0% | 30.4% | 20.0% | 4.0% |
| F4 2026 (215) | 36.7% | 35.1% | 36.8% | 8.2% | 1.2% |
| F4 2025–26 (385) | 41.1% | 40.6% | 41.6% | 9.9% | 0.9% |

The share of paths whose gap exceeds 15% does not move with any lag cell: 43–45%, 65–67% and 88–91% on the three
sources. It falls to 11%, 7% and 11% with a static 84.9 bp.

The static fee does its work before the trend, not by charging more during it:
- on paths where live keeps up, it re-pegs less (Generator A: 6,021 re-pegs for live against 4,842 at 84.9 bp; F4 2026:
  16,066 against 12,694);
- its virtual price grows more slowly there (7.7% against 4.9% a year on Generator A);
- on freezing paths it keeps re-pegging (4,522 against 2,104).

Raising the fee once `price_scale` already lags comes too late. The mechanism (headroom saved in calm periods?) is not
yet pinned down: no headroom or refused-re-peg metric is recorded.

**2. What the lag fee does do is small, mostly positive on Generator A, and about neutral on F4.** Changes against live
are in pp, annualised over each source's window.

| `yb_apy_trd_adj` at 20%, cells with thresholds 4–10% and fees 42–170 bp | median | worst 10% | mean | real |
| --- | --- | --- | --- | --- |
| Generator A | +0.03 to +0.19 | −0.5 to +1.1 | +0.04 to +0.35 | −0.3 to +1.4 (mean over 22 windows; 3–16 better) |
| F4 2026 | −0.08 to +0.04 | −1.1 to +0.2 | −0.2 to +0.06 | −0.25 to +0.5 |
| F4 2025–26 | −0.06 to +0.07 | −2.6 to +0.15 | −0.3 to +0.05 | −1.6 to +0.2 |

The 1–2% thresholds do a little more on the median (up to +0.2 pp on Generator A, +0.06–0.09 on F4) and less in the
tail.

- **Generator A:** ten lag cells beat live on both the median and the worst 10%, with both 5% bounds above zero. These
  are thresholds of 6–10% and 4% / 120 bp, the first such cells in these scans, but the gains are tenths of a pp.
- **F4:** no cell does under `trd_adj` or end-marked. Under the market mark one 2026 cell and five 2025–26 cells do.
- **The real tapes are mixed.** F4's 2025–26 real tape is mostly negative under `trd_adj`, but three of the 1–2%
  threshold cells gain +3.9 to +5.6 pp there under end-marked and market.

**3. Static fees and reserves stay what they were:** insurance bought at a median cost.
- On Generator A, a static 42.4 bp costs −1.1 pp median for +3.1 pp worst 10%; a 0.1% reserve costs −1.2 for +3.9.
- On F4 2026, static 42.4 bp costs −0.9 for +4.7.
- Under end-marked, the static fees reach much further into the tail: +17 to +44 pp at 60–170 bp on Generator A.
- On the real 2026 tape to Dec 5, a static 60 bp ends with a large open redemption discount: −38 pp end-marked.

## What it suggests

The freeze is decided by what the pool does before a trend. A fee keyed to the lag cannot help, because it switches on
when the freeze has already begun. Candidates that act earlier:
- **How much `price_scale` chases the price in calm periods:** step cap, trend gate, half-lives. This is consistent with
  `ema2`, where a faster driver raises the median and costs the tail.
- **A fee keyed to the pool's re-peg budget** (headroom above the profit floor) rather than to the lag.
- **Measuring the headroom and the refused re-pegs directly**, to pin down why the static fee prevents the freeze.

## Running it

```sh
# on the cluster (lag_lean evaluator: scripts/build_pressure_evaluator.sh)
SCAN_END=1205 .venv/bin/python scans/lagfee_2026/run_scan.py --ids 0-500 --dispatch <hosts> --procs 4 --workers 8
SCAN_END=1205 SCAN_WINDOW=2025-26 .venv/bin/python scans/lagfee_2026/run_scan.py ...
.venv/bin/python scans/gena_112d/run_scan.py --grids lagfee --ids all --dispatch <hosts> --procs 4 --workers 8
# locally, after rsyncing the raw results back
SCAN_END=1205 uv run python scans/lagfee_2026/collect.py; SCAN_END=1205 SCAN_WINDOW=2025-26 uv run python scans/lagfee_2026/collect.py
uv run python scans/gena_112d/collect.py lagfee
uv run python scans/lagfee_2026/compare.py [--metric trd_adj|end|market]
```

The three grids took about 2.5 hours at nice 19 on 8 blades, while other users' jobs loaded the blades to about
120/128.
