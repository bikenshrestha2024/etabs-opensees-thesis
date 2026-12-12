"""Launch the optional OpenSees Studio desktop modeler in its own process.

[REF docs/source/components/ui/opensees_studio.py.md]
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4


PROJECT_FILE_TYPES = [("OpenSees Studio projects", "*.osmodel *.ospj")]


def _absolute_path(path: str | Path) -> Path:
    return Path(os.path.expanduser(path)).absolute()


def _studio_preference():
    directory = os.environ.get("LOCALAPPDATA")
    return Path(directory) / "ETABS_OpenSees" / "studio-executable.txt" if directory else None


def _executable_path(value):
    path = _absolute_path(value)
    if path.is_dir():
        path /= "OpenSeesStudio.exe"
    if not path.is_file():
        raise FileNotFoundError(f"OpenSees Studio's configured executable is missing at {path}.")
    return path


def configure_executable(value: str | Path) -> Path:
    """Remember a portable or custom executable for launched thesis runtimes.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    path = _executable_path(value)
    preference = _studio_preference()
    if preference is None:
        raise ValueError("Set OPENSEES_STUDIO_EXE when LOCALAPPDATA is unavailable.")
    preference.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=preference.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(str(path))
    try:
        temp.replace(preference)
    finally:
        temp.unlink(missing_ok=True)
    return path


def _studio_command() -> tuple[list[str], Path]:
    executable = os.environ.get("OPENSEES_STUDIO_EXE")
    source = os.environ.get("OPENSEES_STUDIO_ROOT")
    interpreter = os.environ.get("OPENSEES_STUDIO_PYTHON")
    if source or interpreter:
        if executable:
            raise ValueError("Use either OPENSEES_STUDIO_EXE or the source settings.")
        if not (source and interpreter):
            raise ValueError("Source mode requires OPENSEES_STUDIO_ROOT and OPENSEES_STUDIO_PYTHON.")
        root = _absolute_path(source)
        python = _absolute_path(interpreter)
        if not (root / "app" / "main.py").is_file():
            raise FileNotFoundError(f"OpenSees Studio's app.main is missing from {root}.")
        if not python.is_file():
            raise FileNotFoundError(f"Studio's configured Python interpreter is missing at {python}.")
        return [str(python), "-m", "app.main"], root

    local_app_data = os.environ.get("LOCALAPPDATA")
    if executable:
        path = _executable_path(executable)
        return [str(path)], path.parent
    preference = _studio_preference()
    if preference is not None and preference.is_file():
        path = _executable_path(preference.read_text(encoding="utf-8").strip())
        return [str(path)], path.parent
    if sys.platform == "win32" and local_app_data:
        path = _absolute_path(local_app_data) / "Programs" / "OpenSees Studio" / "OpenSeesStudio.exe"
        if path.is_file():
            return [str(path)], path.parent

    raise FileNotFoundError(
        "Choose the Studio executable in Module 37 or set OPENSEES_STUDIO_EXE. "
        "For a source checkout, set OPENSEES_STUDIO_ROOT and OPENSEES_STUDIO_PYTHON."
    )


def _is_portable_project_build(workdir: Path) -> bool:
    return (workdir / "_internal" / "opensees_studio" / "data").is_dir()


def uses_portable_project() -> bool:
    """Check whether the configured Studio uses the portable .osmodel format.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    _, workdir = _studio_command()
    return _is_portable_project_build(workdir)


def case_project_suffix() -> str | None:
    """Select the installed project format or the source-only inspection viewport.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    command, workdir = _studio_command()
    if _is_portable_project_build(workdir):
        return ".osmodel"
    if len(command) == 1 and (workdir / "mcp" / "OpenSeesStudioMCP.exe").is_file():
        return ".ospj"
    return None


def _studio_environment() -> dict[str, str]:
    # The workbench sets PYTHONPATH to its own checkout. Studio and its
    # analysis children use the environment of the configured installation.
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return env


def launch(project: str | Path | None = None) -> subprocess.Popen[bytes]:
    """Start Studio and return its process without waiting for it to close.

    [REF docs/source/components/ui/opensees_studio.py.md]
    Legacy Studio opens .ospj at startup. Portable Studio opens .osmodel
    through its File menu. No thesis case is needed.
    """
    project_path = None
    if project is not None:
        project_path = _absolute_path(project)
        if project_path.suffix.casefold() not in (".ospj", ".osmodel"):
            raise ValueError("Choose an OpenSees Studio project (.ospj or .osmodel).")
        if not project_path.is_file():
            raise FileNotFoundError(f"OpenSees Studio project is missing at {project_path}.")

    command, workdir = _studio_command()
    if project_path is not None:
        suffix = ".osmodel" if _is_portable_project_build(workdir) else ".ospj"
        if project_path.suffix.casefold() != suffix:
            raise ValueError(f"The configured Studio build opens {suffix} projects.")
        if suffix == ".ospj":
            command.extend(["--open", str(project_path)])

    return subprocess.Popen(command, cwd=workdir, env=_studio_environment())


def copy_portable_project_path(window, project) -> str:
    """Put the path on the clipboard for portable Studio's File → Open dialog.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    window.clipboard_clear()
    window.clipboard_append(str(_absolute_path(project)))
    return "Project path copied. In Studio, press Ctrl+O and paste the path."


def write_portable_case_project(case) -> Path:
    """Save assembly geometry in Studio 0.0.93's .osmodel interchange format.

    [REF docs/source/components/ui/opensees_studio.py.md]
    A diagnostic copy contains source tags, geometry and saved restraints.
    It has no solver sections, materials, loads or analysis cases.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import export_root_for
    from components.ui.opensees_studio_view import _FIRST_ELEMENT_TAG, _MASTER_RESTRAINTS

    payload = case.payload
    supports = payload.get("supports", {})
    nodes = [
        {"id": int(tag), "coords": coords, "restraint": [bool(flag) for flag in supports.get(tag, [0] * 6)]}
        for tag, coords in payload["nodes"].items()
    ]
    diaphragms = []
    for index, group in enumerate(payload.get("diaphragms", []), start=1):
        tag = int(group["master_tag"])
        nodes.append({"id": tag, "coords": group["master_xyz"], "restraint": _MASTER_RESTRAINTS})
        diaphragms.append({"id": index, "retained_node": tag,
                           "constrained_nodes": [int(slave) for slave in group["slave_node_tags"]]})

    elements = []
    for records, studio_type in ((payload["frames"], "ElasticBeamColumn"), (payload["shells"], "ShellMITC4")):
        for record in records:
            tags = [int(tag) for tag in record["nodes"]]
            element_type = "ShellDKGT" if studio_type == "ShellMITC4" and len(tags) == 3 else studio_type
            # Studio requires a positive section ID to draw an element.
            # Leave that ID unresolved so the copy cannot be solved as-is.
            elements.append({"id": _FIRST_ELEMENT_TAG + len(elements), "type": element_type,
                             "nodes": tags, "section_id": 1, "name": str(record.get("category") or "")})

    project = {
        "schema_version": 3, "ndm": 3, "ndf": 6,
        "meta": {
            "name": f"ETABS assembly geometry - {case.model_sha256[:12]}",
            "description": f"Geometry inspection only. Run analyses in thesis Module 37. "
                           f"Assembled model SHA-256 {case.model_sha256}.",
            "units": "SI (m, kN, t, s, kPa)",
        },
        "nodes": nodes, "elements": elements, "diaphragms": diaphragms,
        "materials": [], "sections": [], "analyses": [],
    }
    folder = export_root_for(case.root) / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
    require_unlinked_export_path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"Assembly_Geometry_{case.model_sha256[:12]}_{uuid4().hex[:8]}.osmodel"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(json.dumps(project, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        require_unlinked_export_path(target)
        temporary.rename(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def launch_case_view(
    export: str | Path, *, expected_model_sha256: str | None = None,
) -> subprocess.Popen[bytes]:
    """Open the selected converted assembly with Studio's native viewport.

    [REF docs/source/components/ui/opensees_studio.py.md]
    The child reloads the local case and checks the selected model fingerprint.
    """
    if not os.environ.get("OPENSEES_STUDIO_ROOT"):
        raise ValueError("Set OPENSEES_STUDIO_ROOT and OPENSEES_STUDIO_PYTHON to view a converted case in Studio.")
    studio_command, workdir = _studio_command()
    if not (workdir / "app" / "viewport.py").is_file():
        raise FileNotFoundError(f"OpenSees Studio's viewport is missing from {workdir}.")
    command = [studio_command[0], "-m", "components.ui.opensees_studio_view",
               "--export", str(_absolute_path(export)), "--thesis-python", sys.executable]
    if expected_model_sha256 is not None:
        command.extend(["--model-sha256", expected_model_sha256])
    env = _studio_environment()
    # Only the attached view needs the thesis adapter. Studio's own modules
    # resolve from its source working directory and configured interpreter.
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    return subprocess.Popen(command, cwd=workdir, env=env)


def main(argv: list[str] | None = None) -> int:
    """Launch Studio from the command line and return its exit status.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    parser = argparse.ArgumentParser(description="Open the OpenSees Studio desktop modeler.")
    parser.add_argument("project", nargs="?", type=Path, help="Path to an existing .ospj or .osmodel project")
    args = parser.parse_args(argv)
    try:
        child = launch(args.project)
    except (OSError, ValueError) as exc:
        print(f"OpenSees Studio could not start. {exc}", file=sys.stderr)
        return 1
    if args.project and args.project.suffix.casefold() == ".osmodel":
        print(f"Use File → Open in Studio and choose {args.project.absolute()}", flush=True)
    return child.wait()


if __name__ == "__main__":
    sys.exit(main())
