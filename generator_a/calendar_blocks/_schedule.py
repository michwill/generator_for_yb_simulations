"""Calendar-matched weeks interrupted by complete exceptional sessions."""
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from ._calendar import (NY, exceptional_episodes, ny_signature, ny_time,
                       ny_week_end, session_boundaries)
from ._constants import HISTORY_END, T0
from ._eligibility import allowed

FIRST_DATE = datetime.fromtimestamp(T0, timezone.utc).date()
LAST_DATE = datetime.fromtimestamp(HISTORY_END - 1, timezone.utc).date()


@lru_cache(maxsize=None)
def block_candidates(signature, weekday, hour):
    result, d = [], FIRST_DATE
    while d <= LAST_DATE:
        if d.weekday() == weekday:
            s = int(datetime(d.year, d.month, d.day, hour, tzinfo=NY).timestamp())
            e = ny_week_end(s)
            if T0 < s < e < HISTORY_END:
                sig = ny_signature(s, e)
                if sig == signature and sig == ny_signature(s, e, ordinary=True):
                    result.append((s, e))
        d += timedelta(days=1)
    return tuple(result)


def blocks(target):
    local = ny_time(target)
    signature = ny_signature(target, ny_week_end(target), ordinary=True)
    return block_candidates(signature, local.weekday(), local.hour)


@lru_cache(maxsize=None)
def episode_candidates(start, end, exact):
    target = ny_signature(start, end, weekdays=exact)
    return tuple((a, b) for a, b, _ in exceptional_episodes()
                 if T0 < a < b < HISTORY_END and ny_signature(a, b, weekdays=exact) == target)


@lru_cache(maxsize=None)
def piece_candidates(start, end, exact):
    """Matching session pieces are used only if no whole episode is eligible."""
    target = ny_signature(start, end, weekdays=exact)
    local = ny_time(start)
    delta = ny_time(end).replace(tzinfo=None) - local.replace(tzinfo=None)
    result, d = [], FIRST_DATE
    while d <= LAST_DATE:
        if not exact or d.weekday() == local.weekday():
            a = datetime(d.year, d.month, d.day, local.hour, tzinfo=NY)
            s, e = int(a.timestamp()), int((a + delta).timestamp())
            if T0 < s < e < HISTORY_END and e - s == end - start:
                if ny_signature(s, e, weekdays=exact) == target:
                    result.append((s, e))
        d += timedelta(days=1)
    return tuple(result)


class Support:
    """Complete donor eligibility and the minimum-piece episode partition."""
    def __init__(self, source, origin, duration, rule):
        self.source, self.origin, self.duration, self.rule = source, origin, duration, rule

    def eligible(self, candidates):
        return tuple((a, b) for a, b in candidates if allowed(a, b,
            self.origin, self.duration, self.rule, self.source.first, self.source.permitted_end))

    def episode(self, start, end):
        exact = self.eligible(episode_candidates(start, end, True))
        relaxed = self.eligible(episode_candidates(start, end, False))
        if exact or relaxed:
            tier, donors = ('exact weekday', exact) if exact else ('relaxed weekday', relaxed)
            return [(start, end, tier, donors, tier)]
        boundaries = session_boundaries(start, end)
        # Fewest pieces, longest first piece on ties: donor ordering stays fixed.
        best = {len(boundaries) - 1: []}
        for i in range(len(boundaries) - 2, -1, -1):
            for j in range(len(boundaries) - 1, i, -1):
                if j not in best:
                    continue
                a, b = boundaries[i], boundaries[j]
                ds = self.eligible(piece_candidates(a, b, True))
                weekday_tier = 'exact weekday'
                if not ds:
                    ds = self.eligible(piece_candidates(a, b, False))
                    weekday_tier = 'relaxed weekday'
                if ds:
                    proposal = [(a, b, 'split piece', ds, weekday_tier)] + best[j]
                    if i not in best or len(proposal) < len(best[i]):
                        best[i] = proposal
        return best.get(0, [])

    def schedule(self):
        """Clip generated intervals while retaining whole donor eligibility."""
        stop, cursor, events = self.origin + self.duration, self.origin, []
        eps = [e for e in exceptional_episodes() if e[0] < stop and e[1] > self.origin]
        while cursor < stop:
            ep = next((e for e in eps if e[1] > cursor), None)
            if ep is not None and ep[0] <= cursor:
                pieces = self.episode(ep[0], ep[1])
                if not pieces:
                    raise ValueError(f'No eligible donor for exceptional session {ep[2]} ({self.rule})')
                for a, b, tier, donors, wt in pieces:
                    left, right = max(a, cursor), min(b, stop)
                    if left < right:
                        events.append(dict(start=left, end=right,
                            kind='episode' if len(pieces) == 1 else 'piece',
                            tier=tier, donors=donors, anchor=a, episode=list(ep[:2]), **({'weekday_tier': wt} if tier == 'split piece' else {})))
                cursor = min(ep[1], stop)
            else:
                end = min(ny_week_end(cursor), stop, ep[0] if ep is not None else stop)
                donors = self.eligible(blocks(cursor))
                if not donors:
                    raise ValueError(f'No eligible donor for normal block at {cursor} ({self.rule})')
                events.append(dict(start=cursor, end=end, kind='block', tier='exact weekday',
                    donors=donors, anchor=cursor, episode=None))
                cursor = end
        assert events[0]['start'] == self.origin and events[-1]['end'] == stop
        assert all(a['end'] == b['start'] for a, b in zip(events, events[1:]))
        return events
