#!/usr/bin/env bash
# minhold-mix-y2026-v14-f30w-g40c11 (user request, 2026-12-16): hold-and-release free (hold_gap, hold_up;
# harness-yb-hold.patch). Minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14
# alone, score >= 3.0%, worst 25% within live's; from g40c11 (minhold-mix-y2026-v14-f25w-live), its own hold; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minhold-mix-y2026-v14-f30w-g40c11 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee,hold_gap,hold_up \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.03 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.774007,0.005433,0.960791,0.774998,0.255025,0.024571,0.840608,0.415883,0.412807,0.408844,0.559103,0.429255,0.549853,0.013958,0.229672
