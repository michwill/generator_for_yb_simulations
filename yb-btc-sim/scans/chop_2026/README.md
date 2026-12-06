# What works on F4 with post-shock choppiness, cbBTC, 2026 and 2025–26

The F4 generator now has post-shock choppiness and breakout drift (`enable_post_shock_chop`, commit 4af1923;
`scans/regime_2026` section 4 explains why). These paths are a different distribution from the one every earlier
scan ran on. This scan does two things on them:
- re-baselines the earlier levers against the same live pool;
- tests a reserve gate anchored on shocks: follow the price through the shock, then keep the reserve while the price
  chops.

Each lever is also checked against the real tape.

Windows, paths and metrics are those of the other scans:
- the real tape and F4 seeds 1–100;
- crvUSD = 1;
- `yb_apy_trd_adj` at 20% (APR at fundamental value, discounted by TRD and net of the pressure cost).

Shared code is in `scans/lib/`.

## The paths against real BTC

The scan paths are continuations from the real price at 2024-11-30. They are not slices from 2016, so they were
checked against real 2024-11-30 .. 2026-11-30 directly. Figures are the F4 median over seeds 1–100, with the 10–90%
range in brackets. VR is the net move squared over the realized variance: 1 for a random walk, below 1 when the price
comes back.

| | real | F4 now | F4 before |
| --- | --- | --- | --- |
| annualized spread, 1 h / 1 day / 1 week | 45% / 43% / 41% | 45% / 42% / 44% | 44% / 43% / 45% |
| VR at any time, 6 h / 24 h / 72 h | 0.97 / 0.93 / 0.87 | 0.91 / 0.88 / 0.93 | 0.97 / 0.95 / 0.97 |
| 4 h shocks (above 3σ of the trailing month) a year | 56 | 50 [46, 54] | 52 |
| VR after a shock, 6 h / 24 h / 72 h | 0.82 / 0.72 / 0.74 | 0.74 / 0.66 / 0.74 | 0.98 / 0.90 / 0.92 |
| VR of 72 h windows that start calm and contain a shock | 1.25 | 1.04 [0.83, 1.23] | 0.99 |
| further move in the shock's direction after a week | +21% | +17% [−11%, +42%] | −4% |
| log return over the two years | −48% | −28% [−47%, −10%] | −28% |

Over 2024–26, F4 is a little choppier than real at 6–24 h. Real BTC was choppier than that over 2017–26, so this
reflects the recent era of real BTC rather than a flaw in F4. It makes F4 slightly kind to pools that follow the price
within hours.

## The shock gate in the simulator

`patches/twocrypto-reserve.patch` extends the research reserve's regime gate; `patches/harness-yb-reserve.patch` adds
its fields (`pool.shock_*`) and the `pool_shock_count` metric. It is off by default. With it off, results are
bit-identical to the earlier evaluator. This was checked on the real tape, live and with a 1% reserve gated by
volatility or ungated, and with a 1% reserve and a hold of 0.

- **Shock:** the 4 h move of ln price_oracle (against its value at the quarter-hour mark 16 quarters back) exceeds
  `shock_k` σ. σ² is a 10-day EMA of the squared 4 h move, sampled at each quarter-hour mark. Using the same
  statistic means price_oracle's 10-minute smoothing does not bias σ.
- **Follow:** while the shock lasts and for `shock_follow` seconds after it (4 h unless the grid sets it), the reserve
  may be spent on moving price_scale.
- **Hold:** for the next `shock_hold` seconds the gate is closed. A move may not take the reserve below the level it had
  when the gate closed, so the pool spends only what it earns meanwhile.
- **Quiet:** after that the reserve may be spent freely (`shock_quiet` 0). With `shock_quiet` 1 it stays kept, and the
  reserve then serves shocks only.
- **`reserve_refill` (s, 0–1; default 1):** the refill speed of dynamic RPF. The share added to the floor is
  RPF × (1 − s (1 − level / target)). s = 1 is bit-identical to dynamic RPF; s = 0 never refills.
- **`gate_static_rpf` (added after the first pass):** with 1, while any gate is closed the pool runs the configured RPF
  instead of dynamic RPF, so a closed pool behaves as the live one. With 0, the default, nothing changes.
- **Metrics:** `pool_shock_count` counts shocks at least 24 h apart; `pool_regime_closed_share` is the share of time
  the gate is closed.
- **Real 2026 tape:** at 3σ the gate sees 50 shocks in 11 months (offline, real BTC has about 55 a year). With a 72 h
  hold it is closed 42% of the time.

| grid | first axis | second axis | results |
| --- | --- | --- | --- |
| `hold` (default) | reserve 0–2% (7) | hold after a 3σ shock 0–168 h (7) | `results/scan.npz` |
| `quiet` | reserve (7) | hold (7), and kept outside shocks too | `results/scan-quiet.npz` |
| `follow` | follow time 0–16 h (6); 1% reserve | hold (7) | `results/scan-follow.npz` |
| `k` | threshold 2–5σ (6); 1% reserve | hold (7) | `results/scan-k.npz` |
| `rate` | rate_lean's speed cap 0.04–10.24%/h (9); 1% reserve | hold (7) | `results/scan-rate.npz` |
| `regime` | reserve (7) | the volatility gate of `scans/regime_2026` (8) | `results/scan-regime.npz` |
| `fee` | donation APY 0–1.5% (7) | base fee 21–85 bp (9) | `results/scan-fee.npz` |
| `ema` | the driver's half-lives ×0.25–×8 (11) | its trend gate 10–168 bp (9) | `results/scan-ema.npz` |
| `holds`, `quiets`, `regimes` | as `hold`, `quiet`, `regime` | with the configured RPF while closed (`gate_static_rpf`) | `results/scan-holds.npz` … |
| `static` | reserve never refilled 0–2% (7) | hold (7) | `results/scan-static.npz` |
| `ema2` (500 paths) | half-lives ×0.25–×1 (5) | trend gate 42–119 bp (7) | `results/scan-ema2.npz` |
| `fee2` (500 paths) | donation 0–0.55% (4) | base fee 30–60 bp (9) | `results/scan-fee2.npz` |
| `static2` (500 paths) | reserve never refilled 0–0.5% (5) | hold 0–168 h (4) | `results/scan-static2.npz` |
| `refill`, `refillh` (500 paths) | reserve 0–2% (6) | refill speed s 0–1 (8); `refillh` with the 72 h hold and live RPF while held | `results/scan-refill.npz`, `scan-refillh.npz` |

A reserve of 0 is the live pool; a hold of 0 is the ungated reserve. The 2025–26 window adds `-2025-26` to each name.

## Results (`paired.py`, `abtest.py`, `consistency.py` → `results/*.txt`)

Each cell is compared with live on the same paths: the median of the per-path change, the change in the mean of the
worst 10%, and bootstrap 90% intervals. The 100-path grids give medians to about ±0.1 pp, but their worst-10% means
(10 paths) move by ±2–5 pp between neighbouring cells. Every claim about tails below therefore comes from the 500-path
grids (`ema2`, `fee2`, `static2`) unless marked. Live on 500 F4 paths: median 2.87% and worst 10% −11.62% over 2026;
2.93% and −10.47% over 2025–26.

**Change against live, pp: median / worst 10%** (500 paths unless marked)

| lever | cell | 2026 | 2025–26 | real tape 2026 / 2025–26 |
| --- | --- | --- | --- | --- |
| base fee and donation | 0.15% / 42 bp | +0.14 / +1.56 | **+0.14 / +1.62** | −0.24 / −1.92 |
| | 0% / 50 bp | −0.12 / +2.11 | −0.15 / +0.45 | −0.27 / −1.93 |
| | 0.15% / 50 bp | −0.55 / +4.08 | −0.51 / +1.72 | +4.52 / −0.80 |
| the driver: half-lives × / trend gate | ×0.5 / 50 bp | +0.19 / +1.35 | +0.20 / +0.67 | +4.39 / −0.18 |
| | ×0.5 / 84 bp | +0.46 / +0.63 | +0.43 / −0.36 | +1.10 / −1.01 |
| | ×0.25 / 119 bp | +0.55 / −0.27 | +0.53 / −0.26 | −1.86 / −1.16 |
| reserve never refilled, kept 72 h after a shock | 0.1% | −0.24 / +3.06 | −0.11 / +1.27 | +5.15 / −2.32 |
| | 0.2% | −0.53 / +2.93 | −0.23 / +1.46 | +4.92 / −2.34 |
| refilled reserve, shock gate, live RPF while held (100) | 0.2% / 72 h | −1.92 / +3.83 | −2.75 / +8.45 | +0.66 / −5.86 |
| refilled reserve, shock gate as first built (100) | 0.2% / 168 h | −3.02 / +3.14 | −3.35 / +7.76 | +0.04 / −7.46 |
| refilled reserve spent only on shocks, live RPF otherwise (100) | 0.2% | −1.51 / +0.57 | −1.44 / +3.55 | +3.57 / −2.81 |
| volatility gate, live RPF while closed (100) | 0.2% / 0.5× | −0.82 / +1.94 | −0.74 / +4.74 | +1.76 / −0.79 |
| rate_lean, 1% reserve (100) | 0.32%/h | −1.77 / +5.54 | −1.81 / +9.25 | +1.65 / −4.59 |

- **Nothing beats live on both counts in both windows.** The one cell clear of the noise on both is a 42 bp base fee
  with 0.15% donation, over 2025–26 only. Over 2026 the same cell gives +0.14 / +1.56, with a tail interval that reaches
  below zero. The levers trade median for tail, as on the earlier paths.
- **The shock gate as first built barely helps.** Against the same reserve ungated, it adds 0.2–0.45 pp of median and
  0.3–0.8 pp of tail in both windows, at every reserve size. But a refilled reserve costs 3–4 pp of median, so the gate
  does not rescue it.
  - The reason is dynamic RPF, not when the reserve is spent. The gate stops the locked reserve being spent; it does
    not stop the pool spending new headroom.
  - Dynamic RPF keeps the effective RPF near 0.30 instead of 0.45 at any reserve size (`scans/reserve_2026`). A third
    more of every profit becomes headroom, and the pool spends it on following the price. Its gap to the price falls
    from 4.5% to 0.2–0.3%, even when the gate is closed 95% of the time (`quiet`).
- **With the configured RPF while the gate is closed (`gate_static_rpf`), the hold does much more.** Against the ungated
  reserve it adds 0.3–2.5 pp of median and 1–3 pp of tail, more for longer holds and smaller reserves. That still
  leaves 2–3 pp of median cost at 0.2–2%.
- **What works is keeping the live RPF almost all the time and a small reserve for rare spending.** Two variants give
  0.1–0.8 pp of median for 1.3–5 pp of tail:
  - a reserve never refilled;
  - the volatility gate at 0.5× with the live RPF while closed.

  A reserve spent only on shocks costs more: 1.4–1.5 pp of median at 0.2%. Which moments the reserve is spent in
  matters less. A 72 h hold after shocks adds 0.07–0.25 pp of median to the never-refilled reserve and nothing
  measurable to its tail.
  - Per pp of median given up, the never-refilled reserve buys about 13× its cost in tail over 2026 (0.1%) and 6–12×
    over 2025–26.
  - A higher base fee buys 7× over 2026 (0.15% / 50 bp) and 3× over 2025–26.
  - But a reserve that is never refilled runs out. In practice it would need re-seeding, which is a much slower refill
    than dynamic RPF.
- **The driver: a higher trend gate lifts the median by up to 0.6 pp; its tail effect is within noise** (±1–2 pp at
  500 paths). The faster half-lives (×0.35–×0.5, about 0.7–1 h / 1.8–2.5 h) do slightly better than live's. The
  100-path grid showed three cells beating live on both counts over 2025–26; at 500 paths they do not.

**How fast to refill the reserve** (`refill`, `refillh`, 500 paths)

The reserve that is never refilled is small and short-lived:
- it is 0.1–0.5% of LP value (about 0.2–1% of YB equity);
- it sits below a quarter of its size 70–88% of the time, and 2–15% of it is left at the end of the window;
- so it is mostly one early spend.

The refill speed s is a dial between that and dynamic RPF. The share of profit added to the floor is
RPF × (1 − s (1 − level / target)): s = 1 is dynamic RPF, s = 0 never refills.

| reserve / s | 2026, no hold | 2026, 72 h hold | 2025–26, no hold | 2025–26, 72 h hold | effective RPF | real 2026 / 2025–26, hold |
| --- | --- | --- | --- | --- | --- | --- |
| 0.1% / never | −0.35 / +2.48 | −0.24 / +3.06 | −0.18 / +1.09 | −0.11 / +1.27 | 0.45 | +5.15 / −2.32 |
| 0.1% / 0.05 | −0.77 / +3.23 | −0.46 / +3.42 | −0.62 / +1.74 | −0.39 / +1.86 | 0.43–0.44 | +5.49 / −2.49 |
| 0.1% / 0.2 | −1.80 / +5.19 | −1.03 / +4.36 | −1.64 / +4.13 | −0.95 / +3.09 | 0.38–0.41 | +4.49 / −1.75 |
| 0.1% / 1 (dynamic RPF) | −3.66 / +8.43 | −2.51 / +7.06 | −3.63 / +7.69 | −2.44 / +6.75 | 0.30–0.33 | +1.52 / −5.01 |
| 0.5% / 0.2 | −2.78 / +6.86 | −1.97 / +6.11 | −2.34 / +5.25 | −1.41 / +2.66 | 0.37–0.41 | +3.29 / −1.91 |
| 2% / 0.2 | −3.65 / +8.69 | −3.05 / +9.28 | −3.25 / +5.25 | −2.60 / +6.86 | 0.39–0.43 | +0.33 / −4.02 |

Change against live in pp (median / worst 10%). The hold is the shock gate (3σ, 72 h) with the live RPF while held.
The effective RPF is the range over windows and hold.

- **The refill speed is a smooth trade, with no sweet spot.**
  - As s rises, the median cost rises steadily: from 0.1–0.35 pp (never) to 2.4–3.7 pp (dynamic RPF).
  - So does the tail gain: from +1–3 pp to +7–8 pp. Paths that depeg go from 60–90% down to 2–45%.
  - Tail bought per pp of median is highest with no refill (6–13×) and falls with s: about 2.5–7× at s = 0.05–0.2,
    2–3× at dynamic RPF.
  - That is the base fee's range: 3–7× at 50–60 bp with 0.15–0.55% donation.
  - Nothing beats live on the median.
- **Here the aftershock hold pays.** For reserves of 0.1–0.5% it cuts the median cost by 30–45% at every refill speed
  (less at 2%): at 0.1% and s = 0.2, from
  1.80 to 1.03 pp over 2026 and from 1.64 to 0.95 pp over 2025–26. It gives up a little of the tail gain at fast
  refills. Holding through aftershocks makes a refilled reserve cheaper, but not free.
- **The size matters more than the refill once the reserve is large.** At 1–2% the reserve rarely runs low, and the
  pool simply follows the price.
- **Real tape:**
  - Over 2026 the small held reserves with s ≤ 0.2 gain 4–5.5 pp, because they head off live's depeg there.
  - Over 2025–26 they lose 1.7–2.8 pp. Without the hold, the real changes match the F4 look-alikes (80% inside the
    band, correlation 0.98); with it, real does worse than F4 (45%).

**What the chop changes** (`abtest.py`: the same seeds with `enable_post_shock_chop` off, i.e. the earlier F4)

- **Live hardly moves:** 2.87% / −11.62% with the chop against 2.81% / −11.72% without over 2026; 2.93% / −10.47%
  against 2.84% / −10.34% over 2025–26.
  - Seeds 1–100 alone show 2.48% / −7.61% against 2.73% / −10.86%. That gap is sampling noise in a 10-path tail.
- **The fee and driver levers move by 0.1–0.3 pp of median at most;** their tails agree within noise.
- **The reserve is a little cheaper with the chop** (−3.2 against −4.1 pp of median at 100 paths), and its tail gain is
  about half as large (+2.7 against +5.0 pp).
- **The choppiness itself does not reward holding a reserve.** It exists, after shocks, on these paths. But the pool's
  costs are set by how much it follows (its RPF), not by whether it follows during aftershocks.

**Is the real tape consistent with F4?** (`consistency.py`)

- **The real tapes sit at opposite ends for live:** the 17th percentile of F4 for 2026 (live depegs: average gap 9.3%,
  7-day gap 32%) and the 80th for 2025–26.
- **Each cell's real change is compared with the median change on F4 paths where live does about as well as on the
  real tape** (the nearest fifth by live's result).
- **The levers that do not spend a reserve are consistent:**
  - for most grids, 73–100% of the cells' real changes fall inside those look-alikes' 10–90% band (500-path `fee2` /
    `ema2`: 89–97%; the 100-path `fee` grid, with its tight bands, 63–65%);
  - over 2025–26 the fee pattern across cells matches (correlation 0.6–0.9).
- **The live-RPF reserve variants are not.** Over 2025–26 the real tape penalises them 1–1.75 pp more than
  look-alike F4 paths do, on average; only 0–52% of cells fall inside the band. In the 100-path grids the pattern
  across cells still correlates at 0.75–0.98.
  - The likely cause: these variants spend the reserve following shocks. F4 makes a shock run on further over the next
    three days than real 2024–26 did (+12% of the shock against −1%).
  - So F4 flatters following shocks.
- **On the 2026 tape most reserve variants gain, by up to 6 pp,** because a small reserve heads off live's depeg there.
  The never-refilled reserve's gain (+5 pp) is at F4's 95th percentile.
- **Caveat:** the live parameters were tuned on 2024–26, so the real tapes are in-sample for live. Most changes from
  live are negative on the 2025–26 tape (−0.2 to −3 pp for the fee and driver cells).

## To 2026-12-05 (`SCAN_END=1205`: `results/*-to1205*`)

The `refill` and `refillh` grids were rerun with the windows extended to 2026-12-05 20:00, the end of the kline cache.
This brings in the November 2026 fall and the Dec 4–5 crash. Each F4 path is its two-year path unchanged to 2026-11-30,
then a fresh F4 continuation from its end price; the real reserve grids were also rerun to Dec 5 on the real tape
alone. Output: `paired-to1205.txt`, `consistency-to1205.txt`.

**Live on the real tape:**

| real tape, live | `yb_apy` | `trd_adj` | TRD at end | market total |
| --- | --- | --- | --- | --- |
| 2026 | 5.87% | 0.24% | 0% | +5.4% |
| 2025–26 | 7.32% | 6.07% | 9.6% | +3.6% |

**Reserve cells on the real tape:**
- With a refill speed of 0.05–0.2, or held after shocks, they reach `trd_adj` 3–5%. But they end with a TRD of 26–38%,
  and their market totals are −19 to −31%: the hold backfired on the Dec 4–5 continuation.
- Over the 557 real-tape reserve cells of every reserve grid:
  - none beats live in both windows under `trd_adj`;
  - 15 do under the end-marked metric, scattered: neighbours flip sign;
  - 2 do under the market total.
- On the real tape to Dec 5, no reserve combination helps reliably.

**F4 to Dec 5:**
- Medians moved by at most 0.1 pp and tails by ±1.5 pp.
- 5–9% of paths end with a TRD above 10%, the same for live and the reserves.
- Consistency of the real tape with F4 fell in 2026: 55% (`refill`) and 48% (`refillh`) of cells inside the 10–90%
  band.

Generator A runs the same grids on 22 rolling real windows in `scans/gena_112d`.

## Run

Unlike the earlier scans, the raw per-path results (`results/raw*/`, about 1.7 GB) are not tracked. They are in the
cluster workspace, and `run_scan.py` rebuilds them. The collected `results/scan*.npz` are tracked, as are the hourly
paths of the 100-path sets; the 500-path sets' paths are rebuilt by the generator.

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
scripts/build_pressure_evaluator.sh                          # both evaluators, with the shock gate
H=blade-a4,blade-a5,blade-a8,blade-b6,blade-b9,blade-a6,blade-a7,blade-a10
for w in 2026 2025-26; do for g in hold quiet follow k rate regime fee ema; do
  SCAN_GRID=$g SCAN_WINDOW=$w .venv/bin/python scans/chop_2026/run_scan.py --ids 0-100 --dispatch $H --procs 2 --workers 4
done; done
# then, locally (after copying results/raw* back): collect each, and the tables
SCAN_GRID=quiet SCAN_WINDOW=2025-26 uv run --no-sync python scans/chop_2026/collect.py   # likewise each grid / window
uv run --no-sync python scans/chop_2026/paired.py > scans/chop_2026/results/paired.txt
uv run --no-sync python scans/chop_2026/paired.py --grids ema2,fee2,static2,refill,refillh > scans/chop_2026/results/paired-500.txt
uv run --no-sync python scans/chop_2026/abtest.py > scans/chop_2026/results/abtest.txt
uv run --no-sync python scans/chop_2026/consistency.py > scans/chop_2026/results/consistency.txt
```

The A/B runs set `SCAN_F4=nochop` (results `raw<...>-nochop`); the 500-path grids use `--ids 0-500 --procs 4 --workers 8`;
the static-RPF grids are `holds`, `quiets`, `regimes`, `static`.
