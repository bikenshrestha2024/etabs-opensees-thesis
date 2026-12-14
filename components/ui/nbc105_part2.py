"""Shared NBC 105:2025 §2 notebook. [REF docs/source/components/ui/nbc105_part2.py.md]"""
from __future__ import annotations

import csv
from tkinter import BooleanVar, StringVar, Text, Tk, Toplevel, ttk

from components.nbc105 import clause_02_general_principles as principles
from components.ui.nbc105_reference import open_source, reference_table

TITLE = "NBC 105:2025 §2 · General Principles"
ACTION = "NBC105_SECTION2_GENERAL_PRINCIPLES"
STUDIO_DESCRIPTION = "Review §§2.1–2.5, including ULS/SLS, diaphragms and foundations."


def compare_diaphragm_points(text: str) -> list[dict]:
    """Parse matched point labels and displacement pairs in m, then call the §2.2.4 D rule.

    [REF docs/source/components/ui/nbc105_part2.py.md]
    """
    points = {}
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            delimiter = "\t" if "\t" in line else ","
            point, flexible, rigid = (cell.strip() for cell in next(csv.reader([line], delimiter=delimiter, strict=True)))
            pair = float(flexible), float(rigid)
        except (ValueError, csv.Error) as error:
            raise ValueError(f"Row {number} requires a point label and two displacements in metres.") from error
        if not point or point in points:
            raise ValueError(f"Row {number} requires a unique, nonblank point label.")
        points[point] = pair
    if not points:
        raise ValueError("Enter at least one matched point.")
    flexible, rigid = zip(*points.values())
    result = principles.rigid_diaphragm_check(flexible, rigid)
    return [{**row, "point": label} for label, row in zip(points, result["points"], strict=True)]


def _performance_panel(panel):
    ttk.Label(panel, text="§2.1 · Mark items as you review the supporting evidence.",
              wraplength=730).pack(anchor="w", pady=(0, 8))
    status = StringVar(panel)
    fields = []

    def update(*_):
        count = sum(field.get() for field in fields)
        status.set(f"{count}/{len(fields)} items marked reviewed in this session. Engineering verification requires project evidence.")

    for state in principles.PERFORMANCE_STATES:
        title = {"ULS": "ULS · Life safety", "SLS": "SLS · Damage limitation"}[state]
        period = principles.RETURN_PERIOD_YEARS[state]
        section = ttk.LabelFrame(panel, text=f"{title} · {period}-year reference return period", padding=8)
        section.pack(fill="x", pady=(0, 10))
        for label in principles.PERFORMANCE_CHECKS[state]:
            field = BooleanVar(panel)
            fields.append(field)
            field.trace_add("write", update)
            ttk.Checkbutton(section, text=label, variable=field).pack(anchor="w", pady=2)
    update()
    ttk.Label(panel, textvariable=status, wraplength=730).pack(anchor="w", pady=(0, 8))
    ttk.Button(panel, text="Open §2.1 in the code PDF", command=lambda: open_source(10)).pack(anchor="w")


def _diaphragm_panel(panel):
    ttk.Label(panel, text=(
        "§2.2.4 D · Use results for the same points, direction and seismic load case from a model with "
        "actual in-plane flexibility and a rigid-diaphragm model. Include all points needed to apply the criterion."
    ), wraplength=730).pack(anchor="w")
    ttk.Label(panel, text="Paste point, flexible displacement (m), rigid displacement (m). Use tabs or commas, with no header."
              ).pack(anchor="w", pady=(8, 3))
    input_frame = ttk.Frame(panel)
    input_frame.pack(fill="x")
    values = Text(input_frame, height=6, width=70, wrap="none")
    input_scroll = ttk.Scrollbar(input_frame, orient="vertical", command=values.yview)
    values.configure(yscrollcommand=input_scroll.set)
    values.pack(side="left", fill="x", expand=True)
    input_scroll.pack(side="right", fill="y")
    toolbar = ttk.Frame(panel)
    toolbar.pack(fill="x", pady=8)
    status = StringVar(panel)
    ttk.Label(panel, textvariable=status, wraplength=730).pack(anchor="w", pady=(0, 6))
    result_frame = ttk.Frame(panel)
    result_frame.pack(fill="both", expand=True)
    columns = ("point", "flexible", "rigid", "limit", "check")
    table = ttk.Treeview(result_frame, columns=columns, show="headings", selectmode="browse")
    for column, heading, width in zip(columns, (
            "Point", "Flexible (m)", "Rigid (m)", "Max. excess (m)", "Check"), (140, 110, 110, 115, 110)):
        table.heading(column, text=heading, anchor="w")
        table.column(column, width=width, minwidth=82, anchor="w")
    scroll = ttk.Scrollbar(result_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    table.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    def calculate():
        table.delete(*table.get_children())
        try:
            rows = compare_diaphragm_points(values.get("1.0", "end-1c"))
        except ValueError as error:
            status.set(str(error))
            return
        for row in rows:
            table.insert("", "end", values=(row["point"], f"{row['flexible']:.8g}", f"{row['rigid']:.8g}",
                                           f"{row['limit']:.8g}", "Exceeds limit" if row["exceeds"] else "Within limit"))
        flagged = sum(row["exceeds"] for row in rows)
        status.set(f"{flagged}/{len(rows)} entered points exceed the limit."
                   if flagged else f"All {len(rows)} entered points are within the displacement limit.")

    def edited(_):
        if values.edit_modified():
            values.edit_modified(False)
            table.delete(*table.get_children())
            status.set("Check the current displacement pairs.")

    values.bind("<<Modified>>", edited)
    ttk.Button(toolbar, text="Compare displacements", command=calculate).pack(side="left")
    ttk.Button(toolbar, text="Open §2.2.4 in the code PDF", command=lambda: open_source(14)).pack(side="left", padx=8)


def _demand_form(panel, title, fields, rule, result_label):
    group = ttk.LabelFrame(panel, text=title, padding=8)
    group.pack(fill="x", pady=(0, 12))
    values = [StringVar(group) for _ in fields]
    status = StringVar(group)
    for row, (label, value) in enumerate(zip(fields, values, strict=True)):
        ttk.Label(group, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(group, textvariable=value, width=20).grid(row=row, column=1, sticky="w", padx=8)
        value.trace_add("write", lambda *_: status.set(""))

    def calculate():
        try:
            numbers = [float(value.get()) for value in values]
        except ValueError:
            status.set("Enter each load magnitude in kN.")
            return
        try:
            demand = rule(*numbers)
        except ValueError as error:
            status.set(str(error))
            return
        status.set(f"{result_label} = {demand:.8g} kN")

    ttk.Button(group, text="Calculate demand", command=calculate).grid(row=len(fields), column=0, sticky="w", pady=6)
    ttk.Label(group, textvariable=status, wraplength=680).grid(row=len(fields) + 1, columnspan=2, sticky="w")


def _demand_panel(panel):
    ttk.Label(panel, text="Calculate demand from independently established load magnitudes. Verify capacity separately.",
              wraplength=730).pack(anchor="w", pady=(0, 8))
    _demand_form(panel, "§2.2.4 E · Diaphragm-to-vertical-system connections",
                 ("Design inertial force at the level in one direction (kN)",),
                 principles.diaphragm_connection_demand_kn, "Connection demand in that direction")
    _demand_form(panel, "§2.2.5 B · Foundation ties",
                 ("Vertical load on foundation A under seismic conditions (kN)",
                  "Vertical load on foundation B under the same seismic conditions (kN)"),
                 principles.foundation_tie_demand_kn, "Axial demand magnitude in tension and compression")
    ttk.Button(panel, text="Open §§2.2.4 E–2.2.5 B in the code PDF", command=lambda: open_source(14)).pack(anchor="w")


def launch(parent=None):
    """Open the shared §2 reference and checks. [REF docs/source/components/ui/nbc105_part2.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("850x630")
    window.minsize(790, 545)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    panels = [ttk.Frame(book, padding=10) for _ in range(4)]
    for panel, label in zip(panels, ("Principles", "Performance review", "Diaphragm rigidity", "Demand checks")):
        book.add(panel, text=label)
    reference_table(panels[0], [(f"§{entry.clause} · {entry.topic}", "", entry.summary, entry.page)
                                for entry in principles.GENERAL_PRINCIPLES], "Clause and topic")
    _performance_panel(panels[1])
    _diaphragm_panel(panels[2])
    _demand_panel(panels[3])
    return window


if __name__ == "__main__":
    launch().mainloop()
