"""Frozen real-source checks plus small separating tests of the invariants."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

import calendar_blocks
from calendar_blocks import JointPath, generate
from calendar_blocks._calendar import NY, ny_signature, ny_week_end
from calendar_blocks._constants import DAY, HISTORY_END, T0
from calendar_blocks._drift import neutralize_block
from calendar_blocks._assembly import Assembly, fitted_assembly
from calendar_blocks._schedule import Support
from golden_helpers import json_checksum, lineage_quantities, fit_quantities
from calendar_blocks._source import Source, default_source, utc


GOLDEN = json.loads(Path(__file__).with_name('golden.json').read_text())
FULL = json.loads(Path(__file__).with_name('full-record-golden.json').read_text())


def checksum(array):
    return hashlib.sha256(memoryview(np.ascontiguousarray(array)).cast('B')).hexdigest()


def assert_donor(start, end, origin, duration, rule, first, permitted_end):
    # These rules are intentionally written independently of the generator.
    assert first <= start <= end < permitted_end
    if rule == 'before-start':
        assert end < origin
    elif rule == 'outside-window':
        assert end < origin - 28 * 86400 or start >= origin + duration + 28 * 86400
    elif rule == 'full-history':
        assert end < permitted_end - 2
    else:
        pytest.fail(f'unknown donor rule {rule}')


def assert_all_support(path):
    source = default_source()
    meta = path.lineage
    rule = meta['settings']['donor_rule']
    for row in meta['source_support']:
        assert source.first <= row['start'] <= row['end'] < source.permitted_end
        if row['purpose'] not in ('initial state', 'declared real starting close'):
            assert_donor(row['start'], row['end'], path.origin, path.duration,
                         rule, source.first, source.permitted_end)
    for a, b in meta['fitted_parameters']['scale_donor_intervals']:
        assert_donor(a - 30 * 86400 - 12, b, path.origin, path.duration,
                     rule, source.first, source.permitted_end)
    for row in meta['blocks']:
        assert_donor(row['donor_state_support']['start'], row['donor_end'],
                     path.origin, path.duration, rule, source.first, source.permitted_end)
    shares = meta['replay_share_by_source_week']
    assert sum(shares.values()) == pytest.approx(1)
    assert meta['max_single_source_week_share'] == max(shares.values())


@pytest.fixture(scope='module', params=GOLDEN,
                ids=lambda c: f'{c["start"]}-{c["donors"]}-{c["seed"]}')
def frozen_path(request):
    case = request.param
    return case, generate(case['start'], case['days'], case['seed'], case['donors'])


def test_golden_checksums(frozen_path):
    case, path = frozen_path
    for field, expected in case['sha256'].items():
        assert checksum(getattr(path, field)) == expected, field
    assert json_checksum(lineage_quantities(path)) == case['lineage_sha256']


def test_all_donors_and_zero_return_seconds(frozen_path):
    _, path = frozen_path
    source = default_source()
    mean = np.array(path.lineage['fitted_parameters']['drift_per_second'])
    assert_all_support(path)
    for row in path.lineage['blocks']:
        raw = np.diff(np.log(source.read(row['source_start'], row['source_end'] + 1)), axis=0)
        a, b = row['generated_start'] - path.origin, row['generated_end'] - path.origin
        np.testing.assert_array_equal(path.log_returns[a:b] == 0, raw == 0)
        np.testing.assert_allclose(path.log_returns[a:b].sum(0),
                                   raw.sum(0) - len(raw) * mean, atol=3e-12, rtol=2e-10)
    path.check()


def test_determinism_and_round_trip(tmp_path):
    a = generate('2026-01-05', 28, 19)
    b = generate(datetime(2026, 1, 5, tzinfo=timezone.utc), 28, 19)
    assert a.lineage == b.lineage
    for name in ('close', 'high', 'low', 'log_returns'):
        np.testing.assert_array_equal(getattr(a, name), getattr(b, name))
    target = a.save(tmp_path / 'path.npz')
    loaded = JointPath.load(target)
    assert loaded.lineage == a.lineage
    for name in ('timestamps', 'starting_prices', 'close', 'high', 'low', 'log_returns',
                 'high_offset', 'low_offset'):
        np.testing.assert_array_equal(getattr(loaded, name), getattr(a, name))
    assert list(tmp_path.iterdir()) == [target]


def test_full_history_and_every_read_is_bounded(monkeypatch):
    original = Source.read
    reads = []
    def guarded(self, start, stop, field='price', *, step=1):
        assert self.first <= start < stop <= self.permitted_end <= HISTORY_END
        reads.append((start, stop))
        return original(self, start, stop, field, step=step)
    monkeypatch.setattr(Source, 'read', guarded)
    path = generate('2025-06-30', 28, 2, 'full-history')
    assert reads and max(b - 1 for a, b in reads) < HISTORY_END
    assert_all_support(path)
    assert path.lineage['latest_fit_or_donor_completion'] == HISTORY_END - 3
    path.check()


def test_source_bounds_before_any_array_access():
    class Unreadable:
        def __getitem__(self, key):
            pytest.fail('a forbidden read touched array values')
    source = object.__new__(Source)
    source.first, source.permitted_end = T0 + 1, HISTORY_END
    source._arrays = {(c, f): Unreadable() for c in ('btc', 'eth') for f in ('price', 'high', 'low')}
    for start, stop in [(HISTORY_END, HISTORY_END + 1), (HISTORY_END - 1, HISTORY_END + 1),
                        (T0, T0 + 1)]:
        with pytest.raises(ValueError, match='permitted_end'):
            source.read(start, stop)
    with pytest.raises(ValueError, match='permitted_end'):
        generate('2026-01-05', 28, 0, source=type('Short', (), {'first': T0 + 1, 'permitted_end': utc('2025-01-01')})())


def test_explicit_source_end_slices_before_transforming(tmp_path):
    end = T0 + 5
    for coin in ('btc', 'eth'):
        folder = tmp_path / coin
        folder.mkdir()
        (folder / 'meta.json').write_text(json.dumps(dict(coin=coin, t0=T0,
            clock='Native bar open plus one second; index0 is an unavailable boundary', missing_seconds=0)))
        for field in ('price', 'high', 'low'):
            # Values outside permitted history are poison, including index zero.
            np.save(folder / f'{field}.npy', np.array([np.nan, 1., 2., 3., 4., np.nan]))
    source = Source(tmp_path, permitted_end=end)
    assert all(len(a) == 4 for a in source._arrays.values())
    np.testing.assert_array_equal(source.read(T0 + 1, end), np.repeat([[1.], [2.], [3.], [4.]], 2, axis=1))
    with pytest.raises(ValueError):
        source.read(end, end + 1)


def test_drift_preserves_zero_mask_and_exact_endpoint():
    rng = np.random.default_rng(19)
    raw = rng.normal(0, 1e-4, (10000, 2))
    raw[rng.random(raw.shape) < .45] = 0
    mean = np.array([2e-8, -1e-8])
    adjusted = neutralize_block(raw, mean)
    np.testing.assert_array_equal(adjusted == 0, raw == 0)
    np.testing.assert_allclose(adjusted.sum(0), raw.sum(0) - len(raw) * mean, atol=1e-14)
    np.testing.assert_array_equal(neutralize_block(raw, np.zeros(2)), raw)


@pytest.mark.parametrize('start,days,seed,donors', [
    ('2026-01-06', 28, 0, 'before-start'),
    ('2026-01-05T01:00:00Z', 28, 0, 'before-start'),
    ('2026-01-05T00:00:00.1Z', 28, 0, 'before-start'),
    ('2026-01-05T00:00:00+01:00', 28, 0, 'before-start'),
    ('2026-01-05', 1, 0, 'before-start'),
    ('2026-01-05', 28.0, 0, 'before-start'),
    ('2026-01-05', True, 0, 'before-start'),
    ('2026-01-05', 28, -1, 'before-start'),
    ('2026-01-05', 28, 1.2, 'before-start'),
    ('2026-01-05', 28, True, 'before-start'),
    ('2026-01-05', 28, 0, 'expanding'),
    ('2024-01-08', 28, 0, 'before-start'),
    ('2026-10-05', 28, 0, 'before-start'),
    ('2024-01-02', 1033, 0, 'before-start'),
])
def test_reject_unsupported_arguments(start, days, seed, donors):
    with pytest.raises(ValueError):
        generate(start, days, seed, donors)


def test_dst_week_lengths_and_signatures():
    for date, hours in [('2025-03-03', 167), ('2025-10-27', 169)]:
        start = int(datetime.fromisoformat(date).replace(tzinfo=NY).timestamp())
        end = ny_week_end(start)
        assert end - start == hours * 3600
        assert len(ny_signature(start, end, ordinary=True)) == hours


def test_import_is_self_contained():
    code = """
import importlib.abc, sys
class NoResearch(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        assert fullname != 'genpaths' and not fullname.startswith('genpaths.')
sys.meta_path.insert(0, NoResearch())
import calendar_blocks
assert calendar_blocks.__all__ == ['generate', 'JointPath']
assert not any(n == 'genpaths' or n.startswith('genpaths.') for n in sys.modules)
"""
    subprocess.run([sys.executable, '-c', code], check=True,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    assert calendar_blocks.__all__ == ['generate', 'JointPath']



def test_mutating_lineage_cannot_change_later_paths():
    path = generate('2026-01-05', 28, 19)
    expected = deepcopy(path.lineage)
    path.lineage['source']['files'][0]['path'] = 'changed'
    path.lineage['source']['instrument'][0] = 'changed'
    path.lineage['fitted_parameters']['drift_source_support'][0]['end'] = 0
    path.lineage['fitted_parameters']['state_component_order'][0] = 'changed'
    path.lineage['source_support'][0]['end'] = 0
    for row in path.lineage['blocks']:
        if row['episode']:
            row['episode'][0] = 0
    later = generate('2026-01-05', 28, 19)
    assert later.lineage == expected
    np.testing.assert_array_equal(later.close, path.close)
    other_seed = generate('2026-01-05', 28, 20)
    assert other_seed.lineage['fitted_parameters'] == expected['fitted_parameters']
    assert other_seed.lineage['source'] == expected['source']


def test_source_metadata_is_read_only():
    source = default_source()
    with pytest.raises(TypeError):
        source.metadata['venue'] = 'changed'
    with pytest.raises(TypeError):
        source.metadata['files'][0]['path'] = 'changed'
    with pytest.raises(TypeError):
        source.metadata['instrument'][0] = 'changed'
    with pytest.raises(AttributeError):
        source.metadata = {}


def test_later_history_rejected_before_opening_files(tmp_path):
    with pytest.raises(ValueError, match='extend HISTORY_END.*calendar table'):
        Source(tmp_path / 'absent', permitted_end=HISTORY_END + 1)


@pytest.mark.parametrize('start,days,rule', [
    ('2026-01-07T13:00:00', 9, 'before-start'),
    ('2026-01-07', 28, 'before-start'),
    ('2026-01-05', 9, 'before-start'),
    ('2026-01-05', 28, 'unknown'),
    ('2026-01-05', True, 'before-start'),
    ('2024-01-08', 28, 'before-start'),
    ('2026-10-05', 28, 'full-history'),
    ('2024-01-02', 1033, 'outside-window'),
])
def test_internal_assembly_rejects_unsupported_calendar(start, days, rule):
    with pytest.raises(AssertionError):
        Assembly(default_source(), utc(start), days, rule)


def test_full_record_fit_golden():
    source = default_source()
    fit = fitted_assembly(source, utc(FULL['start']), FULL['days'], FULL['donors'])
    assert json_checksum(fit_quantities(fit)) == FULL['fit_sha256']
    for event in fit.events:
        for a, b in event['donors']:
            assert_donor(a - 30 * 86400 - 12, b, fit.origin, fit.duration,
                         'full-history', source.first, source.permitted_end)


@pytest.mark.slow
def test_full_record_path_golden():
    path = generate(FULL['start'], FULL['days'], FULL['seed'], FULL['donors'])
    for field, expected in FULL['sha256'].items():
        assert checksum(getattr(path, field)) == expected, field
    assert json_checksum(lineage_quantities(path)) == FULL['lineage_sha256']
    assert_all_support(path)


def test_supported_starts_match_complete_calendar_table():
    table = json.loads(Path(__file__).with_name('supported-starts.json').read_text())
    for key, case in table.items():
        rule, days = key.rsplit('-', 1)
        days = int(days)
        failures = []
        starts = range(utc(case['first']), utc(case['last']) + 1, 7 * DAY)
        for origin in starts:
            try:
                Support(default_source(), origin, days * DAY, rule).schedule()
            except ValueError:
                failures.append(datetime.fromtimestamp(origin, timezone.utc).date().isoformat())
        assert failures == case['unsupported']
        assert len(starts) - len(failures) == case['supported_count']
    events = Support(default_source(), utc('2024-03-11'), 28 * DAY, 'before-start').schedule()
    assert [len(e['donors']) for e in events] == [3, 3, 3, 6, 1, 4, 2]
    starts = {a for event in events for a, _ in event['donors']}
    weeks = set()
    for a in starts:
        local = datetime.fromtimestamp(a, NY).date()
        weeks.add(local - timedelta(days=local.weekday()))
    assert len(starts) == 16 and len(weeks) == 6
    first_weeks = []
    for event in events[:3]:
        first_weeks.append({datetime.fromtimestamp(a, NY).date()
            - timedelta(days=datetime.fromtimestamp(a, NY).weekday()) for a, _ in event['donors']})
    assert first_weeks[0] == first_weeks[1] == first_weeks[2]
    assert len(first_weeks[0]) == 3


def test_starting_close_rounding_is_preserved():
    from calendar_blocks._path import reconstruct
    real = default_source().read(utc('2026-01-05'), utc('2026-01-05') + 1)[0]
    close = reconstruct(np.empty((0, 2)), real)[0]
    np.testing.assert_array_equal(close, np.exp(np.log(real)))
    np.testing.assert_array_equal((close - real) / np.spacing(real), [5., 5.])


def test_cli_help_describes_valid_calendars():
    help_text = subprocess.check_output([sys.executable, '-m', 'calendar_blocks', '--help'], text=True)
    assert 'Monday 00:00 UTC' in help_text
    assert '28 or 112' in help_text
    assert '1033' in help_text


@pytest.mark.parametrize('seed', [4, 12, 18])
def test_continuation_never_enters_an_episode(seed):
    """These seeds have a source block that would run on into the MLK Day episode."""
    path = generate('2025-01-06', 28, seed)
    kinds = {row['kind'] for row in path.lineage['blocks']}
    assert kinds - {'block'}, 'the window must contain an exceptional episode'
    for row in path.lineage['blocks']:
        if row['kind'] != 'block':
            assert not row['continuation_eligible'] and not row['continuation']


def test_public_namespace_offers_one_generator():
    public = {name for name in vars(calendar_blocks) if not name.startswith('_')}
    assert public == {'generate', 'JointPath'}
