#!/usr/bin/env bash
# Build the report_lean evaluator with the research extensions, without touching the curve-fx-sim checkout:
#   patches/harness-yb-pressure.patch  the YB price-pressure and TRD metrics
#   patches/twocrypto-reserve.patch    the pool's research reserve (seeded headroom, dynamic RPF, gap and regime gates)
#   patches/harness-yb-reserve.patch   its pool fields (pool.reserve, dynamic_rpf, reserve_gap, regime_*) and metrics
#   patches/harness-yb-trd7d.patch     yb_trd_max_7d: the worst 7-day mean TRD
#   patches/harness-yb-hot-donation.patch  pool.hot_donation_apy: the donation rate (in YieldBasis mode the LT's
#                                      debt interest) while the RPF driver's regime is hot (unset: one rate, as before)
#   patches/harness-trace-rpf.patch    trace only: the RPF in force and the driver's regime in the detailed trace
#   patches/twocrypto-trd-detach.patch, harness-yb-trd-detach.patch  pool.trd_detach: the RPF driver sets RPF 0
#                                      while TRD >= trd_detach with the scale above the oracle, unless hot (0: off)
#   patches/twocrypto-hold.patch, harness-yb-hold.patch  pool.hold_gap / hold_up: the driver holds re-pegs (as with
#                                      adjustment_step_min = max) until the scale is hold_gap above the oracle, hot,
#                                      or the oracle hold_up above the scale (0: off)
#   patches/twocrypto-hold-shape.patch, harness-yb-hold-shape.patch  pool.hold_shape: a speed curve (linear, quadratic,
#                                      hyperbolic, tanh) up to hold_up instead of the binary hold (0: off)
#   patches/twocrypto-hold-ramp.patch, harness-yb-hold-ramp.patch  pool.hold_ramp: that shape as a ramp after hold_up
#                                      (over hold_ramp), the hold kept below it (0: off)
#   patches/twocrypto-hold-ramp2.patch, harness-yb-hold-ramp2.patch  hold_shape 5: linear ramps after both thresholds,
#                                      up over hold_ramp and down over pool.hold_ramp_down (widths 0: the binary hold)
#   patches/twocrypto-hold-enable.patch, harness-yb-hold-enable.patch  pool.hold_enable: the hold on even at hold_gap 0
#                                      (on if hold_enable > 0 or hold_gap > 0; unset: as before)
#   patches/harness-yb-state-carry.patch  the yearly walk-forward: pool.state_dump_ts / state_dump_path write the full
#                                      checkpoint (pool, compiled policy, LevAMM) at given times; pool.yb_state with
#                                      historical_state starts a run from it (fee and donation rate the run's own)
#   patches/twocrypto-a-ramp.patch, harness-yb-a-ramp.patch  A ramps as twocrypto-ng's ramp_A_gamma (A alone): a
#                                      restored run with pool.ramp_from_A starts at it and ramps to the run's A over
#                                      pool.A_ramp_s; the checkpoint records A
#   patches/harness-yb-trd-tail.patch  yb_trd_tail90_avg: the mean TRD over the run's last 90 days (does it end detached?)
#   patches/harness-yb-trd-tail-min.patch  yb_trd_tail90_min: the lowest daily-mean TRD over those 90 days (did it
#                                      re-attach on some day of the last quarter?)
#   patches/harness-yb-gap-tail.patch  yb_gap_tail90_avg / yb_lag_tail90_avg / yb_lag_tail90_min: the mean
#                                      |log(price_scale / price)|, the mean max(0, log(price / price_scale)) and that
#                                      lag's lowest daily mean over the last 90 days (did the scale ever catch up?)
#   patches/twocrypto-rpf-harvest.patch, harness-yb-rpf-harvest.patch  pool.harvest_gap / restore_gap /
#                                      harvest_period_s: the on-chain RPF controller (RPF 100% from a reserve gap
#                                      vp / lp_xcp_profit - 1 >= harvest_gap until <= restore_gap), pool_harvest_share
#                                      (off at harvest_gap 0, as before)
#   patches/twocrypto-a-ramp-d.patch  the stored D re-solved at the current A whenever an A ramp moves A, so every
#     quote (get_dy, the arbitrageur's get_p and newton_y, lp_price_at) sees the invariant on-chain views re-solve
#     while A ramps; before it the quotes read D at the old A, no arbitrage traded during or after a ramp
#   patches/harness-yb-debt-ratio.patch  yb_debt_ratio_max: the highest LevAMM debt / collateral value at the LP oracle
#   patches/harness-yb-gap-tail-min.patch  yb_gap_tail90_min: the lowest daily mean of |log(price_scale / price)| over
#                                      the run's last 90 days (user 2026-12-26: T90 in price terms, the same on either side)
#   patches/harness-yb-detach-day.patch  yb_detach_day / yb_detached_share: the walk-forward's re-decision trigger counted
#                                      on the run - days to the first 3 day boundaries in a row with the scale 5%+ off the
#                                      price (from day 7), and the share of day boundaries off (user 2026-12-27: "stay
#                                      attached for at least X")
#   patches/harness-yb-stop-growth.patch  yb_stop_day / yb_stop_growth / yb_stop_kind: the settings' own life on the
#                                      path - to the walk-forward's next re-decision (pool.stop_mode 1: the scale 5%+ off
#                                      3 days in a row; 2: catch-up on side pool.stop_side, back within 2% or 5%+ off the
#                                      other way 3 days in a row; from day 7) plus pool.stop_delay_days, at most
#                                      pool.stop_max_days - and the fundamental growth over it (user 2026-12-30: "APR in the
#                                      metric over time till the next re-decision"); metrics only, off at stop_mode 0
#   patches/harness-yb-pain.patch  max pain (with stop_mode 1 and pool.pain_donation_apy >= 0): the walk-forward's chain
#                                      on each path with fixed policies - after each detachment (trigger + delay) the
#                                      catch-up at pain_donation_apy, RPF and storm RPF pain_rpf, hold_up pain_hold_up (A
#                                      kept) until back within 2% (+ delay), then the settings again (user 2026-12-30:
#                                      "every detachment scored as if it was paying max rate + min rpf"); yb_pain_episodes
#                                      / yb_pain_days; off by default
#   patches/harness-yb-tail-days.patch  pool.tail_days: the tail metrics (yb_*_tail90_*: T90, G90) over the run's last
#                                      tail_days instead of 90 (user 2026-12-31: on 91-day windows, 30 checks "attached
#                                      at least once 3 months after the decision"); 90 unless set
#                                      (hourly and at each fire); at 2x the quadratic's zero-value point is 9/16, where
#                                      x0 switches root and a detached pool's LevAMM can be drained (user, 2026-12-20)
# and three evaluators: report_lean (the live policy), rate_lean (policies/rate_lean.hpp, a research policy whose
# price_scale target is the price itself at a capped speed) and lag_lean (policies/lag_lean.hpp, report_lean with a base
# fee that rises while price_scale lags the report) and vol_lean (policies/vol_lean.hpp, report_lean with a base fee that
# follows volatility).
# The checkout's twocrypto-cpp install (build it first: scripts/cluster_build.sh on the blades) and its policy headers
# are copied to build/twocrypto-install and patched; the harness sources to build/curve-fx-arb-harness, patched and
# built there against that copy.
#   scripts/build_pressure_evaluator.sh [CURVE_FX_SIM]   (default: ./curve-fx-sim)
# Optional environment: BUILD_ROOT (default ./build: another tree leaves the evaluators in use alone), POLICIES (default
# all four), BUILD_SUFFIX (appended to each evaluator's directory, so its wrapper, named after that directory, does not
# replace a running scan's).
#   -> build/curve-fx-arb-harness/build/report-lean/arb_evaluator_f64, build/curve-fx-arb-harness/build/rate-lean/...,
#      build/curve-fx-arb-harness/build/lag-lean/...
# With the reserve off (the default) the patches only add metrics (yb_pressure_*, yb_trd_*, pool_reserve_*); every
# other metric is bit-identical to the unpatched evaluator.
# On NixOS (the blades) the build runs under nix-shell with the dependencies of scripts/cluster_build.sh.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cfs=$(realpath "${1:-$here/curve-fx-sim}")
BUILD_ROOT=${BUILD_ROOT:-$here/build}
POLICIES=${POLICIES:-report_lean rate_lean lag_lean vol_lean}
BUILD_SUFFIX=${BUILD_SUFFIX:-}
src=$BUILD_ROOT/curve-fx-arb-harness
tc=$cfs/twocrypto-cpp
[ -d "$tc/_install" ] || { echo "no twocrypto-cpp install at $tc/_install: build twocrypto-cpp first" >&2; exit 1; }
tci=$BUILD_ROOT/twocrypto-install
rm -rf "$src" "$tci"
mkdir -p "$src" "$tci"
rsync -a "$tc/_install/" "$tci/"
rsync -a "$tc/include/pools/twocrypto_fx/policies/" "$tci/include/pools/twocrypto_fx/policies/"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-reserve.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-trd-detach.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-hold.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-hold-shape.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-hold-ramp.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-hold-ramp2.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-hold-enable.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-a-ramp.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-rpf-harvest.patch"
patch -d "$tci" -p1 -s < "$here/patches/twocrypto-a-ramp-d.patch"
cp "$here/policies/"*.hpp "$tci/include/pools/twocrypto_fx/policies/"
rsync -a --exclude build --exclude .git "$cfs/curve-fx-arb-harness/" "$src/"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-pressure.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-reserve.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-trd7d.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-hot-donation.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-trace-rpf.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-trd-detach.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-hold.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-hold-shape.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-hold-ramp.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-hold-ramp2.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-hold-enable.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-state-carry.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-a-ramp.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-trd-tail.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-trd-tail-min.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-gap-tail.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-debt-ratio.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-rpf-harvest.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-gap-tail-min.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-detach-day.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-stop-growth.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-pain.patch"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-tail-days.patch"
build=""
for pol in $POLICIES; do
  dir=$src/build/${pol/_/-}$BUILD_SUFFIX
  build="$build${build:+ && }cmake -S $src -B $dir -DCMAKE_BUILD_TYPE=Release -DCURVE_FX_NATIVE_TUNING=OFF \
    -DCURVE_FX_ENABLE_IPO=OFF -DCMAKE_PREFIX_PATH=$tci -DPOLICY_ID=$pol \
    -DPOLICY_HEADER_PATH=$tci/include/pools/twocrypto_fx/policies/$pol.hpp > $src/build-config-$pol.log \
    && cmake --build $dir --target arb_evaluator_f64 --parallel 16"
done
if [ -e /etc/NIXOS ]; then
  nix-shell -p cmake gnumake boost minizip zlib pkg-config --run "set -euo pipefail; $build"
else
  bash -c "set -euo pipefail; $build"
fi
echo "evaluators:"; for pol in $POLICIES; do echo "  $src/build/${pol/_/-}$BUILD_SUFFIX/arb_evaluator_f64"; done
