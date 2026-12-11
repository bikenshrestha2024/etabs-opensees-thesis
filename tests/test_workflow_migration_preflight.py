"""Solver-free migration-map, tracked-reference and compatibility dispatch tests."""
import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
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
        self.assertEqual(len(targets), 37)
        self.assertEqual(sorted(int(name[:2]) for name in targets), list(range(1, 38)))
        self.assertNotIn('35_VERIFICATION_STUDIO.py', mapping)
        self.assertNotIn('36_GROUND_MOTION_PROVENANCE.py', mapping)
        self.assertNotIn('37_OPENSEES_STUDIO.py', mapping)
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

    def test_recorded_dispatch_preserves_child_arguments_and_fresh_run_receipts(self):
        from tools import run_workflow
        from tools.audit_output_layout import audit_run_layout

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner = root / 'export with spaces'
            owner.mkdir()
            (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text(
                'import sys, json\nfrom pathlib import Path\n'
                'print(json.dumps(sys.argv[1:]))\nprint(Path.cwd())\n'
                'print("child stderr", file=sys.stderr)\nraise SystemExit(7)\n', encoding='utf-8')
            tail = ['--', '-project with spaces', '--output-root', 'child-owned']
            with patch.object(run_workflow, 'ROOT', root), contextlib.chdir(owner):
                for prefix in (['--output-root', str(owner), 'audit_export_folders'],
                               [f'--output-root={owner}', '--', '22_AUDIT_EXPORT_FOLDERS.py']):
                    self.assertEqual(run_workflow.main([*prefix, *tail]), 7)

            parent = owner / '09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LAUNCHER_DISPATCH'
            runs = list(parent.iterdir())
            self.assertEqual(len(runs), 2)
            for run in runs:
                self.assertTrue(audit_run_layout(run)['ok'])
                log = (run / '01_LOGS/Launcher.log').read_text(encoding='utf-8')
                self.assertIn(json.dumps(tail), log)
                self.assertIn(str(owner.resolve()), log)
                self.assertIn('child stderr', log)
                receipt = json.loads((run / '02_RESULTS/Launcher_Receipt.json').read_bytes())
                self.assertEqual(receipt['launcher'], '04_AUDIT_EXPORT_FOLDERS.py')
                self.assertEqual(receipt['child_exit_code'], 7)
                self.assertEqual(receipt['process_status'], 'EXITED')
                self.assertEqual(receipt['engineering_acceptance'], 'NOT_VERIFIED')
                case = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
                self.assertEqual(case['solver_status'], 'FAILED')

    def test_recorded_dispatch_reports_start_failure_without_solver_assessment(self):
        from tools import run_workflow

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '04_AUDIT_EXPORT_FOLDERS.py').touch()
            with (patch.object(run_workflow, 'ROOT', root),
                  patch.object(run_workflow.subprocess, 'run', side_effect=OSError('could not spawn'))):
                self.assertEqual(run_workflow.main(['--output-root', str(root), 'audit_export_folders']), 1)
            receipt_path, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/02_RESULTS/Launcher_Receipt.json')
            receipt = json.loads(receipt_path.read_bytes())
            self.assertIsNone(receipt['child_exit_code'])
            self.assertEqual(receipt['process_status'], 'START_FAILED')
            self.assertIn('could not spawn', receipt['error'])

    def test_recorded_dispatch_finalizes_setup_and_log_close_failures(self):
        from io import StringIO

        from components.inputs import output_contract
        from tools import run_workflow
        from tools.audit_output_layout import audit_run_layout

        original_write = output_contract.atomic_json
        original_open = Path.open
        for failure, child_code in (('manifest', None), ('log open', None), ('log close', 0), ('log close', 7)):
            with self.subTest(failure=failure, child_code=child_code), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text(
                    f'print("child output")\nraise SystemExit({child_code or 0})\n', encoding='utf-8')
                error = f'injected {failure} failure'

                def write(path, data, **options):
                    if failure == 'manifest' and data.get('solver_status') == 'RUNNING':
                        raise OSError(error)
                    return original_write(path, data, **options)

                @contextlib.contextmanager
                def fail_on_close(path, mode, *args, **kwargs):
                    with original_open(path, mode, *args, **kwargs) as stream:
                        yield stream
                    raise OSError(error)

                def open_log(path, mode='r', *args, **kwargs):
                    if path.name == 'Launcher.log' and mode == 'xb':
                        if failure == 'log open':
                            raise OSError(error)
                        if failure == 'log close':
                            return fail_on_close(path, mode, *args, **kwargs)
                    return original_open(path, mode, *args, **kwargs)

                with (patch.object(run_workflow, 'ROOT', root),
                      patch.object(output_contract, 'atomic_json', side_effect=write),
                      patch.object(Path, 'open', new=open_log),
                      patch.object(run_workflow.subprocess, 'run', wraps=subprocess.run) as spawn,
                      contextlib.redirect_stderr(StringIO()) as stderr):
                    self.assertEqual(run_workflow.main(['--output-root', str(root), 'audit_export_folders']),
                                     child_code or 1)

                receipt_path, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/02_RESULTS/Launcher_Receipt.json')
                run = receipt_path.parent.parent
                receipt = json.loads(receipt_path.read_bytes())
                case = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
                self.assertEqual(case['solver_status'], 'FAILED')
                self.assertEqual(receipt['child_exit_code'], child_code)
                self.assertIn(error, receipt['error'])
                self.assertIn(error, case['message'])
                self.assertIn(error, stderr.getvalue())
                self.assertIn(str(run), stderr.getvalue())
                self.assertTrue(audit_run_layout(run)['ok'])
                if child_code is None:
                    spawn.assert_not_called()
                    self.assertEqual(receipt['process_status'], 'START_FAILED')
                    self.assertIsNone(receipt['console_log'])
                    self.assertFalse((run / '01_LOGS/Launcher.log').exists())
                else:
                    spawn.assert_called_once()
                    self.assertEqual(receipt['process_status'], 'EXITED')
                    self.assertEqual((run / receipt['console_log']).read_text(encoding='utf-8').strip(),
                                     'child output')

    @unittest.skipUnless(os.name == 'posix', 'Requires POSIX subprocess signal status')
    def test_dispatch_reports_signal_termination_to_shell_and_managed_receipt(self):
        from tools import run_workflow
        from tools.audit_output_layout import audit_run_layout

        snippet = (
            'import sys\nfrom pathlib import Path\nfrom tools import run_workflow\n'
            'run_workflow.ROOT = Path(sys.argv[1])\n'
            'raise SystemExit(run_workflow.main(sys.argv[2:]))\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text(
                'import os, signal\nprint("before termination", flush=True)\n'
                'os.kill(os.getpid(), signal.SIGTERM)\n', encoding='utf-8')
            for prefix in ([], ['--output-root', str(root)]):
                with self.subTest(managed=bool(prefix)):
                    result = subprocess.run(
                        [sys.executable, '-c', snippet, str(root), *prefix, '22_AUDIT_EXPORT_FOLDERS.py'],
                        cwd=Path(run_workflow.__file__).resolve().parents[1], capture_output=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, 128 + signal.SIGTERM)

            receipt_path, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/02_RESULTS/Launcher_Receipt.json')
            run = receipt_path.parent.parent
            receipt = json.loads(receipt_path.read_bytes())
            self.assertEqual(receipt['process_status'], 'SIGNALED')
            self.assertEqual(receipt['child_exit_code'], -signal.SIGTERM)
            self.assertEqual(receipt['engineering_acceptance'], 'NOT_VERIFIED')
            self.assertEqual((run / receipt['console_log']).read_text(encoding='utf-8').strip(), 'before termination')
            case = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
            self.assertEqual(case['solver_status'], 'FAILED')
            self.assertIn(f'terminated by signal {signal.SIGTERM}', case['message'])
            self.assertTrue(audit_run_layout(run)['ok'])

    def test_recorded_progress_is_visible_before_the_child_exits(self):
        from tools import run_workflow

        snippet = (
            'import sys\nfrom pathlib import Path\nfrom tools import run_workflow\n'
            'run_workflow.ROOT = Path(sys.argv[1])\n'
            'raise SystemExit(run_workflow.main(sys.argv[2:]))\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ready, release = root / 'ready', root / 'release'
            (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text(
                'import sys, time\nfrom pathlib import Path\n'
                'print("first progress update")\nPath(sys.argv[1]).touch()\n'
                'while not Path(sys.argv[2]).exists():\n    time.sleep(0.01)\n', encoding='utf-8')
            env = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
            env.pop('PYTHONUNBUFFERED', None)
            process = subprocess.Popen(
                [sys.executable, '-c', snippet, str(root), '--output-root', str(root),
                 'audit_export_folders', str(ready), str(release)],
                cwd=Path(run_workflow.__file__).resolve().parents[1], env=env, stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.monotonic() + 10
                while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(ready.exists(), 'Child never reached its wait for release')
                self.assertIsNone(process.poll())
                log, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/01_LOGS/Launcher.log')
                self.assertEqual(log.read_text(encoding='utf-8').strip(), 'first progress update')
            finally:
                release.touch()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            self.assertEqual(process.returncode, 0)

    def test_recorded_success_leaves_solver_status_unassessed(self):
        from tools import run_workflow

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text('print("done")\n', encoding='utf-8')
            with patch.object(run_workflow, 'ROOT', root):
                self.assertEqual(run_workflow.main(['--output-root', str(root), 'audit_export_folders']), 0)
            case, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/00_INPUT_SOURCE/CASE_MANIFEST.json')
            status = json.loads(case.read_bytes())
            self.assertEqual(status['solver_status'], 'INCOMPLETE')
            self.assertEqual(status['structural_acceptance'], 'NOT_VERIFIED')

    def test_recorded_receipt_failure_keeps_the_child_log(self):
        from components.inputs import output_contract
        from tools import run_workflow

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text('print("done")\n', encoding='utf-8')
            original_write = output_contract.atomic_json

            def fail_receipt(path, data, **options):
                if path.name == 'Launcher_Receipt.json':
                    raise OSError('receipt write failed')
                return original_write(path, data, **options)

            with (patch.object(run_workflow, 'ROOT', root),
                  patch.object(output_contract, 'atomic_json', side_effect=fail_receipt)):
                self.assertEqual(run_workflow.main(['--output-root', str(root), 'audit_export_folders']), 1)
            log, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/01_LOGS/Launcher.log')
            self.assertEqual(log.read_text(encoding='utf-8').strip(), 'done')
            run = log.parent.parent
            self.assertFalse((run / '02_RESULTS/Launcher_Receipt.json').exists())
            case = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
            self.assertEqual(case['solver_status'], 'FAILED')
            self.assertIn('receipt write failed', case['message'])

    def test_recorded_child_failure_survives_diagnostics_write_errors(self):
        from components.inputs import output_contract
        from tools import run_workflow

        original_write = output_contract.atomic_json
        for failed_file in ('Launcher_Receipt.json', 'CASE_MANIFEST.json'):
            with self.subTest(failed_file=failed_file), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / '04_AUDIT_EXPORT_FOLDERS.py').write_text(
                    'print("child failed")\nraise SystemExit(7)\n', encoding='utf-8')

                def fail_terminal_write(path, data, **options):
                    if path.name == failed_file and data.get('solver_status') not in {'CREATED', 'RUNNING'}:
                        raise OSError('diagnostics write failed')
                    return original_write(path, data, **options)

                with (patch.object(run_workflow, 'ROOT', root),
                      patch.object(output_contract, 'atomic_json', side_effect=fail_terminal_write)):
                    self.assertEqual(run_workflow.main(['--output-root', str(root), 'audit_export_folders']), 7)
                log, = root.glob('09_SOFTWARE_DIAGNOSTICS/RUNS/*/*/*/01_LOGS/Launcher.log')
                self.assertEqual(log.read_text(encoding='utf-8').strip(), 'child failed')
                run = log.parent.parent
                if failed_file == 'Launcher_Receipt.json':
                    case = json.loads((run / '00_INPUT_SOURCE/CASE_MANIFEST.json').read_bytes())
                    self.assertIn('exited with code 7', case['message'])
                    self.assertIn('diagnostics write failed', case['message'])
                else:
                    receipt = json.loads((run / '02_RESULTS/Launcher_Receipt.json').read_bytes())
                    self.assertEqual(receipt['child_exit_code'], 7)

    def test_empty_recording_owner_is_rejected_before_launch(self):
        from tools import run_workflow

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '04_AUDIT_EXPORT_FOLDERS.py').touch()
            with (contextlib.chdir(root), patch.object(run_workflow, 'ROOT', root),
                  patch.object(run_workflow.subprocess, 'run') as run):
                with self.assertRaises(SystemExit) as error:
                    run_workflow.main(['--output-root=', 'audit_export_folders'])
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()
            self.assertFalse((root / '09_SOFTWARE_DIAGNOSTICS').exists())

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
