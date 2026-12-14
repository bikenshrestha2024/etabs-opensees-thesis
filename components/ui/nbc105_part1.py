"""Shared notebook for NBC 105:2025 Part 1. [REF docs/source/components/ui/nbc105_part1.py.md]"""
from __future__ import annotations

from tkinter import BooleanVar, StringVar, Tk, Toplevel, ttk

from components.nbc105 import clause_01_scope_definitions as part1
from components.ui.nbc105_reference import open_source, reference_table

TITLE = "NBC 105:2025 Part 1 · Scope and Definitions"
ACTION = "NBC105_PART1_SCOPE"
STUDIO_DESCRIPTION = "Review §§1.1–1.5, including scope, definitions, notations and units."


def _set_scope(section):
    ttk.Label(section, text="Seismic Design of Buildings in Nepal · Second Revision · §§1.1–1.2, p. 1",
              font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
    ttk.Label(section, wraplength=720, justify="left", text=(
        "The scope covers seismic analysis and design of buildings in Nepal, from low-rise to high-rise. "
        "Part 1 places no height cap on scope. The analysis method has its own eligibility rules. "
        "Use NBC 105:2025 to determine minimum design earthquake forces for structures and components."
    )).pack(anchor="w", pady=(5, 10))
    form = ttk.Frame(section)
    form.pack(anchor="w", fill="x")
    site = StringVar(form)
    material = StringVar(form)
    isolated = BooleanVar(form)
    controlled = BooleanVar(form)
    height = StringVar(form)
    status = StringVar(form, "Select the location and structural material for a scope review.")
    ttk.Label(form, text="Building location").grid(row=0, column=0, sticky="w")
    ttk.Combobox(form, values=("Nepal", "Outside Nepal"), textvariable=site, state="readonly", width=24
                 ).grid(row=0, column=1, sticky="ew", padx=8, pady=3)
    ttk.Label(form, text="Structural material").grid(row=1, column=0, sticky="w")
    ttk.Combobox(form, values=(*part1.SCOPE_MATERIALS, "Other material"), textvariable=material,
                 state="readonly", width=24).grid(row=1, column=1, sticky="ew", padx=8, pady=3)
    ttk.Label(form, text="Height, m (optional)").grid(row=2, column=0, sticky="w")
    ttk.Entry(form, textvariable=height).grid(row=2, column=1, sticky="ew", padx=8, pady=3)
    ttk.Checkbutton(form, text="Base isolation", variable=isolated).grid(row=0, column=2, sticky="w")
    ttk.Checkbutton(form, text="Structural control, including supplemental damping", variable=controlled
                    ).grid(row=1, column=2, sticky="w")

    def review():
        if not site.get() or not material.get():
            status.set("Select the building location and structural material.")
            return
        try:
            value = float(height.get()) if height.get().strip() else None
            report = part1.scope_check(material.get(), base_isolated=isolated.get(),
                                       structural_control=controlled.get(), height_m=value,
                                       in_nepal=site.get() == "Nepal")
        except ValueError:
            status.set("Enter a positive finite height in metres or leave it blank.")
            return
        label = {"IN_SCOPE": "Within the stated scope", "MATERIAL_NOT_LISTED": "Material outside the §1.2 list",
                 "SPECIALIST_LITERATURE": "Specialist references apply",
                 "OUTSIDE_GEOGRAPHIC_SCOPE": "Outside the stated geographic scope"}[report["status"]]
        status.set(f"{label}\n{report['basis']}")

    for field in (site, material, isolated, controlled, height):
        field.trace_add("write", lambda *_: status.set("Review scope using the current inputs."))
    ttk.Button(form, text="Review scope", command=review).grid(row=3, column=1, sticky="w", padx=8, pady=7)
    ttk.Label(section, textvariable=status, wraplength=710, justify="left").pack(anchor="w", pady=8)
    ttk.Label(section, text="Scope review is separate from engineering acceptance.").pack(anchor="w")
    ttk.Button(section, text="Open §§1.1–1.2 in the code PDF", command=lambda: open_source(1)).pack(anchor="w", pady=8)


def launch(parent=None):
    """Open Part 1 even without a model. [REF docs/source/components/ui/nbc105_part1.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("800x630")
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    scope, definitions, notations, units = (ttk.Frame(book, padding=10) for _ in range(4))
    for panel, label in zip((scope, definitions, notations, units), ("Scope", "Definitions", "Notations", "Units")):
        book.add(panel, text=label)
    _set_scope(scope)
    reference_table(definitions, [(r.term, "", r.meaning, r.page) for r in part1.DEFINITIONS], "Term · §1.3")
    bases = {"PRINTED": "printed in §1.4", "SI_DERIVED": "derived from §1.5", "DIMENSIONLESS": "dimensionless",
             "NOT_STATED": "unit depends on context", "NOT_APPLICABLE": "unit does not apply"}
    reference_table(notations, [
        (r.printed_symbol, r.symbol,
         f"{r.meaning}\n{r.unit + ' · ' if r.unit else ''}{bases[r.unit_basis]}", r.page)
        for r in part1.NOTATIONS
    ], "Symbol · §1.4")
    ttk.Label(units, text="§1.5 · Use SI unless a provision specifies another unit.").pack(anchor="w")
    for quantity, symbol in part1.SI_UNITS:
        ttk.Label(units, text=f"{quantity}  {symbol}").pack(anchor="w", pady=2)
    ttk.Label(units, text=(f"§1.4 gives g = {part1.printed_gravity_m_s2():g} m/s². "
                           "1 kN = 1,000 N. 1 MPa = 1,000,000 Pa."), wraplength=710
              ).pack(anchor="w", pady=8)
    ttk.Button(units, text="Open §1.5 in the code PDF", command=lambda: open_source(9)).pack(anchor="w")
    return window


if __name__ == "__main__":
    launch().mainloop()
