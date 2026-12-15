#!/usr/bin/env bash
# minmix-ms-y2026-v14-f25w-s3 (user request, 2026-12-14): stage 2 of the global scan, start 3 at the 2.5% floor: CMA-ES from basin 3 of the
# stage-1 map (minmix-map-y2026-v14, map_basins.py), its best point:
#   RPF 0.413, storm RPF 0.452, hot at 2.72x, short window 10.5 h, long window 6.6 d, donation 0.00%, fee 90.9 bp, fast 1.94 h, slow 20.90 h (x10.80), trend_gate 0.008022, step_cap 0.003442, adj_step_max 0.0005893, LevAMM fee 0.22%
# Otherwise as minbody-y2026-b90-v14-f4only-f25w: minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14 alone,
# worst 25% within live's; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minmix-ms-y2026-v14-f25w-s3 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.625201,0.049664,0.509218,0.740643,0.351195,0.003446,0.709696,0.493419,0.794322,0.677847,0.471165,0.040133,0.024393
