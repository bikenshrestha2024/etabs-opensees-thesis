"""Launch the optional OpenSees Studio desktop modeler in its own process.

[REF docs/source/components/ui/opensees_studio.py.md]
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys


def _absolute_path(path: str | Path) -> Path:
    return Path(os.path.expanduser(path)).absolute()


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
        path = _absolute_path(executable)
        if not path.is_file():
            raise FileNotFoundError(f"OpenSees Studio's configured executable is missing at {path}.")
        return [str(path)], path.parent
    if sys.platform == "win32" and local_app_data:
        path = _absolute_path(local_app_data) / "Programs" / "OpenSees Studio" / "OpenSeesStudio.exe"
        if path.is_file():
            return [str(path)], path.parent

    raise FileNotFoundError(
        "Install OpenSees Studio or set OPENSEES_STUDIO_EXE to its executable. "
        "For a source checkout, set OPENSEES_STUDIO_ROOT and OPENSEES_STUDIO_PYTHON."
    )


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
    Accept an optional existing .ospj file. No thesis case is needed.
    """
    project_path = None
    if project is not None:
        project_path = _absolute_path(project)
        if project_path.suffix.casefold() != ".ospj":
            raise ValueError("Choose an OpenSees Studio project with the .ospj extension.")
        if not project_path.is_file():
            raise FileNotFoundError(f"OpenSees Studio project is missing at {project_path}.")

    command, workdir = _studio_command()
    if project_path is not None:
        command.extend(["--open", str(project_path)])

    return subprocess.Popen(command, cwd=workdir, env=_studio_environment())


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
    parser.add_argument("project", nargs="?", type=Path, help="Path to an existing .ospj project")
    args = parser.parse_args(argv)
    try:
        child = launch(args.project)
    except (OSError, ValueError) as exc:
        print(f"OpenSees Studio could not start. {exc}", file=sys.stderr)
        return 1
    return child.wait()


if __name__ == "__main__":
    sys.exit(main())
