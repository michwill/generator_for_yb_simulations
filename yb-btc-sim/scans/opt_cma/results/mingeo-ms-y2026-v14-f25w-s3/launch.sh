#!/usr/bin/env bash
# mingeo-ms-y2026-v14-f25w-s3 (user request, 2026-12-14): stage 2 of the global scan, start 3 of 3 at the 2.5% floor: CMA-ES from
# basin 3 of the stage-1 map (mingeo-map-y2026-v14, map_basins.py), its best point:
#   RPF 0.320, storm RPF 0.688, hot at 1.31x, short window 13.9 h, long window 2.0 d, donation 0.46%, fee 45.4 bp, fast 2.32 h, slow 12.55 h (x5.41), trend_gate 0.001557, step_cap 0.0006937, adj_step_max 0.02123, LevAMM fee 2.29%
# Otherwise as mingeo-y2026-v14-f4only-f25w: sqrt(trd_50 x trd_90) on F4 v14 alone, worst 25% within live's; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mingeo-ms-y2026-v14-f25w-s3 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 90 --mask-stat geobody --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.440883,0.459247,0.055149,0.828808,0.000087,0.276433,0.435796,0.529710,0.563837,0.277420,0.079980,0.915555,0.757867
