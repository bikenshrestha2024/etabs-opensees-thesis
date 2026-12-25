"""Support moments, energy of every member and fibres of the steel braces. [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]"""
import csv
import json

import numpy as np
import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history import buckling_braces as b, full_recorders as f, member_energy, result_book
from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder
from tests.test_buckling_braces import AREA, E, FY, G, INERTIA, drive, model  # noqa: F401
from tests.test_full_recorders import HEIGHT, PUSH, frame  # noqa: F401


def _last(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {k: float(v) if k != "member" and v.replace(".", "").replace("-", "").replace("e", "").replace("+", "").isdigit() else v
                for k, v in list(csv.DictReader(stream))[-1].items()}


def test_support_reactions_hold_the_three_moments_too(frame, tmp_path):  # noqa: F811
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    before = [ops.nodeReaction(n) for n in (1, 2)]
    ops.pattern("Plain", 2, 1)
    for level in (1, 2):
        ops.load(10 * level + 1, PUSH, 0, 0, 0, 0, 0)
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    row = _last(tmp_path / f.REACTIONS)
    assert [k for k in row if k.startswith("N1_")] == ["N1_FX_kN", "N1_FY_kN", "N1_FZ_kN", "N1_MX_kNm", "N1_MY_kNm", "N1_MZ_kNm"]
    # Overturning about the base: the two moments and the couple of the vertical reactions hold the push.
    turning = row["N1_MY_kNm"] + row["N2_MY_kNm"] - 6.0 * row["N2_FZ_kN"]
    held = before[0][4] + before[1][4] - 6.0 * before[1][2] if any(before[0]) else -6.0 * 200.
    assert abs(turning - held) == pytest.approx(PUSH * HEIGHT * 3, rel=1e-4)


def _shake(kinds):
    """Two columns side by side, one elastic and one that yields. Returns the recorder after one push and return."""
    ops.wipe()
    ops.model("basic", "-ndm", 2, "-ndf", 3)
    for n, x in ((1, 0.), (2, 0.), (3, 1.), (4, 1.)):
        ops.node(n, x, 0.)
    for n in (1, 3):
        ops.fix(n, 1, 1, 1)
    for n in (2, 4):
        ops.fix(n, 0, 1, 1)
        ops.mass(n, 1., 0., 0.)
    ops.uniaxialMaterial("Elastic", 1, 100.)
    ops.uniaxialMaterial("Steel01", 2, 5., 100., .01)
    ops.element("zeroLength", 11, 1, 2, "-mat", 1, "-dir", 1)
    ops.element("zeroLength", 12, 3, 4, "-mat", 2, "-dir", 1)
    ops.timeSeries("Trig", 1, 0., 2., 1.)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 20., 0., 0.)
    ops.load(4, 20., 0., 0.)
    recorder = EnergyBalanceRecorder(ops, structural_tags=[11, 12], ground_accel={1: lambda t: 0.}, kinds=kinds)
    recorder.start(0.)
    for call, args in (("constraints", ["Plain"]), ("numberer", ["Plain"]), ("system", ["FullGeneral"]), ("test", ["NormDispIncr", 1e-10, 30]),
                       ("algorithm", ["Newton"]), ("integrator", ["Newmark", .5, .25]), ("analysis", ["Transient"])):
        getattr(ops, call)(*args)
    moved = []
    for _ in range(300):
        assert ops.analyze(1, .01) == 0
        recorder.step(ops.getTime())
        moved.append((ops.nodeDisp(2, 1), ops.nodeDisp(4, 1), ops.eleForce(12, 3 + 1)))
    ops.wipe()
    return recorder, np.array(moved)


def test_energy_is_split_between_kinds_and_members():
    recorder, moved = _shake({11: "Beams", 12: "Columns"})
    row = recorder.kind_rows[-1]
    assert list(row) == ["time_s", "Beams_kJ", "Columns_kJ"]
    assert row["Beams_kJ"] == pytest.approx(.5 * 100. * moved[-1, 0] ** 2, rel=1e-6, abs=1e-9)
    loop = float((.5 * (moved[1:, 2] + moved[:-1, 2]) * np.diff(moved[:, 1])).sum() + .5 * moved[0, 2] * moved[0, 1])
    assert row["Columns_kJ"] == pytest.approx(abs(loop), rel=1e-9) and row["Columns_kJ"] > .5
    assert row["Beams_kJ"] + row["Columns_kJ"] == pytest.approx(recorder.rows[-1]["strain_hysteretic_kJ"], rel=1e-12)
    assert recorder.member_energy() == {11: pytest.approx(row["Beams_kJ"]), 12: pytest.approx(row["Columns_kJ"])}


def test_the_balance_itself_does_not_change():
    plain, split = (_shake(kinds)[0] for kinds in (None, {11: "Beams"}))
    assert plain.rows == split.rows and plain.kind_rows == []
    assert list(split.kind_rows[-1]) == ["time_s", "Beams_kJ", "Links_kJ"]      # a tag without a name goes to the links


def test_kinds_of_the_members_of_a_run():
    class Recorders:
        frames, walls, slabs = {"BEAM": [1], "COLUMN": [2], "BRACE": [3]}, [4], [5]
        hinges, devices, fibre_braces = {"L": 6}, [7], {3: dict(elements=[3, 30, 31, 32])}

    kinds = member_energy.kinds(Recorders, coupling_parts=[60, 61])
    assert kinds == {1: "Beams", 2: "Columns", 3: "Steel braces", 30: "Steel braces", 31: "Steel braces", 32: "Steel braces", 4: "Walls",
                     5: "Slabs", 6: "Coupling beams", 60: "Coupling beams", 61: "Coupling beams", 7: "Dampers"}


def test_member_table_names_the_member_and_its_storey(tmp_path):
    class Recorders:
        source, shells, storey_of, hinges = {1: "B12"}, {"77": 4}, {1: 2, 4: 0}, {}

    member_energy.write(tmp_path, {1: 12.5, 4: 3., 9: 1.}, {1: "Beams", 4: "Walls"}, Recorders)
    with (tmp_path / member_energy.MEMBERS).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [(r["kind"], r["member"], r["storey"], float(r["energy_kJ"])) for r in rows] == [("Beams", "B12", "3", 12.5), ("Walls", "77", "1", 3.)]


def test_a_member_built_from_several_elements_gets_one_row(tmp_path):
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n, x in ((1, 0.), (2, 1.), (3, 1.), (4, 2.)):
        ops.node(n, x, 0., 6.)
    ops.uniaxialMaterial("Elastic", 1, 1.)
    ops.geomTransf("Linear", 1, 0, 0, 1)
    ops.element("ElasticTimoshenkoBeam", 60, 1, 2, 1., 1., 1., 1., 1., 1., 1., 1., 1)
    ops.element("ElasticTimoshenkoBeam", 61, 3, 4, 1., 1., 1., 1., 1., 1., 1., 1., 1)
    ops.element("zeroLength", 6, 2, 3, "-mat", 1, "-dir", 1)
    parts = member_energy.coupling_parts(ops, {"L1": 6})
    ops.wipe()
    assert parts == {60: 6, 61: 6}

    class Recorders:
        source, shells, hinges, fibre_braces = {3: "1232"}, {}, {"L1": 6}, {3: dict(elements=[3, 30])}
        storey_of, place_of = {}, {3: 12, 30: 13, 6: 1, 60: 1, 61: 1, 7: 12}

    names = {3: "Steel braces", 30: "Steel braces", 6: "Coupling beams", 60: "Coupling beams", 61: "Coupling beams", 7: "Dampers"}
    member_energy.write(tmp_path, {3: 1., 30: 2., 6: 5., 60: .5, 61: .25, 7: 9.}, names, Recorders, parts)
    with (tmp_path / member_energy.MEMBERS).open(encoding="utf-8-sig", newline="") as stream:
        rows = [(r["kind"], r["member"], r["storey"], float(r["energy_kJ"])) for r in csv.DictReader(stream)]
    assert rows == [("Steel braces", "1232", "13", 3.), ("Coupling beams", "L1", "2", 5.75), ("Dampers", "7", "13", 9.)]


@pytest.mark.parametrize("ribs", [(), (.09, .014)])
def test_a_buckling_brace_reports_force_and_the_strain_of_its_fibres(model, tmp_path, ribs):  # noqa: F811
    p = model["frames"][0]["properties"]
    if ribs:
        area, inertia = b.rib_section(.35, ribs)
        p.update(A=AREA + area, Iy=INERTIA + inertia, Iz=INERTIA + inertia, ribs_m=list(ribs))
        model["frames"][0]["physical_width_m"] = .35
    brace, = b.install_buckling_braces(ops, model, fy=FY)
    gaps = []
    plan = f.native_plan(ops, {"BRACE": [brace["tag"]]}, [], gaps=gaps, braces={brace["tag"]: brace})
    assert not gaps
    names = {r["file"] for r in plan}
    assert {"Brace_Peak_Midspan_Force.out", "Brace_Peak_Tube_Fibre_Top_1.out", "Brace_Peak_Tube_Fibre_Bottom2_1.out"} <= names
    assert ("Brace_Peak_Rib_Fibre_Top_1.out" in names) == bool(ribs)
    assert not names & {"Brace_Peak_Axial_Force.out", "Brace_Peak_Axial_Deformation.out"}
    peaks = f.PeakRecorders(ops, tmp_path)
    for row in plan:
        peaks.add(row["file"], row["tags"], row["request"])
    pulled = drive(brace, (.02,))[-1][1]
    peaks.save(1.0, restart=False)
    table = lambda name: np.loadtxt(tmp_path / name, ndmin=2)
    assert table("Brace_Peak_Midspan_Force.out")[1][0] == pytest.approx(pulled, rel=5e-3)
    stress, strain = table("Brace_Peak_Tube_Fibre_Top_1.out")[2]
    assert stress == pytest.approx(FY, rel=.05) and strain > FY / E


def test_brace_envelope_holds_force_extension_and_their_times(tmp_path):
    peaks = f.BracePeaks(["858", "859"])
    for t, values in ((0., [5., 1e-3, 0., 0.]), (1., [-40., -2e-3, 7., 3e-3]), (2., [30., 4e-3, -9., -1e-3])):
        peaks.add(t, values)
    peaks.write(tmp_path)
    with (tmp_path / f.BRACE_PEAKS).open(encoding="utf-8-sig", newline="") as stream:
        first, second = csv.DictReader(stream)
    assert (first["member"], float(first["N_min_kN"]), float(first["N_min_time_s"]), float(first["N_max_kN"])) == ("858", -40., 1., 30.)
    assert (float(second["extension_max_m"]), float(second["extension_max_time_s"])) == (3e-3, 1.)


def test_the_result_book_reads_the_split_and_older_runs_stay_readable(tmp_path):
    energy = dict(time_s=np.array([0., 1.]), device_kJ=np.array([0., 5.]), strain_hysteretic_kJ=np.array([0., 9.]))
    split = dict(time_s=np.array([0., 1.]), Beams_kJ=np.array([0., 4.]), Columns_kJ=np.array([0., 2.]), Walls_kJ=np.array([0., 3.]))
    new = result_book.energy_parts(energy, [], None, None, split)
    assert new["Beams_kJ"][-1] == 4. and "strain_hysteretic_kJ" not in new
    assert result_book.energy_parts(energy, [], None, None)["strain_hysteretic_kJ"][-1] == 9.
