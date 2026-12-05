# Base fee × donation, cbBTC, 2026 and 2025–26

The fee floor of the live policy (`report_lean`'s `base_fee`, live 30 bp) against the pool's donation APY (live
0.55%). Both feed the profit that pays for price_scale's moves: the base fee is paid by arbitrageurs, the donation by
YieldBasis. The window, paths and metrics are those of `scans/don_rpf_2026`; shared code is in `scans/lib/`.

- **Grid:** donation 0–2% in 0.05% steps (41) × base fee 10.6–101 bp in steps of ×2^(1/4) (14), with the live
  0.55% / 30 bp on the grid.
- **Everything else live:** capture 0.875, fallback 200 bp, RPF 0.45, the driver 2 h / 5 h / 42 bp / 30 bp.
- **Capture stays live.** The simulated arbitrageurs trade for any positive profit, so a higher capture would look
  better here than on chain, where arbitrageurs need a margin worth their while.
- **Both windows:** 2026 (333 days) and from 2025-01-01 (698 days), on the real tape and F4 seeds 1–100.

## Results

![Donation x base fee, 2026](results/overview.png)

![Donation x base fee, 2025-26](results/overview-2025-26.png)

*Rows: A, the APR with TRD and pressure costs at 20%; B, net of the pressure cost; C, marked at the market over BTC; D,
the average gap. Columns: the real tape, the F4 median, the mean of the worst 10% of F4 paths, and a profile along the
base fee at the live donation.*

**Selected cells** (`cells.py`). The first three columns are `yb_apy_trd_adj` at 20%; the rest are F4 medians, except
depegs, the share of F4 paths with a 7-day gap above 15%.

| window | donation / base fee | F4 median | F4 worst 10% | real | average gap | depegs | `yb_apy_par` | LP APY |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026 | **0.55% / 30 bp (live)** | **2.73%** | **−10.86%** | **−0.87%** | **4.50%** | **73%** | **5.19%** | **4.49%** |
| 2026 | 0.55% / 42 bp | 2.54% | −6.85% | 4.53% | 2.56% | 64% | 4.21% | 4.31% |
| 2026 | 0.55% / 50 bp | 1.51% | −7.40% | 2.07% | 1.85% | 50% | 3.13% | 4.07% |
| 2026 | 0.35% / 42 bp | 3.17% | −6.79% | −1.20% | 3.07% | 64% | 4.98% | 4.37% |
| 2026 | 0.15% / 42 bp | 3.70% | −8.25% | −1.11% | 4.18% | 73% | 5.66% | 4.36% |
| 2026 | 0% / 42 bp | 3.06% | −10.45% | −0.83% | 5.14% | 84% | 6.36% | 4.24% |
| 2026 | 0.15% / 30 bp | 3.15% | −12.30% | −1.29% | 6.54% | 82% | 6.60% | 4.45% |
| 2025–26 | **0.55% / 30 bp (live)** | **2.97%** | **−11.34%** | **5.54%** | **5.93%** | **93%** | **5.57%** | **4.72%** |
| 2025–26 | 0.55% / 42 bp | 2.61% | −6.30% | 4.31% | 3.32% | 88% | 4.32% | 4.51% |
| 2025–26 | 0.55% / 50 bp | 2.03% | −6.96% | 2.85% | 2.11% | 72% | 3.35% | 4.22% |
| 2025–26 | 0.35% / 42 bp | 3.04% | −6.77% | 4.53% | 4.70% | 93% | 5.08% | 4.56% |
| 2025–26 | 0.15% / 42 bp | 3.12% | −7.27% | 3.62% | 6.28% | 92% | 6.01% | 4.58% |
| 2025–26 | 0% / 42 bp | 3.45% | −8.55% | 4.17% | 7.08% | 97% | 6.81% | 4.61% |
| 2025–26 | 0.15% / 30 bp | 3.26% | −13.10% | 4.59% | 8.95% | 98% | 6.96% | 4.78% |

42 bp is the grid's 42.4 bp and 50 bp its 50.5 bp.

- **The base fee sets the tail; the donation hardly does.** The worst-10% maps are horizontal bands.
  - From 30 to 42 bp the worst 10% roughly halve in both windows: −10.9% to −6.9% over 2026, −11.3% to −6.3% from
    2025. The F4 median gap drops from 4.5% to 2.6% (5.9% to 3.3%).
  - At the live donation the median gives up 0.2–0.4 pp. `yb_apy_par` falls by about 1 pp, as more of the income goes
    into moving price_scale, and the TRD and pressure costs fall by nearly as much.
- **Above about 50 bp the yield goes.** At 60 bp the F4 median nets 1.0% in both windows, and from 70 bp it nets
  under 0.6%. The pool then tracks within a fraction of a percent, but YB earns little.
- **With a higher base fee, the donation can come down.** Fee income takes over the donation's job of funding
  price_scale's moves, and the donation is YB's cost.
  - At 42 bp, a donation of 0.15–0.35% nets a median of 3.0–3.7%, above live in both windows, with the worst 10% at
    −6.8% to −8.3%.
  - With no donation the tail worsens again (−10.5% over 2026).
  - Cutting the donation without raising the fee (0.15% / 30 bp) raises the median but worsens the tail (−12% to −13%).
- **Candidates on 100 paths** (0.35% / 42 bp better on both counts, 0.55% / 42 bp the best tail): **the fine grid
  on 500 paths does not confirm the first**. Seeds 1–100 happened to favour 42 bp. See the next section.
- **The real tape is noisy cell to cell,** as in every scan: one tape turns on whether the pool gets stuck in one
  episode. At 0.55% / 42 bp it nets 4.5% over 2026 (live −0.9%) and 4.3% from 2025 (live 5.5%).
- **Depegs stay common.** From 2025 nearly every path has a 7-day gap above 15% at some point, at any of these
  cells.

**Caveats**
- **Only arbitrage flow.** The simulator has no organic volume, so the trading a higher base fee would drive away
  is not counted; here the LP APY falls by only 0.2 pp from 30 to 42 bp.
- **Not combined yet.** The faster driver of `scans/ema_gate_2026` (0.42 h / 18 bp: worst 10% −5.1% at the live fee)
  and this fee are separate levers.

## Fine grid, 500 paths (`SCAN_GRID=fine`, `fine.py`)

Donation 0–0.60% in 0.05% steps (13) × base fee 30–52.7 bp in steps of ×2^(1/16), about 4.4% (14), on the real tape
and F4 seeds 1–500, over both windows. The worst 10% is then a mean of 50 paths, not 10. On seeds 1–100 the cells it
shares with the coarse grid are identical.

Each cell is compared with live **on the same paths**: the median of the per-path change, and the change in the
worst-10% mean, with bootstrap 90% intervals over the paths.

![Each cell against live on the same paths](results/fine.png)

![Fine grid, 2026](results/overview-fine.png)

![Fine grid, 2025-26](results/overview-fine-2025-26.png)

| window | donation / base fee | F4 median | change (pp) [90%] | worst 10% | change (pp) [90%] | gap | depegs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026 | **0.55% / 30 bp (live)** | **2.81%** | | **−11.72%** | | **4.48%** | **68%** |
| 2026 | 0.45% / 34.2 bp | 2.78% | −0.03 [−0.04, −0.01] | −11.36% | +0.37 [−0.89, +1.38] | 4.38% | 69% |
| 2026 | 0.35% / 37.3 bp | 2.91% | −0.00 [−0.02, +0.02] | −11.31% | +0.42 [−0.65, +1.50] | 4.31% | 69% |
| 2026 | 0.25% / 40.6 bp | 2.92% | +0.02 [−0.02, +0.06] | −11.24% | +0.48 [−1.03, +1.97] | 4.19% | 67% |
| 2026 | 0.15% / 44.3 bp | 3.05% | +0.08 [+0.01, +0.14] | −11.47% | +0.26 [−1.70, +2.27] | 3.77% | 66% |
| 2026 | 0.55% / 42.4 bp | 2.18% | −0.92 [−1.01, −0.82] | −8.98% | +2.75 [+1.41, +4.16] | 2.47% | 57% |
| 2026 | 0.55% / 50.5 bp | 1.52% | −1.56 [−1.66, −1.37] | −7.34% | +4.39 [+2.63, +6.31] | 1.37% | 46% |
| 2026 | 0.15% / 30 bp | 3.45% | +0.94 [+0.88, +0.99] | −13.48% | −1.76 [−3.31, −0.26] | 6.29% | 79% |
| 2025–26 | **0.55% / 30 bp (live)** | **2.84%** | | **−10.34%** | | **6.82%** | **95%** |
| 2025–26 | 0.45% / 34.2 bp | 3.15% | +0.05 [+0.01, +0.09] | −8.72% | +1.62 [+0.18, +3.00] | 6.10% | 93% |
| 2025–26 | 0.35% / 37.3 bp | 3.13% | +0.12 [+0.07, +0.18] | −8.00% | +2.34 [+0.62, +3.95] | 6.04% | 91% |
| 2025–26 | 0.25% / 40.6 bp | 3.23% | +0.15 [+0.09, +0.22] | −8.38% | +1.96 [+0.54, +3.52] | 5.94% | 91% |
| 2025–26 | 0.15% / 44.3 bp | 3.20% | +0.21 [+0.13, +0.27] | −8.27% | +2.08 [+0.33, +3.78] | 5.83% | 92% |
| 2025–26 | 0.55% / 42.4 bp | 2.49% | −0.68 [−0.75, −0.54] | −6.72% | +3.62 [+2.37, +4.81] | 3.84% | 86% |
| 2025–26 | 0.55% / 50.5 bp | 1.90% | −1.31 [−1.46, −1.16] | −6.86% | +3.48 [+1.25, +5.50] | 2.55% | 73% |
| 2025–26 | 0.15% / 30 bp | 3.15% | +0.82 [+0.74, +0.90] | −12.11% | −1.77 [−3.70, −0.01] | 9.09% | 99% |

`yb_apy_trd_adj` at 20%; the gap is the F4 median average gap, and depegs the share of F4 paths with a 7-day gap above
15%.

- **It is a trade-off, and the same one in both windows.** A lower donation raises the median, and a higher base fee
  lowers it; a higher base fee and, less so, a higher donation improve the tail.
- **The median equals live's along one line** (the black line), from live 0.55% / 30 bp to no donation at about
  50 bp. Each 0.1% of donation taken off is matched by about 3–4 bp of base fee.
- **Along that line the tail improves from 2025 and holds over 2026.**
  - From 2025, the worst 10% improve by 1.6–2.3 pp (significant from 0.45% / 34 bp to 0.15% / 44 bp), with the
    median 0.05–0.2 pp up.
  - Over 2026 the tail change is +0.2 to +0.5 pp, within the noise.
  - The gap narrows a little: 4.5% to 4.2% over 2026, 6.8% to 5.9% from 2025.
- **Off the line, one pays for the other.**
  - The fee alone, at the live donation: at 42 bp the tail improves by 2.8–3.6 pp for 0.7–0.9 pp of median; at
    50 bp by 3.5–4.4 pp for 1.3–1.6 pp.
  - Cutting the donation alone raises the median by 0.8–0.9 pp and worsens the tail by about 1.8 pp.
- **The coarse grid's 100 paths overstated the gain.** At 0.55% / 42 bp they gave −0.2 pp of median and +4.0 pp of
  tail over 2026; on 500 paths it is −0.9 pp and +2.8 pp.

So no setting here is clearly better than live on both counts in both windows. The closest is to trade donation for
base fee along the line, for example 0.35% / 37 bp or 0.25% / 41 bp: the same median, and a better tail from 2025.
Beyond that the base fee is a dial between the typical year and the bad ones.

## Run

```sh
cd ~/generator_for_yb_simulations/yb-btc-sim
.venv/bin/python scans/fee_don_2026/run_scan.py --ids 0-100 --dispatch blade-b4,blade-b5,blade-b6,blade-b9 --procs 4 --workers 64
SCAN_WINDOW=2025-26 .venv/bin/python scans/fee_don_2026/run_scan.py --ids 0-100 --dispatch blade-b8,blade-b10,blade-a3,blade-a4 --procs 4 --workers 64
uv run --no-sync python scans/fee_don_2026/collect.py          # and SCAN_WINDOW=2025-26
uv run --no-sync python scans/fee_don_2026/overview.py         # and --scan 2025-26
uv run --no-sync python scans/fee_don_2026/cells.py            # the table above
# the fine grid on 500 paths (the same blades; collect after both)
SCAN_GRID=fine .venv/bin/python scans/fee_don_2026/run_scan.py --ids 0-500 --dispatch blade-b4,blade-b9,blade-a5,blade-a8 --procs 8 --workers 64
SCAN_GRID=fine SCAN_WINDOW=2025-26 .venv/bin/python scans/fee_don_2026/run_scan.py --ids 0-500 --dispatch blade-b8,blade-b10,blade-a3,blade-a4 --procs 8 --workers 64
SCAN_GRID=fine uv run --no-sync python scans/fee_don_2026/collect.py   # and SCAN_WINDOW=2025-26
uv run --no-sync python scans/fee_don_2026/overview.py --scan fine     # and --scan fine-2025-26
uv run --no-sync python scans/fee_don_2026/fine.py                     # results/fine.png, the paired tables (results/fine.txt)
```

About 25 s per path over 2026 and 50 s from 2025 on a blade (574 cells, 16 evaluators).

## Explore

```sh
uv run python scans/fee_don_2026/explore.py                     # 2026
uv run python scans/fee_don_2026/explore.py --scan 2025-26
uv run python scans/fee_don_2026/explore.py --stat worst --pct 10
```
