"""Load path verification for the 550 mm beam study.
[REF docs/source/tests/test_slab_transfer_550.py.md]
"""

from collections import Counter

import numpy as np
import pytest

from components.nbc105 import slab_transfer_550 as audit


def test_pairwise_overlap_counts_the_crossing_once_and_clips_the_slab_edge():
    area, before_union = audit._intersections(
        [(0, 0, 2, 2), (2, 0, 3, 2)], [(0, 0, 4, 1), (1, 0, 2, 3)]
    )
    assert area == 4
    assert before_union == 5
    with pytest.raises(ValueError, match="duplicated slab"):
        audit._intersections([(0, 0, 2, 2), (1, 0, 3, 2)], [(0, 0, 1, 2)])


def test_load_moments_keep_nodal_couples_and_the_sign_of_downward_load():
    xyz = np.array([[12, 9, 3.8], [0, 0, 0.0]])
    forces = np.array(
        [[0.0, 0.0, -100.0, -1.0, 2.0, 0.0], [0.0, 0.0, 100.0, 0.0, 0.0, 0.0]]
    )
    assert audit._resultant(xyz, forces).tolist() == [0, 0, 0, -901, 1202, 0]


def test_equal_floor_totals_do_not_hide_shifted_nodes_or_missing_cell_weights():
    expected = Counter({("AREA:29", node, 0.5625): 1 for node in range(1, 5)})
    lines = [
        {
            "source": "AREA:29",
            "node": node,
            "pattern": p,
            "downward_kN": 0.5625 * q,
            "component": "self_weight_floor" if p == "Self Weight" else "area_load",
        }
        for node in range(1, 5)
        for p, q in zip(audit.PATTERNS, audit.PRESSURE)
    ]
    model = {"load_provenance": lines}
    totals, _ = audit._applied(model, expected)
    assert totals["Live", "1"] == 2.25
    lines[-1]["node"] = 3
    with pytest.raises(ValueError, match="distribution Live"):
        audit._applied(model, expected)
    lines[-1]["node"] = 4
    lines[0]["downward_kN"] -= 0.01
    lines[4]["downward_kN"] += 0.01
    with pytest.raises(ValueError, match="distribution Self Weight"):
        audit._applied(model, expected)


def test_occupied_top_floor_and_base_source_flags_are_separate_from_support_count(
    monkeypatch,
):
    rows = [
        {
            "story_number": i,
            "height_m": 3.8 * i,
            "other_live_load_kN": 1920.0,
            "storage_live_load_kN": 0.0,
            "roof_live_load_kN_ignored": 0.0,
            "dead_load_kN": 104.0 if i == 1 else 100.0,
            "master_node_tag": i,
        }
        for i in audit.LEVELS
    ]
    monkeypatch.setattr(audit, "rows", lambda p: rows)
    mass = {str(i): 676.0 for i in audit.LEVELS}
    mass.update(physical=2.0, mesh=3.0, free=4.0)
    model = {
        "supports": {"physical": [1, 1], "mesh": [1, 1]},
        "nodal_mass": {k: v / 9.81 for k, v in mass.items()},
        "nodes": {k: (0, 0, float(k) * 3.8 if k.isnumeric() else 0.0) for k in mass},
    }
    out = {"Mass": []}
    summary = audit._mass("M0", model, audit.Path("."), mass, {"physical"}, out)
    assert summary["physical_excluded_kN"] == 2.0
    assert summary["other_source_excluded_kN"] == 3.0
    assert summary["unflagged_z0_to_L1_kN"] == 4.0
    assert out["Mass"][-1]["live_share_kN"] == 576.0
    rows[-1]["other_live_load_kN"] = 0.0
    with pytest.raises(ValueError, match="occupied floor"):
        audit._mass("M0", model, audit.Path("."), mass, {"physical"}, out)
