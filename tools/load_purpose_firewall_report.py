"""Write the Excel, Word and chart deliverables for tools/audit_load_purpose_firewall.py.

[REF docs/source/tools/load_purpose_firewall_report.py.md]
[REF engineering/registry/CODE_VALUE_LOCATORS.csv]
Presentation only: it formats an audit dictionary and never recomputes findings. Optional dependencies
(openpyxl, python-docx, matplotlib, pdfplumber) are imported lazily. Code-page excerpts are rendered only when the user
passes local PDF paths, and are written to a separate document that must stay out of version control.
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

STATUS_COLOURS = {"MATCH": "#2a9d8f", "GRAVITY": "#457b9d", "TEST": "#adb5bd", "NOT_A": "#adb5bd", "MISMATCH": "#d62828",
                  "REVIEW": "#f4a261"}
OPEN_ITEMS = [
    ("OPEN_N1", "NBC 105:2025 §3.6 (printed p. 20) defines lambda only for storage (0.6) and other usage (0.3); no roof category. "
                "Table 5-1 (printed p. 30) gives roof Nil for seismic weight.",
     "CLOSED 2026-12-19 (user decision): roof live is not taken in any combination with E; gravity combinations keep it. See docs/nbc105/PROJECT_DECLARATIONS.md section 7."),
    ("OPEN_N2", "IS 16700:2023 §7.2(a) (printed p. 7) asks for rigid end offsets when centerline modelling is used.",
     "Not adopted. Cited as SUPPLEMENTARY_NOT_NBC pointer for the 1200 native rigid-end-zone check only."),
    ("OPEN_IS_TABLE6", "IS 16700:2023 §7.2(c) says 'Table 6' but the printed table is Table 5 (its heading cites clause 7.2).",
     "Cite Table 5; record the internal inconsistency; check the 2025 BIS amendment (tracker)."),
    ("OPEN_IS_AMENDMENT", "IS 16700:2023 Amendment No. 1 (2025) not reconciled against §7.2(d) and Table 5.",
     "Obtain the authenticated amendment before claiming the factors are current."),
    ("OPEN_NATIVE", "No native ETABS/OpenSees run was made. ETABS_OPENSEES_MATCHED, the 768.045 kN residual and "
                    "pointwise 32-support reactions remain NOT_VERIFIED.", "Native Windows evidence is required."),
]


def _colour(status: str) -> str:
    for key, col in STATUS_COLOURS.items():
        if status.startswith(key):
            return col
    return "#6c757d"


def _locators(root: Path) -> list[dict]:
    with open(root / "engineering/registry/CODE_VALUE_LOCATORS.csv", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def charts(audit: dict, out: Path) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out.mkdir(parents=True, exist_ok=True)
    written = []

    active = [f for f in audit["findings"] if f["scope"] == "ACTIVE"]
    per_file = Counter(f["file"] for f in active)
    names = sorted(per_file, key=lambda n: (-per_file[n], n))
    fig, ax = plt.subplots(figsize=(10, 0.45 * len(names) + 1.6))
    for i, name in enumerate(names):
        stat = Counter(f["status"] for f in active if f["file"] == name)
        left = 0
        for st, n in sorted(stat.items()):
            ax.barh(i, n, left=left, color=_colour(st), edgecolor="white")
            left += n
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("factor-map literals per file, active source only\n(teal = equals printed code, blue = full gravity 1.0, grey = unrelated table)")
    ax.set_title("Where code factors are defined", fontsize=11)
    fig.tight_layout()
    p = out / "01_factor_definitions_by_file.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p)

    reach = audit["launcher_reach"]
    fig, ax = plt.subplots(figsize=(10, 0.28 * len(reach) + 1.6))
    vals = [len(r["factor_defining_modules_reached"]) for r in reach]
    ax.barh(range(len(reach)), vals, color=["#e76f51" if v > 1 else "#2a9d8f" if v == 1 else "#ced4da" for v in vals])
    ax.set_yticks(range(len(reach)))
    ax.set_yticklabels([r["launcher"] for r in reach], fontsize=7)
    ax.invert_yaxis()
    ax.set_xlabel("factor-defining modules reachable by static import (not proof of runtime use; orange = more than one)")
    ax.set_title("Launchers vs factor-defining modules", fontsize=11)
    fig.tight_layout()
    p = out / "02_launcher_reach.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p)

    tags = set(audit["contract_support_tags"])
    fig, ax = plt.subplots(figsize=(10, 3.2))
    for n in range(1, 77):
        row, col = divmod(n - 1, 19)
        phys = n in tags
        ax.add_patch(plt.Rectangle((col, -row), 0.92, 0.85, color="#1d3557" if phys else "#a8dadc"))
        ax.text(col + 0.46, -row + 0.42, str(n), ha="center", va="center", fontsize=8, color="white" if phys else "#1d3557")
    ax.set_xlim(0, 19)
    ax.set_ylim(-3.2, 1)
    ax.axis("off")
    ax.set_title("IDs 1-76: dark = 32 physical foundation supports (from the READ-FIRST contract); "
                 "light = the other 44 mapped IDs, shear-wall mesh points (arithmetic complement)", fontsize=9)
    fig.tight_layout()
    p = out / "03_support_tag_map.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p)

    rows = [("Seismic weight\nNBC 5.2 / Table 5-1", "1.0", "0.60", "0.30", "0.0 (Nil)"),
            ("Design combination lambda\nNBC 3.6", "1.0", "0.6", "0.3", "not defined"),
            ("Full gravity\n1.0D + 1.0L", "1.0", "1.0", "1.0", "1.0"),
            ("Initial P-Delta\nIS 16700 7.2(d)", "1.2", "IL 0.5", "IL 0.5", "EL/WL +/-1.5")]
    fig, ax = plt.subplots(figsize=(10, 2.8))
    ax.axis("off")
    tbl = ax.table(cellText=[list(r[1:]) for r in rows], rowLabels=[r[0] for r in rows],
                   colLabels=["Dead", "Storage live", "Other live", "Roof live"], loc="center", cellLoc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9)
    tbl.scale(1, 2.1)
    ax.set_title("The four load purposes that must never share factors (printed-code values)", fontsize=10)
    fig.tight_layout()
    p = out / "04_load_purpose_factor_matrix.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p)
    return written


def workbook(audit: dict, root: Path, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    wb = Workbook()

    def sheet(title, header, rows, widths=None):
        ws = wb.create_sheet(title)
        ws.append(header)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1D3557")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for r in rows:
            ws.append(list(r))
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, h in enumerate(header, 1):
            width = (widths or {}).get(h, min(60, max(12, len(h) + 2)))
            ws.column_dimensions[get_column_letter(i)].width = width
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        return ws

    ws = wb.active
    ws.title = "README_Scope"
    s = audit["summary"]
    lines = [("Scope", audit["scope"]),
             ("Purpose", "Load-purpose firewall audit: where NBC 105:2025 and IS 16700:2023 factors and the 32 support tags are defined."),
             ("Status", "SOURCE_CHECKED only. NUMERICALLY_CONVERGED / ETABS_OPENSEES_MATCHED / EXPERIMENT_VALIDATED / CODE_ACCEPTED: NOT_VERIFIED."),
             ("Limit", "Static AST scan. Equal to printed code means the number matches the page, not that the model is accepted."),
             *[(f"SHA-256 {k}", v) for k, v in audit["source_sha256"].items()],
             *[(k, str(v)) for k, v in s.items()]]
    for row in lines:
        ws.append(list(row))
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 110
    for c in ws["A"]:
        c.font = Font(bold=True)

    loc = _locators(root)
    sheet("Code_Value_Locators", list(loc[0].keys()), [list(r.values()) for r in loc],
          {"quantity": 44, "printed_text": 44, "note": 60, "source_sha256": 22, "edition": 24})
    sheet("Firewall_Findings", ["scope", "status", "kind", "role", "file", "line", "name", "values", "citation", "note"],
          [[f["scope"], f["status"], f["kind"], f["role"], f["file"], f["line"], f["name"],
            "; ".join(f"{k}={v}" for k, v in sorted(f["values"].items())), f["citation"], f["note"]]
           for f in audit["findings"]], {"file": 58, "citation": 50, "note": 40, "values": 36})
    sheet("Duplicate_Families", ["kind", "values", "file_count", "canonical_owner_present", "classification_label", "files", "action"],
          [[d["kind"], "; ".join(f"{k}={v}" for k, v in sorted(d["values"].items())), d["file_count"],
            d["canonical_owner_present"], d["classification_label"], "\n".join(d["files"]), d["action"]]
           for d in audit["duplicate_families"]], {"files": 70, "action": 50})
    sheet("Clone_Pairs", ["a", "b", "line_similarity", "sha256_equal"],
          [[c["a"], c["b"], c["line_similarity"], c["sha256_equal"]] for c in audit["clone_pairs"]], {"a": 60, "b": 60})
    tags = set(audit["contract_support_tags"])
    sheet("Support_Tags", ["id", "classification", "basis"],
          [[n, "PHYSICAL_FOUNDATION_SUPPORT" if n in tags else "SHEAR_WALL_MESH_POINT",
            "READ-FIRST contract list" if n in tags else "arithmetic complement of the 32 within IDs 1-76"] for n in range(1, 77)],
          {"classification": 32, "basis": 50})
    sheet("Support_Tag_Literals", ["scope", "status", "file", "line", "name", "count"],
          [[t["scope"], t["status"], t["file"], t["line"], t["name"], t["count"]] for t in audit["support_tag_literals"]],
          {"file": 80})
    sheet("Launcher_Reach", ["launcher", "reachable_modules", "factor_defining_modules_reached", "note"],
          [[r["launcher"], r["reachable_modules"], "\n".join(r["factor_defining_modules_reached"]), r["note"]]
           for r in audit["launcher_reach"]], {"launcher": 40, "factor_defining_modules_reached": 70})
    sheet("Open_Items", ["id", "finding", "handling"], [list(o) for o in OPEN_ITEMS], {"finding": 80, "handling": 70})
    wb.save(path)


def report(audit: dict, root: Path, path: Path, chart_paths: list[Path]) -> None:
    from docx import Document
    from docx.shared import Inches, Pt

    doc = Document()
    doc.styles["Normal"].font.size = Pt(10)
    doc.add_heading("Load-purpose firewall audit (Phase 1, read-only)", 0)
    doc.add_paragraph("Scope: where NBC 105:2025 and IS 16700:2023 factors and the 32 physical support tags are defined in the "
                      "repository. Static scan only; nothing was solved, and no ETABS or OpenSees result is claimed.")
    doc.add_heading("1. Status of this document", 1)
    for k, v in (("SOURCE_CHECKED", "values compared with the printed code pages (see section 3)"),
                 ("NUMERICALLY_CONVERGED", "NOT_VERIFIED (no solve)"), ("ETABS_OPENSEES_MATCHED", "NOT_VERIFIED"),
                 ("EXPERIMENT_VALIDATED", "NOT_VERIFIED"), ("CODE_ACCEPTED", "NOT_VERIFIED")):
        doc.add_paragraph(f"{k}: {v}", style="List Bullet")
    s = audit["summary"]
    doc.add_heading("2. Result in one table", 1)
    t = doc.add_table(rows=1, cols=2)
    t.style = "Light Grid Accent 1"
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Measure", "Value"
    for k, v in (("Python files scanned", s["files_scanned"]), ("Factor-map literals found (all scopes)", s["factor_findings"]),
                 ("... in active source", s["factor_findings_by_scope"]["ACTIVE"]),
                 ("Active values that DIFFER from the printed code", s["mismatches_active"]),
                 ("Active independent literals (not the canonical owner)", s["active_independent_literals"]),
                 ("Duplicate families", s["duplicate_families"]),
                 ("32-support tag literals found / differing from contract", f"{s['support_tag_literals']} / {s['support_tag_literals_differing']}"),
                 ("Physical supports; other mapped IDs (76 - 32)", f"{s['contract_support_count']}; {s['mapped_ids_1_to_76_minus_supports']}")):
        r = t.add_row().cells
        r[0].text, r[1].text = str(k), str(v)
    doc.add_paragraph("Reading: the numbers are right, but the same numbers are retyped in several modules. The risk is future drift "
                      "between copies, not a wrong value today.")
    doc.add_heading("3. Code values and where they were read", 1)
    doc.add_paragraph("Every row records the code, edition, clause, table, printed page and PDF page (they differ), and the SHA-256 of "
                      "the file read. Method TEXT_EXTRACT_PDFPLUMBER means text extraction; VISUAL_PAGE_IMAGE means the page image "
                      "was read by eye because the equations are not extractable as text.")
    loc = _locators(root)
    t = doc.add_table(rows=1, cols=6)
    t.style = "Light Grid Accent 1"
    for c, h in zip(t.rows[0].cells, ("value_id", "clause / table", "printed p.", "PDF p.", "printed text", "method")):
        c.text = h
    for r in loc:
        cells = t.add_row().cells
        cells[0].text, cells[1].text = r["value_id"], f"{r['clause']} | {r['table_or_figure']}"
        cells[2].text, cells[3].text, cells[4].text, cells[5].text = r["printed_page"], r["pdf_page"], r["printed_text"], r["verification_method"]
    for k, v in audit["source_sha256"].items():
        doc.add_paragraph(f"{k} SHA-256: {v}")
    doc.add_heading("4. Charts", 1)
    for p in chart_paths:
        doc.add_picture(str(p), width=Inches(6.3))
    doc.add_heading("5. Duplicate families (detect only)", 1)
    for d in audit["duplicate_families"]:
        doc.add_paragraph(f"{d['kind']} {d['values']} defined in {d['file_count']} files "
                          f"(canonical owner among them: {d['canonical_owner_present']})", style="List Bullet")
        for f in d["files"]:
            doc.add_paragraph(f, style="List Bullet 2")
    for c in audit["clone_pairs"]:
        doc.add_paragraph(f"Near-clone file pair: {c['a']} and {c['b']} (line similarity {c['line_similarity']}, "
                          f"identical: {c['sha256_equal']})", style="List Bullet")
    doc.add_heading("6. Open items needing a decision or evidence", 1)
    for oid, finding, handling in OPEN_ITEMS:
        doc.add_paragraph(f"{oid}: {finding} Handling: {handling}", style="List Bullet")
    doc.add_heading("7. How to verify this yourself", 1)
    for step in ("Open the Excel sheet Code_Value_Locators and pick a row.",
                 "Open the code PDF at the PDF page (not the printed page) and compare the printed text with printed_text.",
                 "Or open the local-only excerpt document, which shows the cropped page region next to the value.",
                 "Open Firewall_Findings and filter scope = ACTIVE to see every place the number is defined.",
                 "Re-run: python tools/audit_load_purpose_firewall.py --fail-on-mismatch"):
        doc.add_paragraph(step, style="List Number")
    doc.save(path)


def excerpts(audit: dict, root: Path, path: Path, nbc_pdf: str | None, is_pdf: str | None, tmp: Path) -> int:
    """Local-only document of cropped code-page regions beside each value (do not commit it)."""
    import pdfplumber
    from docx import Document
    from docx.shared import Inches

    pdfs = {"NBC 105:2025": nbc_pdf, "IS 16700:2023": is_pdf}
    doc = Document()
    doc.add_heading("Code excerpts for manual checking (LOCAL ONLY - do not commit or share)", 0)
    doc.add_paragraph("Each crop is the region of the printed page that holds the value. The source files carry a personal download "
                      "watermark and the standards are copyrighted; keep this document private.")
    tmp.mkdir(parents=True, exist_ok=True)
    done, n = set(), 0
    opened = {k: pdfplumber.open(v) for k, v in pdfs.items() if v}
    try:
        for r in _locators(root):
            pdf = opened.get(r["code"])
            key = (r["code"], r["pdf_page"], r["crop_anchor"])
            if pdf is None or not r["crop_anchor"] or key in done:
                continue
            page = pdf.pages[int(r["pdf_page"]) - 1]
            hits = page.search(r["crop_anchor"], regex=False)
            if not hits:
                continue
            top = max(hits[0]["top"] - 8, 0)
            box = (0, top, page.width, min(top + float(r["crop_height_pt"]), page.height))
            img = tmp / f"{len(done):03d}.png"
            page.crop(box).to_image(resolution=120).save(str(img))
            done.add(key)
            ids = [x["value_id"] for x in _locators(root) if (x["code"], x["pdf_page"], x["crop_anchor"]) == key]
            doc.add_heading(f"{r['code']} - printed p. {r['printed_page']} (PDF p. {r['pdf_page']}) - {r['clause']}", 2)
            doc.add_paragraph("Registry rows covered: " + ", ".join(ids))
            doc.add_picture(str(img), width=Inches(6.3))
            n += 1
    finally:
        for p in opened.values():
            p.close()
    doc.save(path)
    return n


def write_reports(audit: dict, root: Path, out: Path, nbc_pdf: str | None = None, is_pdf: str | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    chart_paths = charts(audit, out / "charts")
    workbook(audit, root, out / "FIREWALL_AUDIT.xlsx")
    report(audit, root, out / "FIREWALL_AUDIT_REPORT.docx", chart_paths)
    written = {"xlsx": "FIREWALL_AUDIT.xlsx", "docx": "FIREWALL_AUDIT_REPORT.docx", "charts": [p.name for p in chart_paths]}
    if nbc_pdf or is_pdf:
        local = out / "PRIVATE_LOCAL_ONLY"
        written["excerpt_crops"] = excerpts(audit, root, local / "CODE_EXCERPTS_LOCAL_ONLY.docx", nbc_pdf, is_pdf, local / "_crops")
    return written
