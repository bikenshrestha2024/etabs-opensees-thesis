"""Shared Section 10 review. [REF docs/source/components/ui/nbc105_section10.py.md]"""
from __future__ import annotations

import math
from tkinter import BooleanVar, StringVar, Tk, Toplevel, ttk

from components.nbc105 import clause_10_parts_and_components as section
from components.nonlinear_time_history.nbc105_2025_audit import positive
from components.ui.nbc105_reference import reference_table
from components.ui.nbc105_section8 import review_controls, review_fields


TITLE = "NBC 105:2025 §10 · Parts and Components"
ACTION = "NBC105_SECTION10_PARTS_COMPONENTS"
STUDIO_DESCRIPTION = "Review nonstructural-component forces, connections, cut-offs and fixture restraint."
_DECISIONS = {"Unreviewed": None, "Yes": True, "No": False}
_IMPORTANCE = {
    "Hazardous contents": "hazardous",
    "Life-safety operation": "life safety",
    "Storage open to the public": "public storage",
    "Continued operation of an emergency facility": "emergency",
    "Other components": "other",
}
_HIGH = "High deformability with research evidence"
_REFERENCES = (
    ("§10.1 · Scope", "25 percent weight", "Use Section 10 for nonstructural components at or below 25% of building seismic weight. Review structural influence under §10.4(f).", 49),
    ("§10.1 · Positive connection and friction", "anchorage", "Provide positive structural connections. Reduce gravity friction used for horizontal resistance by one half.", 49),
    ("§10.2 · Service cut-offs", "automatic shutoff 0.2g", "If continued operation poses an excessive risk, use automatic shut-off at a reviewed level no higher than 0.2g. Verify equipment needed for safe shutdown at that level.", 49),
    ("§10.3 · Seismic force", "equation principal direction", "Calculate Fp from zoning, attachment height, amplification, ductility, importance and seismic component weight. Apply it at the component center of gravity along its principal direction and distribute it by mass.", 49),
    ("§10.3 · Symbols", "weight attachment total height", "Wp includes applicable contents. hp is attachment height. H is total structure height.", 50),
    ("§10.3.1 · Amplification", "Table 10-1", "Table 10-1 gives amplification from 2.5 at equal periods to 1.0 at the continuous 0.5 s endpoint. The table omits equality at that endpoint.", 50),
    ("§10.3.2 · Ductility", "Table 10-2 research", "Use 1.5 for low and 2.5 for moderate deformability. Values above 2.5 through 3.5 require supporting research on the high-deformability component and its attachments.", 50),
    ("§10.3.3 · Importance", "Table 10-3", "Use 1.5 for hazardous contents, life safety, public storage and emergency-facility continuity. Use 1.0 for other components.", 51),
    ("§10.4(a) · Exterior and decorative attachments", "corrosion ductile anchor", "Verify corrosion resistance, ductility and adequate anchorage for veneers, appendages, ornamentation and exterior panels.", 51),
    ("§10.4(b) · Precast panels", "reinforcement", "Connect the anchorage to the panel reinforcement or hook it around the reinforcement.", 51),
    ("§10.4(c) · Containers", "contents", "Include the contents in the container's seismic weight.", 51),
    ("§10.4(d) · Hanging lights", "fixture cable 4W", "Secure the safety cable to the structure and the fixture. Verify lateral resistance of at least four times the fixture weight.", 51),
    ("§10.4(e) · Suspended ceilings", "progressive failure", "Verify support performance against failure and deformation that could release ceiling components.", 51),
    ("§10.4(f) · Structural influence", "significant response", "Treat a component that significantly affects building response as structural.", 52),
    ("§10.4(g) · Objects of cultural value", "museum restraint", "Restrain objects of historical or artistic value and seek specialist detailing advice.", 52),
)


def component_review(*, building_weight, component_weight, significant, z, hp, height,
                     building_period, component_period, deformability, importance,
                     contents_weight=None, research_mu=None, research_reference=""):
    """Screen scope and calculate Eq. 10.3(1). [REF NBC105-2025 §10.1, §10.3, §10.4, printed pp. 49–52]"""
    weight = positive(component_weight, "component weight")
    if contents_weight is not None:
        contents = float(contents_weight)
        if not math.isfinite(contents) or contents < 0:
            raise ValueError("Contents weight must be nonnegative and finite.")
        weight += contents
    scope = section.component_scope(building_weight, weight)
    result = dict(weight_kN=weight, weight_ratio=scope["component_to_building_ratio"], force_kN=None)
    if not scope["allowed"]:
        return {**result, "status": "ABOVE_WEIGHT_LIMIT"}
    if significant is True:
        return {**result, "status": "STRUCTURAL_TREATMENT_REQUIRED"}
    if significant is not False:
        return {**result, "status": "STRUCTURAL_INFLUENCE_UNREVIEWED"}
    ap = section.component_amplification_factor(building_period, component_period)
    ip = section.component_importance_factor(importance)
    high = deformability == _HIGH
    if high:
        if not research_reference.strip():
            raise ValueError("Enter supporting research for the component and its attachments.")
        mu = positive(research_mu, "research-supported ductility")
        if mu <= section.MU_P_RANGE[1]:
            raise ValueError("Use the applicable Table 10-2 category for a ductility at or below 2.5.")
    else:
        mu = section.component_ductility_factor(deformability)
    force = section.component_design_force(z=z, hp=hp, H=height, ap=ap, mu_p=mu, Ip=ip, Wp=weight,
                                           research_supported_mu_p=high)
    if not math.isfinite(force):
        raise ValueError("The component force is outside the supported numerical range.")
    at_endpoint = math.isclose(abs(float(building_period) - float(component_period)), .5,
                               rel_tol=0., abs_tol=1e-12)
    return {**result, "status": "DEMAND_CALCULATED", "force_kN": force, "ap": ap, "mu": mu, "ip": ip,
            "continuous_endpoint": at_endpoint}


def cutoff_review(risk, trigger=None, equipment_capacity=None, *, automatic=False):
    """Review service shutdown declarations. [REF NBC105-2025 §10.2, printed p. 49]"""
    if risk is False:
        return {"status": "NO_EXCESSIVE_RISK_DECLARED"}
    if risk is not True:
        return {"status": "RISK_UNREVIEWED"}
    acceleration = section.shutdown_threshold_g(positive(trigger, "shut-off trigger in g"))
    capacity = positive(equipment_capacity, "lowest verified safe-shutdown equipment capacity in g")
    missing = []
    if not automatic:
        missing.append("automatic operation at the selected trigger")
    if capacity < acceleration:
        missing.append("equipment resistance at the selected trigger")
    return {"status": "REVIEW_REQUIRED" if missing else "DECLARED_REQUIREMENTS_MET",
            "trigger_g": acceleration, "capacity_g": capacity, "missing": missing}


def _choice(panel, label, options, *, initial="Unreviewed"):
    row = ttk.Frame(panel)
    row.pack(fill="x", pady=3)
    ttk.Label(row, text=label).pack(side="left", padx=(0, 10))
    value = StringVar(panel, value=initial)
    ttk.Combobox(row, textvariable=value, values=tuple(options), width=47,
                 state="readonly").pack(side="left")
    return value


def _force_panel(panel):
    ttk.Label(panel, text="Calculate the seismic force for one nonstructural component.",
              wraplength=900).pack(anchor="w")
    significant = _choice(panel, "Significantly affects structural response", _DECISIONS)
    deformability = _choice(panel, "Deformability of component and attachments", ("Low", "Moderate", _HIGH))
    importance = _choice(panel, "Component importance", _IMPORTANCE)
    fields = review_fields(panel, (
        ("building_weight", "Building seismic weight (kN)", ""),
        ("component_weight", "Component weight (kN)", ""),
        ("z", "Reviewed zoning factor Z", ""),
        ("contents_weight", "Contents weight (kN)", ""),
        ("height", "Structure height H (m)", ""),
        ("hp", "Attachment height hp (m)", ""),
        ("building_period", "Building period T₁ (s)", ""),
        ("component_period", "Component period Tₚ (s)", ""),
        ("research_mu", "Research ductility μₚ", ""),
    ))
    container = BooleanVar(panel)
    ttk.Checkbutton(panel, text="Component is a container. Include contents weight.",
                    variable=container).pack(anchor="w")
    ttk.Label(panel, text="Research reference for high-deformability components").pack(anchor="w", pady=(7, 1))
    reference = StringVar(panel)
    ttk.Entry(panel, textvariable=reference, width=70).pack(anchor="w")

    def evaluate():
        values = {key: value.get() for key, value in fields.items()}
        if not container.get():
            values["contents_weight"] = None
        result = component_review(**values, significant=_DECISIONS[significant.get()],
                                  deformability=deformability.get(),
                                  importance=_IMPORTANCE.get(importance.get(), ""),
                                  research_reference=reference.get())
        ratio = f"Component / building seismic weight = {result['weight_ratio']:.2%}."
        if result["status"] != "DEMAND_CALCULATED":
            reason = {
                "ABOVE_WEIGHT_LIMIT": "Section 10 is outside scope above 25%.",
                "STRUCTURAL_TREATMENT_REQUIRED": "Use the applicable structural design provisions under §10.4(f).",
                "STRUCTURAL_INFLUENCE_UNREVIEWED": "Review how the component affects the building before applying Section 10.",
            }[result["status"]]
            return ratio + "\n" + reason
        force = (f"Fp = {result['force_kN']:.7g} kN · ap = {result['ap']:.5g} · μp = {result['mu']:.5g}"
                 f" · Ip = {result['ip']:.5g} · Wp = {result['weight_kN']:.7g} kN.")
        note = "\nApplied the continuous Table 10-1 endpoint ap = 1.0 at |T₁−Tₚ| = 0.5 s." if result["continuous_endpoint"] else ""
        return (ratio + "\n" + force + note
                + "\nApply the load at the center of gravity along the principal direction. "
                "Verify mass distribution, support and positive connection.")

    review_controls(panel, "Calculate component force", evaluate,
                    (significant, deformability, importance, container, reference, *fields.values()))


def _restraint_panel(panel):
    friction = ttk.LabelFrame(panel, text="§10.1 · Gravity friction", padding=8)
    friction.pack(fill="x", pady=(0, 9))
    fields = review_fields(friction, (("normal", "Normal force (kN)", ""), ("mu", "Friction coefficient", "")))

    def evaluate_friction():
        reduced = section.friction_design_resistance(fields["normal"].get(), fields["mu"].get())
        if not math.isfinite(reduced):
            raise ValueError("The friction resistance is outside the supported numerical range.")
        return f"Reduced horizontal friction resistance = {reduced:.7g} kN. Verify the positive connection."

    review_controls(friction, "Calculate friction resistance", evaluate_friction, fields.values())
    lights = ttk.LabelFrame(panel, text="§10.4(d) · Hanging and swinging lights", padding=8)
    lights.pack(fill="x")
    fixture = review_fields(lights, (("weight", "Fixture weight (kN)", ""),
                                     ("capacity", "Reviewed lateral cable capacity (kN)", "")))
    attached = BooleanVar(lights)
    ttk.Checkbutton(lights, text="Cable attachment to both structure and fixture reviewed",
                    variable=attached).pack(anchor="w")

    def evaluate_lights():
        minimum = section.light_safety_cable_design_capacity(fixture["weight"].get())
        entered = fixture["capacity"].get()
        summary = f"Required lateral capacity = {minimum:.7g} kN."
        if entered:
            capacity = positive(entered, "reviewed lateral cable capacity")
            summary += "\n" + ("Entered capacity meets the force threshold." if capacity >= minimum
                                else "Entered capacity is below the force threshold.")
        if not attached.get():
            summary += "\nVerify attachments at both ends."
        return summary

    review_controls(lights, "Check safety cable", evaluate_lights, (*fixture.values(), attached))


def _cutoff_panel(panel):
    risk = _choice(panel, "Continued operation poses excessive risk", _DECISIONS)
    fields = review_fields(panel, (("trigger", "Shut-off trigger (g)", ""),
                                   ("capacity", "Lowest verified equipment capacity (g)", "")))
    automatic = BooleanVar(panel)
    ttk.Checkbutton(panel, text="Automatic shutdown at the selected trigger confirmed",
                    variable=automatic).pack(anchor="w")

    def evaluate():
        result = cutoff_review(_DECISIONS[risk.get()], fields["trigger"].get(), fields["capacity"].get(),
                               automatic=automatic.get())
        if result["status"] == "RISK_UNREVIEWED":
            return "Review the risk of continued operation."
        if result["status"] == "NO_EXCESSIVE_RISK_DECLARED":
            return "No excessive risk declared. Record the basis for that determination."
        demand = f"Trigger {result['trigger_g']:.5g} g · lowest reviewed capacity {result['capacity_g']:.5g} g."
        return demand + ("\nReview " + ", ".join(result["missing"]) if result["missing"]
                         else "\nThe declared evidence meets the §10.2 checks shown here.")

    review_controls(panel, "Check equipment cut-off", evaluate, (risk, automatic, *fields.values()))


def launch(parent=None):
    """Open the shared Section 10 review. [REF docs/source/components/ui/nbc105_section10.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("1080x650")
    window.minsize(915, 590)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    for label, build in (
        ("Component force", _force_panel), ("Connections and restraints", _restraint_panel),
        ("Service cut-offs", _cutoff_panel),
        ("Code reference", lambda panel: reference_table(panel, _REFERENCES, "Clause and topic")),
    ):
        panel = ttk.Frame(book, padding=12)
        book.add(panel, text=label)
        build(panel)
    return window


if __name__ == "__main__":
    launch().mainloop()
