#!/usr/bin/env bash
# F4 pool runs on the current generator: section 5 (2025-03-24 .. 2026-11-08, Pyth texture) and section 6
# (2024-11-30 .. 2026-11-30, kline inputs), slices from 2016 and continuations from the real price. cbBTC, crvUSD = 1.
set -euo pipefail
cd "$(dirname "$0")/.."
export SYNTH_SCRATCH=${SYNTH_SCRATCH:-/tmp} MARKETS=cbbtc CRVUSD_PAR=1
W=${WORKERS:-3}
uv run python synth/run_mc.py --gen f4slice --seeds 1-40 --workers $W --out results/f4slice.jsonl
uv run python synth/run_mc.py --gen f4 --seeds 1-20 --workers $W --out results/f4.jsonl
uv run python synth/run_windows.py --window 2y --gen f4slice --seeds 1-40 --workers $W
uv run python synth/run_windows.py --window 2y --gen f4 --seeds 1-40 --workers $W
echo "all F4 runs done"
