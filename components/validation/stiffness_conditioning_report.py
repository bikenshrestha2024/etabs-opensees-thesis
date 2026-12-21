"""Publish a stiffness conditioning review as JSON, CSV, Excel, Word and PNG.

Also saves and loads a matrix file (.npz) so any domain, including the
tools/kobe_recovery M6 cuts, can hand its tangent to launcher 38.

[REF docs/source/components/validation/stiffness_conditioning.py.md]
"""
from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path

READ_FIRST = (
    "Diagnostic only, not engineering acceptance. kappa is the condition number of the static "
    "tangent K at the analysed state; log10(kappa) estimates decimal digits a solve may lose out "
    "of about 16. Scaled kappa uses D K D with D_ii = |K_ii|^-1/2 and removes pure unit contrast "
    "between translations and rotations. Diagonal contrast is compared within one DOF type only. "
    "The 44 shear-wall mesh points are shell nodes, not supports. No threshold here is a code "
    "or literature acceptance limit.")


def save_matrix(path, k, owners, *, label=""):
    """Write K (dense or scipy sparse) and its (node, dof) owners to an .npz file. [REF docs/source/components/validation/stiffness_conditioning_report.py.md]"""
    import numpy as np
    coo = k.tocoo() if hasattr(k, "tocoo") else None
    if coo is None:
        rows, cols = np.nonzero(k)
        values = np.asarray(k)[rows, cols]
    else:
        rows, cols, values = coo.row, coo.col, coo.data
    np.savez_compressed(path, rows=rows, cols=cols, values=values, n=k.shape[0],
                        owner_node=np.array([o[0] for o in owners]),
                        owner_dof=np.array([o[1] for o in owners]), label=np.array(label))
    return Path(path)


def load_matrix(path):
    """Read an .npz written by save_matrix. Returns (K, owners, label). [REF docs/source/components/validation/stiffness_conditioning_report.py.md]"""
    import numpy as np
    from components.validation.stiffness_conditioning import from_coo
    with np.load(path, allow_pickle=False) as z:
        k = from_coo(z["rows"], z["cols"], z["values"], int(z["n"]))
        owners = [(int(a), str(b)) for a, b in zip(z["owner_node"], z["owner_dof"])]
        return k, owners, str(z["label"])


def _jsonable(value):
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def _summary_rows(result, source):
    c = result.get("condition") or {}
    rows = [("Source", source.get("label", "")), ("Analysed state", source.get("state", "")),
            ("Equations", result["equations"]), ("Status", result["status"]),
            ("Asymmetry ||K-K^T||/||K||", result["asymmetry"]),
            ("Nonpositive or nonfinite diagonals", result["diagonal"]["nonpositive_or_nonfinite_count"])]
    if c:
        rows += [("Method", c["method"]), ("Norm", c["norm"]), ("kappa raw", c["raw"]),
                 ("kappa scaled", c["scaled"]), ("Digits at risk (raw)", c["digits_at_risk_raw"]),
                 ("Digits at risk (scaled)", c["digits_at_risk_scaled"])]
    rows += [("Tangent route", source.get("route", "")), ("Note", result["note"])]
    return [(k, str(v) if isinstance(v, float) and not math.isfinite(v) else v) for k, v in rows]


def _direction_rows(result):
    c = result.get("condition") or {}
    return [dict(direction=name, rank=i, node=d["node"], dof=d["dof"], share=d["share"])
            for name in ("weakest_direction", "strongest_direction")
            for i, d in enumerate(c.get(name, []), 1)]


def _figure(result, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = result["diagonal"]["contrast_by_dof"]
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=150)
    if rows:
        names = [r["dof"] for r in rows]
        ax.bar(names, [math.log10(r["ratio"]) for r in rows], color="#3b6ea5")
        for i, r in enumerate(rows):
            ax.text(i, math.log10(r["ratio"]), f"n{r['min_node']}", ha="center", va="bottom", fontsize=7)
    ax.set_ylabel("log10(max |K_ii| / min |K_ii|)")
    ax.set_title("Diagonal stiffness contrast per DOF type (label: softest node)", fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def publish(result, source, folder):
    """Write every output into folder. Returns the list of written paths. [REF docs/source/components/validation/stiffness_conditioning_report.py.md]"""
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    payload = dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"), read_first=READ_FIRST,
                   source=source, result=_jsonable(result))
    written.append(atomic_json(folder / "Stiffness_Conditioning.json", payload))
    contrast = result["diagonal"]["contrast_by_dof"]
    bad = result["diagonal"]["nonpositive_or_nonfinite"]
    directions = _direction_rows(result)
    tables = {"Diagonal_Contrast.csv": (contrast, ("dof", "equations", "min_diagonal", "min_node",
                                                   "max_diagonal", "max_node", "ratio")),
              "Nonpositive_Diagonals.csv": (bad, ("equation", "node", "dof", "diagonal", "problem")),
              "Extreme_Directions.csv": (directions, ("direction", "rank", "node", "dof", "share"))}
    for name, (rows, cols) in tables.items():
        written.append(write_table(folder / name, rows, columns=cols))

    png = folder / "Diagonal_Contrast.png"
    _figure(result, png)
    written.append(png)
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[38] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        written.append(_workbook(result, source, tables, folder))
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[38] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, source, directions, bad, png, folder))
    return [Path(p) for p in written]


def _workbook(result, source, tables, folder):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    for row in _summary_rows(result, source):
        ws.append(list(row))
    for title, (rows, cols) in zip(("Diagonal contrast", "Nonpositive diagonals", "Extreme directions"),
                                   tables.values()):
        sheet = wb.create_sheet(title)
        sheet.append(list(cols))
        for r in rows:
            sheet.append([r.get(c) for c in cols])
    wb.create_sheet("Read first").append([READ_FIRST])
    style_workbook(wb).save(folder / "Stiffness_Conditioning.xlsx")
    return folder / "Stiffness_Conditioning.xlsx"


def _word(result, source, directions, bad, png, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("Stiffness matrix conditioning", level=1)
    doc.add_paragraph(READ_FIRST)
    table = doc.add_table(rows=0, cols=2)
    table.style = "Light Grid Accent 1"
    for key, value in _summary_rows(result, source):
        cells = table.add_row().cells
        cells[0].text, cells[1].text = str(key), (f"{value:.4g}" if isinstance(value, float) else str(value))
    doc.add_heading("Diagonal stiffness contrast", level=2)
    doc.add_picture(str(png), width=Inches(6))
    if directions:
        doc.add_heading("Nodes controlling the weakest and strongest directions", level=2)
        t = doc.add_table(rows=1, cols=5)
        t.style = "Light Grid Accent 1"
        for cell, head in zip(t.rows[0].cells, ("Direction", "Rank", "Node", "DOF", "Share")):
            cell.text = head
        for d in directions:
            cells = t.add_row().cells
            for cell, v in zip(cells, (d["direction"], d["rank"], d["node"], d["dof"], f"{d['share']:.3f}")):
                cell.text = str(v)
    if bad:
        doc.add_heading("Nonpositive or nonfinite diagonals (first 25)", level=2)
        for d in bad:
            doc.add_paragraph(f"Node {d['node']} {d['dof']}: {d['problem']} ({d['diagonal']})", style="List Bullet")
    doc.add_heading("Method and sources", level=2)
    doc.add_paragraph("See docs/source/components/validation/stiffness_conditioning.py.md for the method, "
                      "sources (with register IDs and reading status) and limits.")
    doc.save(folder / "Stiffness_Conditioning.docx")
    return folder / "Stiffness_Conditioning.docx"
