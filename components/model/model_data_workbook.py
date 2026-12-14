"""Read-only review workbook for serialized OpenSees model inputs.

[REF docs/source/components/model/model_data_workbook.py.md]
"""
import argparse
import hashlib
import json
import math
import tempfile
from pathlib import Path

from components.nbc105.constants import GRAVITY_M_S2


def export_model_data_workbook(model_json, destination):
    """Write source tables in kN–m–s, preserving the model JSON and its hash.

    [REF docs/source/components/model/model_data_workbook.py.md]
    """
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    model_json, destination = Path(model_json), Path(destination)
    if destination.suffix.lower() != ".xlsx" or destination.resolve() == model_json.resolve():
        raise ValueError("Choose a separate .xlsx output file.")
    raw = model_json.read_bytes()
    model = json.loads(raw)
    workbook = Workbook(write_only=True)

    def table(title, headings, rows):
        sheet = workbook.create_sheet(title)
        sheet.freeze_panes = "B2"
        for i, heading in enumerate(headings, 1):
            width = max(len(heading) + 3, 15)
            if heading in ("Source", "JSON path", "Value", "Original height (m)"):
                width = 35
            if heading == "Item":
                width = 55
            sheet.column_dimensions[get_column_letter(i)].width = min(width, 55)
        header = [WriteOnlyCell(sheet, heading) for heading in headings]
        for cell in header:
            cell.fill = PatternFill("solid", fgColor="18354A")
            cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
        sheet.append(header)
        count = 1
        for row in rows:
            values = []
            for value in row:
                if isinstance(value, str) and value.startswith("="):
                    cell = WriteOnlyCell(sheet, value)
                    cell.data_type = "s"
                    values.append(cell)
                else:
                    values.append(value)
            sheet.append(values)
            count += 1
        sheet.auto_filter.ref = f"A1:{get_column_letter(len(headings))}{count}"

    def json_value(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")) if isinstance(value, (dict, list)) else value

    def record_table(title, rows):
        fields = list(dict.fromkeys(key for row in rows for key in row))
        if fields:
            table(title, fields, ([json_value(row.get(key)) for key in fields] for row in rows))

    masses = model.get("nodal_mass", {})
    table("Model index", ("Item", "Value"), (
        ("Source", model_json.name),
        ("SHA256", hashlib.sha256(raw).hexdigest()),
        ("Config SHA256", model.get("config_sha256")),
        ("Model units", "kN, m, s"),
        ("Serialized gravity resultant (kN)", model.get("total_downward_load_kN")),
        ("Serialized seismic weight incl. restrained nodes (kN)",
         math.fsum(masses.values()) * GRAVITY_M_S2 if masses else None),
        ("Gravity and mass basis", "Stored model inputs. Use the run's load-purpose ledger for its applied gravity and effective seismic weight."),
        ("Base elevation (m)", model["base_z_m"]),
        ("Nodes", len(model["nodes"])),
        ("Frame segments", len(model["frames"])),
        ("Shell cells", len(model["shells"])),
        ("Diaphragms", len(model.get("diaphragms", []))),
        ("Serialized restraint entries", len(model.get("supports", {}))),
        ("Serialized restraint policy", model.get("wall_base_restraint_policy")),
        ("Restraint basis", "Use the run's support selection to identify physical foundations and solver fixities."),
        ("Load provenance rows", len(model.get("load_provenance", []))),
        ("Geometry presentation", "Storey heights are rounded to 9 decimals for review. The JSON is the solver source."),
    ))
    groups = sorted(model.get("diaphragms", []), key=lambda row: row["master_xyz"][2])
    story_rows = []
    prior = model["base_z_m"]
    rises = {}
    for g in groups:
        x, y, z = g["master_xyz"]
        height = z - model["base_z_m"]
        level = round(z, 9)
        if level not in rises:
            rises[level] = round(z - prior, 9)
            prior = z
        story_rows.append((g["storey_number"], g.get("diaphragm_name"), g["master_tag"], x, y,
                           level, round(height, 9), rises[level], repr(height)))
    table("Storeys", ("Storey", "Diaphragm", "Master node", "X (m)", "Y (m)", "Z (m)",
                      "Above base (m)", "Rise (m)", "Original height (m)"), story_rows)
    table("Diaphragm joints", ("Storey", "Master node", "Slave node"),
          ((g["storey_number"], g["master_tag"], n) for g in groups for n in g.get("slave_node_tags", ())))
    table("Source diaphragm points", ("Storey", "ETABS diaphragm ID", "OpenSees ID", "ETABS point"),
          ((g["storey_number"], g.get("etabs_diaphragm_id"), g.get("opensees_diaphragm_id"), point)
           for g in groups for point in g.get("etabs_point_names", ())))
    table("Nodes", ("Node", "X (m)", "Y (m)", "Z (m)", "Nodal mass (kN s²/m)"),
          ((int(tag), *xyz, masses.get(tag)) for tag, xyz in model["nodes"].items()))
    table("Restraints", ("Node", "Ux", "Uy", "Uz", "Rx", "Ry", "Rz"),
          ((int(tag), *flags) for tag, flags in model.get("supports", {}).items()))
    for title, key, first_tag in (("Frames", "frames", 100001),
                                  ("Shell cells", "shells", 100001 + len(model["frames"]))):
        record_table(title, [
            {"solver_tag": first_tag + i, **{k: v for k, v in row.items() if k != "properties"},
             **{f"property_{k}": v for k, v in row.get("properties", {}).items()}}
            for i, row in enumerate(model[key])
        ])
    applied = model.get("gravity_by_pattern_kN", {})
    unfactored = model.get("unfactored_patterns", {})
    table("Load totals", ("Pattern", "Serialized gravity downward (kN)", "Unfactored downward (kN)"), (
        (pattern, applied.get(pattern),
         math.fsum(-vector[2] for vector in unfactored[pattern].values()) if pattern in unfactored else None)
        for pattern in dict.fromkeys((*applied, *unfactored))
    ))
    for title, key in (("Applied gravity", "gravity"), ("Unfactored loads", "unfactored_patterns")):
        table(title, ("Pattern", "Node", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kN m)", "My (kN m)", "Mz (kN m)"),
              ((pattern, int(tag), *vector) for pattern, nodes in model.get(key, {}).items()
               for tag, vector in nodes.items()))
    record_table("Load provenance", model.get("load_provenance", []))

    def audit_rows(path, value):
        if isinstance(value, dict) and value:
            for key, child in value.items():
                yield from audit_rows(f"{path}/{key.replace('~', '~0').replace('/', '~1')}", child)
        elif isinstance(value, list) and value:
            for i, child in enumerate(value):
                yield from audit_rows(f"{path}/{i}", child)
        else:
            yield path, json_value(value)

    owned = {"nodes", "frames", "shells", "gravity", "unfactored_patterns", "nodal_mass", "supports",
             "diaphragms", "load_provenance", "gravity_by_pattern_kN"}
    table("Audits and settings", ("JSON path", "Value"),
          (row for key, val in model.items() if key not in owned for row in audit_rows(f"/{key}", val)))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / destination.name
        workbook.save(staged)
        staged.replace(destination)
    return destination


def main(argv=None):
    """Export a saved model JSON from the command line.

    [REF docs/source/components/model/model_data_workbook.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_json", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    print(export_model_data_workbook(args.model_json, args.destination))


if __name__ == "__main__":
    main()
