"""Calendar-aligned joint BTC/ETH block resampling with donor drift removed."""
from datetime import datetime as _datetime, timezone as _timezone
from numbers import Integral as _Integral

from ._assembly import fitted_assembly as _fitted_assembly
from . import _constants as _c
from ._eligibility import RULES as _RULES
from ._path import JointPath
from ._source import default_source as _default_source, utc as _utc

__all__ = ['generate', 'JointPath']


def generate(start, days, seed, donors='before-start', source=None):
    """Generate 28/112 days from Monday 00:00 UTC, or the full-record calendar.

    donors: before-start (forecast scenarios), outside-window (retrospective
    comparisons), full-history (in-sample scenarios). Source.permitted_end
    is exclusive; the default is 2026-11-01 UTC. See README.md for the separate
    real initialization of the full-record calendar.
    """
    origin = _utc(start)
    if donors not in _RULES:
        raise ValueError(f'donors must be one of {_RULES}')
    if isinstance(days, bool) or not isinstance(days, _Integral):
        raise ValueError('days must be an integer: 28 or 112 (1033 for the full-record calendar)')
    if isinstance(seed, bool) or not isinstance(seed, _Integral) or seed < 0:
        raise ValueError('seed must be a nonnegative integer')
    full_record = origin == _c.FULL_START and days == _c.FULL_DAYS and donors == 'full-history'
    local = _datetime.fromtimestamp(origin, _timezone.utc)
    if not full_record:
        if days not in (28, 112) and not (_c.EXTENDED and days % 7 == 0 and 28 <= days <= _c.EXTENDED_MAX_DAYS):
            raise ValueError('days must be 28 or 112 (extended source: whole weeks, 28 .. 371); '
                             'full-record is 2024-01-02, 1033, full-history')
        if local.weekday() != 0 or origin % _c.DAY:
            raise ValueError('start must be Monday 00:00 UTC on the one-second grid')
        if origin - _c.HISTORY - _c.SAMPLE <= _c.T0:
            raise ValueError('start needs 30 days and 12 seconds of real prior state')
    if not _c.T0 < origin < origin + days * _c.DAY < _c.HISTORY_END:
        raise ValueError('generated calendar must finish strictly before 2026-11-01 UTC')
    source = _default_source() if source is None else source
    if not hasattr(source, 'permitted_end') or not hasattr(source, 'first'):
        raise ValueError('source must declare first and exclusive permitted_end')
    if source.permitted_end > _c.HISTORY_END:
        raise ValueError('source permitted_end is later than the supported history end, 2026-11-01 UTC')
    if not full_record and not source.first <= origin - _c.HISTORY - _c.SAMPLE < origin < source.permitted_end:
        raise ValueError('initial state and starting close must precede source permitted_end')
    return _fitted_assembly(source, origin, int(days), donors).assemble(int(seed))
