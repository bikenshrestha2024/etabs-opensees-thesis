"""Verify exact rigid-floor interpolation selection, not native equivalence."""
import json
import random

import pytest

from components.ui.history_inspection import floor_snapshot


def _reference(data, stories, row):
    """Original linear search and interpolation, retained as differential oracle."""
    groups = sorted(data['diaphragms'], key=lambda g: g['master_xyz'][2])
    by_node = {int(s['node']): s['story_name'] for s in stories}
    if any(int(g['master_tag']) not in by_node for g in groups):
        raise ValueError('History masters do not match this geometry')
    out = {}
    base = float(data['base_z_m'])
    for n, xyz in data['nodes'].items():
        z = float(xyz[2])
        i = next((j for j, g in enumerate(groups) if g['master_xyz'][2] >= z-1e-7), len(groups)-1)
        upper = groups[i]
        lower = groups[i-1] if i else None
        loz = lower['master_xyz'][2] if lower else base
        w = max(0., min(1., (z-loz)/(upper['master_xyz'][2]-loz)))

        def at(g):
            if g is None:
                return [0., 0.]
            name = by_node[int(g['master_tag'])]
            theta = float(row.get(name+'_RZ_rad', 0.))
            return [float(row[name+'_UX_m'])-(xyz[1]-g['master_xyz'][1])*theta,
                    float(row[name+'_UY_m'])+(xyz[0]-g['master_xyz'][0])*theta]

        hi = at(upper)
        lo = at(lower)
        theta = (1-w)*(float(row.get(by_node[int(lower['master_tag'])]+'_RZ_rad', 0.)) if lower else 0.)+w*float(row.get(by_node[int(upper['master_tag'])]+'_RZ_rad', 0.))
        out[str(n)] = [(1-w)*lo[a]+w*hi[a] for a in range(2)]+[0., 0., 0., theta]
    return out


def test_binary_search_exact_boundary_and_random_elevations():
    rng = random.Random(8317)
    groups = [{"master_tag": 100000+i, "master_xyz": [
        rng.uniform(-2, 2), rng.uniform(-2, 2), 3.8*(i+1)]} for i in range(25)]
    stories = [{"node": g["master_tag"], "story_name": f"S{i+1}"}
               for i, g in enumerate(groups)]
    for _ in range(200):
        row = {s["story_name"]+k: rng.uniform(-.2, .2)
               for s in stories for k in ("_UX_m", "_UY_m", "_RZ_rad")
               if k != "_RZ_rad" or rng.random() > .2}
        nodes = {str(j): [rng.uniform(-20, 20), rng.uniform(-20, 20), rng.choice([
            rng.uniform(-4, 100),
            rng.choice(groups)["master_xyz"][2]+rng.choice([-1e-7, 0., 1e-7]),
            float("nan"), float("inf"), float("-inf")])]
            for j in range(rng.randrange(1, 100))}
        data = {"diaphragms": groups, "base_z_m": 0., "nodes": nodes}
        assert json.dumps(floor_snapshot(data, stories, row)) == json.dumps(
            _reference(data, stories, row))


def test_duplicate_elevations_and_fresh_geometry():
    groups = [{"master_tag": 1, "master_xyz": [0., 0., 3.8]},
              {"master_tag": 2, "master_xyz": [1., 1., 3.8]},
              {"master_tag": 3, "master_xyz": [0., 0., 7.6]}]
    stories = [{"node": i, "story_name": f"S{i}"} for i in (1, 2, 3)]
    row = {f"S{i}_{axis}_m": float(i) for i in (1, 2, 3) for axis in ("UX", "UY")}
    data = {"diaphragms": groups, "base_z_m": 0.,
            "nodes": {"a": [2., 1., 3.8], "b": [1., 1., 5.7]}}
    assert floor_snapshot(data, stories, row) == _reference(data, stories, row)
    groups[1]["master_xyz"][2] = 4.5
    assert floor_snapshot(data, stories, row) == _reference(data, stories, row)
    with pytest.raises(ValueError, match="History masters"):
        floor_snapshot(data, stories[:-1], row)


def test_nonfinite_group_fallback_preserves_original():
    groups = [{"master_tag": 1, "master_xyz": [0., 0., 3.8]},
              {"master_tag": 2, "master_xyz": [1., 1., float("nan")]},
              {"master_tag": 3, "master_xyz": [0., 0., 7.6]}]
    stories = [{"node": i, "story_name": f"S{i}"} for i in (1, 2, 3)]
    row = {f"S{i}_{axis}_m": float(i) for i in (1, 2, 3) for axis in ("UX", "UY")}
    data = {"diaphragms": groups, "base_z_m": 0., "nodes": {"a": [0., 0., 5.]}}
    assert json.dumps(floor_snapshot(data, stories, row)) == json.dumps(
        _reference(data, stories, row))


def test_snapshot_parses_reused_history_channels_once_per_sample():
    class RecordedNumber(str):
        def __float__(self):
            conversions.append(str(self))
            return float(str(self))

    conversions = []
    data = {
        "diaphragms": [
            {"master_tag": 1, "master_xyz": [0., 0., 4.]},
            {"master_tag": 2, "master_xyz": [0., 0., 8.]},
            {"master_tag": 3, "master_xyz": [0., 0., 12.]},
        ],
        "base_z_m": 0.,
        "nodes": {"a": [2., 1., 4.], "b": [2., 1., 6.], "c": [2., 1., 8.]},
    }
    stories = [{"node": i, "story_name": f"S{i}"} for i in (1, 2, 3)]
    row = {"S1_UX_m": RecordedNumber("1"), "S1_UY_m": RecordedNumber("2"),
           "S1_RZ_rad": RecordedNumber("0.25"), "S2_UX_m": RecordedNumber("3"),
           "S2_UY_m": RecordedNumber("4")}
    expected = {"a": [.75, 2.5, 0., 0., 0., .25],
                "b": [1.875, 3.25, 0., 0., 0., .125],
                "c": [3., 4., 0., 0., 0., 0.]}
    assert floor_snapshot(data, stories, row) == expected
    assert sorted(conversions) == ["0.25", "1", "2", "3", "4"]
    assert floor_snapshot(data, stories, {**row, "S1_UX_m": "2"})["a"][0] == 1.75
