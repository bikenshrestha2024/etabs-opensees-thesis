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
                     "OPENSEES_STUDIO_PYTHON", "OPENSEES_STUDIO_PY_EXE",
                     "OPENSEES_STUDIO_TCL_EXE", "LOCALAPPDATA"):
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
        "    'backend': os.environ.get('MPLBACKEND'),\n"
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
    monkeypatch.setenv("MPLBACKEND", "module://matplotlib_inline.backend_inline")

    assert studio.main([project.name]) == 7
    receipt = json.loads((source / "receipt.json").read_text(encoding="utf-8"))
    assert receipt == {"args": ["--open", str(project)], "pythonpath": None, "pythonhome": None, "backend": None}
    assert studio.os.environ["MPLBACKEND"] == "module://matplotlib_inline.backend_inline"
    assert project.read_text(encoding="utf-8") == "{}"


def test_native_source_launch_preserves_edition_and_case_binding(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "preferences"))
    monkeypatch.setenv("MPLBACKEND", "module://matplotlib_inline.backend_inline")
    source = tmp_path / "Tcl Studio source"
    (source / "app").mkdir(parents=True)
    (source / "app" / "mainwindow.py").touch()
    project = tmp_path / "Studio case.ospj"
    case = SimpleNamespace(root=tmp_path / "ETABS export", model_sha256="a" * 64)

    assert studio.launch_native_review(project, case, "tcl") is None
    assert studio.configure_native_source(source, edition="tcl") == source
    assert studio.native_studio_source("openseespy") is None
    with patch.object(studio.subprocess, "Popen") as popen:
        process, log = studio.launch_native_review(project, case, "tcl")
    assert process is popen.return_value
    assert log.name.endswith(".native-studio.log")
    assert popen.call_args.args[0][1:] == [
        "-m", "components.ui.opensees_studio_native", "--edition", "tcl",
        "--source", str(source), "--project", str(project), "--export", str(case.root),
        "--model-sha256", case.model_sha256,
    ]
    assert "MPLBACKEND" not in popen.call_args.kwargs["env"]
    with patch.object(studio.subprocess, "Popen"):
        _, second_log = studio.launch_native_review(project, case, "tcl")
    assert second_log != log and second_log.is_file()


@pytest.mark.parametrize("suffix, edition", [(".osmodel", "openseespy"), (".ospj", "tcl")])
def test_named_studio_project_cli_reopens_the_bound_source(
    tmp_path, monkeypatch, suffix, edition,
):
    from hashlib import sha256
    from types import SimpleNamespace

    from components.ui import opensees_studio_case

    project = tmp_path / ("Review" + suffix)
    project.write_bytes(b"{}")
    case = SimpleNamespace(root=tmp_path / "export", model_sha256="a" * 64,
                           config_sha256="b" * 64, source_edb_sha256="c" * 64)
    bind = dict(linked_export=str(case.root), model_sha256=case.model_sha256,
                linked_config_sha256=case.config_sha256,
                linked_source_edb_sha256=case.source_edb_sha256,
                studio_project_sha256=sha256(project.read_bytes()).hexdigest())
    project.with_suffix(".materials.json").write_text(json.dumps(bind), encoding="utf-8")
    monkeypatch.setattr(opensees_studio_case, "load_case", lambda folder: case)
    with patch.object(studio, "launch_native_review", return_value=(object(), tmp_path / "studio.log")) as linked, \
         patch.object(studio, "launch") as stock:
        assert studio.main([str(project), "--detach"]) == 0
        linked.assert_called_once_with(project, case, edition)
        stock.assert_not_called()
        case.config_sha256 = "d" * 64
        assert studio.main([str(project), "--detach"]) == 1
        assert linked.call_count == 1
        stock.assert_not_called()


def test_native_panel_refuses_an_edited_project_copy(tmp_path, monkeypatch):
    from hashlib import sha256
    from types import SimpleNamespace

    from components.ui import opensees_studio_native as native

    case = SimpleNamespace(model_sha256="a" * 64)
    monkeypatch.setattr(native, "load_case", lambda _: case)
    project = tmp_path / "Review.osmodel"
    project.write_bytes(b"{}")
    project.with_suffix(".materials.json").write_text(json.dumps({
        "model_sha256": case.model_sha256,
        "studio_project_sha256": sha256(project.read_bytes()).hexdigest(),
    }), encoding="utf-8")
    args = SimpleNamespace(project=project, export=tmp_path, model_sha256=case.model_sha256)

    assert native._load_link(args) == (case, project)
    project.write_bytes(b'{"edited":true}')
    with pytest.raises(ValueError, match="do not match"):
        native._load_link(args)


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


def test_outer_portable_folder_and_historical_preference(monkeypatch, tmp_path):
    archive = tmp_path / "extracted archive"
    portable = archive / "OpenSeesStudio"
    (portable / "_internal" / "opensees_studio" / "data").mkdir(parents=True)
    executable = portable / "OpenSees Studio.exe"
    executable.touch()
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    historical = tmp_path / "ETABSOpenSeesThesis" / "studio-executable.txt"
    historical.parent.mkdir()
    historical.write_text(str(executable), encoding="utf-8")

    assert studio.case_project_suffix() == ".osmodel"
    assert studio.configure_executable(archive, edition="openseespy") == executable
    with patch.object(studio.subprocess, "Popen") as popen:
        studio.launch()
        assert popen.call_args.args[0] == [str(executable)]


def test_moved_studio_saved_location_falls_back_but_explicit_override_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(studio.sys, "platform", "win32")
    default = tmp_path / "Programs" / "OpenSees Studio" / "OpenSeesStudio.exe"
    (default.parent / "mcp").mkdir(parents=True)
    default.touch()
    (default.parent / "mcp" / "OpenSeesStudioMCP.exe").touch()
    stale = tmp_path / "removed" / "OpenSeesStudio.exe"
    preference = tmp_path / "ETABS_OpenSees" / "studio-openseespy-executable.txt"
    preference.parent.mkdir()
    preference.write_text(str(stale), encoding="utf-8")

    assert studio.case_project_suffix() == ".ospj"
    monkeypatch.setenv("OPENSEES_STUDIO_PY_EXE", str(stale))
    with pytest.raises(FileNotFoundError, match="configured executable"):
        studio.case_project_suffix()


def test_named_studios_coexist_and_route_existing_projects_by_format(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    portable, installed = tmp_path / "ogunc", tmp_path / "sumonrh"
    (portable / "_internal" / "opensees_studio" / "data").mkdir(parents=True)
    (installed / "mcp").mkdir(parents=True)
    (installed / "mcp" / "OpenSeesStudioMCP.exe").touch()
    for root in portable, installed:
        (root / "OpenSeesStudio.exe").touch()
    monkeypatch.setenv("OPENSEES_STUDIO_EXE", str(installed / "OpenSeesStudio.exe"))
    studio.configure_executable(installed, edition="tcl")
    studio.configure_executable(portable, edition="openseespy")
    with pytest.raises(ValueError, match="OpenSeesPy"):
        studio.configure_executable(installed, edition="openseespy")
    assert studio.case_project_suffix() == ".osmodel"
    assert studio.case_project_suffix("tcl") == ".ospj"
    ospj, osmodel = tmp_path / "frame.ospj", tmp_path / "frame.osmodel"
    ospj.touch()
    osmodel.touch()
    with patch.object(studio.subprocess, "Popen") as popen:
        studio.launch()
        assert popen.call_args.args[0] == [str(portable / "OpenSeesStudio.exe")]
        studio.launch(ospj)
        assert popen.call_args.args[0] == [str(installed / "OpenSeesStudio.exe"), "--open", str(ospj)]
        studio.launch(osmodel)
        assert popen.call_args.args[0] == [str(portable / "OpenSeesStudio.exe")]
        with pytest.raises(ValueError, match="opens"):
            studio.launch(osmodel, edition="tcl")


def test_portable_project_contains_saved_connectivity_and_literature_materials(tmp_path):
    from types import SimpleNamespace

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, payload={
        "nodes": {"1": [0, 0, 0], "2": [3, 0, 0], "3": [3, 4, 0], "4": [0, 4, 0]},
        "supports": {"1": [1] * 6},
        "frames": [{"nodes": [1, 2], "category": "BEAM", "basis": [[1, 0, 0], [0, 0, 1], [0, -1, 0]],
                    "properties": {"A": .48, "Iy": .0256, "Iz": .0144, "J": .031}}],
        "shells": [{"nodes": [1, 2, 3, 4], "category": "FLOOR", "properties": {"thickness": .15}}],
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
    assert project["elements"][0]["local_axis_angle"] == pytest.approx(90)
    assert project["diaphragms"][0]["retained_node"] == 10
    assert project["analyses"] == [] and project["auto_mesh_frames"] is False
    assert project["sections"][0]["A"] == pytest.approx(.48)
    assert project["sections"][1]["h"] == pytest.approx(.15)
    assert any(card["type"] == "Concrete01" for card in project["materials"])
    assert any(card["type"] == "Steel02" and card["Fy"] == 300000 for card in project["materials"])
    assert path.with_suffix(".materials.py").is_file()
    audit = json.loads(path.with_suffix(".materials.json").read_text(encoding="utf-8"))
    assert audit["studio_edition"] == "ogunc"
    assert audit["studio_units"] == "kN, m, tonne, s"


def test_installed_studio_project_assigns_literature_materials_and_exports_fiber_templates(tmp_path):
    from types import SimpleNamespace
    from components.nonlinear_time_history.material_source_sets import peer_single_source
    from components.ui.opensees_studio_project import write_installed_case_project

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, payload={
        "nodes": {"1": [0, 0, 0], "2": [3, 0, 0], "3": [3, 4, 0], "4": [0, 4, 0]},
        "supports": {"1": [1] * 6},
        "frames": [{"nodes": [1, 2], "category": "BEAM", "object": "B1", "physical_width_m": .6,
                    "physical_depth_m": .8, "basis": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                    "properties": {"section": "B600x800", "A": .48, "Iy": .0256, "Iz": .0144, "J": .031}}],
        "shells": [{"nodes": [1, 2, 3, 4], "category": "FLOOR", "object": "S1",
                    "properties": {"property": "Slab", "material": "M45", "E": 33e6,
                                   "nu": .20, "weight": 25, "thickness": .15}}],
    })
    path = write_installed_case_project(case)
    project = json.loads(path.read_text(encoding="utf-8"))
    assert (project["format"], project["units"]) == ("OpenSeesStudio", "kN-mm-t")
    assert project["nodes"][1]["x"] == 3000.0
    assert project["sections"][0]["A"] == 480000
    assert project["sections"][0]["Iy"] == 25600000000
    frame, shell = project["elements"]
    materials = {material["tag"]: material for material in project["materials"]}
    peer = peer_single_source()
    rc = peer["frame_section"]
    assert materials[frame["mat"]]["E"] == pytest.approx(-2 * rc["cover_fc_mpa"] / rc["cover_epsc0"] / 1000)
    assert materials[shell["mat"]]["E"] == pytest.approx(peer["wall_concrete"]["Ec"] / 1000)
    assert not any("M45" in mat["name"] for mat in materials.values())
    assert any(mat["name"].startswith("Guerrero") and mat["fy"] == .3 for mat in materials.values())
    assert shell["thickness"] == 150 and shell["shell_type"] == "ShellDKGQ"      # a floor
    section = {item["tag"]: item for item in project["sections"]}[shell["sec"]]
    assert section["t"] == shell["thickness"] and shell["sec"] != frame["sec"]
    assert project["cases"] == []
    audit = json.loads(path.with_suffix(".materials.json").read_text(encoding="utf-8"))
    assert audit["model_sha256"] == case.model_sha256
    assert audit["material_basis"] == "PEER_2015_12_SINGLE_SOURCE"
    assert len(audit["fiber_templates"]) == 3
    script = path.with_suffix(".materials.py").read_text(encoding="utf-8")
    assert "'Steel02'" in script and "'Concrete01'" in script and "'FSAM'" in script
    assert "ops.section('Fiber'" in script and "ops.fiber(" in script


def test_local_installed_studio_selects_ospj_handoff(monkeypatch, tmp_path):
    exe = tmp_path / "OpenSeesStudio.exe"
    exe.touch()
    (tmp_path / "mcp").mkdir()
    (tmp_path / "mcp" / "OpenSeesStudioMCP.exe").touch()
    monkeypatch.setenv("OPENSEES_STUDIO_EXE", str(exe))
    assert studio.case_project_suffix() == ".ospj"


def test_installed_studio_replaces_only_the_staged_brace_without_source_activation(tmp_path, monkeypatch):
    from hashlib import sha256
    from types import SimpleNamespace
    from components.nonlinear_time_history.device_recording import active_device_catalog
    from components.ui import opensees_studio_fvd
    from components.ui.opensees_studio_project import write_installed_case_project

    source = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    source.write_text("{}", encoding="utf-8")
    frame = {"object": "D1", "nodes": [1, 2], "category": "BRACE", "hinged_brace": True,
             "properties": {"section": "Tube", "A": .01, "Iy": .001, "Iz": .001, "J": .002}}
    other_frame = {**frame, "object": "D2", "nodes": [2, 3]}
    case = SimpleNamespace(root=tmp_path, model_sha256=sha256(source.read_bytes()).hexdigest(),
                           payload={"frames": [frame, other_frame], "shells": [],
                                    "nodes": {"1": [0, 0, 0], "2": [3, 0, 4], "3": [3, 3, 0]}, "supports": {}})
    config = {"active": False, "assignments": {"SOLVER:100001": {
        "target": "FVD_MAXWELL", "parameters": {"K": 297600, "Cd": 23450, "alpha": .5},
        "source_frame": "D1", "source_nodes": [1, 2], "source_property": "Tube",
        "source_model_sha256": sha256(source.read_bytes()).hexdigest(), "citation": "Screen"}}}
    override = tmp_path / "OpenSees_Element_Overrides_V125.json"
    override.write_text(json.dumps(config), encoding="utf-8")
    original = override.read_bytes()
    monkeypatch.setattr(opensees_studio_fvd, "studio_fvd_locations", lambda case: [
        dict(solver_tag=100001, nodes=[1, 2], level=13, axis="X", bay="4-GH"),
    ])
    path = write_installed_case_project(case)
    project = json.loads(path.read_text(encoding="utf-8"))
    assert project["settings"]["thesis_fvd_labels"] == {"100001": "FVD · Storey 13 · 4-GH"}
    damper, other = project["elements"]
    assert (damper["tag"], damper["kind"], damper["nodes"]) == (100001, "damper", [1, 2])
    assert damper["device"] == {"type": "damper_viscous", "direction": 1, "gap": 0.0, "nm": 1,
                                "k_el": 297.6, "cd": pytest.approx(23450 / 1000 ** .5), "alpha": .5}
    assert other["kind"] == "truss" and other["nodes"] == [2, 3]
    script = path.with_suffix(".materials.py").read_text(encoding="utf-8")
    assert "ops.uniaxialMaterial('ViscousDamper', 964001, 297600.0, 23450.0, 0.5)" in script
    evidence = json.loads(path.with_suffix(".materials.json").read_text(encoding="utf-8"))
    trace = evidence["fvd_reference_materials"][0]
    assert trace["active_in_source"] is False and trace["applied_to_studio_assembly"] is True
    assert trace["replaced_source_section"] == "Tube"
    assert override.read_bytes() == original
    portable_path = studio.write_portable_case_project(case)
    portable = json.loads(portable_path.read_text(encoding="utf-8"))
    link, truss = portable["elements"]
    assert link["type"] == "TwoNodeLink" and link["nodes"] == damper["nodes"] and link["dirs"] == [1]
    assert not link["do_rayleigh"] and truss["type"] == "Truss"
    material = next(card for card in portable["materials"] if card["id"] == link["material_ids"][0])
    assert material["name"] == "FVD · Storey 13 · 4-GH · #100001"
    assert (material["type"], material["K_el"], material["Cd"], material["alpha"]) == (
        "ViscousDamper", 297600, 23450, .5)
    assert portable_path.with_suffix(".materials.py").read_bytes() == path.with_suffix(".materials.py").read_bytes()
    assert evidence["fvd_override_problems"] == []
    assert active_device_catalog(tmp_path, [frame], validate=True) == []
    config["assignments"]["SOLVER:100001"]["source_nodes"] = [2, 1]
    override.write_text(json.dumps(config), encoding="utf-8")
    path = write_installed_case_project(case)
    project = json.loads(path.read_text(encoding="utf-8"))
    evidence = json.loads(path.with_suffix(".materials.json").read_text(encoding="utf-8"))
    assert all(element["kind"] == "truss" for element in project["elements"])
    assert not evidence["fvd_reference_materials"] and "stale" in evidence["fvd_override_problems"][0]
    case.model_sha256 = "b" * 64
    path = write_installed_case_project(case)
    evidence = json.loads(path.with_suffix(".materials.json").read_text(encoding="utf-8"))
    assert "different loaded assembly" in evidence["fvd_override_problems"][0]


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
