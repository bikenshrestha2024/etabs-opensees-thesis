"""Publish a storey stiffness profile and soft-storey screen as JSON, CSV, Excel, Word and PNG.

[REF docs/source/components/validation/storey_stiffness_report.py.md]
"""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from components.validation.stiffness_conditioning_report import _jsonable

READ_FIRST = (
    "Diagnostic screen, not engineering acceptance. Storey stiffness is the secant value storey shear / "
    "interstorey displacement at the diaphragm master under a reference lateral load. A storey is flagged "
    "soft if its stiffness is below 0.7 of the storey above or 0.8 of the mean of the three storeys above "
    "(NBC 105:2025 §5.4.1.2, printed p. 33; definition §1.3, printed p. 5), using the repository's existing "
    "response_checks.irregularity. The top storey is not screened. Stiffness is not strength: the "
    "§5.4.1.1 weak-storey check needs reviewed capacities. The 44 shear-wall mesh points stay shell nodes.")
COLUMNS = ("case", "axis", "storey", "stiffness", "ratio_to_above", "ratio_to_three_above_mean", "status")


def _figure(result, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    axes_names = sorted({r["axis"] for r in result["rows"]})
    fig, axes = plt.subplots(1, len(axes_names), figsize=(5 * len(axes_names), 5), dpi=150, squeeze=False)
    for ax, axis in zip(axes[0], axes_names):
        for case in sorted({r["case"] for r in result["rows"] if r["axis"] == axis}):
            rows = [r for r in result["rows"] if r["axis"] == axis and r["case"] == case and r["stiffness"]]
            line, = ax.plot([r["stiffness"] for r in rows], [r["storey"] for r in rows], marker="o",
                            markersize=2.5, linewidth=1, label=case)
            soft = [r for r in rows if r["status"] == "IRREGULAR"]
            ax.scatter([r["stiffness"] for r in soft], [r["storey"] for r in soft], s=40, facecolors="none",
                       edgecolors="red", zorder=3)
        ax.set_xscale("log")
        ax.set_xlabel(f"Storey stiffness {axis} (kN/m, log scale)")
        ax.set_ylabel("Storey")
        ax.set_title("Red circles: NBC 5.4.1.2 soft storey", fontsize=8)
        ax.legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, source, folder):
    """Write every output into folder. Returns the list of written paths. [REF docs/source/components/validation/storey_stiffness_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = [atomic_json(folder / "Storey_Stiffness.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                                read_first=READ_FIRST, source=source, result=_jsonable(result))),
               write_table(folder / "Storey_Stiffness_Profile.csv", result["rows"], columns=COLUMNS),
               write_table(folder / "Soft_Storeys.csv", result["soft_storeys"], columns=COLUMNS)]
    png = folder / "Storey_Stiffness_Profile.png"
    _figure(result, png)
    written.append(png)
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[41] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        from openpyxl import Workbook
        from components.inputs.output_contract import style_workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Summary"
        for key, value in (("Source", source.get("label", "")), ("Route", source.get("route", "")),
                           ("Overall", result["overall"]), ("Soft storeys", len(result["soft_storeys"])),
                           ("Note", result["note"])):
            ws.append([key, str(value)])
        for title, rows in (("Profile", result["rows"]), ("Soft storeys", result["soft_storeys"])):
            sheet = wb.create_sheet(title)
            sheet.append(list(COLUMNS))
            for r in rows:
                sheet.append([r.get(c) for c in COLUMNS])
        wb.create_sheet("Read first").append([READ_FIRST])
        style_workbook(wb).save(folder / "Storey_Stiffness.xlsx")
        written.append(folder / "Storey_Stiffness.xlsx")
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[41] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, source, png, folder))
    return [Path(p) for p in written]


def _word(result, source, png, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("Storey stiffness profile and soft-storey screen", level=1)
    doc.add_paragraph(READ_FIRST)
    doc.add_paragraph(f"Source: {source.get('label', '')}. Route: {source.get('route', '')}. "
                      f"Overall: {result['overall']}.")
    doc.add_picture(str(png), width=Inches(6.5))
    doc.add_heading("Soft storeys found" if result["soft_storeys"] else "No soft storey in evaluated storeys", level=2)
    rows = result["soft_storeys"] or result["rows"]
    t = doc.add_table(rows=1, cols=len(COLUMNS))
    t.style = "Light Grid Accent 1"
    for cell, head in zip(t.rows[0].cells, COLUMNS):
        cell.text = head
    for r in rows:
        for cell, c in zip(t.add_row().cells, COLUMNS):
            v = r.get(c)
            cell.text = f"{v:.4g}" if isinstance(v, float) else str(v if v is not None else "")
    doc.add_heading("Method and sources", level=2)
    doc.add_paragraph("See docs/source/components/validation/storey_stiffness_profile.py.md.")
    doc.save(folder / "Storey_Stiffness.docx")
    return folder / "Storey_Stiffness.docx"
