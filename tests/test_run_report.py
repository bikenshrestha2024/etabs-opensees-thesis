"""Tables, Excel workbook and Word report of one run, from small saved files. No solver is started."""
import csv
import json
import shutil

import numpy as np
import pytest

from components.nonlinear_time_history import aci_wall_shear, full_recorders, material_states, member_histories, report_tables, result_book, run_report

TIME = np.arange(6) * 0.02
WAVE = np.array([0., 1., -1., .5, -.5, 0.])


def _csv(path, columns):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values()))


def _peaks(data, native, file, tags, channels, low, high):
    """One envelope file: minimum, maximum and absolute rows."""
    low, high = np.array(low, float), np.array(high, float)
    np.savetxt(data / file, [low.ravel(), high.ravel(), np.maximum(abs(low), abs(high)).ravel()])
    native.append(dict(file=file, tags=tags, source=[str(t % 100) for t in tags], request=[], channels=channels))


@pytest.fixture
def run_folder(tmp_path):
    """Two storeys with one beam and one column each, one wall pier, coupling beam, brace and damper."""
    run, data = tmp_path / "M9" / "a" / "b" / "run", tmp_path / "M9" / "a" / "b" / "run" / "NONLINEAR_RC" / "XY"
    data.mkdir(parents=True)
    plan = dict(event="Kobe", orientation="XY", limit_state="ULS", level="NONLINEAR_RC", damping_percent=2.5, beam_axial=1e-5)
    damper = dict(axis="X", bay="4-FG", storey=2, tag=710001, source_frame="12", kind="FVD", parameters=dict(Cd=100., K=1e5, alpha=1.))
    (run / "Inputs.json").write_text(json.dumps(dict(plan=plan, layout="M9", devices=[damper], records=[dict(duration=.1)])))
    (run / "Completed.json").write_text(json.dumps(dict(status="COMPLETED_FULL_RECORD", energy_balance=dict(status="PASS", max_relative_error=2e-4))))
    main = dict(time_s=TIME, base_shear_X_kN=400 * WAVE, base_shear_Y_kN=200 * WAVE)
    forces = dict(time_s=TIME)
    for k in (1, 2):
        for a, scale in (("X", 1.), ("Y", .5)):
            main.update({f"Storey_{k}_U{a}_m": .01 * k * scale * WAVE, f"Storey_{k}_U{a}_absolute_accel_m_s2": 2 * k * scale * WAVE,
                         f"Storey_{k}_drift_{a}": .02 * k * scale * WAVE})
        for g in ("total", *full_recorders.GROUPS):
            share = dict(total=1., walls=.75, columns=.25).get(g, 0.)
            forces.update({f"S{k}_{g}_{q}": share * v / k * WAVE for q, v in
                           dict(VX_kN=400., VY_kN=200., N_kN=0., MX_kNm=900., MY_kNm=800.).items()})
    _csv(data / "Building_Nonlinear_history.csv", main)
    _csv(data / full_recorders.STOREY, forces)
    _csv(data / full_recorders.BEAMS, {"time_s": TIME, "L7_V_kN": 90 * WAVE, "L7_slip_m": .003 * WAVE})
    _csv(data / full_recorders.BRACES, {"time_s": TIME, "B9_N_kN": np.where(WAVE > 0, 700, 1000) * WAVE, "B9_extension_m": .004 * WAVE})
    (data / "Buckling_Braces.json").write_text(json.dumps(dict(braces=[dict(
        source="9", tag=100009, buckling_kN=1000., yield_kN=1400., length_m=7., slenderness=50.)])))
    _csv(data / "Device_Accepted_Step_History.csv", dict(
        time_s=TIME, element_tag=[710001] * 6, relative_displacement_m=.01 * WAVE, relative_velocity_m_s=2 * WAVE, signed_force_kN=200 * WAVE))
    zero = np.zeros(6)
    _csv(data / "Energy_Balance.csv", dict(
        time_s=TIME, input_kJ=10 * TIME, gravity_work_kJ=zero, kinetic_kJ=TIME, rayleigh_kJ=4 * TIME, strain_hysteretic_kJ=4 * TIME,
        device_kJ=TIME, sum_kJ=10 * TIME, error_kJ=zero, relative_error=zero))
    native, ends = [], [f"{c}_{e}" for e in "IJ" for c in full_recorders.LOCAL]
    # N, Vy, Vz, T, My, Mz at end I and then at end J. End J has the axial force positive in tension.
    beam_low = [[-30, -1, -50, -3, -400, 0, -20, -1, -60, -4, -300, 0], [-10, 0, -40, 0, -100, 0, -5, 0, -40, 0, -100, 0]]
    beam_high = [[20, 2, 55, 3, 350, 0, 30, 1, 45, 4, 250, 0], [5, 0, 40, 0, 100, 0, 10, 0, 40, 0, 100, 0]]
    turn = ["axial_m", "theta_z_I", "theta_z_J", "theta_y_I", "theta_y_J", "twist"]
    for name, first in (("Beam", 100001), ("Column", 100011)):
        tags = [first, first + 1]
        _peaks(data, native, f"{name}_Peak_Local_Force.out", tags, ends, beam_low, beam_high)
        _peaks(data, native, f"{name}_Peak_Chord_Rotation.out", tags, turn, [[0, 0, 0, -.004, 0, 0], [0] * 6], [[0, 0, 0, 0, .006, 0], [0] * 6])
    _peaks(data, native, "Beam_Peak_Cover_I_Top_5.out", [100001], ["cover_stress_kN_m2", "cover_strain"], [[-30000, -.004]], [[0, .001]])
    _peaks(data, native, "Slab_Peak_Force_Per_Metre.out", [103001], [f"{q}_{p}" for p in range(1, 5) for q in full_recorders.SLAB],
           [[-k for k in range(32)]], [[0] * 32])
    storey_of = {"100001": 0, "100002": 1, "100011": 0, "100012": 1, "103000": 0, "103001": 1, "100009": 1}
    (data / full_recorders.INDEX).write_text(json.dumps(dict(
        native=native, storey_of=storey_of, storey_base_z_m=[0., 3.], frame_tag_base=100001, through_s=.1, wall_shell_tags={"0": 103000})))
    groups, columns = [], []

    def group(category, members, channels, values, **more):
        groups.append(dict(category=category, channels=channels, members=members, first=len(columns), **more))
        columns.extend(values)

    beam = ["N", "VY", "VZ", "T", "MY_I", "MZ_I", "MY_J", "MZ_J", "theta_y_I", "theta_y_J", "EPS_I", "KY_I", "EPS_J", "KY_J", "lengthening_m"]
    for category, first in (("BEAM", 100001), ("COLUMN", 100011)):
        names = beam if category == "BEAM" else [*beam[:10], "EPS_I", "KZ_I", "KY_I", "EPS_J", "KZ_J", "KY_J"]
        group(category, [str(first % 100), str(first % 100 + 1)], names, [(k + 1) * WAVE * (.001 if "EPS" in n or "_m" in n else 1.)
                                                                       for k in range(2) for n in names], tags=[first, first + 1])
    group("COUPLING BEAM", ["7"], list(member_histories.COUPLING), [90 * WAVE, 5 * WAVE, 2 * WAVE, WAVE, 10 * WAVE, 0 * WAVE, .003 * WAVE],
          tags=[9400001], length_m=[2.])
    group("WALL", ["0"], ["first_vertical_strain", "last_vertical_strain", "curvature", "shear_deformation", "first_vertical_stress",
                          "last_vertical_stress"], [.001 * WAVE, -.002 * WAVE, .01 * WAVE, 1e-4 * WAVE, 5000 * WAVE, 6000 * WAVE], tags=[103000])
    group("PIER", ["X0_Z0-3_X0-2@0", "X0_Z0-3_X0-2@1.5"], list(member_histories.PIER),
          [v * s * WAVE for s in (1., .5) for v in (300., 5000., 900., 20., 30., 40.)])
    np.column_stack([TIME, *columns]).astype("<f4").tofile(data / member_histories.DATA)
    (data / member_histories.INDEX).write_text(json.dumps(dict(columns=1 + len(columns), groups=groups)))
    _csv(data / "Coupling_Beam_Checks.csv", dict(
        beam=["7"], storey=["Story1"], bay=["W21"], shear_kN=[90.], capacity_kN=[100.], shear_ratio=[.9], hinge_rotation_rad=[.0015],
        plateau_rad=[.045], strength_loss_rad=[.065], screen=["NOT_YIELDED"]))
    _csv(data / "Wall_Pier_Checks.csv", dict(
        pier=["X0_Z0-3_X0-2"], z_min_m=[0.], length_mm=[2000.], thickness_mm=[600.], shear_kN=[310.], stress_MPa=[5.], stress_limit_MPa=[4.],
        stress_ratio=[1.25], steel_needed_mm2=[""], steel_provided_mm2=[402.], screen=["STRESS_ABOVE_LIMIT"]))
    _csv(data / "Wall_Plane_Checks.csv", dict(
        plane=["X0_Z0-3_X0-8"], z_min_m=[0.], piers=[2], net_area_m2=[3.], shear_kN=[7200.], peak_shear_time_s=[.04], stress_MPa=[3.],
        stress_limit_MPa=[4.], stress_ratio=[.75], screen=["WITHIN_SCREEN"]))
    _csv(data / "Wall_Shear_ACI_Checks.csv", dict(
        scope=["STOREY", "PIER"], storey=[1, 1], member=["All X walls", "X0_Z0-3_X0-2"], stress_MPa=[2.4, 4.85], limit_MPa=[3.1, 3.88],
        use=[.774, 1.25], decides=["concrete", "concrete"]))
    blank = {f"{m.lower()}_{side}_strain": "" for m in material_states.MATERIALS for side in ("compression", "tension")}
    states = [("BEAM", "1", 100001, "STEEL_YIELDED", dict(CRACKED_s=.02, STEEL_YIELDED_s=.04)), ("BEAM", "2", 100002, "ELASTIC", {}),
              ("COLUMN", "11", 100011, "CRACKED", dict(CRACKED_s=.04)), ("COLUMN", "12", 100012, "ELASTIC", {}), ("WALL", "0", 103000, "ELASTIC", {})]
    rows = [{**dict(category=c, member=m, element=t), **blank, **{f"{e}_s": when.get(f"{e}_s", "") for e in material_states.EVENTS}, "state": s}
            for c, m, t, s, when in states]
    _csv(data / material_states.FILE, {k: [r[k] for r in rows] for k in rows[0]})
    return run


@pytest.fixture
def tables(run_folder):
    return {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}


def test_beam_and_column_tables_hold_every_force_action(tables):
    first, second = tables["Beams"].rows
    assert (first["storey"], first["member"], first["element"], second["storey"]) == (1, "1", 100001, 2)
    assert (first["tension_kN"], first["compression_kN"]) == (30, 20)
    assert (first["VZ_kN"], first["VY_kN"], first["T_kNm"]) == (60, 2, 4)
    assert (first["MY_I_low_kNm"], first["MY_I_high_kNm"], first["MY_J_low_kNm"], first["MY_J_high_kNm"]) == (-400, 350, -300, 250)
    assert first["rotation_mrad"] == pytest.approx(6) and first["lengthening_mm"] == pytest.approx(1)
    assert first["state"] == "Steel yielded" and second["state"] == "Elastic and uncracked"
    column = tables["Columns"].rows[0]
    assert (column["compression_kN"], column["tension_kN"], column["VY_kN"], column["VZ_kN"], column["T_kNm"], column["MY_kNm"]) == (20, 30, 2, 60, 4, 400)


def test_pier_opening_brace_and_damper_tables(tables):
    pier = tables["Wall piers"].rows[0]
    assert pier["storey"] == 1 and [round(pier[k]) for k in ("compression_kN", "tension_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm")] == [
        5000, 5000, 900, 20, 30, 40]
    assert pier["shear_kN"] == 310 and pier["ratio"] == pytest.approx(1.25)
    wall = tables["Wall planes"].rows[0]
    assert (wall["storey"], wall["plane"], wall["piers"], wall["ratio"], wall["screen"]) == (1, "X0_Z0-3_X0-8", 2, .75, "Within screen")
    storey, single = tables["Wall shear ACI"].rows
    assert (storey["scope"], storey["member"], storey["use"]) == ("All walls of one direction", "All X walls", .774)
    assert (single["scope"], single["member"], single["use"], single["storey"]) == ("Single pier", "X0_Z0-3_X0-2", 1.25, 1)
    checks = {r["check"]: r for r in tables["Checks"].rows}
    assert checks["Highest wall shear by ACI 318-25, all walls of one direction"]["result"] == "OK"
    # One record above the limit is no failure yet, because the rule takes the mean of the records.
    assert checks["Highest wall shear by ACI 318-25, single pier"]["result"] == "ABOVE IN THIS RECORD"
    beam = tables["Coupling beams"].rows[0]
    # The largest end moment is 10 + 90 x 2 / 2 at the peak of the wave.
    assert beam["end_moment_kNm"] == pytest.approx(100) and beam["N_kN"] == pytest.approx(5) and beam["slip_mm"] == pytest.approx(3)
    brace = tables["Braces"].rows[0]
    assert (brace["storey"], brace["tension_kN"], brace["compression_kN"]) == (2, 700, 1000) and brace["state"] == "At the buckling load"
    damper = tables["Dampers"].rows[0]
    assert (damper["force_kN"], damper["stroke_mm"], damper["velocity_m_s"], damper["law_kN"]) == (200, 10, 2, 200)


def test_the_brace_sentence_counts_forces_and_not_words(run_folder):
    """A round tube names its state "Near compression reference". The count once looked for the word "buckling" and said that no brace got there."""
    path = run_folder / "NONLINEAR_RC" / "XY" / "Buckling_Braces.json"
    saved = json.loads(path.read_text())
    before = run_report.findings(_with_tables(run_folder))
    saved["braces"][0].update(chs_basis="CHS_IS800_PIN_V1", E_MPa=200000., design_tension_kN=700., design_compression_kN=900.)
    path.write_text(json.dumps(saved))
    run = _with_tables(run_folder)
    assert run["tables"]["Braces"].rows[0]["state"] == "Near compression reference"
    after, = (t for t in run_report.findings(run) if "braces reached" in t)
    assert after.startswith("1 of 1 braces reached at least 95% of the buckling load and 0 at least 95% of tension yield. The largest shortening is ")
    assert after in before                                  # the name of the state does not change the count


def _with_tables(folder):
    run = result_book.load_run(folder)
    return dict(run, tables={t.name: t for t in report_tables.build(run)})


def test_a_run_saved_before_the_aci_rule_gets_its_rows_from_the_design(run_folder):
    """Trials that were started earlier have pier checks, storey forces and their design, but no table of the ACI rule."""
    data = run_folder / "NONLINEAR_RC" / "XY"
    (data / "Wall_Shear_ACI_Checks.csv").unlink()
    assert result_book.load_run(run_folder)["aci_checks"] == []                     # no design, no steel ratio
    (run_folder / "Reinforcement_Design.json").write_text(json.dumps(dict(steel_fy_MPa=500., walls=[dict(pier="X0_Z0-3_X0-2", horizontal_ratio=.0105)])))
    run = result_book.load_run(run_folder)
    shear = max(abs(run["forces"]["S1_walls_VX_kN"]))
    storey, pier = run["aci_checks"]
    fck = (4. / .62) ** 2
    assert storey["use"] == pytest.approx(shear / 3e3 / aci_wall_shear.limit(fck, 500., .0105).allowed)
    assert pier["use"] == pytest.approx(310. / 1200. / aci_wall_shear.limit(fck, 500., .0105, single=True).allowed)
    assert "Wall shear ACI" in {t.name for t in report_tables.build(run)}


def test_wall_end_strains_can_be_read_before_the_report_adds_the_material_states(run_folder):
    """The check over all records takes the run as it is loaded. The report adds the material states later."""
    from components.nonlinear_time_history import record_demands

    walls = report_tables._walls(result_book.load_run(run_folder)).rows
    found = record_demands.aci_strains(walls)
    assert {row[0] for row in found} == {"wall_aci_concrete", "wall_aci_bars"} and len(found) == 2 * len(walls)
    assert all(limit in (.005, .01) for *_, limit in found)


def test_material_states_are_counted_by_storey_and_time(tables):
    row = next(r for r in tables["Material state count"].rows if r["storey"] == 1 and r["category"] == "Beams")
    assert row["STEEL_YIELDED"] == 1 and row["ELASTIC"] == 0 and row["members"] == 1
    timeline = tables["State timeline"].rows
    at = {round(r["time_s"], 3): r for r in timeline}
    assert at[0.0]["BEAM_CRACKED"] == 0 and at[0.02]["BEAM_CRACKED"] == 50 and at[0.04]["BEAM_STEEL_YIELDED"] == 50
    assert tables["Material states"].rows[0]["cover_stress_MPa"] == pytest.approx(30)
    slab = tables["Slabs"].rows
    assert [r["storey"] for r in slab] == [2] and slab[0]["n11_kN_m"] == 24 and slab[0]["q23_kN_m"] == 31


def test_storey_shear_is_compared_with_the_support_reactions(tables):
    checks = {r["check"]: r for r in tables["Checks"].rows}
    assert checks["Base shear X, columns, walls and braces against support reactions"]["value"] == pytest.approx(0)
    assert checks["Peak storey drift X"]["value"] == pytest.approx(.04) and checks["Peak storey drift X"]["result"] == "ABOVE LIMIT"
    assert checks["Full record reached"]["result"] == "OK"


def test_energy_error_of_an_unfinished_run_is_a_share_of_the_peak_input(run_folder):
    """The first steps have almost no input energy, so an error divided by the input so far means nothing."""
    (run_folder / "Completed.json").unlink()
    path = run_folder / "NONLINEAR_RC" / "XY" / "Energy_Balance.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    rows[1].update(error_kJ=.01, relative_error=.5)
    _csv(path, {k: [r[k] for r in rows] for k in rows[0]})
    found = {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}
    check = next(r for r in found["Checks"].rows if r["check"] == "Largest energy balance error")
    assert check["value"] == pytest.approx(.01 / 1.) and check["result"] == "OK"
    steps = found["Energy"].rows
    assert max(r["error"] for r in steps) == pytest.approx(check["value"]), "the time steps must use the same measure as the check"


def test_a_shortened_history_keeps_the_peak_steps(run_folder, monkeypatch):
    monkeypatch.setattr(report_tables, "MOST_ROWS", 2)
    found = {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}
    shear = [r["shear_X"] for r in found["Building history"].rows]
    assert len(shear) < len(TIME) and max(shear) == 400 and min(shear) == -400


def test_one_member_can_be_saved_as_a_table_of_all_its_actions(run_folder):
    path = run_report.member_table(run_folder, "beam", "2")
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    assert len(rows) == len(TIME) and float(rows[1]["N"]) == 2 and float(rows[1]["MY_I"]) == 2 and path.parent.parent == run_folder
    with pytest.raises(ValueError, match="1, 2"):
        run_report.member_table(run_folder, "beam", "77")


def test_members_saved_without_rotations_still_get_a_report(run_folder):
    """The elastic tower saves the forces of its beams and columns and no rotations or strains."""
    path = run_folder / "NONLINEAR_RC" / "XY" / member_histories.INDEX
    index = json.loads(path.read_text())
    for group in index["groups"]:
        if group["category"] in ("BEAM", "COLUMN"):
            group["channels"] = group["channels"][:8]
    path.write_text(json.dumps(index))
    data = run_folder / "NONLINEAR_RC" / "XY"
    (data / "Buckling_Braces.json").unlink()                # its braces are elastic members and save no extension
    _csv(data / full_recorders.BRACES, {"time_s": TIME, "B9_N_kN": 700 * WAVE, "B9_extension_m": np.full(6, np.nan)})
    listed = json.loads((data / full_recorders.INDEX).read_text())
    listed["native"].append(dict(file="Brace_Peak_Local_Force.out", tags=[100009], source=["9"], request=[], channels=[]))
    (data / full_recorders.INDEX).write_text(json.dumps(listed))
    out = run_report.build(run_folder)
    card = json.loads((out / run_report.CARD).read_text(encoding="utf-8"))
    assert {"35_Beam_Actions", "42_Brace"} <= set(card["figures"]) and "20_Beam_Loop" not in card["figures"]
    run = result_book.load_run(run_folder)
    brace = next(t for t in report_tables.build(run) if t.name == "Braces").rows[0]
    assert (brace["storey"], brace["compression_kN"], brace["buckling_kN"], brace["longer_mm"]) == (2, 700, None, None)


def test_report_says_where_the_outrigger_chord_force_goes(run_folder):
    """The released beams show no axial force, also where they are the chords of the brace outriggers."""
    run = result_book.load_run(run_folder)
    text = run_report._limits(dict(run, tables={t.name: t for t in report_tables.build(run)}))
    assert sum("chord force" in t for t in text) == 1


def test_a_layout_without_dampers_and_braces_does_not_miss_them(run_folder):
    data = run_folder / "NONLINEAR_RC" / "XY"
    for name in ("Buckling_Braces.json", full_recorders.BRACES, "Device_Accepted_Step_History.csv"):
        (data / name).unlink()
    card = json.loads((run_folder / "Inputs.json").read_text())
    (run_folder / "Inputs.json").write_text(json.dumps(dict(card, devices=[])))
    run = result_book.load_run(run_folder)
    found = {t.name: t for t in report_tables.build(run)}
    assert not {"Braces", "Dampers"} & set(report_tables.missing(found, run))


def test_a_run_without_a_saved_step_says_so(tmp_path):
    (tmp_path / "Inputs.json").write_text(json.dumps(dict(plan=dict(level="ELASTIC_TOWER", orientation="XY"))))
    with pytest.raises(ValueError, match="has not saved any earthquake step yet"):
        result_book.load_run(tmp_path)


def _with_plates(run_folder):
    """The same run with a steel plate in its pier and the designed sections of the model."""
    from tests.test_member_strengths import _design, WALL

    data = run_folder / "NONLINEAR_RC" / "XY"
    index = json.loads((data / member_histories.INDEX).read_text())
    values = np.fromfile(data / member_histories.DATA, "<f4").reshape(-1, index["columns"])
    group = next(g for g in index["groups"] if g["category"] == "PIER")
    group.update(first=index["columns"] - 1, channels=[*member_histories.PIER, *member_histories.PLATE])
    more = [v * s * WAVE for s in (1., .5) for v in (300., 5000., 900., 20., 30., 40., 250., 2000., 600., 5., 6., 7.)]
    np.column_stack([values, *more]).astype("<f4").tofile(data / member_histories.DATA)
    index["columns"] += len(more)
    (data / member_histories.INDEX).write_text(json.dumps(index))
    wall = dict(WALL, pier="X0_Z0-3_X0-2", plate_mm=36., net_mm=564.)
    (run_folder / "Reinforcement_Design.json").write_text(json.dumps(_design(walls=[wall])))
    return {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}


def test_steel_plate_table_holds_every_force_action(run_folder):
    """All six forces of the plate, its shear strength of 0.9 × 0.6 Fy and its use by all forces together."""
    from components.nonlinear_time_history import wall_steel_plates as steel

    tables = _with_plates(run_folder)
    plate, = tables["Steel plates"].rows
    assert "gross RC" in tables["Wall piers"].note
    assert any(r["result"] == "RC REFERENCE" for r in tables["Checks"].rows)
    run = result_book.load_run(run_folder)
    assert any("gross RC" in s for s in run_report.findings(dict(run, tables=tables)))
    assert (plate["storey"], plate["pier"], plate["plate_mm"], plate["length_mm"]) == (1, "X0_Z0-3_X0-2", 36, 2000)
    assert [round(plate[k]) for k in ("V_kN", "compression_kN", "tension_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm")] == [250, 2000, 2000, 600, 5, 6, 7]
    assert plate["shear_strength_kN"] == pytest.approx(.9 * .6 * steel.FY * 2000 * 36 / 1e3) and 0 < plate["use"] < 1


def test_new_pier_tables_include_separate_signed_peak_components(run_folder):
    """[REF docs/source/components/nonlinear_time_history/composite_shear.py.md]"""
    _with_plates(run_folder)
    run = result_book.load_run(run_folder)
    run["pier_checks"][0].update(signed_total_kN=-300., signed_plate_kN=-110., signed_rc_kN=-180.,
                                 signed_link_kN=-10., peak_cut_m=2.5, peak_s=.025,
                                 rc_peak_abs_kN=195., net_rc_mm=564.)
    table = report_tables._piers(run)
    result = table.rows[0]
    assert result["signed_total_kN"] == sum(result[k] for k in ("signed_plate_kN", "signed_rc_kN", "signed_link_kN"))
    assert result["rc_peak_abs_kN"] == 195.
    assert "rc_peak_abs_kN" in {column.key for column in table.columns}


def test_strength_tables_show_plain_and_confined_concrete(run_folder):
    pytest.importorskip("openseespy.opensees")
    found = _with_plates(run_folder)
    concrete = {r["element"]: r for r in found["Concrete strengths"].rows}
    assert concrete["Columns"]["cylinder_MPa"] == pytest.approx(36) and concrete["Columns"]["fcc_low_MPa"] > 36 and concrete["Wall webs"]["fcc_low_MPa"] is None
    column = next(r for r in found["Section strengths"].rows if r["element"] == "Columns")
    assert column["confined_kNm"] > column["design_kNm"] and column["confined_ductility"] > column["plain_ductility"]


def test_the_whole_earthquake_is_drawn_with_the_studied_seconds(run_folder):
    """The mark is on the full record, so the reader sees how much of it was calculated."""
    from components.nonlinear_time_history import report_figures

    card = json.loads((run_folder / "Inputs.json").read_text())
    card["plan"].update(start_s=2., duration_s=.1)
    card.update(model_sha256="abc", records=[dict(event="Kobe", component=c, dt=.02, duration=8., source_sha256=c * 64) for c in "AB"])
    (run_folder / "Inputs.json").write_text(json.dumps(card))
    run = result_book.load_run(run_folder)
    run["tables"] = {t.name: t for t in report_tables.build(run)}
    axes = report_figures.ground_motion(run).axes
    assert len(axes) == 1 and "2 to 2.1 s of 8 s" in axes[0].get_title(loc="left")        # without the motion files only the length is drawn
    motions = run_folder.parents[2] / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" / "abc" / "Motions"
    motions.mkdir(parents=True)
    (motions / "Linked_Motions.json").write_text(json.dumps(dict(records=[dict(r, content_hash=r["component"]) for r in card["records"]])))
    for name in "AB":
        np.savetxt(motions / f"{name}.txt", .3 * np.sin(np.arange(401) * .02))
    axes = report_figures.ground_motion(run).axes
    assert len(axes) == 2 and axes[0].get_xlim() == (0., 8.) and len(axes[0].lines[0].get_xdata()) == 401


def test_critical_member_histories_show_all_actions(tables):
    table = tables["Histories"]
    headers = [c.key for c in table.columns]
    for wanted in ("beam_N", "beam_VZ", "beam_T", "beam_MY_I", "column_N", "column_MZ_J", "pier_M_kNm", "coupling_T_kNm", "brace_N", "damper_force"):
        assert wanted in headers
    assert len(table.rows) == len(TIME) and table.rows[1]["pier_V_kN"] == pytest.approx(300)


def test_workbook_opens_with_formulas_and_their_results(run_folder):
    openpyxl = pytest.importorskip("openpyxl")
    pytest.importorskip("xlsxwriter")
    out = run_report.build(run_folder, word=False)
    path = out / run_report.WORKBOOK
    values, formulas = (openpyxl.load_workbook(path, data_only=d) for d in (True, False))
    assert values.sheetnames[0] == "Dashboard" and {"Beams", "Columns", "Wall piers", "Coupling beams", "Braces", "Dampers", "Checks"} <= set(values.sheetnames)
    sheet = "Wall piers"
    head = [c.value for c in formulas[sheet][report_tables.HEADER_ROW]]
    at = head.index("Shear stress / limit") + 1
    cell = formulas[sheet].cell(report_tables.HEADER_ROW + 1, at)
    assert str(cell.value).startswith("=") and values[sheet].cell(report_tables.HEADER_ROW + 1, at).value == pytest.approx(1.25)
    dashboard = [str(c.value) for row in formulas["Dashboard"] for c in row if c.value is not None]
    assert any("MAX('Storeys'" in v for v in dashboard) and formulas["Dashboard"]._charts


def test_report_shows_where_the_computer_time_went(run_folder):
    from components.nonlinear_time_history import step_performance

    found = {t.name for t in report_tables.build(result_book.load_run(run_folder))}
    assert "Run time" not in found and "Run time" not in report_tables.missing({}), "runs before this table do not miss it"
    data = run_folder / "NONLINEAR_RC" / "XY"
    (data / step_performance.NAME).write_text(",".join(step_performance.COLUMNS) + "\n0.005,0.005,2,1e-6,1.0,0.2\n5.005,0.005,8,1e-6,4.0,0.2\n", encoding="utf-8")
    table = {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}["Run time"]
    assert [r["mean_iterations"] for r in table.rows] == [2, 8]
    docx = pytest.importorskip("docx")
    doc = docx.Document(run_report.build(run_folder, workbook=False) / run_report.REPORT)
    assert any(t.cell(0, 0).text == "Part of the record (s)" and t.cell(2, 2).text == "8.0" for t in doc.tables)


def test_word_report_has_captions_tables_and_references(run_folder):
    docx = pytest.importorskip("docx")
    out = run_report.build(run_folder, workbook=False)
    doc = docx.Document(out / run_report.REPORT)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Kobe XY" in text and "https://doi.org/10.1007/s10518-019-00723-z" in text and "not a design approval" in text
    assert len(doc.tables) >= 6 and len(doc.inline_shapes) >= 5 and "Figure 1." in text and "Table 1." in text
    beams = next(t for t in doc.tables if t.cell(0, 0).text == "Member")
    state = [c.text for c in beams.rows[0].cells].index("State")
    assert beams.cell(1, state).paragraphs[0].alignment is None and beams.cell(1, 2).paragraphs[0].alignment == docx.enum.text.WD_ALIGN_PARAGRAPH.RIGHT
    assert run_report.build(run_folder, workbook=False) != out, "an earlier report is never overwritten"


def test_an_elastic_or_older_run_names_what_is_missing(run_folder):
    data = run_folder / "NONLINEAR_RC" / "XY"
    for name in (member_histories.DATA, material_states.FILE, "Buckling_Braces.json"):
        (data / name).unlink()
    found = {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}
    assert found["Beams"].rows[0]["tension_kN"] == 30 and found["Beams"].rows[0]["lengthening_mm"] is None
    assert "Histories" not in found and "Material states" not in found
    index = json.loads((data / full_recorders.INDEX).read_text())
    del index["storey_of"]["103001"]                 # saved before slabs had a storey
    (data / full_recorders.INDEX).write_text(json.dumps(index))
    assert "Slabs" not in {t.name for t in report_tables.build(result_book.load_run(run_folder))}
    missing = report_tables.missing(found)
    assert "Histories" in missing and "Beams" not in missing


def _turning_floors(run_folder):
    """Floors of 20 x 10 m with the reference point at (5, 4). Floor k moves 10k mm in X and turns k mrad."""
    data = run_folder / "NONLINEAR_RC" / "XY"
    path = data / "Building_Nonlinear_history.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    main = {k: [float(r[k]) for r in rows] for k in rows[0]}
    for k in (1, 2):
        main.update({f"Storey_{k}_RZ_rad": .001 * k * WAVE, f"Storey_{k}_drift_X": .01 / 3 * WAVE, f"Storey_{k}_drift_Y": .005 / 3 * WAVE})
    _csv(path, main)
    corners = {str(4 * k + n): [x, y, 3. * (k + 1)] for k in (0, 1) for n, (x, y) in enumerate(((0., 0.), (20., 0.), (20., 10.), (0., 10.)))}
    (run_folder.parents[2] / report_tables.MODEL).write_text(json.dumps(dict(base_z_m=0., nodes=corners, shells=[], frames=[], diaphragms=[
        dict(storey_number=k + 1, master_xyz=[5., 4., 3. * (k + 1)], slave_node_tags=[4 * k + n for n in range(4)]) for k in (1, 0)])))
    (run_folder / "Completed.json").unlink()


def test_drift_of_a_running_analysis_is_taken_at_the_floor_edges(run_folder):
    """The edge file is written when a run ends. Before that the edges follow from the saved floor movement and twist."""
    _turning_floors(run_folder)
    found = {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}
    for row in found["Storeys"].rows:
        # X at y = 0: 10 mm + 1 mrad x 4 m = 14 mm in 3 m. Y at x = 20: 5 mm + 1 mrad x 15 m = 20 mm in 3 m.
        assert row["drift_X"] == pytest.approx(.014 / 3) and row["drift_Y"] == pytest.approx(.020 / 3)
        assert row["centre_X"] == pytest.approx(.010 / 3) and row["centre_Y"] == pytest.approx(.005 / 3)
        assert row["twist_mrad"] == pytest.approx(row["storey"])
    assert "larger of the two floor edges" in found["Storeys"].note
    at = {round(r["time_s"], 3): r for r in found["Storey histories"].rows}
    assert at[.02]["drift_X_2"] == pytest.approx(.014 / 3) and at[.04]["drift_Y_1"] == pytest.approx(-.020 / 3)
    assert at[.04]["twist_2"] == pytest.approx(-2)


def test_drift_without_floor_twist_is_named_as_the_floor_centre(tables):
    assert "floor centre" in tables["Storeys"].note and "edges" not in tables["Storeys"].note
    assert "Storey histories" in tables and "twist_mrad" not in tables["Storeys"].rows[0]


@pytest.mark.parametrize("reached, full", [(.1, True), (.06, False)])
def test_a_finished_nonlinear_run_is_complete_only_after_the_full_record(run_folder, reached, full):
    """A fully nonlinear run saves its completion gate one level down, under summary and cases."""
    gate = dict(full_record_completed=full, achieved_time_s=reached, requested_duration_s=reached, full_record_duration_s=.1)
    (run_folder / "Completed.json").write_text(json.dumps(dict(status="NONLINEAR_RC_PROCESS_FINISHED", summary=dict(cases=[dict(completion_gate=gate)]))))
    run = result_book.load_run(run_folder)
    found = {t.name: t for t in report_tables.build(run)}
    check = next(r for r in found["Checks"].rows if r["check"] == "Full record reached")
    assert run["complete"] is full and (check["result"] == "OK") is full
    assert ("residual_X" in found["Storeys"].rows[0]) is full
    assert any("Later shaking" in t for t in run_report._limits(dict(run, tables=found))) is not full


def test_report_names_the_direction_and_the_piers_that_need_more_bars(run_folder):
    path = run_folder / "NONLINEAR_RC" / "XY" / "Wall_Pier_Checks.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    rows.append(dict(rows[0], pier="X0_Z3-6_X0-2", z_min_m="3", stress_MPa="2", stress_ratio="0.5", steel_needed_mm2="800", screen="MORE_HORIZONTAL_STEEL"))
    _csv(path, {k: [r[k] for r in rows] for k in rows[0]})
    run = result_book.load_run(run_folder)
    run["tables"] = {t.name: t for t in report_tables.build(run)}
    assert any("1 of 2 wall piers are above the shear stress limit" in t and "too few in 1 more" in t for t in run_report.findings(run))
    check = next(r for r in run["tables"]["Checks"].rows if r["check"] == "Wall piers that need more horizontal steel")
    assert (check["value"], check["result"]) == (1, "ABOVE LIMIT")
    direction = next(t for t in run_report._limits(run) if "9.3.2.3(c)" in t)
    assert "XY" in direction and "YX" in direction and "project check" in direction


def _strain_screen(run_folder):
    """The strain screen of a run: one beam and one column yield, and the wall passes its yield strain of 0.001 twice over."""
    rows = [("BEAM", "1", 100001, "1", .005, -.001, 2., .04, "YIELDED"), ("BEAM", "2", 100002, "2", .001, -.001, .4, "", "ELASTIC"),
            ("COLUMN", "11", 100011, "1", .003, -.001, 1.2, .06, "YIELDED"), ("COLUMN", "12", 100012, "2", .001, -.001, .4, "", "ELASTIC"),
            ("WALL", "0", 103000, "1", .001, -.002, 2., "", "YIELDED")]
    names = ("category", "member", "element", "storey", "tension_strain", "compression_strain", "yield_ratio", "first_yield_before_s", "state")
    _csv(run_folder / "NONLINEAR_RC" / "XY" / "Member_States.csv", {n: [r[k] for r in rows] for k, n in enumerate(names)})


def test_first_yield_of_every_member_type(run_folder):
    _strain_screen(run_folder)
    run = result_book.load_run(run_folder)
    found = {c: (n, [round(float(t), 6) for t in when]) for c, (n, when) in result_book.first_yield(run).items()}
    assert found == {"COUPLING BEAM": (1, []), "BEAM": (2, [.04]), "COLUMN": (2, [.06]), "WALL": (1, [.02]), "STEEL BRACE": (1, [.04])}
    tables = {t.name: t for t in report_tables.build(run)}
    rows = {r["members"]: r for r in tables["Yielding"].rows}
    assert (rows["Beams"]["total"], rows["Beams"]["yielded"], rows["Beams"]["share"], rows["Beams"]["first_s"]) == (2, 1, .5, .04)
    assert (rows["Coupling beams"]["yielded"], rows["Coupling beams"]["first_s"]) == (0, None)
    run["tables"] = tables
    text = next(t for t in run_report.findings(run) if t.startswith("Yielding starts"))
    assert text.index("walls") < text.index("beams") < text.index("columns") and "coupling" not in text


def test_half_cycles_give_the_softening_of_the_building(run_folder):
    movement, force = np.array([0., 1., 2., 0., -1., -3., 0., .5]), np.array([0., 5., 4., 1., -6., -2., 1., 1.])
    assert result_book.half_cycles(movement, force).tolist() == [[2., 5.], [3., 6.], [.5, 1.]]
    assert result_book.half_cycles(movement, force[:4]).tolist() == [[2., 5.]], "the files of a run that still goes can differ in length"
    run = result_book.load_run(run_folder)
    curve = result_book.softening(run)["X"]
    assert np.allclose(curve[-1], (.02, 800.))               # the largest roof movement with the largest base moment of its half cycle
    assert result_book.stiffness_left(curve) == pytest.approx(1)
    assert result_book.stiffness_left(np.array([(.001, 9.), (.02, 20.), (.1, 50.)])) == pytest.approx(.5)


def test_damper_table_shows_the_movement_of_the_stiff_arm(tables):
    assert tables["Dampers"].rows[0]["arm_mm"] == pytest.approx(2)


def test_comparison_shows_loops_softening_and_yielding(run_folder, tmp_path):
    _strain_screen(run_folder)
    other = tmp_path / "M8" / "run"
    shutil.copytree(run_folder, other)
    out = result_book.compare(dict(M8=other, M9=run_folder), tmp_path / "comparison")
    assert {"06_Base_Shear_Roof_Comparison", "07_Softening_Comparison", "08_Yielding_Comparison"} <= {p.stem for p in out.glob("*.png")}
    row = next(csv.DictReader((out / "Layout_Comparison.csv").open(encoding="utf-8-sig")))
    assert (row["coupling_beams_past_yield"], row["steel_braces_past_yield"], row["walls_past_yield"]) == ("0", "1", "1")
    assert float(row["stiffness_left_X_percent"]) == pytest.approx(100)
    inputs = json.loads((other / "Inputs.json").read_text())
    for change in (dict(beam_axial=1.), dict(hinge_stiffness=5.)):
        (other / "Inputs.json").write_text(json.dumps({**inputs, "plan": {**inputs["plan"], **change}}))
        with pytest.raises(ValueError, match="cannot be compared"):
            result_book.compare(dict(M8=other, M9=run_folder), tmp_path / "bad")


def test_every_limit_in_the_checks_names_its_source_and_page(run_folder):
    basis = {r["check"]: r["reference"] for r in {t.name: t for t in report_tables.build(result_book.load_run(run_folder))}["Checks"].rows}
    assert basis["Peak storey drift X"] == "NBC 105:2025 §5.5.3, p. 37, ULS"
    assert basis["Wall piers above the shear stress limit"].startswith("NBC 105:2025 Annex A §5.2(3), p. 77")
    assert basis["Wall piers that need more horizontal steel"].startswith("NBC 105:2025 Annex A §5.2(4), p. 77")
    assert basis["Coupling beams past the start of strength loss"].startswith("Naish et al. (2013), Table 5")
    assert basis["Beams with the confined core past its strain limit"].startswith("Shegay et al. (2019), Table 1")
    assert "Uang and Bertero (1990)" in basis["Largest energy balance error"]
    assert not any("ASCE 41" in b for b in basis.values()), "the rotation limits come from Naish et al., not from ASCE 41"


def test_reports_list_clauses_with_pages_and_papers_with_authors_title_and_doi(run_folder):
    docx, openpyxl = pytest.importorskip("docx"), pytest.importorskip("openpyxl")
    pytest.importorskip("xlsxwriter")
    from components.validation import report_sources as sources

    out = run_report.build(run_folder)
    sheet = openpyxl.load_workbook(out / run_report.WORKBOOK)["Literature"]
    rows = [[c.value for c in r] for r in sheet.iter_rows()]
    drift = next(r for r in rows if r[1] == "§5.5.3")
    assert drift[2:4] == ["p. 37", "Inter-Story Deflections"]
    assert next(r for r in rows if r[1] == "§3.4")[4] == "Table 3-1, p. 19"
    naish = next(r for r in rows if r[3] == "Reinforced Concrete Coupling Beams—Part II: Modeling")
    assert naish[1:3] == ["Naish D., Fry A., Klemencic R., Wallace J.", 2013] and naish[5] == "Table 5 and Fig. 5(b)"
    links = {c.hyperlink.target for r in sheet.iter_rows() for c in r if c.hyperlink}
    assert {p.link.split("#")[0] for p in sources.PAPERS} <= {x.split("#")[0] for x in links} and any("NBC_105" in x for x in links)
    doc = docx.Document(out / run_report.REPORT)
    clauses = next(t for t in doc.tables if [c.text for c in t.rows[0].cells][:3] == ["Used for", "Clause", "Page"])
    assert len(clauses.rows) == 1 + len(sources.CLAUSES)
    text = "\n".join(p.text for p in doc.paragraphs)
    for p in sources.PAPERS:
        assert p.citation in text and p.link in text and p.where in text, p.key


def test_the_word_report_leaves_out_section_strengths_that_a_bar_pack_cannot_give(run_folder, monkeypatch):
    docx = pytest.importorskip("docx")
    concrete = dict(element="Beams", size="650 × 1050", hoops="10@100", design_MPa=20.1, cylinder_MPa=36., fcc_low_MPa=40., fcc_high_MPa=41., lost_pct=.4, ecu_low_pct=1.2, ecu_high_pct=1.3)
    monkeypatch.setattr(report_tables, "_strengths", lambda run: [report_tables.Table("Concrete strengths", "Concrete", (), [concrete], "")])
    doc = docx.Document(run_report.build(run_folder, workbook=False) / run_report.REPORT)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Concrete of every member size" in text and "Strength of the governing sections" not in text


def test_titles_of_the_small_panels_do_not_touch():
    """Long axis titles above each other ran together in the figure of the steel plate."""
    from types import SimpleNamespace

    from components.nonlinear_time_history import report_figures

    names = ("N_PLATE_kN", "V_PLATE_kN", "M_PLATE_kNm", "V_OUT_PLATE_kN", "M_OUT_PLATE_kNm", "T_PLATE_kNm")
    keys = [f"pier_{n}" for n in names]
    table = SimpleNamespace(columns=[SimpleNamespace(key=k, header=k) for k in ("time_s", *keys)], rows=[dict({k: 1000. * t for k in keys}, time_s=t) for t in (0., 1.)])
    fig = report_figures.plate_actions(dict(tables=dict(Histories=table)))
    fig.canvas.draw()
    boxes = [ax.yaxis.label.get_window_extent() for ax in fig.axes]
    assert len(boxes) == 6 and all(a.y0 > b.y1 for column in (boxes[::2], boxes[1::2]) for a, b in zip(column, column[1:]))
