"""Check OpenSees Studio process startup without a desktop or ETABS case."""

import json
import sys
from unittest.mock import patch

import pytest

from components.ui import opensees_studio as studio


@pytest.fixture(autouse=True)
def clear_studio_configuration(monkeypatch):
    for variable in ("OPENSEES_STUDIO_EXE", "OPENSEES_STUDIO_ROOT",
                     "OPENSEES_STUDIO_PYTHON", "LOCALAPPDATA"):
        monkeypatch.delenv(variable, raising=False)


def test_source_launch_opens_absolute_project_in_separate_python(monkeypatch, tmp_path):
    source = tmp_path / "Studio source"
    app = source / "app"
    app.mkdir(parents=True)
    (app / "main.py").write_text(
        "import json, os, sys\n"
        "from pathlib import Path\n"
        "Path('receipt.json').write_text(json.dumps({\n"
        "    'args': sys.argv[1:], 'pythonpath': os.environ.get('PYTHONPATH'),\n"
        "    'pythonhome': os.environ.get('PYTHONHOME'),\n"
        "}))\n"
        "raise SystemExit(7)\n",
        encoding="utf-8",
    )
    project = tmp_path / "frame & core.OSPJ"
    project.write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENSEES_STUDIO_ROOT", str(source))
    monkeypatch.setenv("OPENSEES_STUDIO_PYTHON", sys.executable)
    monkeypatch.setenv("PYTHONPATH", "workbench-path")
    monkeypatch.setenv("PYTHONHOME", "workbench-python")

    assert studio.main([project.name]) == 7
    receipt = json.loads((source / "receipt.json").read_text(encoding="utf-8"))
    assert receipt == {"args": ["--open", str(project)], "pythonpath": None, "pythonhome": None}
    assert project.read_text(encoding="utf-8") == "{}"


def test_windows_default_and_explicit_executable(monkeypatch, tmp_path):
    default = tmp_path / "Programs" / "OpenSees Studio" / "OpenSeesStudio.exe"
    default.parent.mkdir(parents=True)
    default.touch()
    monkeypatch.setattr(studio.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    explicit = tmp_path / "Custom Studio.exe"
    explicit.touch()

    with patch.object(studio.subprocess, "Popen") as popen:
        assert studio.launch() is popen.return_value
        assert popen.call_args.args == ([str(default)],)
        assert popen.call_args.kwargs["cwd"] == default.parent

        monkeypatch.setenv("OPENSEES_STUDIO_EXE", str(explicit))
        studio.launch()
        assert popen.call_args.args == ([str(explicit)],)
        assert popen.call_args.kwargs["cwd"] == explicit.parent


@pytest.mark.parametrize("filename", ["thesis.json", "model.tcl", "missing.ospj"])
def test_invalid_project_is_rejected_before_spawn(tmp_path, filename):
    project = tmp_path / filename
    if project.suffix != ".ospj":
        project.touch()
    with patch.object(studio.subprocess, "Popen") as popen:
        with pytest.raises((ValueError, FileNotFoundError), match="project"):
            studio.launch(project)
        popen.assert_not_called()


def test_absent_incomplete_and_conflicting_setup(monkeypatch, tmp_path):
    with pytest.raises(FileNotFoundError, match="OPENSEES_STUDIO_EXE"):
        studio.launch()
    monkeypatch.setenv("OPENSEES_STUDIO_ROOT", str(tmp_path))
    with pytest.raises(ValueError, match="OPENSEES_STUDIO_PYTHON"):
        studio.launch()
    monkeypatch.setenv("OPENSEES_STUDIO_PYTHON", sys.executable)
    with pytest.raises(FileNotFoundError, match="app.main"):
        studio.launch()
    monkeypatch.setenv("OPENSEES_STUDIO_EXE", str(tmp_path / "Studio.exe"))
    with pytest.raises(ValueError, match="OPENSEES_STUDIO_EXE"):
        studio.launch()
