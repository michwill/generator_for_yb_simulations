#!/usr/bin/env bash
# f4c-drv: the RPF driver re-optimised on F4 with deleveraging cascades (the generator's fifth version, the default
# from 2026-12-10; user request). As f4-drv-soft but with the cap at 1.0 x live, the setting the user chose for
# f4-drv-volfee: dims calm RPF, storm gap, hot k, donation and the base fee (searched), trend lean off and the rest at
# f4-drv's fixed values; no vol-gated fee (a wash on F4 with and without cascades). Objective: median gm60 less the peg
# expense, less lam = 1 x the excess of the worst-10% weekly TRD mean over live's. Starts at f4-drv's best.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
SCAN_F4=cascade .venv/bin/python scans/opt_cma/optimize.py --run f4c-drv --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee --bounds rpf=0.1:0.6 \
  --fixed step_cap=0.0012168535337767552,adj_step_max=0.0015734616922472434,fallback_fee=0.03017484403939831,fast_hl=4835,slow_ratio=1.0215,trend_gate=0.026555403645960245 \
  --start rpf=0.3689276081221541,hot_gap=0.3346407,hot_k=2.2119451750506527,donation=0,fee=0.0047622 \
  --sigma0 0.15 --popsize 16 --generations 80 \
  --mask-rel 1.0 --fee-mode searched --lam 1 --ids 1-3000 --hosts $H --procs 16 --workers 112
