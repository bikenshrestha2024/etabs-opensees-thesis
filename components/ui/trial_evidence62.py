"""Frozen evidence for Trial 3. [REF docs/source/components/ui/trial_evidence62.py.md]"""

import csv
import math
from pathlib import Path

from components.ui import damper_review, plate_comparison, studio_results

TITLE = "Review 63"
_FOLDER = (
    Path(__file__).resolve().parents[2]
    / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62"
)
_CURRENT = _FOLDER.with_name("REVIEW_63")
_CASES = tuple(f"M{i}" for i in range(7))
_ERRORS = (OSError, csv.Error, KeyError, TypeError, ValueError, StopIteration)


def _comparison(folder, *, current=False):
    index = damper_review._index(folder)
    name = "Decisions63.csv" if current else "Decisions62.csv"
    rows = plate_comparison._verified(folder / name, index[name])
    if len(rows) != 32 or len({(r["group"], r["check"]) for r in rows}) != len(rows):
        raise ValueError("Expected 32 unique checks")
    if current:
        extra = plate_comparison._verified(
            folder / "Supplement63.csv", index["Supplement63.csv"]
        )
        if [r["check"] for r in extra] != [
            "Directional P–M–M",
            "Design P–M–M",
            "Plain cover / 0.006",
            "Hoop shear / 0.75",
        ]:
            raise ValueError("Incomplete comparison")
        project = plate_comparison._verified(
            folder / "Project63.csv", index["Project63.csv"]
        )
        by_case = {}
        for case, event, size in zip(
            _CASES,
            (
                "Loma-Prieta",
                "Gorkha",
                "Kocaeli",
                "Gorkha",
                "Loma-Prieta",
                "Gorkha",
                "Gorkha",
            ),
            (22, 24, 24, 24, 26, 24, 26),
        ):
            subset = [r for r in project if r["layout"] == case]
            checks = {r["check"]: float(r["use"]) for r in subset}
            job = f"OutriggerBeamsT3_{case}_{event}_XY_ULS_1"
            if (
                len(subset) != size
                or len(checks) != size
                or any(r["run"] != job for r in subset)
                or any(not math.isfinite(v) or v < 0 for v in checks.values())
            ):
                raise ValueError("Mismatched project screens")
            by_case[case] = checks
        if len(project) != 170:
            raise ValueError("Unexpected project screen count")
        rows[1]["check"] = "Confined P–M–M · sum"
        rows[11].update(
            check="Shear + torsion · design",
            kind="Reference",
            note="Original design comparison. See expected hoop strength for the current project check.",
        )
        rows[12:12] = extra[2:]
        rows[2:2] = extra[:2]
        for group, check, key, note in (
            (
                "Joint",
                "Reconstructed shear",
                "joint_shear",
                "Sampled beam and column equilibrium with assumed joint capacity. No direct panel histories or roof reversal bounds.",
            ),
            (
                "Beam",
                "Expected hoop strength",
                "beam_shear_expected",
                "Project comparison with the original four-leg S13 assignment.",
            ),
            (
                "Project",
                "Governing ratio",
                "",
                "Maximum from the shared project list. The other rows include separate references and sensitivities.",
            ),
        ):
            values = {
                m: f"{(v[key] if key else max(v.values())):.5f}"
                for m, v in by_case.items()
            }
            rows.insert(
                0, dict(group=group, check=check, kind="Screen", note=note, **values)
            )
    for row in rows:
        for case in _CASES:
            value = row[case]
            if not current and case in ("M1", "M3"):
                if value != "Pending":
                    raise ValueError("Result outside the Review 62 cutoff")
            elif (row["group"] == "Brace" and case in ("M0", "M2")) or (
                row["group"] == "FVD" and case in ("M0", "M1", "M3", "M5")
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


def panel(parent, *, current=True):
    """Indexed data only. [REF docs/source/components/ui/trial_evidence62.py.md]"""
    from tkinter import ttk, BooleanVar
    from tkinter.messagebox import showerror

    folder, number, count = (
        (_CURRENT, 63, "Seven") if current else (_FOLDER, 62, "Five")
    )
    box = ttk.Frame(parent, padding=8)
    head = ttk.Frame(box)
    head.pack(fill="x")
    ttk.Label(
        head,
        text=f"Trial 3   /   Review {number}     •     M45   /   Fe550     •     {count} short XY intervals",
        foreground="#09576b",
        font=("Segoe UI", 11, "bold"),
    ).pack(side="left")
    info = ttk.Label(
        box,
        text=(
            "Loma Prieta  M0, M4     •     Kocaeli  M2     •     Gorkha  M1, M3, M5, M6     •     Original four-leg S13 reinforcement."
            if current
            else "Frozen five-window comparison. Review 63 includes the two later Gorkha intervals."
        ),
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
        rows = _comparison(folder, current=current)
    except _ERRORS:
        info.configure(
            text=f"Review {number} is incomplete or differs from the report index. No values loaded.",
            foreground="#8d4100",
        )
        return box

    def launch(ext):
        file = folder / f"Trial3_Review{number}.{ext}"
        try:
            digest = damper_review._index(folder)[file.name]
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
