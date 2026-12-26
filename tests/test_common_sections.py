"""Everyone works with the same sections: the shared list, the check of a model and of a whole study."""
import copy
import json

import pytest

from components.model import common_sections as common, damper_hosts
from components.model.outrigger_layout import CONFIG, LOADS, MODEL, PRESETS

E45 = 5000 * 45 ** .5 * 1e3
INERTIA = .0005185421753333336           # tube 350 x 16 and four ribs of 84 x 15 mm


def _frame(tag, category, section, area, modulus=E45):
    props = dict(section=section, A=area, E=modulus)
    if "ribs" in section:
        props.update(ribs_m=[.084, .015], Iy=INERTIA, Iz=INERTIA, J=.000596155264)
    return dict(object=str(tag), category=category, properties=props)


def _model(tube=("350*350*16 SHS ribs 84*15", .026416)):
    wall = dict(property="Wall 600", thickness=.6, E=E45)
    return dict(
        frames=[_frame(1, "COLUMN", "Col 1100*1100", 1.21), _frame(2, "COLUMN", "Col 1250*1250", 1.5625),
                _frame(3, "BEAM", "Beam 480*1000", .48), _frame(4, "BRACE", *tube, 2.1e8)],
        shells=[dict(object="5", category="SHEAR WALL", properties=dict(wall, steel_plate_m=common.PLATE)),
                dict(object="7", category="SHEAR WALL", properties=wall),                    # above a door, without a plate
                dict(object="6", category="FLOOR", properties=dict(wall, property="Slab 140", thickness=.14))])


def _study(root, change=None):
    for name in PRESETS:
        (root / name).mkdir(parents=True)
        model = _model()
        if change:
            change(name, model)
        (root / name / MODEL).write_text(json.dumps(model))
        (root / name / LOADS).write_text("{}")
        (root / name / CONFIG).write_text(json.dumps(dict(outrigger_layout=dict(
            variant=name, source_sha256={CONFIG: "a", LOADS: "b"}))))
    return root


def test_the_current_sections_have_no_difference():
    assert common.differences(_model()) == []


def test_an_older_brace_tube_is_named_with_the_current_one():
    for old in (("400*400*16 SHS", .024576), ("350*350*20 SHS", .0264)):
        assert common.differences(_model(old)) == [f"Steel braces: {old[0]} instead of 350*350*16 SHS ribs 84*15"]


def test_the_area_of_the_brace_is_the_tube_with_its_four_ribs():
    from components.nonlinear_time_history.buckling_braces import rib_section
    (area,) = common.FRAMES["BRACE"].values()
    assert area == pytest.approx(.35 ** 2 - .318 ** 2 + rib_section(.35, (.084, .015))[0], rel=1e-9)


def test_the_former_ribs_have_the_same_area_and_are_still_found():
    model = _model(("350*350*16 SHS ribs 90*14", .026416))
    model["frames"][3]["properties"].update(ribs_m=[.09, .014], Iy=.0005220590453333335, Iz=.0005220590453333335)
    assert common.differences(model) == ["Steel braces: 350*350*16 SHS ribs 90*14 instead of 350*350*16 SHS ribs 84*15"]


def test_the_common_rib_is_written_once():
    assert common.RIBS_MM == (84, 15) and list(common.FRAMES["BRACE"]) == ["350*350*16 SHS ribs 84*15"]


def test_a_right_name_with_another_area_is_found():
    assert "0.02458" in common.differences(_model(("350*350*16 SHS ribs 84*15", .024576)))[0]


def test_braces_replaced_by_dampers_do_not_count():
    old = _model(("400*400*20 SHS", .0304))
    assert common.differences(old, replaced=["4"]) == []
    assert common.differences(old)


@pytest.mark.parametrize("part, key, value, word", [
    (0, "thickness", .5, "Walls and coupling beams: 500 mm instead of 600 mm"),
    (0, "steel_plate_m", .02, "Steel plates in the walls: 20 mm instead of 28 mm"),
    (0, "steel_plate_m", None, "Steel plates in the walls: none instead of 28 mm"),
    (1, "steel_plate_m", .02, "Steel plates in the walls: 20 mm and 28 mm instead of 28 mm"),
    (2, "thickness", .15, "Floor slab: 150 mm instead of 140 mm"),
    (0, "E", 5000 * 60 ** .5 * 1e3, "Concrete: M60 instead of M45")])
def test_shell_thickness_and_concrete_are_compared(part, key, value, word):
    model = copy.deepcopy(_model())
    model["shells"][part]["properties"][key] = value
    assert common.differences(model) == [word]


def test_damper_values_are_compared():
    card = dict(common.DAMPER)
    assert common.differences(_model(), dampers=[card]) == []
    assert common.differences(_model(), dampers=[dict(card, Cd=5471)]) == ["Dampers: Cd 5471 instead of 5200"]


def test_a_study_reports_every_layout_and_columns_that_change_place(tmp_path):
    assert {r["status"] for r in common.study(_study(tmp_path / "same"))} == {common.SAME}

    def swap(name, model):
        if name == "M3":
            model["frames"][0]["properties"], model["frames"][1]["properties"] = (
                model["frames"][1]["properties"], model["frames"][0]["properties"])
    rows = {r["layout"]: r for r in common.study(_study(tmp_path / "moved", swap))}
    assert rows["M0"]["status"] == common.SAME and rows["M3"]["status"] == common.DIFFERENT
    assert "2 beams or columns" in rows["M3"]["differences"]


def test_replaced_braces_come_from_the_saved_damper_review(tmp_path):
    root = _study(tmp_path, lambda name, model: name == "M2" and model.update(_model(("400*400*20 SHS", .0304))))
    assert {r["layout"] for r in common.study(root) if r["status"] == common.DIFFERENT} == {"M2"}
    from components.shared.file_hashing import sha256_file
    path = damper_hosts.review_path(root / "M2", sha256_file(root / "M2" / MODEL))
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(dict(proposed=[dict(source_frame="4", parameters=common.DAMPER)])))
    assert {r["status"] for r in common.study(root)} == {common.SAME}


def test_a_layout_with_the_current_sections_gets_the_studio_groups_and_scripts(tmp_path):
    """Its identity and member counts come from the saved layout. Another study gets none, and archived results stay with their own study."""
    from types import SimpleNamespace

    from components.sections import retained_fvd
    from components.shared.file_hashing import sha256_file

    def layout_of(root, name, **config):
        folder = root / name
        saved = json.loads((folder / CONFIG).read_text())
        saved["outrigger_layout"].update(damped=name == "M2")
        (folder / CONFIG).write_text(json.dumps(dict(saved, elastic_wall_edge_plan={"any": 1}, **config)))
        case = SimpleNamespace(root=folder, model_sha256=sha256_file(folder / MODEL), config_sha256=sha256_file(folder / CONFIG),
                               config_path=folder / CONFIG, payload=json.loads((folder / MODEL).read_text()))
        return case

    root = _study(tmp_path / "new")
    steel = layout_of(root, "M1")
    row = retained_fvd.study_layout(steel)
    assert (row["layout"], row["braces"], row["legs"]) == ("M1", 1, 0) and row["model"] == steel.model_sha256
    assert row["loads"] == sha256_file(root / "M1" / LOADS) and retained_fvd.selection(steel) is None
    damped = layout_of(root, "M2")
    assert retained_fvd.study_layout(damped) is None, "a damped layout needs its damper review first"
    review = damper_hosts.review_path(root / "M2", damped.model_sha256)
    review.parent.mkdir(parents=True)
    review.write_text(json.dumps(dict(identity=dict(model_sha256=damped.model_sha256, config_sha256=damped.config_sha256),
                                      proposed=[dict(source_frame="4", parameters=common.DAMPER)])))
    row = retained_fvd.study_layout(damped)
    assert (row["braces"], row["legs"]) == (0, 1), "a damper takes the place of its brace"
    old = _study(tmp_path / "old", lambda n, m: m["shells"][1]["properties"].update(thickness=.2))
    assert retained_fvd.study_layout(layout_of(old, "M1")) is None


def test_the_shared_study_warns_about_old_sections_and_keeps_working(tmp_path, capsys):
    from components.ui import opensees_studio_run_all as ui
    ui.linear_study(_study(tmp_path / "new"))
    assert "[SECTIONS]" not in capsys.readouterr().out
    old = _study(tmp_path / "old", lambda name, model: model.update(_model(("400*400*16 SHS", .024576))))
    assert ui.linear_study(old)[0] == old.resolve()
    assert "400*400*16 SHS instead of 350*350*16 SHS ribs 84*15" in capsys.readouterr().out


def test_the_pinned_study_keeps_its_section_note(tmp_path, monkeypatch):
    from components.ui import opensees_studio_run_all as ui
    pin = tmp_path / "profile" / "linear-layouts.json"
    monkeypatch.setattr(ui, "_study_preference", lambda: pin)
    ui.remember_study(_study(tmp_path / "new"))
    assert json.loads(pin.read_bytes())["sections"] == common.SAME
    ui.remember_study(_study(tmp_path / "old", lambda n, m: m.update(_model(("400*400*16 SHS", .024576)))))
    assert json.loads(pin.read_bytes())["sections"].startswith("OLD SECTIONS")
    assert ui.linear_study()[0] == (tmp_path / "old").resolve()


def test_command_line_exit_code(tmp_path, capsys):
    assert common.main([str(_study(tmp_path / "new"))]) == 0
    assert common.main([str(_study(tmp_path / "old", lambda n, m: m["shells"][1]["properties"].update(thickness=.2)))]) == 1
    assert "200 mm" in capsys.readouterr().out


def test_a_model_that_cannot_be_compared_is_named_and_stops_nothing(tmp_path):
    assert "could not be compared" in common.case_differences(tmp_path)[0]


def test_a_study_with_a_missing_model_still_gets_a_note(tmp_path):
    root = _study(tmp_path / "new")
    next((root / "M3").glob("OpenSees_Complete_Model_Data_V118.json")).unlink()
    rows = {r["layout"]: r for r in common.study(root)}
    assert "could not be compared" in rows["M3"]["differences"] and rows["M4"]["status"] == common.SAME
    assert "M3: The sections could not be compared" in common.note(root)
    assert common.main([str(root)]) == 1


def test_ribbed_tube_cannot_be_replaced_by_similar_area_or_stale_inertia():
    assert common.differences(_model(("350*350*20 SHS", .0264)))
    for bad in (dict(ribs_m=[.1, .014]), dict(Iy=.0004), dict(J=.0007)):
        model = _model()
        model["frames"][-1]["properties"].update(bad)
        assert common.differences(model)
