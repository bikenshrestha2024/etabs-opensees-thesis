"""Signed cuts, layer identity and member force balance.
[REF docs/validation/CHS457.md]
"""

import numpy as np
import pytest

from components.nbc105 import chs457_walls as w


def test_modal_envelopes_never_enter_static_cuts():
    cases = w._cases()
    assert len(cases) == len(set(cases)) == 36
    assert sum("ESM" in k for k in cases) == 24
    assert sum("IS_" in k for k in cases) == 8
    assert not any("elements" in k for k in cases)


def test_plate_neighbours_cancel_at_a_shared_node():
    raw = np.zeros((2, 4, 6))
    raw[0, 1, :] = [20, -4, 3, 1, 2, 3]
    raw[1, 0, :] = [-20, 4, -1, -1, 0, -3]
    nodes, rev = np.unique(
        np.array([[2, 3, 6, 5], [3, 4, 7, 6]]).ravel(), return_inverse=True
    )
    loads = w._node_sums(raw, rev, len(nodes))
    assert loads[nodes.tolist().index(3)].tolist() == [0, 0, 2, 0, 2, 0]
    assert np.count_nonzero(loads) == 2


def test_end_balance_includes_arm_and_action_sign():
    xyz = np.array([[[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]]])
    f = np.array([[[5.0, 0.0, 0.0, 0.0, 0.0, 0.0], [-5.0, 0.0, 0.0, 0.0, 5.0, 0.0]]])
    assert w._balance(f, xyz) == (0.0, 0.0)
    f[0, 1, 4] = -5.0
    with pytest.raises(ValueError):
        w._balance(f, xyz)


def test_incomplete_study_stays_pending(tmp_path):
    out = tmp_path / "Walls"
    result = w.build(tmp_path / "root", tmp_path, out)
    assert [c["layout"] for c in result] == list(w.NAMES)
    assert {c["status"] for c in result} == {"PENDING"}


def test_conflicting_repeated_tags_fail():
    with pytest.raises(ValueError):
        w._offsets(np.array([1, 1]), np.array([24, 24]), {1: (1, 2, 3, 4)})
    with pytest.raises(ValueError):
        w._offsets(np.array([1]), np.array([6]), {1: (1, 2, 3, 4)})


def test_pier_peak_keeps_its_sign_and_concurrent_layers():
    blocks = np.zeros((3, 2, 2, 6))
    blocks[:, 0, 0, 1] = [2, -9, 0.5]
    blocks[:, 1, 1, 1] = [12, 5, 1]
    piers = [
        {"member": name, "z_low_m": 0.0, "z_high_m": 2.3, "length_m": 2.0}
        for name in ("A", "B")
    ]
    plate, combined, *_ = w._pier_rows({"case": "ESM"}, piers, blocks)
    assert plate["pier"] == "A" and plate["plate_V_in_kN"] == -9
    assert plate["total_V_in_kN"] == -6.5
    assert combined["pier"] == "B" and combined["face"] == "top"
    assert combined["total_V_in_kN"] == 18


def test_source_tree_and_recorders_are_read_only(tmp_path):
    for target in (tmp_path / "models", tmp_path / "study" / "Run" / "M1"):
        with pytest.raises(ValueError, match="separate output"):
            w.build(tmp_path / "models", tmp_path / "study", target)
