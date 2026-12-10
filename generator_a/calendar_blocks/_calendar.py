"""US cash-session labels and New York wall-clock block signatures."""
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

from ._constants import EXTENDED, HISTORY_END, WEEK_DAYS

NY, UTC = ZoneInfo('America/New_York'), timezone.utc
CLOSED = {date.fromisoformat(s) for s in '''2024-01-01 2024-01-15 2024-02-19 2024-03-29 2024-05-27 2024-06-19
2024-07-04 2024-09-02 2024-11-28 2024-12-25 2025-01-01 2025-01-09 2025-01-20 2025-02-17 2025-04-18 2025-05-26
2025-06-19 2025-07-04 2025-09-01 2025-11-27 2025-12-25 2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25
2026-06-19 2026-07-03 2026-09-07'''.split()}
EARLY = {date.fromisoformat(s) for s in '2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28 2025-12-24'.split()}
if EXTENDED:  # NYSE closures and early closes beyond the release's table (2018-12-05: national day of mourning)
    CLOSED |= {date.fromisoformat(s) for s in '''2017-01-02 2017-01-16 2017-02-20 2017-04-14 2017-05-29 2017-07-04
2017-09-04 2017-11-23 2017-12-25 2018-01-01 2018-01-15 2018-02-19 2018-03-30 2018-05-28 2018-07-04 2018-09-03
2018-11-22 2018-12-05 2018-12-25 2019-01-01 2019-01-21 2019-02-18 2019-04-19 2019-05-27 2019-07-04 2019-09-02
2019-11-28 2019-12-25 2020-01-01 2020-01-20 2020-02-17 2020-04-10 2020-05-25 2020-07-03 2020-09-07 2020-11-26
2020-12-25 2021-01-01 2021-01-18 2021-02-15 2021-04-02 2021-05-31 2021-07-05 2021-09-06 2021-11-25 2021-12-24
2022-01-17 2022-02-21 2022-04-15 2022-05-30 2022-06-20 2022-07-04 2022-09-05 2022-11-24 2022-12-26 2023-01-02
2023-01-16 2023-02-20 2023-04-07 2023-05-29 2023-06-19 2023-07-04 2023-09-04 2023-11-23 2023-12-25
2026-11-26'''.split()}
    EARLY |= {date.fromisoformat(s) for s in '''2017-07-03 2017-11-24 2018-07-03 2018-11-23 2018-12-24 2019-07-03
2019-11-29 2019-12-24 2020-11-27 2020-12-24 2021-11-26 2022-11-25 2023-07-03 2023-11-24 2026-11-27'''.split()}



def session(d):
    # Pre-record dates label the approach to New Year's Day; no prices are read.
    assert d < datetime.fromtimestamp(HISTORY_END, UTC).date()
    return 'weekend' if d.weekday() >= 5 else 'closed' if d in CLOSED else 'early' if d in EARLY else 'regular'


def ny_time(timestamp):
    return datetime.fromtimestamp(int(timestamp), UTC).astimezone(NY)


def ny_week_end(timestamp):
    """Same New York weekday and wall time seven calendar days later."""
    return int((ny_time(timestamp) + timedelta(days=WEEK_DAYS)).timestamp())


@lru_cache(maxsize=None)
def ny_signature(start, end, weekdays=True, ordinary=False):
    """Hourly wall time, fold, session and optional weekday, without UTC offset.

    Inputs are hour boundaries. Iterating UTC preserves the skipped/repeated
    hour at DST; comparing the tuples also compares true elapsed lengths.
    ordinary replaces exceptional labels by the normal weekday label and is
    used only to describe the normal backbone's *target*, never its donors.
    """
    assert start % 3600 == end % 3600 == 0 and start < end
    result = []
    for t in range(start, end, 3600):
        local = ny_time(t)
        label = ('weekend' if local.weekday() >= 5 else 'regular') if ordinary else session(local.date())
        cell = (local.hour, local.fold, label)
        result.append((local.weekday(),) + cell if weekdays else cell)
    return tuple(result)


@lru_cache(maxsize=1)
def exceptional_episodes():
    """(start, end, exceptional dates), merging touching 16:00 NY episodes."""
    episodes = []
    for d in sorted(CLOSED | EARLY):
        left, right = d - timedelta(days=1), d + timedelta(days=1)
        while session(left) != 'regular':
            left -= timedelta(days=1)
        while session(right) != 'regular':
            right += timedelta(days=1)
        start = int(datetime.combine(left, datetime.min.time(), NY).replace(hour=16).timestamp())
        end = int(datetime.combine(right, datetime.min.time(), NY).replace(hour=16).timestamp())
        if episodes and start <= episodes[-1][1]:
            a, b, dates = episodes[-1]
            episodes[-1] = (a, max(b, end), dates + (d.isoformat(),))
        else:
            episodes.append((start, end, (d.isoformat(),)))
    return tuple(episodes)


def session_boundaries(start, end):
    """Episode endpoints and intervening local midnights, for minimum splitting."""
    d = ny_time(start).date() + timedelta(days=1)
    result = [start]
    while True:
        t = int(datetime.combine(d, datetime.min.time(), NY).timestamp())
        if t >= end:
            return tuple(result + [end])
        result.append(t)
        d += timedelta(days=1)
