"""Tests for tools/run_nltha_headless.py (preflight, plan, budget guard, rebuild safety).

[REF NBC105-2025 notation list p. 7: g = 9.81 m/s^2]
[REF components/model/load_case_purpose.py require_nbc_seismic_basis]
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_spec = importlib.util.spec_from_file_location("headless", ROOT / "tools" / "run_nltha_headless.py")
hl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hl)

from components.nbc105.constants import GRAVITY_M_S2, SUPERSEDED_GRAVITY_M_S2  # noqa: E402

CFG = {"gravity_factors": {"Self Weight": 1.0, "Live": 0.3, "Roof Live": 0.0},
       "mass_factors": {"Self Weight": 1.0, "Live": 0.3, "Roof Live": 0.0}}


def make_export_folder(folder, g, *, matching_config_hash=True):
    patterns = {"Self Weight": {"1": [0, 0, -100.0, 0, 0, 0], "2": [0, 0, -250.0, 0, 0, 0]},
                "Live": {"1": [0, 0, -40.0, 0, 0, 0], "2": [0, 0, -10.0, 0, 0, 0]}}
    factors = {"Self Weight": 1.0, "Live": 0.3}
    gravity = {p: {n: [v * factors[p] for v in vec] for n, vec in vals.items()} for p, vals in patterns.items()}
    ledger = {p: sum(-vec[2] * factors[p] for vec in vals.values()) for p, vals in patterns.items()}
    weight = {"1": 100.0 + 0.3 * 40.0, "2": 250.0 + 0.3 * 10.0}
    cfg_bytes = json.dumps(CFG).encode("utf-8")
    data = {"nodes": {"1": [0, 0, 3], "2": [1, 0, 3]}, "unfactored_patterns": patterns, "gravity": gravity,
            "gravity_by_pattern_kN": ledger, "total_downward_load_kN": sum(ledger.values()),
            "nodal_mass": {n: w / g for n, w in weight.items()},
            "config_sha256": hashlib.sha256(cfg_bytes).hexdigest() if matching_config_hash else "0" * 64}
    folder.mkdir(parents=True)
    (folder / hl.DATA_NAME).write_text(json.dumps(data), encoding="utf-8")
    (folder / hl.CONFIG_NAME).write_bytes(cfg_bytes)


def write_record(path, end_s, step_s):
    rows = ["Time Series matched accelerogram: TEST.AT2", " ", f"Time Step: {step_s} s", " ",
            "     Time(sec)\t        Acc(g)\t"]
    n = int(round(end_s / step_s))
    rows += [f"{i * step_s:.5f}\t{0.001:.5f}" for i in range(n + 1)]
    Path(path).write_text("\n".join(rows) + "\n", encoding="utf-8")


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_current_export_passes_both_gates(self):
        make_export_folder(self.tmp / "ok", GRAVITY_M_S2)
        result = hl.preflight_export(self.tmp / "ok")
        self.assertTrue(result["ok"])
        self.assertEqual((result["seismic_basis"], result["config_hash"], result["remedy"]), ("PASS", "PASS", None))

    def test_stale_g_export_is_reported_before_any_solve(self):
        make_export_folder(self.tmp / "stale", SUPERSEDED_GRAVITY_M_S2)
        result = hl.preflight_export(self.tmp / "stale")
        self.assertFalse(result["ok"])
        self.assertIn("Inconsistent assembled nodal mass", result["seismic_basis"])
        self.assertEqual(result["config_hash"], "PASS")
        self.assertIn("rebuild", result["remedy"])

    def test_changed_config_is_reported_independently_of_the_mass_gate(self):
        make_export_folder(self.tmp / "cfg", GRAVITY_M_S2, matching_config_hash=False)
        result = hl.preflight_export(self.tmp / "cfg")
        self.assertFalse(result["ok"])
        self.assertEqual(result["seismic_basis"], "PASS")
        self.assertIn("Model config changed after assembly", result["config_hash"])


class PlanTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        write_record(tmp / "X.txt", 40.94, 0.01)
        write_record(tmp / "Y.txt", 40.94, 0.01)
        self.base = {"x_path": str(tmp / "X.txt"), "y_path": str(tmp / "Y.txt"), "dt_s": 0.005}

    def test_record_end_ignores_header_lines(self):
        self.assertAlmostEqual(hl.record_end_s(self.base["x_path"]), 40.94, places=6)

    def test_full_record_default_orientations_hand_numbers(self):
        # 40.94 s / 0.005 s = 8188 steps per orientation; XY and YX -> 16376.
        # 16376 steps * 12.7 s = 207975.2 s = 57.771 h (hand arithmetic).
        info = hl.plan({**self.base, "duration_s": 0}, seconds_per_step=12.7)
        self.assertTrue(info["full_record"])
        self.assertEqual(info["steps_per_orientation"], 8188)
        self.assertEqual(info["orientations"], ["XY", "YX"])
        self.assertEqual(info["total_steps"], 16376)
        self.assertAlmostEqual(info["estimate_hours"], 207975.2 / 3600.0, places=9)

    def test_short_trial_and_clipping_to_the_record(self):
        trial = hl.plan({**self.base, "duration_s": 0.05, "orientations": ["XY"]}, seconds_per_step=12.7)
        self.assertFalse(trial["full_record"])
        self.assertEqual((trial["steps_per_orientation"], trial["total_steps"]), (10, 10))
        clipped = hl.plan({**self.base, "duration_s": 999.0, "orientations": ["XY"]})
        self.assertAlmostEqual(clipped["run_end_s"], 40.94, places=6)
        self.assertIsNone(clipped["estimate_hours"])

    def test_gravity_time_is_added_per_orientation(self):
        info = hl.plan({**self.base, "duration_s": 0.05, "orientations": ["XY", "YX"]},
                       seconds_per_step=10.0, gravity_seconds=380.0)
        # 20 steps * 10 s + 2 * 380 s = 960 s
        self.assertAlmostEqual(info["estimate_hours"], 960.0 / 3600.0, places=12)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            hl.plan({**self.base, "dt_s": 0.0})
        with self.assertRaises(ValueError):
            hl.plan(self.base, seconds_per_step=-1.0)

    def test_budget_guard_refuses_long_jobs_unless_allowed(self):
        info = hl.plan({**self.base, "duration_s": 0}, seconds_per_step=12.7)
        with self.assertRaises(SystemExit):
            hl.check_budget(info, max_hours=6.0, allow_long=False)
        hl.check_budget(info, max_hours=6.0, allow_long=True)
        hl.check_budget(hl.plan({**self.base, "duration_s": 0.05}), max_hours=6.0, allow_long=False)  # unknown estimate passes


class SafetyTests(unittest.TestCase):
    def test_rebuild_refuses_unsafe_destinations_before_touching_anything(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            make_export_folder(src, SUPERSEDED_GRAVITY_M_S2)
            with self.assertRaisesRegex(ValueError, "separate folder"):
                hl.rebuild(src, src / "inside")
            full = Path(tmp) / "full"
            full.mkdir()
            (full / "a.txt").write_text("x")
            with self.assertRaisesRegex(ValueError, "empty or absent"):
                hl.rebuild(src, full)

    def test_tk_stub_helper_returns_bool_and_is_idempotent(self):
        first = hl.install_tk_stub_if_missing()
        self.assertIsInstance(first, bool)
        # Second call: tkinter is now importable (real or stub), so nothing more is installed.
        self.assertFalse(hl.install_tk_stub_if_missing())


class ManifestTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.model = root / "model"
        self.out = root / "output"
        self.config_path = root / "RunConfig.json"
        make_export_folder(self.model, GRAVITY_M_S2)
        write_record(root / "X.txt", 0.05, 0.01)
        write_record(root / "Y.txt", 0.05, 0.01)
        self.config = dict(model_folder=str(self.model), output_dir=str(self.out),
                           x_path=str(root / "X.txt"), y_path=str(root / "Y.txt"), dt_s=0.005)
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")

    def test_manifest_binds_original_config_and_preflight_model(self):
        from components.nonlinear_time_history import building_exploratory

        data_path = self.model / hl.DATA_NAME
        config_hash = hashlib.sha256(self.config_path.read_bytes()).hexdigest()
        model_hash = hashlib.sha256(data_path.read_bytes()).hexdigest()

        def solver(config):
            self.config_path.write_text("{}", encoding="utf-8")
            data_path.write_text("{}", encoding="utf-8")
            return {"cases": [{"completion_gate": {"status": "TRUNCATED_DIAGNOSTIC"}}]}

        with patch.object(building_exploratory, "run", side_effect=solver) as run:
            manifest = hl.run(self.config_path, seconds_per_step=1)
        self.assertEqual(manifest["config_sha256"], config_hash)
        self.assertEqual(manifest["model_data_sha256"], model_hash)
        self.assertEqual(run.call_args.args[0]["expected_model_sha256"], model_hash)
        self.assertEqual(manifest["completion_status_per_case"], ["TRUNCATED_DIAGNOSTIC"])
        self.assertEqual(json.loads((self.out / hl.MANIFEST_NAME).read_text(encoding="utf-8")), manifest)

    def test_rejected_source_output_receives_no_manifest(self):
        from components.nonlinear_time_history import building_exploratory

        config = {**self.config, "output_dir": str(self.model)}
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        with patch.object(building_exploratory, "run", side_effect=ValueError("Choose a separate output folder")) as run:
            with self.assertRaisesRegex(ValueError, "separate output folder"):
                hl.run(self.config_path, seconds_per_step=1)
        run.assert_not_called()
        self.assertFalse((self.model / hl.MANIFEST_NAME).exists())

    def test_previous_output_is_refused_before_starting_solver(self):
        from components.nonlinear_time_history import building_exploratory

        self.out.mkdir()
        old_manifest = self.out / hl.MANIFEST_NAME
        old_manifest.write_text("prior run evidence", encoding="utf-8")
        with patch.object(building_exploratory, "run") as run:
            with self.assertRaisesRegex(FileExistsError, "fresh output"):
                hl.run(self.config_path, seconds_per_step=1)
        run.assert_not_called()
        self.assertEqual(old_manifest.read_text(encoding="utf-8"), "prior run evidence")

    def test_standalone_template_placeholder_is_refused_before_reservation(self):
        from components.inputs import export_mirror

        config = {**self.config, "output_dir": "EDIT_ME_OUTPUT_FOLDER"}
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        with patch.object(export_mirror, "require_unlinked_export_path") as resolve:
            with self.assertRaisesRegex(ValueError, "Set output_dir.*--output-root"):
                hl.run(self.config_path, seconds_per_step=1)
        resolve.assert_not_called()

    def test_configured_model_hash_is_preserved_as_a_preflight_requirement(self):
        from components.nonlinear_time_history import building_exploratory

        config = {**self.config, "expected_model_sha256": "0" * 64}
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        with patch.object(building_exploratory, "run") as run:
            with self.assertRaisesRegex(SystemExit, "expected_model_sha256"):
                hl.run(self.config_path, seconds_per_step=1)
        run.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_failed_solver_leaves_manifest_in_reserved_output(self):
        from components.nonlinear_time_history import building_exploratory

        with patch.object(building_exploratory, "run", side_effect=RuntimeError("native failure")):
            with self.assertRaisesRegex(SystemExit, "native failure"):
                hl.run(self.config_path, seconds_per_step=1)
        result = json.loads((self.out / hl.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual(result["call_status"], "RAISED")
        self.assertEqual(result["error"], "RuntimeError: native failure")
        self.assertEqual(result["completion_status_per_case"], [])

    def test_managed_cli_publishes_fresh_runs_with_auditable_status(self):
        from components.nonlinear_time_history import building_exploratory
        from tools.audit_output_layout import audit_run_layout

        export = self.out
        export.mkdir()
        config = {key: value for key, value in self.config.items() if key != "output_dir"}
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        args = ["run", str(self.config_path), "--output-root", str(export), "--seconds-per-step", "1"]
        for gate, expected in (("TRUNCATED_DIAGNOSTIC", "EXPLORATORY_TRUNCATED_TRIAL_ONLY"),
                               ("FULL_DURATION_NUMERIC_SCREEN", "COMPLETED_SOLVER_ONLY")):
            cases = [{"orientation": direction, "completion_gate": {"status": gate}}
                     for direction in ("XY", "YX")]
            printed = io.StringIO()
            with (patch.object(building_exploratory, "run", return_value={"cases": cases}) as solver,
                  contextlib.redirect_stdout(printed)):
                self.assertEqual(hl.main(args), 0)
            manifest = json.loads(printed.getvalue())
            directory = Path(manifest["managed_run"])
            output = directory / "02_RESULTS"
            self.assertEqual(directory.parent, export / "09_SOFTWARE_DIAGNOSTICS/RUNS/ULS/HEADLESS_NLTHA")
            self.assertEqual(solver.call_args.args[0]["output_dir"], str(output))
            self.assertEqual(json.loads((output / hl.MANIFEST_NAME).read_text(encoding="utf-8")), manifest)
            self.assertTrue(audit_run_layout(directory)["ok"])
            case = json.loads((directory / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_text(encoding="utf-8"))
            self.assertEqual(case["solver_status"], expected)
            self.assertEqual(case["structural_acceptance"], "NOT_VERIFIED")
            self.assertEqual(case["model_sha256"], manifest["model_data_sha256"])
        self.assertEqual(len(list(directory.parent.iterdir())), 2)

    def test_managed_failure_keeps_evidence_and_retry_uses_new_run(self):
        from components.nonlinear_time_history import building_exploratory

        self.out.mkdir()
        with patch.object(building_exploratory, "run", side_effect=RuntimeError("native failure")):
            with self.assertRaisesRegex(SystemExit, "native failure"):
                hl.run(self.config_path, seconds_per_step=1, output_root=self.out)
        parent = self.out / "09_SOFTWARE_DIAGNOSTICS/RUNS/ULS/HEADLESS_NLTHA"
        failed, = parent.iterdir()
        case_path = failed / "00_INPUT_SOURCE/CASE_MANIFEST.json"
        old = case_path.read_bytes()
        self.assertEqual(json.loads(old)["solver_status"], "FAILED")
        self.assertEqual(json.loads((failed / "02_RESULTS" / hl.MANIFEST_NAME).read_bytes())["call_status"], "RAISED")
        with patch.object(building_exploratory, "run", return_value={"cases": []}):
            retry = hl.run(self.config_path, seconds_per_step=1, output_root=self.out)
        retry_case = Path(retry["managed_run"]) / "00_INPUT_SOURCE/CASE_MANIFEST.json"
        self.assertEqual(json.loads(retry_case.read_bytes())["solver_status"], "INCOMPLETE")
        self.assertEqual(case_path.read_bytes(), old)

    def test_managed_receipt_write_failure_leaves_an_incomplete_case(self):
        from components.inputs import output_contract
        from components.nonlinear_time_history import building_exploratory

        self.out.mkdir()
        original_write = output_contract.atomic_json

        def fail_receipt(path, data, **options):
            if path.name == hl.MANIFEST_NAME:
                raise OSError("receipt write failed")
            return original_write(path, data, **options)

        with (patch.object(building_exploratory, "run", return_value={"cases": []}),
              patch.object(output_contract, "atomic_json", side_effect=fail_receipt)):
            with self.assertRaisesRegex(OSError, "receipt write failed"):
                hl.run(self.config_path, seconds_per_step=1, output_root=self.out)
        case_path, = self.out.glob("09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/00_INPUT_SOURCE/CASE_MANIFEST.json")
        case = json.loads(case_path.read_bytes())
        self.assertEqual(case["solver_status"], "INCOMPLETE")
        self.assertIn("receipt write failed", case["message"])

    def test_batch_isolates_native_exit_and_finishes_all_jobs(self):
        self.out.mkdir()
        # The batch starts real Python processes using the production CLI and
        # managed output. The fake solver exercises a fatal process exit.
        worker = self.config_path.with_name("fake_worker.py")
        worker.write_text(f"""
import os
import sys
import time
from pathlib import Path
sys.path.insert(0, {str(ROOT)!r})
from components.nonlinear_time_history import building_exploratory
from tools import run_nltha_headless

def solve(config):
    print(f"worker pid={{os.getpid()}}", flush=True)
    ready = Path(config["parallel_worker_ready"])
    if config.get("crash"):
        deadline = time.monotonic() + 10
        while not ready.exists():
            if time.monotonic() >= deadline:
                raise RuntimeError("Second worker did not start in parallel")
            time.sleep(0.02)
        os._exit(17)
    if config.get("signal_ready"):
        ready.touch()
    return {{"cases": [{{"orientation": direction,
                       "completion_gate": {{"status": "TRUNCATED_DIAGNOSTIC"}}}}
                       for direction in config["orientations"]]}}

building_exploratory.run = solve
raise SystemExit(run_nltha_headless.main())
""", encoding="utf-8")
        configs = []
        ready = str(worker.with_suffix(".ready"))
        options_per_job = ({"crash": True}, {"signal_ready": True}, {}, {"expected_model_sha256": "0" * 64})
        for index, options in enumerate(options_per_job):
            config = self.config_path.with_name(f"case_{index}.json")
            config.write_text(json.dumps({**self.config, "orientations": ["XY"],
                                          "parallel_worker_ready": ready, **options}), encoding="utf-8")
            configs.append(config)
        printed = io.StringIO()
        args = ["batch", *map(str, configs), "--output-root", str(self.out), "--workers", "2",
                "--seconds-per-step", "1"]
        with patch.object(hl, "__file__", str(worker)), contextlib.redirect_stdout(printed):
            self.assertEqual(hl.main(args), 1)
        result = json.loads(printed.getvalue())
        self.assertEqual(json.loads(Path(result["batch_receipt"]).read_bytes()), result)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(result["workers"], 2)
        jobs = result["jobs"]
        self.assertEqual([job["config_path"] for job in jobs], list(map(str, configs)))
        self.assertEqual([job["exit_code"] for job in jobs], [17, 0, 0, 1])
        self.assertEqual([job["solver_status"] for job in jobs], [
            "FAILED", "EXPLORATORY_TRUNCATED_TRIAL_ONLY", "EXPLORATORY_TRUNCATED_TRIAL_ONLY", None,
        ])
        self.assertEqual(len({job["managed_run"] for job in jobs[:3]}), 3)
        self.assertEqual(len({job["pid"] for job in jobs[:3]}), 3)
        for job in jobs[:3]:
            run = Path(job["managed_run"])
            manifest = json.loads((run / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_bytes())
            self.assertEqual(manifest["solver_status"], job["solver_status"])
            self.assertEqual(manifest["structural_acceptance"], "NOT_VERIFIED")
            self.assertIn(f"worker pid={job['pid']}", Path(job["log_path"]).read_text(encoding="utf-8"))
        self.assertIsNone(jobs[0]["run_receipt"])
        self.assertTrue(Path(jobs[1]["run_receipt"]).is_file())
        self.assertIsNone(jobs[-1]["managed_run"])
        rejected_log = Path(jobs[-1]["log_path"]).read_text(encoding="utf-8")
        self.assertIn("does not match expected_model_sha256", rejected_log)


if __name__ == "__main__":
    unittest.main()
