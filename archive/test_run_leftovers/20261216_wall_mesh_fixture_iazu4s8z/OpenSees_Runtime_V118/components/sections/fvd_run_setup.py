"""Run-readiness steps for the Malik-sized FVD proposal: damper velocity, reviewer sign-off, lot-mixing and role checks.

[REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 Eq. 5 (damper velocity amplitude omega*u0)]
[REF docs/source/components/sections/fvd_run_setup.py.md]

Works on the NEW proposal written by ``fvd_outrigger_integration``; never edits an existing overrides file. The sign-off step only records a
named reviewer's explicit decision; it does not review anything. Units: m, kN, s. Not a calibration, an NBC 105 load or a native result.
"""
from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path

PROPOSAL_SOURCE = "L017"


def damper_velocity_amplitude(axial_velocity_m_s, cos_phi: float) -> float:
    """Vertical-equivalent damper velocity amplitude (omega*u0) from a linear-run diagonal axial velocity history.

    A diagonal at cos(phi) to the vertical sees axial velocity v*cos(phi) for relative vertical velocity v, so the amplitude is
    max|axial| / cos(phi). Pass the history of one representative diagonal (or the maximum over the diagonals of one side). [REF L017 Eq. 5]
    """
    if not 0.0 < cos_phi <= 1.0:
        raise ValueError("need 0 < cos_phi <= 1")
    peak = max((abs(float(v)) for v in axial_velocity_m_s), default=None)
    if peak is None or not math.isfinite(peak) or peak <= 0.0:
        raise ValueError("axial velocity history is empty, zero or nonfinite")
    return peak / cos_phi


def _frames(proposal: dict) -> set:
    return {k.split(":", 1)[1] for k in proposal["assignments"] if k.startswith("FRAME:")}


def check_lot_conflict(proposal: dict, run_overrides: dict) -> dict:
    """Refuse to combine this Malik-sized proposal with another FVD/BRB lot in one run folder (one source per component).

    Raises ValueError if the run's overrides already hold any device assignment from a different source or on a frame this proposal also
    assigns. Returns a small summary when the run folder holds no other device assignments (or only identical frames from this proposal).
    [REF docs/source/components/sections/fvd_run_setup.py.md]
    """
    mine = set(proposal["assignments"])
    other = {}
    for key, sel in run_overrides.get("assignments", {}).items():
        if key in mine and sel == proposal["assignments"][key]:
            continue
        if str(sel.get("target", "")).startswith(("FVD", "BRB")):
            other[key] = sel.get("citation", "")
    if other:
        raise ValueError(f"run overrides already hold {len(other)} other device assignment(s) (e.g. {sorted(other)[:3]}); "
                         "use one FVD lot per run, copy this proposal into a clean copy of the run folder")
    return {"other_device_assignments": 0, "frames": len(_frames(proposal))}


def check_roles_in_candidates(proposal: dict, candidates_csv) -> dict:
    """Confirm every proposed FVD frame is labelled CO in the repo's topology candidate CSV (``--brace-role-candidates``).

    That CSV (columns source_etabs_object, proposed_role, ...) is produced for the transferred model; this proposal's own role sheet is NOT
    a valid candidate file. Raises ValueError for a missing frame or one not labelled CO.
    [REF docs/source/components/sections/fvd_run_setup.py.md]
    """
    with open(candidates_csv, encoding="utf-8-sig", newline="") as f:
        rows = {r["source_etabs_object"]: r["proposed_role"] for r in csv.DictReader(f)}
    wrong = {o: rows.get(o) for o in sorted(_frames(proposal)) if rows.get(o) != "CO"}
    if wrong:
        raise ValueError(f"{len(wrong)} proposed FVD frame(s) are not CO in the candidate CSV: {wrong}")
    return {"checked": len(_frames(proposal)), "all_co": True}


def finalize(proposal: dict, cd_per_diagonal: float, reviewer: str, review_note: str, reviewed_on: str) -> dict:
    """Return a copy of the proposal ready for the activation gate: Cd filled, weight_reviewed True, active True.

    Only call this after a named human has reviewed the sizing; ``reviewer`` and ``review_note`` are required and stored in the provenance.
    Every assignment is checked with ``mapping_audit.validate_device`` under strict single-source mode, so a mixed or incomplete one is refused.
    [REF docs/source/components/sections/fvd_run_setup.py.md]
    """
    if not reviewer.strip() or not review_note.strip():
        raise ValueError("a named reviewer and a review note are required")
    if not (isinstance(cd_per_diagonal, (int, float)) and math.isfinite(cd_per_diagonal) and cd_per_diagonal > 0):
        raise ValueError("Cd per diagonal must be a positive finite number")
    from components.sections import mapping_audit
    out = json.loads(json.dumps(proposal))
    old = os.environ.get(mapping_audit.ENV_REQUIRE_SINGLE_SOURCE)
    os.environ[mapping_audit.ENV_REQUIRE_SINGLE_SOURCE] = "1"
    try:
        for sel in out["assignments"].values():
            p = sel["parameters"]
            p["Cd"] = float(cd_per_diagonal)
            p["weight_reviewed"] = True
            p["source_provenance"]["reviewed_by"] = reviewer.strip()
            p["source_provenance"]["review_note"] = review_note.strip()
            p["source_provenance"]["reviewed_on"] = reviewed_on
            sel["status"] = "REVIEWED_BY_NAMED_ENGINEER; Cd from linear alpha=1 damper velocity; not calibrated; native run pending"
            mapping_audit.validate_device(sel)
    finally:
        if old is None:
            os.environ.pop(mapping_audit.ENV_REQUIRE_SINGLE_SOURCE, None)
        else:
            os.environ[mapping_audit.ENV_REQUIRE_SINGLE_SOURCE] = old
    out["active"] = True
    out["note"] = "Finalized by fvd_run_setup after named review; copy only into a COPY of the run folder."
    return out


def main(argv=None):
    """[REF docs/source/components/sections/fvd_run_setup.py.md]"""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("velocity", help="damper velocity amplitude from a diagonal axial velocity CSV (one column, m/s)")
    v.add_argument("--history-csv", required=True, type=Path)
    v.add_argument("--cos-phi", required=True, type=float)
    c = sub.add_parser("check-lot", help="refuse mixing with another device lot in the run folder")
    c.add_argument("--proposal", required=True, type=Path)
    c.add_argument("--run-overrides", required=True, type=Path)
    r = sub.add_parser("check-roles", help="confirm proposed frames are CO in the repo candidate CSV")
    r.add_argument("--proposal", required=True, type=Path)
    r.add_argument("--candidates-csv", required=True, type=Path)
    f = sub.add_parser("finalize", help="record a named reviewer's sign-off and fill Cd; writes a NEW file")
    f.add_argument("--proposal", required=True, type=Path)
    f.add_argument("--cd", required=True, type=float, help="Cd per diagonal, kN/(m/s)^alpha, from the re-sized proposal")
    f.add_argument("--reviewer", required=True)
    f.add_argument("--review-note", required=True)
    f.add_argument("--reviewed-on", required=True)
    f.add_argument("--out", required=True, type=Path)
    o = ap.parse_args(argv)
    load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    if o.cmd == "velocity":
        vals = []
        with open(o.history_csv, newline="") as fh:
            for row in csv.reader(fh):
                try:
                    vals.append(float(row[0]))
                except (ValueError, IndexError):
                    continue  # header or blank line
        print(f"{damper_velocity_amplitude(vals, o.cos_phi):.6g}")
    elif o.cmd == "check-lot":
        print(check_lot_conflict(load(o.proposal), load(o.run_overrides)))
    elif o.cmd == "check-roles":
        print(check_roles_in_candidates(load(o.proposal), o.candidates_csv))
    else:
        out = finalize(load(o.proposal), o.cd, o.reviewer, o.review_note, o.reviewed_on)
        with open(o.out, "x", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
        print("wrote", o.out)


if __name__ == "__main__":
    main()
