# Generator for YieldBasis simulations

Synthetic BTC price paths for YieldBasis pool simulations, and the tests of whether they are realistic enough to
choose pool parameters on.

- `btc_f4_oscillator_simulator/`: the F4 step-equilibrium oscillator, an hourly BTC path generator
  (`f4_oscillator_generator.py`), with its own report (`REPORT.md`, `REPORT.pdf`) and figures.
- [Generator A and synthetic Pyth feeds](generator_a/README.md) produces joint one-second BTC/ETH
  paths and report feeds with the correlated Pyth errors used in the YieldBasis studies.
- `yb-btc-sim/`: the BTC YieldBasis pools (cbBTC, WBTC, tBTC) under their live policies in the curve-fx-sim
  harness, run on the real history and on F4 paths turned into one-second feeds and 12 s block tapes. Findings and
  the full reproduction steps are in `yb-btc-sim/REPORT.md`.

## Setup

```sh
cd yb-btc-sim
uv sync
cp local_config.example.py local_config.py   # only if your checkouts are elsewhere; see config.py
uv run python config.py                       # checks the external checkouts and links ./curve-fx-sim
```

External checkouts (paths in `yb-btc-sim/config.py`):

- **curve-fx-sim**, the simulator workspace set up by `yb-research-scripts/yb-llamalend/setup.sh`, with the
  `report-lean` evaluator built and the finalist inputs pulled from its Git LFS.
- **yb-correlations**, for Binance BTCUSDT hourly data and the `calib` baseline generator.

Bulk data (about 6 GB of Binance klines and built inputs) is not tracked; `yb-btc-sim/REPORT.md` ("Reproduce")
lists the scripts that fetch and rebuild it. Binary results (`*.npz`, `*.png`, `*.pdf`) are in Git LFS.
