#!/usr/bin/env bash
# start the validation chain once the optimiser has finished (driver.log ends with "done:")
until grep -qE "^done:|Traceback" ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/f4c-drv/driver.log; do sleep 60; done
grep -q "^done:" ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/f4c-drv/driver.log && bash ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/f4c-drv/validate-chain.sh > ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/f4c-drv/validate-chain.log 2>&1
