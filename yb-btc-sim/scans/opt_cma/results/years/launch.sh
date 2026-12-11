#!/usr/bin/env bash
# Per-year optimisation (user request 2026-12-10): for each calendar year the RPF driver is re-optimised on F4 continued
# from the real price on 1 January (2000 paths) and same-year Generator A on the extended source (1000 paths), the
# objective the mean of the two (median gm60 less the peg expense), the weekly-tail cap 0.97 x live on F4, fee searched;
# dims, bounds and fixed values as f4c-drv, started at f4-drv's best. Runs y2026, y2025, y2024 one after another; held
# out for validation: F4 seeds 4001-5000, Generator A seeds 2001-2500 and each year's real tape.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
R=scans/opt_cma/results
for Y in 2026 2025 2024; do
  mkdir -p $R/y$Y
  SCAN_WINDOW=y$Y SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade nice -n 10 .venv/bin/python scans/opt_cma/optimize.py \
    --run y$Y --objective gm60_adj --dims rpf,hot_gap,hot_k,donation,fee --bounds rpf=0.1:0.6 \
    --fixed step_cap=0.0012168535337767552,adj_step_max=0.0015734616922472434,fallback_fee=0.03017484403939831,fast_hl=4835,slow_ratio=1.0215,trend_gate=0.026555403645960245 \
    --start rpf=0.3689276081221541,hot_gap=0.3346407,hot_k=2.2119451750506527,donation=0,fee=0.0047622 \
    --sigma0 0.15 --popsize 16 --generations 60 --mask-rel 0.97 --fee-mode searched --lam 1 \
    --ids 1-2000 --source2 genay --ids2 1-1000 --hosts $H --procs 16 --workers 112 > $R/y$Y/driver.log 2>&1
  echo "$(date -u +%H:%M) y$Y: $(tail -n 1 $R/y$Y/driver.log)"
done
echo "all done"
