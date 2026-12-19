"""Start only missing local services in a prepared, trusted Kobe study."""

from argparse import ArgumentParser
from pathlib import Path
import os
import subprocess
import sys

ENV = Path("D:/condaenvs/etabs_env312")
INSTALLED = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
    / "Programs/OpenSees Studio"
)
PORTABLE = Path(
    "D:/IDM Downloads/Compressed/OpenSeesStudio-0.0.93-windows/OpenSeesStudio"
)


def start(study, enable_queue=False, check=False):
    import psutil

    if os.name != "nt" or Path(sys.executable).parent != ENV or sys.flags.optimize:
        raise RuntimeError(
            "Use the specified Windows environment with assertions enabled."
        )
    scripts = ["recovery.py", "kobe_gui.py"]
    if enable_queue:
        scripts.insert(0, "queue_manager.py")
    required = [
        study / name
        for name in scripts + ["Mass.json", "history.py", "modal.py", "paths.py"]
    ]
    required += [study / "Layouts" / f"M{i}_Direct_Verified.json" for i in range(7)]
    required += [
        ENV / "pythonw.exe",
        INSTALLED / "OpenSeesStudio.exe",
        PORTABLE / "OpenSeesStudio.exe",
    ]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)
    for script in scripts:
        active = False
        for proc in psutil.process_iter(["name"]):
            if (proc.info["name"] or "").lower() not in ("python.exe", "pythonw.exe"):
                continue
            try:
                if any(
                    Path(a).name == script
                    and (Path(proc.cwd()) / a).resolve() == study / script
                    for a in proc.cmdline()[1:]
                    if a.endswith(".py")
                ):
                    active = True
                    print(script, "already active", proc.pid)
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        if active or check:
            if not active:
                print(script, "inactive")
            continue
        gui = script == "kobe_gui.py"
        app = ENV / ("pythonw.exe" if gui else "python.exe")
        with (study / (script + ".log")).open("ab") as log:
            p = subprocess.Popen(
                [str(app), "-u", str(study / script)],
                cwd=study,
                creationflags=0 if gui else subprocess.CREATE_NO_WINDOW,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            print(script, "started", p.pid)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "study", type=Path, help="Existing trusted One_Metre runtime directory"
    )
    parser.add_argument(
        "--queue", action="store_true", help="Include the single locked queue owner"
    )
    parser.add_argument("--check", action="store_true", help="Report only")
    args = parser.parse_args()
    start(args.study.resolve(strict=True), args.queue, args.check)
