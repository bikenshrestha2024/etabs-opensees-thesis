"""Upper middle arms, frozen gravity only. [REF phase_release.py.md]"""

import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import phase_release as p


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
