"""Shared Section 6 equivalent-static review. [REF docs/source/components/ui/nbc105_section6.py.md]"""
from __future__ import annotations

import math
from tkinter import StringVar, Text, Tk, Toplevel, ttk

from components.nbc105 import clause_04_seismic_hazard as hazard
from components.nbc105 import clause_06_equivalent_static as esm
from components.nbc105.clause_03_scope_of_analysis import analysis_method_eligibility
from components.nbc105.clause_05_dynamic_characteristics import accidental_eccentricities_m, table_5_2_system_factors
from components.ui.nbc105_reference import open_source, reference_table
from components.ui.nbc105_section3 import build_eligibility_panel

TITLE = "NBC 105:2025 §6 · Equivalent Static Method"
ACTION = "NBC105_SECTION6_EQUIVALENT_STATIC"
STUDIO_DESCRIPTION = "Review ESM eligibility, base shear, floor forces, eccentric application and deflection scaling."

_REGULARITY = {"Unknown": None, "Regular": False, "Irregular": True}
_FINDINGS = {"PERMITTED": "ESM permitted under §3.2.1 for the entered inputs.",
             "COMPARISON_ONLY": "ULS comparison only under §3.2.1.",
             "NEEDS_INPUT": "More information needed for ULS ESM eligibility under §3.2.1."}
_REFERENCES = (
    ("§6.1.1 · ULS horizontal coefficient", "Use the §4.1.1 ESM elastic spectrum and divide by Rμ × Ωu.", 38),
    ("§6.1.2 · SLS horizontal coefficient", "Use the §4.2 serviceability spectrum and divide by Ωs.", 38),
    ("§5.3 / Table 5-2 · System factors", "The §6.1 overstrength definitions cite §5.4. The overstrength provisions appear in §5.3.3 and Table 5-2.", 32),
    ("§6.2 · Horizontal base shear", "Compute V = Cd × W with the total §5.2 seismic weight.", 38),
    ("§6.3 · Floor forces and exponent k", "Each level receives its share of V by Wi × hi^k. The exponent interpolates from 1 at 0.5 s to 2 at 2.5 s.", 39),
    ("§6.4 · Eccentric application", "Apply the equivalent floor forces simultaneously through eccentric points relative to each floor centre of mass. The print cites §5.7.", 39),
    ("§5.6 · Accidental eccentricity", "The accidental-eccentricity provision cited by §6.4 appears under this heading. Review both signs of 5% of the transverse floor width.", 37),
    ("§6.5 / Table 6-1 · ESM deflection scaling", "Apply the optional storey-count factor kd to ESM deflection magnitudes.", 39),
)


def esm_review(*, direction, limit_state, period_s, soil, zoning, importance, system_row,
               levels, height_m=None, natural_period_s=None, irregular=None):
    """Review one ESM direction with height, seismic weight and optional width per floor.

    [REF NBC105-2025 §§3.2.1, 4.1–4.2, 5.6 and 6, printed pp. 17, 22–27 and 37–39]
    """
    if direction not in ("X", "Y"):
        raise ValueError("Select the X or Y direction.")
    eligibility = analysis_method_eligibility(limit_state=limit_state, height_m=height_m,
                                               period_s=natural_period_s, irregular=irregular)
    state = eligibility["limit_state"]
    method_finding = next(row for row in eligibility["methods"] if row["method"] == "ESM")
    levels = list(levels)
    if not levels:
        raise ValueError("Enter at least one floor height and seismic weight.")
    heights, weights, widths = zip(*levels)
    heights = [float(value) for value in heights]
    weights = [float(value) for value in weights]
    if any(upper <= lower for lower, upper in zip(heights, heights[1:])):
        raise ValueError("Enter floor heights in strictly increasing order from the base.")
    factors = table_5_2_system_factors(system_row)
    spectrum_fn = hazard.elastic_site_spectrum if state == "ULS" else hazard.serviceability_spectrum
    spectrum = spectrum_fn(period_s, soil, zoning, importance, method="equivalent_static")
    coefficient = esm.base_shear_coefficient(
        spectrum, limit_state=state, overstrength=factors["Omega_u"] if state == "ULS" else factors["Omega_s"],
        ductility=factors["Rmu"] if state == "ULS" else None)
    total_weight = math.fsum(weights)
    base = esm.base_shear(coefficient, total_weight)
    k = esm.distribution_exponent(period_s)
    forces = esm.distribute_forces(base, weights, heights, k)
    rows = []
    for height, weight, width, force in zip(heights, weights, widths, forces):
        offsets = None if width is None else accidental_eccentricities_m(width)
        moments = None if offsets is None else tuple(
            esm.eccentric_floor_moment_kNm(force, offset, direction) for offset in offsets)
        rows.append({"height_m": height, "weight_kN": weight, "force_kN": force,
                     "offsets_m": offsets, "moments_kNm": moments})
    return {"elastic_ordinate": spectrum, "coefficient": coefficient, "base_shear_kN": base,
            "total_weight_kN": total_weight, "k": k, "kd": esm.esm_deflection_factor(len(rows)),
            "eligibility": method_finding, "rows": rows}


def _fields(frame, specifications, *, value_width=17):
    variables = {}
    for index, (key, label, default, options) in enumerate(specifications):
        row, group = divmod(index, 2)
        column = group * 2
        variable = variables[key] = StringVar(frame, default)
        ttk.Label(frame, text=label).grid(row=row, column=column, sticky="w", padx=(0, 7), pady=3)
        widget = (ttk.Combobox(frame, textvariable=variable, values=options, state="readonly", width=value_width - 2)
                  if options else ttk.Entry(frame, textvariable=variable, width=value_width))
        widget.grid(row=row, column=column + 1, sticky="w", padx=(0, 20))
    return variables


def _parse_levels(box):
    levels = []
    for index, line in enumerate(box.get("1.0", "end").splitlines(), 1):
        if not line.strip():
            continue
        cells = tuple(part.strip() for part in line.split(","))
        if len(cells) not in (2, 3) or not all(cells[:2]):
            raise ValueError(f"Floor input line {index} needs a height and seismic weight, with optional width.")
        height, weight = cells[:2]
        width = cells[2] if len(cells) == 3 else ""
        levels.append((height, weight, width or None))
    return levels


def _force_panel(panel):
    form = ttk.Frame(panel)
    form.pack(fill="x")
    fields = _fields(form, (
        ("state", "Limit state", "ULS", ("ULS", "SLS")),
        ("direction", "Action direction", "X", ("X", "Y")),
        ("period", "Adopted design T₁ (s)", "", ()),
        ("natural", "Natural period for §3 (s)", "", ()),
        ("soil", "Reviewed soil class", "", tuple("ABCD")),
        ("height", "Building height for §3 (m)", "", ()),
        ("zone", "Reviewed zoning factor Z", "", ()),
        ("regularity", "Structural regularity", "Unknown", tuple(_REGULARITY)),
        ("importance", "Reviewed importance factor I", "", ()),
    ))
    systems = {f"{row['row']:02d} · {row['system']}": row["row"]
               for row in (table_5_2_system_factors(index) for index in range(1, 22))}
    system_row = StringVar(panel)
    system_frame = ttk.Frame(panel)
    system_frame.pack(fill="x", pady=5)
    ttk.Label(system_frame, text="Structural system · Table 5-2").pack(side="left", padx=(0, 8))
    ttk.Combobox(system_frame, textvariable=system_row, values=tuple(systems), state="readonly", width=58
                 ).pack(side="left", fill="x", expand=True, padx=(0, 8))
    ttk.Button(system_frame, text="Open Table 5-2", command=lambda: open_source(32)).pack(side="left")
    ttk.Label(panel, text="One floor per line, from lowest to highest. Enter height above base (m), seismic weight Wi (kN), and optional transverse width b (m).",
              wraplength=840).pack(anchor="w", pady=(4, 2))
    levels = Text(panel, height=4, width=62)
    levels.pack(fill="x")

    status = StringVar(panel)
    detail = StringVar(panel)
    table = ttk.Treeview(panel, columns=("height", "weight", "force", "offset", "negative", "positive"),
                         show="headings", height=6)
    for key, heading, width in zip(
            ("height", "weight", "force", "offset", "negative", "positive"),
            ("Height (m)", "Wi (kN)", "Fi (kN)", "|e| (m)", "Mz at −e (kN·m)", "Mz at +e (kN·m)"),
            (90, 100, 100, 90, 130, 130)):
        table.heading(key, text=heading)
        table.column(key, width=width, anchor="e")
    scrollbar = ttk.Scrollbar(panel, command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)

    def clear(*_):
        status.set("")
        detail.set("")
        table.delete(*table.get_children())

    def edited(_event):
        if levels.edit_modified():
            clear()
            levels.edit_modified(False)

    def calculate():
        clear()
        values = {key: variable.get().strip() for key, variable in fields.items()}
        if not all(values[key] for key in ("period", "soil", "zone", "importance")) or not system_row.get():
            status.set("Enter the adopted period, reviewed site inputs and Table 5-2 structural system.")
            return
        try:
            report = esm_review(direction=values["direction"], limit_state=values["state"], period_s=values["period"],
                                soil=values["soil"], zoning=values["zone"], importance=values["importance"],
                                system_row=systems[system_row.get()], levels=_parse_levels(levels),
                                height_m=values["height"] or None, natural_period_s=values["natural"] or None,
                                irregular=_REGULARITY[values["regularity"]])
        except (ValueError, ArithmeticError) as error:
            status.set(str(error))
            return
        for row in report["rows"]:
            offsets = row["offsets_m"]
            moments = row["moments_kNm"]
            numeric = [row["height_m"], row["weight_kN"], row["force_kN"]]
            eccentric = (f"{offsets[1]:.6g}", *(f"{moment:+.6g}" for moment in moments)) if moments else ("", "", "")
            table.insert("", "end", values=(*(f"{value:.6g}" for value in numeric), *eccentric))
        transverse = "Y" if values["direction"] == "X" else "X"
        ordinate = "C(T₁)" if values["state"] == "ULS" else "Cs(T₁)"
        status.set(f"{_FINDINGS[report['eligibility']['status']]}   ·   {ordinate} = {report['elastic_ordinate']:.6g}   ·   Cd = {report['coefficient']:.6g}")
        detail.set(f"W = {report['total_weight_kN']:.6g} kN   ·   V = {report['base_shear_kN']:.6g} kN   ·   k = {report['k']:.4g}   ·   kd = {report['kd']:.4g}\n"
                   f"Moments shown for positive {values['direction']} loading at signed {transverse} offsets. Blank cells require a reviewed floor width.")

    for variable in (*fields.values(), system_row):
        variable.trace_add("write", clear)
    levels.bind("<<Modified>>", edited)
    ttk.Button(panel, text="Calculate base shear and floor forces", command=calculate).pack(anchor="w", pady=7)
    ttk.Label(panel, textvariable=status, wraplength=840).pack(anchor="w")
    ttk.Label(panel, textvariable=detail, justify="left", wraplength=840).pack(anchor="w", pady=(2, 6))
    scrollbar.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)


def _deflection_panel(panel):
    inputs = _fields(panel, (("storeys", "Number of storeys", "", ()),
                              ("deflection", "ESM design deflection (m)", "", ())))
    result = StringVar(panel)
    ttk.Label(panel, text="Enter the design deflection before applying the optional Table 6-1 reduction (§5.5.1 gives the design-deflection basis).",
              wraplength=840).grid(row=1, column=0, columnspan=4, sticky="w", pady=8)

    def calculate():
        try:
            kd = esm.esm_deflection_factor(int(inputs["storeys"].get()))
            displacement = float(inputs["deflection"].get())
            if not math.isfinite(displacement):
                raise ValueError("Enter a finite design deflection.")
        except ValueError as error:
            result.set(str(error))
            return
        result.set(f"kd = {kd:g}   ·   Reduced ESM deflection magnitude = {kd * abs(displacement):.7g} m.")

    for field in inputs.values():
        field.trace_add("write", lambda *_: result.set(""))
    ttk.Button(panel, text="Apply optional kd", command=calculate).grid(row=2, column=0, sticky="w")
    ttk.Button(panel, text="Open Table 6-1", command=lambda: open_source(39)).grid(row=2, column=1, sticky="w")
    ttk.Label(panel, textvariable=result).grid(row=3, column=0, columnspan=4, sticky="w", pady=8)


def launch(parent=None):
    """Open the shared ESM review. [REF docs/source/components/ui/nbc105_section6.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("1030x720")
    window.minsize(865, 640)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    for title, build in (("Base shear and floor forces", _force_panel),
                         ("Deflection scaling", _deflection_panel),
                         ("Method eligibility (§3)", build_eligibility_panel),
                         ("Code reference", lambda panel: reference_table(panel, [(title, "", note, page)
                                                                                   for title, note, page in _REFERENCES],
                                                                          "Clause and topic"))):
        panel = ttk.Frame(book, padding=10)
        book.add(panel, text=title)
        build(panel)
    return window


if __name__ == "__main__":
    launch().mainloop()
