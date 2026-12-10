#!/usr/bin/env bash
# f4c-drv97: f4c-drv with the weekly-tail cap at 0.97 x live (user choice, 2026-12-10). The mask statistic jitters by
# about 0.3 pp between near-identical candidates on the same paths, and the cap keeps the low draws, so f4c-drv's 1.0 x
# held about 1.01-1.03 x in a fresh evaluation; 0.97 x aims at a true 1.0 x. Otherwise as f4c-drv (cascade F4, dims calm
# RPF, storm gap, hot k, donation and the base fee (searched), the rest at f4-drv's fixed values; lam 1); starts at
# f4c-drv's best.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_F4=cascade .venv/bin/python scans/opt_cma/optimize.py --run f4c-drv97 --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee --bounds rpf=0.1:0.6 \
  --fixed step_cap=0.0012168535337767552,adj_step_max=0.0015734616922472434,fallback_fee=0.03017484403939831,fast_hl=4835,slow_ratio=1.0215,trend_gate=0.026555403645960245 \
  --start rpf=0.3592483535271599,hot_gap=0.4940617270964215,hot_k=2.529164232152075,donation=0,fee=0.004688115029110898 \
  --sigma0 0.15 --popsize 16 --generations 80 \
  --mask-rel 0.97 --fee-mode searched --lam 1 --ids 1-3000 --hosts $H --procs 16 --workers 112
