import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("load_connection_audit", ROOT / "16_AUDIT_LOAD_CONNECTIONS.py")
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


class ConnectivityAuditChecks(unittest.TestCase):
    def test_reports_brace_and_wall_sharing_and_missing_nodes(self):
        data = {
            "nodes": {"1": [0, 0, 0], "2": [1, 0, 0], "3": [0, 1, 0], "4": [0, 0, 1]},
            "frames": [
                {"object": "brace", "category": "BRACE", "nodes": [1, 2]},
                {"object": "column", "category": "COLUMN", "nodes": [1, 4]},
            ],
            "shells": [
                {"object": "floor", "category": "FLOOR", "nodes": [1, 2, 3, 99]},
                {"object": "wall-a", "category": "SHEAR WALL", "nodes": [1, 3, 4, 99]},
                {"object": "wall-b", "category": "SHEAR WALL", "nodes": [1, 2, 4]},
                {"object": "wall-c", "category": "SHEAR WALL", "nodes": [2, 3, 4]},
            ],
            "supports": {"1": [1, 1, 1, 1, 1, 1]},
        }
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as temp:
            folder = Path(temp)
            (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(data), encoding="utf-8")
            result = AUDIT.audit(folder)

        floor = result["slabs"][0]
        self.assertEqual(floor["shared_brace_nodes"], 2)
        self.assertEqual(result["walls"][0]["shared_other_wall_object_nodes"], 3)
        self.assertTrue(result["wall_object_connectivity"])
        self.assertEqual(result["summary"]["missing_node_reference_count"], 2)
        self.assertIn("does not prove a disconnected", result["scope"])

    def test_no_direct_wall_sharing_is_reported_as_review_not_failure(self):
        data = {
            "nodes": {
                "1": [0, 0, 0], "2": [1, 0, 0], "3": [0, 1, 0], "4": [1, 1, 0],
                "5": [2, 0, 0], "6": [3, 0, 0], "7": [2, 1, 0], "8": [3, 1, 0],
            },
            "frames": [],
            "shells": [
                {"object": "wall-a", "category": "SHEAR WALL", "nodes": [1, 2, 3, 4]},
                {"object": "wall-b", "category": "SHEAR WALL", "nodes": [5, 6, 7, 8]},
            ],
            "supports": {},
        }
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as temp:
            folder = Path(temp)
            (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(data), encoding="utf-8")
            result = AUDIT.audit(folder)
        self.assertTrue(all(not row["shared_other_wall_object_nodes"] for row in result["walls"]))
        self.assertTrue(all(row["status"].startswith("no direct shared") for row in result["wall_object_connectivity"]))
        self.assertEqual(result["summary"]["missing_node_reference_count"], 0)

    def test_mixed_tags_and_missing_shared_tags(self):
        data = {
            "nodes": {"1": [], "2": [], "3": []},
            "supports": {"1": [], "99": []},
            "frames": [{"object": "b", "category": "BEAM", "nodes": ["1", 99]}],
            "shells": [
                {"object": "floor", "category": "FLOOR", "nodes": [1, 99]},
                {"object": "a", "category": "SHEAR WALL", "nodes": ["1", 2, 99]},
                {"object": "a", "category": "SHEAR WALL", "nodes": [2]},
                {"object": "b", "category": "SHEAR WALL", "nodes": [3, 99]},
            ],
        }
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as temp:
            folder = Path(temp)
            (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(
                json.dumps(data), encoding="utf-8")
            result = AUDIT.audit(folder)
        self.assertEqual(result["slabs"][0]["shared_beam_nodes"], 1)
        self.assertEqual(result["slabs"][0]["shared_wall_nodes"], 1)
        self.assertEqual(result["walls"][0]["supported_nodes"], 1)
        self.assertEqual(result["walls"][0]["shared_other_wall_object_nodes"], 0)
        self.assertEqual(result["summary"]["missing_node_reference_count"], 4)


    def test_reject_fractional_and_boolean_tags(self):
        for value in (1.5, True):
            with self.subTest(value=value), tempfile.TemporaryDirectory(dir=ROOT / "tests") as temp:
                folder = Path(temp)
                data = {"nodes": {"1": []}, "supports": {},
                        "frames": [{"object": "b", "category": "BEAM", "nodes": [value]}],
                        "shells": []}
                (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(
                    json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    AUDIT.audit(folder)

    def test_reject_distinct_catalog_keys_with_the_same_integer_tag(self):
        for catalog in ("nodes", "supports"):
            with self.subTest(catalog=catalog), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                data = {"nodes": {"1": [0, 0, 0]}, "supports": {},
                        "frames": [], "shells": []}
                data[catalog] = {"1": [0, 0, 0], "01": [1, 0, 0]}
                (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(
                    json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"Duplicate {catalog} node tag 1"):
                    AUDIT.audit(folder)

    def test_reject_exact_duplicate_keys_before_json_discards_them(self):
        for catalog in ("nodes", "supports"):
            with self.subTest(catalog=catalog), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                data = {"nodes": {}, "supports": {}, "frames": [], "shells": []}
                source = json.dumps(data).replace(
                    f'"{catalog}": {{}}', f'"{catalog}": {{"1": [], "1": [1]}}')
                (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(
                    source, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Duplicate JSON object key '1'"):
                    AUDIT.audit(folder)


class ConnectivityAuditPublicationChecks(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.model = self.root / '02_MODEL' / 'variant'
        self.model.mkdir(parents=True)
        self.source = self.model / 'OpenSees_Complete_Model_Data_V118.json'
        self.raw = b'\xef\xbb\xbf{"nodes":{"1":[]},"supports":{"1":[]},"frames":[],"shells":[]}\r\n'
        self.source.write_bytes(self.raw)
        self.stage = self.root / '09_SOFTWARE_DIAGNOSTICS'

    def invoke(self, *options, historical=False):
        prefix = (['tools/run_workflow.py', '20_AUDIT_LOAD_CONNECTIONS.py'] if historical
                  else ['16_AUDIT_LOAD_CONNECTIONS.py'])
        return subprocess.run([sys.executable, *prefix, str(self.model), *options],
                              cwd=ROOT, capture_output=True, text=True)

    def test_optional_save_keeps_stdout_and_uses_fresh_source_bound_runs(self):
        legacy = self.invoke()
        self.assertEqual(legacy.returncode, 0, legacy.stderr)
        self.assertFalse(self.stage.exists())
        report = json.loads(legacy.stdout)
        for historical in (False, True):
            with self.subTest(historical=historical):
                result = self.invoke('--save', historical=historical)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), report)
                self.assertIn('Load_Connection_Audit.json', result.stderr)
        run_root = self.stage / 'RUNS' / 'SOURCE_ONLY' / 'LOAD_CONNECTION_AUDIT'
        runs = list(run_root.iterdir())
        self.assertEqual(len(runs), 2)
        for run in runs:
            saved = run / '02_RESULTS' / 'Load_Connection_Audit.json'
            self.assertEqual(json.loads(saved.read_bytes()), report)
            manifest = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
            self.assertEqual(manifest['model_sha256'], hashlib.sha256(self.raw).hexdigest())
            self.assertEqual(manifest['solver_status'], 'PREFLIGHT_ONLY_NO_SOLVER_RUN')
            self.assertEqual(manifest['structural_acceptance'], 'NOT_VERIFIED')
            self.assertIsNone(manifest['source_edb_sha256'])
        self.assertFalse((self.model / self.stage.name).exists())
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_relative_input_keeps_the_same_stdout_folder_label(self):
        command = [sys.executable, str(ROOT / '16_AUDIT_LOAD_CONNECTIONS.py'), '.']
        printed = subprocess.run(command, cwd=self.model, capture_output=True, text=True, check=True)
        saved = subprocess.run([*command, '--save'], cwd=self.model, capture_output=True,
                               text=True, check=True)
        self.assertEqual(json.loads(printed.stdout)['folder'], '.')
        self.assertEqual(json.loads(saved.stdout), json.loads(printed.stdout))

    def test_malformed_source_is_not_published(self):
        self.source.write_text('{"nodes":{"1":[],"1":[]}}', encoding='utf-8')
        result = self.invoke('--save')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Duplicate JSON object key', result.stderr)
        self.assertFalse(self.stage.exists())


    def test_report_io_failure_leaves_failed_run_without_report(self):
        from unittest.mock import patch
        from components.inputs.output_contract import atomic_json

        def write(path, payload, **kwargs):
            if Path(path).name == 'Load_Connection_Audit.json':
                raise OSError('simulated report write failure')
            return atomic_json(path, payload, **kwargs)

        with patch('components.inputs.output_contract.atomic_json', side_effect=write):
            with self.assertRaisesRegex(OSError, 'simulated report write failure'):
                AUDIT.save_audit(self.model)
        manifest_path, = self.stage.rglob('CASE_MANIFEST.json')
        manifest = json.loads(manifest_path.read_bytes())
        self.assertEqual(manifest['solver_status'], 'FAILED')
        self.assertEqual(manifest['structural_acceptance'], 'NOT_VERIFIED')
        self.assertFalse(list(self.stage.rglob('Load_Connection_Audit.json')))
        self.assertEqual(self.source.read_bytes(), self.raw)


if __name__ == "__main__":
    unittest.main()
