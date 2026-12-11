#!/usr/bin/env bash
# mintail-y2026-fg75-f15 (user request, 2026-12-11): mintail-y2026-fg75 with the score floor raised from 1% to 1.5% on
# each source, because fg75's pick earns little on the real tape (most of it in the late-2026 crash). Everything else
# as fg75: minimise the mean over F4 2026 (2000 paths) and Generator A 2026 (1000 paths) of the mean of the worst 25% of
# each path's worst-week mean TRD (CVaR75), the score (median gm60 less the peg expense) at least 1.5% on each source;
# the same 11 settings and bounds, started at live, 80 generations. Each blade keeps its paths' built inputs in /tmp for
# the run (--cache-inputs).
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mintail-y2026-fg75-f15 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee,fallback_fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max \
  --bounds rpf=0.1:0.6,fallback_fee=0.005:0.1 --sigma0 0.2 --popsize 16 --generations 80 \
  --mask-q 75 --mask-stat cvar --fee-mode searched --minimize-tail --tail-both --floor 0.015 --floor-each --floor-lam 10 \
  --ids 1-2000 --source2 genay --ids2 1-1000 --hosts $H --procs 16 --workers 112 --cache-inputs f4,genay
