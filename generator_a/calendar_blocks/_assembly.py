"""Fit prior-state scales, then assemble drift-adjusted joint donor blocks."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
from numbers import Integral

import numpy as np

from ._constants import (ASSETS, BANDWIDTH, CONTINUATION, DAY, EXTENDED, EXTENDED_MAX_DAYS, FULL_INITIAL,
                        FULL_START, FULL_DAYS, HISTORY, HISTORY_END, T0, RNG_KEY, SAMPLE, STATE_NAMES)
from ._drift import donor_drift, neutralize_block
from ._eligibility import RULES, allowed, donor_allowed
from ._calendar import NY, ny_time, ny_week_end
from ._market_state import SourceStates, probabilities, state_from_closes
from ._path import JointPath, reconstruct
from ._schedule import Support, blocks, exceptional_episodes


@lru_cache(maxsize=2)
def source_states(source):
    return SourceStates(source)


class Assembly:
    """One fixed origin/length/donor fit, reused across seeds."""
    def __init__(self, source, origin, days, rule):
        full_record = origin == FULL_START and days == FULL_DAYS and rule == 'full-history'
        assert rule in RULES
        assert isinstance(days, Integral) and not isinstance(days, bool)
        assert isinstance(origin, Integral) and not isinstance(origin, bool)
        assert T0 < origin < origin + days * DAY < HISTORY_END
        assert source.permitted_end <= HISTORY_END
        assert full_record or ((days in (28, 112) or (EXTENDED and days % 7 == 0 and 28 <= days <= EXTENDED_MAX_DAYS))
            and origin % DAY == 0
            and datetime.fromtimestamp(origin, timezone.utc).weekday() == 0
            and origin - HISTORY - SAMPLE > T0
            and source.first <= origin - HISTORY - SAMPLE < origin < source.permitted_end)
        self.source, self.origin, self.duration, self.rule = source, origin, days * DAY, rule
        self.events = Support(source, origin, self.duration, rule).schedule()
        states = source_states(source)
        anchors = set()
        for d in range(7):
            anchors.update((a, b) for a, b in blocks(origin + d * DAY)
                if allowed(a, b, origin, self.duration, rule, source.first, source.permitted_end))
        anchors.update((a, b) for a, b, _ in exceptional_episodes()
            if allowed(a, b, origin, self.duration, rule, source.first, source.permitted_end))
        self.scale_support = sorted(anchors)
        fitted = np.array([states.get(a, b, origin, self.duration, rule) for a, b in self.scale_support])
        assert len(fitted) > 1
        self.scales = fitted.std(axis=0, ddof=1)
        assert (self.scales > 0).all()
        self.initial_origin = FULL_INITIAL if origin == FULL_START else origin
        self.initial_closes = states.closes(self.initial_origin)
        self.starting_prices = source.read(self.initial_origin, self.initial_origin + 1)[0]
        self.candidate_support = sorted({pair for ev in self.events for pair in ev['donors']})
        self.candidate_states = {a: states.get(a, b, origin, self.duration, rule)
                                 for a, b in self.candidate_support}
        self.mean, self.drift_support = donor_drift(source, origin, self.duration, rule)

    def assemble(self, seed):
        assert isinstance(seed, Integral) and not isinstance(seed, bool) and seed >= 0
        source, origin, duration = self.source, self.origin, self.duration
        returns = np.empty((duration, 2))
        high, low = np.zeros((duration + 1, 2)), np.zeros((duration + 1, 2))
        past, log_price = self.initial_closes.copy(), np.log(self.starting_prices)
        lineage, previous_end = [], None
        support = [dict(start=a - HISTORY - SAMPLE, end=a - SAMPLE, purpose='state scales')
                   for a, b in self.scale_support]
        support += [dict(start=a - HISTORY - SAMPLE, end=a - SAMPLE, purpose='candidate prior state')
                    for a, b in self.candidate_support]
        support += [dict(start=self.initial_origin - HISTORY - SAMPLE,
                         end=self.initial_origin - SAMPLE, purpose='initial state'),
                    dict(start=self.initial_origin, end=self.initial_origin, purpose='declared real starting close')]
        for ev in self.events:
            target, end = ev['start'], ev['end']
            left, count = target - origin, end - target
            current = state_from_closes(past)
            ds = ev['donors']
            candidates = np.array([self.candidate_states[a] for a, _ in ds])
            p = probabilities(candidates, current, self.scales)
            # Key by target boundary so inserting an episode leaves later draws fixed.
            u, u_continue = np.random.default_rng(np.random.SeedSequence(
                [seed, origin, left, RNG_KEY])).random(2)
            pick = min(int(np.searchsorted(np.cumsum(p), u, side='right')), len(ds) - 1)
            offset = target - ev['anchor']
            natural = next((i for i, (a, b) in enumerate(ds) if a + offset == previous_end), None)
            can_continue = natural is not None and ev['kind'] == 'block'
            continuation = bool(can_continue and u_continue < CONTINUATION)
            if continuation:
                pick = natural
            a, b = ds[pick]
            assert allowed(a, b, origin, duration, self.rule, source.first, source.permitted_end)
            source_start, source_end = a + offset, a + offset + count
            assert a <= source_start < source_end <= b
            x = np.log(source.read(source_start, source_end + 1))
            rr = neutralize_block(np.diff(x, axis=0), self.mean)
            returns[left:left + count] = rr
            high[left + 1:left + count + 1] = np.log(source.read(source_start + 1, source_end + 1, 'high')) - x[1:]
            low[left + 1:left + count + 1] = np.log(source.read(source_start + 1, source_end + 1, 'low')) - x[1:]
            x = np.vstack([x[0], x[0] + np.cumsum(rr, axis=0)])
            # The carried state ends at next join minus SAMPLE seconds.
            generated = log_price + x[:-1:SAMPLE] - x[0]
            past = np.vstack([past, generated])[-(HISTORY // SAMPLE + 1):]
            log_price += x[-1] - x[0]
            previous_end = source_end
            transition = p.copy()
            if can_continue:
                transition *= 1 - CONTINUATION
                transition[natural] += CONTINUATION
            lineage.append(dict(source_start=source_start, source_end=source_end,
                source_return_start=source_start + 1, generated_start=target, generated_end=end,
                join_offset_seconds=left, kind=ev['kind'], tier=ev['tier'],
                **({'weekday_tier': ev['weekday_tier']} if 'weekday_tier' in ev else {}),
                episode=ev['episode'], donor_start=a, donor_end=b,
                donor_state_support=dict(start=a - HISTORY - SAMPLE, end=a - SAMPLE),
                continuation=continuation, continuation_eligible=bool(can_continue),
                donor_weight=float(p[pick]), selected_probability=float(transition[pick]),
                effective_donor_count=float(1 / (transition @ transition)),
                state_kernel_effective_donor_count=float(1 / (p @ p)), eligible_donors=len(ds),
                eligible_source_starts=[s for s, _ in ds],
                current_prior_state=current.tolist(), donor_prior_state=candidates[pick].tolist(),
                uniform=float(u), continuation_uniform=float(u_continue)))
            support.append(dict(start=a - HISTORY - SAMPLE, end=b, purpose='complete donor and state'))
        support += self.drift_support
        fitted_support = [s for s in support if s['purpose'] not in ('initial state', 'declared real starting close')]
        assert all(donor_allowed(s['start'], s['end'], origin, duration, self.rule,
                                 source.first, source.permitted_end) for s in fitted_support)
        amounts = {}
        for row in lineage:
            s, e = row['source_start'], row['source_end']
            while s < e:
                local = ny_time(s)
                monday = local.date() - timedelta(days=local.weekday())
                a = int(datetime.combine(monday, datetime.min.time(), NY).timestamp())
                b = min(e, ny_week_end(a))
                amounts[a] = amounts.get(a, 0) + b - s
                s = b
        assert sum(amounts.values()) == duration
        meta = dict(schema_version=1, assets=list(ASSETS), origin=origin, seed=seed, duration=duration,
            initial_source_origin=self.initial_origin, source=json.loads(json.dumps(source.metadata, default=dict)),
            replay_share_by_source_week={str(s): n / duration for s, n in sorted(amounts.items())},
            max_single_source_week_share=max(amounts.values()) / duration,
            source_support=support, blocks=lineage,
            latest_fit_or_donor_completion=max(s['end'] for s in fitted_support),
            latest_real_time_used=max(s['end'] for s in support),
            fitted_parameters=dict(state_component_order=STATE_NAMES,
                standard_deviations=self.scales.tolist(),
                scale_donor_intervals=[list(x) for x in self.scale_support],
                drift_per_second=self.mean.tolist(), drift_source_support=self.drift_support),
            settings=dict(donor_rule=self.rule, sampling_seconds=SAMPLE, state_end_lag_seconds=SAMPLE,
                bandwidth=BANDWIDTH, kernel='Gaussian standardized RMS distance',
                continuation_probability=CONTINUATION,
                drift_adjustment='per-block endpoint over nonzero seconds', full_donor_eligibility=True))
        return JointPath(origin, returns, reconstruct(returns, self.starting_prices),
                         high, low, self.starting_prices.copy(), deepcopy(meta)).check()


@lru_cache(maxsize=2)
def fitted_assembly(source, origin, days, rule):
    return Assembly(source, origin, days, rule)
