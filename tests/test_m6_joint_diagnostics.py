"""Unit and optional native checks for the joint sensitivity diagnostics."""

import csv
import json
import math
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_joint_inertia as inertia
from tools.kobe_recovery import m6_joint_reform as reform
from tools.kobe_recovery import m6_joint_tangent as tangent


def test_reassembly_identifies_the_changed_layer():
    a = {(10, 2, 1): ((0.0002,), (-27.0,)), (10, 2, 2): ((0.0002,), (11.0,))}
    b = a.copy()
    b[(10, 2, 1)] = ((0.0002,), (-25.0,))
    result = reform.compare(a, b)
    assert result["layer"] == (10, 2, 1)
    assert result["max_strain_change"] == 0
    assert result["changed_layers"] == 1 and result["max_stress_change_kPa"] == 2


@pytest.mark.skipif(not os.getenv("M6_REFORM"), reason="Needs local trial")
def test_first_stress_change():
    path = Path(os.environ["M6_REFORM"]) / "Report.json"
    a, b = json.loads(path.read_bytes())["results"]
    assert a["first"]["changed_layers"] == 0
    assert b["first"]["layer"] == [106048, 4, 1]
    assert b["first"]["max_strain_change"] == 0
    assert b["first"]["max_stress_change_kPa"] == pytest.approx(1791.80075)
    assert b["reaction"][1] == pytest.approx(-55.63310046)
    assert b["second"]["changed_layers"] == 0
    assert b["first"]["changed_layers"] == 1
    assert b["increment"] < inertia.eq.DX and b["mixed"] < inertia.eq.MIXED
    assert b["t"] == pytest.approx(0.8325)
    initial, final = (b["first"][name + "_kPa"] for name in ("before", "after"))
    assert initial[3:] == final[3:]
    delta = [y - x for x, y in zip(initial[:3], final[:3], strict=True)]
    assert point_four_wrench(delta) == pytest.approx(b["reaction"], rel=0, abs=2e-9)


def point_four_wrench(delta):
    """Independent rectangular Q4 integration for 106048 at the outer layer, node 4."""
    s11, s22, s12 = delta
    w, h, depth = 1.0, 2.3 / 3, 0.11727509621699991
    q = (1 + 1 / math.sqrt(3)) / 2
    dy, dz = -q / w, q / h
    weight = w * h * depth / 4
    arm = (0.6 - depth) / 2
    fy = weight * (dy * s11 + dz * s12)
    fz = weight * (dy * s12 + dz * s22)
    return (0, fy, fz, 0, arm * fz, -arm * fy)


def test_archived_stress_change_accounts_for_free_joint_components():
    # kPa and kN, kN m. Recorded independently by the reactions-first probe.
    result = point_four_wrench(
        (1791.8007523258057, 594.6768086523061, -1032.2511095338723)
    )
    assert result == pytest.approx(
        (
            0,
            -55.63310045561593,
            32.05006449328425,
            0,
            7.735682149301368,
            13.427741531800933,
        ),
        rel=0,
        abs=2e-9,
    )


def test_plane_equivalent_stress_matches_free_lateral_tension():
    eps = 3.270817 / 33541.02
    assert tangent.equivalent((eps, -0.2 * eps, 0), 33541.02, 0.2) == pytest.approx(
        3.270817
    )
    assert tangent.equivalent((-eps, -eps, 0), 33541.02, 0.2) == 0


def test_condensed_stiffness_and_tangent_direction():
    import numpy as np

    sample = tangent.reduce(np.array([[2.0, 3.0], [3.0, 4.0]]), 0)
    assert sample["condensed_kN_m"] == pytest.approx(-0.25)
    assert sample["min_symmetric"] < 0
    assert sample["solve_error"] < 1e-12


def test_inertial_terms_leave_moment_components_unchanged():
    gravity = {10: (2.0, 3.0, -10.0, 5.0, 1.0, 2.0), 11: (0.0,) * 6}
    masses = {10: 2.0, 11: 0.0}
    corrected, terms = inertia.net(
        gravity, masses, lambda n: (3.0, -2.0, 0.5, 1.0, 2.0, 3.0)
    )
    assert corrected[10] == (-4.0, 7.0, -11.0, 5.0, 1.0, 2.0)
    assert terms[10] == (6.0, -4.0, 1.0, 0.0, 0.0, 0.0)
    assert corrected[11] == gravity[11]


def test_tail_divides_each_motion_increment_and_preserves_the_first_parent():
    plan = inertia.tail(1.275, 0.01, 0.0003125)
    assert len(plan) == 1040
    assert sum(plan[:16]) == pytest.approx(0.005)
    assert sum(plan) == pytest.approx(0.325)
    partial = inertia.tail(1.27515625, 0.01, 0.0003125)
    assert partial[0] == pytest.approx(0.00015625)
    assert sum(partial[:16]) == pytest.approx(0.00484375)
    assert inertia.tail(1.6, 0.01, 0.0003125) == []
    with pytest.raises(ValueError):
        inertia.tail(0.25, 0.0025, 0.0004)


def test_resume_uses_the_verified_replay_only(tmp_path):
    path = tmp_path / "stress10.csv"
    header = "t,step_s," + ",".join(inertia.eq.CHECKS) + "\n"
    zeros = ",0" * len(inertia.eq.CHECKS) + "\n"
    path.write_text(
        header + "0,0" + zeros + "0.01,0.01" + zeros + "0.02,0.01,55" + zeros[2:]
    )
    (tmp_path / "stress10.json").write_text('{"plan_s": [0.01, 0.01, 0.01]}')
    meta = {
        "version": "3.8.0",
        "model_sha256": "m",
        "fitted_web": {},
        "test": inertia.eq.DUAL,
        "tol": inertia.eq.DX,
        "mixed_rhs": inertia.eq.MIXED,
        "cap": inertia.eq.speed.CAP,
    }
    report = dict(
        meta,
        cases={
            "stress10": {
                "sha256": inertia.digest(path),
                "balanced": False,
                "accepted_s": 0.02,
            }
        },
    )
    (tmp_path / "Report.json").write_text(json.dumps(report))
    assert inertia.prefix(tmp_path, "stress10", meta)[1] == [0.01]
    with pytest.raises(ValueError, match="Different tol"):
        inertia.prefix(tmp_path, "stress10", dict(meta, tol=1e-6))
    path.write_text("t,step_s\n0,0\n")
    with pytest.raises(ValueError, match="Unverified prefix"):
        inertia.prefix(tmp_path, "stress10", meta)


@pytest.mark.skipif(not os.getenv("M6_TANGENT"), reason="Needs local trial")
def test_tension_surface():
    report = json.loads((Path(os.environ["M6_TANGENT"]) / "Report.json").read_bytes())
    a, b = report["probes"]["-1"], report["probes"]["-5"]
    assert a["effective_mpa"] < report["ft_mpa"] < b["effective_mpa"]
    assert a["condensed_kN_m"] > 0 > b["condensed_kN_m"]
    assert a["min_symmetric"] > 0 > b["min_symmetric"]
    assert report["return_error"] == 0
    assert report["cycle_relative_error"] < 1e-6


@pytest.mark.skipif(not os.getenv("M6_INERTIA"), reason="Needs local trial")
def test_recorded_mass():
    folder = Path(os.environ["M6_INERTIA"])
    report = json.loads((folder / "Report.json").read_bytes())
    assert set(report["cases"]) == {"stress10", "stress2p5"}
    for key, case in report["cases"].items():
        history = folder / (key + ".csv")
        assert inertia.digest(history) == case["sha256"]
        with history.open() as stream:
            rows = list(csv.DictReader(stream))
        assert float(rows[0]["t"]) == 0
        assert float(rows[-1]["t"]) == case["accepted_s"]
        assert math.fsum(float(r["step_s"]) for r in rows) == pytest.approx(
            case["accepted_s"]
        )
        assert all(
            0 < float(r["step_s"])
            and 0 < float(r["iterations"]) <= report["cap"]
            and 0 <= float(r["norm"]) <= report["tol"]
            and 0 <= float(r["mixed_rhs"]) <= report["mixed_rhs"]
            for r in rows[1:]
        )
        peaks = {k: max(abs(float(row[k])) for row in rows) for k in inertia.eq.CHECKS}
        assert inertia.eq.balanced(peaks)
        assert all(case["response"]["peak_abs"][k] == val for k, val in peaks.items())
        if case["complete"]:
            count = 160 if key == "stress10" else 640
            stations = {round(float(r["t"]), 10) for r in rows}
            assert all(round(i * 1.6 / count, 10) in stations for i in range(count + 1))
        assert case["mass"] == pytest.approx(334.453213812)
        assert case["corner_mass"] == pytest.approx(1.17192704)
        failure = case["replay_failure"] or {}
        assert case["balanced"] == ("unbalanced_s" not in failure)
        if not case["balanced"]:
            assert case["accepted_s"] < failure["unbalanced_s"]
            assert not inertia.eq.balanced(failure["failed_state"])
        assert case["complete"] == (abs(case["accepted_s"] - 1.6) < 1e-9)
    if all(c["complete"] for c in report["cases"].values()):
        assert set(report["relative_difference_percent"]) == set(inertia.rec.CHANNELS)
