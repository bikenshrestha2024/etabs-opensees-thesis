"""Storey cuts and envelopes of the full recorder set on a two-storey frame with known statics."""
import csv
import json

import numpy as np
import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history import full_recorders as f
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE as BASE

BAY, HEIGHT, PUSH, WEIGHT = 6.0, 3.0, 10.0, 100.0


def test_panel_interior_and_missing_channels():
    class Domain:
        def eleResponse(self, tag, *args):
            if args[0] == "RCPanel" and args[1] <= 3:
                return [1.] * (3 if args[2].startswith("panel_") else 2)
            return []

    gaps = []
    rows = f.native_plan(Domain(), {"BEAM": [1]}, [2], gaps=gaps)
    assert any(r["request"] == ["RCPanel", 2, "panel_stress"] for r in rows)
    assert any(r["request"] == ["RCPanel", 2, "strain_stress_steelX"] for r in rows)
    assert any(r["request"] == ["localForce"] and r["tags"] == [1] for r in gaps)


@pytest.fixture
def frame():
    """Two storeys, one bay in X. Both columns of a storey lie at X = 0 and X = 6."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for level in range(3):
        for side in range(2):
            ops.node(10 * level + side + 1, BAY * side, 0.0, HEIGHT * level)
    ops.fix(1, *[1] * 6)
    ops.fix(2, *[1] * 6)
    ops.geomTransf("Linear", 1, 0, 1, 0)
    ops.geomTransf("Linear", 2, 0, 0, 1)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    frames = []

    def member(category, i, j, transform):
        ops.element("elasticBeamColumn", BASE + len(frames), i, j, 0.25, 3e7, 1.25e7, 0.01, 0.005, 0.005, transform)
        frames.append(dict(category=category, object=len(frames) + 1))

    for level in range(2):
        for side in range(2):
            member("COLUMN", 10 * level + side + 1, 10 * level + side + 11, 1)
        member("BEAM", 10 * level + 11, 10 * level + 12, 2)
        for side in range(2):
            ops.load(10 * level + side + 11, 0, 0, -WEIGHT, 0, 0, 0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-10, 10)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    yield dict(frames=frames, base_z_m=0.0,
               diaphragms=[dict(master_xyz=[1.0, 0.0, HEIGHT * k]) for k in (1, 2)])
    ops.wipe()


def test_storey_actions_match_statics(frame, tmp_path):
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    # The two storeys carry 400 kN and 200 kN. Moments are taken about X = 1 m.
    assert np.allclose(recorder.gravity[:, f.GROUPS.index("columns"), 2], [4 * WEIGHT, 2 * WEIGHT])
    assert np.allclose(recorder.gravity.sum(axis=1)[:, 4], [-4 * WEIGHT * (BAY / 2 - 1), -2 * WEIGHT * (BAY / 2 - 1)])
    ops.pattern("Plain", 2, 1)
    for level in (1, 2):
        ops.load(10 * level + 1, PUSH, 0, 0, 0, 0, 0)
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    rows = list(csv.DictReader((tmp_path / f.STOREY).open()))
    assert float(rows[-1]["S1_total_VX_kN"]) == pytest.approx(-2 * PUSH)
    assert float(rows[-1]["S2_columns_VX_kN"]) == pytest.approx(-PUSH)
    assert abs(float(rows[-1]["S1_total_MY_kNm"])) == pytest.approx(PUSH * HEIGHT * 3)
    assert abs(float(rows[-1]["S2_total_MY_kNm"])) == pytest.approx(PUSH * HEIGHT)
    reaction = list(csv.DictReader((tmp_path / f.REACTIONS).open()))[-1]
    assert float(reaction["N1_FX_kN"]) + float(reaction["N2_FX_kN"]) == pytest.approx(-2 * PUSH)
    peaks = list(csv.DictReader((tmp_path / f.STOREY_PEAKS).open(encoding="utf-8-sig")))
    assert len(peaks) == 2 * len(f.GROUPS) * len(f.ACTIONS)


def test_storey_uses_matching_pier_forces_only_in_current_step(frame, tmp_path, monkeypatch):
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    expected = recorder.storey_actions()
    read, calls = ops.eleResponse, []
    tag = recorder.tags[0]
    shared = {tag: read(tag, "globalForce")}
    monkeypatch.setattr(ops, "eleResponse", lambda t, *a: calls.append(t) or read(t, *a))
    for a, b in zip(expected, recorder.storey_actions(shared)):
        np.testing.assert_array_equal(a, b)
    assert tag not in calls and set(calls) == set(recorder.tags) - {tag}
    recorder.storey_actions()
    assert tag in calls
    recorder.close()


@pytest.mark.parametrize("shell", ["ShellMITC4", "ShellDKGQ"])
def test_slab_forces_per_metre_belong_to_the_storey_below_the_floor(frame, tmp_path, shell):
    """A strip 2 m wide at the second floor is pulled with 80 kN, so its membrane force is 40 kN/m."""
    ops.section("ElasticMembranePlateSection", 1, 3e7, 0.0, 0.2, 0.0)
    for tag, x, y in ((91, 0., 5.), (92, 3., 5.), (93, 3., 7.), (94, 0., 7.)):
        ops.node(tag, x, y, 2 * HEIGHT)
    ops.fix(91, *[1] * 6)
    ops.fix(94, 1, 0, 1, 1, 1, 1)
    ops.element(shell, 900001, 91, 92, 93, 94, 1)
    ops.fix(92, 0, 0, 1, 1, 1, 1)
    ops.fix(93, 0, 0, 1, 1, 1, 1)
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    ops.timeSeries("Constant", 9)
    ops.pattern("Plain", 9, 9)
    ops.load(92, 40., 0, 0, 0, 0, 0)
    ops.load(93, 40., 0, 0, 0, 0, 0)
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    row, data = f.read_peaks(tmp_path, "Slab_Peak_Force_Per_Metre.out")
    assert row["tags"] == [900001] and data.shape == (3, 1, 32)
    elem, nodal = f.read_peaks(tmp_path, "Slab_Peak_Nodal_Actions.out")
    assert elem["tags"] == [900001] and nodal.shape == (3, 1, 24)
    assert nodal[2,0,6] == pytest.approx(40.0)
    np.testing.assert_allclose(data[1][0, [row["channels"].index(f"n11_kN_m_{p}") for p in range(1, 5)]], 40., rtol=1e-6)
    assert json.loads((tmp_path / f.INDEX).read_text())["storey_of"]["900001"] == 1


def test_native_envelope_keeps_every_member(frame, tmp_path):
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    ops.wipe()
    row, data = f.read_peaks(tmp_path, "Column_Peak_Local_Force.out")
    assert len(row["tags"]) == 4 and data.shape == (3, 4, 12)
    assert data[2][:, 0].max() == pytest.approx(2 * WEIGHT, rel=1e-3)
    (tmp_path / "Column_Peak_Local_Force.out").write_text("1 2 3\n")
    with pytest.raises(ValueError, match="incomplete"):
        f.read_peaks(tmp_path, "Column_Peak_Local_Force.out")


def test_peaks_saved_in_parts_equal_one_recorder_over_the_whole_run(frame, tmp_path):
    """The extreme values lie in different parts, and every part must be on disk while the run goes on."""
    columns = [BASE, BASE + 1]
    ops.recorder("EnvelopeElement", "-file", str(tmp_path / "whole.out"), "-precision", 7, "-ele", *columns, "localForce")
    peaks = f.PeakRecorders(ops, tmp_path)
    peaks.add("parts.out", columns, ("localForce",), limit=250.)
    ops.timeSeries("Path", 5, "-time", 0, 2, 3, 4, 5, 6, 7, "-values", 0, 0, 5, -8, 2, 1, 0)
    ops.pattern("Plain", 5, 5)
    ops.load(21, PUSH, 0, 0, 0, 0, 0)
    for step in range(5):
        assert ops.analyze(1) == 0
        if step % 2:
            peaks.save(ops.getTime())
            assert np.loadtxt(tmp_path / "parts.out").shape == (3, 24)
    peaks.save(ops.getTime(), restart=False)
    first = np.loadtxt(tmp_path / "parts.out.first_time")
    ops.wipe()
    np.testing.assert_allclose(np.loadtxt(tmp_path / "parts.out"), np.loadtxt(tmp_path / "whole.out"), rtol=1e-5, atol=1e-5)
    reached = np.loadtxt(tmp_path / "parts.out")[2] >= 250.
    assert reached.any() and np.array_equal(np.isfinite(first), reached)
    assert not list(tmp_path.glob("*.part")) and not list(tmp_path.glob("*.new"))


def test_small_groups_are_read_when_opensees_has_no_room_for_their_files(frame, tmp_path, monkeypatch):
    """OpenSees skips every file after the 509th without a word, so the smallest groups are read step by step. Their peaks must be the same."""
    both = []
    for folder, room in (("files", 400), ("read", 1)):
        monkeypatch.setattr(f, "OPEN_FILES", room)
        (tmp_path / folder).mkdir()
        both.append(f.FullRecorders(ops, frame, tmp_path / folder, wall_tags=[], supports=[1, 2]))
    native, read = ([r["recorder"] is not None for r in full.peaks.rows] for full in both)
    assert all(native) and sum(read) == 1 and len(read) > 1
    ops.timeSeries("Path", 5, "-time", 0, 2, 3, 4, 5, 6, 7, "-values", 0, 0, 5, -8, 2, 1, 0)
    ops.pattern("Plain", 5, 5)
    ops.load(21, PUSH, 0, 0, 0, 0, 0)
    for step in range(5):
        assert ops.analyze(1) == 0
        for full in both:
            full.sample(ops.getTime())
            if step == 2:
                full.save()
    for full in both:
        full.close()
    ops.wipe()
    for row in both[0].native:
        one, other = (f.read_peaks(tmp_path / folder, row["file"])[1] for folder in ("files", "read"))
        np.testing.assert_allclose(other, one, rtol=1e-6, atol=1e-7, err_msg=row["file"])


def test_a_file_that_opensees_would_lose_is_refused(frame, tmp_path, monkeypatch):
    monkeypatch.setattr(f, "ROOM", 3)
    peaks = f.PeakRecorders(ops, tmp_path)
    for k in range(3):
        peaks.add(f"r{k}.out", [BASE], ("localForce",))
    peaks.add("read.out", [BASE], ("localForce",), read=True)
    with pytest.raises(RuntimeError, match="no room"):
        peaks.add("r4.out", [BASE], ("localForce",))


def test_a_stopped_run_keeps_member_and_storey_peaks(frame, tmp_path, monkeypatch):
    monkeypatch.setattr(f, "PART_SAMPLES", 2)
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    for step in range(3):
        assert ops.analyze(1) == 0
        recorder.sample(step + 1.0)
    # Nothing is closed here, as after a power cut. The third step is in the open part.
    index = f.json.loads((tmp_path / f.INDEX).read_text(encoding="utf-8"))
    assert (index["status"], index["through_s"]) == ("RECORDING", 2.0)
    assert f.read_peaks(tmp_path, "Column_Peak_Local_Force.out")[1].shape == (3, 4, 12)
    assert (tmp_path / f.STOREY_PEAKS).is_file()
    # A beam belongs to the storey below its floor.
    assert [index["storey_of"][str(BASE + k)] for k in range(6)] == [0, 0, 0, 1, 1, 1]
    recorder.close()


def test_live_table_is_readable_before_it_is_closed(tmp_path):
    table = f.LiveTable(tmp_path / "live.csv")
    for k in range(20):
        table.add([dict(time_s=k, force=2 * k)])
    assert len(list(csv.DictReader((tmp_path / "live.csv").open()))) == 20
    table.close()


def test_a_file_held_open_by_another_program_does_not_stop_the_run(frame, tmp_path, monkeypatch):
    """Windows refuses to replace a file that a viewer has open. The peaks must reach the disk at the next save."""
    peaks = f.PeakRecorders(ops, tmp_path)
    peaks.add("held.out", [BASE], ("localForce",))
    replace = f.os.replace

    def refuse(*_):
        raise PermissionError("in use")

    monkeypatch.setattr(f.os, "replace", refuse)
    assert ops.analyze(1) == 0
    peaks.save(1.)
    assert not (tmp_path / "held.out").exists()
    monkeypatch.setattr(f.os, "replace", replace)
    assert ops.analyze(1) == 0
    peaks.save(2., restart=False)
    assert np.loadtxt(tmp_path / "held.out").shape == (3, 12)


def test_storey_torsion_is_resultant_including_arm_and_applied_couple(frame, tmp_path):
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    ops.pattern("Plain", 2, 1)
    ops.load(22, 0, PUSH, 0, 0, 0, 7)
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    with (tmp_path / f.STOREY).open() as stream:
        r = next(csv.DictReader(stream))
    for k in (1, 2):
        assert float(r[f"S{k}_total_MZ_kNm"]) == pytest.approx(-7 - (BAY-1)*PUSH)


def test_steel_plates_are_not_floor_shells(frame, tmp_path, monkeypatch):
    monkeypatch.setattr(f.wall_steel_plates, "placed", lambda ops: {1: 900001})
    ops.section("ElasticMembranePlateSection", 10, 2.e8, .3, .028, 0.)
    ops.element("ShellMITC4", 900001, 1, 2, 12, 11, 10)
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    assert recorder.plates == [900001] and not recorder.slabs
    recorder.sample(1.0)
    recorder.close()
