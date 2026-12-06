"""Verify both standalone benchmark launchers keep B01–B04 and B05–B12 dispatch.

[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]
Self-test exercises program registry and closed-form formulas only.
It does NOT assert ETABS or OpenSees native numerical equivalence.
"""
import ast
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
PROGRAMS=(
    REPO/"tools/verification_studio/ETABS_OpenSees_Verification_Studio.py",
    REPO/"tools/verification_studio/ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py",
)


class BenchmarkDispatchContractTests(unittest.TestCase):
    def test_numbered_dispatch_lists_all_studio_cases(self):
        completed = subprocess.run(
            [sys.executable, str(REPO / "tools/run_workflow.py"),
             "verification_studio", "--list-cases"],
            cwd=REPO, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        cases = [line.split(" | ", 1)[0] for line in completed.stdout.splitlines()]
        self.assertEqual(cases, [f"B{number:02d}" for number in range(1, 13)])

    def test_numbered_comparison_requires_a_fresh_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "support32_mapped_comparison.csv"
            with source.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(("opensees_node", "etabs_unique_name", "source_primary32",
                                 "original_ETABS_FZ_kN", "opensees_32_Rz_kN"))
                writer.writerows((number, f"J{number}", "true", 10, 10) for number in range(1, 33))
            original = source.read_bytes()
            command = [sys.executable, str(REPO / "35_VERIFICATION_STUDIO.py"),
                       "--compare-32", str(source), "--output"]
            collision = subprocess.run(
                [*command, str(base)], cwd=REPO, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(collision.returncode, 2, collision.stderr)
            destination = base / "new comparison"
            fresh = subprocess.run(
                [*command, str(destination)], cwd=REPO, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(fresh.returncode, 0, fresh.stderr)
            self.assertTrue((destination / "support32_summary.json").is_file())

    def test_no_shadowed_benchmark_dispatch_definitions(self):
        for path in PROGRAMS:
            with self.subTest(program=path.name):
                tree=ast.parse(path.read_text(encoding="utf-8-sig"))
                symbols=[node.name for node in tree.body
                         if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))]
                self.assertEqual(symbols.count("_run_case"),1)
                self.assertEqual(symbols.count("_run_legacy_case"),1)
                self.assertNotIn("_run_legacy_case = _run_case",
                                 path.read_text(encoding="utf-8-sig"))

    def test_both_benchmark_programs_still_pass_their_internal_self_test(self):
        for path in PROGRAMS:
            with self.subTest(program=path.name):
                completed=subprocess.run(
                    [sys.executable,str(path),"--self-test"],
                    cwd=str(REPO),capture_output=True,text=True,timeout=30)
                self.assertEqual(completed.returncode,0,
                    completed.stdout+"\n"+completed.stderr)
                self.assertIn("SELF-TEST PASS",completed.stdout)


if __name__=="__main__":
    unittest.main()
