"""Everyone works with the same sections: the shared list, the check of a model and of a whole study."""
import copy
import json

import pytest

from components.model import common_sections as common, damper_hosts
from components.model.outrigger_layout import CONFIG, LOADS, MODEL, PRESETS

E45 = 5000 * 45 ** .5 * 1e3
ROUND = "406.4*20 CHS"
AREA, INERTIA = .024278228026941916, .00045432139445552704            # round tube 406.4 x 20 mm
RIBBED = "350*350*16 SHS ribs 84*15"
RIBBED_INERTIA = .0005185421753333336    # tube 350 x 16 and four ribs of 84 x 15 mm


def _frame(tag, category, section, area, modulus=E45):
    props = dict(section=section, A=area, E=modulus)
    if "ribs" in section:
        props.update(ribs_m=[.084, .015], Iy=RIBBED_INERTIA, Iz=RIBBED_INERTIA, J=.000596155264)
    if section == ROUND:
        props.update(round_m=[.4064, .02], Iy=INERTIA, Iz=INERTIA, J=2 * INERTIA)
    return dict(object=str(tag), category=category, properties=props)


def _model(tube=(ROUND, AREA), plates=None):
    """One member of each type. The current building has two wall plates, every older study one."""
    plates = plates or ((common.PLATE,) if "ribs" in tube[0] else (common.PLATE, common.LOWER_PLATE))
    wall = dict(property="Wall 600", thickness=.6, E=E45)
    return dict(
        frames=[_frame(1, "COLUMN", "Col 1300*1300", 1.69), _frame(2, "COLUMN", "Col 1300*1300", 1.69),
                _frame(3, "BEAM", *next(iter(common.FRAMES["BEAM"].items()))), _frame(4, "BRACE", *tube, 2.1e8)],
        shells=[dict(object="5", category="SHEAR WALL", properties=dict(wall, steel_plate_m=common.PLATE)),
                dict(object="7", category="SHEAR WALL", properties=wall),                    # above a door, without a plate
                dict(object="6", category="FLOOR", properties=dict(wall, property="Slab 140", thickness=.14)),
                *(dict(object=str(8 + i), category="SHEAR WALL", properties=dict(wall, steel_plate_m=t)) for i, t in enumerate(plates[1:]))])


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
        assert common.differences(_model(old)) == [f"Steel braces: {old[0]} instead of {ROUND}"]


def test_the_common_brace_is_a_round_tube_without_ribs():
    assert common.ROUND_MM == (406.4, 20) and list(common.FRAMES["BRACE"]) == [ROUND]
    assert common.FRAMES["BRACE"][ROUND] == pytest.approx(AREA, rel=1e-9)


def test_the_thinner_tube_is_not_the_common_one():
    model = _model(("406.4*19.05 CHS", .023182))
    assert common.differences(model) == [f"Steel braces: 406.4*19.05 CHS instead of {ROUND}"]


def test_the_ribbed_study_is_former_and_still_known():
    old = _model((RIBBED, .026416))
    assert common.differences(old) == [f"Steel braces: {RIBBED} instead of {ROUND}", "Steel plates in the walls: 36 mm instead of 36 mm and 55 mm"]
    assert common.differences(old, former=True) == []
    assert common.differences(_model(plates=(common.PLATE,)), former=True) == [f"Steel braces: {ROUND} instead of {RIBBED}"]
    older = _model(("350*350*16 SHS ribs 90*14", .026416))
    older["frames"][3]["properties"].update(ribs_m=[.09, .014], Iy=.0005220590453333335, Iz=.0005220590453333335)
    assert common.differences(older, former=True) == [f"Steel braces: 350*350*16 SHS ribs 90*14 instead of {RIBBED}"]


def test_the_former_brace_has_the_area_of_its_tube_and_ribs():
    from components.nonlinear_time_history.buckling_braces import rib_section
    assert common.FORMER_BRACE == {RIBBED: pytest.approx(.35 ** 2 - .318 ** 2 + rib_section(.35, (.084, .015))[0], rel=1e-9)}


def test_a_right_name_with_another_area_is_found():
    assert "0.02458" in common.differences(_model((ROUND, .024576)))[0]


def test_a_right_name_with_another_wall_is_found():
    model = _model()
    model["frames"][3]["properties"]["round_m"] = [.4064, .019]
    assert "different tube or inertia" in common.differences(model)[0]


def test_braces_replaced_by_dampers_do_not_count():
    old = _model(("400*400*20 SHS", .0304))
    assert common.differences(old, replaced=["4"]) == []
    assert common.differences(old)


@pytest.mark.parametrize("part, key, value, word", [
    (0, "thickness", .5, "Walls and coupling beams: 500 mm instead of 600 mm"),
    (0, "steel_plate_m", .02, "Steel plates in the walls: 20 mm and 55 mm instead of 36 mm and 55 mm"),
    (0, "steel_plate_m", None, "Steel plates in the walls: 55 mm instead of 36 mm and 55 mm"),
    (1, "steel_plate_m", .02, "Steel plates in the walls: 20 mm and 36 mm and 55 mm instead of 36 mm and 55 mm"),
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
            # With one column size a swap is invisible. Move two column identities.
            model["frames"][0]["object"] = "99"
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
    ribbed = _study(tmp_path / "ribbed", lambda n, m: m.update(_model((RIBBED, .026416))))
    assert retained_fvd.study_layout(layout_of(ribbed, "M1"))["braces"] == 1, "the study before stays open in full"
    old = _study(tmp_path / "old", lambda n, m: m["shells"][1]["properties"].update(thickness=.2))
    assert retained_fvd.study_layout(layout_of(old, "M1")) is None


def test_the_shared_study_refuses_old_sections(tmp_path):
    from components.ui import opensees_studio_run_all as ui
    new = _study(tmp_path / "new")
    assert ui.linear_study(new)[0] == new.resolve()
    old = _study(tmp_path / "old", lambda name, model: model.update(_model(("400*400*16 SHS", .024576))))
    with pytest.raises(ValueError, match="400.400.16 SHS instead of 406.4.20 CHS.*" + common.CURRENT_STUDY):
        ui.linear_study(old)


def test_the_pinned_study_keeps_its_section_note(tmp_path, monkeypatch):
    from components.ui import opensees_studio_run_all as ui
    pin = tmp_path / "profile" / "linear-layouts.json"
    monkeypatch.setattr(ui, "_study_preference", lambda: pin)
    ui.remember_study(_study(tmp_path / "new"))
    assert json.loads(pin.read_bytes())["sections"] == common.SAME
    ui.remember_study(_study(tmp_path / "old", lambda n, m: m.update(_model(("400*400*16 SHS", .024576)))))
    assert json.loads(pin.read_bytes())["sections"].startswith("OLD SECTIONS")
    with pytest.raises(ValueError, match=common.CURRENT_STUDY):
        ui.linear_study()


def test_a_nonlinear_run_and_the_damper_sizing_refuse_an_old_building(tmp_path, monkeypatch):
    """Both stop before they write anything. The current building passes this check."""
    from types import SimpleNamespace

    from components.nonlinear_time_history import damped_outrigger as runner
    from components.sections import fvd_building_sizing as sizing
    from components.ui import opensees_studio_case, opensees_studio_inputs

    old = _study(tmp_path / "old", lambda n, m: m.update(_model((RIBBED, .026416))))
    new = _study(tmp_path / "new")
    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: SimpleNamespace(root=root, config_path=root / CONFIG, can_launch_analyses=True, model_sha256="a"))
    monkeypatch.setattr(opensees_studio_inputs, "_linked_motions", lambda case: [])
    before = sorted(tmp_path.rglob("*"))
    with pytest.raises(ValueError, match="M1 is not the current building.*" + common.CURRENT_STUDY):
        runner.run(old / "M1", dict(event="Kobe"))
    with pytest.raises(ValueError, match="registered Kobe pair"):
        runner.run(new / "M1", dict(event="Kobe"))
    with pytest.raises(ValueError, match=common.CURRENT_STUDY):
        sizing.run(old)
    assert sorted(tmp_path.rglob("*")) == before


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


def test_the_round_tube_cannot_be_replaced_by_similar_area_or_stale_inertia():
    assert common.differences(_model(("350*350*20 SHS", .0264)))
    for bad in (dict(round_m=[.4, .02]), dict(Iy=.0004), dict(J=.0007)):
        model = _model()
        model["frames"][-1]["properties"].update(bad)
        assert common.differences(model)


ARCHIVE_READERS = {"slab550_setup.py", "net550_screen.py", "slab_transfer_550.py",
                   "chs406.py", "chs457_coupling.py", "chs457_end.py", "chs457_history.py", "chs457_hooks.py", "chs457_report.py", "chs457_split.py",
                   "chs457_export.py", "chs406_compare.py", "chs406_isolation.py", "chs406_thickness.py", "p28_force_alignment.py", "p28_material_card.py", "p28_move_report.py", "p28_r84_review.py", "p28_panel.py",
                   # Codex's checks of the closed study with 480 mm beams and 28 mm plates. They say nothing about the current building.
                   "net20_beam_options.py", "net20_plate.py", "net20_slab.py", "net20_slab_control.py"}


def test_no_new_module_starts_from_an_older_study():
    """New code takes ``CURRENT_STUDY``. The listed modules read closed studies and the list may only become shorter."""
    import re
    from pathlib import Path

    folder = Path(common.__file__).parents[1]
    found = {path.name for path in folder.rglob("*.py")
             if any(name != common.CURRENT_STUDY for name in re.findall(r"Common\d{3}_[A-Z]+\d\w*", path.read_text(encoding="utf-8")))}
    assert found <= ARCHIVE_READERS, f"Use common_sections.CURRENT_STUDY in {sorted(found - ARCHIVE_READERS)}"

def test_uniform_beams_columns_and_accessible_roof():
    assert common.CURRENT_STUDY == "OutriggerBeamsT3" and common.FORMER_STUDY == "Depth650_4000"
    assert common.FRAMES["BEAM"]["Beam 1100*1150"] == pytest.approx(1.265)
    assert common.FRAMES["COLUMN"] == {"Col 1300*1300": 1.69}
    assert common.FRAMES["BEAM"]["Beam 650*1050"] == pytest.approx(.6825)
    assert common.REBAR_MPA == 550
    p = _model()
    p["nodes"] = {"1": [0, 0, 99.6], "2": [0, 0, 95.8]}
    p["unfactored_patterns"] = {"Live": {"2": [0, 0, -46080]}, "Roof Live": {"1": [0, 0, -720]}}
    assert common.differences(p) == []
    for load, value in (("Roof Live", {"1": [0, 0, -1920]}), ("Live", {"1": [0, 0, -46080]})):
        other = copy.deepcopy(p)
        other["unfactored_patterns"][load] = value
        assert "Roof" in common.differences(other)[0]
    del p["unfactored_patterns"]["Roof Live"]
    assert "Roof" in common.differences(p)[0]


def test_connection_weights_are_attached_once():
    from components.model.assembly import _connection_weights

    data = dict(layout="M1", studs=[["pier", 1, 10.0]], studs_kN=10.,
                receiver=[["shoe", 1, 12.0]], receiver_kN=12., side_elevation_m=2.91, head_elevation_m=2.455)
    config = {"connection_weights": data, "outrigger_layout": {"variant": "M1"},
              "mass_factors": {"Self Weight": 1}, "gravity_factors": {"Self Weight": 1}}
    assert _connection_weights({}, [1]) == []
    assert _connection_weights(config, ["1"]) == [("studs", "pier", 1, 10.), ("receiver", "shoe", 1, 12.)]
    for patch in (dict(layout="M2"), dict(side_elevation_m=1.345), dict(head_elevation_m=1.345),
                  dict(studs=data["studs"] * 2, studs_kN=20.),
                  dict(studs_kN=11.), dict(receiver=[["shoe", 2, 12.]]),
                  dict(receiver=[["shoe", 1, float("nan")]]), dict(studs=[["pier", 1, -1.]])):
        with pytest.raises(ValueError):
            _connection_weights(dict(config, connection_weights={**data, **patch}), [1])
    with pytest.raises(ValueError):
        _connection_weights(dict(config, mass_factors={"Self Weight": 0}), [1])


def test_hardware_masses_do_not_mix_across_u800_layouts(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "_compared", lambda folder: ([], {"beam": "800"}))
    for name in PRESETS:
        folder = tmp_path / name
        folder.mkdir()
        payload = {"roof_trial": {"reinforcement_trial_MPa": 550},
                   "connection_weights": dict(layout=name, studs=[["pier", 1, 1.]],
                                              side_elevation_m=2.91, head_elevation_m=2.455,
                                              receiver=[] if name == "M0" else [["seat", 1, 10.]])}
        (folder / CONFIG).write_text(json.dumps(payload), encoding="utf8")
    assert all(r["status"] == common.SAME for r in common.study(tmp_path))
    (tmp_path / "M4" / CONFIG).write_text("{}", encoding="utf8")
    assert [r["layout"] for r in common.study(tmp_path) if r["status"] != common.SAME] == ["M4"]


def test_member4000_is_an_explicit_scope_and_never_a_legacy_default():
    model = _model(plates=(common.PLATE,))
    model["frames"][2]["properties"].update(section="Beam 800*1050", A=.84)
    model["diaphragms"] = [{"master_xyz": [12, 9, 4*i]} for i in range(1, 26)]
    model["nodes"] = {"1": [0, 0, 96], "2": [0, 0, 100]}
    model["unfactored_patterns"] = {"Live": {"1": [0, 0, -46080]}, "Roof Live": {"2": [0, 0, -720]}}
    assert common.differences(model)
    assert not common.differences(model, study="Member4000")
    model["nodes"]["2"][2] = 95
    assert common.differences(model, study="Member4000")
    model["nodes"]["2"][2] = 100
    model["diaphragms"][11]["master_xyz"][2] = 45.6
    assert common.differences(model, study="Member4000")


def test_member4000_rejects_stale_mass_and_cross_study_mixing(tmp_path):
    path = tmp_path / "M0"
    path.mkdir()
    config = dict(member_scope=dict(study="Member4000", layout="M0", hardware_mass=False),
                  roof_trial=dict(reinforcement_trial_MPa=550),
                  core_trial=dict(storey_height_m=4., resize=dict(beam_m=[.8, 1.05])))
    (path / CONFIG).write_text(json.dumps(config))
    assert common._mass_basis(path) == "Member4000"
    config["connection_weights"] = {}
    (path / CONFIG).write_text(json.dumps(config))
    with pytest.raises(ValueError):
        common._mass_basis(path)


def test_u900_rejects_old_sections_height_and_inertia_even_when_the_name_matches():
    model = _model(plates=(common.PLATE,))
    model["diaphragms"] = [dict(master_xyz=[12., 9., 4.*i]) for i in range(1, 26)]
    beam = model["frames"][2]
    beam.update(physical_width_m=.9, physical_depth_m=1.05)
    beam["properties"].update(A=.945, section="Beam 900*1050", Iy=.9*1.05**3/12, Iz=1.05*.9**3/12)
    assert not common.differences(model, study="U900_4000")
    beam["properties"]["Iy"] *= 8/9
    assert "inertia" in str(common.differences(model, study="U900_4000"))
    beam["properties"]["Iy"] *= 9/8
    model["diaphragms"][9]["master_xyz"][2] = 38.
    assert "levels" in str(common.differences(model, study="U900_4000"))
    model["diaphragms"][9]["master_xyz"][2] = 40.
    beam["properties"].update(section="Beam 800*1050", A=.84)
    assert common.differences(model, study="U900_4000")


def test_u900_rejects_legacy_geometry_and_steel_even_with_current_marker(tmp_path):
    path = tmp_path / "M3"
    path.mkdir()
    cfg = dict(member_scope=dict(study="U900_4000", layout="M3", hardware_mass=False),
               roof_trial=dict(reinforcement_trial_MPa=550, roof_live_kPa=1.5),
               core_trial=dict(storey_height_m=4., columns_mm=[1300, 1300], wall_plate_mm=36.,
                               resize=dict(beam_m=[.9, 1.05], slab_m=.14)))
    (path / CONFIG).write_text(json.dumps(cfg))
    assert common._mass_basis(path) == "U900_4000"
    for group, key, value in (("roof_trial","reinforcement_trial_MPa",500),
                              ("core_trial","wall_plate_mm",28), ("core_trial","columns_mm",[1100,1250]),
                              ("core_trial","storey_height_m",3.8), ("core_trial","resize",dict(beam_m=[.8,1.05],slab_m=.14)),
                              ("member_scope","hardware_mass",True)):
        bad = copy.deepcopy(cfg)
        bad[group][key] = value
        (path / CONFIG).write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            common._mass_basis(path)


def test_u900_lintel_grade_is_automatic_and_explicit_stale_override_is_rejected(tmp_path, monkeypatch):
    from components.model.lintel_beam_hinge import _lintel_grade

    monkeypatch.delenv("OPENSEES_LINTEL_FY_MPA", raising=False)
    assert _lintel_grade({}, None) == 500.
    (tmp_path / CONFIG).write_text(json.dumps(dict(member_scope=dict(study=common.CURRENT_STUDY),
                                                  roof_trial=dict(reinforcement_trial_MPa=550))))
    assert _lintel_grade({}, tmp_path) == 550.
    assert _lintel_grade(_model(), None) == 550.
    monkeypatch.setenv("OPENSEES_LINTEL_FY_MPA", "500")
    with pytest.raises(ValueError, match="Fe550"):
        _lintel_grade(_model(), tmp_path)


def test_u900_never_falls_back_to_archived_lintel_demand(tmp_path):
    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan

    (tmp_path / CONFIG).write_text(json.dumps(dict(member_scope=dict(study=common.CURRENT_STUDY))))
    with pytest.raises(ValueError, match="explicit current OpenSees"):
        lintel_beam_hinge_plan(_model(), "TBI", model_dir=tmp_path)


def test_selective_schedule_is_exact_for_every_object_and_rejects_wrong_map():
    widths = {str(i): 650 for i in range(750)}
    widths["7"] = 850
    cfg = dict(beam_widths_mm=widths,
               frame_property_overrides={"7": dict(assigned_section="Beam 850*1050", width_m=.85, depth_m=1.05)})
    assert common._widths(cfg) == widths
    for key, replacement in [("7", 900), ("10", 651), ("11", 700), ("11", True)]:
        bad = copy.deepcopy(cfg)
        bad["beam_widths_mm"][key] = replacement
        with pytest.raises(ValueError):
            common._widths(bad)
    del widths["14"]
    with pytest.raises(ValueError):
        common._widths(cfg)


def test_transfer_width_is_bounded_by_actual_depth_and_heights_are_explicit():
    assert [(i,h) for i,h in enumerate(common.STOREY_MM,1) if h != 4000] == [(13,3800),(25,3800)]
    assert sum(common.STOREY_MM) == 99600
    widths = {str(i):650 for i in range(750)}
    widths["288"] = 1100
    cfg = dict(member_scope={"study": common.CURRENT_STUDY}, beam_widths_mm=widths,
               frame_property_overrides={"288":dict(assigned_section="Beam 1100*1150",width_m=1.1,depth_m=1.15)})
    for ds in (None, {}, dict.fromkeys(widths,1050)):
        cfg["beam_depths_mm"] = ds
        with pytest.raises(ValueError,match="width <= depth"):
            common._widths(cfg)
    cfg["beam_depths_mm"]["288"] = 1150
    assert common._widths(cfg) == widths


def test_trial_3_has_these_beams_and_plates_in_every_storey():
    beams = {k: common.beam_schedule(k) for k in range(1, 26)}
    assert all(sum(row.values()) == 30 for row in beams.values())
    assert beams[1] == beams[11] == {(650, 1050): 30} and beams[14] == beams[24] == {(650, 950): 30}
    assert beams[12] == {(650, 1050): 10, (950, 1150): 20} and beams[13] == {(950, 1150): 30}
    assert beams[25] == {(650, 1050): 2, (950, 1150): 28}
    total = {size: sum(row.get(size, 0) for row in beams.values()) for size in (common.MAIN_BEAM, common.UPPER_BEAM, common.WIDE_BEAM)}
    assert total == {(650, 1050): 342, (650, 950): 330, (950, 1150): 78}
    assert list(common.COMMON_BEAMS) == ["Beam 650*1050", "Beam 650*950", "Beam 950*1150"]
    assert common.plate_schedule() == (.055,) * 5 + (.036,) * 20
    assert set(common.plate_schedule(common.FORMER_STUDY)) == {.036}


def _whole_building():
    """Beams and wall plates of all 25 storeys, with the element counts of the saved models."""
    wall = dict(thickness=.6, E=E45)
    nodes, frames, shells, objects, z = {}, [], [], {}, 0.
    for k, height in enumerate(common.STOREY_MM, 1):
        low, z = z, z + height / 1000
        for n, at in ((1, low), (2, z)):
            nodes[str(10 * k + n)] = [float(n), 0., at]
        for (w, d), count in common.beam_schedule(k).items():
            for _ in range(count):
                frames.append(dict(object=str(len(frames)), category="BEAM", nodes=[10 * k + 2, 10 * k + 2], properties=dict(section=f"Beam {w}*{d}")))
        plate = common.plate_schedule()[k - 1]
        for i in range(128):
            name = f"W{k}-{i % 11}"                    # 11 wall objects with a plate in every storey
            shells.append(dict(object=name, category="SHEAR WALL", nodes=[10 * k + 1, 10 * k + 2], properties=dict(wall, steel_plate_m=plate)))
            objects[name] = 1e3 * plate
    shells += [dict(object="D", category="SHEAR WALL", nodes=[11, 12], properties=wall)] * 200
    shells += [dict(object="F", category="FLOOR", nodes=[12, 12], properties=dict(wall, thickness=.14))] * 7000
    cfg = dict(member_scope=dict(study=common.CURRENT_STUDY), storey_heights_mm=list(common.STOREY_MM),
               core_trial=dict(plate_schedule_mm=[55] * 5 + [36] * 20, plate_by_object_mm=objects))
    return dict(nodes=nodes, frames=frames, shells=shells), cfg


def test_a_beam_or_plate_in_the_wrong_storey_is_refused():
    model, cfg = _whole_building()
    common._check_storeys(model, cfg)
    assert len(cfg["core_trial"]["plate_by_object_mm"]) == 275
    wrong = copy.deepcopy(model)
    a, b = (next(f for f in wrong["frames"] if f["properties"]["section"] == size) for size in ("Beam 650*1050", "Beam 650*950"))
    a["properties"], b["properties"] = b["properties"], a["properties"]          # the numbers of each size stay the same
    with pytest.raises(ValueError, match="storeys 14 to 24"):
        common._check_storeys(wrong, cfg)
    wrong = copy.deepcopy(model)
    thick, thin = (next(s for s in wrong["shells"] if s["properties"].get("steel_plate_m") == t) for t in (.055, .036))
    thick["properties"], thin["properties"] = thin["properties"], thick["properties"]
    with pytest.raises(ValueError, match="disagrees with storey"):
        common._check_storeys(wrong, cfg)


def test_trial_3_is_current_and_the_schedule_before_it_is_for_review_only(tmp_path, monkeypatch):
    def config(name, study, **trial):
        return dict(member_scope=dict(study=study, layout=name, hardware_mass=False),
                    roof_trial=dict(reinforcement_trial_MPa=550, roof_live_kPa=1.5), storey_heights_mm=list(common.STOREY_MM),
                    core_trial=dict(dict(storey_height_m=4., columns_mm=[1300, 1300], wall_plate_mm=36., resize=dict(beam_m=[.65, 1.05], slab_m=.14)), **trial))

    folder = tmp_path / "M3"
    folder.mkdir()
    monkeypatch.setattr(common, "_widths", lambda cfg: None)
    lower = dict(plate_schedule_mm=[55] * 5 + [36] * 20)
    for study, trial in ((common.CURRENT_STUDY, lower), (common.FORMER_STUDY, {})):
        (folder / CONFIG).write_text(json.dumps(config("M3", study, **trial)))
        assert common._mass_basis(folder) == study
    (folder / CONFIG).write_text(json.dumps(config("M3", common.CURRENT_STUDY)))
    with pytest.raises(ValueError, match="55 mm in storeys 1 to 5"):
        common._mass_basis(folder)
    assert common.FORMER_STUDY in common.REVIEW_ONLY and common.CURRENT_STUDY not in common.REVIEW_ONLY
    old = _model(plates=(common.PLATE,))
    assert common.differences(old, study=common.FORMER_STUDY) == [] and common.differences(old)


def test_a_depth_of_950_mm_belongs_to_trial_3_only():
    widths = {str(i): 650 for i in range(750)}
    cfg = dict(member_scope={"study": common.CURRENT_STUDY}, beam_widths_mm=widths, beam_depths_mm=dict.fromkeys(widths, 1050),
               frame_property_overrides={"9": dict(assigned_section="Beam 650*950", width_m=.65, depth_m=.95)})
    cfg["beam_depths_mm"]["9"] = 950
    assert common._widths(cfg) == widths
    cfg["member_scope"]["study"] = common.FORMER_STUDY
    with pytest.raises(ValueError, match="width <= depth"):
        common._widths(cfg)


def test_the_shared_runner_sends_trial_3_to_its_own_program(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from components.nonlinear_time_history import damped_outrigger as runner
    from components.ui import opensees_studio_case, opensees_studio_inputs

    path = tmp_path / CONFIG
    path.write_text(json.dumps(dict(member_scope=dict(study=common.CURRENT_STUDY))))
    monkeypatch.setattr(common, "require_current", lambda root: None)
    monkeypatch.setattr(opensees_studio_case, "load_case", lambda root: SimpleNamespace(root=root, config_path=path, can_launch_analyses=True, model_sha256="a"))
    monkeypatch.setattr(opensees_studio_inputs, "_linked_motions", lambda case: [])
    with pytest.raises(ValueError, match="REVIEW57"):
        runner.run(tmp_path, dict(event="Kobe"))
