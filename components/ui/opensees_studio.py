"""Launch the optional OpenSees Studio desktop modeler in its own process.

[REF docs/source/components/ui/opensees_studio.py.md]
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4


PROJECT_FILE_TYPES = [("OpenSees Studio projects", "*.osmodel *.ospj")]
STUDIO_LABELS = {
    "openseespy": "OpenSeesPy Studio (ogunc)",
    "tcl": "Tcl-capable Studio (sumonrh)",
}
_PROJECT_SUFFIXES = {"openseespy": ".osmodel", "tcl": ".ospj"}
_EXECUTABLE_VARIABLES = {"openseespy": "OPENSEES_STUDIO_PY_EXE", "tcl": "OPENSEES_STUDIO_TCL_EXE"}
_SOURCE_MARKERS = {
    "openseespy": Path("src/opensees_studio/app.py"),
    "tcl": Path("app/mainwindow.py"),
}


def _absolute_path(path: str | Path) -> Path:
    return Path(os.path.expanduser(path)).absolute()


def _studio_preference(edition=None):
    directory = os.environ.get("LOCALAPPDATA")
    name = f"studio-{edition}-executable.txt" if edition else "studio-executable.txt"
    return Path(directory) / "ETABS_OpenSees" / name if directory else None


def _executable_path(value):
    path = _absolute_path(value)
    if path.is_file():
        return path
    if path.is_dir():
        for folder in (path, path / "OpenSeesStudio"):
            for name in ("OpenSeesStudio.exe", "OpenSees Studio.exe"):
                candidate = folder / name
                if candidate.is_file():
                    return candidate
    raise FileNotFoundError(f"OpenSees Studio's configured executable is missing at or inside {path}.")


def configure_executable(value: str | Path, *, edition: str | None = None) -> Path:
    """Remember an executable for one Studio edition or the legacy setting.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    path = _executable_path(value)
    if edition:
        _check_edition(path, edition)
    preference = _studio_preference(edition)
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


def _native_source_preference(edition):
    preference = _studio_preference(edition)
    return preference.with_name(f"studio-{edition}-native-source.txt") if preference else None


def _native_source_path(value, edition):
    root = _absolute_path(value)
    if not (root / _SOURCE_MARKERS[edition]).is_file():
        raise ValueError(f"The linked {STUDIO_LABELS[edition]} source is missing at {root}.")
    return root


def configure_native_source(value, *, edition):
    """Register the source edition that adds the native thesis run tabs.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    root = _native_source_path(value, edition)
    preference = _native_source_preference(edition)
    if preference is None:
        raise ValueError("LOCALAPPDATA is required to save the linked Studio source preference.")
    preference.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=preference.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(str(root))
    try:
        temporary.replace(preference)
    finally:
        temporary.unlink(missing_ok=True)
    return root


def native_studio_source(edition):
    """Read the explicit source preference, if configured for the edition.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    preference = _native_source_preference(edition)
    if preference is None or not preference.is_file():
        return None
    return _native_source_path(preference.read_text(encoding="utf-8").strip(), edition)


def launch_native_review(project, case, edition):
    """Open a case-bound project with in-app thesis analysis and result tabs.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    source = native_studio_source(edition)
    if source is None:
        return None
    root = Path(__file__).resolve().parents[2]
    interpreter = Path(sys.executable)
    if interpreter.name.casefold() == "pythonw.exe":
        interpreter = interpreter.with_name("python.exe")
    log = project.with_suffix(".native-studio.log")
    if log.exists():
        log = project.with_suffix(f".native-studio-{uuid4().hex[:8]}.log")
    command = [str(interpreter), "-m", "components.ui.opensees_studio_native",
               "--edition", edition, "--source", str(source), "--project", str(project),
               "--export", str(case.root), "--model-sha256", case.model_sha256]
    with log.open("xb") as stream:
        child = subprocess.Popen(command, cwd=root, env=_studio_environment(),
                                 stdout=stream, stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return child, log


def reopen_linked_project(project, *, edition=None, export=None):
    """Reopen a saved review through its bound assembly and configured Studio source.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    import json

    from components.inputs.export_mirror import require_unlinked_export_path
    from components.shared.file_hashing import sha256_file
    from components.ui.opensees_studio_case import load_case

    project = require_unlinked_export_path(_absolute_path(project))
    trace = require_unlinked_export_path(project.with_suffix(".materials.json"))
    if not trace.is_file() and export is None:
        return None
    if not trace.is_file():
        raise ValueError("This project has no saved thesis assembly receipt.")
    evidence = json.loads(trace.read_bytes())
    if not isinstance(evidence, dict):
        raise ValueError("The saved thesis assembly receipt is invalid.")
    model_hash = evidence.get("model_sha256")
    if not model_hash or sha256_file(project) != evidence.get("studio_project_sha256"):
        raise ValueError("This Studio file changed since it was bound. Open a fresh review from Module 37.")
    expected_edition = next((key for key, suffix in _PROJECT_SUFFIXES.items()
                             if suffix == project.suffix.casefold()), None)
    if expected_edition is None or (edition is not None and edition != expected_edition):
        raise ValueError("The Studio edition does not match the saved file format.")
    owner = export or evidence.get("linked_export")
    if owner is None:
        owner = next((p for p in project.parents
                      if (p / "OpenSees_Complete_Model_Data_V118.json").is_file()), None)
    if owner is None:
        raise ValueError("Choose the saved assembly in Module 37 to recreate its linked Studio project.")
    case = load_case(_absolute_path(owner))
    if (case.model_sha256 != model_hash
            or ("linked_config_sha256" in evidence and case.config_sha256 != evidence["linked_config_sha256"])
            or ("linked_source_edb_sha256" in evidence and case.source_edb_sha256 != evidence["linked_source_edb_sha256"])):
        raise ValueError("This Studio project belongs to a different assembly. Reopen the current export in Module 37.")
    launched = launch_native_review(project, case, expected_edition)
    if launched is None:
        raise ValueError(f"Configure the linked {STUDIO_LABELS[expected_edition]} source in Module 37 first.")
    return launched


def _write_windows_case_launcher(path, project_name):
    root = str(Path(__file__).resolve().parents[2]).replace("%", "%%")
    python = str(Path(sys.executable).with_name("python.exe")).replace("%", "%%")
    # The validated project name contains only safe filename characters.
    path.write_text(
        '@echo off\n'
        'chcp 65001 >nul\n'
        f'cd /d "{root}"\n'
        'if errorlevel 1 (pause & exit /b 1)\n'
        f'"{python}" -m components.ui.opensees_studio "%~dp0{project_name}" --detach\n'
        'if errorlevel 1 pause\n',
        encoding="utf-8",
    )


def _legacy_studio_command() -> tuple[list[str], Path] | None:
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

    if executable:
        path = _executable_path(executable)
        return [str(path)], path.parent
    path = _saved_executable()
    return ([str(path)], path.parent) if path else None


def _is_portable_project_build(workdir: Path) -> bool:
    return (workdir / "_internal" / "opensees_studio" / "data").is_dir()


def _saved_executable(edition=None):
    preference = _studio_preference(edition)
    if preference is None:
        return None
    preferences = [preference]
    if edition is None:
        # The first Workflow 02 Studio branch used a separate preferences folder.
        preferences.append(preference.parent.parent / "ETABSOpenSeesThesis" / preference.name)
    for candidate in preferences:
        try:
            value = candidate.read_text(encoding="utf-8").strip()
            if value and Path(value).is_absolute():
                return _executable_path(value)
        except (FileNotFoundError, UnicodeError):
            continue
    return None


def _check_edition(path, edition):
    if edition not in STUDIO_LABELS:
        raise ValueError(f"Unknown Studio edition {edition!r}.")
    detected = "openseespy" if _is_portable_project_build(path.parent) else "tcl"
    if detected != edition:
        raise ValueError(f"Choose {STUDIO_LABELS[edition]}'s executable. {path} belongs to {STUDIO_LABELS[detected]}.")
    if edition == "tcl" and not (path.parent / "mcp" / "OpenSeesStudioMCP.exe").is_file():
        raise ValueError(f"{path} is missing the Tcl-capable Studio's companion executable.")


def _named_executable(edition):
    value = os.environ.get(_EXECUTABLE_VARIABLES[edition])
    path = _executable_path(value) if value else _saved_executable(edition)
    if path:
        _check_edition(path, edition)
    return path


def _studio_command(edition=None) -> tuple[list[str], Path]:
    if edition is not None and edition not in STUDIO_LABELS:
        raise ValueError(f"Unknown Studio edition {edition!r}.")
    path = _named_executable(edition or "openseespy")
    if path:
        return [str(path)], path.parent
    if edition is None:
        # A named portable setup outranks the older generic preference.
        # Keep explicit source settings and older custom paths usable.
        legacy = _legacy_studio_command()
        if legacy and _is_portable_project_build(legacy[1]):
            return legacy
        path = _named_executable("tcl")
        if path:
            return [str(path)], path.parent
        if legacy:
            return legacy
    else:
        legacy = _legacy_studio_command()
        if legacy and _is_portable_project_build(legacy[1]) == (edition == "openseespy"):
            return legacy
    local_app_data = os.environ.get("LOCALAPPDATA")
    if edition != "openseespy" and sys.platform == "win32" and local_app_data:
        path = _absolute_path(local_app_data) / "Programs" / "OpenSees Studio" / "OpenSeesStudio.exe"
        if path.is_file():
            return [str(path)], path.parent
    label = STUDIO_LABELS.get(edition, "OpenSees Studio")
    variable = _EXECUTABLE_VARIABLES.get(edition, "OPENSEES_STUDIO_EXE")
    raise FileNotFoundError(f"Configure {label} in Module 37 or set {variable}.")


def uses_portable_project() -> bool:
    """Check whether the configured Studio uses the portable .osmodel format.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    _, workdir = _studio_command()
    return _is_portable_project_build(workdir)


def case_project_suffix(edition: str | None = None) -> str | None:
    """Select the edition's project format or the attached source viewport.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    command, workdir = _studio_command(edition)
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
    # Spyder's inline backend belongs to its kernel, not the standalone Qt app.
    env.pop("MPLBACKEND", None)
    return env


def launch(project: str | Path | None = None, *, edition: str | None = None) -> subprocess.Popen[bytes]:
    """Start Studio and return its process without waiting for it to close.

    [REF docs/source/components/ui/opensees_studio.py.md]
    sumonrh opens .ospj at startup. ogunc 0.0.93 opens .osmodel through
    its File menu. A project's extension selects the corresponding edition.
    """
    project_path = None
    if project is not None:
        project_path = _absolute_path(project)
        suffix = project_path.suffix.casefold()
        if suffix not in _PROJECT_SUFFIXES.values():
            raise ValueError("Choose an OpenSees Studio project (.ospj or .osmodel).")
        if not project_path.is_file():
            raise FileNotFoundError(f"OpenSees Studio project is missing at {project_path}.")

        if edition is None:
            edition = next(key for key, value in _PROJECT_SUFFIXES.items() if value == suffix)
        if _PROJECT_SUFFIXES.get(edition) != suffix:
            raise ValueError(f"{STUDIO_LABELS.get(edition, 'The selected Studio')} opens "
                             f"{_PROJECT_SUFFIXES.get(edition, 'a supported format')} projects.")

    command, workdir = _studio_command(edition)
    if project_path is not None:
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


def write_portable_case_project(case, *, output_dir=None, linked_results=None) -> Path:
    """Write an ogunc project and its shared case-bound material companions.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    from components.ui.opensees_studio_project import write_case_project

    return write_case_project(case, ".osmodel", output_dir=output_dir, linked_results=linked_results)


def launch_case_view(
    export: str | Path, *, expected_model_sha256: str | None = None,
) -> subprocess.Popen[bytes]:
    """Open the selected converted assembly with Studio's native viewport.

    [REF docs/source/components/ui/opensees_studio.py.md]
    The child reloads the local case and checks the selected model fingerprint.
    """
    if not os.environ.get("OPENSEES_STUDIO_ROOT"):
        raise ValueError("Set OPENSEES_STUDIO_ROOT and OPENSEES_STUDIO_PYTHON to view a converted case in Studio.")
    studio_command, workdir = _legacy_studio_command()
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
    parser.add_argument("--edition", choices=STUDIO_LABELS, help="Choose a Studio edition by name")
    parser.add_argument("--configure-native-source", metavar="FOLDER",
                        help="Register a compatible source edition with in-app thesis results")
    parser.add_argument("--save-case-projects", type=Path, metavar="EXPORT",
                        help="Save both linked Studio project formats from a converted export")
    parser.add_argument("--project-name", help="Base name for the saved projects, for example Storey13_SLS")
    parser.add_argument("--export", type=Path, help="Specify the owning export when reopening a linked project")
    parser.add_argument("--detach", action="store_true", help="Return after starting the linked Studio")
    args = parser.parse_args(argv)
    if args.save_case_projects is not None:
        if (not args.project_name or args.project or args.edition or args.configure_native_source
                or args.export or args.detach):
            parser.error("--save-case-projects requires --project-name and no other launch options")
        from components.inputs.output_contract import safe_component, stage_new_report_bundle
        from components.inputs.output_layout import export_root_for
        from components.ui.opensees_studio_case import load_case
        from components.ui.opensees_studio_project import write_case_project
        from components.ui.opensees_studio_runs import publish_results_page

        try:
            base_name = safe_component(args.project_name, max_length=80)
            case = load_case(args.save_case_projects)
            destination = export_root_for(case.root) / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
            editions = [(f"{base_name}_Tcl", ".ospj"), (f"{base_name}_OpenSeesPy", ".osmodel")]
            filenames = [title + ext for title, suffix in editions
                         for ext in (".materials.py", ".materials.json", suffix)]
            if os.name == "nt":
                filenames += [title + ".cmd" for title, _ in editions]
            with stage_new_report_bundle(destination, filenames) as (folder, staging):
                page = publish_results_page(case)
                for title, suffix in editions:
                    write_case_project(case, suffix, output_dir=staging, linked_results=page,
                                       project_name=title)
                    if os.name == "nt":
                        _write_windows_case_launcher(staging / (title + ".cmd"), title + suffix)
            for title, suffix in editions:
                print(folder / (title + suffix))
                if os.name == "nt":
                    print(folder / (title + ".cmd"))
        except (OSError, ValueError) as exc:
            print(f"Could not save Studio projects. {exc}", file=sys.stderr)
            return 1
        return 0
    if args.project_name:
        parser.error("--project-name requires --save-case-projects")
    if args.configure_native_source:
        if args.edition is None or args.project or args.export or args.detach:
            parser.error("--configure-native-source requires --edition and no project")
        try:
            print(configure_native_source(args.configure_native_source, edition=args.edition))
        except (OSError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        return 0
    try:
        if args.export and args.project is None:
            parser.error("--export requires a saved Studio project")
        if args.project:
            linked = reopen_linked_project(args.project, edition=args.edition, export=args.export)
            if linked is not None:
                child, log = linked
                print(log, flush=True)
                return 0 if args.detach else child.wait()
        child = launch(args.project, edition=args.edition)
    except (OSError, ValueError) as exc:
        print(f"OpenSees Studio could not start. {exc}", file=sys.stderr)
        return 1
    if args.project and args.project.suffix.casefold() == ".osmodel":
        print(f"Use File → Open in Studio and choose {args.project.absolute()}", flush=True)
    return 0 if args.detach else child.wait()


if __name__ == "__main__":
    sys.exit(main())
