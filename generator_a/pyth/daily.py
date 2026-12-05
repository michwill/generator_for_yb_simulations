"""Sample the Generator A study's daily_lagboot feed on one generated market path."""
from functools import lru_cache

import numpy as np

from . import proxy
from .inputs import market_series

DAY = proxy.DAY
BLOCK_DAYS = 30
BATCH_DAYS = 7


@lru_cache(maxsize=1)
def source_archive():
    return proxy.Archive()


def sample_basis(arc, pool, n, rng):
    eligible = np.flatnonzero((np.diff(arc.days, prepend=arc.days[0] - 1) == 1)
                              & np.isin(np.arange(len(arc.days)), pool))
    unit = np.zeros(len(arc.days), dtype=int)
    unit[eligible] = 1
    donors = np.flatnonzero(np.convolve(unit, np.ones(BLOCK_DAYS, int), mode="valid") == BLOCK_DAYS)
    if not len(donors):
        raise ValueError("no contiguous block for proxy basis")
    pick = rng.choice(donors, size=(n + BLOCK_DAYS - 1) // BLOCK_DAYS)
    rows = (pick[:, None] + np.arange(BLOCK_DAYS)).ravel()[:n]
    return arc.bD[rows], arc.days[rows].tolist()


def reports(path, asset, seed, exclude=()):
    """Return publication times and prices, with the original 12 s prefix and 5 s suffix.

    Exclusions are half-open UTC second ranges used for both the fit and donors.
    """
    arc = source_archive()
    pool = arc.eligible(exclude)
    beta = arc.beta(exclude)
    start, end = path.origin, path.origin + path.duration
    first, stop = start - 12, end + 5
    close = path.close[:, ('btc', 'eth').index(asset)]
    rng = np.random.default_rng([start, seed, 0 if asset == 'btc' else 1, 9231])
    days = np.arange(first // DAY, (stop + DAY - 1) // DAY)
    basis, _ = sample_basis(arc, pool, len(days), rng)
    anchors = days * DAY + DAY // 2, basis

    def target_price(t):
        pre = t < start
        price = np.empty(len(t))
        price[pre] = market_series(asset, t[pre])
        price[~pre] = close[np.minimum(t[~pre] - start, path.duration)]
        return price

    # The upstream generated-path run draws from a fixed archive pool, even
    # when the simulated calendar overlaps it. Its caller controls exclusions.
    times, prices = [], []
    boundaries = [first, *range(start, stop, DAY * BATCH_DAYS), stop]
    for left, right in zip(boundaries, boundaries[1:]):
        ts, p, _ = proxy.build('daily_lagboot', left, right, arc=arc, anchors=anchors,
                               seed=int(rng.integers(2**32)), market=target_price, pool=pool, beta=beta)
        times.append(ts)
        prices.append(p)
    return np.concatenate(times), np.concatenate(prices)
