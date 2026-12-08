"""Offline source discovery: immutable inventories and honest acceptance boundaries."""
import pathlib
import ast
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

from components.inputs.output_contract import inspect_case_manifest
from tools.repository_semantic_discovery import (
    classify, collect, write_report, _resolve_imports, _io_call_candidates
)


class DiscoveryTests(unittest.TestCase):
    def test_category_roles(self):
        self.assertEqual(classify("components/model/assembly.py"), "ACTIVE_OR_RESEARCH_SOURCE")
        self.assertEqual(classify("01_MAIN_GUI.py"), "ACTIVE_LAUNCHER_OR_COMPATIBILITY")
        self.assertEqual(classify("tests/test_a.py"), "REGRESSION_AND_CI")
        self.assertEqual(classify("Saved_Project_V156/example.py"), "HISTORICAL_PROVENANCE")
        self.assertEqual(classify("REVIEW_MAIN/a.md"), "DOCUMENTATION_AND_LITERATURE")

    def test_repository_inventory_and_read_only_review_states(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)/"checkout"
            root.mkdir()
            def run(*args):
                return subprocess.run(
                    ["git", "-C", str(root), *args],
                    check=True, capture_output=True
                )
            run("init", "-q")
            (root/"components").mkdir()
            (root/"components"/"sample.py").write_text(
                "import pathlib\nclass X:\n    def a(self, path):\n        return pathlib.Path(path)\n"
            )
            (root/"01_MAIN_GUI.py").write_text("from components.sample import X\n")
            (root/"README.md").write_text("Public sample fixture\n")
            run("add", ".")
            run("-c", "user.email=audit@example.invalid",
                "-c", "user.name=Test", "commit", "-qm", "fixture")
            results=collect(root)
            self.assertEqual(results["tracked_files"],3)
            self.assertEqual(results["python_files"],2)
            self.assertEqual(results["symbols_discovered"],2)
            self.assertEqual(len(results["ast_issues"]),0)
            self.assertEqual(
                results["acceptance"]["S2_COMPLETE_SEMANTIC_REVIEW"],
                "NOT_VERIFIED"
            )
            self.assertTrue(all(
                symbol["review_status"] == "DISCOVERED_NOT_SEMANTICALLY_REVIEWED"
                for symbol in results["symbols"]
            ))
            output=write_report(results,root/"AUDIT_RUNS")
            self.assertTrue((output/"TRACKED_INVENTORY.csv").is_file())
            self.assertTrue((output/"SYMBOL_DISCOVERY_NOT_REVIEWED.csv").is_file())
            self.assertTrue((output/"READ_ME_FIRST.md").is_file())

            existing = root / "existing"
            existing.mkdir()
            summary = existing / "DISCOVERY_SUMMARY.json"
            summary.write_bytes(b"previous discovery")
            with self.assertRaises(FileExistsError):
                write_report(results, existing)
            self.assertEqual(summary.read_bytes(), b"previous discovery")
            self.assertEqual(list(existing.iterdir()), [summary])

            interrupted = root / "interrupted"
            with self.assertRaises(TypeError):
                write_report({**results, "symbols": None}, interrupted)
            self.assertEqual(list(interrupted.iterdir()), [])

    def test_cli_publishes_fresh_project_discovery_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = pathlib.Path(directory).resolve()
            repository = workspace / "repo"
            repository.mkdir()
            git = ["git", "-C", str(repository)]
            subprocess.run([*git, "init", "-q"], check=True)
            (repository / "public.py").write_text("def reviewed_candidate(): pass\n", encoding="utf-8")
            subprocess.run([*git, "add", "public.py"], check=True)
            subprocess.run([*git, "-c", "user.email=audit@example.invalid", "-c", "user.name=Test",
                            "commit", "-qm", "fixture"], check=True)
            head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
            (repository / "private.py").write_text("def local_only(): pass\n", encoding="utf-8")
            export = workspace / "export"
            nested = export / "04_MODAL" / "RUNS" / "ULS"
            nested.mkdir(parents=True)
            script = pathlib.Path(__file__).resolve().parents[1] / "tools" / "repository_semantic_discovery.py"
            command = [sys.executable, str(script), "--root", str(repository), "--project"]
            for selected in (export, nested):
                completed = subprocess.run([*command, str(selected)], cwd=workspace,
                                           capture_output=True, text=True, timeout=35)
                self.assertEqual(completed.returncode, 0, completed.stderr)

            parent = export / "09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/REPOSITORY_SEMANTIC_DISCOVERY"
            runs = sorted(parent.iterdir())
            self.assertEqual(len(runs), 2)
            for run in runs:
                manifest = inspect_case_manifest(run, expected_stage="SOFTWARE_DIAGNOSTICS")
                self.assertTrue(manifest["valid"], manifest["issues"])
                self.assertEqual(manifest["solver_status"], "INCOMPLETE")
                self.assertEqual(manifest["engineering_acceptance"], "NOT_VERIFIED")
                output = run / "02_RESULTS"
                summary = json.loads((output / "DISCOVERY_SUMMARY.json").read_text(encoding="utf-8"))
                self.assertEqual(summary["head"], head)
                self.assertEqual(summary["tracked_files"], 1)
                self.assertEqual(summary["acceptance"]["S2_COMPLETE_SEMANTIC_REVIEW"], "NOT_VERIFIED")
                self.assertEqual(len(list(output.iterdir())), 8)

            copied = workspace / "copied-discovery"
            shutil.copytree(output, copied)
            verify = [sys.executable, str(script), "--verify-bundle", str(copied)]
            checked = subprocess.run(verify, cwd=workspace, capture_output=True, text=True, timeout=10)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            verdict = json.loads(checked.stdout)
            self.assertEqual(verdict["head"], head)
            self.assertEqual(verdict["verified_report_files"], 7)

            inventory = copied / "TRACKED_INVENTORY.csv"
            with inventory.open("ab") as stream:
                stream.write(b"changed")
            checked = subprocess.run(verify, cwd=workspace, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("TRACKED_INVENTORY.csv", checked.stderr)
            self.assertIn("SHA-256", checked.stderr)

            legacy_summary = copied / "DISCOVERY_SUMMARY.json"
            payload = json.loads(legacy_summary.read_text(encoding="utf-8"))
            payload.pop("report_files_sha256")
            legacy_summary.write_text(json.dumps(payload), encoding="utf-8")
            checked = subprocess.run(verify, cwd=workspace, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(checked.returncode, 0)
            self.assertIn("report fingerprints", checked.stderr)

    def test_static_dependency_edges_are_classified_not_claimed_executed(self):
        files=[
            {"path":"components/__init__.py","is_python":True},
            {"path":"components/model/__init__.py","is_python":True},
            {"path":"components/model/assembly.py","is_python":True},
        ]
        rows=_resolve_imports(files,[
            ("components/model/assembly.py","components.model",True,1),
            ("components/model/assembly.py","os",False,2),
            ("components/model/assembly.py","not_a_package_x",False,3),
            ("components/model/assembly.py",".assembly",True,4),
        ])
        self.assertEqual(rows[0]["resolution"],"LOCAL_TRACKED_EXACT")
        self.assertEqual(rows[1]["resolution"],"PYTHON_STDLIB")
        self.assertEqual(rows[2]["resolution"],"EXTERNAL_OR_DYNAMIC_REQUIRES_ENV_CHECK")
        self.assertEqual(rows[3]["resolution"],"LOCAL_TRACKED_EXACT")

    def test_output_writer_reader_candidates_are_not_marked_verified(self):
        tree=ast.parse(
            "from pathlib import Path\n"
            "Path('a.json').write_text('x')\n"
            "Path('a.json').read_text()\n"
            "with open('record.json','w') as handle: handle.write('x')\n"
        )
        rows=_io_call_candidates(tree,"components/sample.py")
        self.assertTrue(any(x["kind"]=="WRITE_CANDIDATE" for x in rows))
        self.assertTrue(any(x["kind"]=="READ_CANDIDATE" for x in rows))
        self.assertTrue(all(x["contract_status"]=="NOT_VERIFIED" for x in rows))

    def test_dirty_tracked_source_rejected_not_mislabeled_pinned_head(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)/"repo";root.mkdir()
            def run(*args):
                subprocess.run(["git","-C",str(root),*args],
                               check=True,capture_output=True)
            run("init","-q")
            source=root/"components"/"analysis.py"
            source.parent.mkdir()
            source.write_text("def accepted(): return 1\n")
            run("add",".")
            run("-c","user.email=audit@example.invalid",
                "-c","user.name=Test","commit","-qm","baseline")
            source.write_text("def changed_without_commit(): return 2\n")
            with self.assertRaisesRegex(ValueError,"Tracked source differs"):
                collect(root)
            source.write_text("def accepted(): return 1\n")
            result=collect(root)
            self.assertEqual(result["tracked_files"],1)
            self.assertEqual(result["symbols"][0]["symbol"],"accepted")

    def test_pinned_source_is_not_hidden_worktree_content(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)/"repo";root.mkdir()
            def run(*args):
                return subprocess.run(["git","-C",str(root),*args],
                                      check=True,capture_output=True)
            run("init","-q")
            source=root/"analysis.py"
            source.write_bytes(b"def original(): return 1\n")
            run("add",".")
            run("-c","user.email=audit@example.invalid",
                "-c","user.name=Test","commit","-qm","fixture")
            original=run("show","HEAD:analysis.py").stdout
            for flag in ("--assume-unchanged","--skip-worktree"):
                with self.subTest(flag=flag):
                    source.write_bytes(original)
                    run("update-index",flag,"analysis.py")
                    source.write_bytes(b"def hidden_edit(): return 2\n")
                    result=collect(root)
                    self.assertEqual(result["symbols"][0]["symbol"],"original")
                    self.assertEqual(result["files"][0]["sha256"],
                                     hashlib.sha256(original).hexdigest())
                    self.assertEqual(source.read_bytes(),b"def hidden_edit(): return 2\n")
                    run("update-index","--no-"+flag[2:],"analysis.py")
                    source.write_bytes(original)

    def test_invalid_python_is_not_silently_reviewed(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)/"repo";root.mkdir()
            subprocess.run(["git","-C",str(root),"init","-q"],check=True)
            (root/"broken.py").write_text("def broken(:\n pass\n")
            subprocess.run(["git","-C",str(root),"add","broken.py"],check=True)
            subprocess.run([
                "git","-C",str(root),"-c","user.email=audit@example.invalid",
                "-c","user.name=Test","commit","-qm","bad syntax fixture"
            ],check=True)
            result=collect(root)
            self.assertEqual(len(result["ast_issues"]),1)
            self.assertEqual(result["ast_issues"][0]["path"],"broken.py")


if __name__=="__main__":
    unittest.main(verbosity=2)
