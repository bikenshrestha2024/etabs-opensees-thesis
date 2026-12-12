"""Check OpenSees Studio process startup without a desktop or ETABS case."""

import json
import importlib
from pathlib import Path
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


def test_assembled_case_dispatch_pins_source_and_model(monkeypatch, tmp_path):
    source = tmp_path / "Studio source"
    app = source / "app"
    app.mkdir(parents=True)
    (app / "main.py").touch()
    (app / "viewport.py").touch()
    export = tmp_path / "Building & variants"
    monkeypatch.setenv("OPENSEES_STUDIO_ROOT", str(source))
    monkeypatch.setenv("OPENSEES_STUDIO_PYTHON", sys.executable)
    monkeypatch.setenv("PYTHONPATH", "workbench-path")
    monkeypatch.setenv("PYTHONHOME", "workbench-python")
    digest = "a" * 64

    with patch.object(studio.subprocess, "Popen") as popen:
        assert studio.launch_case_view(export, expected_model_sha256=digest) is popen.return_value

    assert popen.call_args.args == ([
        sys.executable, "-m", "components.ui.opensees_studio_view", "--export", str(export),
        "--thesis-python", sys.executable, "--model-sha256", digest,
    ],)
    assert popen.call_args.kwargs["cwd"] == source
    env = popen.call_args.kwargs["env"]
    assert env["PYTHONPATH"] == str(Path(studio.__file__).resolve().parents[2])
    assert "PYTHONHOME" not in env


def test_assembled_case_requires_studio_source(monkeypatch, tmp_path):
    executable = tmp_path / "Studio.exe"
    executable.touch()
    monkeypatch.setenv("OPENSEES_STUDIO_EXE", str(executable))
    with patch.object(studio.subprocess, "Popen") as popen:
        with pytest.raises(ValueError, match="OPENSEES_STUDIO_ROOT"):
            studio.launch_case_view(tmp_path)
        popen.assert_not_called()


def test_portable_studio_preferences_and_project_handoff(monkeypatch, tmp_path):
    local_data = tmp_path / "App data"
    install = tmp_path / "Portable Studio with spaces"
    (install / "_internal" / "opensees_studio" / "data").mkdir(parents=True)
    exe = install / "OpenSeesStudio.exe"
    exe.touch()
    project = tmp_path / "review.osmodel"
    project.touch()
    monkeypatch.setenv("LOCALAPPDATA", str(local_data))

    studio.configure_executable(install)
    assert studio.uses_portable_project()
    with patch.object(studio.subprocess, "Popen") as popen:
        studio.launch(project)
        assert popen.call_args.args == ([str(exe)],)
        assert popen.call_args.kwargs["cwd"] == install


def test_portable_project_contains_saved_connectivity_and_no_solver_inputs(tmp_path):
    from types import SimpleNamespace

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, payload={
        "nodes": {"1": [0, 0, 0], "2": [3, 0, 0], "3": [3, 4, 0], "4": [0, 4, 0]},
        "supports": {"1": [1] * 6},
        "frames": [{"nodes": [1, 2], "category": "BEAM"}],
        "shells": [{"nodes": [1, 2, 3, 4], "category": "FLOOR"}],
        "diaphragms": [{"master_tag": 10, "master_xyz": [2, 2, 0], "slave_node_tags": [2, 3, 4]}],
    })
    path = studio.write_portable_case_project(case)
    project = json.loads(path.read_text(encoding="utf-8"))
    assert path.parent == tmp_path / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
    assert path.suffix == ".osmodel"
    assert case.model_sha256 in project["meta"]["description"]
    assert project["nodes"][0]["restraint"] == [True] * 6
    assert project["nodes"][1]["coords"] == [3, 0, 0]
    assert [element["nodes"] for element in project["elements"]] == [[1, 2], [1, 2, 3, 4]]
    assert project["diaphragms"][0]["retained_node"] == 10
    assert not (project["materials"] or project["sections"] or project["analyses"])


def test_numbered_launcher_passes_bound_case_to_standalone_workbench(tmp_path):
    launcher = importlib.import_module("37_OPENSEES_STUDIO")
    with patch("components.ui.opensees_studio_module.launch") as launch:
        digest = "b" * 64
        assert launcher.main(["--export", str(tmp_path), "--model-sha256", digest]) == 0
        launch.assert_called_once_with(folder=str(tmp_path), expected_model_sha256=digest)
        with pytest.raises(SystemExit):
            launcher.main(["--model-sha256", digest])
        assert launch.call_count == 1
        assert launcher.main(["--export", str(tmp_path), "--model-sha256", digest, "--operations"]) == 0
        launch.assert_called_with(folder=str(tmp_path), expected_model_sha256=digest, show_operations=True)
