"""[REF docs/source/components/inputs/model_aligned_reference.py.md]
Opt-in 12m source-model-specific workbook provenance. Never infer equivalence
from workbook names, stale cached cell values, or matching base shear alone.
"""
from __future__ import annotations
import json
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path

MANIFEST="MODEL_ALIGNED_12M_WORKBOOK.json"
_GEOMETRY_SIDECARS = (
    "OpenSees_Element_Connectivity.json",
    "OpenSees_Section_Assignment_Audit.json",
    "OpenSees_Complete_Model_Config_V118.json",
)


def _sidecar_hashes(root):
    # Optional absent files retain null rather than an invented digest.
    return {
        name: _sha(path) if path.is_file() else None
        for name in _GEOMETRY_SIDECARS
        for path in (require_unlinked_export_path(root / name),)
    }


def _sha(path):
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)


def verified_reference(export_dir, *, state=None):
    """[REF docs/source/components/inputs/model_aligned_reference.py.md]
    Revalidate exact local bytes, EDB identity and source shell verification.
    """
    from components.inputs.project_workbooks import _source_edb_path,_same_edb_file_content,_scaling_summary
    from openpyxl import load_workbook
    root=require_unlinked_export_path(export_dir).resolve()
    manifest=require_unlinked_export_path(root/"00_SOURCE_MANIFEST"/MANIFEST)
    if not manifest.is_file():
        return None
    record=json.loads(manifest.read_text(encoding="utf-8-sig"))
    if record.get("status")!="CURRENT_12M_WORKBOOK_SOURCE_IDENTIFIED_NOT_CODE_ACCEPTED":
        raise ValueError("Unverified or obsolete current 12m workbook manifest")
    workbook=require_unlinked_export_path(record["workbook_path"]).resolve()
    edb_name=_source_edb_path(root)
    if not edb_name or not Path(edb_name).is_file():
        raise ValueError("Current ETABS source EDB not present for reference identity")
    edb=require_unlinked_export_path(edb_name).resolve()
    if _sha(edb)!=record.get("source_edb_sha256"):
        raise ValueError("EDB changed since model-aligned workbook registration")
    if not workbook.is_file() or _sha(workbook)!=record.get("workbook_sha256"):
        raise ValueError("Model-aligned workbook bytes changed; re-register")
    if state is not None and str(state).upper()!=record.get("limit_state"):
        raise ValueError("Model-aligned workbook ULS/SLS state mismatch")
    model_data=require_unlinked_export_path(root/"OpenSees_Complete_Model_Data_V118.json")
    if (not model_data.is_file() or
            _sha(model_data)!=record.get("assembled_model_sha256")):
        raise ValueError("Rebuilt OpenSees shell/model bytes changed since 12m verification")
    # Older registrations retain their original evidence scope; new ones
    # bind the geometry sidecars as well as the assembled model.
    if "source_sidecar_sha256" in record and _sidecar_hashes(root) != record["source_sidecar_sha256"]:
        raise ValueError("Source geometry/configuration changed since workbook registration")
    wb=load_workbook(workbook,read_only=True,data_only=True)
    try:
        sheets=set(wb.sheetnames)
        if not ({"SCALING SUMMARY","NBC Calculator"} & sheets):
            raise ValueError("Selected workbook has no known NBC calculator or scaling sheet")
        if "SCALING SUMMARY" in sheets:
            source,_=_scaling_summary(wb["SCALING SUMMARY"])
            if not source or not _same_edb_file_content(edb,source):
                # Matching paths are also acceptable when the original EDB
                # is readable; content SHA is still the decisive identity.
                raise ValueError("SCALING SUMMARY B4 EDB is not byte-identical "
                                 "to the selected source model")
        if sorted(sheets)!=record.get("sheets"):
            raise ValueError("Workbook worksheet inventory changed since registration")
    finally:
        wb.close()
    from components.inputs.project_workbooks import source_limit_state
    measured_state,_=source_limit_state(root)
    if measured_state!=record["limit_state"]:
        raise ValueError("Native source state changed since workbook registration")
    # import_project_inputs calls source_workbooks; avoid circular registration
    # validation by separately checking saved geometry evidence in registration.
    geom=record.get("wall_geometry_verification") or {}
    if geom.get("classification")!="EXPORTED_GEOMETRY_VERIFIED_NOT_NATIVE_ETABS_CERTIFIED":
        raise ValueError("No source-verified 12m wall geometry in workbook manifest")
    return dict(record,workbook_path=str(workbook))


def register_reference(export_dir, workbook, *, limit_state):
    """[REF docs/source/components/inputs/model_aligned_reference.py.md]
    Save an exact read-only local workbook identity, never copy/modify XLSX.
    """
    from components.inputs.project_workbooks import (
        _source_edb_path,_same_edb_file_content,_scaling_summary,
        import_project_inputs,source_limit_state)
    from components.inputs.grouped_wall_aw import verify_thesis_two_12m_wall_geometry
    from components.inputs.output_contract import atomic_json
    from openpyxl import load_workbook
    root=require_unlinked_export_path(export_dir).resolve()
    file=require_unlinked_export_path(workbook).resolve()
    state=str(limit_state).strip().upper()
    if not file.is_file() or file.suffix.lower() not in (".xlsx",".xlsm"):
        raise FileNotFoundError("Select an existing current model-aligned XLSX/XLSM")
    actual,_=source_limit_state(root)
    if actual!=state:
        raise ValueError("Selected workbook limit state must match source EDB")
    source=_source_edb_path(root)
    if not source or not Path(source).is_file():
        raise FileNotFoundError("Original source EDB is required before registering any Excel")
    edb=require_unlinked_export_path(source).resolve()
    model_data=require_unlinked_export_path(root/"OpenSees_Complete_Model_Data_V118.json")
    if not model_data.is_file():
        raise FileNotFoundError("Rebuilt structural model data is required")
    dest=require_unlinked_export_path(root/"00_SOURCE_MANIFEST"/MANIFEST)
    from components.inputs.output_contract import refuse_source_overwrite
    refuse_source_overwrite(dest, (edb, file, model_data))
    fingerprints = {path: _sha(path) for path in (edb, file, model_data)}
    sidecars = _sidecar_hashes(root)
    # Registration must independently establish geometry even if the old
    # workbook manifest is stale. Never use that manifest to verify itself.
    imported=import_project_inputs(Path(__file__).resolve().parents[2],root,state,
                                   geometry_only=True)
    v=imported.get("values") or {}
    if not v.get("wall_aw_profile") or v.get("wall_aw_height_m") is None:
        raise ValueError("Source exported wall shell/node geometry is not available")
    verified=verify_thesis_two_12m_wall_geometry(
        v["wall_aw_profile"],v["wall_aw_height_m"])
    wb=load_workbook(file,read_only=True,data_only=True)
    try:
        sheets=set(wb.sheetnames)
        if not ({"SCALING SUMMARY","NBC Calculator"} & sheets):
            raise ValueError("Workbook must contain NBC Calculator or SCALING SUMMARY")
        workbook_source=None
        if "SCALING SUMMARY" in sheets:
            workbook_source,fields=_scaling_summary(wb["SCALING SUMMARY"])
            if not workbook_source or not _same_edb_file_content(edb,workbook_source):
                raise ValueError("Workbook SCALING SUMMARY B4 source EDB not verified "
                                 "as byte-identical to current ETABS EDB")
            for axis in ("X","Y"):
                cell=fields.get("aw"+axis.lower())
                if cell is None:
                    raise ValueError("SCALING SUMMARY lacks numerical Aw-"+axis+
                                     "; cannot promote this workbook")
                try:
                    actual=float(cell[0])
                    expected=float(verified["aw_candidate_m2"][axis])
                except (ValueError,TypeError,KeyError) as exc:
                    raise ValueError("Non-numeric Aw-"+axis+" in current workbook") from exc
                if not (actual>0 and abs(actual-expected)<=max(0.001,0.005*expected)):
                    raise ValueError(
                        "Workbook Aw-"+axis+" differs from the exported 12m "
                        "wall-geometry candidate; workbook="+str(actual)+
                        ", source geometry="+str(expected)+
                        ". Check openings, shell slices and formula cells.")
    finally:
        wb.close()
    if (any(_sha(path) != digest for path, digest in fingerprints.items())
            or _sidecar_hashes(root) != sidecars
            or _source_edb_path(root) != source):
        raise ValueError("Source workbook/model/geometry changed during registration")
    record={
        "status":"CURRENT_12M_WORKBOOK_SOURCE_IDENTIFIED_NOT_CODE_ACCEPTED",
        "assembled_model_sha256":fingerprints[model_data],
        "workbook_path":str(file),"workbook_sha256":fingerprints[file],
        "source_edb":str(edb),"source_edb_sha256":fingerprints[edb],
        "source_sidecar_sha256":sidecars,
        "limit_state":state,"sheets":sorted(sheets),
        "scaling_summary_b4_edb":workbook_source,
        "wall_geometry_verification":verified["wall_geometry_verification"],
        "scope":"FILE_IDENTITY_AND_EXPORTED_WALL_GEOMETRY_NOT_ETABS_EQUIVALENCE",
    }
    atomic_json(dest,record)
    return record
