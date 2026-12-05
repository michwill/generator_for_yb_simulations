"""The five pre-join market coordinates and their Gaussian matching law."""
import numpy as np

from ._constants import BANDWIDTH, DAY, HISTORY, SAMPLE
from ._eligibility import allowed


def state_from_closes(x):
    """30 days of RV12 ending at entry-12s; no close at entry enters state.

    Signed moves use prior-day endpoints and volatility measured in the day
    *before* that move. The 30-day common RV is expressed as a daily rate.
    """
    assert x.shape == (HISTORY // SAMPLE + 1, 2)
    r = np.diff(x, axis=0)
    common, relative = r.mean(axis=1), r[:, 1] - r[:, 0]
    n = DAY // SAMPLE
    c24, c30 = np.sum(common[-n:] ** 2), np.sum(common ** 2) / 30
    asset7 = np.sum(r[-7*n:] ** 2, axis=0)
    prior = np.array([np.sum(common[-2*n:-n] ** 2),
                      np.sum(relative[-2*n:-n] ** 2)])
    signed = np.array([common[-n:].sum(), relative[-n:].sum()]) / np.sqrt(prior)
    assert c24 > 0 and c30 > 0 and (asset7 > 0).all() and (prior > 0).all()
    return np.r_[np.log(c24), np.log(c24 / c30),
                 np.log(asset7[1] / asset7[0]), signed]



class SourceStates:
    """Cache pre-entry states only after checking their complete eligibility."""
    def __init__(self, source):
        self.source, self.cache = source, {}

    def closes(self, entry):
        return np.log(self.source.read(entry - HISTORY - SAMPLE, entry, step=SAMPLE))

    def get(self, entry, end, origin, duration, rule):
        assert allowed(entry, end, origin, duration, rule, self.source.first, self.source.permitted_end)
        if entry not in self.cache:
            self.cache[entry] = state_from_closes(self.closes(entry))
        return self.cache[entry]


def probabilities(states, current, scales):
    distance2 = np.mean(((states - current) / scales) ** 2, axis=1)
    logits = -distance2 / (2 * BANDWIDTH ** 2)
    p = np.exp(logits - logits.max())
    return p / p.sum()
