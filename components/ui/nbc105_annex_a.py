"""Shared Annex A reinforced-concrete review. [REF docs/source/components/ui/nbc105_annex_a.py.md]"""
from __future__ import annotations

from math import isfinite
from pathlib import Path
from tkinter import StringVar, Tk, Toplevel, filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from components.inputs.output_contract import atomic_json
from components.nbc105.dispatch import annex_operation_input_spec, run_annex_operation
from components.ui.nbc105_reference import open_source, reference_table, source_url


TITLE = "NBC 105:2025 Annex A · Reinforced concrete detailing"
ACTION = "NBC105_ANNEX_A_RC_DETAILING"
STUDIO_DESCRIPTION = "Review reinforced-concrete materials, column confinement, walls and coupling beams."

# The dispatcher remains the authority for arguments and numerical rules.
_CHECKS = {
    "rc_material_review": ("A.2 · Material grades and test strengths", 58,
                           "Use the declared grades and the actual steel strengths from a mill or test certificate."),
    "rc_column_confinement_requirement": ("A.4.2–4.3 · Rectangular column confinement", 68,
                                          "Use clear cover to the outside of the hoops. The area check uses a 300 mm link dimension."),
    "rc_wall_detailing_screen": ("A.5.1 · Special wall detailing", 76,
                                "Use the largest longitudinal bar and the larger bar spacing across both directions. Ratios are fractions."),
    "rc_wall_shear_design": ("A.5.2 · Wall shear reinforcement", 77,
                            "Enter factored shear magnitude. For a rectangular wall, the code permits effective depth of 0.8 times wall length."),
    "rc_wall_boundary_element_requirement": ("A.5.3 · Wall boundary elements", 78,
                                             "Use extreme compression from the gross-section linear elastic gravity-plus-earthquake result."),
    "coupling_beam_diagonal_required": ("A.5.5.2(a) · Coupling beam diagonal trigger", 78,
                                      "Use earthquake-induced coupling-beam shear stress and overall beam depth."),
    "coupling_beam_diagonal_area": ("A.5.5.2(b) · Coupling beam diagonal steel", 79,
                                  "Use after the diagonal reinforcement decision. Enter the independently calculated tension development length."),
    "rc_wall_opening_rebar_review": ("A.5.6 · Reinforcement around wall openings", 79,
                                   "Enter the lesser additional area on the two opposite sides in each direction."),
    "rc_wall_construction_joint": ("A.5.7 · Horizontal construction joints", 80,
                                  "Enter factored axial force with compression positive. Crossing vertical bars are required."),
}
_REFERENCES = (
    ("A.1 · Scope and definitions", "frames walls infill", "Applies to reinforced-concrete members of the listed seismic-force-resisting systems. Terms, symbols and units follow on printed pages 53–57.", 53),
    ("A.2 · Materials", "concrete yield proof strength elongation", _CHECKS["rc_material_review"][2], 58),
    ("A.3 · Plastic hinge locations", "beam column wall capacity design", "Review the expected yielding locations at beam ends, permitted column locations and wall bases. Gravity may cause unidirectional beam hinges away from the face.", 59),
    ("A.4.1 · Beams", "width depth bending shear stirrup", "Verify beam applicability, dimensions, face steel, anchorage and capacity-based shear on the project member drawings and load results.", 60),
    ("A.4.2 · Columns", "bar sizing transverse reinforcement", "Review column dimensions and capacity-based shear together with longitudinal bar and hoop detailing.", 64),
    ("A.4.3 · Special confining reinforcement", "confinement hoops circular rectangular", "The calculator checks selected rectangular-link minima. Review circular hoops, footing extensions and zones that require full-height confinement separately.", 67),
    ("A.4.4 · Beam-column joints", "joint shear strength development length strong column", "Check joint shear and transverse reinforcement, bar anchorage and development, and column-to-beam flexural capacity ratios.", 70),
    ("A.4.5 · Splicing of bars", "wet splice lap coupler welding", "Check splice locations and detailing at the actual member sections and critical yielding zones.", 74),
    ("A.5.1 · Special structural walls", "wall thickness curtains ratios bar spacing", _CHECKS["rc_wall_detailing_screen"][2], 76),
    ("A.5.2 · Wall shear", "factored shell pier", _CHECKS["rc_wall_shear_design"][2], 77),
    ("A.5.3 · Boundary elements", "extreme fiber gross section", "Check the gross-section stress triggers and the separate axial capacity and special confinement of the boundary elements.", 78),
    ("A.5.4 · Wall axial force and bending", "strain compatibility interaction", "Evaluate combined factored axial force and bending using project reinforcement, strain compatibility and section equilibrium.", 78),
    ("A.5.5 · Coupling beams", "diagonal steel confinement anchorage", "Check the trigger and required area per diagonal. Verify special confining reinforcement and anchorage in adjacent walls.", 78),
    ("A.5.6 · Wall openings", "critical shear interrupted steel", "Verify critical horizontal shear planes through openings and reinforcement on every edge, including development and storey extension.", 79),
    ("A.5.5 · Figure 5-1 spacing", "stirrup 100 350", "The text specifies 100 mm for special confinement. Figure 5-1 labels 350 mm perpendicular to the diagonal bars. The calculation reports the text limit. Reconcile the drawing note with the reviewer.", 80),
    ("A.5.7 · Construction joints", "crossing reinforcement axial compression", _CHECKS["rc_wall_construction_joint"][2], 80),
    ("A.5.8–5.9 · Wall anchorage and splices", "horizontal reinforcement boundary", "Verify anchorage into the wall edges or confined boundary and check splices under A.4.5.", 80),
)

_DECISIONS = {"": None, "Yes": True, "No": False}
_BOOLEAN_FIELDS = {
    "deformed_tmt", "coupled", "rectangular", "boundary_below", "vertical_bars_full_storey",
    "horizontal_bars_development_length", "critical_opening_plane_shear_checked",
}
_INTEGERS = {"reinforcement_curtains", "longitudinal_bar_count"}
_LABELS = {
    "actual_yield_or_proof_mpa": "Actual yield or 0.2% proof strength (MPa)",
    "actual_ultimate_mpa": "Actual ultimate strength (MPa)",
    "boundary_below": "Boundary element at level below",
    "coupled": "Building with coupled walls",
    "deformed_tmt": "Deformed and thermo-mechanically treated",
    "fck_mpa": "Characteristic concrete cube strength (MPa)",
    "fy_mpa": "Reinforcement yield strength (MPa)",
    "fy_hoop_mpa": "Hoop 0.2% proof strength (MPa)",
}


def _label(key):
    if key in _LABELS:
        return _LABELS[key]
    for suffix, unit in (("_mm2", "mm²"), ("_mpa", "MPa"), ("_kn", "kN"), ("_mm", "mm"),
                         ("_m", "m"), ("_deg", "degrees"), ("_percent", "%")):
        if key.casefold().endswith(suffix):
            return f"{key[:-len(suffix)].replace('_', ' ').capitalize()} ({unit})"
    return key.replace("_", " ").capitalize()


def calculate(operation, fields, evidence=""):
    """Evaluate an Annex A rule and preserve its inputs and exact source anchor.

    [REF docs/source/components/ui/nbc105_annex_a.py.md]
    """
    title, page, _ = _CHECKS[operation]
    spec = annex_operation_input_spec("A", operation)
    inputs = {}
    for key in spec["template"]:
        raw = fields.get(key, "").strip()
        if not raw:
            if key in spec["required"] or key == "boundary_below":
                raise ValueError(f"Enter {_label(key)}.")
            continue
        try:
            if key in _BOOLEAN_FIELDS:
                value = _DECISIONS[raw]
            elif key in _INTEGERS:
                value = int(raw)
            else:
                value = float(raw)
                if not isfinite(value):
                    raise ValueError("nonfinite input")
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Enter a valid value for {_label(key)}.") from exc
        inputs[key] = value
    result = run_annex_operation("A", operation, inputs)
    return {**result, "review": title, "printed_page": page, "source_url": source_url(page),
            "inputs": {**spec["template"], **inputs}, "project_evidence": evidence.strip() or None}


def _summary(value, indent=""):
    if isinstance(value, dict):
        return "\n".join(f"{indent}{_label(key)}  {_summary(item, indent + '    ')}"
                         for key, item in value.items() if key != "scope")
    if type(value) is bool:
        return "Yes" if value else "No"
    if value is None:
        return "Not available"
    if isinstance(value, float):
        return format(value, ",.7g")
    if isinstance(value, list):
        return ", ".join(item.replace("_", " ").lower() for item in value) if value else "None"
    return str(value)


def _checks_panel(panel):
    labels = {check[0]: key for key, check in _CHECKS.items()}
    choice = ttk.Combobox(panel, values=tuple(labels), state="readonly", width=51)
    choice.pack(anchor="w")
    note = StringVar(panel)
    ttk.Label(panel, textvariable=note, wraplength=865).pack(anchor="w", pady=7)
    grid = ttk.Frame(panel)
    grid.pack(fill="x")
    evidence_row = ttk.Frame(panel)
    evidence_row.pack(fill="x", pady=(9, 1))
    evidence = StringVar(panel)
    ttk.Label(evidence_row, text="Project evidence reference").pack(side="left")
    ttk.Entry(evidence_row, textvariable=evidence).pack(side="left", fill="x", expand=True, padx=7)
    caption = ttk.Frame(panel)
    caption.pack(fill="x", pady=5)
    output = ScrolledText(panel, height=10, wrap="word", state="disabled")
    output.pack(fill="both", expand=True)
    fields, cache = {}, {}
    active = None
    latest = None

    def show(message, receipt=None):
        nonlocal latest
        latest = receipt
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", message)
        output.configure(state="disabled")
        save.configure(state="normal" if receipt else "disabled")

    def reset(*_):
        status.set("")
        show("")

    def switch(_event=None):
        nonlocal active
        if active is not None:
            cache[active] = {name: value.get() for name, value in fields.items()}
        active = labels[choice.get()]
        for child in grid.winfo_children():
            child.destroy()
        fields.clear()
        note.set(_CHECKS[active][2])
        schema = annex_operation_input_spec("A", active)
        for i, key in enumerate(schema["template"]):
            row, column = divmod(i, 2)
            label = _label(key)
            if key not in schema["required"] and key != "boundary_below":
                label += " (if applicable)"
            ttk.Label(grid, text=label).grid(row=row, column=column * 2, sticky="w", padx=(0, 8), pady=4)
            field = StringVar(panel, value=cache.get(active, {}).get(key, ""))
            widget = (ttk.Combobox(grid, textvariable=field, values=tuple(_DECISIONS), state="readonly", width=10)
                      if key in _BOOLEAN_FIELDS else ttk.Entry(grid, textvariable=field, width=12))
            widget.grid(row=row, column=column * 2 + 1, sticky="w", padx=(0, 24), pady=4)
            field.trace_add("write", reset)
            fields[key] = field
        reset()

    def check():
        try:
            receipt = calculate(active, {key: value.get() for key, value in fields.items()}, evidence.get())
        except (ValueError, OverflowError) as exc:
            show(str(exc))
            return
        result = receipt["result"]
        summary = _summary(result) if isinstance(result, dict) else f"Diagonal reinforcement required  {_summary(result)}"
        show(f"{receipt['review']}\nPrinted page {receipt['printed_page']}\n\n{summary}", receipt)

    def save_review():
        path = filedialog.asksaveasfilename(parent=panel, title="Save Annex A review", defaultextension=".json",
                                            filetypes=[("JSON review", "*.json")], initialfile="NBC105_Annex_A_Review.json")
        if path:
            try:
                atomic_json(Path(path), latest)
            except OSError as exc:
                status.set(f"Could not save the review. {exc}")
            else:
                status.set("Review saved with inputs, results and source.")

    status = StringVar(panel)
    ttk.Button(caption, text="Calculate", command=check).pack(side="left")
    ttk.Button(caption, text="Open code page", command=lambda: open_source(_CHECKS[active][1])
               ).pack(side="left", padx=6)
    save = ttk.Button(caption, text="Save review JSON", command=save_review, state="disabled")
    save.pack(side="left")
    ttk.Label(caption, textvariable=status).pack(side="left", padx=7)
    ttk.Label(panel, text="Reference calculations. Member design and drawing verification require project evidence."
              ).pack(anchor="w", pady=(5, 0))
    choice.bind("<<ComboboxSelected>>", switch)
    evidence.trace_add("write", reset)
    choice.current(0)
    switch()


def launch(parent=None):
    """Open the same Annex A review in all three interfaces. [REF docs/source/components/ui/nbc105_annex_a.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("1080x670")
    window.minsize(930, 555)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    checks = ttk.Frame(book, padding=12)
    references = ttk.Frame(book, padding=12)
    book.add(checks, text="Calculations")
    book.add(references, text="Code reference")
    _checks_panel(checks)
    reference_table(references, _REFERENCES, "Annex A clause and topic")
    return window


if __name__ == "__main__":
    launch().mainloop()
