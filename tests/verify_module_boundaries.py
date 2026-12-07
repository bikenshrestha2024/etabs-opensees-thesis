"""Only stdlib static checks; no ETABS/solver side effects."""
from __future__ import annotations
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from components.inputs.output_contract import inspect_case_manifest
from tools.audit_module_boundaries import ROOT, audit, domain_for, inspect_python, save_audit

class BoundaryTests(unittest.TestCase):
    def test_domain_routing(self):
        self.assertEqual(domain_for("src/opensees_engine/standalone.py"),
                         "OPENSEES_INDEPENDENT_CORE")
        self.assertEqual(domain_for("components/model/assembly.py"),
                         "MIXED_SOURCE_ASSEMBLY_MIGRATION_REQUIRED")
        self.assertEqual(domain_for("components/gravity/solver_stack.py"),
                         "ETABS_OPENSEES_INTEGRATION")
        self.assertEqual(domain_for("components/linear_time_history/runner_and_gui.py"),
                         "OPENSEES_ANALYSIS")
        self.assertEqual(domain_for("components/nbc105/dispatch.py"),
                         "NBC105_REFERENCE_RULES_NOT_NATIVE_ACCEPTANCE")
    def test_forbidden_import_caught(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"test.py"
            f.write_text("from comtypes import client\n",encoding="utf-8")
            obj=inspect_python(f,"src/opensees_engine/test.py")
            self.assertEqual(obj["forbidden_imports"],["comtypes"])
    def test_normal_opensees_is_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"test.py"
            f.write_text("import openseespy.opensees as ops\ndef run(): pass\n",
                         encoding="utf-8")
            obj=inspect_python(f,"src/opensees_engine/test.py")
            self.assertFalse(obj["forbidden_imports"])
            self.assertEqual(obj["symbols"],["run"])

    def test_import_boundary_distinguishes_exact_packages_and_relative_paths(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / "sample.py"
            source.write_text(
                "import etabs_notes\nfrom src import etabs_adapter\n"
                "from ..etabs_adapter import bridge\nfrom . import etabs\n",
                encoding="utf-8",
            )
            result = inspect_python(source, "src/opensees_engine/sample.py")
            self.assertEqual(result["forbidden_imports"], ["src.etabs_adapter"])

    def test_python_encoding_cookie_is_respected(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / "sample.py"
            source.write_bytes("# coding: latin-1\n# café\ndef result(): pass\n".encode("latin-1"))
            result = inspect_python(source, "04_PYTHON/sample.py")
            self.assertEqual(result["parse_status"], "PARSED")
            self.assertEqual(result["symbols"], ["result"])

    def test_tracked_python_folder_reports_missing_sources(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            sources = root / "04_PYTHON"
            sources.mkdir()
            retained = sources / "retained.py"
            missing = sources / "missing.py"
            for path in (retained, missing):
                path.write_text("VALUE = 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "04_PYTHON"], cwd=root, check=True)
            missing.unlink()
            report = audit(root)

            self.assertEqual(report["active_python_files"], 2)
            self.assertEqual([r["path"] for r in report["parse_failures"]], ["04_PYTHON/missing.py"])
            self.assertEqual(report["duplicate_content_groups_active"], [])
    def test_errors_reported_and_not_executed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);f=root/"bad.py"
            f.write_text("raise Exception('do not execute')\n",encoding="utf-8")
            obj=inspect_python(f,"src/thesis_core/bad.py")
            self.assertEqual(obj["parse_status"],"PARSED")
            bad=root/"syntax.py"
            bad.write_text("def oops(:\n",encoding="utf-8")
            self.assertEqual(inspect_python(bad,"src/thesis_core/syntax.py")["parse_status"],
                             "SYNTAX_OR_ENCODING_ERROR")
    def test_report_writer(self):
        with tempfile.TemporaryDirectory() as d:
            result=save_audit({
                "active_python_files":0,"modules":[],
                "duplicate_content_groups_active":[],
                "forbidden_independent_core_imports":[],
                "parse_failures":[]},d)
            self.assertTrue((result/"MODULE_OWNERS.csv").is_file())

    def test_report_collision_preserves_existing_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            previous = out / "READ_FIRST.md"
            previous.write_bytes(b"previous review")
            with self.assertRaises(FileExistsError):
                save_audit({"active_python_files": 0, "modules": [],
                            "duplicate_content_groups_active": [],
                            "forbidden_independent_core_imports": [], "parse_failures": []}, out)
            self.assertEqual(previous.read_bytes(), b"previous review")
            self.assertFalse((out / "MODULE_BOUNDARY_AUDIT.json").exists())

    def test_cli_publishes_repeatable_project_owned_static_runs(self):
        with tempfile.TemporaryDirectory() as d:
            export = Path(d).resolve() / "export"
            selection = export / "04_MODAL" / "RUNS" / "ULS"
            selection.mkdir(parents=True)
            command = [sys.executable, str(ROOT / "tools/audit_module_boundaries.py"),
                       "--project", str(selection)]
            parent = export / "09_SOFTWARE_DIAGNOSTICS" / "RUNS" / "SOURCE_ONLY" / "PYTHON_MODULE_BOUNDARY_AUDIT"
            for _ in range(2):
                completed = subprocess.run(command, cwd=d, capture_output=True, text=True, timeout=35)
                self.assertEqual(completed.returncode, 0, completed.stderr)

            runs = sorted(parent.iterdir())
            self.assertEqual(len(runs), 2)
            for run in runs:
                manifest = inspect_case_manifest(run, expected_stage="SOFTWARE_DIAGNOSTICS")
                self.assertTrue(manifest["valid"], manifest["issues"])
                self.assertEqual(manifest["solver_status"], "INCOMPLETE")
                self.assertEqual(manifest["engineering_acceptance"], "NOT_VERIFIED")
                report = json.loads((run / "02_RESULTS" / "MODULE_BOUNDARY_AUDIT.json").read_text(encoding="utf-8"))
                self.assertGreater(report["active_python_files"], 0)
                self.assertEqual(report["scope"], "STATIC_ANALYSIS_ONLY_NO_SOLVER_EXECUTION")
                self.assertTrue((run / "02_RESULTS" / "MODULE_OWNERS.csv").read_bytes().startswith(b"\xef\xbb\xbf"))
                self.assertTrue((run / "02_RESULTS" / "READ_FIRST.md").is_file())

if __name__=="__main__":unittest.main()
