"""Check original-equation accuracy and OpenSees callback registration."""

from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
sparse = pytest.importorskip("scipy.sparse")

from components.nonlinear_time_history.equilibrated_sparse import EquilibratedSparse
from components.nonlinear_time_history.runner_and_gui import _configure_nonlinear_transient


def _call(solver, matrix, rhs, result, status):
    matrix = sparse.csr_matrix(matrix)
    return solver.solve(
        index_ptr=memoryview(matrix.indptr), indices=memoryview(matrix.indices),
        values=memoryview(matrix.data), rhs=memoryview(rhs), x=memoryview(result),
        num_eqn=matrix.shape[0], nnz=matrix.nnz, matrix_status=status, storage_scheme="CSR",
    )


def test_balanced_solve_preserves_original_equations_and_reuses_factor(monkeypatch):
    weights = np.array([1e4, 1., 1e-3])
    matrix = weights[:, None] * np.array([[4., 1., 0.], [-2., 5., 1.], [0., 2., 3.]]) * weights
    evidence = []
    solver = EquilibratedSparse(evidence.append)
    refactor = solver._factor
    factorizations = []

    def factor(a):
        factorizations.append(a.shape)
        return refactor(a)

    monkeypatch.setattr(solver, "_factor", factor)
    result = np.ones(3)
    for status, known in (
        ("STRUCTURE_CHANGED", np.array([1., 2., 3.])),
        ("UNCHANGED", np.array([2., 3., 4.])),
    ):
        rhs = matrix @ known
        assert _call(solver, matrix, rhs, result, status) == 0
        assert result == pytest.approx(known, abs=1e-8)
        assert matrix @ result == pytest.approx(rhs)
    assert len(factorizations) == 1
    assert evidence[0]["equilibrated_1norm_estimate"] < evidence[0]["unscaled_1norm_estimate"]
    assert solver.maximum_backward_error < 1e-10

    solver.invalidate()
    assert _call(solver, matrix, rhs, result, "UNCHANGED") == 0
    assert len(factorizations) == 2


def test_singular_system_leaves_solution_and_can_refactor():
    evidence = []
    solver = EquilibratedSparse(evidence.append)
    result = np.full(2, -99.)
    rhs = np.array([1., 2.])
    assert _call(solver, np.array([[0., 0.], [0., 2.]]), rhs, result, "STRUCTURE_CHANGED") < 0
    assert list(result) == [-99., -99.]
    assert evidence[-1]["event"] == "linear_failure"
    assert _call(solver, np.array([[0., 1.], [2., 0.]]), rhs, result, "COEFFICIENTS_CHANGED") == 0
    assert list(result) == [1., 1.]


def test_shared_transient_stack_attaches_opt_in_solver_without_changing_integrator():
    calls = []

    def record(name):
        return lambda *args: calls.append((name, args))

    commands = ("wipeAnalysis", "constraints", "numberer", "system", "test", "algorithm",
                "integrator", "analysis")
    ops = SimpleNamespace(**{name: record(name) for name in commands})
    scaled = EquilibratedSparse()
    with pytest.raises(ValueError, match="PythonSparse"):
        _configure_nonlinear_transient(ops, linear_solver="PythonSparse")
    assert calls == []
    for _ in range(2):
        _configure_nonlinear_transient(
            ops, linear_solver="PythonSparse", python_sparse_solver=scaled,
            algorithm="NewtonLineSearch", tolerance=1e-8, max_iterations=48,
        )
    expected = [
        ("wipeAnalysis", ()), ("constraints", ("Transformation",)), ("numberer", ("RCM",)),
        ("system", ("PythonSparse", {"solver": scaled, "scheme": "CSR", "writable": "none"})),
        ("test", ("NormDispIncr", 1e-8, 48, 0)), ("algorithm", ("NewtonLineSearch",)),
        ("integrator", ("Newmark", .5, .25)), ("analysis", ("Transient",)),
    ]
    assert calls == expected * 2
