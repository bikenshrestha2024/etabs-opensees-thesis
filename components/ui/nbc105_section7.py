"""Shared desktop review for NBC 105:2025 Section 7.

[REF docs/source/components/ui/nbc105_section7.py.md]
"""
from __future__ import annotations

import math
from tkinter import StringVar, Text, Tk, Toplevel, ttk

from components.nbc105 import clause_07_missing_mass as missing_mass
from components.nbc105 import clause_07_modal_response_spectrum as mrsm
from components.ui.nbc105_reference import open_source, reference_table

TITLE = "NBC 105:2025 §7 · Modal Response Spectrum Method"
ACTION = "NBC105_SECTION7_MODAL_RESPONSE_SPECTRUM"
STUDIO_DESCRIPTION = "Review ULS modal forces, directional mass, modal combination and force-only scaling."

_REFERENCES = (
    ("§7.1 · ULS design coefficient", "", "Use the dynamic site spectrum C(Ti) from §4.1.1 and divide by Rμ × Ωu.", 40),
    ("§5.3.3 · Overstrength and Table 5-2", "", "The printed §7.1 definition cites §5.4. The ULS overstrength factors appear under §5.3.3 and Table 5-2.", 32),
    ("§7.2 · Effective weight and modal forces", "", "Use reviewed storey weights and mode shape ordinates to find Wi, Vi and signed floor forces.", 40),
    ("§7.3 · Directional modal mass", "", "Include modes representing at least 90% of the seismic mass in the direction under review.", 40),
    ("§7.3 · Modal selection and missing mass", "", "Exclude modes outside the horizontal resisting system and combine only eligible modes below 33 Hz. Document the correction for higher frequencies.", 41),
    ("§7.4 · Modal combination", "", "Use established CQC or SRSS. With SRSS, sum the magnitudes of closely spaced effects before combining the groups.", 41),
    ("§7.5 · Base shear scaling", "", "If VR is below the ESM V, multiply member forces, storey shears and base reactions by V/VR. Keep drift and displacement at their modal values.", 41),
)


def modal_force_review(*, elastic_ordinate, ductility, overstrength, levels):
    """Calculate ULS modal weight, shear and signed forces for one entered mode.

    [REF NBC105-2025 §§7.1–7.2, printed p. 40]
    """
    if not levels:
        raise ValueError("Enter at least one storey weight and mode shape ordinate.")
    weights, shapes = zip(*levels)
    coefficient = mrsm.modal_design_coefficient(elastic_ordinate, ductility=ductility,
                                               overstrength=overstrength, limit_state="ULS")
    weight = mrsm.modal_effective_weight(weights, shapes)
    base_shear = coefficient * weight
    return {"coefficient": coefficient, "effective_weight_kN": weight, "base_shear_kN": base_shear,
            "story_forces_kN": mrsm.modal_story_forces(weights, shapes, base_shear)}


def combination_review(rows, *, method, damping_ratio=.05):
    """Review one direction from frequencies, modal mass %, signed effects and eligibility flags.

    [REF NBC105-2025 §§7.3–7.4, printed pp. 40–41]
    """
    if not rows or method not in ("CQC", "SRSS"):
        raise ValueError("Enter modal rows and select CQC or SRSS.")
    frequencies, masses, effects, horizontal = zip(*rows)
    if any(type(flag) is not bool for flag in horizontal):
        raise ValueError("Each mode needs a reviewed horizontal-system flag.")
    horizontal_indices = [index for index, flag in enumerate(horizontal) if flag]
    if not horizontal_indices:
        raise ValueError("Include at least one mode from the horizontal resisting system.")
    below_cutoff, _ = missing_mass.split_modes_by_cutoff(frequencies)
    mrsm.modal_mass_coverage(masses)
    effects = [float(effect) for effect in effects]
    if any(not math.isfinite(effect) for effect in effects):
        raise ValueError("Modal effects must be finite.")
    included = tuple(i for i in below_cutoff if horizontal[i])
    accepted = set(included)
    mass = mrsm.modal_mass_participation_profile(
        [float(value) if i in accepted else 0.0 for i, value in enumerate(masses)])
    correction = missing_mass.missing_mass_gate([frequencies[i] for i in horizontal_indices],
                                                [masses[i] for i in horizontal_indices])

    combined = None
    groups = ()
    if included:
        modal_effects = [effects[i] for i in included]
        modal_freqs = [float(frequencies[i]) for i in included]
        if method == "SRSS":
            indices = mrsm.srss_close_mode_groups(modal_freqs)
            combined = mrsm.srss(math.fsum(abs(modal_effects[i]) for i in group) for group in indices)
            groups = tuple(tuple(included[i] + 1 for i in group) for group in indices)
        else:
            from components.response_spectrum.model_analysis import combine, cqc_matrix

            combined = float(combine(modal_effects, cqc_matrix([math.tau * f for f in modal_freqs], damping_ratio)))
    return {"combined_response": combined, "included_indices": included, "mass": mass,
            "missing_mass": correction, "srss_groups": groups}


def _fields(panel, fields):
    row = ttk.Frame(panel)
    row.pack(fill="x", pady=(0, 8))
    values = []
    for label, default, options in fields:
        value = StringVar(row, default)
        ttk.Label(row, text=label).pack(side="left", padx=(0, 5))
        entry = (ttk.Combobox(row, textvariable=value, values=options, state="readonly", width=6)
                 if options else ttk.Entry(row, textvariable=value, width=10))
        entry.pack(side="left", padx=(0, 15))
        values.append(value)
    return values


def _paste_box(panel, prompt):
    ttk.Label(panel, text=prompt, wraplength=860).pack(anchor="w", pady=(0, 4))
    box = Text(panel, height=5, width=55)
    box.pack(fill="x")
    return box


def _read_rows(box, columns):
    rows = []
    for number, line in enumerate(box.get("1.0", "end").splitlines(), 1):
        if line.strip():
            row = [cell.strip() for cell in line.replace("\t", ",").split(",")]
            if len(row) != columns or not all(row):
                raise ValueError(f"Input line {number} needs {columns} comma-separated or tab-separated values.")
            rows.append(row)
    return rows


def _table(panel, headings):
    frame = ttk.Frame(panel)
    frame.pack(fill="both", expand=True, pady=(8, 0))
    columns = tuple(range(len(headings)))
    table = ttk.Treeview(frame, columns=columns, show="headings", height=7)
    for idx, name in enumerate(headings):
        table.heading(idx, text=name)
        table.column(idx, width=110, minwidth=70, anchor="center")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    return table


def _review_controls(panel, title, fields, update, headings, box=None):
    status = StringVar(panel)

    def clear(*_):
        status.set("")
        table.delete(*table.get_children())

    def edit_text(_):
        if box.edit_modified():
            clear()
            box.edit_modified(False)

    def calculate():
        clear()
        try:
            rows, summary = update()
        except (ValueError, ArithmeticError) as error:
            status.set(str(error))
            return
        for row in rows:
            table.insert("", "end", values=tuple(f"{value:.7g}" if isinstance(value, float) else value for value in row))
        status.set(summary)

    ttk.Button(panel, text=title, command=calculate).pack(anchor="w", pady=7)
    ttk.Label(panel, textvariable=status, justify="left", wraplength=860).pack(anchor="w")
    table = _table(panel, headings)
    for field in fields:
        field.trace_add("write", clear)
    if box is not None:
        box.bind("<<Modified>>", edit_text)


def _forces_panel(panel):
    fields = _fields(panel, (("ULS site spectrum C(Ti)", "", ()), ("Ductility Rμ", "", ()),
                             ("Overstrength Ωu", "", ())))
    ttk.Button(panel, text="Open Table 5-2", command=lambda: open_source(32)).pack(anchor="w", pady=(0, 8))
    box = _paste_box(panel, "For one mode, enter one floor per line with weight wj (kN) and the signed mode shape ordinate φji. Use matched inputs for the same direction.")

    def calculate():
        ordinate, ductility, overstrength = [field.get() for field in fields]
        levels = _read_rows(box, 2)
        answer = modal_force_review(elastic_ordinate=ordinate, ductility=ductility,
                                    overstrength=overstrength, levels=levels)
        rows = [(i, float(weight), float(shape), force) for i, ((weight, shape), force)
                in enumerate(zip(levels, answer["story_forces_kN"]), 1)]
        summary = (f"Cd = {answer['coefficient']:.7g}   ·   Wi = {answer['effective_weight_kN']:.7g} kN"
                   f"   ·   Vi = {answer['base_shear_kN']:.7g} kN")
        return rows, summary

    _review_controls(panel, "Calculate modal forces", fields, calculate,
                     ("Floor", "wj (kN)", "φji", "Fji (kN)"), box)


def _combination_panel(panel):
    axis, method, damping = _fields(panel, (("Direction", "X", ("X", "Y")),
                                            ("Combination", "CQC", ("CQC", "SRSS")),
                                            ("CQC damping ratio", "0.05", ())))
    box = _paste_box(panel, "Enter one mode per line in extraction order with frequency (Hz), directional mass (%), signed effect in consistent units, and horizontal resisting system (Y or N).")

    def calculate():
        raw = _read_rows(box, 4)
        if any(flag.upper() not in ("Y", "N") for _, _, _, flag in raw):
            raise ValueError("Enter Y or N for the horizontal resisting system in each row.")
        data = [(freq, mass, effect, flag.upper() == "Y") for freq, mass, effect, flag in raw]
        answer = combination_review(data, method=method.get(), damping_ratio=damping.get())
        included = set(answer["included_indices"])
        groups = {i: number for number, group in enumerate(answer["srss_groups"], 1) for i in group}
        profile = answer["mass"]
        correction = answer["missing_mass"]
        rows = []
        for index, ((freq, mass, effect, horizontal), cumulative) in enumerate(
                zip(data, profile["cumulative_percent"])):
            status = ("Combined" if index in included else
                      "Missing mass" if horizontal else "Excluded · non-horizontal")
            rows.append((index + 1, float(freq), float(mass), cumulative, float(effect), status,
                         groups.get(index + 1, "")))
        first = profile["reached_90_at_mode"]
        coverage = f"90% reached at mode {first}" if first else "Below 90% in combined modes"
        response = answer["combined_response"]
        magnitude = f"{method.get()} modal magnitude = {response:.7g}" if response is not None else "No combined response"
        summary = f"{axis.get()} · {profile['total_percent']:.7g}% included · {coverage}\n{magnitude}"
        if correction["modes_at_or_above_33_Hz"]:
            summary += "\nMissing-mass correction required. The modal magnitude excludes that correction."
        return rows, summary

    _review_controls(panel, "Check participation and combine", (axis, method, damping), calculate,
                     ("Mode", "Frequency (Hz)", "Mass (%)", "Included cumulative (%)", "Signed effect",
                      "Treatment", "SRSS group"), box)


def _scaling_panel(panel):
    shears = _fields(panel, (("ESM base shear V (kN)", "", ()),
                            ("Combined MRSM base shear VR (kN)", "", ())))
    response_fields = _fields(panel, (("Member force", "", ()), ("Storey shear", "", ()),
                                      ("Base reaction", "", ()), ("Drift", "", ()), ("Displacement", "", ())))
    ttk.Label(panel, text="V and VR must use the same direction and limit state. Enter any responses you wish to check.",
              wraplength=860).pack(anchor="w")

    def calculate():
        keys = ("member_forces", "story_shears", "base_reactions", "drifts", "displacements")
        values = {key: [float(field.get())] if field.get().strip() else []
                  for key, field in zip(keys, response_fields)}
        answer = mrsm.force_only_scale(esm_shear=shears[0].get(), mrsm_shear=shears[1].get(), **values)
        names = ("Member force", "Storey shear", "Base reaction", "Drift", "Displacement")
        rows = [(name, values[key][0], answer[key][0]) for name, key in zip(names, keys) if values[key]]
        return rows, f"Force scale S = {answer['force_scale_factor']:.7g} · Drift and displacement retain their entered values."

    _review_controls(panel, "Check force-only scaling", (*shears, *response_fields), calculate,
                     ("Response", "Entered", "Reviewed"))


def launch(parent=None):
    """Open the shared modal response review. [REF docs/source/components/ui/nbc105_section7.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("1120x690")
    window.minsize(945, 560)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    for label, build in (("ULS modal forces", _forces_panel),
                         ("Participation and combination", _combination_panel),
                         ("Force-only scaling", _scaling_panel),
                         ("Code reference", lambda panel: reference_table(panel, _REFERENCES, "Clause and topic"))):
        panel = ttk.Frame(book, padding=10)
        book.add(panel, text=label)
        build(panel)
    return window


if __name__ == "__main__":
    launch().mainloop()
