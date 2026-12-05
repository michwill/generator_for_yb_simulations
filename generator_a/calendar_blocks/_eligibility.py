"""Eligibility of inclusive real intervals, including unused donor tails."""
from ._constants import BUFFER, FULL_END_LAG, HISTORY, SAMPLE

RULES = ('before-start', 'outside-window', 'full-history')


def donor_allowed(start, end, origin, duration, rule, first, stop):
    assert rule in RULES and duration > 0
    if not first <= start <= end < stop:
        return False
    if rule == 'before-start':
        return end < origin
    if rule == 'outside-window':
        return end < origin - BUFFER or start >= origin + duration + BUFFER
    return end < stop - FULL_END_LAG


def allowed(start, end, origin, duration, rule, first, stop):
    return donor_allowed(start - HISTORY - SAMPLE, end,
                         origin, duration, rule, first, stop)
