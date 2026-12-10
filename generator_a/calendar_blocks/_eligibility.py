"""Eligibility of inclusive real intervals, including unused donor tails."""
from bisect import bisect_right
from datetime import datetime, timezone
import json

from ._calendar import ny_week_end
from ._constants import ASSETS, BUFFER, DAY, EXTENDED, EXTENDED_ROOT, FULL_END_LAG, HISTORY, OUTAGE, SAMPLE

RULES = ('before-start', 'outside-window', 'full-history') + (('same-year',) if EXTENDED else ())


def year_bounds(origin, duration, widen=0):
    """The calendar year (UTC) holding the window's midpoint, widened by `widen` years each side: [1 Jan, 1 Jan)."""
    y = datetime.fromtimestamp(origin + duration // 2, timezone.utc).year
    return (int(datetime(y - widen, 1, 1, tzinfo=timezone.utc).timestamp()),
            int(datetime(y + 1 + widen, 1, 1, tzinfo=timezone.utc).timestamp()))


def dst_week(entry):
    """The New York week from entry holds a daylight-saving change (167 or 169 hours)."""
    return ny_week_end(entry) - entry != 7 * DAY


def _outages():
    """Gaps of OUTAGE seconds or more without a kline on either coin: starts, and the running maximum of their ends."""
    gaps = sorted((g['from'], g['to']) for coin in ASSETS
                  for g in json.loads((EXTENDED_ROOT / coin / 'gaps.json').read_text()) if g['seconds'] >= OUTAGE)
    ends, top = [], -1
    for _, b in gaps:
        top = max(top, b)
        ends.append(top)
    return [a for a, _ in gaps], ends


_OUT_FROM, _OUT_TO = _outages() if EXTENDED else ([], [])


def clear(start, end):
    """No outage overlaps the inclusive interval [start, end] (always true for the release source)."""
    i = bisect_right(_OUT_FROM, end)
    return i == 0 or _OUT_TO[i - 1] <= start


def donor_allowed(start, end, origin, duration, rule, first, stop):
    assert rule in RULES and duration > 0
    if not first <= start <= end < stop:
        return False
    if rule == 'before-start':
        return end < origin
    if rule == 'outside-window':
        return end < origin - BUFFER or start >= origin + duration + BUFFER
    if rule == 'same-year':
        # blocks lie inside the year; their 30-day state (matching only, never copied into a path) may begin before it
        y0, y1 = year_bounds(origin, duration)
        if y0 - HISTORY - SAMPLE <= start and end < min(y1, stop - FULL_END_LAG):
            return True
        # a week holding a daylight-saving change matches only weeks with the same change, one a year: these (their
        # state and block; start is the block's entry less the state's 30 days) may come from the neighbouring years
        w0, w1 = year_bounds(origin, duration, widen=1)
        return dst_week(start + HISTORY + SAMPLE) and w0 - HISTORY - SAMPLE <= start and end < min(w1, stop - FULL_END_LAG)
    return end < stop - FULL_END_LAG


def allowed(start, end, origin, duration, rule, first, stop):
    # outages (extended source): the block and the two days before it, which the state's last-day and prior-day terms
    # read; a few carried hours inside the 30-day terms barely move them
    return (donor_allowed(start - HISTORY - SAMPLE, end, origin, duration, rule, first, stop)
            and clear(start - 2 * DAY - SAMPLE, end))
