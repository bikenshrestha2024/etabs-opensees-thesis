"""Shared Section 5 dynamics review. [REF docs/source/components/ui/nbc105_section5.py.md]"""
from __future__ import annotations

from tkinter import BooleanVar, StringVar, Text, Tk, Toplevel, filedialog, ttk

from components.nbc105 import clause_05_dynamic_characteristics as dynamics
from components.ui.nbc105_reference import open_source, reference_table
from components.ui.nbc105_section3 import build_eligibility_panel

TITLE = "NBC 105:2025 §5 · Dynamic Characteristics of Structures"
ACTION = "NBC105_SECTION5_DYNAMIC_CHARACTERISTICS"
STUDIO_DESCRIPTION = "Review periods, seismic weight, structural systems, irregularity, drift and accidental eccentricity."

_WALL_SYSTEM = "concrete shear-wall system"
_REFERENCES = (
    ("§5.1–5.1.1 · Fundamental and Rayleigh periods", "The design-action period is the lesser of the Rayleigh period and the amplified empirical estimate.", 28),
    ("§5.1.2 · Empirical period and building height", "Equation 5.1(2) uses H and the structural-system coefficient. Figure 5-1 shows the basement conditions for measuring H.", 29),
    ("§5.1.2–5.1.3 · Wall inputs and amplification", "Review first-storey wall lengths and effective areas by direction. Apply the 1.25 amplification to the empirical period.", 30),
    ("§5.2 · Seismic weight", "Table 5-1 specifies the seismic live-load fractions. Each level takes the loads between adjacent storey mid-heights.", 30),
    ("§5.3.1–5.3.4 · Structural systems and factors", "Use the system and detailing to choose factors by direction. Serviceability ductility factor Rs equals 1.", 31),
    ("§5.3.5 · Flat slabs with shear walls", "Ductile RC walls resist the full design seismic action. Check flat-slab punching shear under design seismic forces.", 31),
    ("§5.3.6 · Columns resting on beams", "Keep these columns outside the lateral-resisting system. Consider vertical action under §4.3 for supporting beams.", 31),
    ("Table 5-2 · Ductility and overstrength", "The table distinguishes systems with similar member types by their structural-system category.", 32),
    ("§5.4.1.1–5.4.1.4 · Vertical irregularity", "Review weak and soft storeys, lateral-force-system extent, and in-plane load-path offsets producing overturning demand.", 33),
    ("§5.4.1.5 · Mass irregularity", "Review consecutive effective masses and any qualifying declared exemptions. The printed rule does not name a percentage denominator.", 34),
    ("§5.4.2.1–5.4.2.3 · Torsion and re-entrant corners", "Use floor-end movements under force applied at the centre of mass. Extreme torsional irregularity requires a revised configuration.", 34),
    ("§5.4.2.4–5.4.2.5 · Diaphragm and out-of-plane offsets", "Review openings, stiffness changes and offsets in the lateral-force path. Figure 5-6 continues on printed page 36.", 35),
    ("§5.5.1–5.5.2 · Design deflections and separation", "Scale the linear elastic design deflection by Rμ at ULS and use the elastic value at SLS. Combine adjacent design deflections by SRSS.", 36),
    ("§5.5.3 · Inter-storey deflection", "Check design drift using the effective stiffness under §3.4.", 37),
    ("§5.6 · Accidental eccentricity", "Apply the signed accidental offsets using the floor dimension perpendicular to the action.", 37),
)


def period_review(*, height_m, system, walls=(), rayleigh_s=None, rayleigh_rows=()):
    """Assemble the directional §5.1 checks from reviewed inputs. [REF NBC105-2025 §5.1, printed pp. 28–30]"""
    aw = dynamics.effective_wall_area_m2(walls, height_m) if system == _WALL_SYSTEM else None
    if rayleigh_rows:
        if rayleigh_s is not None:
            raise ValueError("Use either the reviewed Rayleigh period or the floor data for this calculation.")
        weights, displacements, forces = zip(*rayleigh_rows)
        rayleigh_s = dynamics.rayleigh_period_s(weights, displacements, forces)
    empirical = dynamics.empirical_period_s(height_m, system, aw)
    return {"empirical_s": empirical, "aw_m2": aw, **dynamics.adopted_period_s(empirical, rayleigh_s)}


def floor_table_text(path):
    """Height and Wi, di, Fi lines of a saved Rayleigh check, ready for the floor box.

    [REF NBC105-2025 §5.1.1, printed p. 28]
    [REF docs/source/components/ui/nbc105_section5.py.md]
    """
    from components.nbc105.rayleigh_check import read_floors
    table = read_floors(path)
    return table["height_m"], "\n".join(",".join(f"{v:.10g}" for v in row) for row in table["rows"])


def _field(parent, row, label, variable, choices=(), *, width=20):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
    if choices:
        widget = ttk.Combobox(parent, textvariable=variable, values=choices, width=width, state="readonly")
    else:
        widget = ttk.Entry(parent, textvariable=variable, width=width)
    widget.grid(row=row, column=1, sticky="w", padx=(12, 0))


def _result(parent, wording, variables, callback):
    status = StringVar(parent)

    def run():
        try:
            status.set(callback())
        except (ValueError, OverflowError) as error:
            status.set(str(error))

    for var in variables:
        var.trace_add("write", lambda *_: status.set(""))
    ttk.Button(parent, text=wording, command=run).pack(anchor="w", pady=(8, 4))
    ttk.Label(parent, textvariable=status, justify="left", wraplength=740).pack(anchor="w")
    return status


def _text_rows(parent, row, label):
    ttk.Label(parent, text=label, justify="left").grid(row=row, column=0, sticky="nw", pady=4)
    field = Text(parent, width=39, height=3)
    field.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=4)
    return field


def _parse_rows(field, size, label):
    rows = [tuple(line.split(",")) for line in field.get("1.0", "end").splitlines() if line.strip()]
    if any(len(row) != size or not all(cell.strip() for cell in row) for row in rows):
        raise ValueError(f"{label} requires {size} comma-separated values on each line.")
    return rows


def _periods(panel):
    ttk.Label(panel, text="Review one horizontal direction at a time. Use elastic centre-of-mass displacement without torsion for the Rayleigh check.",
              wraplength=740).pack(anchor="w", pady=(0, 6))
    form = ttk.Frame(panel)
    form.pack(fill="x")
    roof, base, basement, system, supplied_rayleigh = (StringVar(panel) for _ in range(5))
    excluded = BooleanVar(panel)
    for row, (label, variable) in enumerate((("Roof elevation (m)", roof), ("Base elevation (m)", base),
                                             ("Basement height if excluded (m)", basement))):
        _field(form, row, label, variable)
    ttk.Checkbutton(form, text="Basement meets the Figure 5-1 exclusion condition", variable=excluded
                    ).grid(row=3, column=0, columnspan=2, sticky="w", pady=3)
    _field(form, 4, "Empirical structural system", system, (*dynamics.KT_BY_SYSTEM, _WALL_SYSTEM), width=36)
    walls = _text_rows(form, 5, "For a concrete shear-wall system\nOne first-storey Awi (m²), Lwi (m) pair per line")
    _field(form, 6, "Reviewed Rayleigh period (s), if available", supplied_rayleigh)
    rayleigh = _text_rows(form, 7, "Or calculate Rayleigh from floor data\nOne Wi (kN), di (m), Fi (kN) row per line")

    def load():
        path = filedialog.askopenfilename(parent=panel, title="Floor table of one direction",
                                          filetypes=[("Rayleigh check", "Rayleigh_*.csv"), ("CSV", "*.csv")])
        if not path:
            return
        try:
            height, text = floor_table_text(path)
        except (OSError, ValueError) as error:
            status.set(str(error))
            return
        roof.set(f"{height:g}")
        base.set("0")
        supplied_rayleigh.set("")
        rayleigh.delete("1.0", "end")
        rayleigh.insert("1.0", text)

    ttk.Button(panel, text="Load floor table of a saved Rayleigh check…", command=load).pack(anchor="w", pady=(6, 0))

    def calculate():
        if not all(field.get().strip() for field in (roof, base, system)):
            raise ValueError("Enter the roof and base elevations and select an empirical structural system.")
        basement_height = float(basement.get()) if excluded.get() else 0.0
        if excluded.get() and not 0 < basement_height < float(roof.get()) - float(base.get()):
            raise ValueError("The excluded basement height must be positive and smaller than the full building height.")
        height = dynamics.building_height_m(roof.get(), base.get(), basement_height_m=basement_height,
                                             basement_excluded=excluded.get())
        wall_rows = _parse_rows(walls, 2, "Wall data") if system.get() == _WALL_SYSTEM else ()
        result = period_review(height_m=height, system=system.get(), walls=wall_rows,
                               rayleigh_s=supplied_rayleigh.get().strip() or None,
                               rayleigh_rows=_parse_rows(rayleigh, 3, "Rayleigh floor data"))
        lines = [f"H = {height:.6g} m   ·   Empirical = {result['empirical_s']:.6g} s   ·   Amplified = {result['amplified_s']:.6g} s"]
        if result["aw_m2"] is not None:
            lines.append(f"Effective Aw = {result['aw_m2']:.6g} m².")
        if result["adopted_s"] is None:
            lines.append("Provide the Rayleigh period or floor data to determine the adopted period.")
        else:
            lines.append(f"Rayleigh = {result['rayleigh_s']:.6g} s   ·   Adopted = {result['adopted_s']:.6g} s.")
        return "\n".join(lines)

    status = _result(panel, "Check fundamental period", (roof, base, basement, excluded, system, supplied_rayleigh), calculate)
    for field in (walls, rayleigh):
        field.bind("<<Modified>>", lambda event: _clear_modified(event.widget, status))


def _clear_modified(widget, status):
    if widget.edit_modified():
        status.set("")
        widget.edit_modified(False)


def _seismic_weight(panel):
    ttk.Label(panel, text="Use reviewed loads for the level between adjacent storey mid-heights. Enter zero for categories absent at that level.",
              wraplength=740).pack(anchor="w", pady=(0, 6))
    form = ttk.Frame(panel)
    form.pack(fill="x")
    entries = [StringVar(panel) for _ in range(4)]
    factors = [1.0, *[dynamics.LIVE_LOAD_FACTORS[category] for category in ("storage", "other", "roof")]]
    for row, (label, field, factor) in enumerate(zip(("Dead loads", "Storage live loads", "Other live loads",
                                                     "Roof live loads"), entries, factors)):
        _field(form, row, f"{label} (kN)", field)
        ttk.Label(form, text=f"× {factor:.2f}").grid(row=row, column=2, padx=12, sticky="w")

    def calculate():
        if any(not field.get().strip() for field in entries):
            raise ValueError("Enter a value for each category, including zero for absent loads.")
        weight = dynamics.seismic_weight_kN(*(field.get() for field in entries))
        return f"Table 5-1 seismic weight Wi = {weight:.8g} kN."

    _result(panel, "Calculate seismic weight", entries, calculate)
    ttk.Button(panel, text="Open Table 5-1", command=lambda: open_source(30)).pack(anchor="w", pady=10)


def _system_factors(panel):
    rows = [dynamics.table_5_2_system_factors(number) for number in range(1, 22)]
    systems = {f"{row['row']:02d} · {row['system']}": row for row in rows}
    ttk.Label(panel, text="Select the reviewed Table 5-2 row independently for X and Y. Verify that the actual detailing qualifies for each system.",
              wraplength=740).pack(anchor="w", pady=(0, 6))
    form = ttk.Frame(panel)
    form.pack(fill="x")
    for row, direction in enumerate(("X", "Y")):
        choice = StringVar(panel)
        _field(form, row * 2, f"Direction {direction}", choice, tuple(systems), width=68)
        factors = StringVar(panel)
        ttk.Label(form, textvariable=factors).grid(row=row * 2 + 1, column=1, sticky="w", padx=12, pady=(0, 10))

        def show(*_, choice=choice, factors=factors):
            result = systems[choice.get()]
            factors.set(f"Rμ = {result['Rmu']:g}    Rs = {result['Rs']:g}    Ωu = {result['Omega_u']:g}    Ωs = {result['Omega_s']:g}")

        choice.trace_add("write", show)
    ttk.Button(panel, text="Open Table 5-2", command=lambda: open_source(32)).pack(anchor="w")


def _flag(irregular):
    return "Irregular for the entered condition." if irregular else "No trigger at the reviewed location."


def _soft(stiffness, above, second, third):
    if bool(second) != bool(third):
        raise ValueError("Enter both additional stiffnesses to evaluate the three-storey mean.")
    three = (above, second, third) if second else None
    finding = _flag(dynamics.soft_story(stiffness, above, three))
    return finding if three else f"Adjacent storey check. {finding} Three-storey mean unevaluated."


def _geometry(first, adjacent):
    result = dynamics.vertical_geometric_irregularity(first, adjacent)
    return f"Extent ratio = {result['ratio']:.6g}. {_flag(result['irregular'])}"


def _mass(first, adjacent, exemption):
    check = dynamics.mass_irregularity((first, adjacent), exempt=(0,) if exemption == "Yes" else None)[0]
    basis = ("Pair exempt by declaration." if check["status"] == "EXEMPT_DECLARED" else _flag(check["irregular"]))
    return (f"{basis}\nDifference relative to lighter mass = {check['difference_over_lighter']:.4%}. "
            f"Relative to heavier mass = {check['difference_over_heavier']:.4%}.")


def _torsion(larger, smaller):
    if float(larger) < float(smaller):
        raise ValueError("Enter the larger displacement first.")
    status = dynamics.torsion_irregularity(larger, smaller)
    return {"EXTREME_TORSION_PROHIBITED": "Extreme torsional irregularity. Revise the configuration.",
            "TORSION_IRREGULAR": "Torsional irregularity.",
            "REGULAR": "No torsional trigger at the reviewed floor."}[status]


def _diaphragm(cutout, gross, current, adjacent):
    result = dynamics.diaphragm_discontinuity_irregularity(cutout or None, gross or None, current or None, adjacent or None)
    area, stiffness = result["cutout"], result["stiffness"]
    area_text = (f"Cutout = {area['ratio']:.4%} of gross area. {_flag(area['irregular'])}"
                 if "ratio" in area else "Cutout check needs both areas.")
    stiffness_text = (f"Stiffness change relative to lower stiffness = {stiffness['change_over_lower']:.4%}. "
                      f"Relative to higher stiffness = {stiffness['change_over_higher']:.4%}. {_flag(stiffness['irregular'])}"
                      if "change_over_lower" in stiffness else "Stiffness change check needs both stiffnesses.")
    return f"{area_text}\n{stiffness_text}"


# Labels in parentheses are optional inputs to the corresponding review.
_IRREGULARITY = {
    "§5.4.1.1 · Weak storey": (("Storey lateral strength (kN)", "Above-storey strength (kN)"),
                                 lambda a, b: _flag(dynamics.weak_story(a, b))),
    "§5.4.1.2 · Soft storey": (("Storey lateral stiffness (kN/m)", "First storey above (kN/m)",
                                 "(Second storey above, kN/m)", "(Third storey above, kN/m)"), _soft),
    "§5.4.1.3 · Vertical geometry": (("Lateral-system extent in one direction (m)", "Adjacent storey extent in the same direction (m)"), _geometry),
    "§5.4.1.4 · In-plane discontinuity": (("In-plane offset magnitude (m)", "Offset produces overturning demand on its support"),
                                          lambda a, b: _flag(dynamics.in_plane_discontinuity_irregularity([(a, b == "Yes")])["irregular"])),
    "§5.4.1.5 · Mass irregularity": (("First effective storey mass (t)", "Adjacent effective storey mass (t)",
                                      "An entered storey has a qualifying exemption"), _mass),
    "§5.4.2.1–2 · Torsion": (("Larger floor-end displacement magnitude (m)", "Smaller floor-end displacement magnitude (m)"), _torsion),
    "§5.4.2.3 · Re-entrant corner": (("Projection along reviewed direction (m)", "Overall dimension in that direction (m)"),
                                    lambda a, b: _flag(dynamics.reentrant_corner_check(a, b)["X"]["irregular"])),
    "§5.4.2.4 · Diaphragm discontinuity": (("(Cutout or open area, m²)", "(Gross enclosed area, m²)",
                                          "(Effective stiffness here, kN/m)", "(Effective stiffness next storey, kN/m)"), _diaphragm),
    "§5.4.2.5 · Out-of-plane offset": (("Out-of-plane offset magnitude in the lateral force path (m)",),
                                     lambda a: _flag(dynamics.out_of_plane_offset_irregularity([a])["irregular"])),
}


def _pick_review(panel, reviews, *, button):
    choice = StringVar(panel, next(iter(reviews)))
    selector = ttk.Combobox(panel, textvariable=choice, values=tuple(reviews), state="readonly", width=58)
    selector.pack(anchor="w", pady=(0, 8))
    body = ttk.Frame(panel)
    body.pack(fill="x")

    def build(_event=None):
        for child in body.winfo_children():
            child.destroy()
        labels, calculate = reviews[choice.get()]
        form = ttk.Frame(body)
        form.pack(fill="x")
        fields = [StringVar(form) for _ in labels]
        for row, (label, field) in enumerate(zip(labels, fields)):
            choices = {"Limit state": ("ULS", "SLS"),
                       "Offset produces overturning demand on its support": ("Yes", "No"),
                       "An entered storey has a qualifying exemption": ("Yes", "No")}.get(label, ())
            _field(form, row, label, field, choices)

        def review():
            values = [field.get().strip() for field in fields]
            for label, value in zip(labels, values):
                if not value and not label.startswith("("):
                    raise ValueError(f"Supply the required input for {label.lower()}.")
            return calculate(*values)

        _result(body, button, fields, review)

    selector.bind("<<ComboboxSelected>>", build)
    build()


def _drift(relative, height, state):
    check = dynamics.interstory_drift_check(relative, height, state)
    finding = "Within limit" if check["pass"] else "Exceeds limit"
    return f"{finding} for the reviewed {state} response. Drift = {check['ratio']:.5%}, limit = {check['limit']:.5%}."


def _deflection(elastic, state, factor):
    if state == "ULS" and not factor:
        raise ValueError("Enter the Table 5-2 ductility factor Rμ for ULS.")
    value = dynamics.uls_design_deflection(elastic, factor if state == "ULS" else 1)
    return f"{state} design horizontal deflection = {value:.6g} m."


def _eccentricity(width):
    negative, positive = dynamics.accidental_eccentricities_m(width)
    return f"Signed accidental eccentricities = {negative:.6g} m and +{positive:.6g} m."


_RESPONSE = {
    "§5.5.3 · Inter-storey drift": (("Reviewed design relative deflection (m)", "Storey height (m)", "Limit state"), _drift),
    "§5.5.1 · Design horizontal deflection": (("Elastic ESM or MRSM deflection (m)", "Limit state", "(Ductility factor Rμ for ULS)"), _deflection),
    "§5.5.2 · Building separation": (("Design deflection of first building (m)", "Design deflection of second building (m)"),
                                   lambda a, b: f"Minimum SRSS separation = {dynamics.separation_gap_m(a, b):.6g} m before construction tolerances."),
    "§5.6 · Accidental eccentricity": (("Floor dimension perpendicular to action (m)",), _eccentricity),
}


def launch(parent=None):
    """Open the shared dynamics review. [REF docs/source/components/ui/nbc105_section5.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("980x690")
    window.minsize(830, 650)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    builders = (
        ("Periods", _periods),
        ("Seismic weight", _seismic_weight),
        ("System factors", _system_factors),
        ("Irregularity", lambda panel: _pick_review(panel, _IRREGULARITY, button="Check irregularity")),
        ("Drift and eccentricity", lambda panel: _pick_review(panel, _RESPONSE, button="Check response")),
        ("Method eligibility (§3)", build_eligibility_panel),
        ("Code reference", lambda panel: reference_table(panel, [(title, "", note, page) for title, note, page in _REFERENCES],
                                                         "Clause and topic")),
    )
    for label, build in builders:
        panel = ttk.Frame(book, padding=10)
        book.add(panel, text=label)
        build(panel)
    return window


if __name__ == "__main__":
    launch().mainloop()
