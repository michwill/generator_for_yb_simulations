# Donation, RPF and base fee: what buys the most APR for a given tail risk (cbBTC)

## Question

A constant higher base fee was the one lever that cut depegs on every generator (`scans/lagfee_2026`,
`scans/volfee_2026`), at a cost in APR. Donation and RPF buy protection from the LP side and are partly interchangeable
with the fee. This scan asks which combination gives the most APR for a given tail risk.

## Metric

The objective is the **mean APR, subject to a tail filter**:

- **Tail cost:** the mean of the worst 10% of paths' yearly TRD term + 20% × imbalance (`yb_cost`), capped at a share of
  the live pool's (`--tail` / `--tail-abs`).
- **TRD mask:** the share of paths whose worst 7-day mean TRD (`yb_trd_max_7d`, from `patches/harness-yb-trd7d.patch`)
  stays at most 20 / 30 / 40% (`--trd`, `--share`). The price-gap mask treats a lag on the way up the same as one on the
  way down; this mask counts only the discount holders take.

Alongside, for every cell: the median APR, `yb_apy_gm60` and its worst window, market-marked and end-marked APR, and
P(peak TRD > 10%).

## Grids and paths

Every other parameter is live. Live is RPF 0.45, donation 0.55%, base fee 30 bp.

| grids | axes | here (F4) | Generator A |
| --- | --- | --- | --- |
| `dfr30`, `dfr45`, `dfr60`, `dfr75` | donation 0–0.8% (5) × base fee 30–120 bp (9), at RPF 0.30 / 0.45 / 0.60 / 0.75 | `results/scan-dfr*-to1205.npz` (dfr45: `scan-to1205.npz`) | `scans/gena_112d/results/scan-dfr*.npz` |
| `rfd0`, `rfd25`, `rfd55`, `rfd110`, `rfd220`, `rfd500` | RPF 0.30–0.70 in steps of 0.025 (17) × base fee 30–120 bp in steps of 2^(1/8) (17), at donation 0 / 0.25 / 0.55 / 1.1 / 2.2 / 5% | `results/scan-rfd*-to1205.npz` | `scans/gena_112d/results/scan-rfd*.npz` |
| `dfw25` … `dfw75` | donation 0–5% (12) × base fee (17) at five RPFs | stopped about half done for the `rfd` grids; the raw results are on the cluster | |

The sources:
- **F4:** 1,000 paths plus the real tape, 2026-01-01 .. 2026-12-05.
- **Generator A:** 22 windows × 50 paths of 112 days, plus the 22 real windows.

The `dfr`/`rfd` scan files are lean (`SCAN_LEAN=1 collect.py`): only the metrics the tools read, stored as float32.
The full set stays in the raw results.

## Results

**1. RPF is by far the strongest lever, and most of its APR is bookkeeping.** At 0.55% / 30 bp on Generator A:

| RPF | APR (fundamental) | market-marked, mean | end-marked | paths with TRD > 10% | re-pegs |
| --- | --- | --- | --- | --- | --- |
| 0.30 | 1.7% | −0.7% | −2.1% | 8% | 8,617 |
| 0.45 (live) | 9.9% | 2.4% | −2.0% | 23% | 4,926 |
| 0.60 | 17.7% | 4.8% | −3.0% | 38% | 2,280 |
| 0.75 | 24.6% | 6.1% | −4.6% | 51% | 1,090 |

A higher RPF refuses more re-pegs and keeps profit in the pool. Fundamental APR rises steeply, while market-marked APR
rises little and end-marked APR falls. On the real 2026 tape to Dec 5, RPF 0.60–0.75 end −45 to −52% at market, frozen
into the crash. So fundamental APR alone rewards RPF too much; the tail filter does the work.

**2. The weekly-TRD mask needs thresholds relative to live.** Weekly TRD is smaller in Generator A's 112-day windows
than in F4's year:
- live keeps 96% of Generator A paths within 20% (90th percentile 12.8%), but only 86% of F4 paths (90th percentile
  23.2%);
- at a 90% share, a fixed 20–40% threshold lets RPF 0.70 through on Generator A, with 1.6× live's tail cost.

Use "the 90th percentile no worse than live's" instead.

**3. The best cell under a cap of 100% of live's tail cost** (`pick.py --family rfd`):

| | Generator A | F4 |
| --- | --- | --- |
| cell | RPF 0.60 / 0% / 101 bp | RPF 0.70 / 0.55% / 78 bp |
| APR / gm60 / market / end vs live | +1.2 / +1.0 / +2.5 / +3.3 | +3.6 / +1.7 / +3.1 / +1.8 |
| weekly-TRD p90 (live) | 11.1% (12.8%) | 27.6% (23.2%) |

The two generators disagree. **Across both, nothing beats live on fundamental APR:** every cell that gains on one loses
on the other.

**4. On realisable returns, one direction gains on both.** Values are Generator A / F4, changes vs live:

| cell (RPF / donation / base fee) | APR | gm60 | market | end | tail vs live | weekly-TRD p90 | real tapes, market |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **0.525 / 0.25% / 65 bp** | +0.7 / −0.4 | +0.6 / −0.9 | +1.4 / +0.5 | +1.9 / +1.5 | 98% / 86% | 11.8% / 20.7% | +2.8 / +1.1 |
| 0.60 / 0% / 101 bp | +1.2 / −0.4 | +1.0 / −1.2 | +2.5 / +0.5 | +3.3 / +1.2 | 99% / 76% | 11.1% / 21.5% | +4.3 / −42 |
| 0.575 / 0% / 92 bp | +0.8 / −0.5 | +0.7 / −1.1 | +2.1 / +0.5 | +2.8 / +1.4 | 97% / 73% | 10.9% / 19.4% | +4.2 / −46 |

- RPF 0.525 / 0.25% / 65 bp has the best worst-case end-marked gain, and a weekly TRD better than live's on both.
- Only it, among its neighbours, avoids freezing into the real Dec 4–5 crash; at 71 bp the same cell ends −48% at
  market. That is one path, likely luck.
- With tighter caps (90% / 75% of live's tail cost), the best worst-case cells cost about 1–1.5 / 2.5–3 pp of
  fundamental APR.

**Summary:** slightly higher RPF (0.5–0.6), a higher base fee (65–100 bp) and less donation (0–0.25%) improve
realisable returns at equal or lower tail risk on both generators. The cost is at most about 0.4 pp of F4 fundamental APR
and up to about 1 pp of its gm60. On fundamental APR alone, live is already on the joint frontier.

## Tools

```sh
uv run python scans/donfee_rpf_2026/explore.py --donation 0.25 --metric yb_apy --stat mean --tail-abs 0.258
uv run python scans/donfee_rpf_2026/explore.py --donation 1.1 --metric yb_apy --stat mean --trd 25 --share 0.9
uv run python scans/gena_112d/explore.py --donation 0.25 --metric yb_apy --stat mean --tail-abs 0.294
uv run python scans/donfee_rpf_2026/pick.py --family rfd        # also --family dfr; --caps, --trd, --share, --front
```

- `--donation` picks the RPF × base fee grid: 0, 0.25, 0.55, 1.1, 2.2 or 5%.
- `--tail-abs` is live's tail cost: 25.8%/yr on F4, 29.4%/yr on Generator A.
- On non-live grids, the star marks RPF 0.45 / 30 bp (rfd) or 0.55% / 30 bp (dfr) at that grid's fixed value.

Run on the cluster:

```sh
SCAN_END=1205 SCAN_GRID=rfd55 .venv/bin/python scans/donfee_rpf_2026/run_scan.py --ids 0-1000 --dispatch <hosts> --procs 3 --workers 6
.venv/bin/python scans/gena_112d/run_scan.py --grids rfd0,rfd25,rfd55,rfd110,rfd220,rfd500 --ids all --dispatch <hosts> --procs 6 --workers 24
SCAN_LEAN=1 SCAN_END=1205 SCAN_GRID=rfd55 uv run python scans/donfee_rpf_2026/collect.py     # locally, after rsync
SCAN_LEAN=1 uv run python scans/gena_112d/collect.py rfd0 rfd25 rfd55 rfd110 rfd220 rfd500
```

The `rfd` grids took about 30 minutes on 14 blades (Generator A 24 cores per blade, F4 about 36), with the cluster
otherwise idle.
