"""Headless launcher routing only; no Tk rendering or solver execution."""
import runpy
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest
from components.shared.workflow_registry import resolve_launcher

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('name', ['15_BUILDING_NONLINEAR_TRIAL.py', '17_BUILDING_FULL_NONLINEAR.py'])
@pytest.mark.parametrize('selection', ['', 'chosen-current-export'])
def test_nltha_launcher_requires_selected_export(monkeypatch, name, selection):
    root, body, window = Mock(), Mock(spec=['winfo_toplevel']), Mock()
    body.winfo_toplevel.return_value = window
    tk = ModuleType('tkinter')
    tk.Tk = Mock(return_value=root)
    tk.filedialog = ModuleType('tkinter.filedialog')
    tk.filedialog.askdirectory = Mock(return_value=selection)
    facade = ModuleType('OpenSees_Building_Exploratory_GUI_V138')
    facade.launch = Mock(return_value=body)
    monkeypatch.setitem(sys.modules, 'tkinter', tk)
    monkeypatch.setitem(sys.modules, 'tkinter.filedialog', tk.filedialog)
    monkeypatch.setitem(sys.modules, facade.__name__, facade)
    # Also intercept the old Stage 17 direct-module route.
    owner = ModuleType('components.ui.building_exploratory_gui')
    owner.launch = facade.launch
    monkeypatch.setitem(sys.modules, owner.__name__, owner)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    runpy.run_path(str(ROOT / resolve_launcher(name)), run_name='__main__')
    tk.filedialog.askdirectory.assert_called_once()
    if selection:
        facade.launch.assert_called_once_with(root, selection)
        window.protocol.assert_called_once_with('WM_DELETE_WINDOW', root.destroy)
        root.mainloop.assert_called_once()
    else:
        facade.launch.assert_not_called()
        root.mainloop.assert_not_called()
        root.destroy.assert_called_once()
