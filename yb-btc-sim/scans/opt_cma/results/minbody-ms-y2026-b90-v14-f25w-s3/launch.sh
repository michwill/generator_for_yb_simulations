#!/usr/bin/env bash
# minbody-ms-y2026-b90-v14-f25w-s3 (user request, 2026-12-14): stage 2 of the global scan, start 3 of 3 at the 2.5% floor: CMA-ES from
# basin 3 of the stage-1 map (minbody-map-y2026-v14-b90, map_basins.py), its best point:
#   RPF 0.429, storm RPF 0.429, hot at 2.28x, short window 7.2 h, long window 14.9 d, donation 0.20%, fee 39.5 bp, fast 4.55 h, slow 54.13 h (x11.89), trend_gate 0.001982, step_cap 0.001045, adj_step_max 0.02106, LevAMM fee 3.65%
# Otherwise as minbody-y2026-b90-v14-f4only-f25w: minimise the mean of the best 90% of the weekly TRD on F4 v14 alone,
# worst 25% within live's; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minbody-ms-y2026-b90-v14-f25w-s3 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 90 --mask-stat body --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.658312,0.000222,0.398591,0.622515,0.591352,0.180576,0.381463,0.665533,0.826377,0.336357,0.179963,0.913633,0.902590
