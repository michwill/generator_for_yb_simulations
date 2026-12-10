"""Read bounded native Binance spot arrays before sampling or transformation."""
from datetime import datetime, timezone
from functools import lru_cache
from numbers import Integral
from pathlib import Path
from types import MappingProxyType
import json

import numpy as np

from ._constants import ASSETS, EXTENDED, EXTENDED_ROOT, HISTORY_END, T0

DEFAULT_ROOT = Path('/home/george/derived/reversals/btc_eth_paths/native')
if EXTENDED:
    DEFAULT_ROOT = EXTENDED_ROOT


def utc(value):
    """UTC seconds; naive ISO dates/datetimes mean UTC, fractional seconds fail."""
    if isinstance(value, Integral) and not isinstance(value, (bool, np.bool_)):
        return int(value)
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime):
        raise ValueError('time must be an ISO string, datetime or integer UTC seconds')
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    if value.utcoffset().total_seconds() != 0 or value.microsecond:
        raise ValueError('time must be UTC on the one-second grid')
    return int(value.timestamp())


class Source:
    """Native arrays with an exclusive, explicit permitted-history boundary.

    The calendar table must be extended before permitting later history.
    Arrays and metadata are read-only; index zero is never available.
    """
    def __init__(self, root=DEFAULT_ROOT, *, permitted_end=HISTORY_END):
        self.root = Path(root)
        self.first, self.permitted_end = T0 + 1, utc(permitted_end)
        if self.permitted_end <= self.first:
            raise ValueError('permitted_end must follow the first available close')
        if self.permitted_end > HISTORY_END:
            raise ValueError('permitted_end exceeds supported history; extend HISTORY_END and the US holiday/early-close calendar table first')
        arrays, files = {}, []
        for coin in ASSETS:
            meta = json.loads((self.root / coin / 'meta.json').read_text())
            assert meta['coin'] == coin and meta['t0'] == T0
            assert meta['clock'] == 'Native bar open plus one second; index0 is an unavailable boundary'
            assert EXTENDED or meta['missing_seconds'] == 0  # extended: outages carried, kept out of donors
            missing = meta['missing_seconds']
            for field in ('price', 'high', 'low'):
                filename = self.root / coin / f'{field}.npy'
                raw = np.load(filename, mmap_mode='r')  # Header only, then bound the view.
                assert raw.ndim == 1 and len(raw) >= self.permitted_end - T0
                arrays[coin, field] = raw[1:self.permitted_end - T0]
                stat = filename.stat()
                files.append(MappingProxyType(dict(path=str(filename), bytes=stat.st_size, mtime_ns=stat.st_mtime_ns)))
        self._arrays = arrays
        self._metadata = MappingProxyType(dict(venue='Binance', instrument=('BTCUSDT', 'ETHUSDT'),
            market='spot', quote='USDT', price_type='recorded transaction close',
            grid_seconds=1, clock='native bar open + 1 second = UTC completion timestamp',
            unavailable_boundary=T0, no_trade='last close carried', missing_seconds=missing,
            permitted_end=self.permitted_end, files=tuple(files)))

    @property
    def metadata(self):
        return self._metadata

    def read(self, start, stop, field='price', *, step=1):
        """Half-open completion range; check bounds before touching array values."""
        if not self.first <= start < stop <= self.permitted_end:
            raise ValueError('read must lie strictly before permitted_end and after index zero')
        if field not in ('price', 'high', 'low') or step < 1:
            raise ValueError('field must be price/high/low and step must be positive')
        a, b = start - self.first, stop - self.first
        values = np.column_stack([self._arrays[c, field][a:b:step] for c in ASSETS])
        assert np.isfinite(values).all() and (values > 0).all()
        return values


@lru_cache(maxsize=1)
def default_source():
    return Source()
