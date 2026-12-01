"""TDD contract: opt-in Mumps matrix solver and primary tangent algorithm for NLTHA.

Defaults are unchanged (UmfPack + Newton). The options exist because the measured
cost of a nonlinear step is dominated by tangent formation and factorisation
(about 6 s per Newton iteration on the 11,097-node model); see
docs/NLTHA_OPENSEES_DOCUMENTED_PROCESS.md for the measurements and sources.
"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from OpenSees_Nonlinear_Time_History_NBC105_V116 import (  # noqa: E402
    LINEAR_SYSTEMS,
    _attempt_algorithms,
    _configure_nonlinear_transient,
)
from components.nonlinear_time_history.building_exploratory import (  # noqa: E402
    TRANSIENT_SYSTEMS,
    configure_transient_system,
    run,
)

LEGACY_ORDER = ("Newton", "NewtonLineSearch", "KrylovNewton", "ModifiedNewton")


class FakeOps:
    def __init__(self, reject=()):
        self.calls, self.reject = [], set(reject)

    def system(self, *args):
        if args and args[0] in self.reject:
            raise RuntimeError("system type not available")
        self.calls.append(("system", args))

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, args))


class SolverSelection(unittest.TestCase):
    def test_mumps_is_selectable_and_default_is_unchanged(self):
        self.assertIn("Mumps", TRANSIENT_SYSTEMS)
        self.assertIn("Mumps", LINEAR_SYSTEMS)
        self.assertEqual(TRANSIENT_SYSTEMS[0], "UmfPack")
        self.assertEqual(LINEAR_SYSTEMS[0], "UmfPack")

    def test_configure_transient_system_issues_documented_mumps_command(self):
        ops = FakeOps()
        configure_transient_system(ops, "Mumps")
        self.assertEqual(ops.calls, [("system", ("Mumps",))])

    def test_unavailable_mumps_fails_loudly_without_silent_fallback(self):
        ops = FakeOps(reject={"Mumps"})
        with self.assertRaisesRegex(RuntimeError, "Mumps"):
            configure_transient_system(ops, "Mumps")
        self.assertNotIn(("system", ("UmfPack",)), ops.calls)

    def test_unknown_solver_still_rejected(self):
        with self.assertRaisesRegex(ValueError, "transient_system"):
            configure_transient_system(FakeOps(), "UnknownSolver")
        with self.assertRaisesRegex(ValueError, "linear_solver"):
            _configure_nonlinear_transient(FakeOps(), linear_solver="UnknownSolver")

    def test_legacy_runner_accepts_mumps(self):
        ops = FakeOps()
        _configure_nonlinear_transient(ops, linear_solver="Mumps")
        self.assertIn(("system", ("Mumps",)), ops.calls)

    def test_mumps_matches_umfpack_on_native_transient(self):
        try:
            import openseespy.opensees as o
        except ImportError:
            self.skipTest("openseespy not installed")

        def run_case(solver):
            o.wipe()
            o.model("basic", "-ndm", 2, "-ndf", 3)
            for i, y in enumerate((0.0, 3.0, 6.0), start=1):
                o.node(i, 0.0, y)
                o.mass(i, 0.0 if i == 1 else 50.0, 0.0, 0.0)
            o.fix(1, 1, 1, 1)
            o.geomTransf("Linear", 1)
            for e, (a, b) in enumerate(((1, 2), (2, 3)), start=1):
                o.element("elasticBeamColumn", e, a, b, 0.05, 3.0e7, 4.0e-4, 1)
            o.timeSeries("Path", 1, "-dt", 0.01, "-values", *[math.sin(0.2 * k) for k in range(40)])
            o.pattern("UniformExcitation", 1, 1, "-accel", 1)
            o.wipeAnalysis()
            o.constraints("Transformation")
            o.numberer("RCM")
            try:
                o.system(solver)
            except Exception as exc:  # pragma: no cover - platform dependent
                self.skipTest(f"{solver} unavailable: {exc}")
            o.test("NormDispIncr", 1e-10, 20)
            o.algorithm("Newton")
            o.integrator("Newmark", 0.5, 0.25)
            o.analysis("Transient")
            self.assertEqual(o.analyze(39, 0.01), 0)
            return o.nodeDisp(3, 1)

        self.assertAlmostEqual(run_case("UmfPack"), run_case("Mumps"), places=12)


class AlgorithmOrder(unittest.TestCase):
    def test_defaults_reproduce_the_legacy_ladder(self):
        self.assertEqual(_attempt_algorithms({}, 0, 5), LEGACY_ORDER)
        eff = {"efficient_recovery": True, "early_algorithm_fallback": True}
        self.assertEqual(_attempt_algorithms(eff, 0, 5), LEGACY_ORDER[:3])
        self.assertEqual(_attempt_algorithms(eff, 1, 5), ("Newton",))
        self.assertEqual(_attempt_algorithms({"efficient_recovery": True}, 0, 5), ("Newton",))
        self.assertEqual(_attempt_algorithms(eff, 5, 5), LEGACY_ORDER)

    def test_primary_algorithm_leads_every_level_without_dropping_alternatives(self):
        eff = {"efficient_recovery": True, "early_algorithm_fallback": True,
               "primary_algorithm": "KrylovNewton"}
        first = _attempt_algorithms(eff, 0, 5)
        self.assertEqual(first[0], "KrylovNewton")
        self.assertEqual(set(first), {"KrylovNewton", "Newton", "NewtonLineSearch"})
        self.assertEqual(len(first), len(set(first)))
        self.assertEqual(_attempt_algorithms(eff, 2, 5), ("KrylovNewton",))
        last = _attempt_algorithms(eff, 5, 5)
        self.assertEqual(last[0], "KrylovNewton")
        self.assertEqual(set(last), set(LEGACY_ORDER))

    def test_invalid_primary_algorithm_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "primary_algorithm"):
            _attempt_algorithms({"primary_algorithm": "Bogus"}, 0, 5)

    def test_run_validates_primary_algorithm_before_any_analysis(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "primary_algorithm"):
                run({"output_dir": folder, "nonlinear_walls": True,
                     "primary_algorithm": "Bogus"})
            report = json.loads((Path(folder) / "INCOMPLETE.json").read_text(encoding="utf-8"))
            self.assertEqual(report["stage"], "configuration_validation")


if __name__ == "__main__":
    unittest.main()
