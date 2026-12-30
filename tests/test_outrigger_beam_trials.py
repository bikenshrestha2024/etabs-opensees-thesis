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
import hinge_check
import nonlinear_report
import nonlinear_run
import nonlinear_setup
import recorded_pulls
import screen_sizes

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


def test_brace_ends_are_hinges_in_both_models():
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
    base = dict(dt_s=.0025, inherent_damping_ratio=.025, full_recorders=True, x_path="a", pair_id="Kocaeli", expected_model_sha256="0")
    assert nonlinear_run.differences(dict(base, x_path="b", pair_id="Gorkha", expected_model_sha256="1"), base) == []
    assert nonlinear_run.differences(dict(base, dt_s=.005, extra=1), base) == ["dt_s", "extra"]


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
    log = tmp_path / "a.log"
    code = f"import sys; sys.path.insert(0, {str(FOLDER)!r}); import os, nonlinear_run; nonlinear_run.to_log({str(log)!r}); print('from Python'); os.write(2, b'from the solver')"
    done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout == done.stderr == ""
    assert {"from Python", "from the solver"} == set(log.read_text(encoding="utf-8").replace("solver", "solver\n").split("\n")) - {""}
