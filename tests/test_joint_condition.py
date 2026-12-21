"""Small analytical controls for the storey 13 cut. [REF joint_condition.py.md]"""

import json
import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import joint_condition as jc


def test_mixed_units_and_non_symmetric_jacobian():
    matrix = np.array([[4.0, 2.0], [0.0, 1.0]])
    r = jc.condition(matrix, [(12, 3), (8, 5)])
    assert r["raw"] == pytest.approx(np.linalg.cond(matrix))
    assert r["scaled"] == pytest.approx(np.linalg.cond([[1, 1], [0, 1]]))
    assert r["scaled"] != pytest.approx(3)
    change = np.diag([0.003, 1.0])
    converted = jc.condition(change @ matrix @ change, [(12, 3), (8, 5)])
    assert converted["scaled"] == pytest.approx(r["scaled"])
    assert converted["raw"] > 1000 * r["raw"]


def test_lumped_mass_condensation_and_uz_kinetic_content():
    # The free massless rotation reduces 6 to 6 - 2^2/2 = 4.
    k = np.array([[6.0, 2.0, 0.0], [2.0, 2.0, 0.0], [0.0, 0.0, 36.0]])
    response = jc.modes(k, np.array([1.0, 0.0, 4.0]), {"462": 2})
    assert response["massive"] == 2
    assert response["fastest_ms"] == pytest.approx(2000 * np.pi / 3)
    assert response["slowest_ms"] == pytest.approx(1000 * np.pi)
    assert response["centres"]["462"]["share"] == pytest.approx(1.0)
    assert response["residual"] < 1.0e-12


def test_newmark_displacement_update_and_invalid_diagonal():
    k = np.diag([3.0, 7.0])
    a = jc.effective(k, np.array([1.5, 0.0]), np.diag([3.0, 5.0]), 0.5, 0.5, 0.25)
    np.testing.assert_allclose(a, np.diag([39.0, 27.0]))
    for bad in (np.nan, np.inf, 0.0):
        with pytest.raises(ValueError):
            jc.condition(np.diag([bad, 1.0]), [(1, 3), (1, 4)])


def test_adjoint_bounds_exact_force_change_on_one_linear_branch():
    # The force row is 2 [-1, 1] times A^-1. Use nonsymmetric A to check transpose.
    a = np.array([[4.0, -2.0], [0.0, 1.0]])
    bound = jc.force_gain(a, {"462": (0, 1), "710": (1, 0)}, {"462": 2, "710": 0})
    assert bound["462"] == pytest.approx(np.hypot(0.5, 1.0))
    assert bound["710"] == 0


def test_sparse_native_order_detects_transposed_dense_output():
    class Solver:
        def printA(self, *args):
            assert args == ("-ret", "-sparse", 0)
            return {
                "rowIndices": [0, 0, 1],
                "colIndices": [0, 1, 1],
                "values": [4.0, -2.0, 1.0],
            }

    a = jc.sparse_tangent(Solver(), 2)
    np.testing.assert_array_equal(a, np.array([[4.0, -2.0], [0.0, 1.0]]))


@pytest.mark.skipif(not os.getenv("M6_NODAL_ROOT"), reason="Private M6 matrices")
def test_private_matrix_proofs():
    base = Path(os.environ["M6_NODAL_ROOT"]) / "NodePhases/Condition/ColumnMajor"
    result = json.loads((base / "Report.json").read_bytes())
    cases = result["cases"]
    assert set(cases) == set(result["requested"]) and len(cases) == 8
    assert result["driver_sha256"] == jc.digest(Path(jc.__file__))
    assert len({r["M_diagonal_sha256"] for r in cases.values()}) == 1
    for name, r in cases.items():
        assert r == json.loads((base / f"{name}.json").read_bytes())
        assert r["size"] == 840 and r["mass_error"] < 1e-10 and r["max_abs_C"] == 0
        assert jc.i.eq.balanced(r["station"])
        assert r["modes"]["massive"] == 368 and r["modes"]["residual"] < 1e-8
        if not name.endswith("gravity"):
            assert r["station"]["t"] == pytest.approx(jc.EVENT)
            assert r["newmark_error"] < 1e-12
    a, b = (cases["Original_" + key] for key in ("coarse", "mid"))
    assert b["station"]["h462_kN"] - a["station"]["h462_kN"] == pytest.approx(
        643.330766
    )
    assert b["spring_kN_m"]["462"] / a["spring_kN_m"]["462"] == pytest.approx(2498.9181)
    assert b["steps"]["0.078125"]["force_gain"]["462"] < 0.43
