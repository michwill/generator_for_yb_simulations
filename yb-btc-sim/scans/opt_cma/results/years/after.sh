#!/usr/bin/env bash
# start the walk-forward check once the three yearly runs are done (launch.log ends with "all done")
R=~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/years
until grep -q "all done" $R/launch.log 2>/dev/null; do sleep 120; done
bash $R/validate-chain.sh > $R/validate-chain.log 2>&1
