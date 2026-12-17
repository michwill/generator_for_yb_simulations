#!/usr/bin/env bash
# minhold-ramp-mix-y2026-v14-f25w-g49c15 (user request, 2026-12-17): hold-and-release with linear ramps after both thresholds
# (hold_shape 5 fixed; hold_ramp, hold_ramp_down searched; *-hold-ramp2.patch). Minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the
# weekly TRD on F4 v14 alone, score >= 2.5%, worst 25% within live's; from g49c15 (minhold-w10-y2026-v14-f25w-live) with an
# upward ramp of 2% and none downward; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minhold-ramp-mix-y2026-v14-f25w-g49c15 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee,hold_gap,hold_up,hold_ramp,hold_ramp_down --fixed hold_shape=5 \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.803831,0.953175,0.999936,0.751161,0.207419,0.005818,0.241369,0.390809,0.093555,0.146918,0.116034,0.481442,0.769695,0.297376,0.436297,0.447214,0.000000
