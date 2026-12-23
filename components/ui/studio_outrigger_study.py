"""Outrigger storey sweep and damper review tab shared by the main GUI and both Studios.

[REF docs/source/components/ui/studio_outrigger_study.py.md]
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import webbrowser

from components.model import outrigger_storey_sweep as sweep

TITLE = "6   Outrigger storey and FVD review"
COLUMNS = {"State": 50, "Method": 60, "Layout": 60, "Axis": 90, "Best storey": 80, "Drift %": 70, "Limit %": 60,
           "From M0 %": 80, "Drift at 13 %": 90, "Within 1 %": 150, "Lowest roof": 90}


def layouts_folder(case, linked):
    """Folder holding M0 to M6, from the links or from the open layout itself.

    [REF docs/source/components/ui/studio_outrigger_study.py.md]
    """
    roots = {Path(entry["root"]).parent for name, entry in linked.items() if name in sweep.PRESETS}
    if len(roots) == 1:
        return roots.pop()
    own = Path(case.root)
    if own.name in sweep.PRESETS and (own.parent / "M0" / sweep.MODEL).is_file():
        return own.parent
    raise ValueError("Link the M0–M6 folder at the top of this window first.")


def table_rows(study):
    """Ranking rows for the table. [REF docs/source/components/ui/studio_outrigger_study.py.md]"""
    percent = lambda v: "" if v is None else f"{100 * v:.3f}"
    return [(r["limit_state"], r["method"], r["layout"], "Governing" if r["axis"] == "GOVERNING" else r["axis"], r["storey"],
             percent(r["drift"]), f"{100 * r['limit']:.1f}", f"{-r['reduction_from_M0_percent']:+.1f}", percent(r["drift_at_13"]),
             ", ".join(map(str, r["within_one_percent"])), r["roof_storey"]) for r in study["optimum"]]


def current(study, folder):
    """False when M0 or a damped layout changed after the sweep.

    [REF docs/source/components/ui/studio_outrigger_study.py.md]
    """
    from components.shared.file_hashing import sha256_file

    names = [(name, digest) for part in study["sources"].values() for name, digest in part.items() if name in sweep.PRESETS]
    return bool(names) and all((folder / n / sweep.MODEL).is_file() and sha256_file(folder / n / sweep.MODEL) == d
                               for n, d in set(names))


def build_tab(tab, case, linked_cases, guarded):
    """Lay out the ranking table and its actions. [REF docs/source/components/ui/studio_outrigger_study.py.md]"""
    import tkinter as tk
    from tkinter import messagebox, ttk
    from components.ui.output_folder import open_folder

    win = tab.winfo_toplevel()
    ttk.Label(tab, wraplength=960, justify="left", text=(
        "Outrigger at Storeys 3 to 23, NBC 105 ESM and MRSM, ULS and SLS. M2, M4 and M6 use dampers in place of their host braces.\n"
        "MRSM below includes estimated FVD damping. Compare M0–M6 in Run all checks for separate elastic rankings. "
        "ULS static results are for comparison.")).pack(anchor="w")
    box = ttk.Frame(tab)
    box.pack(fill="both", expand=True, pady=4)
    table = ttk.Treeview(box, show="headings", columns=list(COLUMNS), height=14)
    for name, width in COLUMNS.items():
        table.heading(name, text=name)
        table.column(name, width=width, minwidth=40, anchor="center")
    scroll = ttk.Scrollbar(box, command=table.yview)
    scroll.pack(side="right", fill="y")
    table.configure(yscrollcommand=scroll.set)
    table.pack(fill="both", expand=True)
    line = tk.StringVar(win)
    ttk.Label(tab, textvariable=line, wraplength=960).pack(anchor="w")
    every = tk.BooleanVar(win, value=False)
    worker = {}

    def study_folder():
        return layouts_folder(case, linked_cases()) / sweep.STUDY

    def show():
        table.delete(*table.get_children())
        folder = study_folder()
        path = folder / "Outrigger_Storey_Sweep.json"
        if not path.is_file():
            line.set("No sweep is saved for these layouts yet. Press Run sweep.")
            return
        study = json.loads(path.read_text(encoding="utf-8"))
        for row in table_rows(study):
            if every.get() or row[3] == "Governing":
                table.insert("", "end", values=row)
        line.set(str(folder) if current(study, folder.parent) else "A layout changed after this sweep. Run it again.")

    def start():
        if worker.get("process") and worker["process"].poll() is None:
            raise ValueError("The sweep is already running.")
        folder = layouts_folder(case, linked_cases())
        if not messagebox.askyesno("Outrigger sweep", "Run the sweep for ULS and SLS? The first run solves both limit states and "
                                   "saves about 0.4 GB. Later runs reuse it.", parent=win):
            return
        (folder / sweep.STUDY).mkdir(exist_ok=True)
        with (folder / sweep.STUDY / "Study.log").open("wb") as log:
            worker["process"] = subprocess.Popen(
                [sys.executable, "-u", "-m", sweep.__name__, str(folder)], cwd=Path(__file__).resolve().parents[2],
                stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        poll()

    def poll():
        code = worker["process"].poll()
        if code is None:
            line.set("Sweep running. You can keep working.")
            worker["timer"] = win.after(2000, poll)
        elif code:
            line.set(f"The sweep stopped with an error. See Study.log in {study_folder()}.")
        else:
            show()

    def open_file(name):
        path = study_folder() / name
        if not path.is_file():
            raise ValueError("Run the sweep first. The damper review also needs saved sizing for M2, M4 and M6.")
        webbrowser.open(path.as_uri())

    row = ttk.Frame(tab)
    row.pack(fill="x")
    for text, fn in (("Run sweep", start), ("Refresh", show), ("Drift chart", lambda: open_file("Outrigger_Storey_Sweep.png")),
                     ("Damper review", lambda: open_file("FVD_Replacement_Review.md")),
                     ("Study folder", lambda: open_folder(study_folder(), parent=win, title=TITLE))):
        ttk.Button(row, text=text, command=guarded(fn)).pack(side="left", padx=3)
    ttk.Checkbutton(row, text="Show X and Y", variable=every, command=guarded(show)).pack(side="left", padx=8)
    try:
        show()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        line.set(str(exc))
    win.bind("<Destroy>", lambda e: win.after_cancel(worker["timer"]) if e.widget is win and "timer" in worker else None, add="+")
    return show
