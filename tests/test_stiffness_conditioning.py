"""Analytical controls for the stiffness conditioning check.

[REF docs/source/components/validation/stiffness_conditioning.py.md]
"""
import math
import unittest

import numpy as np

from components.validation import stiffness_conditioning as sc
from tools.kobe_recovery import joint_condition as jc

try:
    import scipy  # noqa: F401
    HAVE_SCIPY = True
except ImportError:
    HAVE_SCIPY = False


def chain(n, soft=None, k=1.0e5, weak=1.0):
    """Fixed-free spring chain (kN/m); spring `soft` has stiffness `weak`."""
    springs = [weak if i == soft else k for i in range(n)]
    a = np.zeros((n, n))
    for i, s in enumerate(springs):
        a[i, i] += s
        if i + 1 < n:
            a[i, i] += springs[i + 1]
            a[i, i + 1] = a[i + 1, i] = -springs[i + 1]
    return a


def owners(n):
    return [(100 + i, "UX") for i in range(n)]


class DenseParityWithJointCondition(unittest.TestCase):
    """The consolidated module reproduces the existing M6 probe exactly."""

    def test_same_numbers_as_joint_condition(self):
        rng = np.random.default_rng(3)
        a = chain(12) + np.diag(rng.uniform(0, 10, 12))
        a[2, 5] += 7.0  # nonsymmetric entry, as in a nonlinear tangent
        own = owners(12)
        ours = sc.condition_dense(a, own)
        theirs = jc.condition(a, own)
        for key in ("raw", "scaled", "scaled_min", "scaled_max"):
            self.assertAlmostEqual(ours[key], theirs[key], delta=1e-9 * abs(theirs[key]))
        self.assertEqual([(d["node"], d["dof"]) for d in ours["weakest_direction"]],
                         theirs["weakest_direction"])

    def test_two_by_two_closed_form(self):
        a = np.array([[4.0, 2.0], [0.0, 1.0]])
        r = sc.condition_dense(a, [(1, "UX"), (2, "RZ")])
        self.assertAlmostEqual(r["raw"], np.linalg.cond(a))
        self.assertAlmostEqual(r["scaled"], np.linalg.cond(np.array([[1.0, 1.0], [0.0, 1.0]])))


class Localisation(unittest.TestCase):
    def test_weak_spring_is_found_and_scaling_removes_unit_contrast(self):
        a = chain(20, soft=10, weak=1.0e-3)
        r = sc.analyse(a, owners(20))
        self.assertEqual(r["status"], "COMPUTED")
        # Inverse of a near-mechanism: nodes beyond the weak spring move together.
        weak_nodes = {d["node"] for d in r["condition"]["weakest_direction"]}
        self.assertTrue(weak_nodes <= {100 + i for i in range(10, 20)})

    def test_unit_change_moves_raw_but_not_scaled_kappa(self):
        # Metres to millimetres on half the DOFs: a pure change of units.
        a = chain(20)
        base = sc.condition_dense(a, owners(20))
        t = np.diag([1e-3] * 10 + [1.0] * 10)
        moved = sc.condition_dense(t @ a @ t, owners(20))
        self.assertAlmostEqual(moved["scaled"], base["scaled"], delta=1e-6 * base["scaled"])
        self.assertGreater(moved["raw"], 100 * base["raw"])

    def test_digits_at_risk(self):
        self.assertEqual(sc.digits_at_risk(1.0), 0.0)
        self.assertAlmostEqual(sc.digits_at_risk(1.0e8), 8.0)
        self.assertEqual(sc.digits_at_risk(math.inf), math.inf)


class DiagonalChecks(unittest.TestCase):
    def test_zero_negative_and_nonfinite_diagonals_stop_before_scaling(self):
        a = chain(4)
        a[1, 1] = 0.0
        a[2, 2] = -5.0
        a[3, 3] = np.nan
        own = [(1, "UX"), (2, "RX"), (3, "UZ"), (4, "RY")]
        r = sc.analyse(a, own)
        self.assertEqual(r["status"], "SINGULAR_OR_UNSTABLE_DIAGONAL")
        problems = {(d["node"], d["problem"]) for d in r["diagonal"]["nonpositive_or_nonfinite"]}
        self.assertEqual(problems, {(2, "ZERO"), (3, "NEGATIVE"), (4, "NONFINITE")})
        self.assertIsNone(r["condition"])

    def test_contrast_is_reported_per_dof_type_only(self):
        a = np.diag([10.0, 1.0e6, 3.0, 300.0])
        own = [(1, "UX"), (2, "UX"), (1, "RZ"), (2, "RZ")]
        c = {row["dof"]: row for row in sc.diagonal_review(a, own)["contrast_by_dof"]}
        self.assertAlmostEqual(c["UX"]["ratio"], 1.0e5)
        self.assertEqual((c["UX"]["min_node"], c["UX"]["max_node"]), (1, 2))
        self.assertAlmostEqual(c["RZ"]["ratio"], 100.0)

    def test_asymmetry_and_singular_matrix(self):
        self.assertEqual(sc.asymmetry(chain(5)), 0.0)
        a = np.array([[2.0, 1.0], [1.0, 0.5]])  # positive diagonal, rank 1
        r = sc.analyse(a, owners(2))
        self.assertEqual(r["status"], "SINGULAR")
        self.assertEqual(r["condition"]["digits_at_risk_scaled"], math.inf)


class DomainMapping(unittest.TestCase):
    """Equation ownership and dense printA order, with a stand-in for openseespy."""

    class FakeOps:
        def __init__(self, k):
            self.k = k
            self.disp = {1: [0.0] * 6, 2: [0.1] * 6}
            self.calls = []

        def getNDM(self):
            return [3]

        def getNodeTags(self):
            return [1, 2]

        def getConstrainedNodes(self):
            return []

        def nodeDOFs(self, node):
            return {1: [-1, -1, -1, -1, -1, -1], 2: [0, -1, 1, -1, -1, 2]}[node]

        def systemSize(self):
            return 3

        def nodeDisp(self, node):
            return self.disp[node]

        def printA(self, *args):
            if "-sparse" in args:
                raise RuntimeError("printA - unknown flag: -sparse")
            return list(self.k.flatten(order="F"))

        def system(self, name, *args):
            self.calls.append(("system", (name, *args)))
            if name == "PythonSparse":
                raise RuntimeError("No callback system")

        def __getattr__(self, name):
            return lambda *a: self.calls.append((name, a))

    def test_owners_and_column_major_dense_fallback(self):
        k = np.array([[5.0, 1.0, 0.0], [0.0, 7.0, 2.0], [0.0, 0.0, 9.0]])
        ops = self.FakeOps(k)
        got, own, info = sc.tangent_from_domain(ops)
        np.testing.assert_array_equal(got, k)  # not transposed
        self.assertEqual(own, [(2, "UX"), (2, "UZ"), (2, "RZ")])
        self.assertIn("FullGeneral", info["route"])
        self.assertIn(("system", ("FullGeneral",)), ops.calls)
        self.assertEqual(ops.calls.count(("analyze", (1, 0.0))), 2)

    def test_dense_allocation_is_blocked_above_limit(self):
        ops = self.FakeOps(np.eye(3))
        with self.assertRaisesRegex(RuntimeError, "exceed the dense limit"):
            sc.tangent_from_domain(ops, dense_limit=2)
        self.assertNotIn(("system", ("FullGeneral",)), ops.calls)

    def test_diaphragm_slave_owns_only_its_three_independent_equations(self):
        class FloorOps(self.FakeOps):
            def getNodeTags(self):
                return [1, 2, 3]

            def getConstrainedNodes(self):
                return [3]

            def getRetainedNodes(self, _node):
                return [2]

            def getConstrainedDOFs(self, _node):
                return [1, 2, 6]

            def getRetainedDOFs(self, _parent, _node):
                return [1, 2, 6]

            def nodeDisp(self, _node):
                return [0.0] * 6

            def nodeDOFs(self, node):
                return {
                    1: [-1] * 6,
                    2: [3, 4, -1, -1, -1, 5],
                    3: list(range(6)),
                }[node]

            def systemSize(self):
                return 6

        self.assertEqual(
            sc.equation_owners(FloorOps(np.eye(6))),
            [(3, "UZ"), (3, "RX"), (3, "RY"), (2, "UX"), (2, "UY"), (2, "RZ")],
        )

    @unittest.skipUnless(HAVE_SCIPY, "callback solve uses SciPy")
    def test_callback_exports_the_tangent_without_print_a(self):
        class CallbackOps(self.FakeOps):
            def system(self, name, *args):
                self.solver = args[0]["solver"] if name == "PythonSparse" else None

            def analyze(self, _steps, _dt):
                if self.solver:
                    dense = self.k
                    rhs = np.array([1.0, 2.0, 3.0])
                    x = np.zeros(3)
                    result = self.solver.solve(
                        index_ptr=memoryview(np.arange(0, 10, 3, dtype=np.int32)),
                        indices=memoryview(np.tile(np.arange(3, dtype=np.int32), 3)),
                        values=memoryview(dense.ravel()),
                        rhs=memoryview(rhs),
                        x=memoryview(x),
                        num_eqn=3,
                        nnz=9,
                    )
                    np.testing.assert_allclose(dense @ x, rhs)
                    return result
                return 0

        dense = np.array([[5.0, 1.0, 0.0], [0.0, 7.0, 2.0], [0.0, 0.0, 9.0]])
        got, _, report = sc.tangent_from_domain(CallbackOps(dense), dense_limit=2)
        np.testing.assert_array_equal(got.toarray(), dense)
        self.assertIn("PythonSparse", report["route"])

    def test_coo_duplicates_are_summed(self):
        k = sc.from_coo([0, 0, 1], [0, 0, 1], [2.0, 3.0, 4.0], 2)
        dense = k.toarray() if hasattr(k, "toarray") else k
        np.testing.assert_array_equal(dense, np.diag([5.0, 4.0]))
        with self.assertRaises(ValueError):
            sc.from_coo([0], [2], [1.0], 2)


class LauncherMatrixRoute(unittest.TestCase):
    """Launcher 38 on a saved matrix: every output file is written."""

    def test_saved_matrix_end_to_end(self):
        import importlib
        import tempfile
        from pathlib import Path
        from components.validation.stiffness_conditioning_report import load_matrix, save_matrix
        a = chain(8, soft=4, weak=1.0)
        own = [(10 + i, "UX") for i in range(8)]
        with tempfile.TemporaryDirectory() as tmp:
            path = save_matrix(Path(tmp) / "K.npz", a, own, label="chain")
            k, got, label = load_matrix(path)
            dense = k.toarray() if hasattr(k, "toarray") else k
            np.testing.assert_array_equal(dense, a)
            self.assertEqual((got, label), (own, "chain"))
            out = Path(tmp) / "out"
            launcher = importlib.import_module("38_STIFFNESS_CONDITIONING")
            self.assertEqual(launcher.main(["--matrix", str(path), "--out", str(out)]), 0)
            names = {p.name for p in out.iterdir()}
            self.assertTrue({"Stiffness_Conditioning.json", "Diagonal_Contrast.csv", "Extreme_Directions.csv",
                             "Nonpositive_Diagonals.csv", "Diagonal_Contrast.png"} <= names)
            import json
            data = json.loads((out / "Stiffness_Conditioning.json").read_text(encoding="utf-8"))
            self.assertEqual(data["result"]["status"], "COMPUTED")
            self.assertIn("not engineering acceptance", data["read_first"])

    def test_matrix_needs_out(self):
        import importlib
        launcher = importlib.import_module("38_STIFFNESS_CONDITIONING")
        with self.assertRaises(SystemExit):
            launcher.main(["--matrix", "K.npz"])


@unittest.skipUnless(HAVE_SCIPY, "scipy is needed for the whole-building sparse route")
class SparseRoute(unittest.TestCase):
    def test_sparse_estimate_agrees_with_dense_one_norm(self):
        a = chain(60, soft=30, weak=1.0e-2)
        r = sc.analyse(sc.from_coo(*np.nonzero(a), a[np.nonzero(a)], 60), owners(60), dense_limit=10)
        # Unit load at j elongates the springs below both i and j. This gives
        # the inverse in closed form, independent of either LU implementation.
        springs = np.full(60, 1.0e5)
        springs[30] = 1.0e-2
        flexibility = np.cumsum(1.0 / springs)
        scale = np.sqrt(np.diag(a))
        inverse = np.minimum.outer(flexibility, flexibility) * np.outer(scale, scale)
        reference = np.linalg.norm(sc.scaled(a), 1) * np.linalg.norm(inverse, 1)
        # For this positive inverse the uniform starting vector identifies
        # the maximizing column. Compare both estimates to the analytic value
        # with a condition-aware binary64 forward-error scale.
        rel = reference * np.finfo(float).eps
        self.assertLess(rel, 1e-6)
        self.assertEqual(r["condition"]["method"], "SPARSE_LU_ONENORMEST")
        for value in (np.linalg.cond(sc.scaled(a), 1), r["condition"]["scaled"]):
            self.assertAlmostEqual(value, reference, delta=reference * rel)
        self.assertTrue({d["node"] for d in r["condition"]["weakest_direction"]}
                        <= {100 + i for i in range(30, 60)})


if __name__ == "__main__":
    unittest.main()
