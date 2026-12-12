"""Start the workbench in a fresh process and preserve its startup log.

Workflow ID: main_gui
[REF docs/programs/01_MAIN_GUI.md] Launcher usage and engineering scope.
"""
import datetime
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parent
# The launcher also runs in a copied runtime before workbench imports succeed.
STARTUP_LOGS = Path("09_SOFTWARE_DIAGNOSTICS") / "STARTUP_LOGS"


def _log_tail(log):
    """Read a bounded diagnostic tail, not the entire startup log.

    [REF docs/programs/01_MAIN_GUI.md]
    UTF-8 needs at most four bytes per character. A partial leading character
    is replaced, and only the last 3000 decoded characters are displayed.
    """
    with log.open("rb") as stream:
        size = stream.seek(0, os.SEEK_END)
        stream.seek(max(0, size - 12000))
        return stream.read(12000).decode("utf-8", errors="replace")[-3000:]


def _show_startup_error(code, log):
    try:
        tail = _log_tail(log)
    except OSError as exc:
        tail = f"Cannot read startup log: {exc}"
    message = f"Exit code {code}\nStartup log: {log}\n\n{tail}"
    print(message, file=sys.stderr)
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        try:
            root.withdraw()
            messagebox.showerror("OpenSees startup failed", message, parent=root)
        finally:
            root.destroy()
    except Exception:
        # A broken or unavailable Tk session cannot erase the startup failure.
        return


def _linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def _publish_latest(logs, log):
    """Publish the advisory pointer without truncating an existing temp file.

    [REF docs/programs/01_MAIN_GUI.md]
    Unique temporary files protect ordinary concurrent launches. This is not
    a defense against arbitrary concurrent directory substitution.
    """
    pointer = None
    try:
        latest = logs / "LATEST.txt"
        if any(_linked(path) for path in (logs.parent, logs, latest)):
            raise OSError("Linked startup log directory or pointer refused")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=logs, suffix=".latest.tmp",
                                         delete=False) as stream:
            pointer = Path(stream.name)
            stream.write(str(log))
        if any(_linked(path) for path in (logs.parent, logs, latest)):
            raise OSError("Linked startup log directory or pointer refused")
        pointer.replace(latest)
    finally:
        if pointer is not None:
            pointer.unlink(missing_ok=True)


def main():
    """Launch one fresh interpreter and return its exit status.

    [REF docs/programs/01_MAIN_GUI.md] No model or solver settings are changed.
    """
    if "--fresh-child" in sys.argv:
        try:
            sys.path.insert(0, str(ROOT))
            runpy.run_path(
                str(ROOT / "ETABS_to_OpenSeesPy_Section_Review_V116_NBC105_Area_NLTHA.py"),
                run_name="__main__",
            )
            return 0
        except SystemExit:
            # Preserve intentional process exit status, including successful exits.
            raise
        except BaseException:
            traceback.print_exc()
            return 1

    logs = ROOT / STARTUP_LOGS
    try:
        if _linked(logs.parent) or _linked(logs):
            raise OSError("Linked startup diagnostics directory refused")
        logs.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%fZ")
        fd, name = tempfile.mkstemp(prefix=f"startup_{stamp}_{os.getpid()}_",
                                    suffix=".log", dir=logs)
    except OSError as exc:
        print(f"Cannot create startup log in {logs}: {exc}", file=sys.stderr)
        return 1
    log = Path(name)
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1",
           "PYTHONUNBUFFERED": "1", "OPENSEES_STARTUP_LOG": str(log)}
    child = None
    log_failed = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(f"OpenSees workbench startup | {sys.executable}\nRoot {ROOT}\n")
            stream.flush()
            try:
                child = subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve()), "--fresh-child"],
                    cwd=str(ROOT), env=env, stdout=stream, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError:
                traceback.print_exc(file=stream)
    except OSError as exc:
        print(f"Startup log I/O failed for {log}: {exc}", file=sys.stderr)
        if child is None:
            return 1
        log_failed = True
    try:
        _publish_latest(logs, log)
    except OSError as exc:
        # The pointer is advisory; the child and its unique log still exist.
        print(f"Cannot update LATEST.txt: {exc}; startup log: {log}", file=sys.stderr)
    code = child.wait() if child is not None else 1
    if code:
        _show_startup_error(code, log)
    return code or int(log_failed)


if __name__ == "__main__":
    sys.exit(main())
