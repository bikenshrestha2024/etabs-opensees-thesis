"""Launcher safety for the native Tk main-launcher reorganization.

The live path-switch test skips when Tk has no display.
[REF docs/source/tests/test_main_launcher_workflow_layout.py.md]
"""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"components/ui/application.py"


class LauncherWorkflowLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code=SRC.read_text(encoding="utf-8")
        cls.tree=ast.parse(cls.code,filename=str(SRC))
        cls.actions=[node for node in ast.walk(cls.tree)
                     if isinstance(node,ast.Call) and
                     isinstance(node.func,ast.Name) and node.func.id=="action"]

    def test_project_action_times_dispatch_without_claiming_a_worker_result(self):
        method = next((node for node in ast.walk(self.tree)
                       if isinstance(node, ast.FunctionDef)
                       and node.name == "_invoke_workflow_action"), None)
        self.assertIsNotNone(method)
        namespace = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(SRC), "exec"), namespace)
        with TemporaryDirectory() as td:
            project = Path(td)
            app = Mock()
            app.out.get.return_value = str(project)
            handle = object()
            command = Mock(return_value=handle)
            result = namespace[method.name](app, "Open gravity", command)
            self.assertIs(result, handle)
            command.assert_called_once_with()
            log = project / "00_PROCESSING_METADATA" / "Processing_Timings_V130.jsonl"
            row = json.loads(log.read_text())
            self.assertEqual(row["operation_kind"], "ui_dispatch")
            self.assertIn("Open gravity", row["stage"])

    def test_all_legacy_launchers_preserved_once(self):
        # Preserve the original launcher set while allowing new, separately
        # tested audit and on-demand actions. The historic fixed count of 41
        # became stale when four valid actions were added to the UI.
        self.assertGreaterEqual(len(self.actions),41)
        for method in ("_show_last_exports","_open_section_mapping",
                       "_open_gravity_analysis","_open_nbc105_esm",
                       "_open_modal_audit","_open_linear_time_history",
                       "_open_nonlinear_time_history","_open_nonlinear_readiness",
                       "_open_result_interpretation","_open_area_integration",
                       "_open_spectrum_diagnostics"):
            self.assertEqual(self.code.count("command=self."+method),1)
        for name in ("OpenSees_Workflow_V144","OpenSees_Load_Path_V141",
                     "OpenSees_Model_Response_Spectrum_V132",
                     "OpenSees_Wall_Validation_V147"):
            self.assertIn(name,self.code)

    def test_stage_navigation_search_and_grouping(self):
        for label in ("Import & audit","Build the model","Gravity & NBC setup",
                      "Linear analysis","Nonlinear analysis",
                      "Material laboratory","Review & results"):
            self.assertIn(label,self.code)
        self.assertIn("stage_tabs=ttk.Notebook(shell)",self.code)
        self.assertIn("workflow_search.trace_add",self.code)
        self.assertIn("command=original.invoke",self.code)
        self.assertNotIn('columns=ttk.Frame(shell); columns.pack(',self.code)
        self.assertIn('if not matches:',self.code)
        self.assertIn('previous_workflow_stage',self.code)
        self.assertIn('stage_tabs.select(previous_workflow_stage[0])',self.code)
        for short_tab in ('1. Import','2. Model','3. Gravity / NBC',
                          '4. Linear','5. Nonlinear','6. Materials','7. Results'):
            self.assertIn(short_tab,self.code)

    def test_opensees_studio_launch_is_independent_of_etabs_selection(self):
        self.assertIn('existing.add_cascade(label="OpenSees Studio", menu=studio_menu)', self.code)
        method = next(node for node in ast.walk(self.tree)
                      if isinstance(node, ast.FunctionDef) and node.name == "_open_opensees_studio")
        picker = Mock()
        messages = Mock()
        studio = Mock()
        studio.PROJECT_FILE_TYPES = [("OpenSees Studio projects", "*.osmodel *.ospj")]
        app = Mock(spec=["root"])
        app.root = Mock()
        namespace = {"filedialog": picker, "messagebox": messages, "os": os}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(SRC), "exec"), namespace)
        open_studio = namespace[method.name]

        with patch.dict(sys.modules, {"components.ui.opensees_studio": studio}):
            picker.askopenfilename.return_value = ""
            open_studio(app, select_project=True)
            studio.launch.assert_not_called()

            picker.askopenfilename.return_value = "Project folder/Model.ospj"
            worker = studio.launch.return_value
            worker.poll.side_effect = [None, 0]
            open_studio(app, select_project=True)
            studio.launch.assert_called_once_with("Project folder/Model.ospj", edition=None)
            picker.askopenfilename.assert_called_with(
                parent=app.root, title="Select an OpenSees Studio project",
                filetypes=studio.PROJECT_FILE_TYPES,
            )
            app.root.after.call_args.args[1]()
            app.root.after.call_args.args[1]()
            messages.showerror.assert_not_called()

            worker.poll.side_effect = [3]
            open_studio(app, edition="openseespy")
            studio.launch.assert_called_with(None, edition="openseespy")
            with patch.dict(os.environ, {"OPENSEES_STARTUP_LOG": "startup.log"}):
                app.root.after.call_args.args[1]()
            messages.showerror.assert_called_with(
                "OpenSees Studio", "OpenSees Studio exited with code 3.\nStartup log: startup.log",
                parent=app.root,
            )

            studio.launch.side_effect = OSError("Studio is unavailable")
            open_studio(app, edition="tcl")
            studio.launch.assert_called_with(None, edition="tcl")
            messages.showerror.assert_called_with(
                "OpenSees Studio", "Studio is unavailable", parent=app.root,
            )

    def test_opensees_studio_module_uses_selected_export_workflow(self):
        self.assertIn('command=self._open_opensees_studio_module', self.code)
        method = next(node for node in ast.walk(self.tree)
                      if isinstance(node, ast.FunctionDef) and node.name == "_open_opensees_studio_module")
        namespace = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(SRC), "exec"), namespace)
        app = Mock()
        self.assertIs(namespace[method.name](app), app._launch_selected_tool.return_value)
        app._launch_selected_tool.assert_called_once_with("components.ui.opensees_studio_module")

    def test_all_module_audit_and_elastic_shortcuts_reuse_owners(self):
        self.assertIn("command=self._open_all_module_file_audit",self.code)
        self.assertIn("command=self._open_elastic_comparison_settings",self.code)
        self.assertIn('"_all_module_audit_process"',self.code)
        self.assertIn('"--hash-duplicates","--validate-files"',self.code)
        self.assertIn('export_root_for(folder)',self.code)
        self.assertIn('_open_gravity_analysis(require_manifest=True)',self.code)
        self.assertIn('_rebuild_verified_clear_beam(elastic_comparison=True,custom_elastic_settings=True)',self.code)
        self.assertIn('textvariable=self.out,wraplength=980',self.code)

    def test_saved_model_tools_live_in_model_stage_once(self):
        for method in ("_rebuild_complete_export", "_open_assembled_mesh_view"):
            actions = [call for call in self.actions
                       if any(k.arg == "command" and
                              ast.unparse(k.value) == "self." + method
                              for k in call.keywords)]
            self.assertEqual(len(actions), 1, method)
            self.assertIn(ast.unparse(actions[0].args[0]), {"group_1_0", "group_1_1"})
        self.assertIn('command=review_selected_export', self.code)

    def test_explicit_elastic_shortcut_uses_picker_and_requires_bound_gui(self):
        # Execute the actual isolated callback, without loading Tk or native solvers.
        method = next(n for n in ast.walk(self.tree)
                      if isinstance(n, ast.FunctionDef)
                      and n.name == "_open_elastic_comparison_settings")
        namespace = {}
        exec(compile(ast.Module(body=[method], type_ignores=[]),
                     str(SRC), "exec"), namespace)
        controller = Mock()
        action = namespace[method.name]
        gui = Mock()
        controller._open_gravity_analysis.return_value = gui
        action(controller)
        controller._open_gravity_analysis.assert_called_once_with(require_manifest=True)
        gui._rebuild_verified_clear_beam.assert_called_once_with(
            elastic_comparison=True, custom_elastic_settings=True)
        controller.reset_mock()
        controller._open_gravity_analysis.return_value = None
        action(controller)
        controller._open_gravity_analysis.assert_called_once_with(require_manifest=True)
        self.assertEqual(len(controller.mock_calls), 1)

    def test_main_analysis_handoff_uses_selected_folder_and_refuses_failed_binding(self):
        funcs = {n.name: n for n in ast.walk(self.tree) if isinstance(n, ast.FunctionDef)}
        for name in ("_open_nbc105_esm", "_open_modal_audit", "_open_linear_time_history",
                     "_open_nonlinear_time_history"):
            with self.subTest(launcher=name):
                source = ast.get_source_segment(self.code, funcs[name])
                self.assertIn("folder = self._model_review_folder()", source)
                self.assertIn("if folder is None:", source)
        for name, role, window in (
            ("_open_modal_audit", "modal_model_script", "root"),
            ("_open_linear_time_history", "linear_model_script", "win"),
            ("_open_nonlinear_time_history", "nonlinear_model_script", "win"),
        ):
            with self.subTest(launcher=name):
                source = ast.get_source_segment(self.code, funcs[name])
                guard = source.index("if not autoselect_inputs(gui, folder, '" + role + "'):")
                cleanup = source.index("gui." + window + ".destroy()", guard)
                self.assertLess(cleanup, source.index("gui.run()", cleanup))

    def test_esm_launch_uses_application_root_before_an_import_fallback(self):
        from tempfile import TemporaryDirectory

        action=next(node for node in ast.walk(self.tree)
                    if isinstance(node,ast.FunctionDef) and node.name=='_open_nbc105_esm')
        with TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            launcher=root/'OpenSees_Earthquake_Analysis_NBC105_V111.py'
            launcher.touch()
            start=Mock()
            environment={'__file__':str(SRC),'Path':Path,'sys':sys,'os':__import__('os'),
                         'subprocess':Mock(Popen=start),'messagebox':Mock()}
            exec(compile(ast.Module(body=[action],type_ignores=[]),str(SRC),'exec'),environment)
            app=Mock()
            app._model_review_folder.return_value=str(root/'Model_Source')
            with patch('components.shared.repository_paths.runtime_repo_root',return_value=root):
                environment[action.name](app)
            self.assertEqual(start.call_args.args[0],[sys.executable,str(launcher),str(root/'Model_Source')])
            self.assertEqual(start.call_args.kwargs['cwd'],str(root))

    def test_log_keeps_copy_and_two_axes_of_scrolling(self):
        for item in ('orient="vertical",command=self.logbox.yview',
                     'orient="horizontal",command=self.logbox.xview',
                     'xscrollcommand=sx.set','yscrollcommand=sb.set',
                     'text="Copy log"','text="Scroll to start"',
                     'text="Scroll to latest"'):
            self.assertIn(item,self.code)

    def test_source_export_commands_untouched(self):
        for snippet in ("command=self._run)",
                        "command=self._rebuild_complete_export)",
                        "command=self._browse_file)",
                        "command=self._browse_dir)",
                        "variable=self.include_live"):
            self.assertIn(snippet,self.code)
        self.assertIn("ETABS is closed without saving",self.code)

    def test_stage_14_standalone_enters_the_existing_gui_loop(self):
        from components.linear_time_history import runner_and_gui

        window = Mock()
        with patch.object(runner_and_gui.sys, "argv", ["24_LINEAR_TIME_HISTORY.py"]), \
             patch.object(runner_and_gui, "LinearTimeHistoryGUI", return_value=window) as gui:
            runner_and_gui.main()
        gui.assert_called_once_with()
        window.win.protocol.assert_called_once_with("WM_DELETE_WINDOW", window._close_standalone)
        window.win.mainloop.assert_called_once_with()

    def test_stage_14_close_keeps_window_alive_until_worker_finalizes(self):
        from components.linear_time_history.runner_and_gui import LinearTimeHistoryGUI

        gui = object.__new__(LinearTimeHistoryGUI)
        gui.win = Mock()
        gui.running = True
        process = Mock()
        process.poll.return_value = None
        gui.case_board = {"process": process, "cancelled": False}
        gui._close_standalone()
        process.terminate.assert_called_once_with()
        self.assertTrue(gui.case_board["cancelled"])
        gui.win.destroy.assert_not_called()

        gui.running = False
        delay, finish = gui.win.after.call_args.args
        self.assertGreater(delay, 0)
        finish()
        gui.win.destroy.assert_called_once_with()

    def test_native_wall_probe_cli_resolves_imports_without_pythonpath(self):
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools" / "run_native_wall_probes.py"), "--help"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--execute", result.stdout)


class LauncherPaths(unittest.TestCase):
    """Exercise Tk event handling with a tiny saved case and no analysis workers."""

    def test_independent_paths_and_late_selection(self):
        try:
            import tkinter as tk
            from tkinter import ttk, messagebox
            root = tk.Tk()
        except (ImportError, RuntimeError) as exc:
            self.skipTest(str(exc))
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.withdraw()
        from hashlib import sha256
        from types import SimpleNamespace
        import ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA as gui
        from components.ui import opensees_studio_run_all as runs
        from components.model.outrigger_layout import CONFIG, MODEL

        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)

        callbacks = {}

        def selector(parent, select, **kwargs):
            callbacks.update(select=select, **kwargs)
            return ttk.Frame(parent)

        errors = []
        root.report_callback_exception = lambda kind, exc, tb: errors.append(exc)
        with TemporaryDirectory() as temp, patch.dict(os.environ, {"OPENSEES_PROJECT_FOLDER": temp}), \
                patch.object(runs, "layout_bar", side_effect=selector), \
                patch.object(runs, "open_run_all") as launch, \
                patch.object(messagebox, "showwarning") as warning, patch.object(messagebox, "showerror") as error:
            folder = Path(temp).resolve() / "M2"
            folder.mkdir()
            for name in (CONFIG, MODEL):
                (folder / name).write_bytes(b"{}")
            digest = sha256(b"{}").hexdigest()
            case = SimpleNamespace(root=folder, model_sha256=digest, config_sha256=digest)
            app = gui.App(root)
            root.update()
            paths, stages = [w for w in walk(root) if isinstance(w, ttk.Notebook)]
            app.edb.set("original.edb")
            app.expected_cap.set("25")
            app.expected_outrigger.set("13")

            def switch(index):
                paths.select(index)
                root.update()
                self.assertEqual(errors, [])
                self.assertEqual(app._direct_mode, bool(index))

            switch(1)
            self.assertFalse(app.out.get())
            self.assertFalse(stages.winfo_manager())
            callbacks["on_load"](True)
            switch(0)
            callbacks["select"](case)
            launch.assert_not_called()
            self.assertEqual(app.out.get(), temp)
            switch(1)
            self.assertEqual(app._model_review_folder(), str(folder))
            self.assertEqual(stages.tab(0, "state"), "hidden")
            callbacks["select"](case)
            launch.assert_called_once_with(root, case, single=True, linear=False)
            callbacks["checks"](case)
            launch.assert_called_with(root, case, single=False, linear=True)
            app._run()
            warning.assert_called_once()
            error.assert_not_called()
            (folder / CONFIG).write_bytes(b"changed")
            self.assertIsNone(app._model_review_folder())
            error.assert_called_once()
            switch(0)
            self.assertEqual(stages.tab(0, "state"), "normal")
            self.assertEqual((app.edb.get(), app.out.get(), app.expected_cap.get(),
                              app.expected_outrigger.get()), ("original.edb", temp, "25", "13"))
            edb = folder.parent / "source.edb"
            edb.touch()
            app.edb.set(str(edb))
            app.out.set(str(folder))
            app._run()
            self.assertEqual(error.call_args.args[0], "Saved OpenSees layout")


if __name__=="__main__":
    unittest.main()
