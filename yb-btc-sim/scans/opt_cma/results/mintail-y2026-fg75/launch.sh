#!/usr/bin/env bash
# mintail-y2026-fg75 (user idea, 2026-12-11): as mintail-y2026-g1, but on F4 and same-year Generator A together and on
# a wider tail: minimise the mean over the two sources of the mean of the worst 25% of each path's worst-week mean TRD
# (CVaR75), with the score (median gm60 less the peg expense) at least 1% on each source. F4 2026 continued from
# 1 January (2000 paths) + Generator A 2026 (1000 paths); the fallback fee's range widened to 10% (the policy's own
# limit; g1 ended at its 8% bound). Same 11 settings, started at live.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mintail-y2026-fg75 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee,fallback_fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max \
  --bounds rpf=0.1:0.6,fallback_fee=0.005:0.1 --sigma0 0.2 --popsize 16 --generations 80 \
  --mask-q 75 --mask-stat cvar --fee-mode searched --minimize-tail --tail-both --floor 0.01 --floor-each --floor-lam 10 \
  --ids 1-2000 --source2 genay --ids2 1-1000 --hosts $H --procs 16 --workers 112
