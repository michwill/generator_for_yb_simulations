#!/usr/bin/env bash
# mintail-y2026-fg75-f20 (user request, 2026-12-11): mintail-y2026-fg75-f15 with the score floor at 2% on each source;
# the fallback fee held at live's 2% (no longer searched: flat from 1% to 10% through f15's pick), and the LevAMM's
# releverage fee searched for the first time (0.2-5%). The relax time stays at live's 90 s: it matters only when no one
# brings a fresh report, which the simulation never has (restarted at generation 8 without it). Otherwise as f15:
# minimise the mean over F4 2026 (2000 paths) and Generator A 2026 (1000 paths) of the mean of the worst 25% of each
# path's worst-week mean TRD (CVaR75), from live, 80 generations, the path inputs cached on the blades.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mintail-y2026-fg75-f20 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.2 --popsize 16 --generations 80 \
  --mask-q 75 --mask-stat cvar --fee-mode searched --minimize-tail --tail-both --floor 0.02 --floor-each --floor-lam 10 \
  --ids 1-2000 --source2 genay --ids2 1-1000 --hosts $H --procs 16 --workers 112 --cache-inputs f4,genay
