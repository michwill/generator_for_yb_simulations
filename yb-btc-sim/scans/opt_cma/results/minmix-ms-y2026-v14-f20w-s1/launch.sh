#!/usr/bin/env bash
# minmix-ms-y2026-v14-f20w-s1 (user request, 2026-12-14): stage 2 of the global scan, start 1 at the 2.0% floor: CMA-ES from basin 1 of the
# stage-1 map (minmix-map-y2026-v14, map_basins.py), its best point:
#   RPF 0.312, storm RPF 0.626, hot at 3.66x, short window 1.8 h, long window 3.8 d, donation 0.11%, fee 44.5 bp, fast 1.04 h, slow 19.98 h (x19.29), trend_gate 0.01821, step_cap 0.000824, adj_step_max 0.0115, LevAMM fee 0.91%
# Otherwise as minbody-y2026-b90-v14-f4only-f20w: minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14 alone,
# worst 25% within live's; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minmix-ms-y2026-v14-f20w-s1 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.02 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.424973,0.392223,0.692840,0.180948,0.192498,0.132746,0.428378,0.367498,0.988015,0.878067,0.122007,0.765733,0.469689
