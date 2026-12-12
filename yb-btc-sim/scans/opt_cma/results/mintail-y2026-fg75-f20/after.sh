#!/usr/bin/env bash
R=~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/mintail-y2026-fg75-f20
until grep -qE "^done:|Traceback" $R/driver.log 2>/dev/null; do sleep 60; done
grep -q "^done:" $R/driver.log && bash $R/validate-chain.sh > $R/validate-chain.log 2>&1
