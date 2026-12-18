"""Direct tests for nine components modules that no test named (2026-12-09 review). Software-only: no ETABS, no OpenSees."""
import csv, importlib, importlib.util, json, math, subprocess, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


class LoadAccountingTests(unittest.TestCase):
    def setUp(self):
        from components.model import load_accounting as la
        self.la = la

    def test_perimeter_line_load_preserves_total_force(self):
        self.assertAlmostEqual(self.la.perimeter_equivalent_line_load_kN_m(5.0, 400.0, 80.0) * 80.0, 5.0 * 400.0)

    def test_perimeter_rejects_bad_geometry(self):
        for args in ((5, -1, 10), (5, 10, 0), (float("nan"), 10, 10)):
            with self.assertRaises(ValueError):
                self.la.perimeter_equivalent_line_load_kN_m(*args)

    def test_self_weights(self):
        self.assertAlmostEqual(self.la.line_self_weight_kN_m(0.18, 25.0), 4.5)
        self.assertAlmostEqual(self.la.surface_self_weight_kN_m2(0.15, 25.0), 3.75)
        with self.assertRaises(ValueError):
            self.la.line_self_weight_kN_m(0.0, 25.0)
        with self.assertRaises(ValueError):
            self.la.surface_self_weight_kN_m2(0.2, -1.0)

    def test_gravity_udl_components(self):
        self.assertEqual(self.la.gravity_udl_local_components_kN_m(4.0, "beam"), (0.0, -4.0, 0.0))
        self.assertEqual(self.la.gravity_udl_local_components_kN_m(4.0, "Column"), (0.0, 0.0, -4.0))
        with self.assertRaises(ValueError):
            self.la.gravity_udl_local_components_kN_m(4.0, "brace")
        with self.assertRaises(ValueError):
            self.la.gravity_udl_local_components_kN_m(-1.0, "beam")

    def test_self_weight_policy_fails_closed(self):
        p = self.la.self_weight_policy
        self.assertEqual(p("beam", None)["status"], "BLOCKED")
        self.assertEqual(p("beam", True)["status"], "ETABS_SOURCE_ONLY")
        self.assertEqual(p("beam", False)["status"], "OPENSees_SELF_WEIGHT_ALLOWED")
        self.assertEqual(p("fvd", False)["status"], "REQUIRES_EXPLICIT_DEVICE_DATA")
        with self.assertRaises(ValueError):
            p("chimney", False)

    def test_factored_combinations_hand_check(self):
        r = self.la.factored_component_loads(100.0, 50.0, occupancy="storage", earthquake=30.0)
        self.assertAlmostEqual(r["NBC105_strength_gravity"], 1.2 * 100 + 1.5 * 50)
        self.assertAlmostEqual(r["live_load_factor_lambda"], 0.6)
        self.assertAlmostEqual(r["NBC105_seismic_plus"], 100 + 0.6 * 50 + 30)
        self.assertAlmostEqual(r["NBC105_seismic_minus"], 100 + 0.6 * 50 - 30)
        self.assertAlmostEqual(r["NBC105_seismic_overturning_plus"], 90 + 30)
        r2 = self.la.factored_component_loads(100.0, 50.0)
        self.assertAlmostEqual(r2["live_load_factor_lambda"], 0.3)


class PairSelectionTests(unittest.TestCase):
    def setUp(self):
        stub = types.ModuleType("tkinter"); stub.ttk = types.ModuleType("tkinter.ttk")
        patcher = mock.patch.dict(sys.modules, {"tkinter": stub, "tkinter.ttk": stub.ttk})
        patcher.start(); self.addCleanup(patcher.stop)
        sys.modules.pop("components.inputs.pair_selection", None)
        self.addCleanup(sys.modules.pop, "components.inputs.pair_selection", None)
        self.mod = importlib.import_module("components.inputs.pair_selection")
        self.rows = [{"pair_id": "P1"}, {"pair_id": "P2"}, {"pair_id": " P3 "}]

    def test_none_returns_all(self):
        self.assertEqual(self.mod.filter_pairs(self.rows, {}), self.rows)

    def test_selection_and_whitespace(self):
        got = self.mod.filter_pairs(self.rows, {"selected_pair_ids": ["P3", "P1"]})
        self.assertEqual([r["pair_id"].strip() for r in got], ["P1", "P3"])

    def test_empty_and_unknown_rejected(self):
        with self.assertRaises(ValueError):
            self.mod.filter_pairs(self.rows, {"selected_pair_ids": []})
        with self.assertRaises(ValueError):
            self.mod.filter_pairs(self.rows, {"selected_pair_ids": ["P9"]})


class MaterialBenchmarksTests(unittest.TestCase):
    def _csv(self, d, rows):
        p = Path(d) / "h.csv"
        with p.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["experimental_displacement", "experimental_force", "model_displacement", "model_force"])
            w.writerows(rows)
        return p

    def test_identical_histories_are_within_tolerance(self):
        from components.validation import material_benchmarks as mb
        rows = [(0, 0, 0, 0), (1, 10, 1, 10), (2, 20, 2, 20), (1, 8, 1, 8), (0, 0, 0, 0)]
        with tempfile.TemporaryDirectory() as d:
            r = mb.compare_histories(self._csv(d, rows))
        self.assertEqual(r["literature_reproduction_screen"], "WITHIN_USER_TOLERANCE")
        self.assertAlmostEqual(r["metrics"]["force_NRMSE_over_reference_range"], 0.0)
        self.assertEqual(r["parameter_transfer_status"], "DO_NOT_EXTRAPOLATE_YET")   # similarity fields not provided

    def test_large_force_error_flagged_with_hand_value(self):
        from components.validation import material_benchmarks as mb
        rows = [(0, 0, 0, 0), (1, 10, 1, 15), (2, 20, 2, 30)]
        with tempfile.TemporaryDirectory() as d:
            r = mb.compare_histories(self._csv(d, rows), tolerance=0.15)
        self.assertEqual(r["literature_reproduction_screen"], "OUTSIDE_USER_TOLERANCE")
        self.assertAlmostEqual(r["metrics"]["peak_force_max_relative_error"], 0.5)
        self.assertAlmostEqual(r["metrics"]["force_NRMSE_over_reference_range"], math.sqrt((25 + 100) / 3) / 20)

    def test_bad_inputs_rejected(self):
        from components.validation import material_benchmarks as mb
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                mb.compare_histories(self._csv(d, [(0, 0, 0, 0), (1, 1, 1, 1)]))
            with self.assertRaises(ValueError):
                mb.compare_histories(self._csv(d, [(0, 0, 0, 0), (1, 1, 1, 1), (2, 2, 2, "x")]))
            with self.assertRaises(ValueError):
                mb.compare_histories(self._csv(d, [(0, 0, 0, 0), (1, 1, 1, 1), (2, 2, 2, 2)]), tolerance=1.5)


class LegacySolverStackTests(unittest.TestCase):
    def test_facade_exposes_canonical_names(self):
        from components.shared import legacy_solver_stack as legacy
        canonical = importlib.import_module("OpenSees_Analysis_Stack_V110")
        public = [n for n in dir(canonical) if not n.startswith("__")]
        self.assertTrue(public)
        for name in public:
            self.assertIs(getattr(legacy, name), getattr(canonical, name), name)


class EtabsPeriodsTests(unittest.TestCase):
    def test_source_edb_resolution(self):
        from components.inputs import etabs_periods as ep
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); edb = d / "m.EDB"; edb.write_bytes(b"x")
            self.assertIsNone(ep.source_edb(d))
            (d / "OpenSees_Section_Assignment_Audit.json").write_text(json.dumps({"source_edb": str(edb)}))
            self.assertEqual(ep.source_edb(d), str(edb.resolve()))
            (d / "OpenSees_Section_Assignment_Audit.json").write_text(json.dumps({"source_edb": str(d / "gone.EDB")}))
            self.assertIsNone(ep.source_edb(d))


class AwReconciliationTests(unittest.TestCase):
    def test_refuses_without_source_edb_identity(self):
        from components.equivalent_static import aw_reconciliation as aw
        with mock.patch("components.inputs.project_workbooks._source_edb_path", return_value=None):
            with self.assertRaises(ValueError) as c:
                aw.reconcile("any", "S")
        self.assertIn("no source ETABS EDB", str(c.exception))

    def test_refuses_without_linked_original_excel(self):
        from components.equivalent_static import aw_reconciliation as aw
        with mock.patch("components.inputs.project_workbooks._source_edb_path", return_value="m.EDB"), \
             mock.patch.object(aw, "latest_linked_reference", return_value=(None, "none found")):
            with self.assertRaises(ValueError) as c:
                aw.reconcile("any", "S")
        self.assertIn("same-EDB", str(c.exception))

    def test_refuses_unproven_edb_identity(self):
        from components.equivalent_static import aw_reconciliation as aw
        with tempfile.TemporaryDirectory() as d:
            audit = Path(d) / "a.json"; audit.write_text("{}")
            with mock.patch("components.inputs.project_workbooks._source_edb_path", return_value="m.EDB"), \
                 mock.patch.object(aw, "edb_identity", return_value="DIFFERENT_EDB"):
                with self.assertRaises(ValueError) as c:
                    aw.reconcile("any", "S", audit_path=audit)
        self.assertIn("not proven identical", str(c.exception))


class GuiLauncherSmokeTests(unittest.TestCase):
    def test_launchers_import_and_are_callable(self):
        for name in ("components.ui.history_results", "components.ui.nltha_batch_gui"):
            mod = importlib.import_module(name)
            self.assertTrue(callable(mod.launch), name)


class SfiWorkerTests(unittest.TestCase):
    @unittest.skipIf(importlib.util.find_spec("openseespy") is not None, "real SFI run needs native machine")
    def test_failure_is_isolated_and_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-I", str(ROOT / "components/validation/sfi_worker.py"), str(Path(d) / "o")],
                           capture_output=True, text=True, timeout=120)
            result = json.loads((Path(d) / "o" / "worker_result.json").read_text(encoding="utf8"))
        self.assertEqual(result["status"], "FAILED")


if __name__ == "__main__":
    unittest.main()
