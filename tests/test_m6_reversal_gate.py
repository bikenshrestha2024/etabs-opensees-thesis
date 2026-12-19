"""Header recovery eligibility must depend on complete signed histories."""

import hashlib
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_reversal_gate as gate


def samples():
    rows = []
    for i, (u, v, w) in enumerate(
        ((0.005, 20, 0.05), (-0.005, -20, 0.05), (0.005, 20, 0.05), (0.0, 0.0, 0.0)), 1
    ):
        rows.append(
            {
                "time_s": 0.4 * i,
                "displacement_m": u,
                "shear_kN": v,
                "slip_m": u,
                "iterations": 3.0,
                "RY_rad": 0.0,
                "right_Z_kN": v,
                "left_Z_kN": -v,
                "free_force_kN": 0.0,
                "free_moment_kNm": 0.0,
                "balance_kN": 0.0,
                "work_kJ": w,
                "accepted_method": "newton",
            }
        )
    return rows


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("time_s", 0.401),
        ("displacement_m", -0.005),
        ("balance_kN", 1.0),
        ("left_Z_kN", 0.0),
        ("shear_kN", -20.0),
        ("free_force_kN", float("nan")),
        ("work_kJ", -0.05),
        ("iterations", 2.5),
    ],
)
def test_bad_sample_rejected(field, value):
    rows = samples()
    gate.check_path(rows, 1, False, False, False)
    rows[0][field] = value
    with pytest.raises(ValueError):
        gate.check_path(rows, 1, False, False, False)


def test_missing_step_and_intermediate_sign_change():
    rows = samples()
    with pytest.raises(ValueError):
        gate.check_path(rows[:-1], 1, False, False, False)
    changed = [dict(r) for r in rows]
    changed[1]["shear_kN"] *= -1
    with pytest.raises(ValueError, match="shear_kN"):
        gate.compare(rows, changed)


@pytest.mark.skipif(not os.getenv("M6_OPENING_ROOT"), reason="Private fallback archive unavailable")
def test_archive_without_publishing():
    root = Path(os.environ["M6_OPENING_ROOT"])
    if not (root / "Load_Path/Reversal829_recovery_smooth/History.csv").is_file():
        pytest.skip("Private reversal archive unavailable")
    data = gate.evaluate(root)
    assert data["eligible"] is True
    assert data["histories"] == {
        f"../{n}/History.csv": hashlib.sha256(
            (root / "Load_Path" / n / "History.csv").read_bytes()
        ).hexdigest()
        for n in ("Reversal829_recovery", "Reversal829_recovery_smooth")
    }
    assert data["trials"] == 28 and data["steps"] == 12000
    assert data["accepted_method"] == {"newton": 11768, "initial_current": 232, "search": 0}
    assert data["max_abs_difference"]["shear_kN"] < 2e-5
    assert data["max_abs_difference"]["work_kJ"] < 4e-9
