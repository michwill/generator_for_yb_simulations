"""Remove donor-history mean drift without changing zero-return seconds."""
import numpy as np

from ._constants import BUFFER, FULL_END_LAG
from ._eligibility import donor_allowed, year_bounds


def donor_drift(source, origin, duration, rule):
    """Endpoint log differences; no return crosses an excluded interval."""
    if rule == 'before-start':
        intervals = [(source.first, min(origin, source.permitted_end) - 1)]
    elif rule == 'outside-window':
        intervals = [(source.first, min(origin - BUFFER, source.permitted_end) - 1),
                     (max(source.first, origin + duration + BUFFER), source.permitted_end - 1)]
    elif rule == 'same-year':
        y0, y1 = year_bounds(origin, duration)
        intervals = [(max(source.first, y0), min(y1, source.permitted_end) - FULL_END_LAG - 1)]
    else:
        intervals = [(source.first, source.permitted_end - FULL_END_LAG - 1)]
    support = [dict(start=s, end=e, purpose='donor history drift')
               for s, e in intervals if e > s]
    assert support
    net, seconds = np.zeros(2), 0
    for p in support:
        assert donor_allowed(p['start'], p['end'], origin, duration, rule, source.first, source.permitted_end)
        x = source.read(p['start'], p['start'] + 1)[0]
        y = source.read(p['end'], p['end'] + 1)[0]
        net += np.log(y) - np.log(x)
        seconds += p['end'] - p['start']
    return net / seconds, support


def neutralize_block(returns, mean):
    result = returns.copy()
    nonzero = returns != 0
    counts = nonzero.sum(0)
    assert (counts > 0).all()
    correction = len(returns) * np.asarray(mean) / counts
    result -= nonzero * correction
    np.testing.assert_allclose(result.sum(0, dtype=np.longdouble),
        returns.sum(0, dtype=np.longdouble) - len(returns) * np.asarray(mean, dtype=np.longdouble),
        atol=3e-13, rtol=2e-11)
    assert np.array_equal(result == 0, returns == 0)
    return result
