#!/usr/bin/env bash
# f4-drv-soft: the RPF driver with the base fee searched and the tail cap a penalty (user request, 2026-12-09).
# Dims: calm RPF, storm gap (storm = calm + gap), hot k, donation and the base fee; trend lean off and the rest at
# f4-drv's fixed values (g105c10 of f4-gm60-8d). Objective: median gm60 less the peg expense, less lam = 1 x the excess
# of the worst-10% weekly TRD mean over 0.8 x live's. Each candidate at its own fee, one cell per path; 3,000 F4 seeds.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
.venv/bin/python scans/opt_cma/optimize.py --run f4-drv-soft --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee --bounds rpf=0.1:0.6 \
  --fixed step_cap=0.0012168535337767552,adj_step_max=0.0015734616922472434,fallback_fee=0.03017484403939831,fast_hl=4835,slow_ratio=1.0215,trend_gate=0.026555403645960245 \
  --start rpf=0.30,hot_gap=0.40,hot_k=2.75,donation=0,fee=0.0038 --sigma0 0.15 --popsize 16 --generations 80 \
  --mask-rel 0.8 --fee-mode searched --lam 1 --ids 1-3000 --hosts $H --procs 16 --workers 112
