#!/usr/bin/env bash
# mingeo-map-y2026-v14 (user request, 2026-12-14): stage 1 of a two-stage global scan for the sqrt(trd_50 x trd_90)
# objective on F4 v14 alone. No search: 2048 candidates of a scrambled Sobol sequence over the whole box of the 13
# settings (optimize.py --design sobol), 64 at a time, each scored on F4 v14 paths 1-500 as the searches score them (the
# geometric mean of the best-50% and best-90% means of the worst-week TRD; the score; the worst 25% against live's).
# The floor (2% here) only sets the logged feasibility: history.jsonl keeps the raw score, so the map serves the 2% and
# 2.5% floors alike. Stage 2 (mingeo-ms-*) starts CMA-ES searches from the best distinct basins of this map.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mingeo-map-y2026-v14 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --popsize 64 --design sobol --design-n 2048 --seed 1 \
  --mask-q 90 --mask-stat geobody --fee-mode searched --minimize-tail --floor 0.02 --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-500 --hosts $H --procs 16 --workers 112 --cache-inputs f4
