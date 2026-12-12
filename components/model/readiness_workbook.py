"""One-workbook review sheet for every nonlinear-readiness check (no tkinter).

[REF docs/source/components/model/readiness_workbook.py.md (software rule; no external source)]
Discovery and layout only: this module never ticks a check, never sets a reviewer and never approves a model for NLTHA.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

PLACEHOLDER_MAX_LEN = 3


def review_row_status(confirmed, reference, reviewer, reviewed_on, evidence_files):
    """OPEN, PLACEHOLDER_ENTRY, INCOMPLETE_REVIEW or READY_FOR_SIGN_OFF; never an approval."""
    from components.model.readiness_gui import review_metadata_problems
    ref, who, when = str(reference or "").strip(), str(reviewer or "").strip(), str(reviewed_on or "").strip()
    if not (ref or who or when or confirmed):
        return "OPEN"
    if any(v and len(v) <= PLACEHOLDER_MAX_LEN for v in (ref, who)):
        return "PLACEHOLDER_ENTRY"
    if review_metadata_problems({"k": True}, {"k": ref}, {"k": who}, {"k": when}):
        return "INCOMPLETE_REVIEW"
    return "READY_FOR_SIGN_OFF" if evidence_files else "INCOMPLETE_REVIEW"


def export_review_workbook(model_script, output_path, draft_path=None):
    """Write the review workbook and return its path. Refuses to overwrite an existing file."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from components.model.readiness import READINESS_CHECK_KEYS
    from components.model.readiness_gui import evidence_inventory, prepare
    model = Path(model_script).expanduser().resolve()
    out = Path(output_path)
    if out.exists():
        raise FileExistsError("Refusing to overwrite " + str(out))
    inv = evidence_inventory(model)
    draft = Path(draft_path) if draft_path else prepare(model)
    data = json.loads(Path(draft).read_text(encoding="utf-8-sig"))
    checks, evidence = data.get("checks") or {}, data.get("evidence") or {}
    meta = data.get("review_metadata") or {}
    wb = Workbook()
    ws = wb.active; ws.title = "Review checklist"
    head = ["#", "Check", "Evidence status", "Evidence found (discovery only)", "Draft: confirmed", "Your reference",
            "Reviewer", "Review date (YYYY-MM-DD)", "Row status", "Reviewer decision / notes (type here)"]
    ws.append(["Model: " + str(model)]); ws.append(["Draft: " + str(draft) + "   approved_for_nltha: " + str(bool(data.get("approved_for_nltha")))])
    ws.append(["Discovery only. Nothing here is approved; copy your decisions back in the readiness window."]); ws.append(head)
    n_rows = 0
    for i, key in enumerate(READINESS_CHECK_KEYS, 1):
        rec = meta.get(key, {}) if isinstance(meta, dict) else {}
        item = inv["checks"].get(key, {})
        files = item.get("files", [])
        status = review_row_status(checks.get(key) is True, evidence.get(key, ""), rec.get("reviewer", ""), rec.get("reviewed_on", ""), files)
        ws.append([i, key.replace("_", " ").capitalize(), item.get("status", "MISSING"), item.get("hint", ""),
                   "yes" if checks.get(key) is True else "no", evidence.get(key, ""), rec.get("reviewer", ""),
                   rec.get("reviewed_on", ""), status, ""])
        n_rows += 1
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="305496")
    widths = [4, 46, 22, 90, 10, 40, 16, 16, 22, 50]
    for col, w in zip("ABCDEFGHIJ", widths):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=5, max_row=4 + n_rows):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = "A4:J%d" % (4 + n_rows)
    fl = wb.create_sheet("Evidence files")
    fl.append(["Check", "File", "SHA-256", "Bytes", "Model identity"])
    for key in READINESS_CHECK_KEYS:
        for f in inv["checks"].get(key, {}).get("files", []):
            fl.append([key, f["path"], f["sha256"], f["bytes"], f["model_identity"]])
    for col, w in zip("ABCDE", (52, 90, 66, 12, 28)):
        fl.column_dimensions[col].width = w
    ident = wb.create_sheet("Model identity")
    for k in ("model_script", "model_script_sha256", "serialized_model_sha256", "purpose"):
        ident.append([k, str(inv.get(k))])
    ident.append(["approved_for_nltha", str(inv.get("approved_for_nltha"))]); ident.column_dimensions["A"].width = 28; ident.column_dimensions["B"].width = 100
    try:
        from components.model.input_identity import input_identity
        md = model.with_name("OpenSees_Complete_Model_Data_V118.json")
        if md.is_file():
            ident.append(["input_identity", input_identity(json.loads(md.read_text(encoding="utf-8-sig")))["label"]])
    except Exception as exc:  # identity is informational here
        ident.append(["input_identity", "unavailable: " + type(exc).__name__])
    ident.append(["workbook_created", date.today().isoformat()])
    wb.save(out)
    return out
