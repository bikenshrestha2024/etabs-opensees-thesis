"""Shared nonlinear-analysis evidence review. [REF docs/source/components/ui/nbc105_section9.py.md]"""
from __future__ import annotations

import math
from tkinter import BooleanVar, StringVar, Tk, Toplevel, ttk

from components.nbc105 import clause_09_nonlinear_analysis as nonlinear
from components.nonlinear_time_history.nbc105_2025_audit import positive
from components.ui import nbc105_section8 as history
from components.ui.nbc105_reference import reference_table


TITLE = "NBC 105:2025 §9 · Nonlinear Static and Dynamic Analysis"
ACTION = "NBC105_SECTION9_NONLINEAR_ANALYSIS"
STUDIO_DESCRIPTION = "Review pushover coverage, nonlinear model evidence, ground motions and accepted demands."

_STRUCTURAL_SCOPE = "Structural post-elastic model"
_SCOPES = ("Unreviewed", "Elastic structure with nonlinear FVDs", _STRUCTURAL_SCOPE)
_MODEL_FLAGS = (
    ("is_3d", "Three-dimensional structure"),
    ("direct", "Direct numerical integration of the ground accelerations"),
    ("gravity", "§5.2 seismic gravity applied"),
    ("p_delta", "P–Delta effects and initial state verified"),
    ("torsion", "Inherent torsion included at every level"),
    ("bilinear", "At least bilinear post-yield representation for structural elements"),
    ("hysteretic", "Structural hysteresis and energy dissipation included"),
    ("degrading", "Significant yielding, strength/stiffness degradation and pinching addressed"),
)
_PUSHOVER_FLAGS = (
    ("gravity", "Gravity loads applied to the applicable elements"),
    ("bilinear", "At least bilinear inelastic force–displacement relation"),
    ("first_mode", "First-mode horizontal load pattern in this direction"),
    ("roof_com", "Building roof center of mass used as the control point"),
    ("from_zero", "Both curves start at zero and use the maximum seismic effects"),
    ("reviewed_target", "Target derived from §4.1.2 via N2 or a reviewed published SDOF method"),
)
_REFERENCES = (
    ("§9.1  General", None, "Represent structural material strength and post-elastic behavior.", 44),
    ("§9.2.1  Modeling and analysis", "both signs", "Apply gravity and horizontal loading in both signs. Include at least bilinear element behavior and use the maximum effects.", 44),
    ("§9.2.2–3  Load pattern and control", "roof", "Use the first mode shape in the considered direction and the roof center of mass. Use the building roof below a penthouse roof.", 44),
    ("§9.2.4–5  Capacity and target", "pushover n2", "Develop a base-shear versus control-displacement curve through 150% of the equivalent SDOF target. The target comes from the §4.1.2 elastic spectrum.", 44),
    ("§9.2.5  Target continuation", "n2", "N2 or another published equivalent SDOF method can establish the target displacement.", 45),
    ("§9.3.1.1  Direct integration and structural hysteresis", "degradation pinching",
     "Use a three-dimensional direct integration model. Include significant yielding, stiffness and strength degradation and hysteretic pinching, with at least bilinear element-level response.", 45),
    ("§9.3.1.2–5  Gravity, second-order effects, torsion and damping", "p delta",
     "Apply §5.2 gravity, P–Delta, inherent eccentricity and structural hysteretic energy dissipation.", 45),
    ("§9.3.1.6  Below grade", "basement", "Where below-grade structure exists, model down to the foundation and apply the motions there.", 46),
    ("§9.3.2.1  Ground-motion selection", "records pairs",
     "Use at least three motions for 2D or three orthogonal pairs for torsion-sensitive 3D. Select events for compatible magnitude, distance and source mechanism. Use appropriate simulated events when records are insufficient.", 46),
    ("§9.3.2.2  Ground-motion scaling", "overstrength",
     "Use C(T)/Ωu and the Tn to √Rμ × T1 period interval. Review both fitted factors within 0.33–3 and apply the lower factor to both components.", 46),
    ("§9.3.2.3–4  Application and time step", "xy yx",
     "Apply to supports, swap orthogonal components for a second 3D run, and cap the time step by the digitization interval, T1/100, Tn and 0.01 s.", 47),
    ("§9.3.3  Accepted responses", "maximum mean", "Maximum below seven records, average above seven. Exactly seven requires interpretation.", 47),
    ("§9.3.3.1  Inter-storey drifts", "uls sls",
     "Use the ULS and SLS limits from §5.5.3. The printed §5.6 cross-reference leads to accidental eccentricity.", 48),
    ("§9.3.3.2  Member strengths", "inelastic deformation", "Compare inelastic deformation demands against limits in the applicable material standard.", 48),
)


def model_review(*, scope, is_3d, gravity, p_delta, torsion, bilinear, hysteretic,
                 direct, degrading, below_grade, foundation=False, foundation_motion=False):
    """Check project model declarations. [REF NBC105-2025 §9.1, §9.3–9.3.1, printed pp. 44–46]"""
    result = nonlinear.nonlinear_model_prerequisites(
        is_3d=is_3d, gravity=gravity, p_delta=p_delta, torsion=torsion,
        bilinear=bilinear, hysteretic=hysteretic,
    )
    labels = dict(_MODEL_FLAGS)
    missing = [labels[key] for key in result["missing"]]
    if scope != _STRUCTURAL_SCOPE:
        missing.append("post-elastic structural member behavior")
    if not direct:
        missing.append(labels["direct"])
    if not degrading:
        missing.append(labels["degrading"])
    if below_grade is None:
        missing.append("below-grade condition")
    elif below_grade:
        if not foundation:
            missing.append("model extends to foundation")
        if not foundation_motion:
            missing.append("ground motions applied at foundation")
    return {**result, "status": "BLOCKED" if missing else "PASS", "missing": missing}


def pushover_review(*, target_m, positive_m, negative_m, **checks):
    """Check one direction's two signed capacity curves. [REF NBC105-2025 §9.2, printed pp. 44–45]"""
    needed = 1.5 * positive(target_m, "reviewed target displacement")
    endpoints = {+1: positive(positive_m, "positive curve endpoint"),
                 -1: positive(-float(negative_m), "magnitude of negative curve endpoint")}
    missing = [label for key, label in _PUSHOVER_FLAGS if not checks.get(key)]
    for sign in nonlinear.pushover_signs():
        endpoint = endpoints[sign]
        if endpoint < needed and not math.isclose(endpoint, needed, rel_tol=1e-12):
            missing.append("positive capacity curve" if sign > 0 else "negative capacity curve")
    return {"status": "BLOCKED" if missing else "PASS", "missing": missing, "required_m": needed}


def member_review(demand, limit, standard_reference):
    """Check one inelastic demand against a sourced limit. [REF NBC105-2025 §9.3.3.2, printed p. 48]"""
    value = float(demand)
    if not math.isfinite(value) or not standard_reference.strip():
        raise ValueError("Enter a finite demand and the applicable material-standard clause.")
    ratio = abs(value) / positive(limit, "reviewed deformation limit")
    return {"ratio": ratio, "pass": ratio <= 1}


def _checks(panel, options):
    fields = {}
    for key, text in options:
        fields[key] = BooleanVar(panel)
        ttk.Checkbutton(panel, text=text, variable=fields[key]).pack(anchor="w", pady=2)
    return fields


def _model_panel(panel):
    scope = StringVar(panel, value=_SCOPES[0])
    ttk.Label(panel, text="Model scope declared in the run records").pack(anchor="w")
    ttk.Combobox(panel, textvariable=scope, state="readonly", width=40, values=_SCOPES).pack(anchor="w", pady=4)
    flags = _checks(panel, _MODEL_FLAGS)
    below = StringVar(panel, value="Unknown")
    row = ttk.Frame(panel)
    row.pack(anchor="w", pady=5)
    ttk.Label(row, text="Below-grade structural elements").pack(side="left", padx=(0, 10))
    ttk.Combobox(row, textvariable=below, values=("Unknown", "Yes", "No"), state="readonly", width=12).pack(side="left")
    flags.update(_checks(panel, (("foundation", "Model extends to the foundation (if below grade)"),
                                 ("foundation_motion", "Ground motions applied at the foundation (if below grade)"))))

    def evaluate():
        result = model_review(scope=scope.get(), below_grade={"Unknown": None, "Yes": True, "No": False}[below.get()],
                              **{key: value.get() for key, value in flags.items()})
        if result["missing"]:
            return "Evidence still required\n" + ", ".join(result["missing"])
        return "All §9.3.1 inputs confirmed by the reviewer. Check the model calibration and solver evidence."

    history.review_controls(panel, "Check nonlinear model evidence", evaluate, (*flags.values(), scope, below))


def _pushover_panel(panel):
    ttk.Label(panel, text="Review one direction at a time from the signed base-shear versus displacement curves.").pack(anchor="w")
    flags = _checks(panel, _PUSHOVER_FLAGS)
    fields = history.review_fields(panel, (
        ("target_m", "Reviewed target displacement (m)", ""),
        ("positive_m", "Positive curve endpoint (m)", ""),
        ("negative_m", "Negative curve endpoint (m)", ""),
    ))

    def evaluate():
        result = pushover_review(**{key: value.get() for key, value in fields.items()},
                                 **{key: value.get() for key, value in flags.items()})
        required = f"Required control-displacement coverage ±{result['required_m']:.7g} m."
        if result["missing"]:
            return required + "\nReview " + ", ".join(result["missing"])
        return required + "\nThe entered signed endpoints and checklist cover §9.2."

    history.review_controls(panel, "Check both capacity curves", evaluate, (*fields.values(), *flags.values()))


def _motion_panel(panel):
    ttk.Label(panel, text="For this 3D workflow, review event suitability and use the C(T)/Ωu spectrum "
                         "when fitting both components. Apply both XY/YX orientations to the supports.",
              wraplength=850).pack(anchor="w", pady=(0, 8))
    history.motion_panel(panel)
    fields = history.review_fields(panel, (("ordinate", "Elastic site ordinate C(T)", ""),
                                           ("omega", "ULS overstrength Ωu", "")))

    def evaluate():
        target = positive(fields["ordinate"].get(), "elastic site ordinate") / positive(
            fields["omega"].get(), "ULS overstrength",
        )
        return f"Target ordinate C(T)/Ωu = {target:.7g}."

    history.review_controls(panel, "Check target ordinate", evaluate, fields.values())


def _member_panel(panel):
    ttk.Label(panel, text="Use the accepted inelastic deformation and a limit in the same units "
                         "from the applicable material standard.", wraplength=850).pack(anchor="w")
    fields = history.review_fields(panel, (("demand", "Inelastic deformation demand", ""),
                                           ("limit", "Reviewed deformation limit", "")))
    ttk.Label(panel, text="Material standard and clause").pack(anchor="w", pady=(4, 0))
    source = StringVar(panel)
    ttk.Entry(panel, textvariable=source, width=62).pack(anchor="w")

    def evaluate():
        result = member_review(fields["demand"].get(), fields["limit"].get(), source.get())
        verdict = "within the entered limit" if result["pass"] else "exceeds the entered limit"
        return f"Demand / limit = {result['ratio']:.6g} · {verdict}."

    history.review_controls(panel, "Compare demand with limit", evaluate, (*fields.values(), source))


def launch(parent=None):
    """Open the shared Section 9 review. [REF docs/source/components/ui/nbc105_section9.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("1130x670")
    window.minsize(900, 590)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    for label, build in (
        ("Nonlinear model", _model_panel), ("Pushover", _pushover_panel), ("Ground motions", _motion_panel),
        ("Accepted responses", lambda panel: history.response_panel(panel, drift_clause="9.3.3.1")),
        ("Member deformation", _member_panel),
        ("Code reference", lambda panel: reference_table(panel, _REFERENCES, "Clause and topic")),
    ):
        panel = ttk.Frame(book, padding=10)
        book.add(panel, text=label)
        build(panel)
    return window


if __name__ == "__main__":
    launch().mainloop()
