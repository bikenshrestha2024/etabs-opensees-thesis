"""Publish the FVD layout study: ranking, device demand, override files and the study file.

[REF docs/source/components/sections/fvd_layout_report.py.md]
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from components.validation.stiffness_conditioning_report import _jsonable
from components.validation.stiffness_sensitivity_report import _project

READ_FIRST = (
    "Research screen, not engineering acceptance. Every layout uses one common device set, read from the "
    "device-set folder. SAME_DEVICE: every damper equals the device set's damper of its direction, so the "
    "device count, and the damping, follow the layout. EQUAL_TOTAL: per direction the total horizontal "
    "coefficient sum(Cd cos^(1+alpha)) equals the device set's, with K / Cd kept. Added damping uses one "
    "elastic mode per direction with the damper braces softened, a common roof amplitude and the finite-K "
    "Maxwell cycle; the pure-dashpot value is an upper bound. The override files are inactive and unreviewed: "
    "a named reviewer must check device capacity, stroke and connections before any NLTHA. The 44 shear-wall "
    "mesh points stay shell nodes; 32 physical supports.")
RANK_COLUMNS = ("rank", "direction", "basis", "layout", "roles", "storeys", "devices", "total_horizontal_coefficient",
                "mode", "period", "bare_period", "effective_mass_ratio", "xi_maxwell", "xi_dashpot", "peak_force_kN",
                "peak_force_object", "max_amplitude_m", "export", "status", "flags", "not_softened")
DEVICE_COLUMNS = ("export", "layout", "basis", "direction", "object", "role", "axis", "amplitude_m", "beta",
                  "maxwell_kNm", "dashpot_kNm", "peak_force_kN", "peak_stroke_m", "flag")
LAYOUT_COLUMNS = ("export", "layout", "roles", "direction", "storeys", "counts", "skipped_reason")


def _figure(ranked, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    groups = sorted({(r["direction"], r["basis"]) for r in ranked})
    fig, axes = plt.subplots(1, max(1, len(groups)), figsize=(4.5 * max(1, len(groups)), 5), dpi=150, squeeze=False)
    for ax, (direction, basis) in zip(axes[0], groups):
        rows = sorted((r for r in ranked if r["direction"] == direction and r["basis"] == basis),
                      key=lambda r: r["xi_maxwell"])[-15:]
        labels = [f"{r['layout']}" for r in rows]
        ax.barh(labels, [100 * r["xi_maxwell"] for r in rows], color="tab:blue", label="finite-K Maxwell")
        ax.scatter([100 * r["xi_dashpot"] for r in rows], labels, color="black", s=8, zorder=3,
                   label="pure dashpot (upper bound)")
        ax.set_xlabel("Added damping ratio (%)")
        ax.set_title(f"{direction}, {basis}", fontsize=8)
        ax.tick_params(axis="y", labelsize=5)
        ax.legend(fontsize=5)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, folder):
    """Write every output into folder. Returns the written paths. [REF docs/source/components/sections/fvd_layout_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    ranked, devices, layouts = result.get("ranked", []), result.get("devices", []), result["layouts"]
    written = [atomic_json(folder / "FVD_Layout_Study.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"), read_first=READ_FIRST,
                                result=_jsonable({k: v for k, v in result.items() if k != "overrides"}))),
               write_table(folder / "Layouts.csv", _project(layouts, LAYOUT_COLUMNS), columns=LAYOUT_COLUMNS)]
    if ranked:
        written += [write_table(folder / "Layout_Ranking.csv", _project(ranked, RANK_COLUMNS), columns=RANK_COLUMNS),
                    write_table(folder / "Device_Demand.csv", _project(devices, DEVICE_COLUMNS), columns=DEVICE_COLUMNS)]
        png = folder / "FVD_Layout_Ranking.png"
        _figure(ranked, png)
        written.append(png)
    else:
        png = None
    over = folder / "overrides"
    for override in result.get("overrides", []):
        written.append(atomic_json(over / f"{override['lot']}.json", override))
    if result.get("study"):
        written.append(atomic_json(folder / "FVD_LAYOUT_STUDY.json", result["study"]))
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[43] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        written.append(_workbook(result, folder))
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[43] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, png, folder))
    return [Path(p) for p in written]


def _workbook(result, folder):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Device set"
    ws.append(["direction", "K kN/m", "Cd kN/(m/s)^alpha", "alpha", "devices", "total horizontal coefficient"])
    for axis, v in sorted(result["device_set"]["axes"].items()):
        ws.append([axis, v["K"], v["Cd"], v["alpha"], v["n"], v["horizontal_total"]])
    ws.append([])
    ws.append(["Device-set folder", result["device_set"]["folder"]])
    ws.append(["Citation", result["device_set"]["citation"]])
    for title, rows, cols in (("Ranking", result.get("ranked", []), RANK_COLUMNS),
                              ("Device demand", result.get("devices", []), DEVICE_COLUMNS),
                              ("Layouts", result["layouts"], LAYOUT_COLUMNS)):
        sheet = wb.create_sheet(title)
        sheet.append(list(cols))
        for r in _project(rows, cols):
            sheet.append([r[c] if not isinstance(r[c], (list, dict)) else json.dumps(r[c]) for c in cols])
    wb.create_sheet("Read first").append([READ_FIRST])
    style_workbook(wb).save(folder / "FVD_Layout_Study.xlsx")
    return folder / "FVD_Layout_Study.xlsx"


def _word(result, png, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("FVD layout study", level=1)
    doc.add_paragraph(READ_FIRST)
    doc.add_heading("Device set", level=2)
    for axis, v in sorted(result["device_set"]["axes"].items()):
        doc.add_paragraph(f"{axis}: K {v['K']:.6g} kN/m, Cd {v['Cd']:.6g} kN/(m/s)^{v['alpha']:g}, alpha {v['alpha']:g}, "
                          f"{v['n']} devices. Source: {result['device_set']['citation']}")
    if png is not None:
        doc.add_picture(str(png), width=Inches(6.5))
    cols = ("rank", "direction", "basis", "layout", "devices", "xi_maxwell", "xi_dashpot", "peak_force_kN", "status")
    top = [r for r in result.get("ranked", []) if r["rank"] <= 5]
    if top:
        doc.add_heading("Top five layouts per direction and basis", level=2)
        t = doc.add_table(rows=1, cols=len(cols))
        t.style = "Light Grid Accent 1"
        for cell, head in zip(t.rows[0].cells, cols):
            cell.text = head
        for r in top:
            for cell, c in zip(t.add_row().cells, cols):
                v = r.get(c)
                cell.text = f"{v:.4g}" if isinstance(v, float) else str(v if v is not None else "")
    doc.add_heading("Override files for NLTHA", level=2)
    doc.add_paragraph(f"{len(result.get('overrides', []))} inactive override files in overrides/, listed in "
                      "FVD_LAYOUT_STUDY.json for the fvd_study ledger. See docs/programs/FVD_LAYOUT_STUDY.md.")
    doc.save(folder / "FVD_Layout_Study.docx")
    return folder / "FVD_Layout_Study.docx"
