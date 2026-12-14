#!/usr/bin/env bash
# mingeo-y2026-v14-f4only-f25w (user request, 2026-12-13): as minbody-y2026-b90-v14-f4only-f25w, F4 v14 alone, but minimising sqrt(trd_50 x trd_90):
# the geometric mean of the mean of the best 50% and the mean of the best 90% of the paths' worst-week mean TRD
# (--mask-stat geobody --mask-q 90). The best 50% pulls the calm years' discounts down, the best 90% keeps the hard ones
# in. Worst 25% no worse than live's, the score at least 2.5%; the same 13 settings, from live, 100 generations, the F4
# path inputs cached on the blades. Generator A and the real tapes are checks only (validate-chain.sh).
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v14 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run mingeo-y2026-v14-f4only-f25w --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.2 --popsize 16 --generations 100 \
  --mask-q 90 --mask-stat geobody --fee-mode searched --minimize-tail --floor 0.025 \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --hosts $H --procs 16 --workers 112 --cache-inputs f4
