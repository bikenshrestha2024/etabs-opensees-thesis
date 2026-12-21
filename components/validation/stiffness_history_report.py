"""Publish the stiffness change during a time history as JSON, CSV, Excel, Word and PNG.

[REF docs/source/components/validation/stiffness_history_report.py.md]
"""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from components.validation.stiffness_conditioning_report import _jsonable
from components.validation.stiffness_sensitivity_report import _project

READ_FIRST = (
    "Diagnostic, not engineering acceptance. Stiffness is the peak-to-peak secant of each half cycle, read "
    "from files the NLTHA run already wrote: base shear (support reactions, gravity baseline removed) "
    "against roof displacement in X and Y, and force against stroke for each FVD or BRB. At the turning "
    "points the velocity is near zero, so viscous forces add little. The ratio is to the reference you "
    "gave, or else to the first half cycle (which may already be nonlinear). sqrt(K_ref / K_min) is a "
    "period-elongation indicator, not a modal period. Storey shears are not recorded, so storeys are not "
    "checked here. Device force signs carry the recorder's sign_convention. Check the run status column: "
    "a run that did not complete gives a partial history.")
SUMMARY_COLUMNS = ("case", "run_status", "channel", "item", "units", "n_half_cycles", "reference_stiffness",
                   "reference_basis", "peak_amplitude", "stiffness_at_peak_amplitude", "time_at_peak_amplitude",
                   "min_stiffness", "time_at_min_stiffness", "last_stiffness", "ratio_at_peak_amplitude",
                   "min_ratio", "last_ratio", "period_ratio_indicator_max", "total_work", "reversal_threshold",
                   "status")
CYCLE_COLUMNS = ("case", "channel", "item", "index", "t_start", "t_end", "u_start", "u_end", "f_start", "f_end",
                 "amplitude", "offset", "secant_stiffness", "ratio_to_reference", "work")


def summary_rows(result):
    """One row per case and channel. [REF docs/source/components/validation/stiffness_history_report.py.md]"""
    return [dict(case=c["case"], run_status=c["run_status"], channel=ch["channel"], item=ch["item"],
                 units=ch["units"], reversal_threshold=ch["reversal_threshold"], **ch["summary"])
            for c in result["cases"] for ch in c["channels"]]


def cycle_rows(result):
    """One row per half cycle. [REF docs/source/components/validation/stiffness_history_report.py.md]"""
    return [dict(case=c["case"], channel=ch["channel"], item=ch["item"], **r)
            for c in result["cases"] for ch in c["channels"] for r in ch["half_cycles"]]


def _figure(result, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), dpi=150)
    for ax, axis in zip(axes, "XY"):
        for c in result["cases"]:
            for ch in c["channels"]:
                if ch["channel"] == "BASE_SHEAR_ROOF" and ch["item"] == axis and ch["half_cycles"]:
                    rows = [r for r in ch["half_cycles"] if r.get("ratio_to_reference") is not None]
                    ax.plot([r["t_end"] for r in rows], [r["ratio_to_reference"] for r in rows], marker="o",
                            markersize=2.5, linewidth=1, label=c["case"])
        ax.axhline(1.0, color="grey", linewidth=0.6)
        ax.set_xlabel("Time at end of half cycle (s)")
        ax.set_ylabel(f"K / K_ref, base shear vs roof {axis}")
        ax.set_ylim(bottom=0)
        ax.legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, folder):
    """Write every output into folder. Returns the list of written paths. [REF docs/source/components/validation/stiffness_history_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    summary, cycles = summary_rows(result), cycle_rows(result)
    written = [atomic_json(folder / "Stiffness_Change.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                                read_first=READ_FIRST, result=_jsonable(result))),
               write_table(folder / "Stiffness_Change_Summary.csv", _project(summary, SUMMARY_COLUMNS),
                           columns=SUMMARY_COLUMNS),
               write_table(folder / "Half_Cycles.csv", _project(cycles, CYCLE_COLUMNS), columns=CYCLE_COLUMNS)]
    png = folder / "Stiffness_Change.png"
    _figure(result, png)
    written.append(png)
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[42] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        from openpyxl import Workbook
        from components.inputs.output_contract import style_workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(list(SUMMARY_COLUMNS))
        for r in _project(summary, SUMMARY_COLUMNS):
            ws.append([r[c] for c in SUMMARY_COLUMNS])
        sheet = wb.create_sheet("Half cycles")
        sheet.append(list(CYCLE_COLUMNS))
        for r in _project(cycles, CYCLE_COLUMNS):
            sheet.append([r[c] for c in CYCLE_COLUMNS])
        wb.create_sheet("Read first").append([READ_FIRST])
        style_workbook(wb).save(folder / "Stiffness_Change.xlsx")
        written.append(folder / "Stiffness_Change.xlsx")
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[42] python-docx not installed: Word report skipped")
    else:
        written.append(_word(summary, png, folder))
    return [Path(p) for p in written]


def _word(summary, png, folder):
    from docx import Document
    from docx.shared import Inches
    cols = ("case", "run_status", "channel", "item", "n_half_cycles", "reference_stiffness", "min_ratio",
            "last_ratio", "period_ratio_indicator_max", "status")
    doc = Document()
    doc.add_heading("Stiffness change during the time history", level=1)
    doc.add_paragraph(READ_FIRST)
    doc.add_picture(str(png), width=Inches(6.5))
    doc.add_heading("Summary", level=2)
    t = doc.add_table(rows=1, cols=len(cols))
    t.style = "Light Grid Accent 1"
    for cell, head in zip(t.rows[0].cells, cols):
        cell.text = head
    for r in summary:
        for cell, c in zip(t.add_row().cells, cols):
            v = r.get(c)
            cell.text = f"{v:.4g}" if isinstance(v, float) else str(v if v is not None else "")
    doc.add_heading("Method and sources", level=2)
    doc.add_paragraph("See docs/source/components/validation/stiffness_history.py.md. Every half cycle is in "
                      "Half_Cycles.csv and the Excel workbook.")
    doc.save(folder / "Stiffness_Change.docx")
    return folder / "Stiffness_Change.docx"
