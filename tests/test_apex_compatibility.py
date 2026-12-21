"""Regression checks for grid 3-BC. [REF tools/kobe_recovery/apex_compatibility.py.md]"""

import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import apex_compatibility as a


def test_relative_motion_and_signed_apex_force():
    q = np.array([[[0.2, 0.6], [0.2, -0.2], [0.7, 0.9]]])
    components = a.split(q)
    assert components[0] == pytest.approx([0.7, 0.5, -0.4])
    assert a.split(q + [2.5, -10.0]) == pytest.approx(components)
    u = a.project(components)
    assert u[0] == pytest.approx([0.5 * a.X + 0.3 * a.Z, -0.5 * a.X + 1.1 * a.Z])
    assert a.fixed_feet(u)[0, 2] == pytest.approx([0.5 - 0.4 * a.Z / a.X, 0.7])
    assert a.vertical(np.array([[1.0, -1.0], [2.0, 3.0]])) == pytest.approx(
        [0.0, -5.0 * a.Z]
    )


def test_reject_unexplained_horizontal_slip():
    with pytest.raises(ValueError, match="diaphragm"):
        a.split(np.array([[[1.0, 0.0], [0.0, 0.0], [0.0, 0.0]]]))


def test_full_trajectory_replay_has_memory_and_no_force_for_common_rigid_motion():
    t = np.arange(60) * a.DT
    u = np.zeros((len(t), 3))
    v = np.zeros_like(u)
    u[:, 0] = (1 - np.cos(200 * t)) * 0.001
    v[:, 0] = np.sin(200 * t) * 0.2
    f = a.maxwell(u, v)
    assert f[0, 0] == 0
    assert f[:, 0] == pytest.approx(f[:, 1])
    assert abs(f[-1, 0]) > 100
    # Use identical translations at all three points.
    vv = np.tile(v[:, None, :2], (1, 3, 1))
    uu = np.tile(u[:, None, :2], (1, 3, 1))
    assert np.max(abs(a.maxwell(a.split(uu), a.split(vv)))) < 1e-10


def test_components_can_be_substituted_in_both_directions():
    u = np.array([[0.0, 0.0, 0.0], [1.0, 2.0, 3.0]])
    other = -u
    assert np.array_equal(a.swap(u, other, (0,)), [[0.0, 0.0, 0.0], [-1.0, 2.0, 3.0]])
    assert np.array_equal(a.swap(other, u, (1, 2)), a.swap(u, other, (0,)))
    assert np.array_equal(u[1], [1.0, 2.0, 3.0])


def test_replacing_all_vertical_paths_preserves_horizontal_motion(monkeypatch):
    def verify_rig(op, xyz, u, v, dt, device):
        forces = a.maxwell(a.split(u), a.split(v))
        received.append((u.copy(), v.copy()))
        return forces, a.vertical(forces)

    received = []
    monkeypatch.setattr(a, "rig", verify_rig)
    states = {}
    clock = a.DT * np.arange(2 * a.DIV + 1)
    for name, vertical, horizontal in (
        ("local", [0.0, 0.0, 1.0], 0.3),
        ("modal", [-2.0, 1.0, 0.0], 0.29),
    ):
        u = np.zeros((len(clock), 3, 2))
        v = np.zeros_like(u)
        for values, path in [(u, clock**2), (v, 2 * clock)]:
            values[:, :, 1] = path[:, None] * vertical
            values[:, 2, 0] = path * horizontal
        states[name] = (u, v, a.maxwell(a.split(u), a.split(v)))
    result = a.comparison(None, None, states, None)
    assert len(received) == 3
    for k in range(2):
        assert np.array_equal(received[-1][k][:, :, 1], states["modal"][k][:, :, 1])
        assert np.array_equal(received[-1][k][:, :, 0], states["local"][k][:, :, 0])
    f1, f2 = (a.vertical(states[key][2]) for key in ("local", "modal"))
    assert result["max_gap_kN"] == pytest.approx(abs(f1 - f2).max())
    assert (
        result["max_difference_from_modal_kN"]["modal_vertical_and_feet"]
        < result["max_gap_kN"]
    )
    assert result["vertical_substitution_rig_vs_rk4_kN"] < 1e-10


@pytest.mark.parametrize(
    "invalid", [np.full((3, 3, 2), np.nan), np.zeros((2, 3, 1)), np.zeros((0, 3, 2))]
)
def test_reject_incomplete_work_points(invalid):
    with pytest.raises(ValueError, match="Invalid work point"):
        a.split(invalid)


@pytest.mark.skipif(
    not os.getenv("M6_APEX_HOME"), reason="private interface and cut histories"
)
def test_private_rigs_reproduce_kinematic_diagnosis():
    root = Path(os.environ["M6_APEX_HOME"]) / "Joint_Review/Consistency/NodePhases"
    doc = a.read(root / "Apex_compatibility.json")
    for key, source in (
        ("module", Path(a.__file__)),
        ("replay", Path(a.suite_devices.__file__)),
        ("interface", root / "Interface/Verified.json"),
        ("cut", root / "Common_cut.json"),
    ):
        assert doc[key + "_sha256"] == a.sha(source)
    assert set(doc["cases"]) == {"XY", "YX"}
    assert doc["states"] == a.TICKS and doc["step_s"] == a.DT
    for event in doc["cases"].values():
        errors = event["max_difference_from_modal_kN"]
        assert errors["local"] == event["max_gap_kN"]
        assert errors["rig_modal_vertical_and_feet"] < min(
            errors["modal_vertical"], errors["modal_feet"]
        )
        # Regression bounds on these fixed histories only.
        assert event["vertical_substitution_rig_vs_rk4_kN"] < 0.001
        assert max(x["rig_apex_error_kN"] for x in event["checks"].values()) < 0.001
