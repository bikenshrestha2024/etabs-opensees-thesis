"""Publish a stiffness modifier sensitivity study as JSON, CSV, Excel, Word and PNG.

[REF docs/source/components/validation/stiffness_sensitivity_report.py.md]
"""
from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path

from components.validation.stiffness_conditioning_report import _jsonable

READ_FIRST = (
    "Diagnostic only, not engineering acceptance. Each variant changes one stiffness group of the "
    "as-built model in place (OpenSees parameters) to a code target: NBC 105:2025 §3.4 Table 3-1 "
    "(printed p. 19) for walls, columns and beams, IS 16700:2023 Table 5 (project-adopted) for slab Ig. "
    "Factors are target / as-built modifier. Periods come from the repository eigen solver. Drifts, "
    "storey stiffness (storey shear / interstorey displacement) and base-shear shares come from a "
    "reference lateral load F_i proportional to m_i h_i totalling 1% of the master-node seismic weight, "
    "applied alone to the unloaded model (existing load patterns removed). That load compares variants; "
    "it is not the NBC 105 design load. Shares use the launcher 39 transfer check. Shell variants keep "
    "the as-built ShellMITC4 drilling stiffness (set once when the element is created), so they differ "
    "slightly from a rebuilt model (1.2% drift, 0.3% period in the repository test); frame variants are "
    "exact. The 44 shear-wall mesh points stay shell nodes.")

VARIANT_COLUMNS = ("variant", "basis", "change", "families", "tags", "property", "factor",
                   "target_modifier", "as_built_modifier")
STOREY_COLUMNS = ("variant", "direction", "storey", "node", "height", "force", "displacement",
                  "drift_ratio", "shear", "stiffness")
UNSUPPORTED_COLUMNS = ("variant", "element", "type", "property", "name", "reason")


def _finite(value):
    return None if isinstance(value, float) and not math.isfinite(value) else value


def _project(rows, columns):
    return [{c: _finite(r.get(c)) for c in columns} for r in rows]


def variant_rows(variants):
    """Flat table of every change in every variant. [REF docs/source/components/validation/stiffness_sensitivity_report.py.md]"""
    return [dict(variant=v["name"], basis=v.get("basis", ""), change=i, families=";".join(c.get("families", ())),
                 tags=";".join(str(t) for t in c.get("tags", ())), property=c["property"], factor=c["factor"],
                 target_modifier=c.get("target_modifier"), as_built_modifier=c.get("as_built_modifier"))
            for v in variants for i, c in enumerate(v["changes"], 1)]


def storey_rows(cases):
    """Per case, direction and storey response. [REF docs/source/components/validation/stiffness_sensitivity_report.py.md]"""
    return [dict(variant=c["name"], direction=d, **s) for c in cases for d, lat in c["lateral"].items()
            for s in lat["storeys"]]


def _figure(result, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = result["comparison"]
    cases = result["cases"]
    directions = list(cases[0]["lateral"])
    fig, axes = plt.subplots(1, 1 + len(directions), figsize=(5 + 4 * len(directions), 4.2), dpi=150)
    names = [r["variant"] for r in rows[1:]]
    changes = [r.get("T1_change_pct") or 0.0 for r in rows[1:]]
    axes[0].barh(names, changes, color="#3b6ea5")
    axes[0].axvline(0, color="black", linewidth=0.6)
    axes[0].set_xlabel("Change in T1 against BASE (%)")
    axes[0].tick_params(axis="y", labelsize=7)
    for ax, d in zip(axes[1:], directions):
        for c in cases:
            s = c["lateral"][d]["storeys"]
            ax.plot([abs(r["drift_ratio"]) for r in s], [r["storey"] for r in s],
                    marker="o", markersize=2.5, linewidth=1.6 if c["name"] == "BASE" else 0.9,
                    color="black" if c["name"] == "BASE" else None, label=c["name"])
        ax.set_xlabel(f"|drift ratio| {d}, reference load")
        ax.set_ylabel("Storey")
    axes[-1].legend(fontsize=6, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, source, folder):
    """Write every output into folder. Returns the list of written paths. [REF docs/source/components/validation/stiffness_sensitivity_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = [atomic_json(folder / "Stiffness_Sensitivity.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                                read_first=READ_FIRST, source=source, result=_jsonable(result)))]
    summary_columns = list(dict.fromkeys(k for r in result["comparison"] for k in r))
    tables = {"Sensitivity_Summary.csv": (result["comparison"], summary_columns),
              "Variants.csv": (variant_rows(result["variants"]), VARIANT_COLUMNS),
              "Storey_Response.csv": (storey_rows(result["cases"]), STOREY_COLUMNS),
              "Unsupported_Elements.csv": (result["unsupported"], UNSUPPORTED_COLUMNS)}
    for name, (rows, cols) in tables.items():
        written.append(write_table(folder / name, _project(rows, cols), columns=cols))
    png = folder / "Stiffness_Sensitivity.png"
    _figure(result, png)
    written.append(png)
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[40] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        written.append(_workbook(result, source, tables, folder))
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[40] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, source, png, folder))
    return [Path(p) for p in written]


def _workbook(result, source, tables, folder):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Source"
    for key, value in source.items():
        ws.append([key, str(value)])
    ws.append(["Periods computed", len(result["cases"][0]["periods"])])
    ws.append(["Removed load patterns", ", ".join(map(str, result["removed_patterns"]))])
    for name, (rows, cols) in tables.items():
        sheet = wb.create_sheet(name[:-4].replace("_", " ")[:31])
        sheet.append(list(cols))
        for r in _project(rows, cols):
            sheet.append([r.get(c) for c in cols])
    wb.create_sheet("Read first").append([READ_FIRST])
    style_workbook(wb).save(folder / "Stiffness_Sensitivity.xlsx")
    return folder / "Stiffness_Sensitivity.xlsx"


def _word(result, source, png, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("Stiffness modifier sensitivity", level=1)
    doc.add_paragraph(READ_FIRST)
    doc.add_paragraph(f"Source: {source.get('label', '')}. State: {source.get('state', '')}.")
    doc.add_heading("Variants", level=2)
    cols = ("variant", "property", "factor", "target_modifier", "as_built_modifier", "basis")
    t = doc.add_table(rows=1, cols=len(cols))
    t.style = "Light Grid Accent 1"
    for cell, head in zip(t.rows[0].cells, cols):
        cell.text = head
    for r in variant_rows(result["variants"]):
        for cell, c in zip(t.add_row().cells, cols):
            v = r.get(c)
            cell.text = f"{v:.4g}" if isinstance(v, float) else str(v if v is not None else "")
    doc.add_heading("Change against BASE", level=2)
    doc.add_picture(str(png), width=Inches(6.5))
    keys = [k for k in ("variant", "T1_s", "T1_change_pct", "X_max_drift_change_pct", "Y_max_drift_change_pct",
                        "X_roof_change_pct", "Y_roof_change_pct") if any(k in r for r in result["comparison"])]
    t = doc.add_table(rows=1, cols=len(keys))
    t.style = "Light Grid Accent 1"
    for cell, head in zip(t.rows[0].cells, keys):
        cell.text = head
    for r in result["comparison"]:
        for cell, k in zip(t.add_row().cells, keys):
            v = _finite(r.get(k))
            cell.text = f"{v:.4g}" if isinstance(v, float) else str(v if v is not None else "")
    doc.add_heading("Base-shear share by element family (%)", level=2)
    share_keys = [k for k in dict.fromkeys(k for r in result["comparison"] for k in r) if "_share_pct:" in k]
    for r in result["comparison"]:
        parts = [f"{k.replace('_share_pct:', ' ')} {r[k]:.1f}" for k in share_keys if k in r]
        doc.add_paragraph(f"{r['variant']}: " + "; ".join(parts), style="List Bullet")
    if result["unsupported"]:
        doc.add_heading("Elements that could not take a change", level=2)
        doc.add_paragraph(f"{len(result['unsupported'])} element properties; see Unsupported_Elements.csv.")
    doc.add_heading("Method and sources", level=2)
    doc.add_paragraph("See docs/source/components/validation/stiffness_sensitivity.py.md for the method, the "
                      "OpenSees source lines, the code clauses and the limits.")
    doc.save(folder / "Stiffness_Sensitivity.docx")
    return folder / "Stiffness_Sensitivity.docx"
