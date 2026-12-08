"""Exercise real display callbacks with actual PNG I/O and a controlled Tk boundary."""
import ast
import datetime
import inspect
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image
from components.validation import material_catalog, parameter_gui


def callback(launcher, name, scope):
    tree = ast.parse(textwrap.dedent(inspect.getsource(launcher)))
    nodes = [node for node in ast.walk(tree)
             if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(nodes) != 1:
        raise AssertionError("Expected a unique production callback: " + name)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<production callback>", "exec"), scope)
    return scope[name]


class MaterialResultDisplayTests(unittest.TestCase):
    def test_catalog_export_failure_preserves_last_output_and_skips_native_run(self):
        from components.inputs.output_contract import safe_component

        previous = Path('prior-bundle')
        state = {'card': {'profile_id': 'Official_Concrete01'}, 'out': previous, 'busy': False}
        status, button = Mock(), Mock()
        export_bundle = Mock(side_effect=OSError('fixture disk failure'))
        scope = dict(state=state, status=status, runbutton=button, base=Path('material-lab'),
                     datetime=datetime, export_bundle=export_bundle,
                     safe_component=safe_component, threading=Mock())
        callback(material_catalog.launch, 'export', scope)
        run = callback(material_catalog.launch, 'run', scope)
        run()
        export_bundle.assert_called_once()
        self.assertEqual(state['out'], previous)
        self.assertFalse(state['busy'])
        button.configure.assert_not_called()
        scope['threading'].Thread.assert_not_called()
        self.assertIn('EXPORT FAILED: fixture disk failure', status.set.call_args.args[0])

    def test_missing_or_corrupt_png_retains_previous_result(self):
        for scenario in ("missing", "corrupt", "valid"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as td:
                path = Path(td)
                if scenario == "corrupt":
                    (path / "response.png").write_text("not a PNG", encoding="utf8")
                elif scenario == "valid":
                    Image.new("RGB", (4, 4)).save(path / "response.png")
                old_graph = Mock()
                graph = Mock()
                graph.winfo_children.return_value = [old_graph]
                panel = dict(graph=graph, state=Mock(), tabs=Mock(), latest=path / "previous")
                scope = dict(panel=panel, ttk=SimpleNamespace(Label=Mock(return_value=Mock())))
                display = callback(parameter_gui.launch, "display", scope)
                with patch("PIL.ImageTk.PhotoImage", return_value=object()):
                    result = display(path, panel)
                status = panel["state"].set.call_args.args[0]
                if scenario == "valid":
                    self.assertIs(result, True)
                    self.assertEqual(panel["latest"], path)
                    old_graph.destroy.assert_called_once()
                    self.assertTrue(status.startswith("Completed"))
                else:
                    self.assertIs(result, False)
                    self.assertEqual(panel["latest"], path / "previous")
                    old_graph.destroy.assert_not_called()
                    self.assertIn("RESULT DISPLAY FAILED", status)
                    self.assertIn(str(path / "previous"), status)

    def test_catalog_reports_display_failure_without_false_completion(self):
        for displayed in (False, True):
            with self.subTest(displayed=displayed):
                fake = ModuleType("components.validation.parameter_gui")
                fake.launch = lambda *a, **kw: SimpleNamespace(
                    _parameter_panels={"Concrete01": {"display": Mock(return_value=displayed)}})
                state, status, button = {"busy": True}, Mock(), Mock()
                scope = dict(state=state, status=status, runbutton=button,
                             proc=SimpleNamespace(returncode=0), out=Path("example"),
                             win=None, folder=None, used_card={"model": "Concrete01"})
                done = callback(material_catalog.launch, "done", scope)
                with patch.dict(sys.modules, {"components.validation.parameter_gui": fake}):
                    done()
                self.assertFalse(state["busy"])
                self.assertEqual(button.configure.call_args.kwargs["state"], "normal")
                self.assertTrue(status.set.call_args.args[0].startswith(
                    "COMPLETED" if displayed else "RESULT DISPLAY FAILED"))


class MaterialRunCompletionTests(unittest.TestCase):
    def test_run_remains_busy_until_ui_completion_and_recovers_errors(self):
        import datetime
        import json
        import os
        import subprocess

        for scenario in ("success", "exit", "display", "start"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                callbacks, starts = [], []
                panel = dict(busy=False, model="Concrete01", edit=Mock(),
                             state=Mock(), tabs=Mock(), log=Mock())
                panel["edit"].get.return_value = '{"model":"Concrete01"}'

                def display(path, p):
                    if scenario == "display":
                        raise RuntimeError("viewer broken")
                    p["state"].set("Completed")
                    return True

                def thread(target, daemon):
                    def start():
                        starts.append(1)
                        if scenario == "start":
                            raise RuntimeError("thread start failed")
                        target()
                    return SimpleNamespace(start=start)

                def popen(args, **kwargs):
                    # Run a real minimal child; no structural-solver claim.
                    code = 2 if scenario == "exit" else 0
                    proc = subprocess.Popen([sys.executable, "-c",
                                             f"raise SystemExit({code})"], **kwargs)
                    self.addCleanup(proc.stdout.close)
                    return proc

                scope = dict(panel=panel, Path=Path, json=json, datetime=datetime,
                             out=SimpleNamespace(get=lambda: td), messagebox=Mock(),
                             win=SimpleNamespace(after=lambda ms, cb: callbacks.append(cb)),
                             threading=SimpleNamespace(Thread=thread),
                             subprocess=SimpleNamespace(Popen=popen, PIPE=subprocess.PIPE,
                                                        STDOUT=subprocess.STDOUT),
                             sys=sys, os=os, ROOT=root, display=display)
                fake = ModuleType("components.validation.parameter_studies")
                fake.check = lambda data: None
                run = callback(parameter_gui.launch, "run", scope)
                with patch.dict(sys.modules, {"components.validation.parameter_studies": fake}):
                    run()
                    if scenario != "start":
                        self.assertTrue(panel["busy"], "Busy released before UI completion")
                        run()
                        self.assertEqual(len(starts), 1)
                        for done in callbacks:
                            done()
                    self.assertFalse(panel["busy"])
                    status = panel["state"].set.call_args.args[0]
                    self.assertIn("Completed" if scenario == "success" else "FAILED", status)



class MaterialWorkerCleanupTests(unittest.TestCase):
    def test_child_lifecycle(self):
        import os
        import subprocess
        for scenario in ('success', 'exit', 'log_open', 'delivery'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as td:
                path = Path(td)
                processes, callbacks, completions = [], [], []
                rejected = False
                if scenario == 'log_open':
                    (path / 'run.log').mkdir()

                def popen(args, **kwargs):
                    program = ("import time; print('sample', flush=True); time.sleep(20)"
                               if scenario == 'delivery' else
                               f"print('sample'); raise SystemExit({2 if scenario == 'exit' else 0})")
                    proc = subprocess.Popen([sys.executable, '-u', '-c', program], **kwargs)
                    processes.append(proc)
                    return proc

                def after(ms, cb):
                    nonlocal rejected
                    if scenario == 'delivery' and not rejected:
                        rejected = True
                        raise RuntimeError('delivery rejected')
                    callbacks.append(cb)

                scope = dict(subprocess=SimpleNamespace(
                    Popen=popen, PIPE=subprocess.PIPE, STDOUT=subprocess.STDOUT,
                    TimeoutExpired=subprocess.TimeoutExpired),
                    sys=sys, os=os, cfg=path / 'input.json', path=path, ROOT=path,
                    p={'log': Mock()}, win=SimpleNamespace(after=after),
                    finish=lambda error=None: completions.append(error))
                worker = callback(parameter_gui.launch, "worker", scope)
                try:
                    worker()
                    for cb in callbacks:
                        cb()
                    self.assertEqual(len(completions), 1)
                    if scenario == 'log_open':
                        self.assertFalse(processes, 'child launched before log opened')
                    else:
                        self.assertEqual(len(processes), 1)
                        self.assertIsNotNone(processes[0].poll(), 'child still running')
                        self.assertTrue(processes[0].stdout.closed, 'stdout left open')
                    if scenario == 'success':
                        self.assertIsNone(completions[0])
                    else:
                        self.assertIsInstance(completions[0], str)
                finally:
                    for proc in processes:
                        if proc.poll() is None:
                            proc.kill()
                            proc.wait()
                        proc.stdout.close()



if __name__ == "__main__":
    unittest.main()
