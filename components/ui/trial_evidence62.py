"""Frozen evidence for Trial 3. [REF docs/source/components/ui/trial_evidence62.py.md]"""

import csv
import math
from pathlib import Path

from components.ui import damper_review, plate_comparison, studio_results

TITLE = "Review 62"
_FOLDER = (
    Path(__file__).resolve().parents[2]
    / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62"
)
_CASES = tuple(f"M{i}" for i in range(7))
_ERRORS = (OSError, csv.Error, KeyError, TypeError, ValueError, StopIteration)


def _comparison(folder):
    name = "Decisions62.csv"
    rows = plate_comparison._verified(folder / name, damper_review._index(folder)[name])
    if len(rows) != 32 or len({(r["group"], r["check"]) for r in rows}) != len(rows):
        raise ValueError("Expected 32 unique checks")
    for row in rows:
        for case in _CASES:
            value = row[case]
            if case in ("M1", "M3"):
                if value != "Pending":
                    raise ValueError("Result outside the Review 62 cutoff")
            elif (row["group"] == "Brace" and case in ("M0", "M2")) or (
                row["group"] == "FVD" and case in ("M0", "M5")
            ):
                if value != "Absent":
                    raise ValueError("Device absent in the recorded layout")
            elif not math.isfinite(float(value)) or float(value) < 0:
                raise ValueError("Invalid trial value")
    return rows


def _highlight(row):
    if row["kind"] == "Count":
        return any(
            int(row[k]) > 0 for k in _CASES if row[k] not in ("Absent", "Pending")
        )
    return any(float(row[k]) > 1 for k in _CASES if row[k] not in ("Absent", "Pending"))


def panel(parent):
    """Indexed data only. [REF docs/source/components/ui/trial_evidence62.py.md]"""
    from tkinter import ttk, BooleanVar
    from tkinter.messagebox import showerror

    box = ttk.Frame(parent, padding=8)
    head = ttk.Frame(box)
    head.pack(fill="x")
    ttk.Label(
        head,
        text="Trial 3   /   Review 62     •     M45   /   Fe550     •     Five short XY intervals",
        foreground="#09576b",
        font=("Segoe UI", 11, "bold"),
    ).pack(side="left")
    info = ttk.Label(
        box,
        text="Loma Prieta  M0, M4     •     Kocaeli  M2     •     Gorkha  M5, M6     •     M1 and M3 pending at this review. See Progress for live status.",
    )
    info.pack(fill="x", pady=6)
    detail = ttk.Label(box, foreground="#09576b", wraplength=1100)
    detail.pack(side="bottom", fill="x", pady=6)
    ttk.Label(
        box,
        text="Amber marks a ratio above one or a flagged count. Joint and restraint bounds depend on assumptions. Select a row for its basis.",
        wraplength=1100,
    ).pack(side="bottom", fill="x")
    try:
        rows = _comparison(_FOLDER)
    except _ERRORS:
        info.configure(
            text="Review 62 is incomplete or differs from the report index. No values loaded.",
            foreground="#8d4100",
        )
        return box

    def launch(ext):
        file = _FOLDER / f"Trial3_Review62.{ext}"
        try:
            digest = damper_review._index(_FOLDER)[file.name]
            if not studio_results._verified(file, digest):
                raise ValueError(file.name)
            studio_results.open_result(file)
        except _ERRORS:
            showerror(
                TITLE,
                f"Cannot verify or open {file.name}. Check the report copy.",
                parent=box,
            )

    for ext, label in [("docx", "Word"), ("xlsx", "Excel")]:
        ttk.Button(head, text=label, command=lambda fmt=ext: launch(fmt)).pack(
            side="right", padx=3
        )
    table = ttk.Frame(box)
    table.pack(fill="both", expand=True)
    labels = ("Member", "Check", "Basis", *_CASES)
    grid = ttk.Treeview(table, columns=labels, show="headings", selectmode="browse")
    for name, width in zip(labels, (95, 225, 105, *([98] * 7))):
        grid.heading(name, text=name)
        grid.column(
            name,
            width=width,
            minwidth=width,
            anchor="center" if name in _CASES else "w",
        )
    grid.tag_configure("open", background="#fff0c7", foreground="#733b00")
    grid.tag_configure("stripe", background="#eaf3f7")
    table.rowconfigure(0, weight=1)
    table.columnconfigure(0, weight=1)
    grid.grid(row=0, column=0, sticky="nsew")
    for axis, orient, y, x, sticky in [
        ("x", "horizontal", 1, 0, "ew"),
        ("y", "vertical", 0, 1, "ns"),
    ]:
        scroll = ttk.Scrollbar(
            table, orient=orient, command=getattr(grid, axis + "view")
        )
        scroll.grid(row=y, column=x, sticky=sticky)
        grid.configure(**{axis + "scrollcommand": scroll.set})
    flagged = BooleanVar(master=box, value=False)

    def draw():
        grid.delete(*grid.get_children())
        detail.configure(text="")
        for i, row in enumerate(rows):
            above = _highlight(row)
            if flagged.get() and not above:
                continue
            grid.insert(
                "",
                "end",
                iid=f"r{i}",
                values=(
                    row["group"],
                    row["check"],
                    row["kind"],
                    *(row[k] for k in _CASES),
                ),
                tags=("open" if above else ("stripe" if i % 2 else "plain"),),
            )

    def describe(event):
        selection = grid.selection()
        if selection:
            detail.configure(text=rows[int(selection[0][1:])]["note"])

    grid.bind("<<TreeviewSelect>>", describe)
    ttk.Checkbutton(
        head, text="Flagged rows only", variable=flagged, command=draw
    ).pack(side="right", padx=8)
    draw()
    return box
