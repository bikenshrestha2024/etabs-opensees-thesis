"""Shared desktop elastic time-history checks. [REF docs/source/components/ui/nbc105_section8.py.md]"""
from __future__ import annotations

import math
from tkinter import BooleanVar, StringVar, Text, Tk, Toplevel, ttk

from components.nbc105 import clause_08_elastic_time_history as elastic
from components.nbc105.clause_09_nonlinear_analysis import required_component_runs
from components.nonlinear_time_history.nbc105_2025_audit import (
    history_drift_check, nbc105_time_step_limit, paired_ground_motion_scale,
    positive, scaling_period_range,
)
from components.ui.nbc105_reference import reference_table


TITLE = "NBC 105:2025 §8 · Elastic Time History Analysis"
ACTION = "NBC105_SECTION8_ELASTIC_TIME_HISTORY"
STUDIO_DESCRIPTION = "Review elastic model requirements, ground motions and accepted time-history responses."

_REFERENCES = (
    ("§8.1.1.1  Modeling", "linear model", "Use a 3D linear model and motions compatible with the site design spectrum.", 42),
    ("§8.1.1.2  Gravity", "seismic weight", "Apply gravity loads from §5.2.", 42),
    ("§8.1.1.3  P–Delta", "p delta", "Include P–Delta effects in the analysis.", 42),
    ("§8.1.1.4  Inherent torsion", "eccentricity", "Include the offset between centers of mass and rigidity at every level.", 42),
    ("§8.1.1.5  Damping", None, "Limit linear viscous damping to 5%.", 42),
    ("§8.1.1.6  Below grade", "basement", "Where applicable, extend the model to the foundation and apply motions there.", 42),
    ("§8.1.2  Ground motions", "selection scaling time step", "Follow §9.3.2 for record selection, scaling, application and integration.", 42),
    ("§8.1.3  Response evaluation", "maximum mean seven", "Use the maximum below seven records and the mean above seven. Exactly seven requires interpretation.", 42),
    ("§8.1.3.1  Inter-storey drift", None, "Check the limits printed in §5.5.3. The §8.1.3.1 cross-reference points to §5.6, which covers accidental eccentricity.", 43),
    ("§8.1.3.2  Member strengths", "ductility", "Divide final elastic member actions by the reviewed ULS ductility factor Rμ for the strength check.", 43),
)


def model_review(*, is_3d, linear, compatible, gravity, p_delta, torsion, damping_ratio,
                 below_grade, foundation_level=False, motion_at_foundation=False):
    """Evaluate explicitly supplied modeling evidence. [REF NBC105-2025 §8.1.1, printed p. 42]"""
    result = elastic.elastic_model_prerequisites(
        is_3d=is_3d, gravity=gravity, p_delta=p_delta, torsion=torsion, damping_ratio=damping_ratio,
    )
    labels = {"is_3d": "three-dimensional model", "gravity": "§5.2 gravity",
              "p_delta": "P–Delta", "torsion": "inherent torsion"}
    missing = [labels[key] for key in result["missing"]]
    if not linear:
        missing.append("linear model")
    if not compatible:
        missing.append("site spectrum compatibility")
    if below_grade is None:
        missing.append("below-grade condition")
    if below_grade is True:
        if not foundation_level:
            missing.append("model reaches the foundation")
        if not motion_at_foundation:
            missing.append("motion applied at the foundation")
    return {**result, "status": "BLOCKED" if missing else "PASS", "missing": missing}


def motion_review(*, pair_count, record_dt_s, analysis_dt_s, t1_x_s, t1_y_s,
                  tn90_x_s, tn90_y_s, r_mu, factor_x, factor_y):
    """Review the entered pair using existing §9.3.2 rules. [REF NBC105-2025 §8.1.2, printed p. 42]"""
    runs = required_component_runs(pair_count, is_3d=True)
    cap = nbc105_time_step_limit(record_dt_s=record_dt_s, t1_x_s=t1_x_s, t1_y_s=t1_y_s,
                                tn90_x_s=tn90_x_s, tn90_y_s=tn90_y_s)
    dt = positive(analysis_dt_s, "analysis time step")
    return {
        "runs": runs, "dt_limit_s": cap, "dt_ok": dt <= cap,
        "pair_factor": paired_ground_motion_scale(factor_x, factor_y),
        "x_window_s": scaling_period_range(tn90_x_s, t1_x_s, r_mu),
        "y_window_s": scaling_period_range(tn90_y_s, t1_y_s, r_mu),
    }


def response_review(pair_magnitudes, *, declared_count, drift_state=None, drift_clause="8.1.3.1"):
    """Evaluate complete accepted pair magnitudes. [REF NBC105-2025 §8.1.3, printed pp. 42–43]"""
    values = [float(value) for value in pair_magnitudes]
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Enter finite, unsigned response magnitudes for identical quantities.")
    required_component_runs(declared_count, is_3d=True)
    if len(values) > declared_count:
        raise ValueError("Accepted pair count exceeds the declared suite size.")
    result = elastic.project_record_set_evaluation(values, declared_count=declared_count)
    if len(values) < 3:
        result.update(status="BLOCKED", rule="AT_LEAST_THREE_REQUIRED", value=None)
    result["drift"] = (
        history_drift_check(result["value"], drift_state, clause=drift_clause)
        if result["status"] == "OK" and drift_state is not None else None
    )
    return result


def review_fields(panel, fields):
    """Lay out paired review inputs. [REF docs/source/components/ui/nbc105_section8.py.md]"""
    grid = ttk.Frame(panel)
    grid.pack(fill="x", pady=7)
    values = {}
    for index, (key, label, default) in enumerate(fields):
        row, col = divmod(index, 2)
        value = StringVar(panel, value=default)
        ttk.Label(grid, text=label).grid(row=row, column=2 * col, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(grid, textvariable=value, width=13).grid(
            row=row, column=2 * col + 1, sticky="w", padx=(0, 22), pady=4,
        )
        values[key] = value
    return values


def review_controls(panel, text, evaluate, variables=(), entry=None):
    """Evaluate inputs and clear stale review output after edits. [REF docs/source/components/ui/nbc105_section8.py.md]"""
    status = StringVar(panel)

    def check():
        try:
            status.set(evaluate())
        except (TypeError, ValueError, OverflowError) as exc:
            status.set(str(exc))

    for variable in variables:
        variable.trace_add("write", lambda *_: status.set(""))
    if entry is not None:
        entry.bind("<KeyPress>", lambda _: status.set(""))
        entry.bind("<<Paste>>", lambda _: status.set(""))
    ttk.Button(panel, text=text, command=check).pack(anchor="w", pady=9)
    ttk.Label(panel, textvariable=status, justify="left", wraplength=820).pack(anchor="w")


def _model_panel(panel):
    ttk.Label(panel, text="Confirm each item against the model and run records.").pack(anchor="w")
    flags = {}
    for key, label in (
        ("is_3d", "Three-dimensional structure"), ("linear", "Linear structural model"),
        ("compatible", "Ground motions reviewed for compatibility with the site design spectrum"),
        ("gravity", "§5.2 seismic gravity applied"), ("p_delta", "P–Delta effects included"),
        ("torsion", "Inherent torsion included at every level"),
    ):
        flags[key] = BooleanVar(panel)
        ttk.Checkbutton(panel, text=label, variable=flags[key]).pack(anchor="w", pady=2)
    below = StringVar(panel, value="Unknown")
    row = ttk.Frame(panel)
    row.pack(anchor="w", pady=5)
    ttk.Label(row, text="Below-grade structural elements").pack(side="left", padx=(0, 10))
    ttk.Combobox(row, textvariable=below, values=("Unknown", "Yes", "No"), state="readonly", width=12).pack(side="left")
    for key, label in (("foundation_level", "Model extends to the foundation"),
                       ("motion_at_foundation", "Ground motions applied at the foundation")):
        flags[key] = BooleanVar(panel)
        ttk.Checkbutton(panel, text=label + " (if below grade)", variable=flags[key]).pack(anchor="w", pady=2)
    damping = review_fields(panel, (("damping", "Linear viscous damping ratio (0.05 = 5%)", ""),))["damping"]

    def evaluate():
        result = model_review(**{key: var.get() for key, var in flags.items()}, damping_ratio=damping.get(),
                              below_grade={"Yes": True, "No": False, "Unknown": None}[below.get()])
        if result["missing"]:
            return "Evidence still required\n" + ", ".join(result["missing"])
        return "All §8.1.1 inputs confirmed by the reviewer."

    review_controls(panel, "Check model inputs", evaluate, (*flags.values(), below, damping))


def motion_panel(panel):
    """Show the shared three-dimensional motion screening inputs. [REF docs/source/components/ui/nbc105_section8.py.md]"""
    ttk.Label(panel, text="Enter one pair at a time using reviewed component scale factors and modal periods.").pack(anchor="w")
    fields = review_fields(panel, (
        ("pair_count", "Declared motion pairs", str(elastic.PROJECT_DECLARED_GROUND_MOTION_COUNT)),
        ("r_mu", "Reviewed ULS factor Rμ", ""),
        ("record_dt_s", "Governing record digitization interval (s)", ""),
        ("analysis_dt_s", "Proposed integration step (s)", ""),
        ("t1_x_s", "Fundamental X period (s)", ""), ("t1_y_s", "Fundamental Y period (s)", ""),
        ("tn90_x_s", "90% mass period X (s)", ""), ("tn90_y_s", "90% mass period Y (s)", ""),
        ("factor_x", "Fitted factor for XY", ""), ("factor_y", "Fitted factor for YX", ""),
    ))

    def evaluate():
        inputs = {key: var.get() for key, var in fields.items()}
        review = motion_review(**{**inputs, "pair_count": int(inputs["pair_count"])})
        x0, x1 = review["x_window_s"]
        y0, y1 = review["y_window_s"]
        timing = "Within the limit" if review["dt_ok"] else "Exceeds the limit"
        return (f"{timing} · maximum integration step {review['dt_limit_s']:.6g} s\n"
                f"Scale both rotations by {review['pair_factor']:.6g} · {review['runs']} XY/YX runs for the suite\n"
                f"Scaling periods X {x0:.6g}–{x1:.6g} s · Y {y0:.6g}–{y1:.6g} s\n"
                "Verify the spectra, component pairing and scaling fit in the motion records.")

    review_controls(panel, "Check motion inputs", evaluate, fields.values())


def response_panel(panel, *, drift_clause="8.1.3.1"):
    """Show the shared accepted-pair aggregation and drift review. [REF docs/source/components/ui/nbc105_section8.py.md]"""
    ttk.Label(panel, text="Enter one magnitude per completed, accepted pair. Use the larger XY/YX magnitude "
                         "for the same response. Separate values with spaces, commas or new lines.",
              wraplength=820).pack(anchor="w")
    count = review_fields(panel, (("count", "Declared motion pairs", str(elastic.PROJECT_DECLARED_GROUND_MOTION_COUNT)),))["count"]
    quantity = StringVar(panel, value="Response magnitude")
    ttk.Combobox(panel, textvariable=quantity, width=24, state="readonly",
                 values=("Response magnitude", "ULS drift ratio", "SLS drift ratio")).pack(anchor="w")
    entry = Text(panel, height=6, width=75)
    entry.pack(fill="x", pady=(8, 0))

    def evaluate():
        state = {"ULS drift ratio": "ULS", "SLS drift ratio": "SLS"}.get(quantity.get())
        result = response_review(entry.get("1.0", "end").replace(",", " ").split(),
                                 declared_count=int(count.get()), drift_state=state, drift_clause=drift_clause)
        count_note = f"{result['n_accepted']} of {result['declared_count']} declared pairs accepted."
        if result["value"] is None:
            reason = ("The printed clause leaves exactly seven undefined." if result["rule"] == "EXACTLY_SEVEN_NOT_DEFINED"
                      else "At least three accepted pairs are required.")
            return f"{count_note}\n{reason}"
        scope = "" if result["declared_count_met"] else " · partial-suite diagnostic"
        message = f"{count_note}\n{result['rule'].title()} = {result['value']:.7g}{scope}"
        if result["drift"] is not None:
            verdict = "within limit" if result["drift"]["pass"] else "exceeds limit"
            message += f" · {state} drift {verdict} of {result['drift']['limit']:.3f}"
        return message

    review_controls(panel, "Evaluate accepted responses", evaluate, (count, quantity), entry)


def _strength_panel(panel):
    ttk.Label(panel, text="Use the evaluated elastic member action and the reviewed ULS ductility factor.").pack(anchor="w")
    values = review_fields(panel, (("action", "Signed elastic action", ""), ("factor", "ULS factor Rμ", "")))

    def evaluate():
        action = elastic.elastic_member_action_for_design(values["action"].get(), values["factor"].get())
        return f"Action for the member-strength check = {action:.7g} in the entered units."

    review_controls(panel, "Calculate strength-check action", evaluate, values.values())


def launch(parent=None):
    """Open the same review from all three applications. [REF docs/source/components/ui/nbc105_section8.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("1030x620")
    window.minsize(770, 555)
    book = ttk.Notebook(window, padding=8)
    book.pack(fill="both", expand=True)
    for label, build in (
        ("Model", _model_panel), ("Ground motions", motion_panel),
        ("Accepted responses", response_panel), ("Member strength", _strength_panel),
        ("Code reference", lambda panel: reference_table(panel, _REFERENCES, "Clause and topic")),
    ):
        panel = ttk.Frame(book, padding=10)
        book.add(panel, text=label)
        build(panel)
    return window


if __name__ == "__main__":
    launch().mainloop()
