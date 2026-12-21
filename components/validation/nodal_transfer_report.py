"""Publish a node-to-node and element-to-element transfer check as JSON, CSV, Excel, Word and PNG.

Also saves and loads a domain snapshot (.json) so any domain, including the
tools/kobe_recovery M6 cuts, can hand its state to launcher 39.

[REF docs/source/components/validation/nodal_transfer_report.py.md]
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from components.validation.nodal_transfer import DOF_NAMES
from components.validation.stiffness_conditioning_report import _jsonable

READ_FIRST = (
    "Diagnostic only, not engineering acceptance. Per node, residual = sum of element end forces "
    "(eleForce) minus applied nodal load (nodeUnbalance); OpenSees forms nodeReaction the same way, "
    "so the two are cross-checked. Free DOFs should carry no residual. Constrained DOFs carry "
    "constraint actions, which are moved to the retained node by rigid-body virtual work and must "
    "close there. Family transfer lists the force each element family delivers at every node that "
    "two or more families share. Static state only. Tolerances are screening values (the numerical "
    "limits already used by m6_joint_equilibrium), not code or literature limits. The 44 shear-wall "
    "mesh points are shell nodes, not supports.")

_DOF = list(DOF_NAMES)
TABLES = {
    "Free_DOF_Imbalance.csv": ("free_dof_imbalance", ["node", "dof", "residual", "gross", "incomplete"]),
    "Snapshot_Consistency.csv": ("consistency", ["node", "dof", "residual", "reaction", "difference"]),
    "Unresolved_Elements.csv": ("unresolved_elements", ["element", "type", "nodes", "force_components", "expected",
                                                         "problem"]),
    "Constraint_Transfer.csv": ("retained", ["retained", "constrained_nodes", "kinds", "unresolved_links",
                                             "max_free_residual", "max_free_dof", "closes",
                                             *(f"sum_{d}" for d in _DOF)]),
    "Family_Pairs.csv": ("family_pairs", ["families", "nodes", "max_force", "max_moment", "max_node"]),
    "Family_Interfaces.csv": ("interfaces", ["node", "families", "family", "force_resultant",
                                             "moment_resultant", *_DOF]),
    "Support_Share.csv": ("support_share", ["family", *_DOF]),
}


def save_snapshot(path, snapshot):
    """Write a snapshot from nodal_transfer.snapshot_from_domain as JSON. [REF docs/source/components/validation/nodal_transfer_report.py.md]"""
    from components.inputs.output_contract import atomic_json
    return Path(atomic_json(Path(path), snapshot))


def load_snapshot(path, groups=None):
    """Read a snapshot JSON and, optionally, a {element tag: family name} JSON. [REF docs/source/components/validation/nodal_transfer_report.py.md]"""
    snap = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if groups:
        snap.setdefault("families", {}).update(json.loads(Path(groups).read_text(encoding="utf-8-sig")))
    return snap


def _summary_rows(result, source):
    c = result["counts"]
    rows = [("Source", source.get("label", "")), ("Analysed state", source.get("state", "")),
            ("Status", result["status"])]
    rows += [(k.replace("_", " ").capitalize(), v) for k, v in c.items()]
    rows += [(f"Support reaction total {k}", v) for k, v in result["support_reaction_total"].items()]
    rows += [("Force tolerance (kN)", result["tolerances"]["force_kN"]),
             ("Moment tolerance (kN m)", result["tolerances"]["moment_kNm"]),
             ("Relative tolerance", result["tolerances"]["relative"]),
             ("Snapshot route", source.get("route", "")), ("Note", result["note"])]
    return rows


def _figure(result, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = result["support_share"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), dpi=150)
    names = [r["family"] for r in rows]
    for ax, (dof, title) in zip(axes, (("UZ", "Vertical support reaction by family"),
                                       ("UX", "Horizontal (X) support reaction by family"))):
        values = [r[dof] for r in rows]
        ax.barh(names, values, color="#3b6ea5")
        ax.set_xlabel(f"{dof} (kN)")
        ax.set_title(title, fontsize=9)
        ax.tick_params(axis="y", labelsize=7)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, source, folder, snapshot=None):
    """Write every output into folder. Returns the list of written paths. [REF docs/source/components/validation/nodal_transfer_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = [atomic_json(folder / "Nodal_Transfer.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                                read_first=READ_FIRST, source=source, result=_jsonable(result)))]
    if snapshot is not None:
        written.append(save_snapshot(folder / "Nodal_Transfer_Snapshot.json", snapshot))
    for name, (key, cols) in TABLES.items():
        written.append(write_table(folder / name, result[key], columns=cols))
    png = folder / "Nodal_Transfer.png"
    _figure(result, png)
    written.append(png)
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[39] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        written.append(_workbook(result, source, folder))
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[39] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, source, png, folder))
    return [Path(p) for p in written]


def _workbook(result, source, folder):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    for row in _summary_rows(result, source):
        ws.append(list(row))
    for name, (key, cols) in TABLES.items():
        sheet = wb.create_sheet(name[:-4].replace("_", " ")[:31])
        sheet.append(cols)
        for r in result[key]:
            sheet.append([r.get(c) for c in cols])
    wb.create_sheet("Read first").append([READ_FIRST])
    style_workbook(wb).save(folder / "Nodal_Transfer.xlsx")
    return folder / "Nodal_Transfer.xlsx"


def _table(doc, rows, cols, fmt=".4g"):
    t = doc.add_table(rows=1, cols=len(cols))
    t.style = "Light Grid Accent 1"
    for cell, head in zip(t.rows[0].cells, cols):
        cell.text = head
    for r in rows:
        for cell, c in zip(t.add_row().cells, cols):
            v = r.get(c)
            cell.text = format(v, fmt) if isinstance(v, float) else str(v)


def _word(result, source, png, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("Node-to-node and element-to-element transfer", level=1)
    doc.add_paragraph(READ_FIRST)
    t = doc.add_table(rows=0, cols=2)
    t.style = "Light Grid Accent 1"
    for key, value in _summary_rows(result, source):
        cells = t.add_row().cells
        cells[0].text, cells[1].text = str(key), (f"{value:.6g}" if isinstance(value, float) else str(value))
    doc.add_heading("Support reaction by element family", level=2)
    doc.add_picture(str(png), width=Inches(6.5))
    _table(doc, result["support_share"], ["family", *_DOF])
    doc.add_heading("Constraint transfer to retained nodes (diaphragm masters)", level=2)
    _table(doc, result["retained"], ["retained", "constrained_nodes", "kinds", "max_free_residual",
                                     "max_free_dof", "closes"])
    doc.add_heading("Element families meeting at shared nodes", level=2)
    _table(doc, result["family_pairs"], ["families", "nodes", "max_force", "max_moment", "max_node"])
    for title, key, cols in (("Free DOF imbalance (largest first)", "free_dof_imbalance",
                              ["node", "dof", "residual", "gross", "incomplete"]),
                             ("Snapshot consistency flags", "consistency",
                              ["node", "dof", "residual", "reaction", "difference"]),
                             ("Elements whose force vector could not be split", "unresolved_elements",
                              ["element", "type", "nodes", "force_components", "expected", "problem"])):
        if result[key]:
            doc.add_heading(title, level=2)
            _table(doc, result[key], cols)
    doc.add_heading("Method and sources", level=2)
    doc.add_paragraph("See docs/source/components/validation/nodal_transfer.py.md for the method, the "
                      "OpenSees source lines it relies on, and its limits.")
    doc.save(folder / "Nodal_Transfer.docx")
    return folder / "Nodal_Transfer.docx"
