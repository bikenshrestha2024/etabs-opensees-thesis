"""Differential floor-edge peak tests; not native engineering verification."""
import random

import pytest

from components.validation.response_checks import _peak_history_edge


def _reference(lines, up, low, axis, perp, sign, position, g, below, h):
    """Pre-optimization formula with unchanged multiplication order."""
    def ratio(row):
        upper = row[up+'_U'+axis+'_m'] + sign*row.get(up+'_RZ_rad', 0.)*(position-g['master_xyz'][perp])
        lower = (row[low+'_U'+axis+'_m'] + sign*row.get(low+'_RZ_rad', 0.)*(position-below['master_xyz'][perp])) if below else 0.
        return abs(upper-lower)/h
    critical = max(lines, key=ratio)
    return critical, ratio(critical)


def test_edge_peaks_exact_differential():
    rng = random.Random(1928)
    for i in range(200):
        axis, perp, sign = (("X", 1, -1), ("Y", 0, 1))[i % 2]
        g = {"master_xyz": [rng.uniform(-2, 2), rng.uniform(-2, 2), 7.6]}
        below = None if i % 3 == 0 else {
            "master_xyz": [rng.uniform(-2, 2), rng.uniform(-2, 2), 3.8]}
        low = "lower" if below else None
        h = 3.8 if below else 7.6
        args = ("upper", low, axis, perp, sign, rng.uniform(-12, 12), g, below, h)
        rows = []
        for j in range(rng.randrange(1, 50)):
            row = {"time_s": j*.01}
            for name in ("upper", low):
                if name is not None:
                    row[name+"_U"+axis+"_m"] = rng.choice(
                        [0., -0., .25, -.25, rng.uniform(-1, 1)])
                    if rng.random() < .8:
                        row[name+"_RZ_rad"] = rng.choice(
                            [0., -0., rng.uniform(-.01, .01)])
            rows.append(row)
        expected, peak = _reference(rows, *args)
        actual, value = _peak_history_edge(rows, *args)
        assert actual is expected
        assert value.hex() == peak.hex()


def test_tie_and_missing_rotation():
    rows = [{"time_s": .01, "S1_UX_m": -.25},
            {"time_s": .02, "S1_UX_m": .25}]
    args = ("S1", None, "X", 1, -1, 12., {"master_xyz": [0., 0., 3.8]}, None, 3.8)
    row, value = _peak_history_edge(rows, *args)
    assert row is rows[0]
    assert value == .25/3.8
    # CPython versions differ in their max(empty) wording; require the
    # actual exception type and message to match the original on this runtime.
    with pytest.raises(ValueError) as expected:
        _reference([], *args)
    with pytest.raises(ValueError) as actual:
        _peak_history_edge([], *args)
    assert str(actual.value) == str(expected.value)
