#!/usr/bin/env bash
# minhold-soft-mix-y2026-v15-f25s-live (user idea, 2026-12-18): minhold-en-mix-y2026-v15-f25w-live with a smooth score floor: minimise the mixed metric x
# (1 + 0.1 softplus((2% - score) / 0.25%)) (lands near a 2.5% score), the worst 25% within live's (hard);
# hold switch on; from live with the hold at 0.1% / 5%; sigma0 0.2, 50 generations; 48 paths per blade.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minhold-soft-mix-y2026-v15-f25s-live --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee,hold_gap,hold_up \
  --bounds rpf=0.1:0.6 --fixed hold_enable=1 --sigma0 0.2 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.02 --floor-soft 0.0025 --floor-a 0.1 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 48 --workers 128 --cache-inputs f4 \
  --start-u 0.700000,0.000000,0.317394,0.654313,0.473197,0.302765,0.273003,0.500000,0.305865,0.519798,0.437618,0.606912,0.682606,0.223607,0.210526
