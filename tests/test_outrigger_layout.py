"""Check truss layout geometry, immutable inputs and shared GUI dispatch."""

from copy import deepcopy
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.model.outrigger_layout import layout_name, plan_layout


@pytest.fixture
def template():
    nodes = []
    elements = []
    for level in range(26):
        for i, x in enumerate((0., 6., 12.)):
            tag = level * 10 + i + 1
            nodes.append(dict(opensees_node_tag=tag, etabs_storey_number=level,
                              etabs_point_name=str(tag), coordinates_m=[x, 0., level * 4.]))
            if level:
                elements.append(dict(etabs_object=str(tag), category="COLUMN", dimension="line_2_node",
                                     element_tag=tag, storey_number=level, node_tags=[tag - 10, tag]))
    roles = {"CO1": "CO", "BT1": "BT", "CT1": "CT"}
    for index, (name, level, ends) in enumerate((
            ("CO1", 13, [121, 132]), ("BT1", 13, [122, 133]), ("CT1", 25, [241, 252]))):
        elements.append(dict(etabs_object=name, category="BRACE", dimension="line_2_node",
                             element_tag=300 + index, storey_number=level, node_tags=ends))
    return {"node_map": nodes, "elements": elements}, {"display_member_roles": roles}


def test_replicates_selected_levels_without_creating_nodes_or_duplication(template):
    topology, config = template
    original = deepcopy(topology)
    plan, removed, added, roles = plan_layout(topology, config, [3, 13, 23, 3], belt=True)
    assert topology == original
    assert removed == {"CT1"}
    assert plan["node_map"] == topology["node_map"]
    assert [row["node_tags"] for _, _, row in added] == [[21, 32], [22, 33], [221, 232], [222, 233]]
    assert list(roles.values()).count("CO") == 3
    assert list(roles.values()).count("BT") == 3
    assert len({row["element_tag"] for row in plan["elements"]}) == len(plan["elements"])


@pytest.mark.parametrize("level", [3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23])
def test_all_requested_storeys_are_selectable_and_cap_is_independent(template, level):
    _, removed, added, roles = plan_layout(*template, [level], cap=True)
    assert set(roles.values()) == {"CO", "CT"}
    assert "BT1" in removed
    assert all(row["storey_number"] == level for _, _, row in added)
    assert ("CO1" in roles) == (level == 13)


def test_baseline_removes_trusses_but_keeps_columns(template):
    plan, removed, added, roles = plan_layout(*template, [])
    assert removed == {"CO1", "BT1", "CT1"}
    assert not added and not roles
    assert len(plan["elements"]) == 75


def test_area_can_share_the_id_of_a_classified_truss(tmp_path, template):
    from components.model.id_audit import export_id_audit

    topology, config = template
    topology["elements"].append(dict(etabs_object="CO1", category="SHEAR WALL", dimension="area_polygon",
                                     element_tag=400, storey_number=13, node_tags=[121, 122, 132, 131]))
    (tmp_path / "OpenSees_Element_Connectivity.json").write_text(json.dumps(topology), encoding="utf-8")
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text(json.dumps(config), encoding="utf-8")
    export_id_audit(tmp_path)
    assert (tmp_path / "OpenSees_ID_and_Support_Audit.xlsx").is_file()


def test_missing_attached_joint_or_duplicate_is_a_blocker(template):
    topology, config = template
    topology["elements"].append(dict(etabs_object="overlap", category="BEAM", dimension="line_2_node",
                                     element_tag=400, storey_number=3, node_tags=[21, 32]))
    with pytest.raises(ValueError, match="conflicts with overlap"):
        plan_layout(topology, config, [3])
    topology["elements"].pop()
    next(n for n in topology["node_map"] if n["opensees_node_tag"] == 32)["coordinates_m"][0] += .1
    with pytest.raises(ValueError, match="one connected joint"):
        plan_layout(topology, config, [3])


@pytest.mark.parametrize("storeys,belt,cap,damped,want", [
    ([], False, False, False, "M0"), ([13], False, False, False, "M1"),
    ([13], False, False, True, "M2"), ([13], True, False, False, "M3"),
    ([13], True, False, True, "M4"), ([13], True, True, False, "M5"),
    ([13], True, True, True, "M6"), ([13], False, True, False, "Custom"),
])
def test_presets_match_existing_study_labels(storeys, belt, cap, damped, want):
    assert layout_name(storeys, belt, cap, damped) == want


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_studios_open_the_same_outrigger_controls(monkeypatch, tmp_path, edition):
    from components.ui import opensees_studio_module as converter
    from components.ui import opensees_studio_native as native
    from components.ui import opensees_studio_outrigger as gui

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)
    launch = Mock()
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(QMessageBox=Mock()))
    monkeypatch.setattr(native, "load_case", lambda _: case)
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    assert native._ANALYSIS_ACTIONS[gui.ACTION] == gui.LABEL
    native._open_gui_stage(Mock(), case, SimpleNamespace(current=lambda: True), gui.ACTION, edition=edition)
    assert launch.call_args.args[0][-2:] == ["--stage", gui.ACTION]
    parent, open_layout = Mock(), Mock()
    monkeypatch.setattr(gui, "open_layout", open_layout)
    converter._launch_analysis(parent, case, gui.ACTION)
    open_layout.assert_called_once_with(parent, case)


def test_belt_can_sit_at_a_subset_of_outrigger_storeys(template):
    _, removed, added, roles = plan_layout(*template, [3, 13, 23], belt_storeys=[13, 23])
    belts = sorted(row["storey_number"] for _, role, row in added if role == "BT")
    assert belts == [23]  # Storey 13 keeps its source belt; only Storey 23 is new
    assert list(roles.values()).count("BT") == 2
    assert list(roles.values()).count("CO") == 3
    assert "BT1" not in removed


def test_belt_removal_at_a_storey_drops_the_source_belt(template):
    _, removed, _, roles = plan_layout(*template, [13, 15], belt_storeys=[15])
    assert "BT1" in removed
    assert list(roles.values()).count("BT") == 1


def test_belt_storeys_must_be_selected_outrigger_storeys(template):
    with pytest.raises(ValueError, match="selected outrigger storeys"):
        plan_layout(*template, [13], belt_storeys=[15])
    with pytest.raises(ValueError, match="selected outrigger storeys"):
        plan_layout(*template, [], belt_storeys=[13])


def test_cap_add_and_remove_are_independent_of_belt(template):
    _, removed, _, roles = plan_layout(*template, [13], belt_storeys=[13], cap=True)
    assert "CT1" not in removed and "CT" in roles.values()
    _, removed, _, roles = plan_layout(*template, [13], belt_storeys=[13], cap=False)
    assert "CT1" in removed and "CT" not in roles.values()


def test_partial_belt_is_a_custom_layout():
    assert layout_name([13, 15], True, False, False, belt_storeys=[13]) == "Custom"
    assert layout_name([13, 15], False, False, False, belt_storeys=[13, 15]) == "M3"
    assert layout_name([13], False, True, True, belt_storeys=[13]) == "M6"
