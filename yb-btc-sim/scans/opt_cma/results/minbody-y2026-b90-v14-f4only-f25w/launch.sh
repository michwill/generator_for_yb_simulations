#!/usr/bin/env bash
# minbody-y2026-b90-v14-f4only-f25w (user request, 2026-12-13): as minbody-y2026-b85-v14-f4only-f25w with the best 90% (user: a fast deep crash like 2020 or Dec 2026 comes about 1 year in 6), no Generator A in the search: what a
# forward-looking setup (no bootstrap of the coming year) would pick. Minimise the mean over F4 v14 2026 (2000 paths) of
# the mean of the BEST 90% of each path's worst-week mean TRD; the mean of the worst 25% no worse than live's; the
# score (median gm60 less the peg expense) at least 2.5%. The same 13 settings, from live, 100 generations, the F4
# path inputs cached on the blades. Generator A and the real tapes are checks only (validate-chain.sh).
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minbody-y2026-b90-v14-f4only-f25w --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.2 --popsize 16 --generations 100 \
  --mask-q 90 --mask-stat body --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4
