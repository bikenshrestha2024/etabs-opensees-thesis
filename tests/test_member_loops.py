"""Recorded loops of single members, read from a small copy of the files of a finished run."""
from __future__ import annotations

import csv
import json

import numpy as np
import pytest

from components.nbc105 import member_details as details
from components.nonlinear_time_history import member_histories, member_loops

TIME = np.linspace(0, 1, 41)
WAVE = np.sin(4 * np.pi * TIME)


def _save(folder, groups):
    """Write groups {category: (names, channels, array sample x member x channel)} as the recorder does."""
    index, columns, at = [], [TIME[:, None]], 0
    for category, (names, channels, data) in groups.items():
        index.append(dict(category=category, members=names, channels=channels, first=at))
        columns.append(data.reshape(len(TIME), -1))
        at += len(names) * len(channels)
    table = np.hstack(columns).astype("<f4")
    table.tofile(folder / member_histories.DATA)
    (folder / member_histories.INDEX).write_text(json.dumps(dict(columns=table.shape[1], groups=index)), encoding="utf-8")


@pytest.fixture
def run(tmp_path):
    case = tmp_path / "Runs/OutriggerBeamsT3_M5_Test_YX_ULS_1/M5_Test_YX_ULS_1"
    folder = case / "NONLINEAR_RC/YX"
    folder.mkdir(parents=True)
    return folder


FRAME = ["N", "MY_I", "MZ_I", "MY_J", "MZ_J", "KZ_I", "KY_I", "KZ_J", "KY_J"]


def test_a_beam_zone_takes_its_own_widest_end(run):
    beam = next(m for m in details.members("M5", "Beam", 13) if m["middle"])
    pieces = member_loops.pieces(beam)
    assert pieces["START"][0] == 0 and sorted(k for v in pieces.values() for k in v) == list(range(sum(map(len, pieces.values()))))
    count, other = sum(map(len, pieces.values())), "another"
    data = np.zeros((len(TIME), count + 1, len(FRAME)))
    last = pieces["END"][-1]
    data[:, last + 1, FRAME.index("KY_J")] = .02 * WAVE
    data[:, last + 1, FRAME.index("MY_J")] = 3000 * WAVE
    data[:, 1, FRAME.index("KY_I")] = .004 * WAVE
    data[:, 1, FRAME.index("MY_I")] = -900 * WAVE                             # end forces at I act against the section force
    _save(run, {"BEAM": ([other] + [beam["member"]] * count, FRAME, data)})
    loop = member_loops.read(run, beam, "END", "M5 Test YX")
    assert loop["run"] == "M5 Test YX" and loop["ylabel"] == "Moment (kN·m)"
    assert loop["scale"] * max(loop["x"]) == pytest.approx(20, rel=1e-3) and max(loop["y"]) == pytest.approx(3000, rel=1e-3)
    start = member_loops.read(run, beam, "START", "M5 Test YX")
    assert max(start["y"]) == pytest.approx(900, rel=1e-3) and np.dot(start["x"], start["y"]) > 0
    assert start["axis"] == "Y" and start["end"] == "I" and np.allclose(start["time_s"], TIME)
    assert member_loops.read(run, beam, "missing zone") is None


def test_a_column_takes_the_wider_direction(run):
    column = details.members("M5", "Column", 1)[0]
    data = np.zeros((len(TIME), 1, len(FRAME)))
    data[:, 0, FRAME.index("KZ_I")], data[:, 0, FRAME.index("MZ_I")] = .003 * WAVE, -8000 * WAVE
    data[:, 0, FRAME.index("KY_I")], data[:, 0, FRAME.index("MY_I")] = .001 * WAVE, -2000 * WAVE
    _save(run, {"COLUMN": ([column["member"]], FRAME, data)})
    loop = member_loops.read(run, column)
    assert max(loop["y"]) == pytest.approx(8000, rel=1e-3) and "lower end" in loop["where"]
    assert loop["axis"] == "Z" and loop["samples"] == 41
    data[2, 0, FRAME.index("MZ_I")] = np.nan
    _save(run, {"COLUMN": ([column["member"]], FRAME, data)})
    assert member_loops.read(run, column) is None


def test_a_coupling_beam_is_found_by_its_object(run):
    beam = details.members("M5", "Coupling beam", 5)[0]
    name = beam["source"].split()[-1]
    data = np.stack([4000 * WAVE, .01 * WAVE], axis=-1)[:, None, :]
    _save(run, {"COUPLING BEAM": ([name], ["V_kN", "slip_m"], data)})
    loop = member_loops.read(run, beam)
    assert loop["scale"] * max(loop["x"]) == pytest.approx(10, rel=1e-3) and max(loop["y"]) == pytest.approx(4000, rel=1e-3) and loop["ylabel"] == "Shear (kN)"
    assert loop["source"] == "Member_History.f32" and loop["samples"] == len(TIME)
    t = np.linspace(0, 1, 81)
    shear = 4000 * np.sin(4 * np.pi * t)
    shear[1] = -5099.5
    path = run / "Coupling_Beam_History.csv"
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s", f"L{name}_V_kN", f"L{name}_slip_m"])
        writer.writerows(zip(t, shear, .01 * np.sin(4 * np.pi * t)))
    loop = member_loops.read(run, beam)
    assert loop["source"] == path.name and loop["samples"] == 81
    assert loop["time_s"][1] == t[1] and loop["y"][1] == -5099.5 and loop["x"][1] > 0
    assert member_loops._from_histories(member_histories.SavedHistories(run), beam)["samples"] == 41
    with path.open("a", newline="") as file:
        csv.writer(file).writerow([t[-1], 10, 10])
    assert member_loops.read(run, beam) is None  # never hide a malformed accepted-step file


def test_a_wall_takes_the_end_with_the_largest_strain_range(run):
    wall = details.members("M5", "Shear wall", 1)[0]
    channels = ["first_vertical_strain", "last_vertical_strain", "first_vertical_stress", "last_vertical_stress"]
    data = np.zeros((len(TIME), 3, 4))
    data[:, 2, 1], data[:, 2, 3] = .002 * WAVE, 30000 * WAVE                  # kPa
    data[:, 0, 1], data[:, 0, 3] = .009 * WAVE, 90000 * WAVE                  # another pier
    _save(run, {"WALL": (["0", "1", "2"], channels, data)})
    zones = dict(panels=[dict(pier_id="other", shell_index=0), dict(pier_id=wall["member"], shell_index=1), dict(pier_id=wall["member"], shell_index=2)])
    (run.parents[1] / "Wall_Boundary_Zones.json").write_text(json.dumps(zones), encoding="utf-8")
    loop = member_loops.read(run, wall)
    assert loop["scale"] * max(loop["x"]) == pytest.approx(.2, rel=1e-3) and max(loop["y"]) == pytest.approx(30, rel=1e-3)
    assert loop["ylabel"] == "Wall end, concrete and bars (MPa)"
    assert loop["shell_index"] == "2" and loop["end"] == "last"
    history = member_histories.SavedHistories(run)
    assert member_loops._widest_wall(history, zones["panels"][1:]) == wall["member"]
    assert np.array_equal(member_loops._from_histories(history, wall, panels=zones["panels"])["y"], loop["y"])


def test_braces_and_dampers_come_from_their_own_files(run):
    brace, damper = details.members("M5", "Steel brace")[0], details.members("M6", "Damper")[0]
    with (run / "Brace_History.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s", f"B{brace['member']}_N_kN", f"B{brace['member']}_extension_m"])
        writer.writerows(zip(TIME, 5000 * WAVE, .01 * WAVE))
    loop = member_loops.read(run, brace)
    assert loop["scale"] * max(loop["x"]) == pytest.approx(10) and max(loop["y"]) == pytest.approx(5000)
    with (run / "Device_Accepted_Step_History.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s", "element_tag", "source_frame", "relative_displacement_m", "signed_force_kN"])
        for t, w in zip(TIME, WAVE):
            writer.writerows([(t, 1, "0", 9, 9), (t, 2, damper["member"], .02 * w, 1500 * w)])
    loop = member_loops.read(run, damper)
    assert len(loop["x"]) == len(TIME) and loop["scale"] * max(loop["x"]) == pytest.approx(20) and max(loop["y"]) == pytest.approx(1500)
    assert loop["tag"] == "2" and loop["source"] == "Device_Accepted_Step_History.csv"
    with (run / "Device_Accepted_Step_History.csv").open("a", newline="") as file:
        csv.writer(file).writerow((TIME[-1], 2, damper["member"], .02, 1500))
    assert member_loops.read(run, damper) is None


def test_a_missing_file_gives_no_loop(run):
    for family in details.FAMILIES:
        layout = "M6" if family == "Damper" else "M5"
        assert member_loops.read(run, details.members(layout, family)[0]) is None


def test_the_folder_of_a_run_is_found_by_its_name(run):
    root = run.parents[4]
    assert member_loops.folder(root, "OutriggerBeamsT3_M5_Test_YX_ULS_1", "YX") == run
    assert member_loops.folder(root, "OutriggerBeamsT3_M5_Test_YX_ULS_1", "XY") is None


def test_cover_peak_compares_same_time_and_end_on_the_installed_section():
    class History:
        time = np.array([0., .1, .2])
        index = {"groups": [{"category": "BEAM", "tags": [100001, 100002]}]}

        def group(self, category):
            channels = ["EPS_I", "KZ_I", "KY_I", "EPS_J", "KZ_J", "KY_J"]
            values = np.zeros((3, 2, 6), dtype=np.float32)
            values[1, 0, 4:6] = .002, -.012
            values[2, 0, 0] = -.0059
            values[2, 1, 0] = -.008
            return ["321", "322"], channels, values

    model = dict(frame_section={"0": 11, "1": 12},
                 layouts=[dict(section_tag=tag, kind="BEAM", eps_cover_lost=.006, eps_cu=limit,
                               eps_cc=.004, fibre_points_m={"COVER": (.25, .5), "CORE": (.2, .4)})
                          for tag, limit in [(11, .01), (12, .012)]])
    trial = member_loops.cover_peak(History(), model, "BEAM", [100001])
    assert (trial["member"], trial["end"], trial["at"], trial["samples"]) == ("321", "J", .1, 1)
    assert trial["strain"] == pytest.approx(.0065)
    assert trial["core_ratio"] == pytest.approx(.52)
    whole = member_loops.cover_peak(History(), model, "BEAM")
    assert whole["member"] == "322" and whole["flagged"] == 2
    assert whole["core_limit"] == .012
