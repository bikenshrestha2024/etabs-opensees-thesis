"""Upper middle arms, frozen gravity only. [REF phase_release.py.md]"""

import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tools.kobe_recovery import phase_release as p


def test_upper_arm_release_is_scoped_to_verified_elements():
    ties = {
        str(tag): {"tag": tag, "node_i": 1000 + tag, "node_j": 2000 + tag}
        for tag in range(1, 101)
    }
    calls = []

    def element(*args):
        calls.append(args)

    def coord(tag):
        return (float(tag % 1000), 0.0, 0.75 if tag > 2000 else 0.0)

    ops = SimpleNamespace(element=element, nodeCoord=coord)
    with p.release_upper_arms(ops, ties):
        for tag in range(1, 101):
            ops.element("elasticBeamColumn", tag, tag + 1000, tag + 2000, *range(7))
        ops.element("elasticBeamColumn", 101, 1101, 2101, *range(7))
    assert all(row[-2:] == ("-releasey", 3) for row in calls[:100])
    assert calls[-1] == ("elasticBeamColumn", 101, 1101, 2101, *range(7))
    assert ops.element is element

    with (
        pytest.raises(ValueError, match="arm command"),
        p.release_upper_arms(ops, ties),
    ):
        ops.element("elasticBeamColumn", 1, 2001, 1001, *range(7))
    assert ops.element is element

    with (
        pytest.raises(ValueError, match="Missing midpoint arm"),
        p.release_upper_arms(ops, ties),
    ):
        pass


def test_bending_signs_and_offsets():
    # EI=2, L=2. Rigid rotation about global Y produces unit slope in X.
    k = p.bending(2, 2)
    assert np.allclose(k @ [1, 1, 3, 1], 0)
    assert np.allclose(k @ [1, 0, 0, 0], [3, 3, -3, 3])
    for offset in (-3, 3):
        t = p.projection(offset)
        q = np.array([1, 0, 0, 0, 0])
        assert np.allclose(t.T @ k @ t @ q, [3, 3, -3, 3 * offset, 3])
        assert np.allclose(t @ [0, 0, 1, 2, 0], [0, 0, 1 - 2 * offset, 0])
        assert np.linalg.matrix_rank(t.T @ k @ t) == 2


def test_gravity_action_check_includes_retained_components():
    # Unit x and y translation at i, plus axial translation and torsion.
    disp = np.array([1, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0])
    end = np.array([3, 3, 1, -3, 3, 0.4, -3, -3, -1, -3, 3, -0.4])
    _, errors = p.verify_actions(2, 0.25, 2, 1, 1, disp, end)
    assert np.max(errors) < 1e-12
    for j in range(12):
        wrong = end.copy()
        wrong[j] += 0.1
        with pytest.raises(ValueError, match="arm actions"):
            p.verify_actions(2, 0.25, 2, 1, 1, disp, wrong)


@pytest.mark.skipif(
    not os.getenv("M6_INTERFACE_HOME"), reason="Private gravity capture"
)
def test_common_preload_sensitivity():
    root = Path(os.environ["M6_INTERFACE_HOME"]) / p.PHASES
    result = p.audit(root)
    assert len(result["arms"]) == 100
    assert result["change_pct"]["roof_X_mm_per_kN"] == pytest.approx(
        10.42999, abs=0.001
    )
    assert result["change_pct"]["balanced_4860_mm_per_kN"] == pytest.approx(
        0.03231, abs=0.001
    )
    assert result["removed_at_gravity"]["max_force_kN"] > 140
    for key in ("control", "released"):
        assert result[key]["energy"]["status"] == "positive"
        assert result[key]["scaled"]["condition_1_lower"] > 1e9
