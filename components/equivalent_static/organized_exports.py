"""Copy-only combined export for NBC 105 ESM. Never reclassify diagnostic loads as code acceptance.

Keep legacy solver outputs at their original paths: generated runner scripts may
refer to them. This module creates an independent review snapshot with explicit
ETABS-linked and OpenSees-direct namespaces, provenance, source hashes and ZIP.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
from uuid import uuid4
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED
from components.shared.timing import timed_operation

_CASE = re.compile(r"(ULS|SLS)_[XY][+-]_E[+-0]", re.IGNORECASE)
_STATE = re.compile(r"(ULS|SLS)", re.IGNORECASE)
_SUMMARY_INPUT_BASIS = "SHA256_VERIFIED_SNAPSHOT"
_MODULES = {
    "etabs": "ETABS_Linked_Equivalent_Static",
    "opensees": "OpenSees_Direct_Equivalent_Static",
    "comparison": "ETABS_Linked_vs_OpenSees_Direct",
}
_CATEGORIES = {
    ".json": "JSON", ".xlsx": "Excel", ".xls": "Excel",
    ".csv": "CSV", ".pdf": "PDF", ".png": "Plots",
    ".jpg": "Plots", ".jpeg": "Plots", ".py": "Scripts",
    ".log": "Logs", ".txt": "Logs",
}
_DIRECT_PREFIXES = (
    "NBC105_ESM_", "OpenSees_NBC105_ESM_", "OpenSees_Direct_NBC105_ESM_", "ESM_Source_Diagnostics",
    "NBC105_Rayleigh_", "Deformation_", "Drift_Check_",
    "Floor_Edge_Drift_", "Irregularity_", "Response_Recorder_Index_",
)


def _sha256(path):
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)


def _exact_calculation_roots(root):
    """Locate only this source-model and limit-state ESM calculation case.

    [REF components/inputs/project_workbooks.py analysis_output_folder]
    Never recursively scan sibling case folders, model variants or states.
    """
    root = Path(root).resolve()
    roots = [root]
    state = root.name.split("_", 1)[0].upper()
    if state not in ("ULS", "SLS"):
        return tuple(roots)
    from components.inputs.export_mirror import is_linked_path

    if root.parent.name == "OpenSees_Analysis_Results":
        candidate = root.parent.parent / "03_ESM" / "RUNS" / state / root.name
        if candidate.is_dir() and not any(is_linked_path(path) for path in (candidate, *candidate.parents)):
            roots.append(candidate)
    elif (root.parent.name == state and root.parent.parent.name == "RUNS"
          and root.parent.parent.parent.name == "03_ESM"):
        project = root.parent.parent.parent.parent
        legacy = project / "OpenSees_Analysis_Results" / root.name
        if legacy.is_dir() and not any(is_linked_path(path) for path in (legacy, *legacy.parents)):
            roots.insert(0, legacy)
    return tuple(roots)


def _stage_comparison_sources(root, calculation_roots):
    """[REF docs/source/components/equivalent_static/organized_exports.py.md]
    Discover stage-owned comparison only for an exact legacy source EDB/case.

    Never copy a different model's latest comparison into this case snapshot.
    Missing EDB or unknown case identity means no comparison is imported.
    """
    from components.inputs.output_layout import export_root_for
    from components.inputs.project_workbooks import _source_edb_path
    selected=Path(root).resolve()
    if not any(p.name.casefold()=="opensees_analysis_results"
               for p in (selected,*selected.parents)):
        return
    export_root=export_root_for(selected)
    edb=_source_edb_path(export_root)
    if not edb or not Path(edb).is_file():
        return
    current_digest=_sha256(edb)
    exact_cases=set()
    for case_root in calculation_roots:
        for file in Path(case_root).glob("NBC105_ESM_Calculation_*_V111.json"):
            try:
                source=json.loads(file.read_text(encoding="utf-8-sig"))
                if isinstance(source,dict):
                    case=source.get("direction_case") or source.get("response_case")
                    if case and source.get("limit_state") in ("ULS","SLS"):
                        exact_cases.add(case)
            except (OSError,ValueError,TypeError):
                continue
    if not exact_cases:
        return
    folder=export_root/"03_ESM"/"COMPARISONS"
    if not folder.is_dir() or folder.is_symlink():
        return
    for file in sorted(folder.glob("ETABS_Linked_vs_OpenSees_Direct_ESM_*.json")):
        if file.is_symlink():
            continue
        try:
            evidence=json.loads(file.read_text(encoding="utf-8-sig"))
            rows=evidence.get("rows")
            compared={item["case"] for item in rows if isinstance(item,dict)}
            valid=(evidence.get("source_edb_sha256")==current_digest
                   and bool(compared) and compared.issubset(exact_cases))
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            valid=False
        if not valid:
            continue
        yield "comparison",file
        workbook=file.with_suffix(".xlsx")
        if workbook.is_file() and not workbook.is_symlink():
            yield "comparison",workbook


def _source_files(root, calculation_roots=()):
    """Yield ESM sources, including the exact matched case's calculations."""
    for source in sorted(root.iterdir()):
        if source.is_file() and source.name.startswith(_DIRECT_PREFIXES):
            if source.name.startswith(("Deformation_", "Drift_Check_", "Floor_Edge_Drift_",
                                       "Irregularity_", "Response_Recorder_Index_")) and not _CASE.search(source.name):
                continue
            if source.suffix.lower() in _CATEGORIES and not source.name.endswith(".processing.json"):
                yield "opensees", source
    for case_root in calculation_roots:
        case_root = Path(case_root).resolve()
        if case_root == root.resolve():
            continue
        # A legacy UI selection can have its exact matching calculation,
        # runner and response files in the canonical ESM stage directory.
        # Never scan sibling model variants, limit states or archives.
        if not case_root.is_dir() or case_root.is_symlink():
            continue
        for source in sorted(case_root.iterdir()):
            if not (source.is_file() and not source.is_symlink()
                    and source.name.startswith(_DIRECT_PREFIXES)
                    and source.suffix.lower() in _CATEGORIES
                    and not source.name.endswith(".processing.json")):
                continue
            if (source.name.startswith(("Deformation_", "Drift_Check_",
                    "Floor_Edge_Drift_", "Irregularity_", "Response_Recorder_Index_"))
                    and not _CASE.search(source.name)):
                continue
            yield "opensees", source
    for subfolder, role in (("ETABS_Linked_ESM", "etabs"),
                            ("ESM_Runner_Status", "opensees"),
                            ("ESM_Route_Comparison", "comparison")):
        folder = root / subfolder
        if folder.is_dir():
            for source in sorted(folder.rglob("*")):
                if source.is_file() and not source.is_symlink():
                    if source.suffix.lower() in _CATEGORIES and not source.name.endswith(".processing.json"):
                        yield role, source


def _case_info(path):
    match = _CASE.search(path.name)
    if match:
        return match.group(0).upper().replace("+", "plus").replace("-", "minus"), match.group(1).upper()
    match = _STATE.search(path.name)
    return "GENERAL", match.group(1).upper() if match else "UNSPECIFIED"


def _data_rows(staged_calculations):
    """Read verified snapshot files while retaining original source labels."""
    cases, stories = [], []
    for file, staged in sorted(staged_calculations.items()):
        try:
            document = json.loads(staged.read_text(encoding="utf-8-sig"))
            if not isinstance(document, dict):
                raise ValueError("calculation JSON must contain an object")
            case = str(document.get("response_case") or document.get("direction_case") or file.stem)
            row = {
                "Case": case,
                "State": document.get("limit_state"),
                "Period T1 (s)": document.get("period_s"),
                "Aw-X (m2)": (document.get("period_selection") or {}).get("empirical_Aw_X_m2")
                    if isinstance(document.get("period_selection") or {}, dict) else None,
                "Aw-Y (m2)": (document.get("period_selection") or {}).get("empirical_Aw_Y_m2")
                    if isinstance(document.get("period_selection") or {}, dict) else None,
                "Z": document.get("zoning_factor_Z"),
                "Soil": document.get("soil_type"),
                "I": document.get("importance_factor_I"),
                "R_mu": document.get("ductility_factor_R_mu"),
                "Omega_u": document.get("overstrength_factor_Omega_u"),
                "Omega_s": document.get("overstrength_factor_Omega_s"),
                "Site verification": document.get("site_subsoil_status"),
                "Ch(T1)": document.get("spectral_shape_Ch"),
                "C elastic": document.get("elastic_spectrum_C_k"),
                "Cd design": document.get("design_coefficient_Cd"),
                "W (kN)": document.get("total_seismic_weight_kN"),
                "V (kN)": document.get("base_shear_kN"),
                "k": document.get("period_exponent_k"),
                "Sum Fi (kN)": document.get("total_floor_force_kN"),
                "ESM eligible": bool(document.get("code_eligible", False)),
                "Eligibility reason": document.get("esm_eligibility"),
                "ETABS parity": "NOT VERIFIED — independent source comparison required",
                "Source": file.name,
            }
            cases.append(row)
            for floor in document.get("stories", []):
                if not isinstance(floor, dict):
                    continue
                stories.append({
                    "Case": case, "State": document.get("limit_state"),
                    "Story": floor.get("story_name"),
                    "Index": floor.get("story_number"),
                    "h (m)": floor.get("height_m"),
                    "Wi (kN)": floor.get("seismic_weight_kN"),
                    "Wi*h^k": (
                        float(floor["seismic_weight_kN"]) *
                        float(floor["height_m"]) ** float(document["period_exponent_k"])
                        if all(k in floor for k in ("seismic_weight_kN", "height_m"))
                        and "period_exponent_k" in document else None
                    ),
                    "Fi (kN)": floor.get("lateral_force_kN"),
                    "Master node": floor.get("master_node_tag"),
                    "Source": file.name,
                })
        except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
            cases.append({"Case": file.stem, "ETABS parity": "INVALID SOURCE",
                          "Eligibility reason": str(exc), "Source": file.name})
    return cases, stories


def _style_review_workbook(wb):
    """Apply existing ESM report styles without changing cell values."""
    from openpyxl.styles import Alignment, Font, PatternFill

    # Reuse style values while retaining the complete original width scan.
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="203A5F")
    body_alignment = Alignment(vertical="top", wrap_text=False)
    for sheet in wb:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = header_font
            cell.fill = header_fill
        for column in sheet.columns:
            first = column[0]
            max_width = max((len(str(c.value)) if c.value is not None else 0
                             for c in column), default=12)
            sheet.column_dimensions[first.column_letter].width = min(72, max(15, max_width + 2))
        for row in sheet.iter_rows():
            for cell in row:
                cell.alignment = body_alignment


def _combined_workbook(target, cases, stories, manifest):
    """Write the existing copy-only review workbook before batch status."""
    from openpyxl import Workbook

    wb = Workbook()
    cover = wb.active
    cover.title = "Read Me"
    for row in (
        ("NBC 105:2025 ESM consolidated review", "Comparative evidence only"),
        ("Output type", "Copy-only combined calculation and source index"),
        ("Structural response", "Not inferred from the applied-force cases"),
        ("ULS high-rise eligibility", "Per-case: inspect eligibility flag; do NOT assert code acceptance"),
        ("Site classification", "Vs30 and geotechnical evidence must be independently verified"),
        ("ETABS source match", "Same EDB SHA + verified case-story mapping required"),
        ("Stop/cancel", "Cancelled/failed solver cases must not be reported as validated"),
        ("Engineering review", "REVIEW_MAIN/02_ESM: model-specific acceptance remains open"),
    ):
        cover.append(row)
    for name, rows in (("Case Summary", cases), ("Storey Forces", stories), ("Source Manifest", manifest)):
        sheet = wb.create_sheet(name)
        if not rows:
            sheet.append(["No matching saved data; no results inferred"])
            continue
        headings = list(dict.fromkeys(key for row in rows for key in row))
        sheet.append(headings)
        for row in rows:
            sheet.append([str(row.get(key)) if isinstance(row.get(key), (dict, list))
                          else row.get(key) for key in headings])
    gate = wb.create_sheet("Validation Gates")
    for row in (
        ("Gate", "State", "Reason"),
        ("Source model SHA / EDB identity", "REQUIRES REVIEW", "Match workbook, OpenSees source and native ETABS EDB"),
        ("Wall Aw opening/grouping", "REQUIRES REVIEW", "Do not equate 12m grouped geometry with legacy 6m wall input"),
        ("Seismic mass / gravity overlap", "REQUIRES REVIEW", "Validate original load factors and isolated load paths"),
        ("ULS ESM method eligibility", "COMPARISON ONLY FOR HIGH-RISE", "NBC §3.2.1 limitations"),
        ("Site Vs30", "REQUIRES GEOTECHNICAL EVIDENCE", "NBC §4.1.3.1"),
        ("Solved response", "NOT INFERRED", "Applied floor force is not recovered story shear"),
        ("Native ETABS comparison", "NOT VERIFIED", "Separate source-identical response evidence required"),
    ):
        gate.append(row)
    _style_review_workbook(wb)
    wb.save(target)



def esm_batch_status_root(export_dir, selected_output=None):
    """Resolve the source-export-owned ESM batch status directory.

    Args:
        export_dir: Selected source export directory.
        selected_output: Optional explicitly selected output directory.

    Returns:
        Canonical in-project 03_ESM/STATUS path or external override.

    References:
        [REF docs/source/components/equivalent_static/organized_exports.py.md]

    Limitations:
        Does not create or migrate directories or establish solver completion.
    """
    from components.inputs.output_layout import export_root_for
    source=Path(export_dir).expanduser()
    if any(part.is_symlink() for part in (source, *source.parents)):
        raise ValueError("Refusing linked ESM export source")
    export_root=export_root_for(source)
    chosen=export_root if selected_output is None else Path(selected_output).expanduser()
    if any(part.is_symlink() for part in (chosen,*chosen.parents)):
        raise ValueError("Refusing linked ESM status output")
    chosen=chosen.resolve()
    if chosen==export_root or export_root in chosen.parents:
        return export_root/"03_ESM"/"STATUS"
    return chosen/"ESM_Runner_Status"


def _latest_batch_status(root, calculation_roots=()):
    """Read newest ESM batch against exact-case legacy and canonical runners.

    A legacy GUI can store CASE_STATUS under OpenSees_Analysis_Results while
    generating runners under 03_ESM/RUNS. This is process evidence only.
    """
    root = Path(root).expanduser().resolve()
    historical = root / "ESM_Runner_Status"
    canonical = esm_batch_status_root(root, root)
    # Read existing case-local batches in place; write new batches in 03_ESM.
    # Do not cross-match successful runs to differently hashed runner scripts.
    candidates = sorted({item for directory in (historical, canonical)
                         if directory.is_dir() and not directory.is_symlink()
                         for item in directory.glob("*/CASE_STATUS.json")
                         if item.is_file() and not item.is_symlink()})
    if not candidates:
        return {"status": "NOT_RUN", "completed": 0, "records": [], "status_file": None}
    path = max(candidates, key=lambda p: (p.stat().st_mtime_ns, str(p)))
    try:
        records = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(records, list):
            raise ValueError("CASE_STATUS must be a list")
        for item in records:
            if not isinstance(item, dict) or not isinstance(item.get("case"), str):
                raise ValueError("CASE_STATUS contains invalid case row")
        recorded = [item["case"] for item in records]
        # Match the exact saved script path AND SHA, not just a case
        # filename: re-exporting a runner can otherwise inherit an old
        # successful process status from the same-named previous batch.
        paths_by_name = {}
        for folder in (root, *calculation_roots):
            folder = Path(folder)
            if not folder.is_dir() or folder.is_symlink():
                continue
            for candidate in folder.glob(
                    "OpenSees_*NBC105_ESM_Load_And_Static_Analysis_*.py"):
                if candidate.is_file() and not candidate.is_symlink():
                    paths_by_name.setdefault(candidate.name, []).append(candidate)
        expected = set(paths_by_name)
        # Historical and route-prefixed runners for the same case can coexist.
        # Prefer the spelling actually executed in this batch.
        normalized = {}
        for name in sorted(expected):
            key = name.replace("OpenSees_Direct_", "OpenSees_", 1)
            if key not in normalized or name in recorded:
                normalized[key] = name
        expected = set(normalized.values())
        unique_recorded = set(recorded)
        # A historical status without a bound runner SHA remains viewable,
        # but cannot certify a new export. This is solver identity only.
        runner_identity_issues = []
        successes = set()
        for item in records:
            name = item["case"]
            if (name not in expected or item.get("status") != "SUCCESS"
                    or item.get("return_code") != 0):
                continue
            digest = item.get("runner_sha256")
            if not isinstance(digest, str) or not re.fullmatch(
                    r"[0-9a-fA-F]{64}", digest):
                runner_identity_issues.append(name + ": MISSING_RUNNER_SHA256")
                continue
            recorded_path = item.get("runner_path")
            if not isinstance(recorded_path, str) or not recorded_path.strip():
                runner_identity_issues.append(name + ": MISSING_RUNNER_PATH")
                continue
            selected = Path(recorded_path).expanduser()
            if any(part.is_symlink() for part in (selected, *selected.parents)):
                runner_identity_issues.append(name + ": LINKED_RUNNER_PATH")
                continue
            allowed = paths_by_name.get(name, [])
            if not any(selected.resolve() == file.resolve() for file in allowed):
                runner_identity_issues.append(name + ": RUNNER_PATH_OUTSIDE_CURRENT_CASE")
                continue
            if not selected.is_file() or _sha256(selected) != digest.lower():
                runner_identity_issues.append(name + ": STALE_RUNNER_SHA256")
                continue
            successes.add(name)
        duplicates = sorted({name for name in recorded if recorded.count(name) > 1})
        missing = sorted(expected - successes)
        unexpected = sorted(unique_recorded - expected)
        complete = (
            bool(expected) and not duplicates and not missing
            and not unexpected and len(records) == len(expected)
        )
        state = "COMPLETE_SOLVER_ONLY" if complete else "PARTIAL_OR_FAILED"
        return {"status": state, "completed": len(successes),
                "record_count": len(records), "expected_scripts": len(expected),
                "missing_cases": missing, "duplicate_cases": duplicates,
                "unexpected_cases": unexpected,
                "runner_identity_issues": runner_identity_issues,
                "records": records, "status_file": str(path),
                "status_sha256": _sha256(path)}
    except (OSError, ValueError, TypeError) as exc:
        return {"status": "INVALID_CASE_STATUS", "completed": 0, "records": [],
                "status_file": str(path), "error": str(exc)}


def _matching_combined_snapshot(reviews, archives, revision):
    """[REF docs/source/components/equivalent_static/organized_exports.py.md]
    Reuse only a matching workbook and snapshot whose exact ZIP members still verify.
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    for candidate in sorted(reviews.glob("*/ESM_Export_Manifest.json"), reverse=True):
        snapshot = candidate.parent
        archive = archives / ("ESM_Combined_Inspection_" + snapshot.name + ".zip")
        try:
            data = require_unlinked_export_path(candidate).read_bytes()
            overview = json.loads(data)
            if (overview.get("review_content_sha256") != revision
                    or overview.get("combined_workbook") != "ESM_Combined_Inspection.xlsx"):
                continue
            files = {row["snapshot_path"]: row["sha256"] for row in overview["files"]}
            files["ESM_Combined_Inspection.xlsx"] = overview["combined_workbook_sha256"]
            files["ESM_Combined_Inspection.json"] = overview["combined_json_sha256"]
            with ZipFile(require_unlinked_export_path(archive)) as zipped:
                names = zipped.namelist()
                if len(names) != len(files) + 1 or set(names) != set(files) | {candidate.name}:
                    continue
                if zipped.read(candidate.name) != data:
                    continue
                for name, digest in files.items():
                    relative = Path(name)
                    if relative.is_absolute() or ".." in relative.parts:
                        break
                    path = require_unlinked_export_path(snapshot / relative)
                    if _sha256(path) != digest:
                        break
                    with zipped.open(name) as member:
                        if hashlib.file_digest(member, "sha256").hexdigest() != digest:
                            break
                else:
                    return snapshot, archive, overview
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, BadZipFile):
            continue
    return None


def _combined_export_result(snapshot, archive, overview, latest, *, reused):
    workbook = snapshot / overview["combined_workbook"]
    manifest = snapshot / "ESM_Export_Manifest.json"
    pending = latest.with_name(f".{latest.name}.{uuid4().hex}.tmp")
    try:
        with pending.open("x", encoding="utf-8") as stream:
            stream.write(f"{archive}\n{workbook}\n{manifest}\n")
        pending.replace(latest)
    finally:
        pending.unlink(missing_ok=True)
    return {"zip": str(archive), "workbook": str(workbook), "manifest": str(manifest),
            "json": str(snapshot / "ESM_Combined_Inspection.json"),
            "folder": str(snapshot), "source_count": len(overview["files"]), "cases": overview["case_count"],
            "solver_batch_status": overview["solver_batch"]["status"],
            "calculation_status": overview["calculation_status"], "reused": reused}


@timed_operation("ESM combined workbook and ZIP", "output_root")
def build_combined_esm_export(output_root, *, allow_incomplete=False):
    """Publish a copy-only combined ESM review workbook, manifest and ZIP.

    Args:
        output_root: Owning export or selected saved ESM output root.
        allow_incomplete: Permit explicit manifest-only output without calculations.

    Returns:
        Existing derived artifact paths, counts and solver batch status.

    References:
        [REF docs/source/components/equivalent_static/organized_exports.py.md]

    Limitations:
        Does not edit source EDB, XLSX, model or case; copied evidence does not
        establish native ETABS equivalence or NBC high-rise code acceptance.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import stage_new_review_bundle
    from components.inputs.output_layout import review_snapshots_for

    root = require_unlinked_export_path(output_root).resolve(strict=True)
    calc_roots = _exact_calculation_roots(root)
    root = calc_roots[0]
    selected = list(_source_files(root, calc_roots))
    selected.extend(_stage_comparison_sources(root, calc_roots))
    if not selected:
        raise ValueError("No ESM source output files found. Calculate and export a case first.")
    calculation_sources = {
        source for role, source in selected
        if role == "opensees" and source.parent in calc_roots
        and source.match("NBC105_ESM_Calculation_*.json")
    }
    if not calculation_sources and not allow_incomplete:
        raise ValueError("ESM artifacts were found, but no calculation JSON is available; "
                         "an engineering combined result cannot be generated.")
    batch = _latest_batch_status(root, calc_roots)
    calculation_status = ("CALCULATION_JSON_AVAILABLE"
                          if calculation_sources else "NO_CALCULATION_JSON")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    datetime_token = f"{timestamp}_{uuid4().hex[:8]}"
    # Keep the original per-case scripts/results readable; publish immutable review
    # evidence under the selected ETABS export\u2019s 03_ESM subtree.
    reviews = review_snapshots_for(root, "ESM")
    snapshot = require_unlinked_export_path(reviews / datetime_token)
    archives = require_unlinked_export_path(reviews.parent / "07_EXPORT_ZIP")
    latest = require_unlinked_export_path(reviews / "LATEST_ESM_COMBINED_EXPORT.txt")
    inputs = [(module, source, _sha256(source), source.stat().st_size) for module, source in selected]
    revision = hashlib.sha256(json.dumps({
        "source": str(root), "files": sorted((role, str(src), digest, size) for role, src, digest, size in inputs),
        "calculation_status": calculation_status, "batch": batch,
        "summary_input_basis": _SUMMARY_INPUT_BASIS,
        "combined_review_version": 2,
    }, sort_keys=True).encode("utf-8")).hexdigest()
    existing = _matching_combined_snapshot(reviews, archives, revision)
    if existing is not None:
        return _combined_export_result(*existing, latest, reused=True)
    archive = archives / ("ESM_Combined_Inspection_" + datetime_token + ".zip")
    with stage_new_review_bundle(snapshot, archive) as (staged_snapshot, staged_zip):
        manifest = []
        staged_calculations = {}
        stored = {}
        for module, source, digest, size in inputs:
            case, state = _case_info(source)
            identity = (module, source.suffix.lower(), digest, size)
            target = stored.get(identity)
            if target is None:
                destination_dir = staged_snapshot / _MODULES[module] / state / case / _CATEGORIES[source.suffix.lower()]
                destination_dir.mkdir(parents=True, exist_ok=True)
                target = destination_dir / source.name
                if target.exists():
                    target = destination_dir / (source.stem + "_" + digest[:12] + source.suffix)
                if target.exists():
                    raise ValueError(f"ESM review destination collision: {target.name}")
                shutil.copy2(source, target)
                stored[identity] = target
            elif _sha256(source) != digest:
                raise OSError(f"ESM review alias changed during collection: {source}")
            if _sha256(target) != digest or target.stat().st_size != size:
                raise OSError(f"ESM review source changed during collection: {source}")
            if source in calculation_sources:
                staged_calculations[source] = target
            manifest.append({
                "source_path": str(source), "snapshot_path": target.relative_to(staged_snapshot).as_posix(),
                "sha256": digest, "bytes": size,
                "module": _MODULES[module], "state": state, "case": case,
            })
        cases, stories = _data_rows(staged_calculations)
        workbook = staged_snapshot / "ESM_Combined_Inspection.xlsx"
        _combined_workbook(workbook, cases, stories, manifest)
        # Report state must be visible directly inside the workbook, not only JSON.
        from openpyxl import load_workbook
        wb = load_workbook(workbook)
        status_sheet = wb.create_sheet("Solver Batch Status")
        status_sheet.append(("Item", "Value"))
        for key in ("status", "completed", "record_count", "expected_scripts", "status_file", "error"):
            if key in batch:
                status_sheet.append((key, str(batch[key])))
        for key in ("missing_cases", "duplicate_cases", "unexpected_cases", "runner_identity_issues", "status_sha256"):
            if key in batch:
                status_sheet.append((key, ", ".join(batch[key]) if isinstance(batch[key], list) else str(batch[key])))
        status_sheet.append(())
        status_sheet.append(("Case", "Execution status", "Exit code", "Elapsed (s)"))
        for item in batch.get("records", []):
            status_sheet.append((item.get("case"), item.get("status"),
                                 item.get("return_code"), item.get("elapsed_s")))
        status_sheet.append(("Note", "This workbook can contain calculated ESM forces before all solver cases finish."))
        status_sheet.append(("Engineering status", "NOT NATIVE ETABS VERIFIED; ULS high-rise ESM comparison only"))
        status_sheet.append(("Calculation JSON", calculation_status))
        if not cases:
            status_sheet.append(("Missing data", "No T, V, Wi or Fi inferred; locate source-aligned 03_ESM/RUNS JSON."))
        from openpyxl.styles import Alignment, Font, PatternFill
        status_sheet.freeze_panes = "B2"
        status_sheet.column_dimensions["A"].width = 70
        status_sheet.column_dimensions["B"].width = 36
        status_sheet.column_dimensions["C"].width = 18
        status_sheet.column_dimensions["D"].width = 22
        for column in status_sheet[1]:
            column.font = Font(bold=True, color="FFFFFF")
            column.fill = PatternFill("solid", fgColor="203A5F")
        for row in status_sheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=False)
        wb.save(workbook)
        json_report = staged_snapshot / "ESM_Combined_Inspection.json"
        json_report.write_text(json.dumps({
            "schema": "ESM_COMBINED_INSPECTION_V2",
            "source": "NBC 105:2025 §§3.2.1, 5.1–5.2 and 6.1–6.5, pp. 17, 28–30, 38–39",
            "scope": "Saved applied forces and execution status. Native equivalence and engineering acceptance remain open.",
            "cases": cases, "storey_forces": stories, "solver_batch": batch,
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        overview = {
            "schema": "ESM_ORGANIZED_V1", "source_root": str(root),
            "created_utc": datetime.now(timezone.utc).isoformat(), "files": manifest,
            "case_count": len(cases), "story_rows": len(stories),
            "duplicate_source_entries": len(manifest) - len(stored),
            "solver_batch": batch,
            "calculation_status": calculation_status,
            "calculation_source_roots": [str(v) for v in calc_roots],
            "summary_input_basis": _SUMMARY_INPUT_BASIS,
            "snapshot_status": ("CALCULATIONS_MISSING_SOLVER_ONLY" if not cases else
                                "COMPLETE_SOLVER_ONLY" if batch["status"] == "COMPLETE_SOLVER_ONLY"
                                else "PARTIAL_OR_UNVERIFIED"),
            "acceptance": "COMPARISON_ONLY_NOT_NATIVE_ETABS_OR_NBC_CERTIFICATION",
            "original_outputs_modified": False,
            "combined_workbook": workbook.name,
            "combined_workbook_sha256": _sha256(workbook),
            "combined_json": json_report.name,
            "combined_json_sha256": _sha256(json_report),
            "review_content_sha256": revision,
        }
        manifest_file = staged_snapshot / "ESM_Export_Manifest.json"
        manifest_file.write_text(json.dumps(overview, indent=2, ensure_ascii=False), encoding="utf-8")
        with ZipFile(staged_zip, "x", compression=ZIP_DEFLATED, compresslevel=6) as zipped:
            for file in sorted(staged_snapshot.rglob("*")):
                if file.is_file():
                    zipped.write(file, arcname=file.relative_to(staged_snapshot))
        with ZipFile(staged_zip) as zipped:
            invalid = zipped.testzip()
            if invalid:
                raise OSError("ESM combined ZIP failed CRC verification: " + invalid)
    return _combined_export_result(snapshot, archive, overview, latest, reused=False)
