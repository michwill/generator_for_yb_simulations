#!/usr/bin/env bash
# mintail-y2026-g1 (user idea, 2026-12-10): minimise the absolute weekly tail (the mean of the worst 10% of each
# path's worst-week mean TRD) with the score (median gm60 less the peg expense) at least 1%, on F4 2026 continued from
# 1 January (2000 paths); verified on held-out F4, same-year Generator A and the real tape. Searched: calm RPF, storm
# gap, hot k, donation, base fee, fallback (no-report) fee, EMA half-lives, trend gate, step cap and the pool's step
# limit; started at live.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mintail-y2026-g1 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee,fallback_fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max \
  --bounds rpf=0.1:0.6 --sigma0 0.2 --popsize 16 --generations 90 \
  --fee-mode searched --minimize-tail --floor 0.01 --floor-lam 10 --ids 1-2000 --hosts $H --procs 16 --workers 112
