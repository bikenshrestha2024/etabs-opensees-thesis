"""Check active and historical receipts without a native model."""

import json
import sys

import pytest
from test_m6_step_compare import build

from tools.kobe_recovery import m6_committed_summary as m


def edit(path, old, new):
    contents = path.read_text()
    assert old in contents
    path.write_text(contents.replace(old, new))


def case(tmp_path, trial=True):
    path = build(tmp_path / "case", trial)
    p = json.loads((path / "Progress.json").read_bytes())
    a = json.loads((path / "Native_Assembly_And_Gravity.json").read_bytes())
    d = json.loads((path / "Native_Device_Assignment.json").read_bytes())
    p.update(
        accepted_states=4 if trial else 3,
        status="DYNAMIC",
        elapsed_dynamic_s=12,
        failed_attempts=0,
        scope=a["scope"],
    )
    if trial:
        a["step_trial"] = p["step_trial"]
    else:
        p["orientation"] = a["scope"]["orientation"] = "YX"
        a["scope"].pop("header_attachment")
    for link in d["links"]:
        link["source_frame"] = 123
    for name, data in (
        ("Progress", p),
        ("Native_Assembly_And_Gravity", a),
        ("Native_Device_Assignment", d),
    ):
        (path / (name + ".json")).write_text(json.dumps(data))
    history = path / "Native_Device_History.csv"
    edit(history, "device_kind,", "device_kind,source_frame,force_response_type,")
    edit(history, ",FVD,", ",FVD,123,basicForce,")
    energy = path / "Accepted_Energy.csv"
    edit(energy, "time_s,", "time_s,relative_error,")
    energy.write_text(
        "".join(
            line if i == 0 else line.replace(",", ",0.1,", 1)
            for i, line in enumerate(energy.read_text().splitlines(True))
        )
    )
    return path


def test_includes_substeps_and_all_signed_peaks(tmp_path):
    folder = case(tmp_path)
    edit(folder / "Native_Device_History.csv", "2,0.5,0.005", "2,-100,-0.31")
    edit(
        folder / "Failure_Window_405_474.csv",
        "0.005,WALL_405_STRAIN_GAUGE,lower_jamb,vertical_strain,0.001",
        "0.005,WALL_405_STRAIN_GAUGE,lower_jamb,vertical_strain,-0.002",
    )
    r = m.summary(folder)
    assert not r["engineering_acceptance"] and not r["incomplete_tail"]
    assert r["end_s"] == 0.02 and r["accepted_increments"] == 3
    assert r["receipt"]["wall_s_per_increment"] == 4
    assert r["receipt"]["wall_s_per_10ms"] == 6
    assert r["receipt"]["simulated_s_per_hour"] == 6
    assert r["wall_405"]["vertical_strain"]["signed"] == -0.002
    assert r["wall_405"]["vertical_strain"]["gauge"] == "lower_jamb"
    assert r["wall_405"]["Fz_kN"]["signed"] == 42
    assert r["residual"]["moment_kNm"] == {"peak_abs": 99, "time_s": 0.005}
    assert r["fvd"]["finite_tags"] == len(r["devices"]) == 40
    assert r["fvd"]["force_kN"] == {
        "signed": -100,
        "peak_abs": 100,
        "tag": 2,
        "time_s": 0.005,
    }
    assert r["devices"][2]["piston_mm"]["signed"] == pytest.approx(-210)
    assert r["energy"]["gap_to_peak_input"] == pytest.approx(0.1)
    assert r["peak_error_pct_of_peak_input"] == pytest.approx(10)


def test_owner_and_signed_component(tmp_path):
    folder = case(tmp_path)
    edit(
        folder / "Failure_Window_405_474.csv",
        "0.005,SOLVER_TEST,",
        "0.005,ASSEMBLED_EQUILIBRIUM,0,force_kN_owner,42\n"
        "0.005,ASSEMBLED_EQUILIBRIUM,0,force_kN_dof,3\n"
        "0.005,ASSEMBLED_EQUILIBRIUM,0,force_kN_signed,-99\n0.005,SOLVER_TEST,",
    )
    assert m.summary(folder)["residual"]["force_kN"] == {
        "signed": -99,
        "peak_abs": 99,
        "time_s": 0.005,
        "owner": 42,
        "dof": 3,
    }


def test_old_scope_and_receipt_speed_with_earlier_limit(tmp_path):
    folder = case(tmp_path, False)
    r = m.summary(folder, 0.01)
    assert r["orientation"] == "YX" and r["step_trial"] is None
    assert r["receipt"]["accepted_s"] == 0.02 and r["end_s"] == 0.01
    assert r["receipt"]["wall_s_per_increment"] == 6
    assert r["devices"][2]["piston_mm"]["signed"] == pytest.approx(9)


def test_receipt_between_grid_boundaries_caps_newer_data(tmp_path):
    folder = case(tmp_path)
    edit(folder / "Progress.json", '"accepted_s": 0.02', '"accepted_s": 0.015')
    edit(folder / "Accepted_Energy.csv", "0.02,0.1,0.2", "0.02,0.1,nan")
    result = m.summary(folder)
    assert result["end_s"] == 0.01 and not result["incomplete_tail"]
    assert result["receipt"]["wall_s_per_10ms"] == 8


@pytest.mark.parametrize("name", m.FILES)
def test_unfinished_line_rolls_back_entire_interval_unless_explicit(tmp_path, name):
    folder = case(tmp_path)
    file = folder / (name + ".csv")
    file.write_bytes(file.read_bytes()[:-3])
    expected = m.summary(folder, 0.01)
    assert m.summary(folder) == expected | {"incomplete_tail": True}
    with pytest.raises(m.IncompleteTail):
        m.summary(folder, 0.02)


@pytest.mark.parametrize("end", [0, 0.005, 0.03, float("nan")])
def test_strict_grid(tmp_path, end):
    with pytest.raises(ValueError):
        m.summary(case(tmp_path), end)


@pytest.mark.parametrize(
    "name,old,new",
    [
        ("Native_Device_History.csv", "FVD,123,basicForce,3,", "FVD,123,basicForce,2,"),
        ("Native_Device_History.csv", "2,0.5,0.005", "2,nan,0.005"),
        ("Native_Device_History.csv", "FVD,123,", "FVD,124,"),
        ("Accepted_Energy.csv", "0.02,0.1,0.2", "0.02,0.1,0.3"),
        ("Progress.json", '"XY"', '"YX"'),
        ("Progress.json", '"accepted_states": 4', '"accepted_states": 2'),
        ("Committed_Iterations.csv", "1e-07", "1e-08"),
    ],
)
def test_corruption_never_causes_silent_fallback(tmp_path, name, old, new):
    folder = case(tmp_path)
    edit(folder / name, old, new)
    with pytest.raises(ValueError):
        m.summary(folder)


def test_cli_create_only(tmp_path, monkeypatch):
    out = tmp_path / "new.json"
    monkeypatch.setattr(
        sys, "argv", ["summary", str(case(tmp_path)), "--out", str(out)]
    )
    m.main()
    assert json.loads(out.read_bytes())["end_s"] == 0.02
    with pytest.raises(FileExistsError):
        m.main()
