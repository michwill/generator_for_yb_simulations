#!/usr/bin/env bash
# mindon-w35-y2026-v14-f25w-g44c5 (user request, 2026-12-16): the calm and storm regimes each with their own RPF and donation rate
# (hot_donation searched, harness-yb-hot-donation.patch). Minimise the mean of the worst 35% of the weekly TRD on F4 v14 alone,
# score >= 2.5%, worst 25% within live's; from g44c5 (mintail35-ms-y2026-v14-f25w-s3), its storm donation at its calm one; sigma0 0.1, 50 generations.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mindon-w35-y2026-v14-f25w-g44c5 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee,hot_donation \
  --bounds rpf=0.1:0.6 --sigma0 0.1 --popsize 16 --generations 50 \
  --mask-q 65 --mask-stat cvar --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4 \
  --start-u 0.440363,0.925036,0.963486,0.085412,0.450177,0.014757,0.493738,0.394176,0.707310,0.629241,0.999960,0.197634,0.492569,0.014757
