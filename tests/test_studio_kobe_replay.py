"""[REF docs/source/tests/test_studio_kobe_replay.py.md]"""
import pytest

from components.ui import studio_kobe_replay as replay


def test_speed_trial_cannot_replace_production_method():
    assert replay._algorithm("KrylovNewton", .1) == ("KrylovNewton", "-maxDim", 5)
    assert replay._algorithm("Newton", 40.94) == ("Newton",)
    with pytest.raises(ValueError):
        replay._algorithm("KrylovNewton", 40.94)


def test_envelope_requires_both_edges_of_all_storeys_and_all_steps(tmp_path):
    path = tmp_path / "History.csv"
    header = ",".join(f"S{i}_Y_edge{j}_drift" for i in range(1, 26) for j in (1, 2))
    rows = [f"{i / 100}," + "0," * 49 + ("-0.00601" if i == 4094 else "0") for i in range(1, 4095)]
    original = "time_s," + header + "\n" + "\n".join(rows)
    path.write_text(original)
    assert replay._recorded_y(path) == .00601
    for bad in (original.replace("0.01,", "0.02,", 1), original.replace("-0.00601", "nan"),
                original.rsplit("\n", 1)[0]):
        path.write_text(bad)
        with pytest.raises(ValueError):
            replay._recorded_y(path)


def test_kobe_screen_never_releases_partial_or_mismatched_histories():
    point = {"drift_ratio": .00599}
    row = dict(status="RUNNING", accepted_steps=4094, accepted_s=40.94, orientation="XY",
               peak_edge=[{}, point])
    assert replay.screen(row, "XY", "abc")[0] == "PARTIAL"
    row.update(status="COMPLETE_RESEARCH_HISTORY", dt_s=.01, model_sha256="abc", peak_edge={"Y": point})
    assert replay.screen(row, "XY", "abc")[0] == "BELOW"
    for field, bad in (("accepted_steps", 4093), ("accepted_s", 40.), ("orientation", "YX"),
                       ("model_sha256", "def"), ("dt_s", .005)):
        with pytest.raises(ValueError):
            replay.screen({**row, field: bad}, "XY", "abc")
    point["drift_ratio"] = .006
    assert replay.screen(row, "XY", "abc")[0] == "AT OR ABOVE"
    for value in (float("nan"), -1):
        point["drift_ratio"] = value
        with pytest.raises(ValueError):
            replay.screen(row, "XY", "abc")
