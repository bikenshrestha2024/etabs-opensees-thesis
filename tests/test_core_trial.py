"""Core section and applicability checks for linear research runs."""
import json

import pytest

from components.model.core_review import vertical_screen
from components.model.core_trial import sections
from components.model.outrigger_layout import CONFIG
from components.model.run_all_checks import study_site_values
from components.nbc105.linear_combination_schedule import build_schedule
from components.nbc105.reinforcement_design import core_limits


def test_exported_tube_keeps_native_rounded_properties():
    from components.model.assembly import _frame_property
    section = "350*350*16 SHS"
    row = dict(assigned_section=section, section_type="tube", width_m=.35, depth_m=.35,
               tube_flange_thickness_m=.016, tube_web_thickness_m=.016,
               E_kN_m2=210e6, G_kN_m2=80.77e6, weight_per_volume=76.973)
    props = dict(A=.020918184213, Iy=.000384953387, Iz=.000384953387, J=.000610542716)
    actual = _frame_property(row, {section: props})
    assert all(actual[key] == v for key, v in props.items())
    assert actual["A"] != _frame_property(row)["A"]
    with pytest.raises(ValueError):
        _frame_property(row, {section: dict(props, J=0.)})


def test_inner_jamb_preserves_brace_apex_and_plate_area():
    from components.model.core_trial import inner_jamb_x, narrow_mesh
    assert [inner_jamb_x(i) for i in (6, 8, 9, 10, 12, 14, 15, 16, 18)] == [
        6, 8, 9, 9.5, 12, 14.5, 15, 16, 18]
    nodes, shells = {}, []
    for level in range(25):
        for lo, hi in ((0, 10), (10, 24)):
            tags = list(range(len(nodes), len(nodes) + 4))
            nodes.update(zip(tags, [[lo, 0, level], [hi, 0, level], [hi, 20, level], [lo, 20, level]]))
            shells.append(dict(category="FLOOR", nodes=tags))
    narrow_mesh(nodes, shells, 1.5)
    assert [s["area"] for s in shells[:2]] == [190., 290.]
    with pytest.raises(ValueError, match="floor area"):
        narrow_mesh(nodes, shells[:-1], 1.5)
    with pytest.raises(ValueError, match="1.5 m"):
        narrow_mesh(nodes, shells, 1.25)


def test_opening_positions_are_paired_without_doubling_beam_counts():
    from components.model.core_review import _physical_members
    assert _physical_members({"beams": [{"beam": 353}, {"beam": 353, "reason": "over"}, {"beam": 353}]},
                             "beams") == {"353": True}
    assert _physical_members({"coupling_beams": [{"beam": "X6_Z9.5_gap8-9.5"}]},
                             "coupling_beams") == {"X6_Z9.5_gap8-10": False}
    assert _physical_members({"walls": [{"pier": "X6_Z0-2.3_X9.5-14.5"}]},
                             "walls") == {"X6_Z0-2.3_X10-14": False}


def test_opening_review_counts_adjoining_member_once():
    from components.model.core_review import _opening_flags
    rows = [dict(layout="M3", family="BEAM", member=1, method=m, result="FLAG")
            for m in ("ESM", "MRSM")]
    assert _opening_flags(rows, "M3", "BEAM") == ({"1"}, {"1"})
    with pytest.raises(ValueError, match="Unmatched"):
        _opening_flags(rows[:1], "M3", "BEAM")
    with pytest.raises(ValueError, match="Invalid"):
        _opening_flags(rows + rows[:1], "M3", "BEAM")


def test_chevron_moves_only_steel_to_a_real_continuous_beam():
    from components.model.outrigger_layout import invert_steel
    from components.model.assembly import _basis
    import math

    nodes = {1: [0, 0, 0], 2: [6, 0, 0], 3: [0, 0, 3.8], 4: [6, 0, 3.8], 5: [3, 0, 3.8]}
    legs = [dict(category="BRACE", object=str(i), nodes=pair, hinged_brace=True)
            for i, pair in enumerate(([1, 4], [3, 2]))]
    arms = [dict(category="BEAM", object="B", nodes=pair) for pair in ([3, 5], [5, 4])]
    roles = {"0": "CO", "1": "CO"}
    assert invert_steel(nodes, legs + arms, roles, True, _basis) == []
    assert legs[0]["nodes"] == [1, 4]
    import copy
    lower = copy.deepcopy(legs)
    nodes[6] = [3, 0, 0]
    bottom = [dict(category="BEAM", object="B2", nodes=pair) for pair in ([1, 6], [6, 2])]
    assert len(invert_steel(nodes, lower + bottom, roles, False, _basis, lower=True)) == 2
    assert [leg["nodes"] for leg in lower] == [[6, 4], [3, 6]]
    assert all(leg["brace_layout"] == "V" for leg in lower)
    with pytest.raises(ValueError):
        invert_steel(nodes, legs + arms[:1], roles, False, _basis)
    with pytest.raises(ValueError):
        invert_steel(nodes, legs[:1] + arms, roles, False, _basis)
    assert len(invert_steel(nodes, legs + arms, roles, False, _basis)) == 2
    assert [leg["nodes"] for leg in legs] == [[1, 5], [5, 2]]
    assert all(leg["end"] == pytest.approx(math.hypot(3, 3.8)) for leg in legs)


def test_width_trial_only_changes_two_moved_legs():
    from components.model.outrigger_layout import resize_chevrons
    from components.model.assembly import _frame_property

    props = dict(assigned_section="400*400*20 SHS", section_type="tube", width_m=.4, depth_m=.4,
                 tube_web_thickness_m=.02, tube_flange_thickness_m=.02,
                 E_kN_m2=2.1e8, G_kN_m2=8e7, weight_per_volume=77.)
    frames = [dict(object=n, properties=_frame_property(props), physical_width_m=.4, physical_depth_m=.4)
              for n in ("1", "2", "host")]
    for f in frames[:2]:
        f["brace_layout"] = "Inverted V"
    rows = {f["object"]: props.copy() for f in frames}
    resize_chevrons(frames, rows, 450, _frame_property)
    assert [f["properties"]["A"] for f in frames] == pytest.approx([.0344, .0344, .0304])
    assert rows["host"] == props
    assert frames[0]["physical_depth_m"] == .45
    with pytest.raises(ValueError):
        resize_chevrons(frames, rows, 700, _frame_property)


def test_ribs_go_on_the_steel_braces_only_and_not_on_the_steel_behind_a_damper():
    from components.model.outrigger_layout import resize_chevrons
    from components.model.assembly import _frame_property
    from components.nonlinear_time_history.buckling_braces import rib_section

    props = dict(assigned_section="400*400*20 SHS", section_type="tube", width_m=.4, depth_m=.4, tube_web_thickness_m=.02,
                 tube_flange_thickness_m=.02, E_kN_m2=2e8, G_kN_m2=8e7, weight_per_volume=77.)
    frames = [dict(object=n, category=c, properties=_frame_property(props), physical_width_m=.4, physical_depth_m=.4)
              for n, c in (("1", "BRACE"), ("host", "BRACE"), ("beam", "BEAM"))]
    frames[0]["brace_layout"] = "Inverted V"
    rows = {f["object"]: props.copy() for f in frames}
    resize_chevrons(frames, rows, 350, _frame_property, wall_mm=20, ribs_mm=(100, 12))
    p, (area, inertia) = frames[0]["properties"], rib_section(.35, (.1, .012))
    assert p["A"] == pytest.approx(.0264 + area) and p["Iy"] == p["Iz"] == pytest.approx((.35 ** 4 - .31 ** 4) / 12 + inertia)
    assert p["section"] == rows["1"]["assigned_section"] == "350*350*20 SHS ribs 100*12" and p["ribs_m"] == [.1, .012]
    assert frames[0]["physical_width_m"] == .35
    for at, name in ((1, "host"), (2, "beam")):
        assert rows[name] == props and "ribs_m" not in frames[at]["properties"]
    with pytest.raises(ValueError, match="rib"):
        resize_chevrons([dict(object="1", brace_layout="V")], {"1": props.copy()}, 350, _frame_property, wall_mm=20, ribs_mm=(100, 0))


def test_the_exported_350_tube_is_rebuilt_only_when_it_gets_ribs():
    """The plain 350 x 16 mm tube keeps the rounded section of the export. With ribs it is a new section like every other tube."""
    from components.model.outrigger_layout import keeps_exported_tube

    plain = dict(steel_width_mm=350, steel_wall_mm=16)
    assert keeps_exported_tube(plain) and not keeps_exported_tube(dict(plain, steel_rib_mm=[100, 14]))
    assert not keeps_exported_tube(dict(steel_width_mm=350, steel_wall_mm=20)) and not keeps_exported_tube({})


def test_every_brace_type_takes_the_same_tube_and_the_damper_host_keeps_its_own():
    """X, V and inverted V are compared with one tube size. The brace behind a damper is not resized."""
    from components.model.outrigger_layout import invert_steel, resize_chevrons
    from components.model.assembly import _basis, _frame_property

    nodes = {1: [0, 0, 0], 2: [6, 0, 0], 3: [0, 0, 3.8], 4: [6, 0, 3.8]}
    legs = [dict(category="BRACE", object=str(i), nodes=pair, hinged_brace=True) for i, pair in enumerate(([1, 4], [3, 2]))]
    roles = {"0": "CO", "1": "CO"}
    assert invert_steel(nodes, legs, roles, True, _basis, crossed=True) == [] and "brace_layout" not in legs[0]
    assert len(invert_steel(nodes, legs, roles, False, _basis, crossed=True)) == 2
    assert [leg["nodes"] for leg in legs] == [[1, 4], [3, 2]] and {leg["brace_layout"] for leg in legs} == {"X"}
    props = dict(assigned_section="400*400*20 SHS", section_type="tube", width_m=.4, depth_m=.4, tube_web_thickness_m=.02,
                 tube_flange_thickness_m=.02, E_kN_m2=2.1e8, G_kN_m2=8e7, weight_per_volume=77.)
    host = dict(object="2", category="BRACE")
    resize_chevrons([*legs, host], {"0": props.copy(), "1": props.copy()}, 350, _frame_property,
                     wall_mm=16, ribs_mm=(90, 14))
    assert "properties" not in host
    section = legs[0]["properties"]
    assert section["A"] == pytest.approx(.026416)
    assert section["Iy"] == section["Iz"] == pytest.approx(.0005220590453333335)
    assert section["J"] == pytest.approx(.000596155264)
    assert section["ribs_m"] == [.09, .014]
    rows = {"0": props.copy(), "1": props.copy()}
    resize_chevrons(legs, rows, 350, _frame_property, wall_mm=16)
    assert legs[0]["properties"]["A"] == pytest.approx(.35 ** 2 - .318 ** 2) and rows["1"]["assigned_section"] == "350*350*16 SHS"
    with pytest.raises(ValueError):
        resize_chevrons(legs, {"0": props.copy(), "1": props.copy()}, 450, _frame_property, wall_mm=5)


def test_single_factor_studies_keep_control_basis():
    from components.model.core_trial import m3_factor
    for factor in ("columns", "column-control", "braces", "coupling", "transfer"):
        walls, transfer = m3_factor(factor, [.6] * 4, .6, .15, False, True)
        assert walls[:3] == [.6] * 3
        assert walls[3] == (.5 if factor == "coupling" else .6)
        assert transfer == (.7 if factor == "transfer" else .6)
        with pytest.raises(ValueError):
            m3_factor(factor, [.6] * 4, .6, .15, True, True)


def test_x_brace_lower_limit_is_strict_upper_inclusive():
    from components.model.core_review import brace_screen
    assert brace_screen(31.2, 345., pattern="Inverted V")["screen"] == "WITHIN"
    assert brace_screen(31.2, 345., pattern="V")["screen"] == "WITHIN"
    assert brace_screen(151., 320., pattern="Inverted V")["screen"] == "OUTSIDE"
    with pytest.raises(ValueError):
        brace_screen(31.2, 345., pattern="Unverified")
    assert brace_screen(100., 320.)["X_screen"] == "OUTSIDE"
    assert brace_screen(150., 320.)["X_screen"] == "WITHIN"
    assert brace_screen(151., 320.)["X_screen"] == "OUTSIDE"


def test_linear_references_link_the_verified_edition_and_literature(tmp_path):
    import csv
    from components.model.linear_layout_matrix import render, reference_rows

    entries = reference_rows()
    rows = {r["topic"]: r for r in entries}
    assert len(rows) == len(entries)
    assert rows["Sections · stiffness"]["table"] == "3-1"
    assert rows["Sections · stiffness"]["printed_pages"] == "18–19"
    assert rows["NBCDesign · openings"]["figure"] == "Annex A 5-1"
    assert rows["NBCDesign · wall"]["supplied_PDF"] == "99–100"
    assert rows["NBCDesign · wall"]["link"].endswith("#page=98")
    assert rows["Initial · P–Δ"]["clause_or_method"] == "§7.2(d)"
    assert rows["Direct · CQC"]["DOI"] == "10.1002/eqe.4290090207"
    assert all(r["authors"] and r["title"] for r in entries)
    page = render(tmp_path, {"Initial": [], "Combinations": []}).read_text(encoding="utf-8")
    assert 'id="References"' in page and "https://doi.org/10.1002/tal.413" in page
    with (tmp_path / "References.csv").open(encoding="utf-8-sig", newline="") as stream:
        assert list(csv.DictReader(stream)) == entries


def test_nbc_design_totals_require_all_seven_unique_layouts():
    from components.model.recorder_report import _nbc_summary
    rows = [dict(layout=f"M{i}", pier_geometry=100, pier_shear=int(i == 3), coupling_flagged=0)
            for i in range(7)]
    assert "700 pier geometry checks, 1 pier shear check and 0 coupling beams" in _nbc_summary(rows)
    assert "Rerun Design" in _nbc_summary(rows[:-1])
    assert "Rerun Design" in _nbc_summary(rows[:-1] + rows[:1])


def test_torsion_never_reduces_equilibrium_or_released_members():
    from components.model.wall_effective_stiffness import compatibility_candidates, torsion_trial
    beam = dict(category="BEAM", object="B", nodes=[1, 2],
                properties=dict(section="Beam 600*800", E=3e7, J=1.))
    data = dict(base_z_m=0, nodes={"1": [0, 0, 3.8], "2": [1, 0, 3.8]},
                frames=[beam, dict(category="COLUMN", nodes=[1, 3]), dict(category="COLUMN", nodes=[2, 4])],
                shells=[dict(category="FLOOR", nodes=ids) for ids in ([1, 2, 5, 6], [2, 1, 7, 8])])
    cfg = dict(core_trial=dict(fixed_footprint=True, compatibility_candidates=["B"], beam_shell_objects=["X"]))
    assert torsion_trial(cfg, data) == {"B": .1}
    enlarged = dict(core_trial=dict(cfg["core_trial"], resize={"beam_m": [.6, 1.05]}))
    beam["properties"]["section"] = "Beam 600*1050"
    with pytest.raises(ValueError, match="override"):
        torsion_trial(enlarged, data)
    enlarged["section_overrides"] = {"Beam 600*800": dict(
        width_m=.6, depth_m=1.05, assigned_section="Beam 600*1050")}
    assert torsion_trial(enlarged, data) == {"B": .1}
    beam["properties"]["section"] = "Beam 600*800"
    with pytest.raises(ValueError, match="candidate"):
        torsion_trial(enlarged, data)
    beam["release_i"] = True
    assert not compatibility_candidates(data)
    beam["release_i"] = False
    data["shells"].append(dict(category="SHEAR WALL", nodes=[1, 3, 9, 10]))
    with pytest.raises(ValueError):
        torsion_trial(cfg, data)

def test_enlarged_frame_keeps_releases_axis_and_material():
    from components.model.core_trial import _same_frame
    original = dict(nodes=[7, 8], release_i=False, physical_width_m=.6, physical_depth_m=.8,
                    properties=dict(section="Beam 600*800", A=.48, Iy=.02, Iz=.01, J=.03, E=32, G=13, weight=25))
    new = dict(original, physical_width_m=.7, physical_depth_m=1.05,
               properties=dict(original["properties"], section="Beam 700*1050", A=.735, Iy=.06, Iz=.03, J=.06))
    assert _same_frame(original, new, True)
    assert not _same_frame(original, new, False)
    assert not _same_frame(original, dict(new, release_i=True), True)
    assert not _same_frame(original, dict(new, nodes=[8, 7]), True)
    assert not _same_frame(original, dict(new, properties=dict(new["properties"], weight=26)), True)


def test_common_columns_reach_the_model_without_touching_beams_or_braces():
    from components.model.core_trial import _same_frame, column_trial
    trial = column_trial([1250, 1400])
    assert trial == {"Col 1100*1100": ("Col 1250*1250", 1.25, 1.25), "Col 1250*1250": ("Col 1400*1400", 1.4, 1.4)}
    column = dict(nodes=[7, 8], physical_width_m=1.1, physical_depth_m=1.1,
                  properties=dict(section="Col 1100*1100", A=1.21, Iy=.12, Iz=.12, J=.2, E=32, G=13, weight=25))
    larger = dict(column, physical_width_m=1.25, physical_depth_m=1.25,
                  properties=dict(column["properties"], section="Col 1250*1250", A=1.5625, Iy=.2, Iz=.2, J=.34))
    assert _same_frame(column, larger, True, sizes=trial)
    assert not _same_frame(column, column, True, sizes=trial)
    beam = dict(column, properties=dict(column["properties"], section="Beam 480*1000"))
    assert _same_frame(beam, beam, True, sizes=trial)


@pytest.mark.parametrize("pair", ([1000, 1400], [1250, 1200], [1255, 1400], [1250, 1650], [1400, 1300]))
def test_common_columns_refuse_smaller_odd_or_reversed_sizes(pair):
    from components.model.core_trial import column_trial
    with pytest.raises(ValueError):
        column_trial(pair)


def test_beams_of_the_outrigger_floors_keep_600_by_800():
    from components.model.core_trial import _same_frame, floor_beams
    nodes = {"1": [0, 0, 41.8], "2": [6, 0, 41.8], "3": [0, 0, 45.6], "4": [6, 0, 45.6], "5": [0, 0, 49.4], "6": [6, 0, 49.4]}
    beam = lambda name, a, b, kind="BEAM": dict(category=kind, object=name, nodes=[a, b], properties=dict(section="Beam 600*800"))
    model = dict(nodes=nodes, frames=[beam("a", 1, 2), beam("b", 3, 4), beam("c", 5, 6), beam("d", 3, 5, "COLUMN")])
    assert floor_beams(model, (45.6, 49.4)) == ["b", "c"]
    with pytest.raises(ValueError):
        floor_beams(model, (45.6, 50.))
    kept = model["frames"][1]
    assert _same_frame(kept, kept, False, True, kept={"b"}) and not _same_frame(kept, kept, False, True)


def test_600_control_reports_geometry_independently_from_shear():
    from components.model.core_trial import resize_plan
    plan = resize_plan([.6] * 4, .6, .15, False)
    assert plan["beam_m"] == [.6, .8] and "600 mm" in plan["review"]
    ratio = core_limits(fck=45, width=600, depth=2000, force=1000, axial_min=-5)
    assert ratio["is_shear_use"] < 1 and ratio["core_flags"] == "WALL_LENGTH_TO_THICKNESS_LT_4"
    for sizes in ([.5, .75, .7, .6], [.6, .75, .6, .6], [.5, .4, .6, .5]):
        with pytest.raises(ValueError):
            resize_plan(sizes, .6, .15, False)
    with pytest.raises(ValueError):
        resize_plan([.6] * 4, .6, .10, False)


def test_sizing_rows_do_not_mix_layouts_or_geometry_and_shear(tmp_path):
    from components.model.core_review import _sizing_row
    from components.model.outrigger_layout import MODEL
    case = tmp_path / "M5"
    case.mkdir()
    (case / MODEL).write_text("{}")
    (case / CONFIG).write_text(json.dumps({"core_trial": {"widths_m": [.6]*4, "transfer_y_m": .6}}))
    item = dict(layout="M5", member="wall", kind="PIER", is_shear_use=.9,
                core_flags="WALL_LENGTH_TO_THICKNESS_LT_4")
    piers = [dict(item, member=f"P{i}") for i in range(225)]
    beams = [dict(item, member=f"B{i}", kind="COUPLING_BEAM", is_shear_use=1.2, core_flags="") for i in range(100)]
    other = [dict(item, layout="M4", is_shear_use=9.)]
    row = _sizing_row(tmp_path, {"Core": other + piers + beams})
    assert (row["short_piers"], row["pier_over"], row["coupling_over"]) == (225, 0, 100)
    assert row["pier_peak"] == .9 and row["wall_mm"] == "600 / 600 / 600 / 600"
    with pytest.raises(ValueError, match="Incomplete"):
        _sizing_row(tmp_path, {"Core": piers + beams[:-1] + other})


def test_section_delta_rejects_wrong_distribution_even_if_total_matches():
    from components.model.core_review import check_nodal_change
    def model(a, b):
        ledger = {"Self Weight": {"1": [0, 0, -a*9.81], "2": [0, 0, -b*9.81]}}
        return dict(nodal_mass={"1": a, "2": b}, gravity=ledger, unfactored_patterns=ledger)
    change = {"1": 9.81, "2": -9.81}
    assert check_nodal_change(model(2, 2), model(3, 1), change) == 0
    with pytest.raises(ValueError, match="Nodal mass"):
        check_nodal_change(model(2, 2), model(1, 3), change)
    bad = model(3, 1)
    bad["gravity"] = model(1, 3)["gravity"]
    with pytest.raises(ValueError, match="Nodal load"):
        check_nodal_change(model(2, 2), bad, change)


def test_equal_area_beam_keeps_mass_and_releases():
    from components.model.core_trial import _same_frame
    a = dict(nodes=[3, 8], release_i=False, physical_width_m=.6, physical_depth_m=.8,
             properties=dict(section="Beam 600*800", A=.48, Iy=.0256, Iz=.0144, J=.03, E=32, G=13, weight=25))
    b = dict(a, physical_width_m=.48, physical_depth_m=1.,
             properties=dict(a["properties"], section="Beam 480*1000", Iy=.04, Iz=.48**3 / 12, J=.02))
    assert _same_frame(a, b, False, True)
    assert not _same_frame(a, dict(b, release_i=True), False, True)
    assert not _same_frame(a, dict(b, properties=dict(b["properties"], A=.5)), False, True)


def test_end_pier_geometry_and_tension_are_independent():
    values = dict(fck=45, width=600, depth=2000, force=2200)
    old = core_limits(**values, axial_min=100)
    assert old["core_flags"] == "WALL_LENGTH_TO_THICKNESS_LT_4"
    assert old["is_limit_MPa"] == 4
    values["width"] = 500
    revised = core_limits(**values, axial_min=-1)
    # NBC 105 Annex A decides. The IS 16700 limit is a side reference.
    assert revised["core_flags"] == ""
    assert revised["reference_flags"] == "IS_16700_8_5_8_SHEAR"
    assert old["reference_flags"] == ""
    assert revised["is_limit_MPa"] == 2
    assert revised["is_shear_MPa"] == 2.75
    assert revised["is_min_width_at_fixed_V_mm"] == 687.5


def test_header_factor_only_reaches_node_derived_openings(monkeypatch):
    from components.model.wall_effective_stiffness import header_trial
    from components.nonlinear_time_history import wall_boundary_mapping

    data = {"shells": [{"object": str(i)} for i in range(101)]}
    layout = dict(openings=[dict(header_shell_indices=[i]) for i in range(100)],
                  piers=[dict(source_shell_indices=[100])])
    monkeypatch.setattr(wall_boundary_mapping, "node_derived_pier_layout", lambda *_: layout)
    ids = sorted(str(i) for i in range(100))
    cfg = dict(core_trial=dict(beam_shell_objects=ids, fixed_footprint=True))
    assert not header_trial({}, data, "ULS", "hash")
    assert header_trial(cfg, data, "ULS", "hash") == dict.fromkeys(ids, .35)
    assert header_trial(cfg, data, "SLS", "hash") == dict.fromkeys(ids, .70)
    ids[0] = "100"
    with pytest.raises(ValueError, match="headers"):
        header_trial(cfg, data, "ULS", "hash")


def guided(factor, nx=2, nz=1, reverse=False, thickness=.5):
    ops = pytest.importorskip("openseespy.opensees")
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.section("ElasticMembranePlateSection", 1, 33541020.*factor, .2, thickness, 0.)
    def node(i, j):
        return 1 + i + (nx+1)*j
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for i in range(nx+1):
        for j in range(nz+1):
            n = node(i,j)
            ops.node(n, 2.*i/nx, 0., 1.5*j/nz)
            if i==0:
                ops.fix(n,1,1,1,1,1,1)
            elif i==nx:
                ops.fix(n,1,1,0,1,1,1)
                ops.sp(n,3,.001)
    for i in range(nx):
        for j in range(nz):
            a,b=(i+1,i) if reverse else (i,i+1)
            ops.element("ShellMITC4",1+i+nx*j,node(a,j),node(b,j),node(b,j+1),node(a,j+1),1)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.algorithm("Linear")
    ops.integrator("LoadControl",1.)
    ops.analysis("Static")
    assert ops.analyze(1)==0
    ops.reactions()
    k=[sum(ops.nodeReaction(node(i,j),3) for j in range(nz+1))/.001 for i in (0,nx)]
    assert k[0]==pytest.approx(-k[1])
    ops.wipe()
    return k[1]


@pytest.mark.parametrize("factor", [.35, .70])
def test_r90_guided_shell_refinement(factor):
    # [REF docs/source/components/model/r90_wall_mesh.py.md]
    base = guided(factor, thickness=.6)
    for nx, nz, ratio in [(2, 4, .96305), (8, 6, .73736), (16, 12, .71475), (32, 24, .70761)]:
        k = guided(factor, nx, nz, reverse=True, thickness=.6)
        assert k / base == pytest.approx(ratio, abs=1e-5)


def test_guided_shell_in_both_directions():
    from components.model.wall_effective_stiffness import guided_factor
    for reverse in (False, True):
        assert guided(guided_factor(), reverse=reverse) == pytest.approx(583724.9337, rel=1e-7)
    assert guided(.35) > guided(.35, 8, 4)


def test_guided_mesh_rejects_split_or_stretched_panel():
    from components.model.wall_effective_stiffness import check_guided_geometry
    data = {"nodes": {str(i+1): [i%3, 0., 1.5*(i//3)] for i in range(6)},
            "shells": [dict(object="1", nodes=tags, properties=dict(nu=.2, thickness=.5, material="M45"))
                       for tags in ([1,2,5,4], [2,3,6,5])]}
    check_guided_geometry(data, [0,1], set())
    with pytest.raises(ValueError):
        check_guided_geometry(data, [0,1], {frozenset([1,2,5,4])})
    data["nodes"]["5"][0] = .9
    with pytest.raises(ValueError):
        check_guided_geometry(data, [0,1], set())


def test_matched_changes_include_new_excess_and_governing_case():
    from components.model.core_review import compare_members, shear_summary

    a = dict(layout="M2", kind="PIER", member="pier", D_or_length_mm=2000., width_mm=500.,
             is_shear_use=.8, V_kN=2560., is_limit_MPa=4., case="X", required_drop_pct=0.)
    b = dict(a, is_shear_use=1.25, V_kN=2000., is_limit_MPa=2., case="Y", required_drop_pct=20.)
    row, = compare_members([a], [b])
    resized, = compare_members([a], [dict(b, width_mm=600.)], resized=True)
    assert (resized["old_width_mm"], resized["new_width_mm"]) == (500., 600.)
    with pytest.raises(ValueError):
        compare_members([a], [dict(b, D_or_length_mm=3000.)], resized=True)
    assert (row["change"], row["delta_kN"], row["new_case"]) == ("NEW EXCESS", -560., "Y")
    assert compare_members([b], [a])[0]["change"] == "BELOW AFTER"
    stats, = shear_summary([row, dict(compare_members([b], [a])[0], member="other")])
    assert stats["new_excess"] == stats["below_after"] == 1
    assert stats["old_over"] == stats["new_over"] == 1
    assert stats["governing_member"] == "pier"
    for broken in ([a, a], [], [dict(a, width_mm=750.)], [dict(a, layout="M4")]):
        with pytest.raises(ValueError):
            compare_members([a], broken)


def test_shared_locations_distinguish_layout_counts_and_missing_results():
    from components.model.core_review import location_summary
    a = dict(kind="PIER", member="one", old_use=2., new_use=1., new_case="X", drop_needed_pct=0.)
    inputs = [dict(a, layout=f"M{i}") for i in range(7)]
    inputs[5].update(new_use=1.25, drop_needed_pct=20.)
    row, = location_summary(inputs)
    assert row["old_over"] == 7 and row["new_over"] == 1
    assert row["over_layouts"] == row["governing_layout"] == "M5"
    for broken in (inputs[:-1], inputs + inputs[:1], inputs[:-1]+[dict(inputs[-1],member="other")]):
        with pytest.raises(ValueError):
            list(location_summary(broken))


def test_anchorage_bound_is_separate_from_width_fit():
    from components.model.core_review import diagonal_projection
    beam = dict(depth_m=1.5, span_m=2., anchorage_mm=1350., beam="B", diagonals_required=True,
                diagonal_bars=[16, 25], N_kN=200.)
    result = diagonal_projection(beam, 2000)
    assert result["centroid_from_edge_mm"] == pytest.approx(100.59, abs=.02)
    assert result["geometric_clash"] is False
    assert diagonal_projection(beam, 1000)["geometric_clash"]
    assert diagonal_projection(beam, 2000, 45)["geometric_clash"]
    assert diagonal_projection(dict(beam, anchorage_mm=None), 2000)["geometric_clash"] is None


def test_transfer_and_header_bounds():
    pier = core_limits(fck=45, width=600, depth=6000, force=12394.236, axial_min=10)
    assert pier["is_shear_MPa"] == pytest.approx(4.30355, abs=.00001)
    beam = core_limits(fck=45, width=600, depth=1500, force=3778.18)
    assert beam["is_limit_MPa"] == 2
    assert beam["is_min_width_at_fixed_V_mm"] == pytest.approx(1259.393, abs=.001)
    assert beam["is_shear_use"] > 2
    assert "LOWER_BOUND" in beam["is_basis"]
    with pytest.raises(ValueError):
        core_limits(fck=45, width=600, depth=6000, force=1, axial_min=float("nan"))


def test_geometry_and_joint_bounds_are_fixed_force_sensitivities():
    from components.model.core_review import fit_check

    member = dict(kind="PIER", V_kN=1600, is_limit_MPa=2, D_or_length_mm=2000)
    assert fit_check(member, None)["length_shortfall_at_ratio_4_mm"] == 0
    member.update(V_kN=1936)
    assert fit_check(member, None)["length_shortfall_at_ratio_4_mm"] == pytest.approx(200)
    member.update(kind="COUPLING_BEAM", V_kN=4306.393, D_or_length_mm=1500, width_mm=1600)
    assert not fit_check(member, None)
    seat = fit_check(member, [.5, .75, .7, 1.6])
    assert seat["no_spread_gross_MPa"] == pytest.approx(5.74186, abs=.00001)
    assert seat["no_spread_gross_over"]


def test_six_metre_x_basis_archived_even_with_saved_site(tmp_path):
    from components.model.run_all_checks import FOLDER, SITE
    cfg = {"outrigger_layout": {"variant": "M3"},
           "core_trial": {"widths_m": [.5, 1., .8, .5], "aw_m2": {"X": 12*(.2+(6/95)**2)}}}
    (tmp_path / CONFIG).write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="Archived"):
        study_site_values(tmp_path)
    (tmp_path / FOLDER).mkdir(parents=True)
    (tmp_path / FOLDER / SITE).write_text(json.dumps({"aw_x_m2": cfg["core_trial"]["aw_m2"]["X"]}))
    cfg["core_trial"]["aw_m2"]["X"] = 12*(.2+(12/95)**2)
    (tmp_path / CONFIG).write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="Archived"):
        study_site_values(tmp_path)


def test_trial_site_uses_recomputed_areas(tmp_path):
    (tmp_path / CONFIG).write_text(json.dumps({"outrigger_layout": {"variant": "M3"},
                                             "core_trial": {"aw_m2": {"X": 2.1, "Y": 2.3}}}))
    site = study_site_values(tmp_path)
    assert (site["aw_x_m2"], site["aw_y_m2"]) == (2.1, 2.3)


def door_layout(door, end_t):
    """First-storey piers of two 12 m X walls and three 6 m Y walls, plus one pier of the storey above."""
    piers, thickness = [], {}
    def add(name, start, end, t, z=0.):
        piers.append(dict(id=name, start_xy_m=start, end_xy_m=end, z_min_m=z, source_objects=[name]))
        thickness[name] = t
    for y in (6., 12.):
        for a, b, t in ((6., 10. - door, end_t), (10., 14., 1.), (14. + door, 18., end_t)):
            add(f"X{y:g}_{a:g}", [a, y], [b, y], t)
    for x in (6., 12., 18.):
        add(f"Y{x:g}", [x, 6.], [x, 12.], .8)
    add("X6_above", [6., 6.], [18., 6.], 1., 3.8)
    return dict(piers=piers), thickness


@pytest.mark.parametrize("door, end_t, net", [(2., .5, 12.), (1.5, .6, 14.)])
def test_wall_area_follows_the_door_width_and_the_whole_12_m_wall(door, end_t, net):
    from components.inputs.grouped_wall_aw import pier_wall_areas

    areas = pier_wall_areas(*door_layout(door, end_t), 95.)
    assert areas["X"] == pytest.approx(net * (.2 + (12 / 95) ** 2))
    assert areas["Y"] == pytest.approx(14.4 * (.2 + (6 / 95) ** 2))


def test_wall_area_refuses_a_pier_with_two_thicknesses():
    from components.inputs.grouped_wall_aw import pier_wall_areas

    layout, thickness = door_layout(2., .5)
    layout["piers"][0]["source_objects"].append("X6_10")
    with pytest.raises(ValueError, match="one thickness"):
        pier_wall_areas(layout, thickness, 95.)


def test_layout_studies_use_the_two_connected_12_m_walls(tmp_path):
    from components.model.outrigger_storey_sweep import WALL_AREA_M2
    from components.model.run_all_checks import FOLDER, SITE

    assert WALL_AREA_M2 == pytest.approx({"X": 2.073174515235457, "Y": 2.203080332409972})
    (tmp_path / CONFIG).write_text(json.dumps({"outrigger_layout": {"variant": "M3"}}))
    saved = tmp_path / FOLDER / SITE
    saved.parent.mkdir(parents=True)
    saved.write_text(json.dumps({"soil": "C", "aw_x_m2": 1.958293628808864, "aw_y_m2": 2.203080332409972}))
    assert study_site_values(tmp_path)["aw_x_m2"] == pytest.approx(2.073174515235457)
    saved.write_text(json.dumps({"soil": "C", "aw_x_m2": 2.5, "aw_y_m2": 2.3}))
    assert study_site_values(tmp_path)["aw_x_m2"] == 2.5


def test_section_trial_with_an_earlier_wall_area_is_refused():
    from components.model.run_all_checks import trial_wall_areas

    trial = {"aw_m2": {"X": 12 * (.2 + (12 / 95) ** 2), "Y": 14.4 * (.2 + (6 / 95) ** 2)}}
    assert trial_wall_areas(trial, *door_layout(2., .5), 95.) == trial["aw_m2"]
    trial["aw_m2"]["X"] = 12 * (.2 + (6 / 95) ** 2)
    with pytest.raises(ValueError, match="Rebuild this section trial"):
        trial_wall_areas(trial, *door_layout(2., .5), 95.)


def test_short_pier_refused_before_assembly(monkeypatch):
    monkeypatch.setattr("components.model.core_trial.node_derived_pier_layout",
                        lambda *_: dict(piers=[dict(id="X6", start_xy_m=[0, 0], end_xy_m=[2, 0],
                                                   source_shell_indices=[])], openings=[]))
    with pytest.raises(ValueError, match="short pier"):
        sections({"shells": []}, "digest", [.6, .8, .6, .6])


def test_segmented_long_beam_and_transfer_column():
    model = dict(nodes={"3": [20, 0, 0], "4": [20, 0, 4]}, shells=[], frames=[
        dict(category="BEAM", object="A", start=0, end=10, length=10, nodes=[1, 2]),
        dict(category="BEAM", object="A", start=10, end=20, length=10, nodes=[2, 3]),
        dict(category="COLUMN", nodes=[3, 4])])
    result = vertical_screen(model)
    assert result["long_objects"] == result["possible_transfer_nodes"] == result["possible_cantilevers"] == 1


def test_no_silent_exclusions():
    source = {"unfactored_patterns": {"Self Weight": {"1": [0, 0, -3]}}}
    settings = {"system": "parallel"}
    cfg = {"nbc105_linear_combinations": settings}
    def statuses():
        return {r["case"]: r["status"] for r in build_schedule(source, cfg, zoning=.35)}
    assert statuses()["ULS_GRAVITY_SNOW"] == "CONDITIONAL_SOURCE_LOAD"
    settings["excluded_additional_actions"] = {"snow": "Documented test basis"}
    assert statuses()["ULS_GRAVITY_SNOW"] == "NOT_APPLICABLE"
    assert statuses()["ULS_GRAVITY_EARTH"] == "CONDITIONAL_SOURCE_LOAD"
    assert "REVIEW_VERTICAL_APPLICABILITY" in statuses().values()
    settings["excluded_additional_actions"]["snow"] = ""
    with pytest.raises(ValueError):
        statuses()


def test_project_exclusions_preserve_all_numerical_rows(tmp_path):
    from components.nbc105.linear_combination_schedule import APPLICABILITY

    source = {"unfactored_patterns": {"Self Weight": {"1": [0, 0, -3]}}}
    cfg = {"nbc105_linear_combinations": {"system": "parallel"}}
    options = dict(model_sha256="m", model_config_sha256="c", review_root=tmp_path, zoning=.35)
    original = build_schedule(source, cfg, **options)
    path = tmp_path / APPLICABILITY
    path.parent.mkdir()
    record = dict(model_sha256="m", model_config_sha256="c",
                  not_applicable={name: "Dated site decision" for name in ("snow", "static liquid", "earth pressure", "vertical")})
    path.write_text(json.dumps(record))
    reviewed = build_schedule(source, cfg, **options)
    assert len(reviewed) == len(original) == 56
    assert sum(r["status"] == "NOT_APPLICABLE" for r in reviewed) == 7
    assert [r for r in reviewed if r["status"] != "NOT_APPLICABLE"] == [
        r for r in original if r["status"] in ("REQUIRES_RESPONSE_BASIS", "STATIC_LOADS_BOUND")]
    with pytest.raises(ValueError, match="different export"):
        build_schedule(source, cfg, **dict(options, model_sha256="wrong"))
    cfg["nbc105_linear_combinations"]["vertical_applicable"] = True
    with pytest.raises(ValueError, match="conflicting"):
        build_schedule(source, cfg, **options)


def test_is_shear_is_a_side_reference_and_nbc_decides(tmp_path, monkeypatch):
    from components.nbc105 import case_check

    path = tmp_path / "design.json"
    path.write_text(json.dumps(dict(
        walls=[dict(length_mm=2000, thickness_mm=500, length_over_thickness=4, is_shear_use=1.2,
                    reason="IS_16700_8_5_8_SHEAR")],
        coupling_beams=[dict(is_shear_use=.95, reason="")],
        summary=dict(walls=dict(designed=1), coupling_beams=dict(designed=1)))))
    monkeypatch.setattr(case_check, "latest_design", lambda *_: path)
    rows = case_check.design_rows(tmp_path, "digest")
    assert not [r["item"] for r in rows if r["result"] == "FAIL"]
    assert [(r["item"], r["result"], r["clause"]) for r in rows if r["item"] in ("walls", "coupling beams")] == [
        ("walls", "PASS", "Annex A §5.1-5.7"), ("coupling beams", "PASS", "Annex A §5.5")]
    side = {r["item"]: r for r in rows if r["clause"] == "IS 16700 8.5.8"}
    assert {k: r["result"] for k, r in side.items()} == {
        "walls side reference": "REVIEW", "coupling beams side reference": "REVIEW"}
    assert side["walls side reference"]["value"] == "1 of 1 over limit"
    data = json.loads(path.read_bytes())
    data["coupling_beams"][0].update(reason="NO_DIAGONAL_BAR_CHOICE", reference_flags="SHEAR_STRESS_ABOVE_WALL_LIMIT")
    path.write_text(json.dumps(data))
    rows = case_check.design_rows(tmp_path, "digest")
    assert any(r["item"] == "coupling beams above wall screen" and r["result"] == "REVIEW" for r in rows)
    assert [r["item"] for r in rows if r["result"] == "FAIL"] == ["coupling beams"]
    # A design saved before this rule keeps both flags in its reason.
    data["coupling_beams"][0].update(reason="SHEAR_STRESS_ABOVE_WALL_LIMIT;IS_16700_8_5_8_SHEAR", reference_flags="")
    path.write_text(json.dumps(data))
    rows = case_check.design_rows(tmp_path, "digest")
    assert not [r["item"] for r in rows if r["result"] == "FAIL"]
    assert any(r["item"] == "coupling beams above wall screen" and r["result"] == "REVIEW" for r in rows)


def test_headlines_include_both_methods(tmp_path):
    from components.model.run_all_checks import headlines

    log = tmp_path / "cases.log"
    log.write_text("[ESM] saved 17 numerical combinations.\n[MRSM] saved 16 numerical combinations.")
    assert len(headlines(dict(log=log, stage="COMBINATIONS", status="DONE"))) == 2


def test_studio_projects_identify_selected_layout(tmp_path):
    from components.ui.opensees_studio_run_all import studio_command

    folder = tmp_path / "core trial" / "M5"
    args = studio_command(folder, "abcdef123456", "20261223_210000")
    assert args[-4:] == ["--save-case-projects", str(folder), "--project-name", "Linear_M5_abcdef12_20261223_210000"]


def test_damped_trial_rejects_retained_steel_controls(tmp_path):
    from components.model.damper_hosts import review_path, trial_hosts
    from components.model.linear_layout_matrix import _host_log

    settings = dict(core_trial={"widths_m": [.5, .75, .7, 1.6]}, outrigger_layout=dict(variant="M2", damped=True))
    with pytest.raises(ValueError, match="sizing review"):
        trial_hosts(tmp_path, "m", "c", settings)
    path = review_path(tmp_path, "m")
    path.parent.mkdir(parents=True)
    entry = dict(identity=dict(model_sha256="m", config_sha256="c"),
                 proposed=[dict(source_frame=str(i)) for i in range(20)])
    path.write_text(json.dumps(entry))
    hosts = trial_hosts(tmp_path, "m", "c", settings)
    log = tmp_path / "MRSM_ULS.log"
    log.write_text("[DAMPER HOSTS] WARNING: braces retained")
    with pytest.raises(ValueError, match="host removal"):
        _host_log(hosts, log)
    log.write_text("[DAMPER HOSTS] 20 steel braces left out.\n[OUTPUT] current")
    _host_log(hosts, log, "current")
    with pytest.raises(ValueError, match="host removal"):
        _host_log(hosts, log, "old")
    entry["proposed"][-1] = entry["proposed"][0]
    path.write_text(json.dumps(entry))
    with pytest.raises(ValueError, match="20 distinct"):
        trial_hosts(tmp_path, "m", "c", settings)


def test_coupling_beams_replace_the_opening_shells_that_carry_the_stiffness_factor():
    from components.model.wall_effective_stiffness import replaced_openings

    cfg = dict(core_trial=dict(beam_shell_objects=["1", "2"]))
    assert replaced_openings(cfg, {"1": {}, "2": {}, "3": {}}) == 2
    assert replaced_openings({}, {"1": {}}) == 0, "a model without the size study has no factor to replace"
    with pytest.raises(ValueError, match="opening shell"):
        replaced_openings(cfg, {"1": {}})


def test_uniform_walls_keep_one_thickness_and_a_matching_coupling_beam():
    """One thickness for all walls, or one for X and one for Y. Coupling beams follow the X walls they join."""
    from components.model.core_trial import resize_plan
    for widths, transfer in (([.55] * 4, .55), ([.6, .6, .8, .6], .8), ([.6, .6, .7, .6], .7)):
        assert "12 m" in resize_plan(widths, transfer, .15, False)["review"]
    for widths, transfer in (([.6, .6, .8, .5], .8), ([.6, .6, .8, .6], .9), ([.95] * 4, .95), ([.6, .75, .8, .6], .8)):
        with pytest.raises(ValueError):
            resize_plan(widths, transfer, .15, False)


def test_the_layout_comparison_counts_the_whole_wall_for_the_length_rule(tmp_path):
    """The two X walls are 12 m long with their doors. The 2 m piers beside the doors are parts of them (Annex A 5.1(3), 5.6(1))."""
    import csv
    from components.model.core_review import WALL_ACTIONS, envelopes
    rows = []
    for storey in range(25):
        low = 3.8 * storey
        bands = [("PIER", f"X{y}_Z{low:g}_{a}", low, low + 2.3, length) for y in (6, 12) for a, length in (("X6-8", 2), ("X10-14", 4), ("X16-18", 2))]
        bands += [("COUPLING_BEAM", f"X{y}_Z{low + 2.3:g}_gap{a}", low + 2.3, low + 3.8, 2) for y in (6, 12) for a in ("8-10", "14-16")]
        bands += [("PIER", f"Y{x}_Z{low:g}_X6-12", low, low + 3.8, 6) for x in (6, 12, 18)]
        for kind, name, bottom, top, length in bands:
            for cut in ("LEFT", "RIGHT") if kind == "COUPLING_BEAM" else ("BOTTOM", "TOP"):
                rows.append(dict(kind=kind, member=name, z_low_m=f"{bottom:.1f}", z_high_m=f"{top:.1f}", cut=cut, length_m=length, thickness_m=.6,
                                 material="M45", combination="ULS_GRAVITY", P_kN=-100., V_in_kN=50.))
    with (tmp_path / WALL_ACTIONS).open("w", encoding="utf-8-sig", newline="") as stream:
        out = csv.DictWriter(stream, list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    found = {r["member"]: r for r in envelopes("M3", [dict(case="ULS_GRAVITY", file=str(tmp_path / "any.csv"))])}
    assert len(found) == 325 and not any(r["core_flags"] for r in found.values())
    pier, beam = found["X6_Z0_X6-8"], found["X6_Z2.3_gap8-10"]
    assert (pier["wall_length_mm"], pier["length_ratio"], pier["wall_length_ratio"]) == (12000., pytest.approx(2000 / 600), 20.)
    assert beam["wall_length_mm"] is None and beam["D_or_length_mm"] == pytest.approx(1500.)


def test_one_beam_size_is_used_on_every_storey():
    """The outrigger position is only comparable when a storey never has its own size."""
    from components.model.core_trial import _same_frame, resize_plan
    old = dict(category="BEAM", object="b", nodes=[1, 2], physical_width_m=.6, physical_depth_m=.8,
               properties=dict(section="Beam 600*800", A=.48, Iy=.6 * .8**3 / 12, Iz=.8 * .6**3 / 12, J=.1, E=32., G=13., weight=25.))
    sized = lambda w, d, **extra: dict(old, physical_width_m=w, physical_depth_m=d,
                                       properties=dict(old["properties"], section=f"Beam {1e3 * w:.0f}*{1e3 * d:.0f}", A=w * d, Iy=w * d**3 / 12,
                                                       Iz=d * w**3 / 12, J=.05, **extra))
    assert _same_frame(old, sized(.45, .9), False, (.45, .9)) and _same_frame(old, sized(.48, 1.), False, True)
    assert not _same_frame(old, sized(.48, 1.), False, (.45, .9)) and not _same_frame(old, old, False, (.45, .9))
    assert not _same_frame(old, sized(.45, .9, weight=24.), False, (.45, .9)) and _same_frame(old, old, False, (.6, .8))
    assert resize_plan([.6] * 4, .6, .15, (.45, .9))["beam_m"] == [.45, .9]
    assert resize_plan([.55] * 4, .55, .15, (.45, .9))["beam_m"] == [.45, .9]
    assert resize_plan([.6] * 4, .6, .15, True)["beam_m"] == [.48, 1.]
    assert resize_plan([.6] * 4, .6, .14, (.55, 1.))["beam_m"] == [.55, 1.] and _same_frame(old, sized(.55, 1.), False, (.55, 1.))      # the current beam
    for wrong in ((.25, .9), (.65, .9), (.45, 1.1), (.455, .9), (.6, 1.)):
        with pytest.raises(ValueError, match="beam"):
            resize_plan([.6] * 4, .6, .15, wrong)


def test_the_torsion_rule_follows_the_chosen_beam_size(monkeypatch):
    from components.model import wall_effective_stiffness as stiffness
    seen = []
    monkeypatch.setattr(stiffness, "compatibility_candidates", lambda data, section="Beam 600*800": seen.append(section) or ["B"])
    trial = dict(fixed_footprint=True, beam_shell_objects=["h"], compatibility_candidates=["B"])
    for size in (None, [.6, .8], [.48, 1.], [.45, .9]):
        width, depth = size or (.6, .8)
        override = {"Beam 600*800": dict(assigned_section=f"Beam {1e3 * width:.0f}*{1e3 * depth:.0f}", width_m=width, depth_m=depth)}
        stiffness.torsion_trial(dict(core_trial=dict(trial, **({"resize": {"beam_m": size}} if size else {})), section_overrides=override), {})
    assert seen == ["Beam 600*800", "Beam 600*800", "Beam 480*1000", "Beam 450*900"]

@pytest.mark.parametrize("width,wall,area,inertia,torsion", [
    (450, 16, .027117, .0008406743, .0013468976),
    (500, 16, .030317, .0011705041, .0018684234),
    (500, 20, .037370, .0014146980, .0022747522),
])
def test_catalogue_tube_uses_published_section_in_the_model(width, wall, area, inertia, torsion):
    from components.model.outrigger_layout import resize_chevrons
    from components.model.assembly import _frame_property
    row = dict(assigned_section="400*400*20 SHS", section_type="tube", width_m=.4, depth_m=.4,
               tube_web_thickness_m=.02, tube_flange_thickness_m=.02,
               E_kN_m2=2e8, G_kN_m2=8e7, weight_per_volume=77.)
    leg = dict(object="1", brace_layout="V")
    resize_chevrons([leg], {"1": row}, width, _frame_property, wall_mm=wall)
    props = leg["properties"]
    assert props["A"] == pytest.approx(area)
    assert props["Iy"] == props["Iz"] == pytest.approx(inertia)
    assert props["J"] == pytest.approx(torsion)
    assert props["E"] == 2e8

def test_concrete_sensitivity_updates_frame_and_shell_moduli_only():
    from components.model.outrigger_layout import concrete_trial
    steel = dict(material_name="Fe345", E_kN_m2=2e8)
    column = dict(material_name="M45", poisson_ratio=.2, weight_per_volume=25.)
    wall = dict(material_name="M45", material_values=dict(poisson_ratio=.2, weight_per_volume=25.))
    data = dict(frame_assignments=[column, steel], area_assignments=[wall], area_property_definitions={})
    concrete_trial(data, 30)
    assert column["material_name"] == wall["material_name"] == "M30"
    assert column["E_kN_m2"] == wall["material_values"]["E"] == pytest.approx(5e6 * 30**.5)
    assert column["G_kN_m2"] == pytest.approx(column["E_kN_m2"]/2.4)
    assert column["weight_per_volume"] == wall["material_values"]["weight_per_volume"] == 25.
    assert steel == dict(material_name="Fe345", E_kN_m2=2e8)
    with pytest.raises(ValueError):
        concrete_trial(data, 38)


def test_centre_y_wall_is_thicker_on_all_25_floors():
    from components.model.core_trial import centre_y_sections
    piers = [dict(id=f"Y{x}_{z}", start_xy_m=[x, 6], end_xy_m=[x, 12], source_objects=[f"{x}-{z}"],
                  z_min_m=z * 3.8) for x in (6, 12, 18) for z in range(25)]
    layout = dict(piers=piers)
    widths = [.5, .5, .6, .5]
    result = centre_y_sections(layout, widths, .8, .6)
    assert len(result) == 75
    assert all(t == (.8 if key.startswith("12-") else .6) for key, t in result.items())
    for args in ((widths, .6, .6), (widths, .8, .65), ([.5, .9, .6, .5], .8, .6)):
        with pytest.raises(ValueError, match="one X"):
            centre_y_sections(layout, *args)
    with pytest.raises(ValueError, match="25 storeys"):
        centre_y_sections(dict(piers=piers[:-1]), widths, .8, .6)


def test_coupling_beams_are_beam_elements_in_every_linear_analysis(monkeypatch):
    """The size study uses beam elements without a setting. A model that is not part of it keeps its source shells."""
    from components.model.lintel_beam_hinge import coupling_beam_basis

    study = dict(core_trial=dict(beam_shell_objects=["1"]))
    monkeypatch.delenv("OPENSEES_LINTEL_BEAM_HINGE", raising=False)
    assert coupling_beam_basis(study, "elastic") == "TBI"
    assert coupling_beam_basis({}, "elastic") == "" and coupling_beam_basis(dict(core_trial={}), "elastic") == ""
    guided = dict(core_trial=dict(beam_shell_objects=["1"], guided_header=True))
    assert coupling_beam_basis(guided, "elastic") == "", "the guided shell comparison is about shells"
    assert coupling_beam_basis(study, "nonlinear") == "", "a nonlinear run names its hinge basis itself"
    for value, basis in (("", "TBI"), ("OFF", ""), ("NAISH", "NAISH"), ("TBI", "TBI")):
        monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", value)
        assert coupling_beam_basis(study, "elastic") == basis


def test_storey4000_preserves_transfer_storeys_and_requires_matching_receivers():
    from components.model.assembly import _basis, _connection_weights
    from components.model.common_sections import _check_receiver_elevations
    from components.model.outrigger_layout import invert_steel
    from components.model.wall_effective_stiffness import compatibility_candidates

    elevations = [dict(master_xyz=[12, 9, 4*i]) for i in range(25, 0, -1)]
    props = dict(section="Beam 800*1050", E=3e7, J=1.)
    data = dict(base_z_m=0, diaphragms=elevations,
                frames=[dict(category="BEAM", object="B", nodes=[1, 2], properties=props),
                        dict(category="COLUMN", nodes=[1, 3]), dict(category="COLUMN", nodes=[2, 4])],
                shells=[dict(category="FLOOR", nodes=ids) for ids in ([1, 2, 5, 6], [2, 1, 7, 8])])
    for level in range(1, 26):
        data["nodes"] = {"1": [0, 0, level*4], "2": [1, 0, level*4]}
        ids = compatibility_candidates(data, section=props["section"])
        assert ids == ([] if level in (12, 13, 24, 25) else ["B"])

    nodes = {1: [0, 0, 0], 2: [6, 0, 0], 3: [0, 0, 4], 4: [6, 0, 4], 5: [3, 0, 4]}
    legs = [dict(category="BRACE", object=str(i), nodes=pair, hinged_brace=True)
            for i, pair in enumerate(([1, 4], [3, 2]))]
    arms = [dict(category="BEAM", object="B", nodes=pair) for pair in ([3, 5], [5, 4])]
    roles = {"0": "CO", "1": "CO"}
    with pytest.raises(ValueError, match="single-storey"):
        invert_steel(nodes, legs + arms, roles, False, _basis)
    assert len(invert_steel(nodes, legs + arms, roles, False, _basis, storey_height_m=4.)) == 2
    assert [leg["end"] for leg in legs] == pytest.approx([5., 5.])
    rows = dict(storey_height_m=4., beam_depth_m=1.05, side_elevation_m=3.11, head_elevation_m=2.605)
    _check_receiver_elevations(rows)
    for changed in [dict(side_elevation_m=2.91), dict(head_elevation_m=2.455),
                    dict(storey_height_m=5.05), dict(beam_depth_m=1.)]:
        with pytest.raises(ValueError):
            _check_receiver_elevations(dict(rows, **changed))
    trial = dict(storey_height_m=4., resize=dict(beam_m=[.8, 1.05]))
    with pytest.raises(ValueError, match="frame geometry"):
        _connection_weights(dict(connection_weights=rows, core_trial=trial), {1: [1, 2, 95]})
