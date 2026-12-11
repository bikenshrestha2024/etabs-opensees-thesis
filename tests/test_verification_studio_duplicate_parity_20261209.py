"""The standalone ALL_IN_ONE studio file intentionally repeats functions of the multi-file studio.
CI runs the single file on its own, so the copies are kept; this test stops them drifting apart (2026-12-09 review)."""
import ast, unittest
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "tools" / "verification_studio"
MULTI = DIR / "ETABS_OpenSees_Verification_Studio.py"
SINGLE = DIR / "ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py"
SHARED = ("_propped", "_run_legacy_case", "_write_reports", "worker")


def bodies(path):
    out = {}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in SHARED:
            out.setdefault(node.name, []).append(ast.dump(ast.Module(node.body, [])))
    return out


class StudioDuplicateParityTests(unittest.TestCase):
    def test_shared_functions_present_in_both_files(self):
        a, b = bodies(MULTI), bodies(SINGLE)
        for name in SHARED:
            self.assertIn(name, a, name)
            self.assertIn(name, b, name)

    def test_shared_function_bodies_identical(self):
        a, b = bodies(MULTI), bodies(SINGLE)
        for name in SHARED:
            self.assertEqual(sorted(a[name]), sorted(b[name]), f"{name} differs between the multi-file and ALL_IN_ONE studio")


if __name__ == "__main__":
    unittest.main()
