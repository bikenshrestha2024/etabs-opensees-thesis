"""Regression checks for exact Studio selections and fixed-size checks.
[REF docs/source/components/ui/studio_member_groups.py.md]
[REF docs/source/components/nbc105/r90_followup.py.md]
"""

from types import SimpleNamespace

import pytest

from components.nbc105 import r90_followup as check
from components.ui import studio_member_groups as groups


def test_shared_nodes_do_not_activate_other_elements():
    view = SimpleNamespace(sel_nodes=set(), sel_elements={1, 2}, update=lambda: None)
    view.project = SimpleNamespace(
        nodes={1, 2, 3, 4, 5},
        elements={
            1: SimpleNamespace(nodes=[1, 2]),
            2: SimpleNamespace(nodes=[3, 4]),
            3: SimpleNamespace(nodes=[1, 4]),
            4: SimpleNamespace(nodes=[2, 5]),
        },
    )
    assert groups.isolate_tcl(view)
    assert view.hidden_elements == {3, 4}
    assert view.hidden_nodes == {5}
    view.sel_nodes = {1}
    assert not groups.isolate_tcl(view)


def test_coupling_beams_are_shells_with_their_own_section():
    roles = ["BEAM", "COLUMN", "BRACE", "FVD", "SHEAR WALL", "SHEAR WALL", "FLOOR"]
    kinds = ["beam", "beam", "truss", "damper", "shell", "shell", "shell"]
    project = {
        "sections": [{"tag": i} for i in (1, 2, 3)],
        "structure_groups": {"FVD bay": [4]},
        "elements": [
            {
                "tag": i,
                "group": role,
                "sec": 3 if i == 7 else 2 if i >= 5 else 1,
                "kind": kinds[i - 1],
            }
            for i, role in enumerate(roles, 1)
        ],
    }
    evidence = {
        "element_assignments": [
            {"studio_element": i, "source_object": str(i)} for i in range(1, 8)
        ]
    }
    groups.assign(project, evidence, {"6"})
    assert project["structure_groups"]["06 Coupling beams"] == [6]
    assert project["structure_groups"]["05 Shear walls"] == [5]
    assert project["structure_groups"]["04 FVD"] == [4]
    assert project["structure_groups"]["FVD bay"] == [4]
    assert project["elements"][5]["sec"] != project["elements"][4]["sec"]
    assert sum(evidence["member_group_counts"].values()) == 7


def test_symmetric_column_bound_in_tension():
    limit = 0.87 * 500 * 0.04 * 1100**2 / 1000
    assert check.tension_bound(limit, 0, 0, 1100) == pytest.approx(1)
    assert check.tension_bound(17892, 505, -3177, 1100) > 1
    assert check.tension_bound(17892, 3177, 505, 1100, 550) > 1
    assert check.tension_bound(-4000, 0, 0, 1100) == 0
    with pytest.raises(ValueError):
        check.tension_bound(float("nan"), 0, 0, 1100)


def test_side_steel_cannot_turn_a_shear_failure_into_a_pass():
    curve, _ = check.side_trial()
    mr = float(check.rc.moment_capacity(curve, 0))
    assert 4378 < mr < 4500
    row = check.beam_detail(check.rc.Face(10, 36, 2), mr, 5.375, 0, 0, 0, 32)
    assert row["sway_kN"] == pytest.approx(2.8 * mr / 5.375)
    assert row["capacity_shear"] == "FLAG"
    assert row["tail_mm"] == 432 and row["straight_mm"] == 1296
