#!/usr/bin/env bash
# minmix-ms-y2026-v14-f25w-s1 (user request, 2026-12-14): stage 2 of the global scan, start 1 at the 2.5% floor: CMA-ES from basin 1 of the
# stage-1 map (minmix-map-y2026-v14, map_basins.py), its best point:
#   RPF 0.552, storm RPF 0.678, hot at 5.44x, short window 14.4 h, long window 3.0 d, donation 0.08%, fee 60.3 bp, fast 1.16 h, slow 11.01 h (x9.45), trend_gate 0.0006467, step_cap 0.006939, adj_step_max 0.00216, LevAMM fee 0.89%
# Otherwise as minbody-y2026-b90-v14-f4only-f25w: minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14 alone,
# worst 25% within live's; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minmix-ms-y2026-v14-f25w-s1 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.904387,0.156995,0.938971,0.840235,0.114459,0.112090,0.548111,0.391157,0.749879,0.062846,0.642419,0.357337,0.462786
