"""Solver-free migration-map, tracked-reference and compatibility dispatch tests."""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from components.shared import workflow_registry as registry
from tools import audit_active_repository as audit


class MigrationPreflightTests(unittest.TestCase):
    def test_full_map_covers_root_namespace_without_cross_owner_collisions(self):
        mapping = registry.proposed_migration()
        self.assertEqual(len(mapping), 56)
        targets = {op.proposed_launcher for op in registry.OPERATIONS}
        self.assertEqual(len(targets), 36)
        self.assertEqual(sorted(int(name[:2]) for name in targets), list(range(1, 37)))
        self.assertNotIn('35_VERIFICATION_STUDIO.py', mapping)
        self.assertNotIn('36_GROUND_MOTION_PROVENANCE.py', mapping)
        self.assertEqual(mapping['01.py'], '01_MAIN_GUI.py')
        self.assertEqual(mapping['17_BUILDING_FULL_NONLINEAR.py'], '27_BUILDING_NONLINEAR_TRIAL.py')
        self.assertEqual(mapping['38_DIRECT_EXISTING_NLTHA.py'], '31_DIRECT_EXISTING_NLTHA.py')
        self.assertEqual(len({name.casefold() for name in targets}), len(targets))

    def test_tracked_scan_finds_docs_scripts_and_workbook_parts_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / 'guide.md').write_text('Run 38_DIRECT_EXISTING_NLTHA.py\n', encoding='utf-8')
            (root / 'run.ps1').write_text('python 03_GRAVITY.py\n', encoding='utf-8')
            (root / 'ignored.txt').write_text('01.py', encoding='utf-8')
            (root / 'old.xls').write_bytes(b'binary')
            with zipfile.ZipFile(root / 'inputs.xlsx', 'w') as z:
                z.writestr('xl/worksheets/_rels/sheet1.xml.rels', '<Relationship Target="../10_GRAVITY.py"/>')
            subprocess.run(['git', '-C', str(root), 'add', 'guide.md', 'run.ps1', 'old.xls', 'inputs.xlsx'], check=True)
            report = audit.tracked_launcher_references(root)
            found = {(r['path'], r['launcher']) for r in report['references']}
            self.assertEqual(found, {('guide.md', '38_DIRECT_EXISTING_NLTHA.py'),
                                     ('run.ps1', '03_GRAVITY.py'), ('inputs.xlsx', '10_GRAVITY.py')})
            self.assertEqual(report['tracked_paths'], 4)
            self.assertIn('old.xls', {r['path'] for r in report['not_scanned']})

    def test_compatibility_dispatch_forwards_arguments_and_exit_code(self):
        from tools import run_workflow
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '17_GRAVITY.py').write_text('pass\n', encoding='utf-8')
            with patch.object(run_workflow, 'ROOT', root), patch.object(run_workflow.subprocess, 'run') as run:
                run.return_value.returncode = 7
                self.assertEqual(run_workflow.main(['03_GRAVITY.py', '--folder', 'a b', '--flag']), 7)
                run.assert_called_once_with([sys.executable, str(root / '17_GRAVITY.py'), '--folder', 'a b', '--flag'], check=False)
                with self.assertRaises(SystemExit):
                    run_workflow.main(['../10_GRAVITY.py'])
                with self.assertRaises(SystemExit):
                    run_workflow.main(['gravity_missing'])
                self.assertEqual(run.call_count, 1)

    def test_compatibility_dispatch_leaves_child_option_separator_intact(self):
        from tools import run_workflow

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / '04_AUDIT_EXPORT_FOLDERS.py'
            script.touch()
            tail = ['--', '-project with spaces']
            prefixes = (['audit_export_folders'], ['--', '22_AUDIT_EXPORT_FOLDERS.py'])
            for prefix in prefixes:
                with self.subTest(prefix=prefix), patch.object(run_workflow, 'ROOT', root):
                    with patch.object(run_workflow.subprocess, 'run') as run:
                        run.return_value.returncode = 0
                        self.assertEqual(run_workflow.main([*prefix, *tail]), 0)
                        run.assert_called_once_with([sys.executable, str(script), *tail], check=False)

    def test_pre_numbering_startup_names_resolve_without_rewriting_the_baseline_map(self):
        mapping = registry.proposed_migration()
        for name in ('01_START_ETABS_TO_OPENSEES.py', 'RUN_ETABS_TO_OPENSEES.py'):
            with self.subTest(name=name):
                self.assertNotIn(name, mapping)
                self.assertEqual(registry.resolve_launcher(name), '01_MAIN_GUI.py')

    def test_published_numbering_map_matches_registry(self):
        root = Path(__file__).resolve().parents[1]
        archive = root / 'archive/launchers/20261204_numbering_baseline'
        lines = (archive / 'README.md').read_text(encoding='utf-8').splitlines()
        rows = [tuple(line.split('`')[1::2]) for line in lines if line.startswith('| `')]
        self.assertEqual(len(rows), len(registry.proposed_migration()))
        self.assertEqual(dict(rows), registry.proposed_migration())
        unchanged_paths = {old for old, new in rows if old == new}
        self.assertEqual(unchanged_paths, {'01_MAIN_GUI.py', '02_INPUT_READINESS.py'})
        snapshots = {entry.name for entry in archive.glob('*.py') if entry.is_file() and not entry.is_symlink()}
        self.assertEqual(snapshots, dict(rows).keys() - unchanged_paths)


if __name__ == '__main__':
    unittest.main()
