F4 results from the second version of btc_f4_oscillator_simulator/f4_oscillator_generator.py (sha256 2270ce34...25dd:
sigma0_hourly 0.00925, log-normal regime cascade x hourly Inverse-Gamma capped at variance x9, epoch-staircase base
volatility, post-ETF damping), superseded on 2026-12-01 by the third version (sha256 e8c0a47d...d9a4, docstring-only revision 803a1e70...7bf7: short/long-root
split of the volatility driver, smooth 2^(-t/T_H) base-volatility decay with sigma0_hourly 0.01240, narrower mania
pulse). The real-tape and control runs in ../ do not depend on the generator and were kept.
