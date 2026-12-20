"""Unit checks for the four-node imposed-strain coupon. [REF wall_replay.py.md]"""

import json
import os
import subprocess
import sys

import pytest

from tools.kobe_recovery import wall_replay as replay


def test_engineering_shear_and_normal_strains():
    disps = replay.moves((0.003, -0.002, 0.001))
    assert disps == pytest.approx(
        [0, 0, 0.003, 0.0005, 0.0035, -0.0015, 0.0005, -0.002]
    )


def test_tractions_have_correct_shear_sign_and_face_sum():
    force = replay.tractions((6, 4, 8))
    assert force == pytest.approx([-7, -6, -1, 2, 7, 6, 1, -2])
    assert sum(force[::2]) == sum(force[1::2]) == 0


@pytest.mark.parametrize("vector", [(0, 1), (0, 0, float("inf")), (0, float("nan"), 0)])
def test_missing_or_nonfinite(vector):
    with pytest.raises(ValueError):
        replay.error(vector, (0, 0, 0))


@pytest.mark.skipif(
    not os.getenv("M6_QUAD_ROOT"), reason="Private original native point replay"
)
def test_original_quad(tmp_path):
    out = tmp_path / "Result.json"
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "tools.kobe_recovery.wall_replay",
            os.environ["M6_QUAD_ROOT"],
            "--expect",
            "original",
            "--out",
            str(out),
        ],
        check=True,
        timeout=60,
    )
    r = json.loads(out.read_bytes())
    assert r["passed"] and r["rows"] == 437
    assert r["max_error_kPa"]["original"] < 1e-7
    assert r["max_error_kPa"]["restored"] == pytest.approx(
        1791.8007523258, abs=1e-7, rel=0
    )
    assert r["hold_changes_kPa"] == pytest.approx([1791.8007523258, 0], abs=1e-7, rel=0)
