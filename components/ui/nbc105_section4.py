"""Shared Section 4 seismic hazard review. [REF docs/source/components/ui/nbc105_section4.py.md]"""
from __future__ import annotations

from tkinter import BooleanVar, StringVar, Text, Tk, Toplevel, ttk

from components.nbc105 import clause_04_seismic_hazard as hazard
from components.nbc105.annex_c_zoning import load_table_c1_project_rows
from components.nonlinear_time_history.nbc105_horizontal_input import TRIGGERS, vertical_acceleration_review
from components.ui.nbc105_reference import open_source, reference_table
from components.ui.nbc105_section3 import build_eligibility_panel

TITLE = "NBC 105:2025 §4 · Seismic Hazard"
ACTION = "NBC105_SECTION4_SEISMIC_HAZARD"
STUDIO_DESCRIPTION = "Review site hazard, horizontal spectra, vertical-action triggers and §3 method eligibility."

_IMPORTANCE_CLASSES = {"I": 1, "II": 2, "III": 3}
_FEATURE_ANSWERS = {"Unknown": None, "Yes": True, "No": False}
_VERTICAL_STATUS = {
    "VERTICAL_ACTION_CONSIDERATION_TRIGGERED": "Consider vertical seismic action under §4.3.",
    "INCOMPLETE_REVIEW_NO_VERTICAL_EXCLUSION": "Applicability is unresolved. Review the unknown conditions.",
    "NO_CLAUSE_4_3_TRIGGER_DECLARED_REVIEW_REQUIRED": "No §4.3 trigger declared. Verify these conditions before deciding on vertical action.",
}
# Topic, summary, printed page, and occurrence in the government PDF.
_REFERENCES = (
    ("§4 · Seismic hazard", "This section defines the site hazard and elastic spectra. Check method eligibility under §3.", 21, 1),
    ("§4.1.1 · Horizontal elastic site spectrum", "C(T) = Ch(T) × Z × I. The ESM curve is in Figure 4-1.", 22, 1),
    ("§4.1.2 · Spectral shape factor", "Figure 4-2 shows the modal response spectrum and time-history curve.", 23, 1),
    ("§4.1.2–4.1.3 · Spectral parameters and site class", "Table 4-1 gives shape parameters. Buildings over 40 m require Vs,30.", 24, 1),
    ("§4.1.3.2 · Soil classes A–D", "Table 4-2 defines site classes by Vs,30 and N-SPT.", 25, 1),
    ("§4.1.3.3 · Kathmandu Valley soil default", "Table 4-3 lists the locations subject to the Soil D default unless tests to 30 m demonstrate another class.", 26, 1),
    ("§4.1.4 · Seismic zoning factor", "Use Annex C Table C-1 for listed municipalities.", 26, 1),
    ("Figure 4-3 · Seismic zoning map", "The map shows the seismic zoning contours for Nepal.", 25, 2),
    ("§4.1.5 · Importance classes", "Table 4-4 gives I = 1.0, 1.25 or 1.5. Its disaster-shelter footnote sets I = 1.5 for qualifying Class II facilities.", 26, 2),
    ("§4.2 · Serviceability spectrum", "The horizontal elastic spectrum coefficient for serviceability is Cs(T) = 0.20 × C(T).", 27, 1),
    ("§4.3 · Vertical elastic spectrum", "Consider vertical action for any of the five listed conditions. The elastic coefficient is Cv(Tv) = 2Z/3.", 27, 1),
    ("Annex C Table C-1 · Verified zoning rows", "The available transcription covers selected rows on this page, including Kirtipur Nagarpalika (serial 346, Z = 0.35).", 106, 1),
)


def spectral_point_review(*, period_s, soil, zoning_z, importance_class, shelter=False):
    """Evaluate both horizontal branches at one period. [REF NBC105-2025 §4.1–4.2]"""
    importance = hazard.importance_factor(importance_class, disaster_shelter=shelter)
    rows = []
    for label, method in (("ESM", "equivalent_static"), ("MRSM / NLTHA", "dynamic")):
        rows.append((
            label,
            hazard.spectral_shape_factor(period_s, soil, method=method),
            hazard.elastic_site_spectrum(period_s, soil, zoning_z, importance, method=method),
            hazard.serviceability_spectrum(period_s, soil, zoning_z, importance, method=method),
        ))
    return {"importance": importance, "rows": rows}


def _field(parent, row, label, variable, choices=(), *, width=20):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
    if choices:
        widget = ttk.Combobox(parent, textvariable=variable, values=choices, width=width, state="readonly")
    else:
        widget = ttk.Entry(parent, textvariable=variable, width=width)
    widget.grid(row=row, column=1, sticky="w", padx=(12, 0))
    return widget


def _horizontal(panel, zoning):
    form = ttk.Frame(panel)
    form.pack(fill="x")
    period, soil, importance_class = (StringVar(panel) for _ in range(3))
    shelter = BooleanVar(panel)
    _field(form, 0, "Oscillator period T (s)", period)
    _field(form, 1, "Reviewed soil class", soil, tuple("ABCD"))
    _field(form, 2, "Zoning factor Z", zoning)
    _field(form, 3, "Importance class (§4.1.5)", importance_class, tuple(_IMPORTANCE_CLASSES))
    shelter_check = ttk.Checkbutton(form, text="Class II facility used as a disaster shelter", variable=shelter,
                                    state="disabled")
    shelter_check.grid(row=4, column=0, columnspan=2, sticky="w", pady=4)

    zoning_box = ttk.LabelFrame(panel, text="Annex C Table C-1", padding=8)
    zoning_box.pack(fill="x", pady=(8, 0))
    location = StringVar(panel)
    source = StringVar(panel, "Choose a verified entry or enter the reviewed zoning factor for your site.")
    try:
        verified = {
            f"{row['district']} · {row['local_unit']} (SN {sn})": row
            for sn, row in load_table_c1_project_rows()["rows"].items()
        }
    except (OSError, ValueError, KeyError) as error:
        verified = {}
        source.set(f"Verified zoning entries unavailable. Enter Z from the reviewed source. {error}")
    locations = ttk.Combobox(zoning_box, textvariable=location, values=tuple(verified),
                             state="readonly" if verified else "disabled", width=53)
    locations.grid(row=0, column=0, sticky="ew")
    zoning_box.columnconfigure(0, weight=1)
    use_z = ttk.Button(zoning_box, text="Use verified Z", state="disabled")
    use_z.grid(row=0, column=1, padx=6)
    ttk.Button(zoning_box, text="Open Table C-1", command=lambda: open_source(106)).grid(row=0, column=2)
    ttk.Label(zoning_box, textvariable=source, wraplength=740).grid(row=1, column=0, columnspan=3,
                                                                   sticky="w", pady=(5, 0))
    locations.bind("<<ComboboxSelected>>", lambda _: use_z.configure(state="normal"))

    def use_verified_z():
        row = verified[location.get()]
        zoning.set(row["value"])
        source.set(f"Z = {row['value']} from Table C-1, serial {row['sn']} · {row['local_unit']}.")

    use_z.configure(command=use_verified_z)
    zoning.trace_add("write", lambda *_: source.set("Check Z against the reviewed site source."))
    result = StringVar(panel, "Enter the reviewed site inputs to calculate both branches.")
    table = ttk.Treeview(panel, columns=("method", "ch", "c", "cs"), show="headings", height=2)
    for key, heading, width in (("method", "Spectrum branch", 220), ("ch", "Ch(T)", 125),
                                ("c", "C(T) · fraction of g", 160), ("cs", "Cs(T) · fraction of g", 160)):
        table.heading(key, text=heading)
        table.column(key, width=width)

    def invalidate(*_):
        table.delete(*table.get_children())
        result.set("Calculate with the current inputs.")

    def choose_class(*_):
        shelter_check.configure(state="normal" if importance_class.get() == "II" else "disabled")
        if importance_class.get() != "II":
            shelter.set(False)

    def calculate():
        invalidate()
        if not all(field.get().strip() for field in (period, soil, zoning, importance_class)):
            result.set("Enter the period, soil class, zoning factor and importance class.")
            return
        try:
            report = spectral_point_review(period_s=period.get(), soil=soil.get(), zoning_z=zoning.get(),
                                           importance_class=_IMPORTANCE_CLASSES[importance_class.get()],
                                           shelter=shelter.get())
        except ValueError as error:
            result.set(str(error))
            return
        for method, *values in report["rows"]:
            table.insert("", "end", values=(method, *(f"{value:.6g}" for value in values)))
        result.set(f"I = {report['importance']:g} · Elastic spectrum ordinates under §4.1 and §4.2.")

    importance_class.trace_add("write", choose_class)
    for field in (period, soil, zoning, importance_class, shelter):
        field.trace_add("write", invalidate)
    ttk.Button(panel, text="Calculate spectra", command=calculate).pack(anchor="w", pady=8)
    ttk.Label(panel, textvariable=result, wraplength=740).pack(anchor="w", pady=(0, 5))
    table.pack(fill="x")


def _soil(panel):
    measurement = ttk.LabelFrame(panel, text="Table 4-2 · Site measurements", padding=8)
    measurement.pack(fill="x")
    height, vs30, n_spt = (StringVar(panel) for _ in range(3))
    for row, (label, value) in enumerate((("Building height (m)", height), ("Vs,30 (m/s)", vs30), ("N-SPT", n_spt))):
        _field(measurement, row, label, value)
    ttk.Label(measurement, text="Optional layer profile for the top 30 m\nOne thickness (m), velocity (m/s) pair per line",
              justify="left").grid(row=3, column=0, sticky="nw", pady=4)
    layers = Text(measurement, width=25, height=3)
    layers.grid(row=3, column=1, sticky="w", padx=(12, 0))
    classification = StringVar(panel)
    profile = StringVar(panel)

    def calculate_vs30():
        try:
            pairs = [line.split(",") for line in layers.get("1.0", "end").splitlines() if line.strip()]
            if any(len(pair) != 2 for pair in pairs):
                raise ValueError("Enter one thickness and one velocity separated by a comma on each line.")
            result = hazard.vs30_from_layers(pairs)
        except ValueError as error:
            profile.set(str(error))
            return
        vs30.set(str(result))
        profile.set(f"Used the layer profile to calculate Vs,30 = {result:.6g} m/s.")

    def classify():
        try:
            result = hazard.select_soil_type(height_m=height.get(), vs30=vs30.get().strip() or None,
                                             n_spt=n_spt.get().strip() or None)
        except ValueError as error:
            classification.set(str(error))
            return
        basis = {"Vs30": "Vs,30", "N_SPT": "N-SPT"}.get(result["basis"])
        missing_vs30 = any(issue.startswith(hazard.VS30_REQUIRED_ISSUE_CODE) for issue in result["issues"])
        if missing_vs30:
            note = f"Indicative Soil {result['soil']} from N-SPT. " if result["soil"] else ""
            classification.set(note + "§4.1.3.1 requires Vs,30 for buildings over 40 m.")
        elif result["soil"]:
            suffix = "\n" + "\n".join(result["issues"]) if result["issues"] else ""
            classification.set(f"Soil {result['soil']} · basis: {basis}." + suffix)
        else:
            classification.set("Enter Vs,30 or N-SPT to classify the site.")

    for field in (height, vs30, n_spt):
        field.trace_add("write", lambda *_: classification.set(""))
    layers.bind("<Key>", lambda _: profile.set(""))
    ttk.Button(measurement, text="Use calculated Vs,30", command=calculate_vs30).grid(row=4, column=1,
                                                                                   sticky="w", pady=4)
    ttk.Label(measurement, textvariable=profile, wraplength=740).grid(row=5, column=0, columnspan=2, sticky="w")
    ttk.Button(measurement, text="Classify measured site", command=classify).grid(row=6, column=0, sticky="w")
    ttk.Label(measurement, textvariable=classification, wraplength=740).grid(row=7, column=0, columnspan=2,
                                                                             sticky="w", pady=(4, 0))

    valley = ttk.LabelFrame(panel, text="Table 4-3 · Kathmandu Valley Soil D default", padding=8)
    valley.pack(fill="x", pady=8)
    district, municipality, ward = (StringVar(panel) for _ in range(3))
    for row, (label, value) in enumerate((("District", district), ("Municipality", municipality),
                                          ("Ward (where applicable)", ward))):
        _field(valley, row, label, value, width=34)
    default = StringVar(panel)

    def check_default():
        if not district.get().strip() or not municipality.get().strip():
            default.set("Enter the district and municipality.")
            return
        try:
            ward_number = int(ward.get()) if ward.get().strip() else None
            if ward_number is not None and ward_number < 1:
                raise ValueError("Ward must be a positive integer.")
            listed = hazard.default_soil_type_d(district.get(), municipality.get(), ward_number)
        except ValueError as error:
            default.set(str(error))
            return
        default.set("Soil D applies by default unless tests to 30 m demonstrate another class." if listed else
                    "Table 4-3 supplies no Soil D default for the entered site. Review the site measurements.")

    for field in (district, municipality, ward):
        field.trace_add("write", lambda *_: default.set(""))
    ttk.Button(valley, text="Check Soil D default", command=check_default).grid(row=3, column=0, sticky="w", pady=4)
    ttk.Button(valley, text="Open Table 4-3", command=lambda: open_source(26)).grid(row=3, column=1, sticky="w")
    ttk.Label(valley, textvariable=default, wraplength=740).grid(row=4, column=0, columnspan=2, sticky="w")


def _vertical(panel, zoning):
    ttk.Label(panel, text="Review each structural condition from §4.3. This form uses the Z entered under Horizontal spectra.",
              wraplength=740).pack(anchor="w", pady=(0, 8))
    form = ttk.Frame(panel)
    form.pack(fill="x")
    answers = {}
    for row, (key, label) in enumerate(TRIGGERS):
        answer = StringVar(panel, "Unknown")
        answers[key] = answer
        _field(form, row, label, answer, tuple(_FEATURE_ANSWERS))
    result = StringVar(panel)

    def check():
        try:
            report = vertical_acceleration_review({key: _FEATURE_ANSWERS[value.get()] for key, value in answers.items()},
                                                   zoning_z=zoning.get().strip() or None)
        except ValueError as error:
            result.set(str(error))
            return
        lines = [_VERTICAL_STATUS[report["status"]]]
        lines.extend(item["condition"] for item in report["triggers"])
        if report["unknown"]:
            lines.append(f"{len(report['unknown'])} condition(s) still unknown.")
        if report["vertical_elastic_spectrum_coefficient_g"] is not None:
            coefficient = report["vertical_elastic_spectrum_coefficient_g"]
            lines.append(f"Elastic vertical spectrum Cv(Tv) = {coefficient:.6g} × g.")
        result.set("\n".join(lines))

    for field in (*answers.values(), zoning):
        field.trace_add("write", lambda *_: result.set("Check vertical action with the current inputs."))
    ttk.Button(panel, text="Check vertical action", command=check).pack(anchor="w", pady=8)
    ttk.Label(panel, textvariable=result, justify="left", wraplength=740).pack(anchor="w")
    check()


def launch(parent=None):
    """Open the Section 4 review in any client. [REF docs/source/components/ui/nbc105_section4.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("940x665")
    window.minsize(830, 600)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    labels = ("Horizontal spectra", "Site classification", "Vertical action", "Method eligibility (§3)", "Code reference")
    horizontal, soil, vertical, eligibility, reference = (ttk.Frame(book, padding=10) for _ in labels)
    for panel, label in zip((horizontal, soil, vertical, eligibility, reference), labels):
        book.add(panel, text=label)
    zoning = StringVar(window)
    _horizontal(horizontal, zoning)
    _soil(soil)
    _vertical(vertical, zoning)
    build_eligibility_panel(eligibility)
    rows = [(topic, "", note, page) for topic, note, page, _ in _REFERENCES]
    second_occurrences = {index for index, entry in enumerate(_REFERENCES) if entry[3] == 2}
    reference_table(reference, rows, "Clause and topic", second_occurrences=second_occurrences)
    return window


if __name__ == "__main__":
    launch().mainloop()
