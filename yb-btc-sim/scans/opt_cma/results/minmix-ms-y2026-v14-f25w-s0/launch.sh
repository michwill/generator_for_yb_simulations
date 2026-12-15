#!/usr/bin/env bash
# minmix-ms-y2026-v14-f25w-s0 (user request, 2026-12-14): stage 2 of the global scan, start 0 at the 2.5% floor: CMA-ES from live (the single-start for comparison)
# Otherwise as minbody-y2026-b90-v14-f4only-f25w: minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14 alone,
# worst 25% within live's; sigma0 0.2, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minmix-ms-y2026-v14-f25w-s0 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.2 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4
