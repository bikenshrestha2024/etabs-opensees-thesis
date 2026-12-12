"""Lot 2 (Tan 2014, storey-3 CO diagonals) FVD candidate with provenance, and the named-reviewer sign-off.

[REF L116 Tan et al. 2014 Eq. 11, 12, 29 (optimal Cd); L158 series damper-brace rule (K); L172 Morales-Beltran 2018 (linear exponent 1)]
[REF docs/source/components/sections/fvd_lot2_setup.py.md]

``candidate_lot2`` builds the inactive FVD lot from the exported model data and the screening in ``fvd_screening_from_model``; every device
carries one provenance group so the strict single-source gate can read it. ``sign_off_lot2`` only records a named human's decision: it sets
``weight_reviewed`` and activates the copy it returns. It never runs by itself, writes nothing, and refuses placeholder names.
Literature procedure result, linear alpha = 1: not a calibration, not an NBC 105 load, not a native result.
"""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

PLACEHOLDER_NAMES = {"", "unknown", "n/a", "na", "none", "claude", "ai", "assistant", "tbd", "reviewer", "user", "a", "test"}
GROUP = {
    "source": "L116",
    "setup": "Tan et al. 2014 optimal outrigger damper, linear exponent 1; K from the L158 series damper-brace rule (DERIVED_FROM_PUBLISHED)",
    "locator": "Eqs. 11, 12, 29 (Cd); L158 Eq. 12-15 (K); screening in fvd_screening_from_model",
    "use": "Diagonal FVD replacing a conventional-outrigger (CO) brace at the outrigger storey read from the supplied ETABS export",
    "parameters": ["K", "Cd", "alpha"],
}


def candidate_lot2(model: dict, period_s: float, matched_periods_s: dict | None = None) -> dict:
    """Inactive, unreviewed FVD lot 2 with screened linear K, Cd, alpha and one provenance group per device.

    [REF docs/source/components/sections/fvd_lot2_setup.py.md]
    """
    from components.sections import brace_lot_plan as plan, fvd_screening_from_model as screen
    roles = plan.classify_model_brace_roles(model)
    lot = plan.build_lot_scenarios(roles)["FVD"]
    lot = screen.apply_screening_to_lot2(lot, model, screen.screen_linear_fvd(model, period_s=period_s, matched_periods_s=matched_periods_s))
    for selection in lot["assignments"].values():
        selection["parameters"]["source_provenance"] = {"groups": [copy.deepcopy(GROUP)]}
    lot["active"] = False
    return lot


GROUP_NONLINEAR = {
    "source": "L116",
    "setup": ("Tan et al. 2014 linear optimum Cd converted to an energy-equivalent nonlinear Cd at the screened stroke and frequency, exponent chosen "
              "by the user inside the L115 bracket 0.3-1.0; n dampers in parallel per diagonal; K from the L158 series rule (DERIVED_FROM_PUBLISHED)"),
    "locator": "Eqs. 11, 12, 29 (linear Cd); L158 Eq. 12-15 (K); fvd_nonlinear_resize (equivalent_linear_cd, capacity cap)",
    "use": "Diagonal FVD group (n parallel dampers) replacing a conventional-outrigger (CO) brace at the outrigger storey of the supplied ETABS export",
    "parameters": ["K", "Cd", "alpha"],
}


def candidate_lot2_nonlinear(model: dict, period_s: float, matched_periods_s: dict | None, sd_by_dir_m: dict, omega_by_dir: dict, *,
                             alpha: float, n_parallel: int, z_outrigger_m: float | None = None) -> dict:
    """Inactive, unreviewed lot with nonlinear alpha and n dampers per diagonal: K, Cd per DIAGONAL are the sums of the parallel dampers.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
    Cd is the capacity-limited energy-equivalent value (never above the rated force of n dampers). Research screen, not a calibration.
    """
    from components.sections import fvd_nonlinear_resize as rs, fvd_screening_from_model as screen
    lot = candidate_lot2(model, period_s, matched_periods_s)
    scr = screen.screen_linear_fvd(model, period_s=period_s, matched_periods_s=matched_periods_s)
    rows = {r["direction"]: r for r in rs.resize(model, scr, sd_by_dir_m, omega_by_dir, alphas=(float(alpha),), n_parallel=n_parallel,
                                                z_outrigger_m=z_outrigger_m)}
    for selection in lot["assignments"].values():
        r = rows[selection["screen_direction"]]
        p = selection["parameters"]
        p.update({"K": r["K_kN_m"], "Cd": r["Cd_capacity_limited"], "alpha": float(alpha), "weight_reviewed": False})
        p["source_provenance"] = {"groups": [dict(GROUP_NONLINEAR)]}
        selection["nonlinear_sizing"] = {"n_parallel": int(n_parallel), "Cd_per_damper": r["Cd_per_damper"], "K_per_damper": r["K_per_damper"],
                                         "peak_force_per_damper_kN": r["peak_force_per_damper_kN"], "share_of_target_damping": r["share_of_target_damping"],
                                         "stroke_m": r["stroke_m"], "capacity_per_diagonal_kN": r["capacity_per_diagonal_kN"]}
        selection["status"] = ("CANDIDATE; LITERATURE_PROCEDURE_SCREEN, nonlinear alpha with n parallel dampers; analytic stroke screen; not calibrated; "
                               "weight review and native confirmation pending")
    lot["active"] = False
    return lot


def sign_off_lot2(lot: dict, reviewer: str, review_note: str, reviewed_on: str) -> dict:
    """Copy of the lot with weight_reviewed True and active True after a named human's review.

    [REF docs/source/components/sections/fvd_lot2_setup.py.md]
    """
    if not isinstance(reviewer, str) or len(reviewer.strip()) < 3 or reviewer.strip().lower() in PLACEHOLDER_NAMES:
        raise ValueError("a real reviewer name is required")
    if not isinstance(review_note, str) or len(review_note.strip()) < 10:
        raise ValueError("a review note of at least 10 characters is required")
    from datetime import date
    date.fromisoformat(reviewed_on)
    from components.sections import mapping_audit
    out = json.loads(json.dumps(lot))
    old = os.environ.get(mapping_audit.ENV_REQUIRE_SINGLE_SOURCE)
    os.environ[mapping_audit.ENV_REQUIRE_SINGLE_SOURCE] = "1"
    try:
        for selection in out["assignments"].values():
            p = selection["parameters"]
            p["weight_reviewed"] = True
            p["source_provenance"].update(reviewed_by=reviewer.strip(), review_note=review_note.strip(), reviewed_on=reviewed_on)
            selection["status"] = ("REVIEWED_BY_NAMED_ENGINEER; " + ("nonlinear-alpha parallel-damper" if "nonlinear_sizing" in selection else "linear alpha=1") + " literature screen; not calibrated; native confirmation pending")
            mapping_audit.validate_device(selection)
    finally:
        if old is None:
            os.environ.pop(mapping_audit.ENV_REQUIRE_SINGLE_SOURCE, None)
        else:
            os.environ[mapping_audit.ENV_REQUIRE_SINGLE_SOURCE] = old
    out["active"] = True
    out["note"] = "Signed off by a named reviewer; copy only into a COPY of the run folder (never the source export)."
    return out


def main(argv=None):
    """[REF docs/source/components/sections/fvd_lot2_setup.py.md]"""
    import argparse
    ap = argparse.ArgumentParser(description="FVD lot 2 candidate and named-reviewer sign-off (new files only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidate", help="write the unreviewed candidate lot from OpenSees_Complete_Model_Data_V118.json")
    c.add_argument("--model-data", required=True, type=Path)
    c.add_argument("--period-s", required=True, type=float, help="first period of the OpenSees modal run of this model")
    c.add_argument("--match-period", action="append", default=[], metavar="DIR=T", help="analyst sensitivity: match the analytic core to the building period, e.g. X=1.4453 (repeatable)")
    c.add_argument("--out", required=True, type=Path)
    s = sub.add_parser("sign-off", help="record YOUR review; writes a NEW activated copy")
    s.add_argument("--lot", required=True, type=Path)
    s.add_argument("--reviewer", required=True)
    s.add_argument("--review-note", required=True)
    s.add_argument("--reviewed-on", required=True)
    s.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit("refusing to overwrite " + str(a.out))
    if a.cmd == "candidate":
        matched = {s.split("=")[0].strip().upper(): float(s.split("=")[1]) for s in a.match_period} or None
        lot = candidate_lot2(json.loads(a.model_data.read_text(encoding="utf-8-sig")), a.period_s, matched)
    else:
        lot = sign_off_lot2(json.loads(a.lot.read_text(encoding="utf-8")), a.reviewer, a.review_note, a.reviewed_on)
    a.out.write_text(json.dumps(lot, indent=2), encoding="utf-8")
    print("wrote", a.out, "| devices:", len(lot["assignments"]), "| active:", lot["active"])


if __name__ == "__main__":
    main(sys.argv[1:])
