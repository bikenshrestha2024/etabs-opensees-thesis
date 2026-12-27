"""Exercise the Studio prompt with a fake Tk button and a simulated Windows utility."""
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.ui import studio_hibernate as power


@pytest.fixture(autouse=True)
def blocked(monkeypatch):
    # No test can dispatch even if it accidentally reaches the confirmation branch.
    run = Mock()
    monkeypatch.setattr(power, "subprocess", SimpleNamespace(
        run=run, CREATE_NO_WINDOW=123, CalledProcessError=subprocess.CalledProcessError))
    return run


@pytest.fixture
def gui(monkeypatch, tmp_path, blocked):
    parent = Mock()
    button = Mock()
    button.winfo_viewable.return_value = True
    factory = Mock(return_value=button)
    dialog = Mock(NO="no", WARNING="warning")
    dialog.askyesno.return_value = False
    monkeypatch.setitem(sys.modules, "tkinter", SimpleNamespace(ttk=SimpleNamespace(Button=factory), messagebox=dialog))
    exe = tmp_path / "shutdown.exe"
    available = Mock(return_value=exe)
    monkeypatch.setattr(power, "_hibernate_exe", available)

    def create():
        assert power.add_hibernate_button(parent) is button
        assert not button.pack.called and not dialog.askyesno.called and not blocked.called
        return factory.call_args.kwargs

    return SimpleNamespace(create=create, dialog=dialog, button=button, parent=parent,
                           available=available, exe=exe, run=blocked)


def test_unavailable_only_explains(gui):
    gui.available.return_value = None
    props = gui.create()
    assert "unavailable" in props["text"]
    props["command"]()
    assert gui.dialog.showinfo.called and not gui.dialog.askyesno.called and not gui.run.called


@pytest.mark.parametrize("answer", [False, None, "yes"])
def test_default_no_and_explicit_confirmation_required(gui, answer):
    gui.dialog.askyesno.return_value = answer
    props = gui.create()
    props["command"]()
    prompt = gui.dialog.askyesno.call_args
    assert prompt.kwargs["default"] == "no"
    assert prompt.kwargs["parent"] is gui.parent.winfo_toplevel.return_value
    assert "Save your work" in prompt.args[1] and "restart" in prompt.args[1]
    assert not gui.run.called


@pytest.mark.parametrize("visible", [(False,), (True, False)])
def test_hidden_button_never_requests_hibernation(gui, visible):
    gui.button.winfo_viewable.side_effect = visible
    gui.dialog.askyesno.return_value = True
    gui.create()["command"]()
    assert not gui.run.called


def test_support_disappears_during_prompt(gui):
    gui.available.side_effect = (gui.exe, gui.exe, None)
    gui.dialog.askyesno.return_value = True
    gui.create()["command"]()
    assert gui.dialog.showwarning.called and not gui.run.called


def test_only_hibernate_after_visible_confirmation(gui):
    gui.dialog.askyesno.return_value = True
    props = gui.create()
    assert props["text"].startswith("Hibernate PC")
    props["command"]()
    gui.dialog.askyesno.assert_called_once()
    gui.run.assert_called_once_with([str(gui.exe), "/h"], check=True, creationflags=123)


@pytest.mark.parametrize("error", [OSError("denied"), subprocess.CalledProcessError(1, "mock")])
def test_windows_refusal_is_reported_and_never_retried(gui, error):
    gui.dialog.askyesno.return_value = True
    gui.run.side_effect = error
    gui.create()["command"]()
    assert gui.dialog.showerror.called and gui.run.call_count == 1


def test_unsupported_platform_or_missing_api(monkeypatch):
    monkeypatch.setattr(power, "sys", SimpleNamespace(platform="linux"))
    assert power._hibernate_exe() is None
    monkeypatch.setattr(power, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(power, "ctypes", SimpleNamespace())
    assert power._hibernate_exe() is None
