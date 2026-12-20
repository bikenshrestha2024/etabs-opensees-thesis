"""Classify literature rows that no code cites, so gaps are explicit and not silent.

[REF docs/validation/20261211_LITERATURE_GAP_PLAN.md]
Reads LITERATURE/MASTER_LITERATURE_INDEX.csv and docs/validation/LITERATURE_CODE_MAP.csv only. No network, no PDFs.
"""
from __future__ import annotations
import csv, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
BACKGROUND = ("BACKGROUND", "CONTEXT", "METHOD_REFERENCE", "REVIEW", "EDITORIAL", "NOT_PARAMETER_TRANSFER", "NOT_STRUCTURAL", "ARCHITECTURE_NOT", "ALTERNATIVE", "CONCEPT", "FRAMEWORK")
CANDIDATE = {"STEEL02_CALIBRATION": "tools 08_STEEL02_CALIBRATION exists; cite L005 there once its method is read in full",
             "BRB_OUTRIGGER": "BRB outrigger design values: needed for the BRB lot (not yet implemented)",
             "LOCATION_OPTIMIZATION": "outrigger location study: a sensitivity candidate",
             "ALTERNATIVE_TACKLE_FVD_SYSTEM": "alternative FVD arrangement: device-qualification context",
             "MEASURED_ACTUATOR_STROKE_AUDIT": "BRB measured stroke data: qualification audit candidate"}

def classify(rel: str, category: str = "") -> tuple[str, str]:
    """Return (class, note) for a Thesis_relevance string. [REF docs/validation/20261211_LITERATURE_GAP_PLAN.md]"""
    u = rel.upper()
    for k, v in CANDIDATE.items():
        if k in u: return "IMPLEMENTATION_CANDIDATE", v
    if any(b in u for b in BACKGROUND): return "BACKGROUND_ONLY", "Intentionally not implemented; cited for context or method."
    if u.startswith(("PARTIAL", "READ_IN_FULL")) or "FIB" in u: return "CODE_CLAUSE_SOURCE", "Concrete code/size-effect source; use only where a repo concrete rule needs it."
    if "CONCRETE" in category.upper(): return "CODE_CLAUSE_SOURCE", "Concrete strength/size-effect source; use only where a repo concrete rule needs it."
    return "REVIEW_NEEDED", "No class assigned; read the master row and decide."

def main(argv=None) -> int:
    """Write docs/validation/20261211_LITERATURE_GAP_PLAN.md. [REF docs/validation/20261211_LITERATURE_GAP_PLAN.md]"""
    master = {r["ID"]: r for r in csv.DictReader(open(R/"LITERATURE/MASTER_LITERATURE_INDEX.csv", encoding="utf-8-sig"))}
    gaps = [r for r in csv.DictReader(open(R/"docs/validation/LITERATURE_CODE_MAP.csv")) if r["status"] != "CITED_IN_CODE"]
    rows = []
    for g in gaps:
        m = master.get(g["reference_id"], {})
        c, n = classify(m.get("Thesis_relevance", "") or "", m.get("Category", "") or "")
        rows.append((c, g["reference_id"], g["status"], g["title"][:80], n))
    rows.sort()
    out = ["# Literature gap plan (generated; do not edit by hand)", "",
           "Rows of the literature map that no code cites. Regenerate with `python tools/build_literature_gap_plan.py`. Citing a paper is provenance, not validation.", "",
           "| Class | Count |", "|---|---|"]
    for c in sorted({r[0] for r in rows}): out.append(f"| {c} | {sum(1 for r in rows if r[0] == c)} |")
    out += ["", "| Class | ID | Map status | Title | Note |", "|---|---|---|---|---|"] + [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in rows]
    (R/"docs/validation/20261211_LITERATURE_GAP_PLAN.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(len(rows), "rows")
    return 0

if __name__ == "__main__":
    sys.exit(main())
