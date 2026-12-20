"""Small direct-history fixtures exercise cutbacks and matched response comparisons."""

import csv
import json

import pytest

from tools.kobe_recovery import m6_step_compare as m


def build(path, trial):
    path.mkdir()
    times = [0, 0.005, 0.01, 0.02] if trial else [0, 0.01, 0.02]
    settings = {"dt_s": 0.01, "max_iterations": 24, "tolerance": 1e-7}
    progress = {
        "orientation": "XY",
        "layout": "M6",
        "target_s": 40.94,
        "accepted_s": 0.02,
    }
    if trial:
        progress["step_trial"] = settings

    def save(name, item):
        (path / (name + ".json")).write_text(json.dumps(item))

    save("Progress", progress)
    for name in (
        "M6_Coupling_Research_Demand",
        "Confined_Wall_Panels",
        "Layered_Core_Transfer",
    ):
        save(name, {"data": name})
    scope = {
        "model_sha256": "same",
        "input_sha256": m.digest(path / "M6_Coupling_Research_Demand.json"),
        "motion": {
            "event": "Kobe",
            "runtime_dt_s": 0.01,
            "additional_spectral_scale": 1,
            "opensees_path_unit_factor": 9.81,
        },
        "physical_supports": list(range(32)),
        "header_attachment": "SHARED_NODES",
        "layout": "M6",
        "orientation": "XY",
        "active_fvd_tags": list(range(40)),
        "boundary_panels": 3000,
        "grid_m": [1, 1, 0.8],
        "slab_audit": {},
        "formulation": "shared",
        "wall_405_panel_tags": [405],
    }
    save(
        "Native_Assembly_And_Gravity",
        {"scope": scope, "gravity": {"gravity_frozen": True}},
    )
    save(
        "Native_Device_Assignment",
        {
            "model_sha256": "same",
            "layout": "M6",
            "links": [{"tag": i, "group": "C"} for i in range(40)],
            "selected": {"C": {"K": 1000}},
        },
    )

    def table(name, columns, rows):
        with (path / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["time_s", *columns.split()])
            writer.writerows(rows)

    table(
        "Committed_Iterations",
        "dt_s iterations failed_attempts tolerance",
        [
            (t, t - old, 4, 0, 1e-7 if trial else 1e-8)
            for t, old in zip(times[1:], times[:-1], strict=True)
        ],
    )
    table("Ground_Acceleration", "ag_X_m_s2 ag_Y_m_s2", [(t, t, -t) for t in times])
    table("Building_History", "roof_X_m roof_Y_m", [(t, t, 0) for t in times])
    table(
        "Accepted_Energy",
        "input_kJ device_kJ error_kJ gravity_work_kJ sum_kJ",
        [(t, 10 * t, 2 * t, t, 0, 9 * t) for t in times],
    )
    table(
        "Native_Device_History",
        "device_kind element_tag signed_force_kN relative_displacement_m",
        [
            (t, "FVD", i, 100 * t if i == 2 else 0, t if i == 2 else 0)
            for t in times
            for i in range(40)
        ],
    )
    rows = []
    for t in times[1:]:
        rows.extend(
            (t, "STORY_CENTRE", i, f"drift_{axis}", t * 0.01)
            for i in range(1, 26)
            for axis in "XY"
        )
        rows.extend(
            (t, "WALL_405_BOTTOM_CUT", 405, key, 42)
            for key in ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
        )
        rows.extend(
            (t, "WALL_405_STRAIN_GAUGE", tag, "vertical_strain", 0.001)
            for tag in (
                "upper_jamb",
                "lower_jamb",
                "row_1",
                "row_2",
                "row_3",
                "row_4",
                "row_5",
            )
        )
        rows.extend(
            (t, "ASSEMBLED_EQUILIBRIUM", 0, key, 99 if t == 0.005 else 2)
            for key in ("max_force_kN", "max_moment_kNm")
        )
        rows.append((t, "SOLVER_TEST", 0, "displacement_increment_norm", 1e-9))
    table("Failure_Window_405_474", "group tag response value", rows)
    return path


def test_substeps_excluded_from_matching_retained_in_residual(tmp_path):
    ref, trial = build(tmp_path / "ref", False), build(tmp_path / "trial", True)
    report = m.compare(ref, trial, 0.02)
    assert report["samples"] == 3 and not report["engineering_acceptance"]
    assert report["trial"]["accepted_increments"] == 3
    assert report["trial"]["residual_max_force_kN"] == 99
    assert report["aligned"]["residual_max_force_kN"]["trial"]["peak_abs"] == 2
    assert report["aligned"]["piston_mm"]["reference"]["peak_abs"] == pytest.approx(18)
    assert report["trial"]["end_energy"]["device_kJ"] == 0.04
    assert all(r["difference"]["peak_abs"] == 0 for r in report["aligned"].values())
    assert m.compare(ref, None, 0.01)["self_check"]


def test_time_shift_distinct_from_peak_difference():
    def seq(x, y):
        return [(t, (1.0, 2.0), {("drift_X", 4): v}) for t, v in ((0.01, x), (0.02, y))]

    r = m.summarize(seq(-4, 1), seq(1, -5))["drift_X"]
    assert r["peak_change_pct"] == 25
    assert r["peak_time_shift_s"] == 0.01
    assert r["difference"] == {
        "peak_abs": 6,
        "signed": -6,
        "time_s": 0.02,
        "location": 4,
    }
    assert r["max_difference_pct_of_reference_peak"] == 150


@pytest.mark.parametrize(
    "filename,old,new",
    [
        ("Progress.json", '"XY"', '"YX"'),
        ("Progress.json", '"accepted_s": 0.02', '"accepted_s": 0.01'),
        ("Native_Assembly_And_Gravity.json", '"SHARED_NODES"', '"ORIGINAL"'),
        ("Confined_Wall_Panels.json", "data", "different"),
        ("Ground_Acceleration.csv", "0.02,0.02", "0.02,0.03"),
        ("Native_Device_History.csv", "FVD,12,", "FVD,11,"),
        ("Failure_Window_405_474.csv", "upper_jamb", "lower_jamb"),
        ("Accepted_Energy.csv", "0.02,0.2", "0.02,nan"),
        ("Committed_Iterations.csv", "0.01,0.005", "0.011,0.005"),
    ],
)
def test_mismatched_or_incomplete_prefix_refused(tmp_path, filename, old, new):
    ref, trial = build(tmp_path / "ref", False), build(tmp_path / "trial", True)
    file = trial / filename
    assert old in file.read_text()
    file.write_text(file.read_text().replace(old, new))
    with pytest.raises(ValueError):
        m.compare(ref, trial, 0.02)
