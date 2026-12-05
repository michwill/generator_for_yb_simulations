"""The adaptive-amplification ETH fit and its correlated publication-price errors."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import nnls
from scipy.signal import lfilter
from scipy.special import ndtr, ndtri

from .inputs import archive, binance, market_series

DEFAULT_MODEL = Path('/home/george/derived/virtual_balances/gbm_static/oracle_jitter')
# Inclusive bounds used by fit_pyth_jitter.py for the ETH benchmark.
START, END = 1742774411, 1790812787
HOUR = 3600
LAGS = np.array([1, 2, 3, 6, 12, 24, 48, 72, 168, 336, 720, 1440])


def centers(n):
    return np.arange(n) * HOUR + (HOUR - 1) / 2


def fit(directory):
    """Rebuild the three inputs needed by reports() from the historical archive."""
    ts, price = archive()
    keep = (ts >= START) & (ts <= END)
    ts, price = ts[keep], price[keep]
    seconds = ts - START
    market = binance(ts)
    error = 1e4 * np.log(price / market)
    returns = 1e4 * np.log(market / binance(ts - 1))
    hours = seconds // HOUR
    counts = np.bincount(hours)
    if np.any(counts == 0):
        raise ValueError('Missing an entire hour of calibration data')
    means = np.bincount(hours, weights=error) / counts
    fast = error - np.interp(seconds, centers(len(means)), means)
    beta = np.cov(fast, returns, ddof=0)[0, 1] / np.var(returns)
    residual = np.full(END - START + 1, np.nan)
    residual[seconds] = fast - beta * returns

    ranks = np.empty(len(means), dtype=int)
    ranks[np.argsort(means)] = np.arange(len(means))
    latent = ndtri((ranks + .5) / len(means))
    acf = [np.corrcoef(latent[:-k], latent[k:])[0, 1] for k in LAGS]
    taus = np.geomspace(1, 24 * 365, 36)
    design = np.exp(-LAGS[:, None] / taus)
    weights, _ = nnls(np.vstack([design, np.full((1, len(taus)), 100.)]), np.r_[acf, 100.])
    weights /= weights.sum()
    chosen = weights > 1e-10
    model = dict(beta_market_return=float(beta), taus_hours=taus[chosen].tolist(),
                 variance_weights=weights[chosen].tolist(), hourly_basis_distribution=np.sort(means).tolist(),
                 seed_prefix=[20261108, 991], calibration_start=START, calibration_end=END)
    directory.mkdir(parents=True, exist_ok=False)
    np.save(directory / 'native_residual_bp.npy', residual)
    np.save(directory / 'valid_source_hours.npy', np.flatnonzero(counts == HOUR))
    (directory / 'model.json').write_text(json.dumps(model, allow_nan=False) + '\n')


def components(n, seed, model, valid):
    rng = np.random.default_rng(np.random.SeedSequence([*model['seed_prefix'], seed]))
    latent = np.zeros(n)
    for tau, weight in zip(model['taus_hours'], model['variance_weights']):
        phi = np.exp(-1 / tau)
        initial = rng.normal()
        z, _ = lfilter([np.sqrt(1 - phi * phi)], [1, -phi], rng.normal(size=n), zi=[phi * initial])
        latent += np.sqrt(weight) * z
    distribution = model['hourly_basis_distribution']
    quantiles = (np.arange(len(distribution)) + .5) / len(distribution)
    basis = np.interp(ndtr(latent), quantiles, distribution)
    return basis, rng.choice(valid, size=n)


def reports(path, asset, seed, directory=DEFAULT_MODEL, timestamps=None):
    """Price reports on the path's one-second grid, or at selected publication seconds."""
    model = json.loads((directory / 'model.json').read_text())
    valid = np.load(directory / 'valid_source_hours.npy')
    residual = np.load(directory / 'native_residual_bp.npy', mmap_mode='r')
    basis, hours = components(path.duration // HOUR + 1, seed, model, valid)
    ts = path.timestamps if timestamps is None else np.asarray(timestamps)
    if ts.ndim != 1 or ts.dtype.kind not in 'iu' or np.any(np.diff(ts.astype(np.int64)) <= 0):
        raise ValueError('Publication times must be increasing integer UTC seconds')
    if np.any(ts < path.origin) or np.any(ts > path.origin + path.duration):
        raise ValueError('Publication times outside the generated path')
    sec = ts.astype(np.int64) - path.origin
    close = path.close[:, ('btc', 'eth').index(asset)]
    prior = close[np.maximum(sec - 1, 0)]
    if len(sec) and sec[0] == 0:
        prior[0] = market_series(asset, path.origin - 1)
    returns = 1e4 * np.log(close[sec] / prior)
    slow = np.interp(sec, centers(len(basis)), basis)
    jitter = residual[hours[sec // HOUR] * HOUR + sec % HOUR]
    error = slow + jitter + model['beta_market_return'] * returns
    return ts, close[sec] * np.exp(error / 1e4)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Refit the historical ETH hourly Pyth error model')
    parser.add_argument('directory', type=Path, help='new output directory for model and residuals')
    fit(parser.parse_args().directory)
