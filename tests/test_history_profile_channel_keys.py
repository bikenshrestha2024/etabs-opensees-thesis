"""Exact history profile regression; synthetic response rows, not native acceptance."""
import json
import random

import pytest

from components.validation.response_checks import (
    _coherent_peak_master_drift, _floor_displacement_profile,
)


def _reference(lines, stories):
    critical = max(lines, key=lambda r: max(
        abs(r[s['story_name']+'_drift_'+a]) for s in stories for a in ('X','Y')))
    profiles = []
    for axis in ('X','Y'):
        profiles.append([max(abs(r[s['story_name']+'_U'+axis+'_m']) for r in lines)
                         for s in stories])
    return critical, profiles


def test_exact_critical_row_and_displacement_profiles():
    rng = random.Random(8317)
    for _ in range(200):
        stories = [{'story_name': f'S{rng.randrange(5)}'}
                   for _ in range(rng.randrange(1, 12))]
        keys = list(dict.fromkeys(
            s['story_name']+suffix for s in stories
            for suffix in ('_drift_X','_drift_Y','_UX_m','_UY_m')))
        lines = [dict(time_s=j*.01, **{k: rng.choice([
            0., -0., 1., -1., float('nan'), float('inf'), rng.uniform(-.3, .3)])
            for k in keys}) for j in range(rng.randrange(1, 50))]
        expected, profiles = _reference(lines, stories)
        assert _coherent_peak_master_drift(lines, stories) is expected
        actual = [_floor_displacement_profile(lines, stories, a) for a in ('X','Y')]
        assert json.dumps(actual) == json.dumps(profiles)


def test_first_tie_and_original_missing_channel_failure():
    stories = [{'story_name': 'S1'}]
    row = {'time_s': 0., 'S1_drift_X': -0., 'S1_drift_Y': 0.,
           'S1_UX_m': -.2, 'S1_UY_m': .1}
    lines = [row, dict(row, time_s=1., S1_drift_X=0.)]
    assert _coherent_peak_master_drift(lines, stories) is row
    assert _floor_displacement_profile(lines, stories, 'X') == [.2]
    del lines[1]['S1_drift_Y']
    with pytest.raises(KeyError, match='S1_drift_Y'):
        _coherent_peak_master_drift(lines, stories)
    del lines[1]['S1_UY_m']
    with pytest.raises(KeyError, match='S1_UY_m'):
        _floor_displacement_profile(lines, stories, 'Y')


def test_empty_inputs_keep_max_failure():
    for lines, stories in (([], [{'story_name': 'S1'}]), ([{}], [])):
        with pytest.raises(ValueError) as expected:
            _reference(lines, stories)
        with pytest.raises(ValueError) as actual:
            _coherent_peak_master_drift(lines, stories)
        assert str(actual.value) == str(expected.value)
    assert _floor_displacement_profile([{}], [], 'X') == []
