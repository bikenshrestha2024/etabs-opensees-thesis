"""Launch the optional OpenSees Studio desktop modeler in its own process.

[REF docs/source/components/ui/opensees_studio.py.md]
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile


def _absolute_path(path: str | Path) -> Path:
    return Path(os.path.expanduser(path)).absolute()


def _portable_executable(path: str | Path) -> Path:
    path = _absolute_path(path)
    if path.is_file():
        return path
    if path.is_dir():
        for folder in (path, path / "OpenSeesStudio"):
            for name in ("OpenSeesStudio.exe", "OpenSees Studio.exe"):
                candidate = folder / name
                if candidate.is_file():
                    return candidate
    raise FileNotFoundError(f"No OpenSees Studio executable found at or inside {path}.")


def _executable_setting() -> Path:
    data = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return _absolute_path(data) / "ETABSOpenSeesThesis" / "studio-executable.txt"


def remember_executable(path: str | Path) -> Path:
    """Store the selected Studio executable for subsequent Windows launches.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    executable = _portable_executable(path)
    if executable.suffix.casefold() != ".exe":
        raise ValueError("Select the OpenSees Studio .exe file in the extracted folder.")
    setting = _executable_setting()
    setting.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=setting.parent, mode="w", encoding="utf-8", delete=False)
    staged = Path(stream.name)
    try:
        with stream:
            stream.write(str(executable))
        staged.replace(setting)
    finally:
        staged.unlink(missing_ok=True)
    return executable


def _remembered_executable() -> Path | None:
    try:
        path = Path(_executable_setting().read_text(encoding="utf-8"))
        if path.is_absolute() and path.suffix.casefold() == ".exe" and path.is_file():
            return path
    except (OSError, ValueError):
        pass
    return None


def choose_executable(parent) -> None:
    """Locate Studio's Windows executable from the thesis workbench.

    [REF docs/source/components/ui/opensees_studio.py.md]
    """
    from tkinter import filedialog, messagebox

    current = _remembered_executable()
    options = {"initialdir": str(current.parent), "initialfile": current.name} if current else {}
    path = filedialog.askopenfilename(
        parent=parent, title="Locate OpenSees Studio executable",
        filetypes=[("Windows executables", "*.exe")], **options,
    )
    if not path:
        return
    try:
        executable = remember_executable(path)
    except (OSError, ValueError) as exc:
        messagebox.showerror("OpenSees Studio", str(exc), parent=parent)
    else:
        message = f"Saved Studio location\n{executable}"
        if any(os.environ.get(name) for name in (
            "OPENSEES_STUDIO_EXE", "OPENSEES_STUDIO_ROOT", "OPENSEES_STUDIO_PYTHON",
        )):
            message += "\n\nThe current Studio environment settings control which installation opens."
        messagebox.showinfo("OpenSees Studio", message, parent=parent)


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

    if executable:
        path = _portable_executable(executable)
        return [str(path)], path.parent

    if sys.platform == "win32":
        path = _remembered_executable()
        if path is not None:
            return [str(path)], path.parent
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            default = _absolute_path(local_app_data) / "Programs" / "OpenSees Studio" / "OpenSeesStudio.exe"
            if default.is_file():
                return [str(default)], default.parent

    raise FileNotFoundError(
        "Choose OpenSees Studio → Locate Studio… and select the .exe in the extracted folder. "
        "You can also set OPENSEES_STUDIO_EXE to the executable or folder. "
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
        raise ValueError(
            "The converted-model viewport requires Studio source. Set OPENSEES_STUDIO_ROOT "
            "and OPENSEES_STUDIO_PYTHON. To open the portable editor, choose Start Studio."
        )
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
