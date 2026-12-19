"""Prepare or launch only the new pair of M6 histories on a staged Windows study."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def prepare(home):
    import modal as m
    from edge_report import checked
    from components.ui.opensees_studio_inputs import (
        link_registered_motions,
        linked_gui_pairs,
    )

    gravity = home.parent / "Edge_Beams/Gravity"
    proof = checked(gravity, "M6", 40)
    src = gravity / "M6/model"
    destination = home / "Layouts/M6"
    original = m.checked("M6")
    (pair,) = [p for p in linked_gui_pairs(original) if p["pair_id"] == "Kobe"]
    fingerprints = m.source_file_fingerprints(src)
    home.mkdir(exist_ok=False)
    m.stage_existing_model_sources(src, destination, expected_fingerprints=fingerprints)
    layout = "Outrigger_Layout.json"
    if layout not in fingerprints:
        shutil.copy2(src / layout, destination / layout)
    case = m.edge_case("M6")
    link_registered_motions(case, Path(pair["x_path"]).parent)
    if (
        pair not in linked_gui_pairs(case)
        or m.digest(case.model_path) != proof["model_sha256"]
    ):
        raise ValueError("Wrong motions or derived M6")
    print("M6 gravity and registered motions verified", flush=True)


def child(script, *args, log, gui=False):
    app = Path(sys.executable).with_name("pythonw.exe") if gui else sys.executable
    with log.open("ab") as stream:
        return subprocess.Popen(
            [str(app), "-u", script, *map(str, args)],
            cwd=log.parent.parent,
            creationflags=0 if gui else subprocess.CREATE_NO_WINDOW,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )


def launch(home):
    from m6_live import read, sha
    from m6_checks import selected
    from kobe_gui import installed, portable
    import psutil

    studio = read(home / "Studio.json")
    folder = home / "Sizing"
    screen = selected(folder, read(folder / "Plan.json"), sha)
    if (
        screen["model"] != studio["model"]
        or sha(folder / "Selected/Sizing.json") != studio["screen"]
    ):
        raise ValueError("Check M6 Studio models or device screen")
    if read(home / "Maxwell_Check.json")["screen"] != studio["screen"]:
        raise ValueError("Check device benchmark")
    for exe, ext in ((installed, ".ospj"), (portable, ".osmodel")):
        project = studio["projects"][ext]
        if not exe.is_file() or sha(Path(project["file"])) != project["sha256"]:
            raise ValueError(f"Check {ext} binding or Studio installation")
    if read(home / "Modal_96/Verified.json") != dict(
        layout="M6", demand=sha(home / "Modal_96/Demand.json")
    ):
        raise ValueError("Check M6 coupling demand")
    pair = dict(XY="XY", YX="YX")
    if any((home / axis).exists() for axis in pair):
        raise FileExistsError(
            "Existing attempts. Preserve them and review the receipts."
        )
    print(
        "Available RAM (GiB)",
        round(psutil.virtual_memory().available / 2**30, 1),
        flush=True,
    )
    with (home / "Pair.json").open("x", encoding="utf8") as f:
        json.dump(pair, f)
    for axis in pair:
        worker = child(
            "history.py",
            "M6",
            axis,
            home / axis,
            "96",
            "--edge",
            log=home / (axis + ".log"),
        )
        print(axis, worker.pid, flush=True)
    child("m6_live.py", "--watch", log=home / "timing.log")
    child("m6_live.py", "--gui", log=home / "window.log", gui=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "launch"))
    action = parser.parse_args().action
    os.environ["KOBE_REVIEW_WORKER"] = "1"
    import paths

    root = paths.OUT.parent / "M6_Edge_Kobe"
    if action == "prepare":
        prepare(root)
    else:
        launch(root)
