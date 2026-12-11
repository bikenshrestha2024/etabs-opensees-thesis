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

    # The thesis launcher sets PYTHONPATH to its own checkout. Studio and its
    # analysis children load packages from their own installation instead.
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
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
