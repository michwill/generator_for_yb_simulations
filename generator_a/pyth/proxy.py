"""Proxy Pyth ETH/USD report feeds built from Binance ETHUSDT seconds.

All constructions price a report observed at second T as

    proxy(T) = binance(T) * exp((b(T) + x(T)) / 1e4)

with binance(T) the last ETHUSDT trade strictly before T (the archive's best-matching lag,
results/leadlag.csv), b(T) a basis in bp and x(T) a residual in bp.

  const_prior   b = median archive basis over the 30 days before the window; x = 0; every second.
  const_anchor  b = median of the window's daily anchor medians; x = 0; every second.
  daily_anchor  b = daily anchor medians, linear in time between day midpoints; x = 0; every second.
  daily_boot    daily_anchor + x = whole UTC days of (d - daily median) resampled from archive days
                outside the window; each source day's missing seconds are kept (construction b).
  daily_lagboot daily_anchor + x = sum_k beta_k r(T - k) on the actual Binance path (Pyth's partial
                lag in fast markets, beta fitted on archive days outside the window) + whole-day
                blocks of the remaining residual from the 20 archive days outside the window
                closest in Binance realised volatility, missing seconds kept (construction c).
  zero          b = 0, x = 0 (the strategy_v2 `team_oracle` proxy, for reference only).

Anchors are (time, basis bp) observations of the real feed: inside the archive a random sample of
seconds (validation), after it the Pyth prints verified on chain (results/onchain-truth.csv).
"""
import numpy as np
import pandas as pd

from .inputs import archive, binance

DAY = 86400
LAGS = list(range(-3, 11))  # r(T - k), k < 0 is Binance after T
VOL_NEIGHBOURS = 20


class Archive:
    """The archive split into whole UTC days of residuals around each day's median basis."""

    def __init__(self):
        ts, P = archive()
        self.ts, self.P = ts, P
        self.B = binance(ts)
        self.d = 1e4 * np.log(P / self.B)
        day = ts // DAY
        self.days = np.unique(day)  # the archive starts and ends on UTC-day boundaries
        bounds = np.searchsorted(day, np.r_[self.days, self.days[-1] + 1])
        self.lo, self.hi = bounds[:-1], bounds[1:]
        self.bD = np.array([np.median(self.d[a:b]) for a, b in zip(self.lo, self.hi)])
        r1 = 1e4 * np.log(self.B / binance(ts - 1))
        self.rv = np.array([np.sqrt(np.sum(r1[a:b] ** 2)) for a, b in zip(self.lo, self.hi)])
        self._beta = {}

    def day_index(self, t0, t1):
        """Archive days fully inside [t0, t1)."""
        return np.flatnonzero((self.days * DAY >= t0) & ((self.days + 1) * DAY <= t1))

    def eligible(self, exclude):
        keep = np.ones(len(self.days), bool)
        for a, b in exclude:
            keep &= ~((self.days * DAY < b) & ((self.days + 1) * DAY > a))
        return np.flatnonzero(keep)

    def beta(self, exclude):
        """Distributed-lag coefficients of (d - daily median) on Binance 1 s returns, on archive
        seconds outside `exclude` (every 7th second)."""
        key = tuple(map(tuple, exclude))
        if key not in self._beta:
            keep = np.zeros(len(self.ts), bool)
            for i in self.eligible(exclude):
                keep[self.lo[i]:self.hi[i]] = True
            sub = np.flatnonzero(keep)[::7]
            sub = sub[(sub > 20) & (sub < len(self.ts) - 20)]
            t = self.ts[sub]
            X = lag_regressors(t)
            y = self.d[sub] - np.repeat(self.bD, self.hi - self.lo)[sub]
            self._beta[key] = np.linalg.lstsq(X, y, rcond=None)[0]
        return self._beta[key]

    def anchors(self, t0, t1, per_day, rng):
        """`per_day` random archive seconds per UTC day of [t0, t1): (time, basis bp)."""
        out_t, out_d = [], []
        for day in range(t0 // DAY, -(-t1 // DAY)):
            a, b = np.searchsorted(self.ts, [max(day * DAY, t0), min((day + 1) * DAY, t1)])
            if b - a == 0:
                continue
            k = rng.choice(np.arange(a, b), size=min(per_day, b - a), replace=False)
            out_t.append(self.ts[k])
            out_d.append(self.d[k])
        return np.concatenate(out_t), np.concatenate(out_d)

    def prior_basis(self, t0, days=30):
        a, b = np.searchsorted(self.ts, [t0 - days * DAY, t0])
        return float(np.median(self.d[a:b]))


def lag_regressors(t, market=binance):
    B = {k: market(t - k) for k in range(LAGS[0] - 1, LAGS[-1] + 2)}
    return np.column_stack([1e4 * np.log(B[k] / B[k + 1]) for k in LAGS])


def daily_basis(anchor_t, anchor_d, t):
    """Daily medians of the anchors, linear in time between UTC-day midpoints, flat outside."""
    s = pd.Series(anchor_d).groupby(anchor_t // DAY).median()
    mid = s.index.to_numpy() * DAY + DAY / 2
    return np.interp(t, mid, s.to_numpy()), s


def build(kind, t0, t1, arc=None, anchors=None, exclude=(), seed=0, prior_days=30,
          market=binance, pool=None, beta=None):
    """Proxy reports for seconds [t0, t1). Returns ts (int64), price, info."""
    t = np.arange(t0, t1, dtype=np.int64)
    B = market(t)
    info = dict(kind=kind, t0=int(t0), t1=int(t1), seed=seed)
    if kind == 'zero':
        return t, B.copy(), info
    if kind == 'const_prior':
        b = arc.prior_basis(t0, prior_days)
        info['basis_bp'] = b
        return t, B * np.exp(b / 1e4), info
    at, ad = anchors
    if kind == 'const_anchor':
        b = float(np.median(pd.Series(ad).groupby(at // DAY).median()))
        info['basis_bp'] = b
        return t, B * np.exp(b / 1e4), info
    b, daily = daily_basis(at, ad, t)
    info.update(anchor_days=int(len(daily)), anchors=int(len(at)), basis_mean_bp=float(b.mean()))
    if kind == 'daily_anchor':
        return t, B * np.exp(b / 1e4), info
    assert kind in ('daily_boot', 'daily_lagboot')
    rng = np.random.default_rng(seed)
    if pool is None:
        pool = arc.eligible([(t0, t1)] + list(exclude))
    keep = np.zeros(len(t), bool)
    x = np.zeros(len(t))
    lag = None
    if kind == 'daily_lagboot':
        if beta is None:
            beta = arc.beta([(t0, t1)] + list(exclude))
        info['beta'] = [float(v) for v in beta]
        lag = lag_regressors(t, market) @ beta
        r1 = 1e4 * np.log(B / market(t - 1))
    sources = []
    for day in range(t0 // DAY, -(-t1 // DAY)):
        a, b2 = max(day * DAY, t0) - t0, min((day + 1) * DAY, t1) - t0
        if kind == 'daily_boot':
            src = rng.choice(pool)
        else:
            rv = np.sqrt(np.sum(r1[a:b2] ** 2) * DAY / max(b2 - a, 1))
            near = pool[np.argsort(np.abs(np.log(arc.rv[pool]) - np.log(rv)))[:VOL_NEIGHBOURS]]
            src = rng.choice(near)
        sources.append(int(arc.days[src]))
        lo, hi = arc.lo[src], arc.hi[src]
        off = arc.ts[lo:hi] - arc.days[src] * DAY + day * DAY - t0  # target index of each source second
        resid = arc.d[lo:hi] - arc.bD[src]
        if kind == 'daily_lagboot':
            resid = resid - lag_regressors(arc.ts[lo:hi]) @ beta
        ok = (off >= a) & (off < b2)
        keep[off[ok]] = True
        x[off[ok]] = resid[ok]
    if lag is not None:
        x = x + lag
    info['source_days'] = sources
    info['missing_s'] = int((~keep).sum())
    return t[keep], (B * np.exp((b + x) / 1e4))[keep], info
