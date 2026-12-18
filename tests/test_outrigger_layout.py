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


def test_outrigger_moves_to_one_storey_without_creating_nodes_or_duplication(template):
    topology, config = template
    original = deepcopy(topology)
    plan, removed, added, roles = plan_layout(topology, config, [23], belt=True)
    assert topology == original
    assert removed == {"CO1", "BT1", "CT1"}  # source Storey 13 trusses leave; cap not requested
    assert plan["node_map"] == topology["node_map"]
    assert [row["node_tags"] for _, _, row in added] == [[221, 232], [222, 233]]
    assert list(roles.values()).count("CO") == 1 and list(roles.values()).count("BT") == 1
    assert len({row["element_tag"] for row in plan["elements"]}) == len(plan["elements"])


def test_outrigger_cannot_exist_at_two_storeys(template):
    with pytest.raises(ValueError, match="one storey at a time"):
        plan_layout(*template, [3, 13])


@pytest.mark.parametrize("level", [3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23])
def test_every_storey_is_a_move_target_and_cap_is_independent(template, level):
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


def test_belt_moves_with_the_outrigger_or_is_removed(template):
    _, removed, added, roles = plan_layout(*template, [15], belt_storeys=[15])
    assert {role for _, role, _ in added} == {"CO", "BT"} and {"CO1", "BT1"} <= removed
    _, removed, _, roles = plan_layout(*template, [13], belt=False)
    assert "BT1" in removed and "BT" not in roles.values()


def test_belt_storey_must_be_the_outrigger_storey(template):
    with pytest.raises(ValueError, match="selected outrigger storeys"):
        plan_layout(*template, [13], belt_storeys=[15])
    with pytest.raises(ValueError, match="selected outrigger storeys"):
        plan_layout(*template, [], belt_storeys=[13])


def test_cap_add_and_remove_are_independent_of_belt(template):
    _, removed, _, roles = plan_layout(*template, [13], belt_storeys=[13], cap=True)
    assert "CT1" not in removed and "CT" in roles.values()
    _, removed, _, roles = plan_layout(*template, [13], belt_storeys=[13], cap=False)
    assert "CT1" in removed and "CT" not in roles.values()


def test_belt_storey_labels_follow_the_single_outrigger_storey():
    assert layout_name([15], False, False, False, belt_storeys=[15]) == "M3"
    assert layout_name([13], False, True, True, belt_storeys=[13]) == "M6"


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_studios_open_the_same_wall_set_controls(monkeypatch, tmp_path, edition):
    from components.ui import opensees_studio_module as converter
    from components.ui import opensees_studio_native as native
    from components.ui import opensees_studio_wall_sets as gui

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)
    launch = Mock()
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(QMessageBox=Mock()))
    monkeypatch.setattr(native, "load_case", lambda _: case)
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    assert native._ANALYSIS_ACTIONS[gui.ACTION] == gui.LABEL
    native._open_gui_stage(Mock(), case, SimpleNamespace(current=lambda: True), gui.ACTION, edition=edition)
    assert launch.call_args.args[0][-2:] == ["--stage", gui.ACTION]
    parent, open_sets = Mock(), Mock()
    monkeypatch.setattr(gui, "open_sets", open_sets)
    converter._launch_analysis(parent, case, gui.ACTION)
    open_sets.assert_called_once_with(parent, case)


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_studios_open_the_same_analysis_sequence(monkeypatch, tmp_path, edition):
    from components.ui import opensees_studio_module as converter
    from components.ui import opensees_studio_native as native
    from components.ui import opensees_studio_sequence as gui

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)
    launch = Mock()
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(QMessageBox=Mock()))
    monkeypatch.setattr(native, "load_case", lambda _: case)
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    assert native._ANALYSIS_ACTIONS[gui.ACTION] == gui.LABEL
    native._open_gui_stage(Mock(), case, SimpleNamespace(current=lambda: True), gui.ACTION, edition=edition)
    assert launch.call_args.args[0][-2:] == ["--stage", gui.ACTION]
    parent, open_sequence = Mock(), Mock()
    monkeypatch.setattr(gui, "open_sequence", open_sequence)
    converter._launch_analysis(parent, case, gui.ACTION)
    open_sequence.assert_called_once_with(parent, case)


def test_nbc_coverage_register_is_registered_in_both_studios_and_the_main_gui():
    import inspect

    from components.ui import application, opensees_studio_module as converter, opensees_studio_native as native
    from components.ui import opensees_studio_nbc_coverage as gui

    assert native._ANALYSIS_ACTIONS[gui.ACTION] == gui.LABEL
    assert "stage == nbc_coverage_ui.ACTION" in inspect.getsource(converter._launch_analysis)
    assert '"NBC105_COVERAGE_REGISTER"' in inspect.getsource(application)
