"""One-workbook review sheet for every nonlinear-readiness check (no tkinter).

[REF docs/source/components/model/readiness_workbook.py.md (software rule; no external source)]
Discovery and layout only: this module never ticks a check, never sets a reviewer and never approves a model for NLTHA.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

PLACEHOLDER_MAX_LEN = 3
CHECK_SHEETS = (
    "01 Topology", "02 Wall and coupling mesh", "03 Wall materials", "04 Frame reinforcement",
    "05 Slab and diaphragm", "06 Gravity loads", "07 Seismic mass", "08 Foundation supports",
    "09 Signed P-Delta", "10 Gravity and preload", "11 Modal participation", "12 FVD scenario",
    "13 Device qualification", "14 Rayleigh damping", "15 Component benchmarks", "16 Motion pair",
)


def review_row_status(confirmed, reference, reviewer, reviewed_on, evidence_files):
    """Classify draft evidence and reviewer metadata.

    [REF docs/source/components/model/readiness_workbook.py.md]
    """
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
    """Write the review workbook, including an evidence sheet per readiness check.

    [REF docs/source/components/model/readiness_workbook.py.md]
    Refuses to overwrite an existing file.
    """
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
    for i, (key, tab) in enumerate(zip(READINESS_CHECK_KEYS, CHECK_SHEETS, strict=True), 1):
        rec = meta.get(key, {}) if isinstance(meta, dict) else {}
        item = inv["checks"].get(key, {})
        files = item.get("files", [])
        status = review_row_status(checks.get(key) is True, evidence.get(key, ""), rec.get("reviewer", ""), rec.get("reviewed_on", ""), files)
        ws.append([i, key.replace("_", " ").capitalize(), item.get("status", "MISSING"), item.get("hint", ""),
                   "yes" if checks.get(key) is True else "no", evidence.get(key, ""), rec.get("reviewer", ""),
                   rec.get("reviewed_on", ""), status, ""])
        _add_check_sheet(wb, ws, i + 4, key, tab, files)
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
    _add_main_sheets(wb, model, ws)
    wb.save(out)
    return out


def _add_check_sheet(wb, summary, row, key, tab, files):
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.hyperlink import Hyperlink

    page = wb.create_sheet(tab)
    page.sheet_view.showGridLines = False
    page["B2"] = summary.cell(row, 2).value
    page["B2"].font = Font(size=14, bold=True, color="233B50")
    for cell in page["B2:E2"][0]:
        cell.border = Border(bottom=Side(style="thin", color="A5B9C7"))
    page["B3"] = tab
    page["D3"] = "Review checklist"
    page["D3"].hyperlink = Hyperlink(ref="D3", location=f"'Review checklist'!B{row}")
    page["D3"].style = "Hyperlink"
    summary.cell(row, 2).hyperlink = Hyperlink(ref=f"B{row}", location=f"'{tab}'!B2")
    summary.cell(row, 2).style = "Hyperlink"
    page["B5"] = key
    page["B6"], page["C6"] = "Evidence status", summary.cell(row, 3).value
    page["B7"], page["C7"] = "Draft confirmed", summary.cell(row, 5).value
    page["B8"], page["C8"] = "Review status", summary.cell(row, 9).value
    page["B9"], page["C9"] = "Evidence context", summary.cell(row, 4).value or "No source evidence discovered."
    page["C9"].alignment = Alignment(wrap_text=True, vertical="top")
    page.row_dimensions[9].height = 72
    page["B10"], page["C10"] = "Reviewer notes", f'=IF(\'Review checklist\'!J{row}="","",\'Review checklist\'!J{row})'
    page["C10"].alignment = Alignment(wrap_text=True, vertical="top")
    page.row_dimensions[10].height = 34
    for column, value in enumerate(("File", "SHA-256", "Bytes", "Model identity"), 2):
        cell = page.cell(12, column, value)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="233B50")
    for index, item in enumerate(files, 13):
        for column, field in enumerate(("path", "sha256", "bytes", "model_identity"), 2):
            page.cell(index, column, item[field])
    if files:
        page.auto_filter.ref = f"B12:E{12 + len(files)}"
    for column, width in zip("ABCDE", (2, 65, 70, 15, 36)):
        page.column_dimensions[column].width = width


OPEN_ITEMS = (
    ("Lintel reinforcement", "Needed for any lintel/coupling-beam capacity; not inferred.", "User drawings"),
    ("Wall boundary-zone lengths", "Research option: outermost K mesh panels from node positions (wall_boundary_mapping --from-node-positions); design lengths need drawings.", "User drawings / K choice"),
    ("Project wall and frame material calibration", "Blocks production NLTHA (project_material_calibration); PEER card is a research transfer.", "Calibration evidence"),
    ("FVD temperature and fatigue data", "Not in the model; damper force-velocity law is a nominal card.", "Manufacturer data"),
    ("Brace steel grade", "Replay uses a nominal 345 MPa override.", "User drawings"),
    ("Storey-13 outrigger Windows conversion and run", "Replays use the storey-3 export.", "User run"),
    ("Human approval (approved_for_nltha)", "Only the reviewer can set it, after evidenced review of every item.", "Reviewer"),
)


def _flatten(value, prefix=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _flatten(v, prefix + ("." if prefix else "") + str(k))
    elif isinstance(value, list):
        if all(not isinstance(v, (dict, list)) for v in value):
            yield prefix, ", ".join(str(v) for v in value[:40])
        else:
            for i, v in enumerate(value[:40]):
                yield from _flatten(v, prefix + "[%d]" % i)
    else:
        yield prefix, value


def _add_main_sheets(wb, model, checklist_ws):
    """Workstreams, values in use, missing inputs and open items, so one workbook covers every review."""
    from openpyxl.styles import Font, PatternFill
    def header(sheet, widths):
        for c in sheet[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="305496")
        for col, w in zip("ABCDEFGH", widths):
            sheet.column_dimensions[col].width = w
        sheet.freeze_panes = "A2"
    try:
        from components.model.readiness_dashboard import audit
        report = audit(model.parent, model)
        sh = wb.create_sheet("Workstreams")
        sh.append(["Workstream", "Status", "Files found", "Claim problem", "Next action", "Reviewer decision / notes (type here)"])
        for g in report["groups"]:
            sh.append([g["title"], g["status"], len(g["evidence"]), g.get("claim_problem", ""), g["next_action"], ""])
        header(sh, (46, 34, 10, 60, 60, 50))
    except Exception as exc:
        wb.create_sheet("Workstreams").append(["Dashboard audit unavailable: " + type(exc).__name__ + ": " + str(exc)[:200]])
    try:
        from components.model.readiness_available_values import collect_available_project_values
        snap = collect_available_project_values(model)
        sv = wb.create_sheet("Values in use")
        sv.append(["Group", "Parameter", "Value", "Reviewer decision / notes (type here)"])
        for group, body in snap.get("available_values", {}).items():
            for key, val in _flatten(body):
                sv.append([group, key, val if isinstance(val, (int, float, bool)) else str(val)[:300], ""])
        header(sv, (30, 70, 60, 50))
        sm = wb.create_sheet("Missing inputs")
        sm.append(["Missing production input", "Reviewer decision / notes (type here)"])
        for item in snap.get("missing_production_inputs", []):
            sm.append([str(item), ""])
        header(sm, (60, 50))
    except Exception as exc:
        wb.create_sheet("Values in use").append(["Available values unavailable: " + type(exc).__name__ + ": " + str(exc)[:200]])
    try:
        from components.nonlinear_time_history.damped_nltha_input_register import build_register
        sd = wb.create_sheet("Damped NLTHA inputs")
        sd.append(["Group", "Input", "Value", "Unit", "Register keys", "Status", "Note", "Reviewer decision / notes (type here)"])
        for r in build_register():
            sd.append([r["group"], r["input"], r["value"] if isinstance(r["value"], (int, float)) else ("" if r["value"] is None else str(r["value"])),
                       r["unit"], r["register_keys"], r["status"], r["note"], ""])
        header(sd, (12, 46, 22, 16, 44, 34, 90, 40))
    except Exception as exc:
        wb.create_sheet("Damped NLTHA inputs").append(["Register unavailable: " + type(exc).__name__ + ": " + str(exc)[:200]])
    so = wb.create_sheet("Open items")
    so.append(["Item", "Why it matters", "Needs", "Status (type here)"])
    for row in OPEN_ITEMS:
        so.append([*row, "OPEN"])
    header(so, (46, 90, 28, 24))
    order = ["Review checklist", "Workstreams", "Values in use", "Missing inputs", "Damped NLTHA inputs", "Open items", "Evidence files", "Model identity"]
    wb._sheets = [wb[n] for n in order if n in wb.sheetnames] + [w for w in wb._sheets if w.title not in order]
