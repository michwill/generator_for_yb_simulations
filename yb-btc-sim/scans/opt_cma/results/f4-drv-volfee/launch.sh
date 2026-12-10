#!/usr/bin/env bash
# f4-drv-volfee: the RPF driver plus a volatility-gated base fee (vol_lean), the fee searched, the tail cap a penalty at
# 1.0 x live (user request, 2026-12-09: low volatility = low fee; the 0.8x cap of f4-drv-soft cost return everywhere and
# deepened the real late-2026 ending). Dims: calm RPF, storm gap, hot k, donation, base fee (at 50%/yr volatility, 15 ..
# 150 bp), vol elasticity (-2 .. 2: > 0 lower in calm, higher in storms) and its half-life (1 h .. 7 d); the reference a
# fixed 50%/yr, the clamp 15 .. 150 bp (vol_min_fee 15 bp: the arbitrageur's sizing floor when e != 0). Trend lean off
# and the rest at f4-drv's fixed values. Objective: median gm60 less the peg expense, less lam = 1 x the excess of the
# worst-10% weekly TRD mean over live's. Starts at f4-drv's best (0.369/0.704 at 2.21x, 47.6 bp) with e = 0.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
.venv/bin/python scans/opt_cma/optimize.py --run f4-drv-volfee --objective gm60_adj \
  --dims rpf,hot_gap,hot_k,donation,fee,vol_e,vol_hl --bounds rpf=0.1:0.6,fee=0.0015:0.015 \
  --fixed step_cap=0.0012168535337767552,adj_step_max=0.0015734616922472434,fallback_fee=0.03017484403939831,fast_hl=4835,slow_ratio=1.0215,trend_gate=0.026555403645960245,vol_min_fee=0.0015 \
  --start rpf=0.3689276081221541,hot_gap=0.3346407,hot_k=2.2119451750506527,donation=0,fee=0.0047622,vol_e=0,vol_hl=86400 \
  --sigma0 0.15 --popsize 16 --generations 80 \
  --mask-rel 1.0 --fee-mode searched --lam 1 --ids 1-3000 --hosts $H --procs 16 --workers 112
