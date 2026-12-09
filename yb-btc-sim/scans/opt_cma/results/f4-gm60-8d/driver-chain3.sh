#!/usr/bin/env bash
# CMA-ES over the RPF driver: calm RPF, storm RPF (as the gap above calm) and the hot multiplier k; the trend lean off and
# every other parameter at the f4-gm60-8d best point; objective and mask as f4-gm60-8d. Starts after driver-chain2.sh.
cd ~/generator_for_yb_simulations/yb-btc-sim
while pgrep -u michwill -f "[d]river-chain2.sh" > /dev/null; do sleep 20; done
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
mkdir -p scans/opt_cma/results/f4-drv
echo "$(date -u +%H:%M) start"
.venv/bin/python scans/opt_cma/optimize.py --run f4-drv --objective gm60_adj --dims rpf,hot_gap,hot_k --bounds rpf=0.1:0.6 --fixed step_cap=0.0012168535337767552,adj_step_max=0.0015734616922472434,fallback_fee=0.03017484403939831,donation=8.998300955360662e-06,fast_hl=4835,slow_ratio=1.0215,trend_gate=0.026555403645960245 --start rpf=0.30,hot_gap=0.6,hot_k=1.75 --sigma0 0.2 --popsize 12 --generations 50 --ids 1-1500 --hosts $H --procs 12 \
    --workers 120 > scans/opt_cma/results/f4-drv/driver.log 2>&1 < /dev/null
echo "$(date -u +%H:%M) done"
