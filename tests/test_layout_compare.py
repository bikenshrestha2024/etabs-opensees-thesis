"""Saved M6 pilot comparisons, no native solver or external data required."""

import csv
import hashlib
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import layout_compare as compare
from tools.kobe_recovery import m6_member_history as members


def put(path, data):
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def table(path, titles, data):
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(titles.split())
        writer.writerows(data)


def case(root, axis, half):
    folder = root / "Cube" / axis
    (folder / "model").mkdir(parents=True)
    model = put(folder / members.MODEL, {})
    objects = list(range(100))
    links = [{"solver_tag": k, "source_frame": str(k)} for k in range(40)]
    put(
        folder / "Native_Device_Assignment.json",
        {"layout": "M6", "links": links, "active": 40, "model_sha256": model},
    )
    put(folder / "FVD_Sizing.json", {"basis": "trial"})
    put(folder / "Base_Transfer.json", {"test": True})
    put(folder / members.MAPPING, {f"AREA:{k}": [0, 0, 9000000 + k] for k in objects})
    demand = put(
        folder / "M6_Coupling_Research_Demand.json",
        {
            "model_data_sha256": model,
            "header_attachment": "SHARED_NODES",
            "lintels": [{"object": str(k)} for k in objects],
        },
    )
    card = put(
        folder / "Trial.json",
        {
            "trial_type": "FITTED_WALL_RESEARCH",
            "scope": "M6",
            "assignment": "c" * 64,
            "cylinder_factor": 0.8,
            "wall_concrete": {"fpcc": -36},
            "dt_s": 0.01,
            "test": "NormDispAndUnbalance",
            "tolerance": 1e-8,
            "mixed_rhs_limit": 0.01,
            "maximum_step_s": 0.005 if half else 0.01,
            "bounded_intervals": 2,
        },
    )
    motion = {
        "event": "Kobe",
        "runtime_dt_s": 0.01,
        "runtime_duration_s": 40.94,
        "additional_spectral_scale": 1.0,
        "source_sha256_A": "a" * 64,
        "source_sha256_B": "b" * 64,
        "opensees_path_unit_factor": 9.81,
    }
    scope = {
        "model_sha256": model,
        "input_sha256": demand,
        "wall_card_sha256": "c" * 64,
        "fitted_trial_sha256": card,
        "motion": motion,
        "layout": "M6",
        "orientation": axis,
        "header_attachment": "SHARED_NODES",
        "active_fvd_tags": list(range(40)),
        "physical_supports": list(range(32)),
        "shear_hinges": 100,
    }
    put(folder / "Native_Assembly_And_Gravity.json", {"scope": scope})
    steps = [0.005, 0.01, 0.015, 0.02] if half else [0.01, 0.02]
    dt = steps[0]
    put(
        folder / "Progress.json",
        {
            "scope": scope,
            "status": "BOUNDED SOLVER COMPLETE",
            "accepted_s": 0.02,
            "accepted_states": len(steps) + 1,
            "orientation": axis,
            "layout": "M6",
            "target_s": 0.02,
            "full_record": False,
            "elapsed_dynamic_s": 12.0,
            "failed_attempts": int(not half),
        },
    )
    table(
        folder / "Committed_Iterations.csv",
        "time_s dt_s iterations failed_attempts",
        [(t, dt, 3, int(not half)) for t in steps],
    )
    attempts = [] if half else [[0, 0.01, -3, 2, 13, "", ""]]
    table(
        folder.parent / f"{axis}_attempts.csv",
        "from_s dt_s result solve_s iterations correction_norm mixed_rhs_norm",
        attempts + [[t - dt, dt, 0, 1, 3, 1e-10, 1e-4] for t in steps],
    )
    times = [0, *steps]
    table(
        folder / "Building_History.csv",
        "time_s roof_X_m roof_Y_m base_Fx_kN base_Fy_kN max_drift_X max_drift_Y",
        [
            (
                t,
                t if t in (0.0, 0.01, 0.02) else 999,
                -t,
                -2 * t,
                3 * t,
                t / 1000,
                t / 500,
            )
            for t in times
        ],
    )
    table(
        folder / "Ground_Acceleration.csv",
        "time_s ag_X_m_s2 ag_Y_m_s2",
        [(t, t, -t) if axis == "XY" else (t, -t, t) for t in times],
    )
    table(
        folder / "Native_Device_History.csv",
        "time_s element_tag source_frame device_kind signed_force_kN relative_displacement_m relative_velocity_m_s",
        [
            (t, k, k, "FVD", k * t * (2 if half else 1), t, t)
            for t in times
            for k in range(40)
        ],
    )
    table(
        folder / "Opening_Shears.csv",
        "time_s object tag shear_kN slip_m",
        [(t, k, 9000000 + k, -k * t, t) for t in times for k in objects],
    )
    table(
        folder / "Failure_Window_405_474.csv",
        "time_s group tag response value",
        [
            (t, *values)
            for t in steps
            for values in [
                *(
                    ("WALL_405_BOTTOM_CUT", 405, k, -t)
                    for k in ["Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"]
                ),
                *(
                    ("WALL_405_STRAIN_GAUGE", k, "vertical_strain", t / 100)
                    for k in [
                        "lower_jamb",
                        "upper_jamb",
                        *(f"row_{i}" for i in range(1, 6)),
                    ]
                ),
            ]
        ],
    )


@pytest.fixture
def pair(tmp_path):
    roots = (tmp_path / "adaptive", tmp_path / "half")
    for half, root in enumerate(roots):
        for axis in ("XY", "YX"):
            case(root, axis, bool(half))
    return roots


def test_subdivision_and_rejected_cost(pair):
    data = compare.compare(*pair, 0.02)
    assert data["status"] == "BOUNDED_DIAGNOSTIC_ONLY"
    case = data["cases"]["XY"]
    assert case["reference"]["rejected_s"] == 2
    assert case["pilot"]["solve_s_per_step"] == 1
    assert (
        case["pilot"]["solve_s_per_10ms"] == case["reference"]["solve_s_per_10ms"] == 2
    )
    responses = case["responses"]
    assert responses["roof_X_mm"]["pilot"]["signed"] == 20
    assert responses["fvd_force_kN"]["peak_change_pct"] == pytest.approx(100)
    assert responses["coupling_shear_kN"]["pilot"]["signed"] == -1.98
    assert responses["coupling_shear_kN"]["pilot"]["channel"] == "99"
    assert case["solve_time_change_pct"] == 0
    assert responses["wall405_Fz_kN"]["pilot"]["signed"] == -0.02
    assert responses["wall405_vertical_microstrain"]["pilot"]["signed"] == 200
    assert (
        compare.compare(*pair, 0.01)["cases"]["YX"]["pilot"]["elapsed_dynamic_s"]
        is None
    )


@pytest.mark.parametrize("through", [0.015, 0.03, 0, -1, float("nan")])
def test_horizon(pair, through):
    with pytest.raises(ValueError):
        compare.compare(*pair, through)


@pytest.mark.parametrize(
    "bad",
    [
        "source",
        "sizing",
        "motion_hash",
        "wrong_axis",
        "ground",
        "timing",
        "missing_fvd",
        "skipped_knot",
        "stale_stop",
        "duplicate_opening",
    ],
)
def test_changed_input_or_missing_evidence(pair, bad):
    folder = pair[1] / "Cube" / "YX"
    if bad == "source":
        put(folder / members.MODEL, {"different": True})
    elif bad == "sizing":
        put(folder / "FVD_Sizing.json", {"different": True})
    elif bad == "motion_hash":
        for file in ("Progress.json", "Native_Assembly_And_Gravity.json"):
            path = folder / file
            data = json.loads(path.read_bytes())
            data["scope"]["motion"]["source_sha256_A"] = "f" * 64
            put(path, data)
    elif bad == "wrong_axis":
        path = folder / "Progress.json"
        put(path, dict(json.loads(path.read_bytes()), orientation="XY"))
    elif bad == "ground":
        path = folder / "Ground_Acceleration.csv"
        path.write_bytes((folder.parent / "XY" / path.name).read_bytes())
    elif bad == "stale_stop":
        put(folder / "Stopped.json", {"progress_sha256": "wrong"})
    else:
        path = (
            folder
            / {
                "timing": "../YX_attempts.csv",
                "missing_fvd": "Native_Device_History.csv",
                "skipped_knot": "Committed_Iterations.csv",
                "duplicate_opening": "Opening_Shears.csv",
            }[bad]
        )
        lines = path.read_text().splitlines()
        if bad == "duplicate_opening":
            lines[-1] = lines[-2]
        else:
            del lines[2]
        path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError):
        compare.compare(*pair, 0.02)


@pytest.mark.skipif(
    "M6_KOBE_TRANSFER" not in os.environ, reason="Private stopped pilots"
)
def test_stopped_archive_self_check():
    root = Path(os.environ["M6_KOBE_TRANSFER"]).parent
    data = compare.compare(root, root, 2.52)
    assert data["self_check"]
    for case in data["cases"].values():
        assert case["reference"]["worker"] == "STOPPED"
        assert case["reference"]["rejected_s"] > 0
        assert all(r["max_abs_difference"] == 0 for r in case["responses"].values())
