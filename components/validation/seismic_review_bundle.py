"""Build a read-only review archive from the selected seismic case and its source."""
from __future__ import annotations
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Lock
import zipfile

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
from components.shared.timing import timed_operation

ALLOWED={".py",".json",".jsonl",".csv",".tsv",".xlsx",".xlsm",".xls",
         ".txt",".log",".md",".pdf",".png",".svg",".html",".htm",
         ".h5",".hdf5",".npz",".npy",".parquet",".sqlite",".db"}
_ARCHIVE_FOLDERS = {
    "07_export_zip", "zip_exports", "review_zips", "00_processing_metadata",
    "06_review", "review_snapshots", "organized_results", "seismic_review_packages",
    "esm_runner_status",
}
_ARCHIVE_PREFIXES = (
    "esm_review_", "mrsm_review_", "esm_validation_evidence_", "seismic_review_",
    "esm_combined_inspection_", "gravity_evidence",
)
_SOURCE_PREFIXES = (
    "opensees_complete_model_", "opensees_complete_export_report_",
    "opensees_source_model_metadata_", "opensees_element_connectivity",
    "nbc105_esm_story_weights_", "opensees_complete_story_masters",
    "etabs_opensees_beam_weight_", "etabs_native_assignment_gravity_",
    "nbc105_input_provenance",
)
# Match the existing ESM validation upload limit. Apply it before hashing or staging.
_ESM_MAX_FILE_BYTES = 150 * 1024 * 1024
_TEMPLATE_NAME = "ETABS_OpenSees_Response_Check_Template.xlsx"
_TEMPLATE_PATH = "Comparisons/" + _TEMPLATE_NAME
_PUBLISH_LOCK = Lock()


def _sha(file):
    from components.shared.file_hashing import sha256_file
    return sha256_file(file)


def _file_rows(root, exclude):
    """Prune prior reviews and links before descending into the selected evidence."""
    if not root.is_dir() or any(is_linked_path(p) for p in (root, *root.parents)):
        return
    for current, folders, names in os.walk(root, followlinks=False):
        current = Path(current)
        depth = len(current.relative_to(root).parts)
        folders[:] = sorted(name for name in folders if depth < 9
                            and name.casefold() not in _ARCHIVE_FOLDERS
                            and not name.casefold().startswith(_ARCHIVE_PREFIXES)
                            and not is_linked_path(current/name)
                            and not any((current/name).is_relative_to(e) for e in exclude))
        for name in sorted(names):
            file = current/name
            if (file.suffix.casefold() in ALLOWED
                    and name.casefold() != _TEMPLATE_NAME.casefold()
                    and not name.casefold().endswith(".processing.json")
                    and not is_linked_path(file) and file.is_file()):
                yield file, file.relative_to(root)


def _esm_source_rows(source):
    """Use the selected model's flat export, with its organized export as fallback."""
    mirror = source/"01_ETABS_EXPORT"
    folders = (source, *(mirror/section for section in (
        "01_SOURCE", "02_MAPPING", "03_LOADS", "05_AUDITS", "06_CONFIG",
    )))
    seen = set()
    for folder in folders:
        if not folder.is_dir() or any(is_linked_path(p) for p in (folder, *folder.parents)):
            continue
        for file in sorted(folder.iterdir()):
            name = file.name.casefold()
            if (name.startswith(_SOURCE_PREFIXES) and name not in seen
                    and not name.endswith(".processing.json")
                    and file.suffix.casefold() in ALLOWED
                    and not is_linked_path(file) and file.is_file()):
                seen.add(name)
                yield file, Path(file.name)


def _esm_case_roots(source, output, model_root):
    """Pair the canonical case with the corresponding legacy evidence directory."""
    from components.inputs.output_layout import STAGE_FOLDERS
    from components.inputs.project_workbooks import analysis_output_folder, source_limit_state

    legacy_parent = model_root/"OpenSees_Analysis_Results"
    canonical_parent = model_root/"03_ESM"/"RUNS"
    states = ("ULS_SLS", "ULS", "SLS")
    if output.parent == legacy_parent:
        state = next((state for state in states if output.name.upper().startswith(state+"_")), None)
        candidates = (canonical_parent/state/output.name, output) if state else (output,)
    elif output.parent.parent == canonical_parent and output.parent.name in states:
        candidates = (output, legacy_parent/output.name)
    elif (output in {model_root, legacy_parent} or
          (output.is_relative_to(model_root)
           and output.relative_to(model_root).parts[0] in STAGE_FOLDERS.values())):
        state = output.name if output.parent == canonical_parent and output.name in states else (
            source_limit_state(source)[0])
        candidates = (
            analysis_output_folder(model_root, state, stage="ESM"),
            analysis_output_folder(model_root, state),
        ) if state else ()
    else:
        candidates = (output,)
    return tuple(path for path in candidates if path.is_dir()
                 and not any(is_linked_path(p) for p in (path, *path.parents)))


def _esm_batch_rows(source, output, roots, manifest):
    """Include a batch only when every runner path and digest matches the selected case."""
    from components.equivalent_static.organized_exports import esm_batch_status_root

    runners = {
        Path(item["source"]): item["sha256"]
        for item in manifest["collected"] + manifest["duplicates"]
        if "nbc105_esm_load_and_static_analysis_" in item["source"].casefold()
        and Path(item["source"]).suffix.casefold() == ".py"
    }
    if not runners:
        return
    locations = {esm_batch_status_root(source, output), *(root/"ESM_Runner_Status" for root in roots)}
    files = [
        file for directory in locations
        if directory.is_dir() and not any(is_linked_path(p) for p in (directory, *directory.parents))
        for file in directory.glob("*/CASE_STATUS.json")
        if file.is_file() and not is_linked_path(file.parent) and not is_linked_path(file)
    ]
    for file in sorted(files, key=lambda path: (path.parent.name, str(path)), reverse=True):
        try:
            records = json.loads(file.read_text(encoding="utf-8-sig"))
            if not isinstance(records, list) or not records:
                continue
            for item in records:
                runner = Path(item["runner_path"])
                if runner.name != item["case"] or runners[runner] != item["runner_sha256"]:
                    raise ValueError("Batch status describes a different runner revision")
        except (KeyError, OSError, TypeError, ValueError):
            continue
        yield file
        seen = {file}
        for item in records:
            log_value = item.get("log")
            if not isinstance(log_value, str) or not log_value:
                continue
            log = Path(log_value)
            if (log.parent == file.parent and log not in seen
                    and log.is_file() and not is_linked_path(log)):
                seen.add(log)
                yield log
        return


def _restore_script():
    return '''"""Restore exact-byte duplicate paths after extracting review ZIP.
Run inside the extracted review folder; refuses paths outside it.
"""
import hashlib,json,pathlib,shutil
root=pathlib.Path(__file__).resolve().parent
audit=json.loads((root/"REVIEW_MANIFEST.json").read_text(encoding="utf-8"))
for item in audit["duplicates"]:
    target=(root/item["path"]).resolve()
    original=(root/item["same_content_as"]).resolve()
    if not target.is_relative_to(root) or not original.is_relative_to(root):
        raise ValueError("Unsafe alias path")
    if not original.is_file():raise FileNotFoundError(original)
    h=hashlib.sha256()
    with original.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            h.update(block)
    digest=h.hexdigest()
    if digest!=item["sha256"]:raise ValueError("Checksum mismatch: "+str(original))
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(original,target)
    h=hashlib.sha256()
    with target.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            h.update(block)
    if h.hexdigest()!=digest:raise ValueError("Copied file hash mismatch")
print("Restored",len(audit["duplicates"]),"duplicate files; unique content unchanged.")
'''


def _template_data(source, output, method, issues, allowed_sources):
    from components.validation.etabs_comparison import collect, FIELDS

    try:
        import openpyxl  # noqa: F401
    except ImportError:
        issues.append("openpyxl unavailable: ETABS comparison template XLSX not generated")
        return None
    keys = [*FIELDS, "value", "source_file"]
    try:
        rows = [
            tuple(row.get(key) for key in keys)
            for row in collect(source, issues, results_root=output)
            if row.get("method") == method
            and (allowed_sources is None or Path(row.get("source_file") or "") in allowed_sources)
        ]
    except (ValueError,KeyError,OSError) as exc:
        rows = []
        issues.append("Normalized source collection blocked: " + str(exc))
    return keys, rows


def _write_template(root, method, template):
    """Create editable ETABS comparison Excel from the normalized OpenSees rows."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    target = root/_TEMPLATE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    keys, rows = template
    wb = Workbook()
    guide = wb.active
    guide.title = "READ FIRST"
    for row in (
        ("Engineering result", "ETABS-versus-OpenSees diagnostic, NOT code acceptance"),
        ("Method", method),
        ("ETABS response", "Blank unless independently extracted from exact analyzed EDB"),
        ("Row semantics", "Same case, axis, story, node, units, scale and response basis"),
        ("Required cases", "Match ULS/SLS, X/Y and signed eccentricity explicitly"),
        ("Modal result", "CQC is an unsigned statistical peak; never compare as signed instant"),
        ("Model identity", "Match source EDB hash, stiffness, mass, damping, P-Delta"),
        ("Site and code", "NBC eligibility/site Vs30 and original Excel Aw gates remain independent"),
    ):
        guide.append(row)
    src = wb.create_sheet("OpenSees Normalized")
    src.append(keys)
    et = wb.create_sheet("ETABS Native - Enter Verified")
    et.append(keys[:-1] + ["source_case", "source_edb_sha256", "verification_note"])
    for row in rows:
        src.append(row)
        et.append(row[:-2] + (None, None, None,
                  "Populate only from ETABS analysis and verified case mapping"))
    for sheet in (src, et):
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="203A5B")
        sheet.column_dimensions["E"].width = 24
        sheet.column_dimensions["F"].width = 19
        sheet.column_dimensions["H"].width = 36
    wb.save(target)
    return target


def _json_digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _verified_bundle(manifest, plan, package, archive_path):
    # Compare original evidence independently of the generated workbook digest.
    # Its cells were already bound by the plan and its archived bytes are checked below.
    if any(manifest.get(key) != value for key, value in plan.items() if key != "collected"):
        return False
    items = manifest["collected"]
    originals = [item for item in items if item.get("source") != "generated mapping template"]
    generated = [item["path"] for item in items if item.get("source") == "generated mapping template"]
    if originals != plan["collected"] or generated != (
            [_TEMPLATE_PATH] if plan["comparison_template_sha256"] is not None else []):
        return False
    manifest_path = package/"REVIEW_MANIFEST.json"
    sources = {item["path"]: item for item in items}
    expected = {*sources, "REVIEW_MANIFEST.json", "RESTORE_DUPLICATES.py", "README_FIRST.txt"}
    if len(sources) != len(items) or is_linked_path(archive_path):
        return False
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != expected:
            return False
        if archive.read("REVIEW_MANIFEST.json") != manifest_path.read_bytes():
            return False
        for name in expected - {"REVIEW_MANIFEST.json"}:
            file = require_unlinked_export_path(package/name)
            if not file.is_relative_to(package) or not file.is_file():
                return False
            digest = _sha(file)
            if name in sources:
                entry = sources[name]
                if digest != entry["sha256"] or file.stat().st_size != entry["bytes"]:
                    return False
            with archive.open(name) as member:
                if hashlib.file_digest(member, "sha256").hexdigest() != digest:
                    return False
    return True


def _reusable_bundle(review_root, zip_root, plan):
    for package in sorted(review_root.glob(plan["method"] + "_Review_*"), reverse=True):
        try:
            manifest_path = require_unlinked_export_path(package/"REVIEW_MANIFEST.json")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("evidence_sha256") != plan["evidence_sha256"]:
                continue
            archive_path = zip_root/(package.name + "_UPLOAD.zip")
            if _verified_bundle(manifest, plan, package, archive_path):
                return package, archive_path, manifest
        except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError,
                zipfile.BadZipFile):
            # An incomplete or changed revision stays in place for its existing links.
            continue
    return None


def _approved_mrsm_evidence(source, results, run_metadata):
    from components.validation.etabs_comparison import find_verified_etabs_csv

    if not run_metadata.get("model_sha256"):
        return ()
    native, _ = find_verified_etabs_csv(source, results)
    if native is None:
        return ()
    try:
        native = require_unlinked_export_path(native)
        mapping = require_unlinked_export_path(native.with_name("ETABS_API_Mapping_SELECTED.json"))
        provenance = require_unlinked_export_path(native.with_name("ETABS_API_Provenance.json"))
        evidence = json.loads(provenance.read_text(encoding="utf-8-sig"))
        if evidence.get("mapping_sha256") != _sha(mapping) or evidence.get("native_csv_sha256") != _sha(native):
            return ()
        state = run_metadata.get("state")
        cases = json.loads((results / "MRSM_Results_V132.json").read_text(encoding="utf-8-sig"))
        approval = json.loads(mapping.read_text(encoding="utf-8-sig"))["cases"]
        scope = {(case["case"], case["axis"], case["etabs_case"]): case for case in approval
                 if case["method"] == "MRSM" and case["limit_state"] == state and case["case"] in cases}
        with native.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                case = scope.get((row.get("case"), row.get("axis"), row.get("etabs_source_case")))
                if row.get("method") != "MRSM" or row.get("limit_state") != state or not case:
                    continue
                if ((case.get("force_basis_verified") is True and row.get("basis") == "CQC_force_scaled")
                        or (case.get("displacement_basis_verified") is True
                            and row.get("basis") == "CQC_design_unscaled_by_7_5")):
                    return native, mapping, provenance
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return ()


def _publish_bundle(review_root, zip_root, manifest, template):
    method = manifest["method"]
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    package = review_root/(method + "_Review_" + stamp)
    zip_path = zip_root/(package.name + "_UPLOAD.zip")
    # Stage beside the destination on the same volume. A failed export leaves no snapshot.
    with TemporaryDirectory(prefix=".review-", dir=review_root) as staging:
        stage = Path(staging)/package.name
        stage.mkdir()
        for entry in manifest["collected"]:
            dest = stage/entry["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(entry["source"], dest)
        if template is not None:
            file = _write_template(stage, method, template)
            manifest["collected"].append({
                "path": _TEMPLATE_PATH, "bytes": file.stat().st_size,
                "sha256": _sha(file), "source": "generated mapping template",
            })
        (stage/"RESTORE_DUPLICATES.py").write_text(_restore_script(), encoding="utf-8")
        (stage/"README_FIRST.txt").write_text(
            "SEISMIC RESEARCH EVIDENCE | " + method + "\n"
            "See REVIEW_MANIFEST.json for exact source paths and SHA256.\n"
            "OpenSees_Direct/ contains actual available solver outputs; "
            "ETABS_Linked/ contains original Excel calculation/reference.\n"
            "ETABS_Native/ is independent analyzed ETABS response evidence, "
            "if provided. Comparisons/ includes a blank ETABS verification template.\n"
            "Duplicate content is archived once; run RESTORE_DUPLICATES.py "
            "after extraction if duplicate file paths are needed.\n"
            "NEVER infer missing ETABS results or accept an ESM/MRSM result "
            "without matched source identity, modal basis and NBC gates.\n",
            encoding="utf-8",
        )
        manifest["created_utc"] = datetime.now(timezone.utc).isoformat()
        manifest["unique_file_count"] = len(manifest["collected"])
        manifest["deduplicated_alias_count"] = len(manifest["duplicates"])
        manifest["stored_unique_bytes"] = sum(item["bytes"] for item in manifest["collected"])
        manifest["original_total_bytes"] = manifest["stored_unique_bytes"] + sum(
            item["bytes"] for item in manifest["duplicates"])
        (stage/"REVIEW_MANIFEST.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        staged_zip = Path(staging)/zip_path.name
        with zipfile.ZipFile(staged_zip, "x", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=9, allowZip64=True) as archive:
            for file in sorted(stage.rglob("*")):
                if file.is_file():
                    archive.write(file, arcname=file.relative_to(stage).as_posix())
        with zipfile.ZipFile(staged_zip) as archive:
            # Reading the entire member checks its CRC as well as its SHA-256.
            checksums = {entry["path"]: entry["sha256"] for entry in manifest["collected"]}
            for name in archive.namelist():
                digest = checksums[name] if name in checksums else _sha(stage/name)
                with archive.open(name) as archived:
                    if hashlib.file_digest(archived, "sha256").hexdigest() != digest:
                        raise IOError("Review ZIP member digest mismatch: " + name)
        stage.rename(package)
        try:
            staged_zip.rename(zip_path)
        except OSError:
            package.rename(stage)
            raise
    return package, zip_path, manifest


def _write_locator(path, contents):
    path = require_unlinked_export_path(path)
    if not path.is_file() or path.read_text(encoding="utf-8") != contents:
        path.write_text(contents, encoding="utf-8")


@timed_operation("Seismic review package export", "analysis_output")
def bundle_seismic_review(source_export, analysis_output, *, method="ESM",
                          native_etabs=None, include_comparison_template=True,
                          diagnostic_only=True):
    """Build one output folder and one ZIP for source, OpenSees, ETABS and comparison.

    [REF docs/source/components/validation/seismic_review_bundle.py.md]

    - Verifies native source identity by fingerprint without opening ETABS or editing an EDB.
    - Oversize ESM evidence is reported before copying. MRSM keeps ZIP64 support.
    - Byte-for-byte duplicate files are represented by explicit aliases and
      can be losslessly restored using RESTORE_DUPLICATES.py.
    - Existing extracted earlier archives are excluded to prevent recursion.
    """
    method=str(method).upper()
    if method not in {"ESM","MRSM"}:raise ValueError("method must be ESM or MRSM")
    source=require_unlinked_export_path(source_export).resolve()
    output=require_unlinked_export_path(analysis_output).resolve()
    if not source.is_dir() or not output.is_dir():
        raise FileNotFoundError("Model source and analysis output folders must exist")
    from components.inputs.output_layout import stage_review_owner, export_root_for
    review_owner=stage_review_owner(source,output,method)
    # ESM uses a single module-level review folder, even when the selected
    # response was a long-named 03_ESM/RUNS/ULS or SLS case. This prevents
    # fresh review packages and ZIPs appearing at different locations.
    # Canonical MRSM keeps the archive in its case-local ZIP folder.
    model_root=export_root_for(source)
    stage_scoped_esm=(method=="ESM" and
                      (output==model_root or model_root in output.parents))
    if stage_scoped_esm:
        review_owner=model_root/"03_ESM"
    case_manifest = output.parent/'00_INPUT_SOURCE'/'CASE_MANIFEST.json'
    canonical_mrsm = method == 'MRSM' and output.name == '02_RESULTS' and case_manifest.is_file()
    if canonical_mrsm:
        run_metadata=json.loads(case_manifest.read_text(encoding='utf-8-sig'))
        if run_metadata.get('stage') not in ('MRSM','05_MRSM'):
            raise ValueError('The selected saved case is not an MRSM run')
        model_digest=run_metadata.get('model_sha256')
        if model_digest and _sha(source/'OpenSees_Complete_Model_Data_V118.json')!=model_digest:
            raise ValueError('Selected model export differs from the saved MRSM model fingerprint')
        review_owner = output.parent
        review_root = review_owner/'06_REVIEW'/'Seismic_Review_Packages'
    else:
        review_root=(review_owner/"REVIEW_SNAPSHOTS" if stage_scoped_esm or review_owner!=output
                     else output/"Seismic_Review_Packages")
    review_root = require_unlinked_export_path(review_root)
    manifest={"schema":"seismic-review-bundle-v1","method":method,
              "source_export":str(source),"analysis_output":str(output),
              "validation":"NOT_STRUCTURALLY_CERTIFIED",
              "collected":[],"duplicates":[],"missing":[],
              "warnings":[],"independent_ETABS_response_verified":False}
    if method == "ESM":
        manifest["oversize_excluded"] = []
    identity={}
    def collect(file,name):
        if not file.is_file():
            manifest["missing"].append(name)
            return
        if file.suffix.lower() not in ALLOWED:return
        length=file.stat().st_size
        relative=Path(name).as_posix()
        if method == "ESM" and length > _ESM_MAX_FILE_BYTES:
            manifest["oversize_excluded"].append({
                "path": relative, "source": str(file), "bytes": length,
                "maximum_bytes": _ESM_MAX_FILE_BYTES,
            })
            return
        dig=_sha(file)
        if (dig,length) in identity:
            # Same bytes: full content exists once in the archive. Restorable
            # alias has exact relative target, origin and original SHA256.
            manifest["duplicates"].append({
                "path":relative,"same_content_as":identity[(dig,length)],
                "sha256":dig,"bytes":length,"source":str(file)})
            return
        identity[(dig,length)]=relative
        manifest["collected"].append({
            "path":relative,"sha256":dig,"bytes":length,
            "source":str(file)})
    # Selected method: do not take all other versions' results as if they
    # belong to the current run. Preserve existing actual output files.
    if method == "ESM":
        source_files = _esm_source_rows(source)
    elif canonical_mrsm:
        source_files = ((file, Path(file.name)) for file in sorted(source.iterdir())
                        if file.is_file() and not is_linked_path(file))
    else:
        source_files = _file_rows(source, [review_root])
    for file,rel in source_files:
        if file.name.casefold().startswith(_SOURCE_PREFIXES):
            collect(file,"Source_Provenance/"+rel.as_posix())
    roots = _esm_case_roots(source, output, model_root) if method == "ESM" else (output,)
    if roots:
        manifest["analysis_output"] = str(roots[0])
    else:
        manifest["warnings"].append("No current ESM case directory matched the selected source")
    for root in roots:
        for file,rel in _file_rows(root,[review_root]):
            name=rel.as_posix()
            if (method=="ESM" and
                    not any(s in name.casefold() for s in
                            ("esm","nbc105","rayleigh","etabs_linked",
                             "comparison","input_sync","pdelta",
                             "response_recorder_index"))):
                continue
            if (method=="MRSM" and not canonical_mrsm and
                    not any(s in name.casefold() for s in
                            ("mrsm","modal","spectrum","comparison","rayleigh","case_review"))):
                continue
            label=("ETABS_Linked" if "ETABS_LINKED_ESM" in name.upper() else
                   "Comparisons" if "comparison" in name.casefold() else
                   "OpenSees_Direct")
            prefix = "Legacy_Case/" if root != roots[0] else ""
            collect(file,label+"/"+prefix+name)
    if method == "ESM":
        for file in _esm_batch_rows(source, output, roots, manifest):
            collect(file, "OpenSees_Direct/Batch_Status/"+file.name)
    if canonical_mrsm:
        for section in ('00_INPUT_SOURCE','01_LOGS','03_EXCEL','04_FIGURES','05_COMPARISONS'):
            for file,rel in _file_rows(review_owner/section,[review_root]):
                collect(file,section+'/'+rel.as_posix())
        for file,rel in _file_rows(review_owner/'06_REVIEW',[review_root]):
            collect(file,'06_REVIEW/'+rel.as_posix())
    approved = _approved_mrsm_evidence(source, output, run_metadata) if canonical_mrsm and not native_etabs else ()
    if approved:
        for file in approved:
            collect(file, "ETABS_Native/" + file.name)
        manifest["independent_ETABS_response_verified"] = True
    elif native_etabs:
        p=require_unlinked_export_path(native_etabs).resolve()
        if p.is_file():
            collect(p,"ETABS_Native/"+p.name)
        elif p.is_dir():
            for file,rel in _file_rows(p,[review_root]):
                collect(file,"ETABS_Native/"+rel.as_posix())
        else:
            manifest["missing"].append("Native ETABS evidence location: "+str(p))
    else:
        manifest["warnings"].append(
            "Independent native ETABS earthquake results unavailable: "
            "the included Excel sheet is a comparison input template, not ETABS output")
    template = None
    if include_comparison_template:
        allowed_sources = ({Path(item["source"]) for item in manifest["collected"] + manifest["duplicates"]}
                           if method == "ESM" or canonical_mrsm else None)
        template = _template_data(source, roots[0] if roots else output, method,
                                  manifest["warnings"], allowed_sources)
    manifest["comparison_template_sha256"] = _json_digest(template) if template is not None else None
    manifest["evidence_sha256"] = _json_digest(manifest)
    from components.inputs.review_zip_paths import review_zip_directory
    with _PUBLISH_LOCK:
        review_root.mkdir(parents=True, exist_ok=True)
        zip_root = require_unlinked_export_path(
            review_owner/"07_EXPORT_ZIP" if stage_scoped_esm else review_zip_directory(review_owner))
        zip_root.mkdir(parents=True, exist_ok=True)
        existing = _reusable_bundle(review_root, zip_root, manifest)
        package, zip_path, manifest = existing or _publish_bundle(review_root, zip_root, manifest, template)
        # Both locators continue pointing at the same ZIP.
        _write_locator(
            review_root/("LATEST_"+method+"_REVIEW.txt"),
            "UPLOAD ZIP: "+str(zip_path)+"\nREVIEW FOLDER: "+str(package)+
            "\nMANIFEST: "+str(package/"REVIEW_MANIFEST.json")+"\n",
        )
        _write_locator(zip_root/("LATEST_"+method+"_REVIEW.txt"), str(zip_path)+"\n")
    return {"zip":str(zip_path),"folder":str(package),"manifest":manifest}


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--results",required=True)
    parser.add_argument("--method",choices=["ESM","MRSM"],default="ESM")
    parser.add_argument("--native-etabs")
    arguments=parser.parse_args()
    print(json.dumps(bundle_seismic_review(
        arguments.source,arguments.results,method=arguments.method,
        native_etabs=arguments.native_etabs),indent=2))
