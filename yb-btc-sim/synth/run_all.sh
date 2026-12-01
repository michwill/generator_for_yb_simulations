#!/usr/bin/env bash
# What REPORT.md shows: cbBTC under its live parameters, crvUSD = 1. The historical run through the same pipeline,
# controls on the real hourly path, the F4 generator started fresh at 2025-03-24 and sliced from its 2016 origin,
# the year-by-year volatility comparison and the figures. About 10 minutes on 4 workers.
set -euo pipefail
cd "$(dirname "$0")/.."
export SYNTH_SCRATCH=${SYNTH_SCRATCH:-/tmp} MARKETS=${MARKETS:-cbbtc} CRVUSD_PAR=${CRVUSD_PAR:-1}
W=${WORKERS:-4}
mc() { uv run python synth/run_mc.py "$@"; }
mc --gen real --seeds 1 --method identity --out results/real-identity.jsonl
mc --gen real --seeds 1-3 --workers 3 --out results/real-bootstrap.jsonl
mc --gen f4 --seeds 1-20 --workers $W --out results/f4.jsonl
mc --gen f4slice --seeds 1-40 --workers $W --out results/f4slice.jsonl
uv run python synth/yearly_compare.py 40
uv run python synth/plot_trajectories.py f4
uv run python synth/plot_trajectories.py f4slice
