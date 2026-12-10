#!/usr/bin/env bash
# start the validation chain once the optimiser has finished (driver.log ends with "done:")
R=~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/f4c-drv97
until grep -qE "^done:|Traceback" $R/driver.log 2>/dev/null; do sleep 60; done
grep -q "^done:" $R/driver.log && bash $R/validate-chain.sh > $R/validate-chain.log 2>&1
