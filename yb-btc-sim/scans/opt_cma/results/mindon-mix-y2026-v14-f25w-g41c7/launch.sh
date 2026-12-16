#!/usr/bin/env bash
# mindon-mix-y2026-v14-f25w-g41c7 (user request, 2026-12-16): the calm and storm regimes each with their own RPF and donation rate
# (hot_donation searched, harness-yb-hot-donation.patch). Minimise sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14 alone,
# score >= 2.5%, worst 25% within live's; from g41c7 (minmix-ms-y2026-v14-f25w-s2), its storm donation at its calm one; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mindon-mix-y2026-v14-f25w-g41c7 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee,hot_donation \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat geocvar --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.528893,0.722709,0.995677,0.208069,0.361691,0.011116,0.499538,0.802709,0.821497,0.392374,0.997190,0.225979,0.598995,0.011116
