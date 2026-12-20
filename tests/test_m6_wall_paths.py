"""Regression checks for the isolated M6 wall matrix verification."""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_wall_paths as paths


def test_pressure_and_face_consistency():
    # A unit square under equal in-plane compression.
    stress = [-50.0, -50.0, 0.0] * 4
    force = [25.0, 25.0, -25.0, 25.0, -25.0, -25.0, 25.0, -25.0]
    assert paths.face_error(stress, force, True) == 0
    assert paths.face_error(stress, force, False) == 50
    force[2] -= 1
    assert paths.face_error(stress, force, True) == 1
    stress[11] = float("nan")
    with pytest.raises(ValueError):
        paths.face_error(stress, force, True)


def test_refinement_checks_signed_curve_and_refuses_incomplete_paths():
    coarse = [(0.0, 0.0), (-0.01, -1.0), (0.0, 1.0)]
    fine = [(0.0, 0.0), (-0.005, -0.5), (-0.01, -1.0), (-0.005, 0.0), (0.0, -1.0)]
    assert paths.history_error(coarse, fine, 2.0) == pytest.approx(100)
    with pytest.raises(ValueError):
        paths.history_error(coarse, fine[:-1], 2.0)
    fine[2] = (-0.02, -1.0)
    with pytest.raises(ValueError):
        paths.history_error(coarse, fine, 2.0)


@pytest.mark.skipif(
    os.environ.get("M6_WALL_PATH_TEST") != "1", reason="Private M6 native inputs"
)
def test_native_paths(tmp_path):
    direct = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/Step_Trials/Direct"
    out = tmp_path / "trial"
    result = paths.run(direct, Path(os.environ["KOBE_WORKER_REPO"]), out)
    assert result["original_web"]["peak_mpa"] == pytest.approx(99.278, abs=0.001)
    web, *cores = result["matrices"]
    assert len(cores) == 7 and sum(c["panels"] for c in cores) == 3000
    assert web["monotonic"]["peak_mpa"] == pytest.approx(45.0, abs=1e-4)
    assert web["monotonic"]["peak_strain"] == pytest.approx(0.002683, abs=2e-6)
    assert web["equal_biaxial"]["fine"]["peak_mpa"] == pytest.approx(52.2, abs=1e-3)
    assert web["cyclic"]["fine"]["work_kJ_m3"] > 0
    assert web["cyclic"]["fine"]["reload_mpa"] < web["cyclic"]["fine"]["first_mpa"]
    assert (out / "Report.json").is_file()
    with pytest.raises(FileExistsError):
        paths.run(direct, Path(os.environ["KOBE_WORKER_REPO"]), out)
