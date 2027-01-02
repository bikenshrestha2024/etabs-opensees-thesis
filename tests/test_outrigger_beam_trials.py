"""Checks of the M5 trials with other beams above the steel braces. [REF docs/source/tests/test_outrigger_beam_trials.py.md]"""
import csv
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

FOLDER = Path(__file__).resolve().parents[1] / "docs/validation/20261230_OUTRIGGER_BEAMS"
sys.path.insert(0, str(FOLDER))
import build_trials
import check_trials
import common_bars
import hinge_check
import nonlinear_publish
import nonlinear_queue
import nonlinear_report
import nonlinear_run
import nonlinear_setup
import recorded_pulls
import report_layouts
import run_trials
import studio_and_revit
import screen_sizes


def test_m5_common_links_and_brace_sensitivity():
    import brace_sensitivity as screen
    from components.nbc105 import rc_section_design as rc
    folder = screen.SOURCE.parent.parent / "T1_BRACE_SCREEN"
    with (folder / "Summary.csv").open(encoding="utf-8") as stream:
        table = {(float(r["diameter_mm"]), float(r["thickness_mm"]), float(r["share"])): r
                 for r in csv.DictReader(stream)}
    assert len(table) == 10
    with (folder / "Zones.csv").open(encoding="utf-8") as stream:
        zones = list(csv.DictReader(stream))
    assert len(zones) == 1680
    for (d, t, share), row in table.items():
        parts = [r for r in zones if tuple(float(r[k]) for k in ("diameter_mm", "thickness_mm", "share")) == (d, t, share)]
        assert len({(r["beam"], r["zone"]) for r in parts}) == 168
        assert int(row["beams_over_after"]) == len({r["beam"] for r in parts if r["over_after"] == "True"})
        if share == 0:
            assert int(row["beams_over_after"]) == 56
    r = table[406.4, 21, .3]
    assert (int(r["zones_to_75"]), int(r["beams_to_75"]), int(r["beams_over_after"])) == (74, 26, 0)
    # Both faces of beam 577 START have 17 bars of 16 mm. Its six 12 mm legs are at 100 mm.
    face = rc.Face(17, 16, 1)
    z = next(v for v in zones if v["thickness_mm"] == "21" and v["share"] == "0.3"
             and v["beam"] == "577" and v["zone"] == "START")
    area, stress, outer, pitch = screen.limits({"T_kNm": float(z["torque_kNm"])},
        {"link_mm": 12, "legs_y": 6}, [face, face], float(z["shear_kN"]))
    assert area == pytest.approx(1.03763947)
    assert max(area * .75, stress, outer * .75, pitch * .75) <= 1
    with pytest.raises(ValueError):
        next(screen.screen({}, {}, {}, (406.4, 20), .4))

ENGINE = '''CURRENT_STUDY = "L5R40"
ROUND_MM = 406.4, 20
def check(plates, PLATE, value, d, key, REQUIRED, TRIAL_SPANS):
    if plates != {PLATE,.040,.045,.050,.055}:
        raise ValueError("plate")
    if value not in ((REQUIRED[key],) if key in TRIAL_SPANS else (650,)):
        raise ValueError("width")
    if d not in ((REQUIRED[key],) if key in TRIAL_SPANS else (1050,)):
        raise ValueError("56 specific square section beams")
'''


@pytest.mark.parametrize("label, width, tube", [("T1", 950, (406.4, 20)), ("T2", 1100, (457, 22.2))])
def test_size_check_of_the_engine_holds_only_the_trial_sizes(label, width, tube):
    space = {}
    exec(build_trials.section_gate(ENGINE, label), space)
    assert space["CURRENT_STUDY"] == "OutriggerBeams" + label and space["ROUND_MM"] == tube
    check = lambda w, d, key="259": space["check"]({.036, .055}, .036, w, d, key, {}, {"259"})
    check(width, 1150)
    check(650, 1050, "1")
    for wrong in ((1175, 1175, "259"), (width, 1200, "259"), (width, 1150, "1")):
        with pytest.raises(ValueError):
            check(*wrong)
    with pytest.raises(ValueError, match="changed"):
        build_trials.section_gate(ENGINE.replace("406.4, 20", "457, 20"), "T2")


def test_beams_stay_within_a_quarter_of_the_clear_span():
    assert build_trials.DEPTH <= 4700 / 4                                                     # NBC 105 Annex A 4.1.1(c)
    assert all(build_trials.DEPTH * .3 < width <= 1300 for width, _ in build_trials.TRIALS.values())      # 4.1.1(a), and not wider than the column


def _building(legs, dampers=0, *, trial=False):
    """248 beam pieces of 56 spans, one other beam, one column, steel tubes and dampers."""
    def frame(kind, name, w, d, **more):
        q = dict(A=w * d, Iy=w * d ** 3 / 12, Iz=d * w ** 3 / 12, E=1., G=1., weight=25., section=f"Beam {w * 1000:g}*{d * 1000:g}")
        return dict(category=kind, object=name, physical_width_m=w, physical_depth_m=d, length=2., properties=q | more)
    d, t = .4064, .02
    area, inertia = math.pi * (d - t) * t, math.pi / 64 * (d ** 4 - (d - 2 * t) ** 4)
    tube = dict(frame("BRACE", "b", d, d, A=area, Iy=inertia, Iz=inertia, J=2 * inertia, round_m=[d, t]), hinged_brace=True, release_i=True, release_j=True)
    size = (.95, 1.15) if trial else (1.175, 1.175)
    frames = [frame("BEAM", str(i % 56), *size) for i in range(248)] + [frame("BEAM", "x", .65, 1.05), frame("COLUMN", "c", 1.3, 1.3)]
    frames += [tube] * legs + [frame("BRACE", f"d{i}", .35, .35, round_m=None) for i in range(dampers)]
    return dict(frames=frames, **{k: {} for k in ("nodes", "shells", "supports", "diaphragms", "added_wall_mesh_support_tags")})


@pytest.mark.parametrize("layout, legs, dampers", [("M0", 0, 0), ("M1", 20, 0), ("M2", 0, 20), ("M4", 36, 20), ("M5", 112, 0), ("M6", 72, 40)])
def test_every_layout_gets_the_same_beams_and_keeps_all_other_parts(layout, legs, dampers):
    spans = {str(i) for i in range(56)}
    old, new = _building(legs, dampers), _building(legs, dampers, trial=True)
    assert build_trials.compare(old, new, spans, 950, (406.4, 20), layout) == pytest.approx(0.)
    with pytest.raises(AssertionError):
        build_trials.compare(_building(legs + 1, dampers), _building(legs + 1, dampers, trial=True), spans, 950, (406.4, 20), layout)
    changed = _building(legs, dampers, trial=True)
    changed["frames"][249]["physical_width_m"] = 1.4                                            # a column
    with pytest.raises(AssertionError):
        build_trials.compare(old, changed, spans, 950, (406.4, 20), layout)


def test_each_layout_comes_from_its_own_parent_with_the_same_plates(tmp_path):
    case, receipt = build_trials.parent_of(tmp_path, "M5")
    assert (case, receipt) == (tmp_path / "Study40/Lower5/Cases/M5", tmp_path / "Study40/Lower5/Build/BuiltM5.json")
    case, receipt = build_trials.parent_of(tmp_path, "M2")
    assert (case, receipt) == (tmp_path / "Study42/L5/M2/Cases/M2", tmp_path / "Study42/L5/M2/Build/BuiltM2.json")
    found = check_trials.cases(tmp_path)
    assert [found[f"T1_M{i}"] for i in (0, 5, 6)] == [tmp_path / f"OutriggerBeams/T1/Cases/M{i}" for i in (0, 5, 6)]


def test_stronger_bars_raise_the_shear_only_where_the_brace_pull_does_not_govern():
    row = dict(V_analysis_kN=700., V_capacity_kN=1200., V_brace_pull_kN=3000.)
    assert check_trials.more_shear(row, 1300.) == 0.                                            # the pull sets the hoops, whatever the bars are
    assert check_trials.more_shear(row, 3100.) == pytest.approx(100.)
    assert check_trials.more_shear(dict(row, V_brace_pull_kN=None), 1300.) == pytest.approx(100.)
    assert check_trials.more_shear(dict(V_analysis_kN=1500., V_capacity_kN=1200.), 1300.) == 0.


def test_the_report_of_all_layouts_counts_members_and_drifts():
    joint = dict(node=1, strong_column="PASS", joint_shear="PASS", roof=False, ratio=2., needed=1.2, joint_steel_needed_mm2=0., joint_steel_provided_mm2=10.)
    def result(use):
        return dict(beams_present_bars=[dict(beam="1", zone="START", z_m=4., use=use, reason="X" if use > 1 else "", case="c")], columns_present_bars=[dict(column="7", storey=1, use=.5, reason="", case="c")],
                    joints=[joint], walls_present_bars=[dict(pier="P", z_m=0., use=.9, reason="")], coupling_beams_present_bars=[dict(beam="B", z_m=2., use=.8, reason="")], braces=[])
    base = {f"{k}_{a}{u}": 1. for a in "XY" for k, u in (("rayleigh", "_s"), ("ESM_shear", "_kN"), ("MRSM_shear", "_kN"), ("stiffness_adjacent", ""), ("stiffness_three", ""))}
    def response(layout, state, drift):
        return dict(base, trial=f"T1_{layout}", state=state, load_kN=1., T1_s=2., drift_limit_X=.025 if state == "ULS" else .006, **{f"{m}_drift_{a}": drift for m in ("ESM", "MRSM") for a in "XY"})
    found = dict(M0=result(.9), M1=result(1.2), M2=result(.9))
    rows = report_layouts.layout_rows(found, [response(m, s, .007 if m == "M2" else .005) for m in found for s in ("ULS", "SLS")], {m: dict(steel_legs=0, dampers=0) for m in found})
    assert [(r["over"], r["verdict"]) for r in rows] == [(0, "Pass"), (1, "NOT PASSED"), (1, "NOT PASSED")]          # a beam in M1, the SLS drift in M2
    assert rows[0]["joints"] == pytest.approx(.6) and rows[0]["braces"] is None and rows[1]["beams"] == 1.2
    line, = report_layouts.by_member(found, "beams_present_bars", "beam", "zone")
    assert (line["M0"], line["M1"], line["largest"]) == (.9, 1.2, 1.2)
    with pytest.raises(ValueError, match="SLS"):
        report_layouts.layout_rows(found, [response("M0", "ULS", .005)], {"M0": dict(steel_legs=0, dampers=0)})


def test_a_solved_state_is_not_solved_again(tmp_path):
    assert run_trials.open_states(tmp_path, ["ULS", "SLS"]) == ["ULS", "SLS"]
    done = tmp_path / "05_MRSM/RUNS/ULS/one/02_RESULTS"
    done.mkdir(parents=True)
    assert run_trials.open_states(tmp_path, ["ULS", "SLS"]) == ["ULS", "SLS"]                      # a run that has not finished
    (done / "MRSM_Results_V132.json").write_text("{}")
    assert run_trials.open_states(tmp_path, ["ULS", "SLS"]) == ["SLS"]


def test_common_wall_bars_take_the_most_that_any_layout_asks_for():
    base = {"P1": dict(pier="P1", web_bars=[2, 20, 200], web_ratio=.005, horizontal_bars=[16, 125], horizontal_ratio=.0054)}
    asked = [{"P1": dict(web_bars=[2, 25, 200], web_ratio=.008)}, {}, {"P1": dict(web_bars=[2, 25, 250], web_ratio=.0065, horizontal_bars=[20, 125], horizontal_ratio=.0084)}]
    out = check_trials.most_bars(base, asked)
    assert out["P1"] == dict(pier="P1", web_bars=[2, 25, 200], web_ratio=.008, horizontal_bars=[20, 125], horizontal_ratio=.0084)
    assert base["P1"]["web_ratio"] == .005                                                       # the input stays


def test_apex_force_of_the_present_brace():
    brace = screen_sizes.tube((406.4, 20))
    area = math.pi * 386.4 * 20
    assert brace["area_mm2"] == pytest.approx(area) and brace["design_tension_kN"] == pytest.approx(area * .345 / 1.1)
    assert brace["apex_no_credit_kN"] == pytest.approx(1.25 * .345 * area * 3.8 / math.hypot(3, 3.8), rel=2e-6)
    assert brace["apex_AISC_kN"] == pytest.approx(.7 * brace["apex_no_credit_kN"])              # stocky brace: both strengths are Ry Fy A
    assert [screen_sizes.tube(t)["width_ok"] for t in ((406.4, 20), (457, 22.2), (508, 18))] == [True, True, False]


def test_recorded_pull_is_the_largest_sum_at_one_instant():
    nodes = {"1": [0, 0, 0], "2": [6, 0, 0], "3": [3, 0, 4], "4": [9, 0, 4]}
    frame = lambda name, a, b, kind="BRACE": dict(category=kind, object=name, nodes=[a, b])
    found = recorded_pulls.pairs(dict(nodes=nodes, frames=[frame("7", 1, 3), frame("8", 3, 2), frame("9", 2, 4), frame("5", 3, 4, "BEAM")]))
    assert found == {3: (4., {"7": pytest.approx(.8), "8": pytest.approx(.8)})}                    # a single brace at joint 4 is no pair
    force = np.array([[100., 0, 0], [-60, 50, 0], [90, 80, 500]])                                  # columns 8, 7 and 9. Row 0 has the largest single force
    pull, row, joint = recorded_pulls.largest(force, {"8": 0, "7": 1, "9": 2}, found)
    assert (row, joint) == (2, 3) and pull == pytest.approx(136.)


def test_brace_ends_are_hinges_in_both_models(request):
    import openseespy.opensees as ops

    request.addfinalizer(ops.wipe)                                            # a model that stays behind disturbs the next test file
    truss, linear, fibre, fixed = (hinge_check.push(k) for k in ("truss", "released", "fibre", "fixed"))
    for model in (linear, fibre):
        assert model["brace_force_kN"] == pytest.approx(truss["brace_force_kN"], rel=.003) and model["end_moment_kNm"] < 1e-6
    assert fixed["end_moment_kNm"] > 20
    curve = hinge_check.buckle(60)
    assert curve["peak_kN"] == pytest.approx(curve["code_buckling_kN"], rel=.06)


def test_summary_counts_members_and_reasons():
    row = lambda use, reason="": dict(use=use, reason=reason)
    result = dict(name="T1", share=.3, beams=[row(.9), row(1.2, "A;B"), row(1.1, "A")], columns=[row(.5)], joints=[dict(ratio=2., needed=1.2, roof=False, strong_column="PASS", joint_shear="PASS", joint_steel_needed_mm2=50., joint_steel_provided_mm2=100.)], walls=[row(.2)],
                  coupling_beams=[row(math.inf, "C")], braces=[row(.7)])
    beams, columns, joints, *_, coupling, braces = check_trials.summary(result)
    assert (beams["checked"], beams["over"], beams["largest_use"], beams["reasons"]) == (3, 2, 1.2, "A; B")
    assert columns["over"] == 0 and coupling["over"] == 1 and braces["largest_use"] == .7 and joints["checked"] == 1
    assert joints["largest_use"] == .6


def test_report_retains_joint_limits_and_counts_both_flags_only_once():
    row = dict(ratio=1.2, needed=1.2, roof=False, strong_column="FAIL", joint_shear="FAIL",
               joint_steel_needed_mm2=150., joint_steel_provided_mm2=100.)
    roof = dict(row, roof=True, strong_column="WAIVED_AT_ROOF", ratio=.8, joint_shear="PASS",
                joint_steel_needed_mm2=0., joint_steel_provided_mm2=0.)
    result, = check_trials.summary(dict(name="A", share=0., joints=[row, roof]))
    assert result["largest_use"] == 1.5 and result["over"] == 1
    assert result["reasons"] == "JOINT_SHEAR; STRONG_COLUMN"
    assert check_trials.joint_result(dict(roof, joint_shear="FAIL", joint_steel_needed_mm2=1.))["use"] == math.inf
    for bad in [dict(ratio=2.), dict(roof, roof=False), dict(row, ratio=math.nan)]:
        with pytest.raises(ValueError):
            check_trials.joint_result(bad)


def test_softest_storey_is_found_in_both_tests():
    shear, stiffness = [100., 90., 80., 60., 30.], [50., 60., 50., 80., 40.]                      # storey 3 is 50 / 80 of the storey above
    rows, moved = [], 0.
    for i, (v, k) in enumerate(zip(shear, stiffness)):
        moved += v / k
        for sign, factor in (("POS", 1), ("NEG", -1)):
            for side, extra in (("plus", .1), ("minus", -.1)):
                rows.append(dict(case=f"ESM_ULS_E_X_{sign}_PARALLEL_XE{side}", axis="X", storey=i + 1, master_first_mm=factor * moved + extra, storey_shear_kN=factor * v))
    found = check_trials.softest(rows, "ULS", "X")
    assert (found["stiffness_adjacent_storey_X"], found["stiffness_three_storey_X"]) == (3, 1)
    assert found["stiffness_adjacent_X"] == pytest.approx(50 / 80) and found["stiffness_three_X"] == pytest.approx(3 * 50 / 190)


def zone(**changes):
    return dict(dict(beam="259", zone="MIDDLE", segments=[4, 5], width_mm=950., depth_mm=1150., fck_MPa=45., top=[17, 16., 1], bottom=[28, 25., 2], side=[3, 16.],
                     hoops=dict(hoop_mm=16., legs=4, spacing_mm=100.), reason=""), **changes)


def test_fibres_stand_where_the_design_put_the_bars():
    from components.nbc105 import rc_section_design as rc

    kind, width, depth, fck, bars, cover, hoop, pitch, tied, across, down = nonlinear_setup.fibres(zone())
    assert (kind, width, depth, fck, cover, hoop, pitch, tied, across, down) == ("BEAM", 950., 1150., 45., 25., 16., 100., 16., 4, 5)
    assert len(bars) == 17 + 28 + 6 == len({b[:2] for b in bars}) and sum(b[0] * b[2] for b in bars) == pytest.approx(0, abs=1e-6)
    for up, (count, size, layers) in ((1, (17, 16., 1)), (-1, (28, 25., 2))):
        rows = {}
        for _, z, area in (b for b in bars if up * b[1] > 300):
            rows[round(depth / 2 - up * z, 6)] = rows.get(round(depth / 2 - up * z, 6), 0.) + area
        assert sorted(rows.items()) == [(pytest.approx(d), pytest.approx(a)) for d, a in rc.Face(count, size, layers).positions(41.)]
    assert all(min(width / 2 - abs(y), depth / 2 - abs(z)) - math.sqrt(a / math.pi) >= cover + hoop - 1e-9 for y, z, a in bars)
    for wrong in (zone(top=[17, 16., 2]), zone(top=[30, 32., 1]), zone(reason="SECTION_TOO_SMALL_FOR_SHEAR")):
        with pytest.raises(ValueError):
            nonlinear_setup.fibres(wrong)


def test_only_the_new_beams_and_raised_walls_change_in_the_tables(tmp_path):
    present = tmp_path / "present"
    present.mkdir()
    names = [str(n) for n in range(56)]
    with (present / "Map.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow("kind member zone indices source matched_id width_change bar_change hoop_change".split())
        w.writerows([["BEAM", n, "MIDDLE", "[4, 5]", "TrialF", "old", 0, 0, 0] for n in names] + [["COLUMN", "0", "", "[9]", "TrialF", "col", 0, 0, 0]])
    (present / "Sections.csv").write_text("id,kind\nold,BEAM\ncol,COLUMN\n")
    wall = dict(pier="P", web_bars=[16, 150], web_ratio=.0045, horizontal_bars=[16, 100], horizontal_ratio=.0067)
    (present / "WallAndHeader.json").write_text(json.dumps(dict(walls=[wall, dict(wall, pier="Q")], coupling_beams=[1])))
    frames = SimpleNamespace(signature=lambda s: s, ident=lambda s: "new" * 8, row_record=lambda code, s: dict(id=code, kind=s[0]))
    design = dict(beams=[zone(beam=n) for n in names] + [zone(beam="99")], clear_spans_m=dict.fromkeys(names, 4.7), wall_bar_changes=dict(P=dict(web_bars=[20, 200], web_ratio=.0052)))
    assert nonlinear_setup.tables(present, design, tmp_path / "a", frames) == 56
    assert {(r["kind"], r["matched_id"]) for r in nonlinear_setup.rows(tmp_path / "a/Map.csv")} == {("BEAM", ("new" * 8)[:16]), ("COLUMN", "col")}
    assert [r["id"] for r in nonlinear_setup.rows(tmp_path / "a/Sections.csv")] == ["col", ("new" * 8)[:16]]
    walls = json.loads((tmp_path / "a/WallAndHeader.json").read_text())
    assert walls == dict(walls=[dict(wall, web_bars=[20, 200], web_ratio=.0052), dict(wall, pier="Q")], coupling_beams=[1])
    design["wall_bar_changes"] = dict(P=dict(web_ratio=.004))
    with pytest.raises(ValueError, match="only more"):
        nonlinear_setup.tables(present, design, tmp_path / "b", frames)


def test_copied_adapter_and_recorder_are_bound_to_the_trial():
    source = nonlinear_setup.ROOT / "docs/validation/20261229_REVIEW42/Adapter/matched_sections.py"
    text = nonlinear_setup.adapter_text(source.read_text("utf8"), "a" * 64, "b" * 64, "c" * 64)
    space = dict(__file__=str(source), __name__="copy")
    exec(compile(text, "copy", "exec"), space)
    assert space["STUDIES"] == {"OutriggerBeamsT1": ("OutriggerBeams/T1", 5)} and [space[k][0] for k in ("TABLE_HASH", "FRAME_HASH", "PINS_HASH")] == list("abc")
    cuts = nonlinear_setup.recorder_text((nonlinear_setup.ROOT / "tools/preview50_wall/step_cuts.py").read_text("utf8"))
    compile(cuts, "copy", "exec")
    assert '"OutriggerBeamsT1": [55] * 5 + [36] * 20' in cuts
    with pytest.raises(ValueError, match="changed"):
        nonlinear_setup.recorder_text(cuts)


def test_only_the_size_check_of_the_engine_may_differ(tmp_path):
    for name, text in (("model/common_sections.py", "new"), ("model/assembly.py", "same")):
        (tmp_path / "components" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "components" / name).write_text(text)
    pin = {name: nonlinear_setup.sha(tmp_path / "components" / name) for name in ("model/common_sections.py", "model/assembly.py")}
    assert nonlinear_setup.engine_pins(dict(pin, **{"model/common_sections.py": "0"}), tmp_path) == pin
    with pytest.raises(ValueError, match="assembly"):
        nonlinear_setup.engine_pins({k: "0" for k in pin}, tmp_path)


def test_run_keeps_the_settings_of_the_present_building():
    plan = dict(level="NONLINEAR_RC", event="Gorkha", start_s=41.785)
    job = dict(study="L5R40", layout="M5", id="L5R40_M5_Gorkha_XY_ULS_1", plan=plan, model_sha256="0", motion_x_sha256="9")
    new = nonlinear_run.trial_job(job, dict(model_sha256="1", config_sha256="2", frame_sha256="3", table_sha256="4"))
    assert (new["id"], new["study"], new["model_sha256"], new["frame_sha256"]) == ("OutriggerBeamsT1_M5_Gorkha_XY_ULS_1", "OutriggerBeamsT1", "1", "3")
    assert new["plan"] is plan and new["motion_x_sha256"] == "9" and new["enable"] is False
    with pytest.raises(ValueError):
        nonlinear_run.trial_job(dict(job, layout="M3"), {})
    setup = dict(frame_sha256="3", table_sha256="4", cases=dict(M3=dict(model_sha256="m3", config_sha256="c3")))
    other = nonlinear_run.trial_job(dict(job, layout="M3", id="L5R40_M3_Gorkha_XY_ULS_1"), setup, "M3")
    assert (other["id"], other["model_sha256"], other["config_sha256"]) == ("OutriggerBeamsT1_M3_Gorkha_XY_ULS_1", "m3", "c3")
    base = dict(dt_s=.0025, inherent_damping_ratio=.025, full_recorders=True, x_path="a", pair_id="Kocaeli", expected_model_sha256="0")
    assert nonlinear_run.differences(dict(base, x_path="b", pair_id="Gorkha", expected_model_sha256="1"), base) == []
    assert nonlinear_run.differences(dict(base, dt_s=.005, extra=1), base) == ["dt_s", "extra"]


def test_both_studio_editions_must_hold_the_same_members(tmp_path):
    def write(name, beams):
        (tmp_path / f"{name}.materials.json").write_text(json.dumps(dict(member_group_counts=dict(beams=beams))))

    for name, beams in (("Beam_M0_Tcl", 5), ("Beam_M0_OpenSeesPy", 5), ("Beam_M5_Tcl", 7), ("Beam_M5_OpenSeesPy", 7)):
        write(name, beams)
    assert studio_and_revit.same_members(tmp_path, "M0") == dict(beams=5) and studio_and_revit.same_members(tmp_path, "M5") == dict(beams=7)
    write("Beam_M5_Tcl", 8)
    with pytest.raises(ValueError, match="other members"):
        studio_and_revit.same_members(tmp_path, "M5")


def queue_job(layout, event, order, part=1, length=5.):
    return dict(id=f"L5R40_{layout}_{event.replace(' ', '-')}_{order}_ULS_{part}", layout=layout, study="L5R40", plan=dict(event=event, peak_part=part, duration_s=length))


def test_comparison_of_two_runs_takes_the_checks_that_decide():
    row = lambda check, use, counts="decides", member="1": dict(check=check, member_kind="Walls", title=check, use=str(use), storey="2", member=member, counts=counts)
    now = [row("shear", .7, member="P1"), row("strain", .2), row("new", .4), row("side", 2., "side value")]
    old = [row("shear", 1.05, member="P2"), row("strain", .3), row("side", 2.3, "side value"), row("gone", .1)]
    rows = nonlinear_report.compare(now, old)
    assert [(r["check"], r["use"], r["use_before"], r["change"]) for r in rows] == [("shear", .7, 1.05, -.35), ("new", .4, None, None), ("strain", .2, .3, -.1), ("gone", None, .1, None)]
    assert (rows[0]["where"], rows[0]["where_before"]) == ("Storey 2, P1", "Storey 2, P2")
    text = nonlinear_report.comparison_text(rows)
    assert "| Walls | shear | **0.70** | 1.05 | Storey 2, P1 | Storey 2, P2 |" in text and "| Walls | gone | not checked | 0.10 |" in text
    assert "wording" not in text
    changed = nonlinear_report.compare([dict(now[0], basis="new rule")], [dict(old[0], basis="old rule")])
    assert changed[0]["same_rule"] is False and "wording of these rules changed between the two runs: walls, shear." in nonlinear_report.comparison_text(changed)


def test_beams_are_checked_with_the_bars_of_every_piece():
    """Without a brace at a beam its own zones end at midspan, but the common bars change before."""
    table = [dict(kind="BEAM", member="9", zone=z, indices=i) for z, i in (("START", "[4]"), ("MIDDLE", "[5, 6]"), ("END", "[7]"))] + [dict(kind="COLUMN", member="9", zone="", indices="[1]")]
    span = dict(beam="9", segments=[4, 5, 6, 7], zones=["START", "START", "END", "END"])
    assert check_trials.installed_zones([span], table) == [dict(span, zones=["START", "MIDDLE", "MIDDLE", "END"])]
    with pytest.raises(ValueError, match="9"):
        check_trials.installed_zones([dict(span, segments=[4, 5, 6, 8])], table)
    rows = [dict(beam="9", zone="START", segments=[4, 5]), dict(beam="9", zone="END", segments=[6, 7]), dict(beam="8", zone="END", segments=[6, 7])]
    assert [r["zone"] for r in check_trials.sharing(rows, "9", [5, 6])] == ["START", "END"]
    assert [r["zone"] for r in check_trials.sharing(rows, "9", [4])] == ["START"]


def test_queue_takes_one_earthquake_at_a_time():
    jobs = [queue_job(m, e, o, k) for e, o, k in (("Kobe", "XY", 1), ("Kobe", "XY", 2), ("Gorkha", "YX", 1), ("Loma Prieta", "XY", 1), ("Gorkha", "XY", 1)) for m in ("M1", "M0")]
    names = [(j["layout"], j["event"], j["orientation"], j["part"]) for j in nonlinear_queue.ordered(jobs + [dict(queue_job("M0", "Kobe", "YX"), study="U55R39")])]
    assert names[:6] == [("M0", "Loma Prieta", "XY", 1), ("M1", "Loma Prieta", "XY", 1), ("M0", "Gorkha", "XY", 1), ("M1", "Gorkha", "XY", 1), ("M0", "Gorkha", "YX", 1), ("M1", "Gorkha", "YX", 1)]
    assert names[6:] == [("M0", "Kobe", "XY", 1), ("M1", "Kobe", "XY", 1), ("M0", "Kobe", "XY", 2), ("M1", "Kobe", "XY", 2)]


def test_queue_never_starts_a_run_twice(tmp_path):
    jobs = nonlinear_queue.ordered([queue_job(f"M{i}", "Gorkha", "XY") for i in range(4)])
    assert [nonlinear_queue.state(tmp_path, j, set()) for j in jobs] == ["WAITING"] * 4
    for n, files in enumerate((("Finished.json",), (), ("x.txt",))):
        folder = tmp_path / nonlinear_queue.run_name(jobs[n])
        folder.mkdir()
        for name in files:
            (folder / name).write_text("{}")
    own = {nonlinear_queue.run_name(jobs[1])}
    assert [nonlinear_queue.state(tmp_path, j, own) for j in jobs] == ["DONE", "RUNNING", "STOPPED", "WAITING"]


@pytest.mark.parametrize("code", [5, 32, 33])
def test_transient_queue_conflict_preserves_snapshot_and_collects_exit(tmp_path, monkeypatch, code):
    job, = nonlinear_queue.ordered([queue_job("M0", "Gorkha", "XY")])
    key = nonlinear_queue.run_name(job)
    runs = tmp_path / "Runs"
    (runs / key).mkdir(parents=True)
    (runs / key / "Finished.json").write_text("{}")
    current = tmp_path / "Queue.json"
    current.write_text("previous")
    replace = nonlinear_queue.os.replace
    sleeps = []

    def contested(source, target):
        if len(sleeps) < 2:
            assert current.read_text() == "previous"
            exc = PermissionError("busy")
            exc.winerror = code
            raise exc
        replace(source, target)

    monkeypatch.setattr(nonlinear_queue.os, "replace", contested)
    monkeypatch.setattr(nonlinear_queue.time, "sleep", sleeps.append)
    assert nonlinear_queue.note(tmp_path, [job], runs, {key})[0]["state"] == "RUNNING"
    assert sleeps == [0.05, 0.1] and not (tmp_path / "Queue.tmp").exists()
    assert json.loads(current.read_text())["counts"] == {"RUNNING": 1}
    assert nonlinear_queue.note(tmp_path, [job], runs, set())[0]["state"] == "DONE"


def test_unwritable_snapshot_keeps_owned_workers_and_blocks_starts(tmp_path, monkeypatch, capsys):
    jobs = nonlinear_queue.ordered([queue_job(f"M{i}", "Gorkha", "XY") for i in range(2)])
    current = tmp_path / "Queue.json"
    current.write_text("previous")
    sleeps = []

    def locked(*args):
        exc = PermissionError("locked")
        exc.winerror = 5
        raise exc

    monkeypatch.setattr(nonlinear_queue.os, "replace", locked)
    monkeypatch.setattr(nonlinear_queue.time, "sleep", sleeps.append)
    live = {nonlinear_queue.run_name(jobs[0])}
    result = nonlinear_queue.note(tmp_path, jobs, tmp_path / "Runs", live)
    assert [x["state"] for x in result] == ["RUNNING", "BLOCKED"]
    assert len(sleeps) == 5 and "No new starts" in capsys.readouterr().out
    assert all("state" not in j for j in jobs)
    with pytest.raises(PermissionError):
        nonlinear_queue.note(tmp_path, jobs, tmp_path / "Runs", set())
    assert current.read_text() == "previous"
    assert not (tmp_path / "PAUSE_STARTS").exists()


def test_disk_error_is_not_retried_as_windows_lock(tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(nonlinear_queue.os, "replace", fail)
    monkeypatch.setattr(nonlinear_queue.time, "sleep", lambda s: pytest.fail("unexpected retry"))
    with pytest.raises(OSError, match="disk full"):
        nonlinear_queue.note(tmp_path, [], tmp_path, set())


def test_queue_starts_only_with_room_and_without_a_pause():
    room = dict(ram=9., commit=12., disk=60.)
    ready = lambda **k: nonlinear_queue.may_start(**(dict(running=2, workers=4, room=room, paused=False, since_last_s=1e9) | k))
    assert ready() and not ready(running=4) and not ready(paused=True) and not ready(since_last_s=10)
    assert not ready(room=dict(room, ram=4.)) and not ready(room=dict(room, commit=6.)) and not ready(room=dict(room, disk=20.))


def test_queue_sees_a_live_run_of_an_earlier_queue(tmp_path, monkeypatch):
    job, = nonlinear_queue.ordered([queue_job("M0", "Gorkha", "XY")])
    inner = tmp_path / nonlinear_queue.run_name(job) / "M0_Gorkha_XY_ULS_1"
    inner.mkdir(parents=True)
    monkeypatch.setattr(nonlinear_queue, "alive", lambda folder: folder == inner)
    assert nonlinear_queue.state(tmp_path, job, set()) == "RUNNING"


def test_queue_holds_after_two_failures_in_a_row(tmp_path):
    assert not nonlinear_queue.hold(tmp_path, [False]) and not nonlinear_queue.hold(tmp_path, [False, True, False])
    assert not (tmp_path / "PAUSE_STARTS").exists()
    assert nonlinear_queue.hold(tmp_path, [True, False, False]) and "two runs" in (tmp_path / "PAUSE_STARTS").read_text("utf8").lower()


def test_queue_notices_that_the_pc_slept():
    assert not nonlinear_queue.slept(1000., 1021.) and nonlinear_queue.slept(1000., 5000.)


def test_queue_lock_of_a_dead_queue_is_replaced(tmp_path):
    lock = tmp_path / "Queue.lock"
    lock.write_text("999999999")
    nonlinear_queue.take(lock)
    assert lock.read_text() == str(nonlinear_queue.os.getpid())
    with pytest.raises(SystemExit, match="already"):
        nonlinear_queue.take(lock, owner=lambda pid: True)


def test_queue_prepares_a_run_before_it_starts(tmp_path, monkeypatch):
    job, = nonlinear_queue.ordered([queue_job("M0", "Gorkha", "XY")])
    root, calls = tmp_path / nonlinear_queue.nonlinear_run.BASE / "Nonlinear_M0_M6", []

    def fake(call, **k):
        calls.append(call)
        folder = root / "Prepared" / nonlinear_queue.run_name(job)
        folder.mkdir(parents=True)
        (folder / "Identity.json").write_text("{}")
    monkeypatch.setattr(nonlinear_queue.subprocess, "run", fake)
    assert nonlinear_queue.prepared(tmp_path, root, job) and nonlinear_queue.prepared(tmp_path, root, job)
    assert len(calls) == 1 and "--run" not in calls[0]


def test_publisher_takes_each_finished_run_once(tmp_path):
    rows = nonlinear_queue.ordered([queue_job(f"M{i}", "Kobe", "XY", k) for i in range(2) for k in (1, 2)])
    now = 1e10
    assert nonlinear_publish.pending(tmp_path, rows, now) == []
    for row in rows[:3]:
        folder = tmp_path / "Runs" / nonlinear_queue.run_name(row)
        folder.mkdir(parents=True)
        (folder / "Finished.json").write_text("{}")
    (tmp_path / "Published").mkdir()
    (tmp_path / "Published" / f"{nonlinear_publish.label(rows[0])}.json").write_text("{}")
    assert [(n, r["layout"], r["part"]) for n, r in nonlinear_publish.pending(tmp_path, rows, now)] == [(2, "M1", 1), (3, "M0", 2)]
    assert nonlinear_publish.pending(tmp_path, rows, (folder / "Finished.json").stat().st_mtime + 10) == []       # still being compressed
    assert nonlinear_publish.page_name(3, rows[2]) == "003_M0_Kobe_XY_2" and len({nonlinear_publish.label(r) for r in rows}) == 4


def test_published_pages_also_reach_the_program_folder(tmp_path, monkeypatch):
    site, program, calls = tmp_path / "Site", tmp_path / "Program", []
    page = site / nonlinear_publish.RESULTS / "Runs/001_M0_Kobe_XY/README.md"
    page.parent.mkdir(parents=True)
    page.write_text("new")
    ra = type("Archive", (), dict(SITE=site, copy_to_program=staticmethod(lambda: calls.append(1))))
    monkeypatch.setattr(nonlinear_publish, "ROOT", program)
    nonlinear_publish.keep_local(ra)
    assert (program / page.relative_to(site)).read_text() == "new" and calls == [1]
    page.write_text("newer")
    (program / ".git").write_text("a working copy gets the pages with the next fetch")
    nonlinear_publish.keep_local(ra)
    assert (program / page.relative_to(site)).read_text() == "new" and calls == [1]


def test_publisher_never_touches_the_place_of_the_present_building():
    import results_archive

    before = results_archive.SITE, results_archive.RESULTS
    try:
        ra = nonlinear_publish.archive(Path("X"))
        assert ra.SITE == Path("X/Site") and all("DEPTH650_4000/QuickResults" not in v for v in (ra.RESULTS, ra.SUMMARIES, *ra.SPARSE))
    finally:
        results_archive.SITE, results_archive.RESULTS = before


def test_report_lists_the_beam_bars_that_changed(tmp_path):
    def tables(name, cage):
        folder = tmp_path / name
        folder.mkdir()
        fibres = [[-100., 450., 804.25], [100., 450., 804.25], [0., 0., 201.06], [0., 287.5, 201.06], [0., -287.5, 201.06], [-100., -450., 314.16], [0., -450., 314.16], [100., -450., 314.16]]
        for file, rows in (("Sections.csv", [dict(id=i, width_mm=950, depth_mm=1150, link_mm=10, pitch_mm=100 if i == "a" else 75, legs_y=4, fibres_y_z_mm_area_mm2=json.dumps(fibres)) for i in "ab"]),
                           ("Map.csv", [dict(kind="BEAM", member="7", zone="START", indices="[1]", matched_id=cage), dict(kind="BEAM", member="8", zone="END", indices="[2]", matched_id="a")])):
            with (folder / file).open("w", newline="") as f:
                w = csv.DictWriter(f, list(rows[0]))
                w.writeheader(), w.writerows(rows)
        return folder

    line, = report_layouts.beam_bar_rows(tables("now", "b"), tables("before", "a"), {"7": 51.8})
    assert (line["beam"], line["zone"], line["z_m"], line["size"]) == ("7", "START", 51.8, "950 × 1,150")
    assert (line["top"], line["bottom"], line["side"], line["hoops"], line["hoops_before"]) == ("2 × 32", "3 × 20", "3 × 16", "10 at 75, 4 legs", "10 at 100, 4 legs")


def test_report_counts_the_upper_case_of_every_layout():
    beam = lambda name, zone, use: dict(beam=name, zone=zone, z_m=51.8, use=use, reason="")
    column = lambda name, use, factor: dict(column=name, storey=12, use=use, reason="", brace_factor=factor)
    found = {"M0": dict(beams=[beam("1", "END", 1.)], columns=[column("a", .98, 1.)]),
             "M5": dict(beams=[beam("7", "START", 1.2), beam("7", "END", 1.1), beam("8", "END", .9)], columns=[column("a", 1.67, 2.75), column("b", 1.2, 2.75), column("c", .5, 1.)])}
    none, m5 = report_layouts.upper_case(found)
    assert (none["layout"], none["beams_over"], none["columns_over"], none["column_storeys"]) == ("M0", 0, 0, "")
    assert (m5["beams_over"], m5["beams_use"], m5["columns_over"], m5["columns_use"], m5["column_storeys"]) == (1, 1.2, 2, 1.67, "12")
    assert "M5 2" in report_layouts.upper_words([none, m5]) and "M0" not in report_layouts.upper_words([none, m5])


def test_common_beam_bars_take_the_most_of_every_face():
    hoops = lambda area, reason="": dict(hoop_mm=10., legs=4, spacing_mm=100., provided_mm2_per_m=area, use=.9, reason=reason)
    row = lambda zone, segments, top, bottom, side, area: dict(beam="7", zone=zone, segments=segments, top=top, bottom=bottom, side=side, hoops=hoops(area), reason="", use=.9)
    ok, over = dict(beam="7", zone="START", use=.8, reason=""), dict(beam="7", zone="START", use=1.2, reason="PRESENT_BARS_TOO_SMALL")
    designs = dict(M0=dict(beams=[row("START", [1, 2], [7, 32., 1], [8, 20., 1], [3, 16.], 3000)], beams_present_bars=[over]),
                   M5=dict(beams=[row("START", [1, 2], [6, 32., 1], [6, 25., 1], [2, 16.], 4000), row("MIDDLE", [3], [4, 25., 1], [4, 25., 1], [2, 16.], 1000)], beams_present_bars=[ok]))
    places = [dict(kind="BEAM", member="7", zone="START", indices="[1, 2]"), dict(kind="BEAM", member="7", zone="MIDDLE", indices="[3]"), dict(kind="BEAM", member="8", zone="START", indices="[9]"),
              dict(kind="COLUMN", member="7", zone="", indices="[1]")]
    out = common_bars.beam_changes(designs, places)
    assert set(out) == {("7", "START"), ("7", "MIDDLE")}
    first = out["7", "START"]
    assert (first["top"], first["bottom"], first["side"], first["hoops"]["provided_mm2_per_m"], first["segments"]) == ([7, 32., 1], [6, 25., 1], [3, 16.], 4000, [1, 2])
    assert designs["M0"]["beams"][0]["bottom"] == [8, 20., 1]
    assert common_bars.beam_changes(dict(M5=designs["M5"]), places) == {}


def test_dampers_replace_exactly_their_own_legs():
    leg = lambda n, **p: dict(source_frame=str(n), parameters=dict(Cd=5200, alpha=.4, K=362478.46104403114) | p)
    review = dict(layout="M2", proposed=[leg(n) for n in range(20)])
    devices = nonlinear_run.damper_list(review, "M2", [str(n) for n in range(20)], 500)
    assert len(devices) == 20 and devices[0] == dict(leg(0), kind="FVD", tag=501, nominal_cd=5200., cd_factor=1.)
    for wrong in (dict(review, layout="M4"), dict(review, proposed=[leg(n) for n in range(19)]), dict(review, proposed=[leg(n, Cd=6000) for n in range(20)])):
        with pytest.raises(ValueError):
            nonlinear_run.damper_list(wrong, "M2", [str(n) for n in range(20)], 500)


def test_the_bars_of_all_layouts_need_a_pass_in_every_layout():
    kinds = nonlinear_setup.CHECKED
    good = {k: [dict(use=.9, reason="")] for k in kinds}
    nonlinear_setup.all_pass({"M0": good, "M1": good})
    with pytest.raises(ValueError, match="M1.*walls_present_bars"):
        nonlinear_setup.all_pass({"M0": good, "M1": dict(good, walls_present_bars=[dict(use=1.02, reason="PRESENT_BARS_TOO_SMALL")])})


def test_horizontal_bars_are_raised_once_and_web_bars_run_down(monkeypatch):
    bars = {n: dict(pier=n, stack="S", z_m=z, thickness_mm=600., web_bars=[16., 150.], web_ratio=.00447, horizontal_bars=[16., 100.], horizontal_ratio=.0067)
            for n, z in (("low", 0.), ("mid", 4.), ("top", 8.))}

    def check(_, held, **__):
        weak = lambda n: n == "top" and held[n]["web_ratio"] < .005
        flat = lambda n: n == "low" and held[n]["horizontal_ratio"] < .008
        return [dict(pier=n, horizontal_use=1.05 if flat(n) else .9, horizontal_bars=[20., 125.], horizontal_ratio=.0084,
                     reason="OUT_OF_PLANE_BENDING" if weak(n) else "PRESENT_HORIZONTAL_BARS_TOO_SMALL" if flat(n) else "") for n in held]

    monkeypatch.setattr(check_trials, "held_walls", check)
    new, changed, out = check_trials.raised_walls(None, bars)
    assert {n: tuple(w["web_bars"]) for n, w in new.items()} == dict.fromkeys(bars, (20., 200.)) and not any(r["reason"] for r in out)
    assert new["low"]["horizontal_bars"] == [20., 125.] and new["mid"]["horizontal_bars"] == [16., 100.] and set(changed) == set(bars)
    assert bars["top"]["web_bars"] == [16., 150.]                                                  # the present bars stay as they were


def _pack():
    """One beam zone of 650 x 1,050 mm with five 32 mm bars at the top and three at the bottom, and one column with four 36 mm bars."""
    beam = [(y, 403., 804.25) for y in (-268., -134., 0., 134., 268.)] + [(y, -403., 804.25) for y in (-268., 0., 268.)] + [(-276., 0., 201.06), (276., 0., 201.06)]
    column = [(y, z, 1017.88) for y in (-576., 576.) for z in (-576., 576.)]
    section = lambda kind, width, depth, bars, link, pitch, legs, cover: dict(
        kind=kind, width_mm=str(width), depth_mm=str(depth), fck_MPa="45.0", fy_MPa="550", cover_mm=str(cover), link_mm=str(link), pitch_mm=str(pitch),
        tie_bar_mm="32", legs_y=str(legs), legs_z="5", bars=str(len(bars)), fibres_y_z_mm_area_mm2=json.dumps(bars))
    return dict(steel_fy_MPa=550., sections=dict(b=section("BEAM", 650., 1050., beam, 10., 100, 4, 25), c=section("COLUMN", 1300., 1300., column, 12., 75, 8, 40)),
                frame_map=[dict(kind="BEAM", matched_id="b", member="7", zone="START", indices=[3, 4]), dict(kind="COLUMN", matched_id="c", member="20", zone="", indices=[19])],
                coupling_beams=[dict(beam="X6", fck_MPa=45., diagonal_hoops_mm=[10, 32, 4])], walls=[])


def _linear():
    return dict(beams=[dict(beam="7", zone="START", z_m=4., use=.9)], beams_present_bars=[], columns=[dict(segment=19, z_m=0., N_kN=20000.)],
                columns_present_bars=[dict(column="20", use=.4)])


def test_the_bar_pack_gives_the_rows_of_a_bar_design():
    from components.nbc105.rc_section_design import bar_area, table_19
    from components.nonlinear_time_history.record_demands import FRAME_TAG, shear_strengths

    design = nonlinear_report.design_rows(_pack(), _linear())
    beam, column = design["beams"][0], design["columns"][0]
    assert (beam["top_effective_mm"], beam["bottom_effective_mm"], beam["segments"], beam["use"]) == (928., 928., [3, 4], .9)
    assert beam["hoops"]["provided_mm2_per_m"] == pytest.approx(4 * bar_area(10.) * 10)                 # four legs carry the vertical shear, not the five levels
    assert beam["hoops"]["concrete_MPa"] == pytest.approx(table_19(100 * 3 * 804.25 / (650 * 928), 45.))   # the face with fewer bars
    assert beam["Mr_hogging_kNm"] > 1.4 * beam["Mr_sagging_kNm"] > 0
    assert (column["size_mm"], column["segment"], column["N_kN"], column["use"]) == (1300., 19, 20000., .4) and column["Mr_kNm"] > 0
    found = shear_strengths(design)
    stress = beam["hoops"]["concrete_MPa"] + .87 * 415 * 4 * bar_area(10.) / 100 / 650
    assert found[FRAME_TAG + 3] == found[FRAME_TAG + 4] == pytest.approx(stress * 650 * 928 / 1e3)


def test_the_strength_table_uses_the_section_of_the_model():
    from components.nbc105 import member_strengths

    pack = _pack()
    rows = member_strengths.concrete_rows(nonlinear_report.design_rows(pack, _linear()))
    assert [(r["element"], r["size"], r["hoops"]) for r in rows] == [("Beams", "650 × 1050", "10@100"), ("Columns", "1300 × 1300", "12@75")]
    assert all(r["fcc_low_MPa"] > r["cylinder_MPa"] == 36. for r in rows)
    pack["sections"]["b"]["pitch_mm"] = "200"
    wider = member_strengths.concrete_rows(nonlinear_report.design_rows(pack, _linear()))[0]
    assert 36. < wider["fcc_low_MPa"] < rows[0]["fcc_low_MPa"]


def test_the_highest_use_of_every_check_leads_the_list():
    rows = [dict(check="drift", use=.3, member="X"), dict(check="beam_shear", use=.7, member="1"), dict(check="drift", use=.5, member="Y")]
    assert [(r["check"], r["member"]) for r in nonlinear_report.highest(rows)] == [("beam_shear", "1"), ("drift", "Y")]


def test_a_run_starts_without_a_command_window_and_keeps_its_log(tmp_path):
    import subprocess
    root = tmp_path / "OutriggerBeams/T1/Nonlinear"
    root.mkdir(parents=True)
    text = nonlinear_run.launcher(tmp_path, "Chi-Chi", "YX").read_text(encoding="utf-8")
    assert (root / "Run_Chi-Chi_YX.cmd").is_file() and 'start "" ' in text and "pythonw.exe" in text and '"%~dp0Run_Chi-Chi_YX.log"' in text
    assert "python.exe" not in text and "OPENSEES_LINTEL_FY_MPA=550" in text
    (tmp_path / nonlinear_run.BASE / nonlinear_setup.ALL).mkdir()
    second = nonlinear_run.launcher(tmp_path, "Kobe", "XY", "M6", nonlinear_setup.ALL, 2)
    assert second.name == "Run_M6_Kobe_XY_2.cmd" and '"Kobe" XY --part 2 --layout M6 --place Nonlinear_M0_M6 --run' in second.read_text(encoding="utf-8")
    log = tmp_path / "a.log"
    code = f"import sys; sys.path.insert(0, {str(FOLDER)!r}); import os, nonlinear_run; nonlinear_run.to_log({str(log)!r}); print('from Python'); os.write(2, b'from the solver')"
    done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout == done.stderr == ""
    assert {"from Python", "from the solver"} == set(log.read_text(encoding="utf-8").replace("solver", "solver\n").split("\n")) - {""}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows background launcher")
def test_trial_worker_outlives_launch_window_without_console(tmp_path):
    """Use a harmless stand-in in an empty study tree. No solver or real launch files."""
    import subprocess
    import time
    if not Path(sys.executable).with_name("pythonw.exe").exists():
        pytest.skip("No windowless interpreter")
    folder = tmp_path / "OutriggerBeams/T1/Nonlinear"
    folder.mkdir(parents=True)
    (folder.parent / "Engine").mkdir()
    marker = folder / "parent_done"
    (folder / "nonlinear_run.py").write_text(
        "from pathlib import Path\nimport ctypes, sys, time\n"
        "root = Path(__file__).parent\n"
        "assert not ctypes.windll.kernel32.GetConsoleWindow()\n"
        "for _ in range(150):\n"
        "    if (root / 'parent_done').exists(): break\n"
        "    time.sleep(0.05)\n"
        "else: sys.exit(2)\n"
        "Path(sys.argv[sys.argv.index('--log')+1]).write_text('background')\n", encoding="utf-8")
    script = nonlinear_run.launcher(tmp_path, "Chi-Chi", "YX")
    subprocess.run(["cmd.exe", "/d", "/c", script.name], cwd=folder,
                   creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=12)
    marker.touch()
    log = folder / "Run_Chi-Chi_YX.log"
    for _ in range(160):
        if log.exists() and log.read_text() == "background":
            return
        time.sleep(.05)
    pytest.fail("No background completion after the launcher exited")


def test_trial_revit_damper_legs():
    """Use the apex, never the original full diagonal. A matching device count is insufficient."""
    from components.ui.assignment_geometry import read_snapshot

    legs = read_snapshot()["layouts"]["M4"]["legs"]
    devices, frames, nodes = [], [], {}

    def node(xyz):
        key = str(len(nodes) + 1)
        nodes[key] = xyz
        return key

    for leg in legs:
        i, j = map(node, leg.get("host", [leg["a"], leg["b"]]))
        frames.append(dict(category="BRACE", object=leg["object_id"], nodes=[i, j],
                           properties=dict(round_m=[.4064, .02])))
        if leg["kind"] == "FVD":
            devices.append(dict(kind="FVD", tag=leg["tag"], storey=leg["storey"], bay=leg["bay"],
                                source_frame=leg["object_id"], node_i=i, node_j=node(leg["b"]),
                                cd_factor=1., parameters={k: leg[k] for k in ("Cd", "K", "alpha")}))

    def check(items):
        return studio_and_revit._check_legs("M4", legs, items, frames, nodes)

    assert check(devices) == (36, 20)
    original = next(f for f in frames if f["object"] == devices[0]["source_frame"])
    for change in (dict(node_j=original["nodes"][1]), dict(source_frame=devices[1]["source_frame"]),
                   dict(tag=devices[1]["tag"]), dict(cd_factor=.99), dict(storey=0)):
        with pytest.raises(ValueError):
            check([dict(devices[0], **change), *devices[1:]])
    with pytest.raises(ValueError):
        check(devices[1:])


def test_roof_diagonals_take_the_bars_of_the_lower_storeys():
    held = dict(beam="R", diagonal_angle_deg=9.6, diagonal_bars=[10, 32], diagonal_hoops_mm=[10, 36, 4], diagonal_provided_mm2=8042.47719318987, design_strength_kN=1283.5607867950628, fck_MPa=45.)
    lower = dict(held, beam="L", diagonal_angle_deg=27.1, diagonal_bars=[10, 36], diagonal_hoops_mm=[10, 32, 4], diagonal_provided_mm2=10178.760197630929, design_strength_kN=4437.496428072758)
    use = lambda r, l: dict(coupling_beams_present_bars=[dict(beam="R", use=r, reason=""), dict(beam="L", use=l, reason="")])
    out = common_bars.roof_diagonals([use(.94, .9), use(1.08, .9)], [held, lower])
    assert set(out) == {"R"} and out["R"]["diagonal_bars"] == [10, 36] and out["R"]["diagonal_angle_deg"] == 9.6            # same angle, the cage of the storeys below
    assert out["R"]["design_strength_kN"] == pytest.approx(1.74 * .55 * 10178.760197630929 * math.sin(math.radians(9.6)))
    assert out["R"]["design_strength_kN"] / held["design_strength_kN"] == pytest.approx(36 ** 2 / 32 ** 2)
    assert out["R"]["end_from_opening_mm"] < 2000 and out["R"]["top_cover_mm"] >= 40                                         # 54 bar diameters fit in the 2 m pier and below the roof
    assert common_bars.roof_diagonals([use(.94, .9)], [held, lower]) == {}
    with pytest.raises(ValueError, match="still over"):
        common_bars.roof_diagonals([use(1.4, .9)], [held, lower])
    with pytest.raises(ValueError, match="steep"):
        common_bars.roof_diagonals([use(.9, 1.1)], [held, lower])


def test_hoops_go_up_where_only_the_hoops_are_too_small():
    held = {("A", "START"): dict(link_mm="10.0", legs_y="4", pitch_mm="100.0"), ("A", "MIDDLE"): dict(link_mm="12.0", legs_y="4", pitch_mm="250.0"), ("B", "END"): dict(link_mm="10.0", legs_y="4", pitch_mm="75.0")}
    row = lambda beam, zone, bending, hoop: dict(beam=beam, zone=zone, bending_use=bending, hoop_use=hoop, use=max(bending, hoop), reason="x" if max(bending, hoop) > 1 else "")
    designs = [dict(beams_present_bars=[row("A", "START", .9, 1.02), row("A", "MIDDLE", .5, .8), row("B", "END", .9, .9)]), dict(beams_present_bars=[row("A", "START", .8, 1.2), row("A", "MIDDLE", .5, 1.01), row("B", "END", .9, 1.)])]
    out = common_bars.stronger_hoops(designs, held)
    assert out == {("A", "START"): (10., 4, 75.), ("A", "MIDDLE"): (12., 4, 200.)}                      # the least steel that fits, with no wider spacing and no thinner bar
    with pytest.raises(ValueError, match="hoops"):
        common_bars.stronger_hoops([dict(beams_present_bars=[row("B", "END", .9, 4.)])], held)


def test_new_hoops_reach_the_tables_and_shared_cages_split(tmp_path):
    bars = [[-264., 399., 1256.6370614359173], [264., -399., 1256.6370614359173]]
    frames = SimpleNamespace(signature=lambda s: s, ident=lambda s: f"{s[6]:g}-{s[7]:g}-{s[9]}".ljust(16, "0"),
                             row_record=lambda code, s: dict(id=code, kind=s[0], width_mm=s[1], depth_mm=s[2], fck_MPa=s[3], cover_mm=s[5], link_mm=s[6], pitch_mm=s[7], tie_bar_mm=s[8], legs_y=s[9], legs_z=s[10],
                                                            fibres_y_z_mm_area_mm2=json.dumps(s[4])))
    section = {k: str(v) for k, v in frames.row_record("old", ("BEAM", 650., 1050., 45., bars, 25, 10., 100., 40, 4, 5)).items()}
    places = [dict(kind="BEAM", member=m, zone="START", indices="[1]", matched_id="old", hoop_change="0") for m in "AB"]
    for name, table in (("Sections.csv", [section]), ("Map.csv", places)):
        with (tmp_path / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
    common_bars.put_cages(tmp_path, {("A", "START"): (10., 4, 75.)}, {}, frames)
    read = lambda name: list(csv.DictReader((tmp_path / name).open(encoding="utf-8")))
    assert [(r["member"], r["matched_id"], r["hoop_change"]) for r in read("Map.csv")] == [("A", "10-75-4000000000", "1"), ("B", "old", "0")]
    assert {r["id"]: (r["link_mm"], r["pitch_mm"]) for r in read("Sections.csv")} == {"old": ("10.0", "100.0"), "10-75-4000000000": ("10.0", "75.0")}
    assert json.loads(read("Sections.csv")[1]["fibres_y_z_mm_area_mm2"]) == bars


def cage(depth, width, main, sides, size=16.):
    """Bars of a beam: a row of three at the top and at the bottom, and ``sides`` levels between them."""
    z, x = depth / 2 - 41 - main / 2, width / 2 - 41 - main / 2
    bars = [[a, up * z, math.pi * main ** 2 / 4] for up in (1, -1) for a in (-x, 0., x)]
    return bars + [[a * (width / 2 - 41 - size / 2), level, math.pi * size ** 2 / 4] for level in sides for a in (-1, 1)]


def test_side_face_rule_sees_bars_that_stand_too_far_apart():
    # 650 x 950 with two bars per face at a third of the depth: 317 mm between them, IS 456 allows 300 mm
    wide = common_bars.side_face(650., 950., cage(950., 650., 25., (-950 / 6, 950 / 6)))
    assert wide["per_face"] == 2 and wide["spacing_mm"] == pytest.approx(950 / 3) and wide["use"] == pytest.approx(950 / 900)
    near = common_bars.side_face(650., 1050., cage(1050., 650., 25., (-262.5, 0., 262.5)))
    assert near["per_face"] == 3 and near["area_mm2"] == pytest.approx(6 * math.pi * 64) and near["needed_mm2"] == pytest.approx(682.5) and near["use"] < 1
    assert common_bars.side_face(650., 950., cage(950., 650., 25., ()))["use"] == math.inf                    # deeper than 750 mm and no side bars
    assert common_bars.side_face(300., 700., cage(700., 300., 25., ()))["use"] == 0.                          # the rule starts above 750 mm


def test_new_side_bars_stand_evenly_between_the_main_bars():
    old = cage(1150., 950., 32., (-287.5, 0., 287.5))
    new = common_bars.with_sides(old, 1150., 950., 6, 28.)
    levels = sorted({round(b[1], 6) for b in new})
    assert len(levels) == 8 and max(b - a for a, b in zip(levels, levels[1:])) == pytest.approx(2 * 518 / 7)
    assert [b for b in new if abs(b[1]) > 500] == [b for b in old if abs(b[1]) > 500]                          # the main bars stay
    assert sum(b[2] for b in new) - sum(b[2] for b in old) == pytest.approx(12 * math.pi * 14 ** 2 - 6 * math.pi * 8 ** 2)
    assert common_bars.side_face(950., 1150., new)["per_face"] == 6


def test_every_beam_gets_its_side_bars_and_the_brace_beams_get_more():
    cages = {"a": dict(width_mm="650.0", depth_mm="950.0", fibres_y_z_mm_area_mm2=json.dumps(cage(950., 650., 25., (-950 / 6, 950 / 6)))),
             "b": dict(width_mm="650.0", depth_mm="1050.0", fibres_y_z_mm_area_mm2=json.dumps(cage(1050., 650., 25., (-262.5, 0., 262.5)))),
             "c": dict(width_mm="950.0", depth_mm="1150.0", fibres_y_z_mm_area_mm2=json.dumps(cage(1150., 950., 32., (-287.5, 0., 287.5))))}
    places = [dict(kind="BEAM", member=m, zone="START", matched_id=i) for m, i in (("1", "a"), ("2", "b"), ("3", "c"), ("4", "c"))]
    assert common_bars.side_changes(places, cages, {"4"}) == {"1": (3, 16.), "4": common_bars.CHORD}


def test_the_forces_of_the_runs_also_ask_for_hoops():
    places = [dict(kind="BEAM", member="A", zone="START", indices="[1, 2]"), dict(kind="BEAM", member="A", zone="MIDDLE", indices="[3]"), dict(kind="COLUMN", member="A", zone="", indices="[1]")]
    estimate = [dict(beam="A", piece="1", estimated_use="0.8"), dict(beam="A", piece="2", estimated_use="0.935"), dict(beam="A", piece="3", estimated_use="0.4")]
    runs = common_bars.run_uses(estimate, places)
    assert runs == {("A", "START"): pytest.approx(.935 / .85), ("A", "MIDDLE"): pytest.approx(.4 / .85)}
    held = {("A", "START"): dict(link_mm="10.0", legs_y="4", pitch_mm="100.0"), ("A", "MIDDLE"): dict(link_mm="10.0", legs_y="4", pitch_mm="200.0")}
    fine = [dict(beams_present_bars=[dict(beam="A", zone=z, bending_use=.9, hoop_use=.9, use=.9, reason="") for z in ("START", "MIDDLE")])]
    assert common_bars.stronger_hoops(fine, held) == {}
    assert common_bars.stronger_hoops(fine, held, runs) == {("A", "START"): (10., 4, 75.)}
