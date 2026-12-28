"""Isolated floor transfer. [REF docs/validation/SLAB550_PATH.md]"""

import numpy as np
import pytest

from components.nbc105 import slab550_path as path


def test_node_assignment_is_disjoint():
    counts = {
        "beam": np.array([0, 2, 2, 0]),
        "column": np.array([0, 0, 2, 0]),
        "wall": np.array([1, 0, 0, 0]),
        "brace": np.array([0, 2, 0, 0]),
    }
    assert list(path._classify(counts)) == ["wall", "beam_brace", "column", "interior"]


def test_no_load_counted_twice():
    # Slab resists the interior downward load and delivers 7 kN to a beam and 3 to a column.
    applied = np.array([10.0, 1.0, 0.0])
    slab = np.array([-10.0, 7.0, 3.0])
    transfer = path._transfer(applied, slab)
    np.testing.assert_allclose(transfer, [0.0, 8.0, 3.0])
    assert sum(transfer) == sum(applied)


def test_apex_and_column_not_counted_as_beam_spans():
    first = path._split(
        np.array([True, True, True, False]),
        np.array(["beam", "beam_brace", "column", "wall"]),
        np.array([1.0, 4.0, 5.0, 10.0]),
        np.array([7.0, 1.0, 2.0, 10.0]),
    )
    assert first["applied_kN"] == 10.0
    assert first["beam_pct"] == 70.0
    assert first["beam_brace_pct"] == 10.0
    assert first["column_pct"] == 20.0
    assert first["wall_pct"] == 0.0


def test_missing_tag_only_allowed_for_the_declared_damper_host():
    frames = [
        {"object": "a", "category": "BRACE"},
        {"object": "b", "category": "BRACE"},
    ]
    assert path._active_frames(frames, [100002], ["a"]) == [(100002, frames[1])]
    assert path._active_frames(frames, [], ["a", "b"]) == []
    with pytest.raises(ValueError, match="missing physical"):
        path._active_frames(frames, [], ["a"])
    with pytest.raises(ValueError, match="not an omitted"):
        path._active_frames(frames, [100001, 100002], ["a"])
    with pytest.raises(ValueError, match="unmatched"):
        path._active_frames(frames, [100001, 100002], ["z"])
