# Generator A and synthetic Pyth reports

`calendar_blocks` generates joint BTC/USDT and ETH/USDT paths from one-second Binance spot closes. `pyth` turns either asset column into a synthetic USD publication feed using the Pyth/Binance discrepancy measured on ETH. For BTC, both models transfer that ETH calibration to the BTC market path. The default, `daily`, is the proxy previously used with Generator A.

## Generate a path and its reports

Run these commands from the repository root using the installed analysis Python (NumPy, SciPy and pandas).

```sh
cd generator_a
py=/home/george/defi/envs/analysis/.venv/bin/python
out=~/derived/gen/pyth-example
mkdir -p "$out"
"$py" -m calendar_blocks --start 2026-01-05 --days 28 --seed 1 --out "$out/joint.npz"
"$py" -m pyth --path "$out/joint.npz" --asset btc --model daily --seed 7 --out "$out/btc-daily.npz"
"$py" -m pyth --path "$out/joint.npz" --asset btc --model hourly --seed 7 --out "$out/btc-hourly.npz"
```

Use `--asset eth` for ETH. The joint path contains both assets and their donor lineage. Each feed NPZ contains `ts` (UTC publication seconds) and `price` (USD per coin), ready for a simulator that accepts those fields. Keep the path file fixed and vary the report seed to draw different error histories on the same market moves. Keeper delivery times are supplied by the consuming simulation.

| Model | How it generates report prices | Publication clock |
|---|---|---|
| `daily` | Samples 30-day blocks of daily ETH basis, adds a fitted response to nearby returns on the target path, then adds residuals from whole ETH days matched to the target day's volatility. | Preserves missing seconds from the donor day. Follows the Generator A study's padding from 12 seconds before the start through 4 seconds after the endpoint. |
| `hourly` | Generates persistent hourly basis values with the fitted autocorrelation and empirical distribution. Adds a sampled hour of residuals and the fitted response to the target asset's actual one-second return. | Emits every second from start through endpoint. In Python, `pyth.hourly.reports(path, asset, seed, timestamps=...)` prices a chosen publication schedule on the same error realization. |

The daily proxy uses returns up to three seconds ahead to reproduce cross-venue timing on an already generated path. Both examples use the historical ETH error archive through September 2026, independently of Generator A's market donor rule. They are retrospective simulations. The daily Python entry point accepts `exclude=[(first, stop), ...]` for excluding UTC intervals from the fit and from both donor pools.

## Inputs and provenance

- **Generator A** uses the released `calendar_blocks` package from `~/defi/gen`, revision `a093c596e3c739edf6fd647f5d300ea6f435fd39`, including its frozen tests. It reads the prepared native BTC/ETH arrays under `~/derived/reversals/btc_eth_paths/native`. The release supports 28- and 112-day Monday starts and one full-record calendar. [Supported dates, Python API and tests](calendar_blocks/README.md)
- **Daily proxy** comes from `deployed_pools/inputs/pyth_proxy/proxy.py` and the generated-path wrapper `our_strategies_team_method/synthetic_feed.py` in the backtest-counterexamples project, revision `0682171ab45d5441c2472be80ce8b1912b06369b`. The local wrapper uses the generated asset for target returns and historical ETH for donor returns. It reads the archived Pyth ETH/USD publications in `~/datasets/curvefi_fx_optimization/e053e99/data/market/pyth/ethusd/` and the native ETH closes. [Historical validation](/home/george/yb/evidence/backtest-counterexamples/deployed_pools/inputs/pyth_proxy/README.md)
- **Hourly proxy** comes from the adaptive-amplification project's `fit_pyth_jitter.py`. The local version uses Generator A's observed one-second path in place of the GBM benchmark's Brownian bridge. By default it reads `model.json`, `valid_source_hours.npy` and `native_residual_bp.npy` from `~/derived/virtual_balances/gbm_static/oracle_jitter/`. To rebuild these from the ETH archive, run `"$py" -m pyth.hourly "$out/refit"` with a new output directory, then pass `--hourly-fit "$out/refit"` with `--model hourly`. [Original implementation](/home/george/yb/strategy/adaptive-amplification/fit_pyth_jitter.py) · [Calibration checks](/home/george/yb/strategy/adaptive-amplification/reports/gbm-static-controls.md:175)
