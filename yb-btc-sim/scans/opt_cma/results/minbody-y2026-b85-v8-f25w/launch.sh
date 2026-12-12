#!/usr/bin/env bash
# minbody-y2026-b85-v8-f25w (user request, 2026-12-12): as minbody-y2026-b85-f25w on F4's eighth version (SCAN_F4=v8: slower, smoother squeezes; 4 h bursts weighted up; cascades that cluster in drawdowns). Minimise the mean over F4 2026 (2000 paths) and
# Generator A 2026 (1000 paths) of the mean of the BEST 85% of each path's worst-week mean TRD, so that most paths see
# no discount at all; the worst 15% are left out of the objective but capped: on each source the mean of the worst
# 25% may be no worse than live's. The score (median gm60 less the peg expense) at least 2.5% on each source. The
# same 13 settings as mintail-y2026-fg75-f20w / f25w (the storm detector's windows and trigger, the LevAMM fee among
# them; the fallback fee and relax time at live's), from live, 100 generations, the path inputs cached on the blades.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v8 nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
  --run minbody-y2026-b85-v8-f25w --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee \
  --bounds rpf=0.1:0.6 --sigma0 0.2 --popsize 16 --generations 100 \
  --mask-q 85 --mask-stat body --fee-mode searched --minimize-tail --tail-both --floor 0.025 --floor-each \
  --floor-lam 10 --tail-cap-q 75 --tail-cap-rel 1 \
  --ids 1-2000 --source2 genay --ids2 1-1000 --hosts $H --procs 16 --workers 112 --cache-inputs f4,genay
