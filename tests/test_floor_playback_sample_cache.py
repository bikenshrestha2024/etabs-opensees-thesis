"""Exact per-sample floor playback parity; not native deformation verification."""
import math
import random
from bisect import bisect_left
import pytest
from components.ui.history_inspection import floor_snapshot


def _legacy_floor_snapshot(data,stories,row):
    """Reconstruct small-rotation rigid-floor motion between source levels.

    Args:
        data: Fixed assembled geometry, diaphragm masters and base elevation.
        stories: History master tags and channel names.
        row: One coherent accepted history sample.

    Returns:
        Node-tag mapping to six displacement/rotation components (m, rad).

    References:
        [REF docs/source/components/ui/history_inspection.py.md]

    Limitations:
        Rigid-floor lateral reconstruction, not exact member curvature,
        vertical deformation, or native solver displacement equivalence.
        Preserve the source tolerance, interpolation arithmetic and fallback
        scan for unusual nonfinite geometry.
    """
    groups=sorted(data['diaphragms'],key=lambda g:g['master_xyz'][2])
    by_node={int(s['node']):s['story_name'] for s in stories}
    if any(int(g['master_tag']) not in by_node for g in groups):raise ValueError('History masters do not match this geometry')
    out={};base=float(data['base_z_m'])
    elevations = [g['master_xyz'][2] for g in groups]
    ordered_finite = all(type(v) in (int, float) and -math.inf < v < math.inf for v in elevations)
    for n,xyz in data['nodes'].items():
        z = float(xyz[2])
        if ordered_finite and math.isfinite(z):
            i = min(bisect_left(elevations, z-1e-7), len(groups)-1)
        else:
            i = next((j for j,g in enumerate(groups) if g['master_xyz'][2]>=z-1e-7),len(groups)-1)
        upper=groups[i];lower=groups[i-1] if i else None;loz=lower['master_xyz'][2] if lower else base
        w=max(0.,min(1.,(z-loz)/(upper['master_xyz'][2]-loz)))
        def at(g):
            if g is None:return [0.,0.]
            name=by_node[int(g['master_tag'])];theta=float(row.get(name+'_RZ_rad',0.))
            return [float(row[name+'_UX_m'])-(xyz[1]-g['master_xyz'][1])*theta,float(row[name+'_UY_m'])+(xyz[0]-g['master_xyz'][0])*theta]
        hi=at(upper);lo=at(lower);theta=(1-w)*(float(row.get(by_node[int(lower['master_tag'])]+'_RZ_rad',0.)) if lower else 0.)+w*float(row.get(by_node[int(upper['master_tag'])]+'_RZ_rad',0.))
        out[str(n)]=[(1-w)*lo[a]+w*hi[a] for a in range(2)]+[0.,0.,0.,theta]
    return out


def test_sample_cache_matches_previous_interpolation_and_resets_each_call():
    rng = random.Random(1978)
    for _ in range(120):
        heights = [3.8, 7.6, 11.4, 15.2]
        rng.shuffle(heights)
        data = {"base_z_m": 0., "diaphragms": [
            {"master_tag": i + 10, "master_xyz": [rng.uniform(-3, 3), rng.uniform(-3, 3), z]}
            for i, z in enumerate(heights)], "nodes": {
                str(i): [rng.uniform(-12, 12), rng.uniform(-12, 12),
                         rng.choice([0., 3.8, 7.6, 11.4, 15.2, 19.])
                         + rng.choice([-1e-7, 0., 1e-7])]
                for i in range(50)}}
        stories = [{"node": i + 10, "story_name": f"F{i}"} for i in range(4)]
        row = {}
        for i in range(4):
            for suffix in ("_UX_m", "_UY_m", "_RZ_rad"):
                if suffix == "_RZ_rad" and rng.randrange(3) == 0:
                    continue
                row[f"F{i}" + suffix] = repr(rng.uniform(-.08, .08))
        for _sample in range(2):
            expected = _legacy_floor_snapshot(data, stories, row)
            actual = floor_snapshot(data, stories, row)
            assert list(actual) == list(expected)
            assert actual == expected
            row["F0_UX_m"] = repr(rng.uniform(-.08, .08))


def test_unused_channels_remain_lazy_and_missing_used_channel_fails():
    data = {"base_z_m": 0., "diaphragms": [
        {"master_tag": 10, "master_xyz": [0., 0., 3.8]},
        {"master_tag": 20, "master_xyz": [0., 0., 7.6]}],
        "nodes": {"1": [1., 2., 3.8]}}
    stories = [{"node": 10, "story_name": "F1"},
               {"node": 20, "story_name": "F2"}]
    row = {"F1_UX_m": ".01", "F1_UY_m": "-.02"}
    assert floor_snapshot(data, stories, row) == _legacy_floor_snapshot(data, stories, row)
    data["nodes"]["2"] = [1., 2., 7.6]
    with pytest.raises(KeyError, match="F2_UX_m"):
        floor_snapshot(data, stories, row)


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
