"""PARDISO gives the solution of the default solver and releases its memory. Skipped without oneMKL."""
import numpy as np
import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history import pardiso_system
from components.nonlinear_time_history.building_exploratory import configure_transient_system

pytestmark = pytest.mark.skipif(pardiso_system.library() is None, reason="oneMKL is not installed")


def _frame():
    """A yielding two-bay frame, so the coefficients change in every iteration."""
    ops.wipe()
    ops.model("basic", "-ndm", 2, "-ndf", 3)
    ops.uniaxialMaterial("Steel01", 1, 300e3, 2e8, .01)
    ops.section("Fiber", 1)
    ops.patch("rect", 1, 8, 1, -.2, -.1, .2, .1)
    ops.geomTransf("PDelta", 1)
    ops.beamIntegration("Lobatto", 1, 1, 5)
    tag = lambda i, k: 1 + i + 3 * k
    for k in range(5):
        for i in range(3):
            ops.node(tag(i, k), 6. * i, 3. * k)
            if not k:
                ops.fix(tag(i, k), 1, 1, 1)
    pairs = [(tag(i, k), tag(i, k + 1)) for k in range(4) for i in range(3)]
    pairs += [(tag(i, k), tag(i + 1, k)) for k in range(1, 5) for i in range(2)]
    for number, (a, b) in enumerate(pairs, 1):
        ops.element("forceBeamColumn", number, a, b, 1, 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for k in range(1, 5):
        ops.load(tag(0, k), 1200., -200., 0.)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.test("NormDispIncr", 1e-10, 50)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", .1)


def _push(system):
    _frame()
    configure_transient_system(ops, system)
    ops.analysis("Static", "-noWarnings")
    assert ops.analyze(10) == 0
    return np.array([ops.nodeDisp(n) for n in ops.getNodeTags()])


def test_yielding_frame_matches_umfpack():
    wanted, found = _push("UmfPack"), _push("Pardiso")
    ops.wipe()
    assert np.abs(wanted).max() > .05
    assert np.abs(found - wanted).max() < 1e-10 * np.abs(wanted).max()


def test_factor_is_reused_until_the_coefficients_change():
    solver = pardiso_system.Pardiso(threads=2)
    matrix = np.array([[4., 1, 0], [2, 5, 1], [0, 1, 3]])
    rows, columns = np.array([0, 2, 5, 7], np.int32), np.array([0, 1, 0, 1, 2, 1, 2], np.int32)

    def solve(a, b, status):
        x = np.zeros(3)
        assert solver.solve(index_ptr=rows.data, indices=columns.data, values=a[a != 0].copy().data, rhs=b.data, x=x.data,
                            num_eqn=3, nnz=7, matrix_status=status) == 0
        return x

    first, second = np.array([1., 2, 3]), np.array([3., 1, 2])
    assert solve(matrix, first, "STRUCTURE_CHANGED") == pytest.approx(np.linalg.solve(matrix, first))
    assert solve(matrix, second, "UNCHANGED") == pytest.approx(np.linalg.solve(matrix, second))
    assert solve(3 * matrix, first, "COEFFICIENTS_CHANGED") == pytest.approx(np.linalg.solve(3 * matrix, first))
    assert (solver.factors, solver.solves) == (2, 3)
    solver.close()
    assert solver.n == 0
