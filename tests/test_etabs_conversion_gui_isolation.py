"""Static regressions for responsive ETABS source conversion GUI.

These tests deliberately do not execute ETABS or touch a source EDB.
They check the GUI's process isolation and worker invocation contracts.
"""
from __future__ import annotations
import ast
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "components/ui/application.py"
WORKER = ROOT / "tools/etabs_conversion_worker.py"


def method(cls, name):
    return next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == name)


class TestConversionGuiIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_source = APP.read_text(encoding="utf-8")
        cls.worker_source = WORKER.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.app_source)
        cls.worker_tree = ast.parse(cls.worker_source)
        cls.gui_cls = next(x for x in cls.tree.body
                           if isinstance(x, ast.ClassDef) and x.name == "App")

    def test_gui_conversion_callback_starts_child(self):
        run = method(self.gui_cls, "_run")
        self.assertTrue(any(
            isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
            and x.func.attr == "Popen" for x in ast.walk(run)
        ))
        self.assertFalse(any(
            isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
            and x.func.id == "convert_model" for x in ast.walk(run)
        ))

    def test_gui_does_not_use_thread_for_etabs_com(self):
        run = method(self.gui_cls, "_run")
        self.assertFalse(any(
            isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
            and x.func.attr in ("Thread", "join", "communicate", "wait")
            for x in ast.walk(run)
        ))
        self.assertIn("self.root.after(250, self._poll_conversion_worker)",
                      self.app_source)

    def test_worker_logs_and_cancellation_available(self):
        self.assertIn("def _poll_conversion_worker(self)", self.app_source)
        self.assertIn("def _cancel_conversion(self)", self.app_source)
        self.assertIn("def main() -> int:", self.worker_source)
        self.assertIn("convert_model(str(edb), str(output), log, include_live,",
                      self.worker_source)
        self.assertIn('expected_edb_sha256=context["source_edb_sha256"]',
                      self.worker_source)
        self.assertIn("model_equivalence", self.worker_source)
        self.assertIn("NOT_VERIFIED", self.worker_source)

    def test_workbench_retry_keeps_the_failed_attempt_log(self):
        from components.ui import application

        with TemporaryDirectory() as td:
            root = Path(td)
            edb = root / "source.edb"
            edb.touch()
            export = root / "export"
            legacy = export / "09_SOFTWARE_DIAGNOSTICS/ETABS_Conversion_Worker.log"
            legacy.parent.mkdir(parents=True)
            legacy.write_text("legacy evidence\n", encoding="utf-8")
            app = object.__new__(application.App)
            app._conversion_process = None
            app.root = Mock()
            app.edb = Mock()
            app.edb.get.return_value = str(edb)
            app.out = Mock()
            app.out.get.return_value = str(export)
            app.include_live = Mock()
            app.categorize_export = Mock()
            app.runbtn = Mock()
            app.cancel_conversion_btn = Mock()
            app.conversion_progress = Mock()
            app.log = Mock()

            def child(_cmd, *, stdout, **kwargs):
                stdout.write(next(messages))
                return Mock(pid=123)

            messages = iter(("first attempt failed\n", "second attempt completed\n"))
            with patch.object(application.subprocess, "Popen", side_effect=child):
                app._run()
                first = app._conversion_log_file
                app._conversion_process = None
                app._run()
                second = app._conversion_log_file
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_text(encoding="utf-8"), "first attempt failed\n")
            self.assertEqual(second.read_text(encoding="utf-8"), "second attempt completed\n")
            self.assertEqual(legacy.read_text(encoding="utf-8"), "legacy evidence\n")
            with patch.object(application.os, "startfile", create=True) as open_log:
                app._open_conversion_worker_log()
                open_log.assert_called_once_with(str(second.resolve()))

    def test_worker_resolves_from_compiled_module_not_legacy_launcher(self):
        run = method(self.gui_cls, "_run")
        # The facade may execute compiled implementation with a different
        # global __file__. Only the callable's code origin is reliable.
        snippet = ast.get_source_segment(self.app_source, run)
        self.assertIn("type(self)._run.__code__.co_filename", snippet)
        self.assertIn('repo_root / "tools" / "etabs_conversion_worker.py"', snippet)
        self.assertIn('cmd, cwd=str(repo_root)', snippet)
        self.assertNotIn('worker = Path(__file__).resolve().parents[2]', snippet)

    def test_exec_facade_preserves_implementation_code_filename(self):
        with __import__("tempfile").TemporaryDirectory() as td:
            real_source = Path(td) / "repo" / "components" / "ui" / "application.py"
            real_source.parent.mkdir(parents=True)
            real_source.write_text(
                "class Dummy:\n"
                "    def _run(self):\n"
                "        return __file__\n",
                encoding="utf-8",
            )
            namespace = {"__file__": str(Path(td) / "launcher.py")}
            exec(compile(real_source.read_text(), str(real_source), "exec"),
                 namespace, namespace)
            instance = namespace["Dummy"]()
            self.assertEqual(instance._run(), namespace["__file__"])
            self.assertEqual(
                Path(type(instance)._run.__code__.co_filename).resolve(),
                real_source.resolve(),
            )

    def test_import_root_guard_precedes_first_output_write(self):
        snippet=ast.get_source_segment(self.app_source,method(self.gui_cls,"_run"))
        self.assertLess(snippet.index("require_import_root(output)"),snippet.index("output.mkdir"))
        self.assertLess(self.worker_source.index("require_import_root(output)"),self.worker_source.index("lock.parent.mkdir"))

    def test_selected_project_tools_use_shared_boundary(self):
        from components.ui import application
        gui=Mock()
        gui._model_review_folder.return_value=None
        with patch("importlib.import_module") as load:
            self.assertIsNone(application.App._launch_selected_tool(gui,"example"))
            load.assert_not_called()
        gui._model_review_folder.return_value="selected"
        with patch("importlib.import_module") as load:
            application.App._launch_selected_tool(gui,"example","launch_response_viewer",path_arg=True)
            load.return_value.launch_response_viewer.assert_called_once_with(gui.root,Path("selected"))

    def test_source_has_single_export_button_binding(self):
        self.assertEqual(self.app_source.count("command=self._run)"), 1)
        self.assertIn("command=self._cancel_conversion", self.app_source)

    def test_model_review_blocks_only_selected_export_with_incomplete_import(self):
        from components.ui import application

        with TemporaryDirectory() as directory:
            partial = Path(directory) / 'partial'
            marker = partial / '00_SOURCE_MANIFEST' / 'IMPORT_INCOMPLETE.json'
            marker.parent.mkdir(parents=True)
            marker.write_text('{}', encoding='utf-8')
            nested = partial / '03_ESM' / 'RUNS' / 'ULS'
            nested.mkdir(parents=True)
            isolated = partial / '02_MODEL' / 'REBUILDS' / 'verified'
            isolated.mkdir(parents=True)
            gui = Mock()
            gui._conversion_process = None
            gui._expected_project_storeys.return_value = (None, None)
            gui.edb.get.return_value = ""

            with patch.object(application.messagebox, 'showwarning') as warning:
                gui.out.get.return_value = str(partial)
                self.assertIsNone(application.App._model_review_folder(gui))
                warning.assert_called_once()
                gui.out.get.return_value = str(nested)
                self.assertIsNone(application.App._model_review_folder(gui))
                gui.out.get.return_value = str(isolated)
                self.assertEqual(application.App._model_review_folder(gui), str(isolated.resolve()))

    def test_canonical_incomplete_import_marker_blocks_model_review(self):
        from components.ui import application

        with TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / '01_ETABS_EXPORT/00_MANIFEST/IMPORT_INCOMPLETE.json'
            marker.parent.mkdir(parents=True)
            marker.write_text('{}', encoding='utf-8')
            gui = Mock()
            gui._conversion_process = None
            gui.out.get.return_value = str(root)
            with patch.object(application.messagebox, 'showwarning') as warning:
                self.assertIsNone(application.App._model_review_folder(gui))
                warning.assert_called_once()

    def test_post_import_actions_block_saved_files_until_retry_finishes(self):
        from components.ui import application

        actions = (
            "_refresh_saved_source_views",
            "_generate_storey_gravity_excel",
            "_open_assembled_mesh_view",
            "_open_id_lookup",
            "_open_load_audit_explanation",
            "_rebuild_complete_export",
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            files = (
                "OpenSees_Complete_Model_Data_V118.json",
                "OpenSees_Complete_Model_Config_V118.json",
                "OpenSees_Complete_Export_Report_V118.json",
                "OpenSees_ID_Lookup.html",
            )
            for filename in files:
                (root / filename).write_text("leftover from previous import", encoding="utf-8")
            gui = Mock()
            gui.out.get.return_value = str(root)
            gui._conversion_process = None
            gui._source_view_refresh_running = False
            gui._storey_gravity_excel_running = False
            gui._assembled_view_running = False
            gui._expected_project_storeys.return_value = (None, None)
            gui.edb.get.return_value = ""
            gui._model_review_folder.side_effect = lambda: application.App._model_review_folder(gui)

            with (
                patch.object(application.messagebox, "showinfo"),
                patch.object(application.messagebox, "showwarning") as warning,
                patch.object(application.messagebox, "showerror"),
                patch("threading.Thread") as thread,
                patch("webbrowser.open") as browser,
                patch("OpenSees_Mapping_GUI_V125.show_load_audit") as load_audit,
                patch("OpenSees_Release_Health_V142.repair",
                      return_value={"runtime_path": "test runtime"}) as repair,
                patch("OpenSees_Complete_Export_V118.prepare_complete_export",
                      return_value=({"report": files[2]}, {"assembly_errors": []})) as assemble,
            ):
                for relative_marker in (
                    "01_ETABS_EXPORT/00_MANIFEST/IMPORT_INCOMPLETE.json",
                    "00_SOURCE_MANIFEST/IMPORT_INCOMPLETE.json",
                ):
                    marker = root / relative_marker
                    marker.parent.mkdir(parents=True, exist_ok=True)
                    marker.write_text("{}", encoding="utf-8")
                    for action in actions:
                        with self.subTest(marker=relative_marker, action=action):
                            warning.reset_mock()
                            getattr(application.App, action)(gui)
                            warning.assert_called_once()
                            self.assertEqual(warning.call_args.args[0], "Incomplete ETABS import")
                    marker.unlink()
                thread.assert_not_called()
                browser.assert_not_called()
                load_audit.assert_not_called()
                repair.assert_not_called()
                assemble.assert_not_called()

                for action in actions[:-1]:
                    getattr(application.App, action)(gui)
                self.assertEqual(thread.return_value.start.call_count, 3)
                browser.assert_called_once_with((root / files[-1]).resolve().as_uri())
                load_audit.assert_called_once_with(gui.root, str(root.resolve()))

                runtime_audit = (root / "OpenSees_Runtime_V118" / "components" /
                                 "model" / "single_count_self_weight.py")
                runtime_audit.parent.mkdir(parents=True)
                runtime_audit.write_text("ZERO_SELF_WEIGHT_NO_FACTORS_NEEDED", encoding="utf-8")
                gui.log.side_effect = lambda _message: gui.out.get.configure_mock(
                    return_value=str(root / "other-export"))
                application.App._rebuild_complete_export(gui)
                repair.assert_called_once()
                assemble.assert_called_once_with(
                    str(root.resolve()), frame_mapping=application.ETABS_TO_OPENSEES_SECTION)
                gui._sync_export_mirror.assert_called_once_with(root.resolve())

    def test_completed_export_view_remains_bound_to_the_worker_folder(self):
        from components.ui import application

        with TemporaryDirectory() as directory:
            original = Path(directory) / 'original'
            current = Path(directory) / 'different_selection'
            worker_log = original / '09_SOFTWARE_DIAGNOSTICS' / 'worker.log'
            worker_log.parent.mkdir(parents=True)
            result = {'report': str(original / 'OpenSees_Complete_Export_Report_V118.json'),
                      'assembly_errors': [], 'categorized_mirror': {'status': 'completed'}}
            worker_log.write_text('[WORKER_RESULT] ' + json.dumps(result), encoding='utf-8')
            gui = Mock()
            gui.out.get.return_value = str(current)
            gui._conversion_process.poll.return_value = 0
            gui._conversion_log_file = worker_log
            gui._conversion_log_offset = 0
            gui._conversion_started_at = 0
            gui._conversion_last_activity = 0
            gui._conversion_cancel_requested = False
            with patch.object(application.messagebox, 'showinfo'):
                application.App._poll_conversion_worker(gui)
            self.assertEqual(Path(gui._last_exports[1]).parent, original)
            self.assertIn('Review the model', gui.conversion_progress.set.call_args.args[0])
            gui.out.set.assert_not_called()


if __name__ == "__main__":
    unittest.main()
