"""Non-destructive Excel snapshot of the *same* four material-library GUI tables.

When: explicitly requested from 02 Model / Materials + Sections.
What: source-bound snapshot, not approved nonlinear model parameters.
Where: selected model export/02_MODEL/MATERIAL_SECTION_LIBRARY/.
Why: the original GUI is read-only; the workbook makes parameter provenance
and unresolved calibration evident in independently filterable Excel sheets.
Units: preserve native mm/MPa metadata and source kN-m properties without
implicit conversions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import math
import os
import re
import tempfile

from components.shared.file_hashing import sha256_file
from components.inputs.export_mirror import require_unlinked_export_path

SHEETS = (
    ("Section formulations", "section_formulations"),
    ("Parameter values and citations", "parameter_values"),
    ("Current source parameters", "source_parameters"),
    ("Validation and limits", "validation_limits"),
)

def library_tables(folder, *, payload=None):
    """Single source of truth used by both GUI and Excel; never infer approval.
    [REF docs/source/components/sections/library_excel.py.md]
    """
    from OpenSees_Mapping_Audit_V125 import (
        library, parameter_sources, source_parameter_inventory, validation_inventory
    )
    return [
        ("Section formulations", library()),
        ("Parameter values and citations", parameter_sources()),
        ("Current source parameters", source_parameter_inventory(folder, payload=payload)),
        ("Validation and limits", validation_inventory()),
    ]


def _safe_excel_value(value, *, label=''):
    """Reject unrepresentable numbers and neutralize imported formula strings."""
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f'Nonfinite material library value at {label or "cell"}: {value}')
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, (dict, list, tuple)):
        try:
            value = json.dumps(value, ensure_ascii=False, default=str, allow_nan=False)
        except ValueError as exc:
            raise ValueError(f'Invalid or nonfinite material library value at {label or "cell"}: {exc}') from exc
    value = str(value)
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _fingerprint(path):
    path = Path(path)
    if not path.is_file():
        return "NOT_PRESENT"
    return sha256_file(path)


def export_material_section_library(folder, path=None, *, tables=None):
    """Write an immutable-by-name material+section workbook and return the real path.

    The workbook stores read-only source records, not an OpenSees input file.
    It will never silently overwrite a previous snapshot or alter the .EDB.
    Explicit `tables` permits deterministic tests, with no native ETABS access.
    [REF docs/source/components/sections/library_excel.py.md]
    """
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError("openpyxl is required. Install with conda-forge: conda install -c conda-forge openpyxl") from exc

    folder = require_unlinked_export_path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"Selected model export folder does not exist: {folder}")
    model_path = require_unlinked_export_path(folder / "OpenSees_Complete_Model_Data_V118.json")
    config_path = require_unlinked_export_path(folder / "OpenSees_Complete_Model_Config_V118.json")
    assembly_config_sha = "NOT_RECORDED"
    if tables is None:
        if model_path.is_file():
            raw = model_path.read_bytes()
            model_sha = hashlib.sha256(raw).hexdigest()
            payload = json.loads(raw.decode("utf-8-sig"))
            del raw
            if not isinstance(payload, dict):
                raise ValueError("Model source must be a JSON object")
            recorded_config = payload.get("config_sha256")
            if isinstance(recorded_config, str) and re.fullmatch(r"[a-fA-F0-9]{64}", recorded_config):
                assembly_config_sha = recorded_config.lower()
            binding = "MODEL_DATA_ROWS_AND_DIGEST_SAME_BYTES"
        else:
            payload = {}
            model_sha = "NOT_PRESENT"
            binding = "MODEL_DATA_NOT_PRESENT"
        tables = library_tables(folder, payload=payload)
        del payload
    else:
        model_sha = _fingerprint(model_path)
        binding = "CALLER_SUPPLIED_TABLES_NOT_SOURCE_BOUND"
    if path is None:
        outdir = folder / "02_MODEL" / "MATERIAL_SECTION_LIBRARY"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = outdir / f"OpenSees_Material_Section_Library_{timestamp}.xlsx"
    path = require_unlinked_export_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(path)
    if path.exists():
        raise FileExistsError(f"Existing review workbook will not be overwritten: {path}")

    wb = Workbook()
    metadata = wb.active
    metadata.title = "00_README_PROVENANCE"
    current_config_sha = _fingerprint(config_path)
    config_binding = "NOT_VERIFIED"
    if assembly_config_sha != "NOT_RECORDED" and current_config_sha != "NOT_PRESENT":
        config_binding = "MATCH" if assembly_config_sha == current_config_sha else "MISMATCH"
    metadata_rows = [
        ("Report", "OpenSees material and section library — 02 Model"),
        ("Scope", "Source inventory and illustrative/current parameter records; not a design/certification document"),
        ("Generated UTC", datetime.now(timezone.utc).isoformat()),
        ("Selected model export", str(folder.resolve())),
        ("Model data SHA256", model_sha),
        ("Model config SHA256", current_config_sha),
        ("Source EDB", "Original model is not opened or modified by this exporter"),
        ("Analysis basis", "NBC 105:2025 governs seismic; IS 16700:2023 project-required initial P-Delta and conventional slab bending only"),
        ("Current source parameters", "Elastic ETABS source values, NOT cyclic/reinforcement calibration"),
        ("Parameter values and citations", "Editable examples/reference values; unverified for project until evidence accepted"),
        ("FVD / BRB", "Requires specific device/test source; example inputs do not authorize use"),
        ("Data handling", "Exports only to the selected local model folder; review before sharing"),
        ("Workflow", "Do not re-import this spreadsheet as solver settings without validated import and source-hash check"),
        ("Source parameter binding", binding),
        ("Assembly config SHA256", assembly_config_sha),
        ("Model config binding", config_binding),
    ]
    for row in metadata_rows:
        metadata.append([_safe_excel_value(v) for v in row])
    metadata.column_dimensions["A"].width = 29
    metadata.column_dimensions["B"].width = 108
    metadata.freeze_panes = "B2"

    used = {metadata.title.casefold()}
    for title, rows in tables:
        # Excel limits worksheet names to 31 characters and prohibits []:*?/\\.
        name = re.sub(r'[\\/*?:\[\]]', "_", title)[:31]
        original = name or "Sheet"
        name = original
        suffix = 2
        while name.casefold() in used:
            ending = f"_{suffix}"
            name = original[:31-len(ending)] + ending
            suffix += 1
        used.add(name.casefold())
        sheet = wb.create_sheet(name)
        if not rows:
            sheet.append(["status", "NO_ROWS"])
            continue
        keys = list(dict.fromkeys(key for row in rows for key in row.keys()))
        sheet.append([_safe_excel_value(k) for k in keys])
        for row_number, row in enumerate(rows, 2):
            sheet.append([_safe_excel_value(row.get(key), label=f'{name}, row {row_number}, {key}')
                          for key in keys])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for col, key in enumerate(keys, 1):
            values = [str(r.get(key, "")) for r in rows[:100]]
            maxlen = max([len(str(key)), *(len(v) for v in values)], default=12)
            sheet.column_dimensions[get_column_letter(col)].width = min(64, max(15, maxlen + 2))
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=False)
                if isinstance(cell.value, str) and cell.value.startswith(("http://", "https://")):
                    cell.hyperlink = cell.value
                    cell.style = "Hyperlink"

    for sheet in wb:
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17345A")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.row_dimensions[1].height = 28
    # Publish the closed XLSX without replacing a competing destination.
    # [REF docs/source/components/sections/library_excel.py.md]
    require_unlinked_export_path(path)
    fd, name = tempfile.mkstemp(prefix=".library_", suffix=".partial", dir=path.parent)
    staged = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            wb.save(stream)
        require_unlinked_export_path(path)
        if os.name == 'nt':
            os.rename(staged, path)
        else:
            os.link(staged, path)
    except BaseException as exc:
        try:
            staged.unlink(missing_ok=True)
        except OSError as cleanup_error:
            exc.add_note(f'Could not remove incomplete workbook stage: {cleanup_error}')
        raise
    else:
        staged.unlink(missing_ok=True)
    return str(path)
