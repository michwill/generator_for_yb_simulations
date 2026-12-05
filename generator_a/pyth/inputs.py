"""Source data on the completed-second Binance clock and the Pyth publication clock."""
from functools import lru_cache
from pathlib import Path

import numpy as np

NATIVE = Path('/home/george/derived/reversals/btc_eth_paths/native')
ARCHIVE = Path('/home/george/datasets/curvefi_fx_optimization/e053e99/data/market/pyth/ethusd/reports-20250324-20261001.npz')
NATIVE_T0 = 1704067200


def archive():
    with np.load(ARCHIVE) as data:
        return data['ts'], data['price']


@lru_cache(maxsize=2)
def native(asset):
    if asset not in ('btc', 'eth'):
        raise ValueError('Expected btc or eth')
    return np.load(NATIVE / asset / 'price.npy', mmap_mode='r')


def market_series(asset, time):
    time = np.asarray(time, dtype=np.int64)
    series = native(asset)
    index = time - NATIVE_T0
    if np.any(index < 1) or np.any(index >= len(series)):
        raise ValueError(f'Outside {asset} completed-second market history')
    return series[index]


def binance(time):
    return market_series('eth', time)
