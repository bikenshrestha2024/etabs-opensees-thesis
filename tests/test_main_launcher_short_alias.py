"""Verify numbered short main launcher preserves existing startup chain."""
import hashlib
from contextlib import contextmanager, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
STARTUP_LOGS = Path("09_SOFTWARE_DIAGNOSTICS") / "STARTUP_LOGS"


class ShortLauncherTests(unittest.TestCase):
    def test_importing_main_launcher_does_not_start_gui(self):
        path = ROOT / "01_MAIN_GUI.py"
        with patch("runpy.run_path") as launch, patch("subprocess.Popen") as spawn:
            exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"),
                 {"__name__": "review_import", "__file__": str(path)})
            launch.assert_not_called()
            spawn.assert_not_called()

    def test_failed_spawn_retains_startup_log_and_returns_error(self):
        import importlib
        launcher = importlib.import_module("01_MAIN_GUI")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(launcher, "ROOT", root), \
                 patch.object(launcher.sys, "argv", ["01_MAIN_GUI.py"]), \
                 patch.object(launcher.subprocess, "Popen", side_effect=OSError("worker unavailable")), \
                 patch("tkinter.Tk", side_effect=RuntimeError("display unavailable")):
                self.assertEqual(launcher.main(), 1)
            pointer = root / STARTUP_LOGS / "LATEST.txt"
            self.assertIn("worker unavailable", Path(pointer.read_text()).read_text())

    def test_blocked_latest_pointer_preserves_child_exit_and_log(self):
        import importlib
        from io import StringIO

        launcher = importlib.import_module("01_MAIN_GUI")
        for status in (0, 7):
            with self.subTest(status=status), TemporaryDirectory() as directory:
                root = Path(directory)
                script = root / "01_MAIN_GUI.py"
                script.write_bytes((ROOT / script.name).read_bytes())
                target = root / "ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA.py"
                target.write_text(f'print("CHILD_MARKER", flush=True)\nraise SystemExit({status})\n', encoding="utf-8")
                logs = root / STARTUP_LOGS
                (logs / "LATEST.txt").mkdir(parents=True)
                stderr = StringIO()
                with patch.object(launcher, "ROOT", root), \
                     patch.object(launcher, "__file__", str(script)), \
                     patch.object(launcher.sys, "argv", [str(script)]), \
                     patch.object(launcher, "_show_startup_error") as show_error, \
                     redirect_stderr(stderr):
                    self.assertEqual(launcher.main(), status)
                log, = logs.glob("startup_*.log")
                self.assertIn("CHILD_MARKER", log.read_text(encoding="utf-8"))
                self.assertIn("Cannot update LATEST.txt", stderr.getvalue())
                self.assertIn(str(log), stderr.getvalue())
                self.assertFalse(list(logs.glob("*.latest.tmp")))
                if status:
                    show_error.assert_called_once_with(status, log)
                else:
                    show_error.assert_not_called()

    def test_log_tail_is_bounded_and_preserves_unicode(self):
        import importlib
        from io import BytesIO

        launcher = importlib.import_module("01_MAIN_GUI")
        class TrackedStream(BytesIO):
            def read(self, size=-1):
                self.read_size = size
                return super().read(size)

        tail = "🧱" * 3000
        stream = TrackedStream(b"x" * 1000000 + tail.encode("utf-8"))
        with patch.object(Path, "open", return_value=stream):
            self.assertEqual(launcher._log_tail(Path("synthetic.log")), tail)
        self.assertEqual(stream.read_size, 12000)

    def test_missing_error_log_does_not_mask_child_exit(self):
        import importlib
        from io import StringIO

        launcher = importlib.import_module("01_MAIN_GUI")
        with TemporaryDirectory() as directory, redirect_stderr(StringIO()) as err, \
             patch("tkinter.Tk", side_effect=RuntimeError("display unavailable")):
            launcher._show_startup_error(7, Path(directory) / "missing.log")
        self.assertIn("Exit code 7", err.getvalue())
        self.assertIn("Cannot read startup log", err.getvalue())

    def test_repeated_same_stamp_launch_preserves_both_logs(self):
        import importlib
        from datetime import datetime
        from unittest.mock import Mock

        launcher = importlib.import_module("01_MAIN_GUI")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            child = Mock()
            child.wait.return_value = 0
            with patch.object(launcher, "ROOT", root), \
                 patch.object(launcher.sys, "argv", ["01_MAIN_GUI.py"]), \
                 patch.object(launcher.datetime, "datetime") as clock, \
                 patch.object(launcher.subprocess, "Popen", return_value=child) as spawn:
                clock.now.return_value = datetime(2026, 12, 4)
                self.assertEqual(launcher.main(), 0)
                logs = root / STARTUP_LOGS
                first, = logs.glob("startup_*.log")
                previous = first.read_bytes()
                self.assertEqual(launcher.main(), 0)
            self.assertEqual(len(list(logs.glob("startup_*.log"))), 2)
            self.assertEqual(first.read_bytes(), previous)
            self.assertNotEqual(Path((logs / "LATEST.txt").read_text()), first)
            self.assertEqual(spawn.call_args.kwargs["env"]["PYTHONUNBUFFERED"], "1")
            self.assertFalse(list(logs.glob("*.latest.tmp")))

    def test_blocked_log_directory_does_not_spawn_unlogged_child(self):
        import importlib
        from io import StringIO

        launcher = importlib.import_module("01_MAIN_GUI")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / STARTUP_LOGS).parent.mkdir()
            (root / STARTUP_LOGS).write_text("retain", encoding="utf-8")
            with patch.object(launcher, "ROOT", root), \
                 patch.object(launcher.sys, "argv", ["01_MAIN_GUI.py"]), \
                 patch.object(launcher.subprocess, "Popen") as spawn, \
                 redirect_stderr(StringIO()) as err:
                self.assertEqual(launcher.main(), 1)
            spawn.assert_not_called()
            self.assertIn("Cannot create startup log", err.getvalue())
            self.assertEqual((root / STARTUP_LOGS).read_text(), "retain")

    def test_startup_log_io_errors_preserve_child_lifecycle(self):
        import importlib
        from io import StringIO

        launcher = importlib.import_module("01_MAIN_GUI")
        open_fd = launcher.os.fdopen
        for phase, child_code in (("flush", None), ("close", 0), ("close", 7)):
            with self.subTest(phase=phase, child_code=child_code), TemporaryDirectory() as directory:
                root = Path(directory)
                logs = root / STARTUP_LOGS
                logs.mkdir(parents=True)
                pointer = logs / "LATEST.txt"
                pointer.write_text("previous launch", encoding="utf-8")
                detail = f"startup log {phase} failed"

                @contextmanager
                def faulty_log(fd, *args, **kwargs):
                    with open_fd(fd, *args, **kwargs) as stream:
                        if phase == "flush":
                            with patch.object(stream, "flush", side_effect=OSError(detail)):
                                yield stream
                        else:
                            yield stream
                    if phase == "close":
                        raise OSError(detail)

                with (patch.object(launcher, "ROOT", root),
                      patch.object(launcher.sys, "argv", ["01_MAIN_GUI.py"]),
                      patch.object(launcher.os, "fdopen", side_effect=faulty_log),
                      patch.object(launcher.subprocess, "Popen") as spawn,
                      patch.object(launcher, "_show_startup_error"),
                      redirect_stderr(StringIO()) as err):
                    spawn.return_value.wait.return_value = child_code
                    self.assertEqual(launcher.main(), child_code or 1)

                log, = logs.glob("startup_*.log")
                self.assertIn(detail, err.getvalue())
                self.assertIn(str(log), err.getvalue())
                if child_code is None:
                    spawn.assert_not_called()
                    self.assertEqual(pointer.read_text(encoding="utf-8"), "previous launch")
                else:
                    spawn.assert_called_once()
                    spawn.return_value.wait.assert_called_once_with()
                    self.assertEqual(Path(pointer.read_text(encoding="utf-8")), log)

    def test_linked_log_directory_refused_before_spawn(self):
        import importlib
        from io import StringIO

        launcher = importlib.import_module("01_MAIN_GUI")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "outside"
            outside.mkdir()
            try:
                (root / STARTUP_LOGS).parent.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory links unavailable")
            with patch.object(launcher, "ROOT", root), \
                 patch.object(launcher.sys, "argv", ["01_MAIN_GUI.py"]), \
                 patch.object(launcher.subprocess, "Popen") as spawn, \
                 redirect_stderr(StringIO()):
                self.assertEqual(launcher.main(), 1)
            spawn.assert_not_called()
            self.assertEqual(list(outside.iterdir()), [])

    def test_fresh_child_preserves_intentional_exit_status(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "01_MAIN_GUI.py"
            script.write_bytes((ROOT / script.name).read_bytes())
            target = root / "ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA.py"
            cases = (
                ("pass", 0, ""),
                ("raise SystemExit(None)", 0, ""),
                ("raise SystemExit(0)", 0, ""),
                ("raise SystemExit(7)", 7, ""),
                ("raise SystemExit('startup denied')", 1, "startup denied"),
                ("raise RuntimeError('startup failed')", 1, "RuntimeError: startup failed"),
            )
            for code, expected, diagnostic in cases:
                with self.subTest(code=code):
                    target.write_text(code + "\n", encoding="utf-8")
                    completed = subprocess.run(
                        [sys.executable, "-S", str(script), "--fresh-child"],
                        capture_output=True, text=True, timeout=15,
                    )
                    self.assertEqual(completed.returncode, expected)
                    if diagnostic:
                        self.assertIn(diagnostic, completed.stderr)
                    else:
                        self.assertEqual(completed.stderr, "")

    def test_main_tk_callback_preserves_original_exception_in_startup_log(self):
        from components.ui import application

        root = object()
        with TemporaryDirectory() as directory:
            log = Path(directory) / "startup.log"
            with log.open("w", encoding="utf-8") as stream, redirect_stderr(stream), \
                 patch.object(application.os, "environ", {"OPENSEES_STARTUP_LOG": str(log)}), \
                 patch.object(application.messagebox, "showerror", create=True) as dialog:
                try:
                    raise ValueError("invalid model selection")
                except ValueError as exc:
                    application._report_gui_error(root, type(exc), exc, exc.__traceback__)
            self.assertIn("ValueError: invalid model selection", log.read_text())
            self.assertIn(str(log), dialog.call_args.args[1])

    def test_direct_callback_writes_to_diagnostics_and_refuses_linked_log(self):
        from components.ui import application

        with TemporaryDirectory() as directory:
            runtime = Path(directory)
            log = runtime / STARTUP_LOGS / "callback_errors.log"
            error = ValueError("invalid model selection")
            with patch.dict(application.os.environ, {"OPENSEES_STARTUP_LOG": ""}), \
                 patch("components.shared.repository_paths.runtime_repo_root", return_value=runtime), \
                 patch.object(application.messagebox, "showerror", create=True) as dialog:
                application._report_gui_error(object(), type(error), error, None)
                self.assertIn("ValueError: invalid model selection", log.read_text(encoding="utf-8"))
                self.assertIn(str(log), dialog.call_args.args[1])
                self.assertFalse((runtime / "Startup_Logs").exists())
                archive_log = runtime / "archived.log"
                archive_log.write_text("retained", encoding="utf-8")
                log.unlink()
                try:
                    log.symlink_to(archive_log)
                except (OSError, NotImplementedError):
                    return
                application._report_gui_error(object(), type(error), error, None)
                self.assertEqual(archive_log.read_text(encoding="utf-8"), "retained")
                self.assertNotIn(str(log), dialog.call_args.args[1])

    def test_canonical_launcher_and_archived_original_blobs(self):
        from tools.audit_active_repository import CANONICAL
        self.assertEqual(CANONICAL[1], "01_MAIN_GUI.py")
        self.assertTrue((ROOT / "01_MAIN_GUI.py").is_file())
        originals = {
            "01.py": "f806dc039466be88fe117d9be43dca08b5640b65",
            "01_WORKFLOW_START.py": "a24a59e98a8bb69263a1b956dd219586069425ca",
            "01_START_ETABS_TO_OPENSEES.py": "eb729fe539857b6dd06fe5b87baeb0dc3a581c9b",
            "RUN_ETABS_TO_OPENSEES.py": "e3a106e7e3e1c6aee12246f059d555967418de5b",
        }
        for name, expected in originals.items():
            with self.subTest(name=name):
                self.assertFalse((ROOT / name).exists())
                data = (ROOT / "archive" / "launchers" / name).read_bytes()
                blob = b"blob " + str(len(data)).encode("ascii") + b"\0" + data
                self.assertEqual(hashlib.sha1(blob).hexdigest(), expected)

    def test_requested_aliases_forward_to_canonical_child_launch(self):
        from tools import run_workflow
        for alias in ("01.py", "01_WORKFLOW_START.py"):
            with self.subTest(alias=alias), TemporaryDirectory() as directory:
                root = Path(directory)
                script = root / "01_MAIN_GUI.py"
                script.write_bytes((ROOT / script.name).read_bytes())
                target = root / "ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA.py"
                target.write_text('print("WORKBENCH_ENTRY")\n', encoding="utf-8")
                with patch.object(run_workflow, "ROOT", root):
                    self.assertEqual(run_workflow.main([alias]), 0)
                logs = root / STARTUP_LOGS
                log, = logs.glob("startup_*.log")
                self.assertIn("WORKBENCH_ENTRY", log.read_text(encoding="utf-8"))
                self.assertEqual(Path((logs / "LATEST.txt").read_text()), log)

    def test_main_launcher_runs_without_legacy_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "01_MAIN_GUI.py"
            script.write_bytes((ROOT / script.name).read_bytes())
            target = root / "ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA.py"
            target.write_text('print("WORKBENCH_ENTRY")\n', encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(script)], cwd=root, capture_output=True,
                text=True, timeout=15,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            pointer = root / STARTUP_LOGS / "LATEST.txt"
            self.assertIn("WORKBENCH_ENTRY", Path(pointer.read_text()).read_text())
            self.assertFalse((root / "Startup_Logs").exists())

    def test_runtime_repair_uses_canonical_launcher(self):
        import OpenSees_Release_Health_V142 as health
        with TemporaryDirectory() as directory:
            root = Path(directory)
            release = root / "release"
            release.mkdir()
            (release / "components").mkdir()
            (release / "01_MAIN_GUI.py").write_bytes((ROOT / "01_MAIN_GUI.py").read_bytes())
            project = root / "project"
            project.mkdir()
            (project / "OpenSees_Complete_Model_Data_V118.json").write_text("{}", encoding="utf-8")
            with patch.object(health, "regenerate_floor_view", return_value=0), patch("OpenSees_ID_Audit_V120.export_id_audit"):
                health.repair(release, project)
            runtime = project / "OpenSees_Runtime_V118"
            self.assertEqual((runtime / "01_MAIN_GUI.py").read_bytes(), (ROOT / "01_MAIN_GUI.py").read_bytes())
            wrapper = (project / "RUN_LATEST_V142.py").read_text(encoding="utf-8")
            self.assertIn("OpenSees_Runtime_V118/01_MAIN_GUI.py", wrapper)
            self.assertNotIn("RUN_ETABS_TO_OPENSEES.py", wrapper)
            self.assertIn("OPENSEES_PROJECT_FOLDER", wrapper)


if __name__=="__main__":
    unittest.main()
