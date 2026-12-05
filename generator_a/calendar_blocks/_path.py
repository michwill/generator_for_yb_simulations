"""A joint path and its lossless, single-file NPZ representation."""
from dataclasses import dataclass
from pathlib import Path
import json

import numpy as np

from ._constants import ASSETS, HISTORY, SAMPLE
from ._eligibility import donor_allowed


def reconstruct(log_returns, starting_prices):
    """Keep exp(log(starting_prices)) at close[0] for bitwise reconstruction.

    Log/exp rounding can span several units in the last place (5 for both
    assets at 2026-01-05 in the frozen environment), not necessarily one ulp.
    starting_prices retains the exact real close; assigning it to close[0]
    would break bitwise equivalence and the lossless save/load reconstruction.
    """
    return np.exp(np.vstack([np.zeros(2), np.cumsum(log_returns, axis=0)]) + np.log(starting_prices))


@dataclass
class JointPath:
    """Columns BTC, ETH; timestamps are completed UTC seconds, prices USDT."""
    origin: int
    log_returns: np.ndarray
    close: np.ndarray
    high_offset: np.ndarray
    low_offset: np.ndarray
    starting_prices: np.ndarray
    lineage: dict

    @property
    def duration(self):
        return len(self.log_returns)

    @property
    def timestamps(self):
        return self.origin + np.arange(self.duration + 1, dtype=np.int64)

    @property
    def high(self):
        return self.close * np.exp(self.high_offset)

    @property
    def low(self):
        return self.close * np.exp(self.low_offset)

    def check(self):
        """Assert reconstruction, price order, coverage and complete donor eligibility."""
        assert self.log_returns.shape == (self.duration, 2)
        assert self.close.shape == self.high_offset.shape == self.low_offset.shape == (self.duration + 1, 2)
        assert self.starting_prices.shape == (2,)
        assert self.lineage['assets'] == list(ASSETS)
        assert self.lineage['origin'] == self.origin and self.lineage['duration'] == self.duration
        for a in (self.log_returns, self.close, self.high_offset, self.low_offset, self.starting_prices):
            assert a.dtype == np.float64 and np.isfinite(a).all()
        assert (self.close > 0).all() and (self.starting_prices > 0).all()
        assert (self.high_offset >= 0).all() and (self.low_offset <= 0).all()
        assert (self.high_offset[0] == 0).all() and (self.low_offset[0] == 0).all()
        np.testing.assert_array_equal(reconstruct(self.log_returns, self.starting_prices), self.close)
        meta = self.lineage
        first, stop = meta['source']['unavailable_boundary'] + 1, meta['source']['permitted_end']
        rule = meta['settings']['donor_rule']
        for support in meta['source_support']:
            assert first <= support['start'] <= support['end'] < stop
            if support['purpose'] not in ('initial state', 'declared real starting close'):
                assert donor_allowed(support['start'], support['end'], self.origin,
                                     self.duration, rule, first, stop)
        cursor = self.origin
        for row in meta['blocks']:
            assert row['generated_start'] == cursor < row['generated_end']
            cursor = row['generated_end']
            assert row['donor_start'] <= row['source_start'] < row['source_end'] <= row['donor_end']
            assert row['source_end'] - row['source_start'] == row['generated_end'] - row['generated_start']
            assert row['source_return_start'] == row['source_start'] + 1
            assert row['donor_state_support'] == dict(start=row['donor_start'] - HISTORY - SAMPLE,
                                                     end=row['donor_start'] - SAMPLE)
            assert donor_allowed(row['donor_state_support']['start'], row['donor_end'],
                                 self.origin, self.duration, rule, first, stop)
        assert cursor == self.origin + self.duration
        assert meta['latest_real_time_used'] == max(s['end'] for s in meta['source_support']) < stop
        return self

    def save(self, path):
        """Write one NPZ: float64 returns, starting prices, offsets and UTF-8 JSON."""
        self.check()
        target = Path(path)
        # A file handle keeps the caller's exact filename (NumPy otherwise adds .npz).
        with target.open('wb') as handle:
            np.savez_compressed(handle, log_returns=self.log_returns,
                starting_prices=self.starting_prices, high_offset=self.high_offset,
                low_offset=self.low_offset,
                lineage=np.frombuffer(json.dumps(self.lineage, allow_nan=False).encode('utf-8'), dtype=np.uint8))
        return target

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as archive:
            r, start = archive['log_returns'], archive['starting_prices']
            high, low = archive['high_offset'], archive['low_offset']
            meta = json.loads(archive['lineage'].tobytes().decode('utf-8'))
        assert meta['schema_version'] == 1
        return cls(meta['origin'], r, reconstruct(r, start), high, low, start, meta).check()
