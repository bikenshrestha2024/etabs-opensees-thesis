"""Exercise real display callbacks with actual PNG I/O and a controlled Tk boundary."""
import ast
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


if __name__ == "__main__":
    unittest.main()
