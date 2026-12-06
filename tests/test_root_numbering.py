"""Focused fixture tests for root launcher numbering; no solver execution."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import audit_active_repository as audit


class RootNumberingTests(unittest.TestCase):
    def test_root_numbering_reports_conflicts_gaps_and_unregistered_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("01_MAIN_GUI.py", "01.py", "03_CUSTOM.py",
                         "3_other.py", "04bad.py", "100_TOOL.py"):
                (root / name).write_text("pass\n", encoding="utf-8")
            (root / "archive").mkdir()
            (root / "archive/02_ARCHIVE.py").write_text("pass\n", encoding="utf-8")
            with patch.object(audit, "CANONICAL", {1: "01_MAIN_GUI.py", 3: "03_CUSTOM.py"}):
                report = audit.inventory(root)["root_numbering"]
            self.assertEqual(report["numbered_file_count"], 6)
            self.assertEqual(report["duplicate_prefixes"], {
                "01": ["01.py", "01_MAIN_GUI.py"],
                "03": ["03_CUSTOM.py", "3_other.py"],
            })
            self.assertEqual(report["missing_prefixes"], ["02"])
            self.assertEqual(report["invalid_filenames"], ["01.py", "04bad.py", "100_TOOL.py", "3_other.py"])
            self.assertEqual(report["unregistered_root_files"], ["01.py", "04bad.py", "100_TOOL.py", "3_other.py"])
            self.assertEqual(report["status"], "VIOLATIONS")

    def test_contiguous_registered_root_is_clean_and_strict_cli_accepts_it(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            canonical = {1: "01_MAIN_GUI.py", 2: "02_INPUT_READINESS.py"}
            for name in canonical.values():
                (root / name).write_text("pass\n", encoding="utf-8")
            with patch.object(audit, "CANONICAL", canonical):
                clean = audit.inventory(root)
                (root / "01.py").write_text("pass\n", encoding="utf-8")
                dirty = audit.inventory(root)
            self.assertEqual(clean["root_numbering"]["status"], "CLEAN")
            self.assertEqual(dirty["root_numbering"]["status"], "VIOLATIONS")
            path = root / "report.json"
            for report, expected in ((clean, 0), (dirty, 2)):
                with patch.object(audit, "inventory", return_value=report), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main(["--output", str(path), "--strict-numbering"]), expected)
                self.assertEqual(json.loads(path.read_text())["root_numbering"], report["root_numbering"])

    def test_case_insensitive_collisions_and_missing_registry_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("01_MAIN_GUI.py", "01_main_gui.PY"):
                (root / name).write_text("pass\n", encoding="utf-8")
            if len(list(root.iterdir())) != 2:
                self.skipTest("case-insensitive filesystem cannot represent both paths")
            with patch.object(audit, "CANONICAL", {1: "01_MAIN_GUI.py", 2: "02_INPUT_READINESS.py"}):
                report = audit.inventory(root)["root_numbering"]
            self.assertEqual(report["case_insensitive_collisions"], [["01_MAIN_GUI.py", "01_main_gui.PY"]])
            self.assertEqual(report["missing_registered_files"], ["02_INPUT_READINESS.py"])
            self.assertEqual(report["status"], "VIOLATIONS")

    def test_linked_canonical_launcher_is_a_numbering_violation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source.py'
            source.write_text('pass\n', encoding='utf-8')
            try:
                (root / '01_MAIN_GUI.py').symlink_to(source)
            except OSError as exc:
                self.skipTest(f'Symlink unavailable: {exc}')
            with patch.object(audit, 'CANONICAL', {1: '01_MAIN_GUI.py'}):
                report = audit.inspect_root_numbering(root)
            self.assertEqual(report['linked_launchers'], ['01_MAIN_GUI.py'])
            self.assertEqual(report['status'], 'VIOLATIONS')

    def test_program_index_requires_exact_order_targets_and_existing_guides(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            docs = root / 'docs/programs'
            docs.mkdir(parents=True)
            (root / '01_MAIN_GUI.py').write_text(
                '"""[REF docs/programs/main.md]"""\n', encoding='utf-8')
            (root / '02_INPUT_READINESS.py').write_text(
                '"""[REF docs/programs/inputs.md]"""\n', encoding='utf-8')
            (docs / 'main.md').write_text('# Main', encoding='utf-8')
            (docs / 'inputs.md').write_text('# Inputs', encoding='utf-8')
            index = docs / '00_PROGRAM_INDEX.md'
            rows = ('| 01 | [`01_MAIN_GUI.py`](../../01_MAIN_GUI.py) | [Guide](main.md) | Main |\n'
                    '| 02 | [`02_INPUT_READINESS.py`](../../02_INPUT_READINESS.py) | [Guide](inputs.md) | Inputs |\n')
            index.write_text(rows, encoding='utf-8')
            with patch.object(audit, 'CANONICAL', {1: '01_MAIN_GUI.py', 2: '02_INPUT_READINESS.py'}):
                clean = audit.inspect_program_index(root)
                index.write_text(rows.replace('[Guide](inputs.md)', '[Guide](main.md)'), encoding='utf-8')
                wrong_guide = audit.inspect_program_index(root)
                index.write_text(rows.replace('../../02_INPUT_READINESS.py', '../../01_MAIN_GUI.py')
                                 .replace('inputs.md', 'missing.md'), encoding='utf-8')
                dirty = audit.inspect_program_index(root)
                index.write_text(rows + rows, encoding='utf-8')
                duplicate = audit.inspect_program_index(root)
                index.write_text(rows, encoding='utf-8')
                (docs / 'inputs.md').write_text('[Old startup](../../01.py)', encoding='utf-8')
                broken_guide = audit.inspect_program_index(root)
            self.assertEqual(clean['status'], 'CLEAN')
            self.assertEqual(wrong_guide['status'], 'VIOLATIONS')
            self.assertEqual(wrong_guide['invalid_guide_links'], ['02_INPUT_READINESS.py'])
            self.assertEqual(dirty['status'], 'VIOLATIONS')
            self.assertEqual(dirty['invalid_launcher_links'], ['02_INPUT_READINESS.py'])
            self.assertEqual(dirty['invalid_guide_links'], ['02_INPUT_READINESS.py'])
            self.assertTrue(duplicate['registry_order_mismatch'])
            self.assertEqual(broken_guide['broken_program_links'], {'docs/programs/inputs.md': ['../../01.py']})
            self.assertEqual(broken_guide['status'], 'VIOLATIONS')
            for report, expected in ((clean, 0), (dirty, 2)):
                output = root / 'navigation.json'
                with patch.object(audit, 'inventory', return_value={'program_index': report,
                                  'launcher_readme': {'status': 'CLEAN'},
                                  'kind': 'fixture', 'active_python_module_count': 0,
                                  'canonical_missing': [], 'missing_source_guides': [],
                                  'syntax_errors': []}), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main(['--output', str(output), '--strict-navigation']), expected)
                self.assertEqual(json.loads(output.read_text())['program_index'], report)

    def test_guide_filenames_are_not_launcher_stem_references(self):
        text = ('See docs/programs/32_NBC105_PAIR_SPECTRUM_AUDIT.md.\n'
                'Run 32_NBC105_PAIR_SPECTRUM_AUDIT.py.\n'
                'importlib.import_module("32_NBC105_PAIR_SPECTRUM_AUDIT")\n')
        self.assertEqual(audit.launcher_references(text), [
            {'launcher': '32_NBC105_PAIR_SPECTRUM_AUDIT.py', 'line': 2},
            {'launcher': '32_NBC105_PAIR_SPECTRUM_AUDIT.py', 'line': 3},
        ])

    def test_launchers_readme_requires_program_index_link(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            index = root / 'docs/programs/00_PROGRAM_INDEX.md'
            index.parent.mkdir(parents=True)
            index.write_text('# Programs\n', encoding='utf-8')
            (root / '01_MAIN_GUI.py').touch()
            readme = root / 'launchers/README.md'
            readme.parent.mkdir()
            link = '[Program index](../docs/programs/00_PROGRAM_INDEX.md)\n'
            readme.write_text(link, encoding='utf-8')
            self.assertEqual(audit.inspect_launcher_readme(root)['status'], 'CLEAN')
            readme.write_text(
                '[Old startup](../01.py)\n'
                '01 | [01_MAIN_GUI.py](../01_MAIN_GUI.py) |\n',
                encoding='utf-8',
            )
            result = audit.inspect_launcher_readme(root)
            self.assertEqual(result['status'], 'VIOLATIONS')
            self.assertTrue(result['missing_program_index_link'])
            self.assertEqual(result['duplicate_launcher_rows'], ['01_MAIN_GUI.py'])
            self.assertEqual(result['broken_local_links'], ['../01.py'])
            output = root / 'navigation.json'
            inventory = {
                'program_index': {'status': 'CLEAN'},
                'launcher_readme': result,
                'kind': 'fixture',
                'active_python_module_count': 0,
                'canonical_missing': [],
                'missing_source_guides': [],
                'syntax_errors': [],
            }
            with patch.object(audit, 'inventory', return_value=inventory), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main(['--output', str(output), '--strict-navigation']), 2)
            self.assertEqual(json.loads(output.read_text())['launcher_readme'], result)

    def test_hidden_index_links_do_not_count_as_navigation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            index = root / 'docs/programs/00_PROGRAM_INDEX.md'
            index.parent.mkdir(parents=True)
            index.write_text('# Programs\n', encoding='utf-8')
            readme = root / 'launchers/README.md'
            readme.parent.mkdir()
            link = '[Program index](../docs/programs/00_PROGRAM_INDEX.md)'
            for source in (f'<!-- {link} -->\n', f'~~~markdown\n{link}\n~~~\n'):
                with self.subTest(source=source):
                    readme.write_text(source, encoding='utf-8')
                    self.assertTrue(audit.inspect_launcher_readme(root)['missing_program_index_link'])
