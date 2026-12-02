"""Exact playback visibility regression; no native deformation acceptance."""
import random

from components.ui.history_inspection import (
    _playback_element_metadata, _playback_visible_ids,
)


def _original(data, category, level):
    items = data['frames'] + data['shells']
    levels = sorted(data['diaphragms'], key=lambda g: g['master_xyz'][2])
    ids = []
    for j, e in enumerate(items):
        mid = sum(data['nodes'][str(n)][2] for n in e['nodes'])/len(e['nodes'])
        story = next((g['storey_number'] for g in levels
                      if g['master_xyz'][2] >= mid-1e-7), levels[-1]['storey_number'])
        if (category == 'All types' or e.get('category', 'Other') == category) and (
                level == 'All storeys' or str(story) == level):
            ids.append(j)
    return ids


def test_exact_visibility_for_random_geometry_and_filters():
    r = random.Random(8317)
    for _ in range(100):
        d = {
            'nodes': {str(n): [0., 0., r.choice([0., 3.8, 7.6, 11.4])
                                + r.choice([-1e-7, 0., 1e-7])] for n in range(30)},
            'diaphragms': [{'storey_number': j, 'master_xyz': [0, 0, z]}
                           for j, z in enumerate([3.8, 7.6, 11.4], 1)],
            'frames': [], 'shells': [],
        }
        for key, k in [('frames', 2), ('shells', 4)]:
            for j in range(r.randrange(40)):
                e = {'nodes': [r.randrange(30) for _ in range(k)]}
                if j % 4:
                    e['category'] = r.choice(['COLUMN', 'BEAM', 'SHEAR WALL', 'FLOOR'])
                d[key].append(e)
        metadata = _playback_element_metadata(d)
        for c in ['All types', 'COLUMN', 'SHEAR WALL', 'Other', 'missing']:
            for s in ['All storeys', '1', '2', '3', 'missing']:
                assert _playback_visible_ids(metadata, c, s) == _original(d, c, s)


def test_metadata_rebuilt_for_new_geometry():
    d = {'nodes': {'1': [0., 0., 3.8], '2': [0., 0., 3.8]},
         'diaphragms': [{'storey_number': 2, 'master_xyz': [0, 0, 7.6]},
                        {'storey_number': 1, 'master_xyz': [0, 0, 3.8]}],
         'frames': [{'nodes': [1, 2], 'category': 'COLUMN'}], 'shells': []}
    old = _playback_element_metadata(d)
    assert _playback_visible_ids(old, 'COLUMN', '1') == [0]
    d['nodes']['2'][2] = 7.6
    new = _playback_element_metadata(d)
    assert _playback_visible_ids(new, 'COLUMN', '1') == []
    assert _playback_visible_ids(new, 'COLUMN', '2') == [0]
    assert _playback_visible_ids(old, 'COLUMN', '1') == [0]
    assert _playback_element_metadata({'frames': [], 'shells': [], 'diaphragms': []}) == ()
