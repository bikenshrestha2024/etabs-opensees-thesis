"""Unified, non-destructive run artifacts and display conventions.

[REF docs/source/components/inputs/output_contract.py.md]

This module creates *new* run directories only. It never relabels old results,
modifies an ETABS EDB/workbook, or interprets a successful solver log as physical
equivalence. Source units and result identity are caller-supplied and audited.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from numbers import Integral, Real
from pathlib import Path
from uuid import uuid4

from components.inputs.output_layout import (
    ALL_STAGE_FOLDERS, canonical_stage_folder, export_root_for, saved_project_v156_root,
)

_REPOSITORY_ARCHIVE = Path(__file__).resolve().parents[2] / "archive"

# Same layout for every newly adopted producing stage; existing consumers may
# continue reading their original paths until complete migration.
RUN_SUBFOLDERS = (
    "00_INPUT_SOURCE", "01_LOGS", "02_RESULTS", "03_EXCEL",
    "04_FIGURES", "05_COMPARISONS", "06_REVIEW", "07_EXPORT_ZIP",
)
SCHEMA = "ETABS_OPENSEES_OUTPUT_CASE_V1"
STATUSES = {
    "CREATED", "RUNNING", "COMPLETED_SOLVER_ONLY", "FAILED",
    "INTERRUPTED", "INCOMPLETE", "VERIFIED_ETABS_EQUIVALENCE",
    "PREFLIGHT_ONLY_NO_SOLVER_RUN", "EXPLORATORY_TRUNCATED_TRIAL_ONLY",
}
CASE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
STATE_RUN_ID = re.compile(r"\d{8}T\d{6}Z_[a-f0-9]{8}")
CASE_RUN_ID = re.compile(r"\d{8}T\d{6}_\d{6}Z_[a-f0-9]{8}")


def safe_component(value, *, max_length=128):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Validate one Windows-portable path segment; never clean away separators.
    """
    # Missing/boolean values are not names. Reject rather than generating
    # misleading literal "None"/"True" case folders in native evidence.
    if value is None or isinstance(value, bool):
        raise ValueError("Unsafe run/case identifier: " + repr(value))
    part = str(value).strip()
    if (len(part) > max_length or not CASE_COMPONENT.fullmatch(part) or part.endswith((".", " "))
            or part.upper().split(".")[0] in {
                "CON", "PRN", "AUX", "NUL",
                *(f"COM{i}" for i in range(1, 10)),
                *(f"LPT{i}" for i in range(1, 10))}):
        raise ValueError("Unsafe run/case identifier: " + repr(value))
    return part


def compact_case_id(stage, scope, source_sha256, *, max_length=48):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Source-bound compact case label for NEW runs, never historical renaming.

    The full original SHA and source filename belong in immutable provenance.
    This is opt-in so a stage can migrate its readers and writers together.
    """
    import hashlib
    key=str(stage).strip().upper()
    if key not in ALL_STAGE_FOLDERS:
        raise ValueError("Unknown analysis stage for compact case ID")
    if not isinstance(source_sha256,str) or not re.fullmatch(r"[a-fA-F0-9]{64}",source_sha256):
        raise ValueError("Compact case ID requires exact source SHA256")
    if not isinstance(max_length,int) or isinstance(max_length,bool) or not 24<=max_length<=64:
        raise ValueError("Compact case ID length must be between 24 and 64")
    raw=str(scope)
    if not raw.strip() or raw in (".",".."):
        raise ValueError("Compact case ID requires a named scope")
    label=re.sub(r"[^A-Za-z0-9]+","_",raw).strip("_") or "CASE"
    # Include full scope in compact digest to distinguish same-prefix scopes.
    scope_token=hashlib.sha256(raw.encode("utf-8")).hexdigest()[:6]
    suffix=source_sha256.lower()[:12]
    budget=max_length-len(key)-len(scope_token)-len(suffix)-3
    label=label[:budget].rstrip("_") or "CASE"
    return safe_component(f"{key}_{label}_{scope_token}_{suffix}")


def _refuse_linked_output_target(target):
    """Refuse symbolic links and detected junctions in the destination chain.

    This guards normal checked paths; it cannot close OS-level TOCTOU races
    when a different process concurrently changes directory entries.
    """
    from components.inputs.export_mirror import is_linked_path

    target = Path(target).absolute()
    for component in (target, *target.parents):
        if is_linked_path(component):
            raise ValueError("Refusing linked derived-output destination: " + str(component))


@contextmanager
def exclusive_output_lock(path, *, purpose):
    """Hold a nonblocking local writer lock until the descriptor closes.

    [REF docs/source/components/inputs/output_contract.py.md]
    The empty file stays at the same path for future writers. A process exit
    releases the OS lock. All participating writers must use this path.
    """
    path = Path(path).absolute()
    _refuse_linked_output_target(path)
    with path.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OSError(f"Could not acquire {purpose} lock for {path.parent}: {exc}") from exc
        yield


def refuse_source_overwrite(destination, sources):
    """Refuse a derived output that names an input, including file aliases.

    [REF docs/source/components/inputs/output_contract.py.md]
    """
    target = Path(destination).expanduser().resolve()
    target_exists = target.exists()
    for source in sources:
        source = Path(source).expanduser().resolve()
        if target == source or (target_exists and source.exists() and target.samefile(source)):
            raise ValueError("Refusing to overwrite input with derived output: " + str(source))


def atomic_json(path, data, *, durable=True, ensure_ascii=False, expected_sha256=None):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Write stable two-space UTF-8 JSON, replacing only the specified derived output.

    Args:
        path: Derived output file to create or replace.
        data: JSON-serialisable content; non-finite numbers are rejected.
        ensure_ascii: Escape non-ASCII code points when a report must represent
            filesystem names containing undecodable bytes.
        expected_sha256: Require an existing destination with this SHA-256
            immediately before replacement.
        durable: When true (default) flush and fsync the temporary file before
            the atomic replace. When false only os.fsync is skipped (the stream
            is still flushed); the temp file and os.replace are unchanged, so a
            reader never sees a partial file.

    Limitations:
        The digest check and replacement do not lock out other processes.
        With durable=False, after an operating-system crash the target may be
        empty or stale. Use it only for a record that a durable file also holds.
    """
    requested = Path(path)
    target = requested.absolute()
    _refuse_linked_output_target(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    # A concurrently substituted linked directory is not fully prevented
    # without fd-relative openat controls; recheck before creating the file.
    _refuse_linked_output_target(target)
    fd, name = tempfile.mkstemp(prefix=".writing_", suffix=".partial", dir=target.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=ensure_ascii, allow_nan=False,
                      sort_keys=True)
            stream.write("\n")
            stream.flush()
            if durable:
                os.fsync(stream.fileno())
        for retry_delay in (0.02, 0.05, 0.1, 0.2, 0.4, 0.8, None):
            _refuse_linked_output_target(target)
            if expected_sha256 is not None:
                from components.shared.file_hashing import sha256_file

                if sha256_file(target) != expected_sha256:
                    raise ValueError("Derived output changed before replacement: " + str(target))
            try:
                os.replace(tmp, target)
                break
            except PermissionError as exc:
                # Windows readers can briefly deny deletion of the previous receipt.
                # Leave it intact and retry the same fully written temporary file.
                if retry_delay is None or getattr(exc, "winerror", None) not in (5, 32, 33):
                    raise
                time.sleep(retry_delay)
    finally:
        tmp.unlink(missing_ok=True)
    return requested


@contextmanager
def stage_new_report_bundle(destination, filenames, *, staging_filenames=None):
    """Stage a new report bundle and publish files in the supplied order.

    [REF docs/source/components/inputs/output_contract.py.md]
    Yield the output and staging directories. Put the index last so a
    publication failure can leave companions without a completion index.
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    names = tuple(filenames)
    staged_names = names if staging_filenames is None else tuple(staging_filenames)
    for group in (names, staged_names):
        if (not names or len(group) != len(names)
                or any(safe_component(name, max_length=255) != name for name in group)
                or len({name.casefold() for name in group}) != len(group)):
            raise ValueError("Report filenames must be distinct portable basenames")
    output = require_unlinked_export_path(destination).resolve()
    targets = [require_unlinked_export_path(output / name) for name in names]
    for target in targets:
        if target.exists():
            raise FileExistsError(f"Audit output already exists: {target}")
    output.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(output)
    with tempfile.TemporaryDirectory(prefix=".r", dir=output) as directory:
        staged = Path(directory)
        yield output, staged

        sources = [require_unlinked_export_path(staged / name) for name in staged_names]
        for source in sources:
            if not source.is_file():
                raise FileNotFoundError(f"Report was not staged: {source.name}")
        for source, target in zip(sources, targets):
            require_unlinked_export_path(target)
            if os.name == "nt":
                source.rename(target)
            else:
                os.link(source, target)


@contextmanager
def stage_new_review_bundle(snapshot, archive):
    """Stage an expanded review and its archive beside their final paths.

    [REF docs/source/components/inputs/output_contract.py.md]
    Yield the staged folder and ZIP path.
    """
    archive = Path(archive)
    with stage_new_review_archives(
        snapshot, archive.parent, (archive.name,), compact_zip_names=False,
    ) as (folder, zips):
        yield folder, zips[archive.name]


@contextmanager
def stage_new_review_archives(snapshot, archive_directory, filenames, *, compact_zip_names=True):
    """Stage a review folder and an ordered collection of related ZIPs.

    [REF docs/source/components/inputs/output_contract.py.md]
    Yield the staged folder and ZIP paths keyed by their final filenames.
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    snapshot = require_unlinked_export_path(snapshot).resolve()
    filenames = tuple(filenames)
    staged_names = (tuple(f"{index}.zip" for index in range(len(filenames)))
                    if compact_zip_names else filenames)
    if snapshot.exists():
        raise FileExistsError(f"Review folder already exists: {snapshot}")
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(snapshot)
    with tempfile.TemporaryDirectory(prefix=".rv_", dir=snapshot.parent) as directory:
        staged_snapshot = Path(directory) / "review"
        staged_snapshot.mkdir()
        folder_published = False
        try:
            with stage_new_report_bundle(archive_directory, filenames,
                                         staging_filenames=staged_names) as (_, staged_reports):
                yield staged_snapshot, {
                    name: staged_reports / staged
                    for name, staged in zip(filenames, staged_names)
                }
                require_unlinked_export_path(snapshot)
                if snapshot.exists():
                    raise FileExistsError(f"Review folder already exists: {snapshot}")
                staged_snapshot.rename(snapshot)
                folder_published = True
        except BaseException:
            if folder_published:
                snapshot.rename(staged_snapshot)
            raise


def write_table(path, rows, *, columns):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Use consistent CSV headers/order; reject nonfinite numeric evidence.
    """
    columns = tuple(columns)
    if (not columns or any(not isinstance(c, str) or not c.strip()
                           for c in columns) or len(set(columns)) != len(columns)):
        raise ValueError("Unique nonempty string columns required")
    requested = Path(path)
    target = requested.absolute()
    _refuse_linked_output_target(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    _refuse_linked_output_target(target)
    fd, name = tempfile.mkstemp(prefix=".writing_", suffix=".partial", dir=target.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="raise",
                                    lineterminator="\n")
            writer.writeheader()
            for row in rows:
                # CSVs are routinely opened as engineering evidence in Excel.
                # A NaN/Infinity in forces, periods or drifts must fail closed,
                # not be silently published as a result in an otherwise valid CSV.
                for column in columns:
                    value = row.get(column)
                    if (isinstance(value, Decimal) or
                            (isinstance(value, Real) and not isinstance(value, Integral))) and not math.isfinite(value):
                        raise ValueError(
                            f"Nonfinite numeric CSV evidence in column {column!r}")
                writer.writerow(row)
            stream.flush()
            os.fsync(stream.fileno())
        _refuse_linked_output_target(target)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return requested



def style_workbook(workbook):
    """Apply the common presentation style to a generated Excel workbook.

    Args:
        workbook: Already constructed writable openpyxl workbook.

    Returns:
        The same workbook, with presentation attributes updated in place.

    References:
        [REF docs/source/components/inputs/output_contract.py.md]

    Limitations:
        Does not save a workbook, evaluate formulas, change values or number
        formats, or authorize styling an original source calculation workbook.
    """
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    header = PatternFill("solid", fgColor="182941")
    alternate = PatternFill("solid", fgColor="F2F5F9")
    # Style values are immutable after assignment; reuse them within this call.
    header_font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
    header_alignment = Alignment(wrap_text=True, vertical="center")
    body_alignment = Alignment(vertical="top")
    for sheet in workbook.worksheets:
        sheet.sheet_view.showGridLines = False
        sheet.freeze_panes = sheet.freeze_panes or "A2"
        if sheet.max_row < 1:
            continue
        for cell in sheet[1]:
            cell.fill = header
            cell.font = header_font
            cell.alignment = header_alignment
        sheet.row_dimensions[1].height = 30
        # Sampling widths must not instantiate every column as a full list.
        # Large ETABS Excel reports can contain tens of thousands of rows.
        sample_widths = [8] * sheet.max_column
        for row in sheet.iter_rows(min_row=1, max_row=min(300, sheet.max_row)):
            for cell in row:
                if cell.value is not None:
                    idx = cell.column - 1
                    sample_widths[idx] = max(sample_widths[idx],
                                             len(str(cell.value)))
        for idx, width in enumerate(sample_widths, start=1):
            sheet.column_dimensions[get_column_letter(idx)].width = (
                min(58, max(12, width + 2))
            )
        for i, cells in enumerate(sheet.iter_rows(min_row=2), start=2):
            for cell in cells:
                if i % 2 == 0:
                    cell.fill = alternate
                cell.alignment = body_alignment
        if sheet.max_row > 1 and sheet.max_column > 1 and not sheet.auto_filter.ref:
            sheet.auto_filter.ref = sheet.dimensions
    return workbook


def create_case_run(export_dir, stage, case_id, *,
                    state="AS_CONFIGURED", model_sha256=None,
                    source_edb_sha256=None, source_script_sha256=None,
                    units="kN-m-s", run_layout="CASE_RUN"):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Create a run beneath RUNS/<state>, with an optional case directory.

    No source is touched and a fresh unique directory is used on every call.
    All scalar tags and SHA digests are supplied. STATE_RUN retains case
    identity in the manifest and groups modal ZIPs at the stage level.
    """
    from components.inputs.export_mirror import is_linked_path

    root = export_root_for(export_dir)
    archive = saved_project_v156_root(export_dir)
    if root.is_relative_to(_REPOSITORY_ARCHIVE):
        archive = _REPOSITORY_ARCHIVE
    if archive is not None:
        raise ValueError(f"Refusing run output inside the read-only historical archive: {archive}")
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    stage_folder = canonical_stage_folder(stage)
    state = safe_component(state)
    original_case_id = safe_component(case_id)
    for digest in (model_sha256, source_edb_sha256, source_script_sha256):
        if digest is not None and (
                not isinstance(digest, str)
                or not re.fullmatch("[a-fA-F0-9]{64}", digest)):
            raise ValueError("Source/model/script SHA256 must contain exactly 64 hexadecimal characters")
    if not isinstance(units, str) or units not in ("kN-m-s", "kN-mm-s"):
        raise ValueError("Declare explicitly reviewed source units: kN-m-s or kN-mm-s")
    if run_layout not in ("CASE_RUN", "STATE_RUN"):
        raise ValueError("Use CASE_RUN or STATE_RUN for the run layout")
    # Shorten only source-fingerprinted NEW case runs. Preserve the complete
    # human label and source identity in the immutable input manifest. Existing
    # short/unfingerprinted/historical case folders retain their exact names.
    case_id = original_case_id
    case_label_mode = "EXACT"
    compact_source_basis = None
    if len(original_case_id) > 48:
        digest = model_sha256 or source_edb_sha256 or source_script_sha256
        if digest is not None:
            stage_key = next((key for key, folder in ALL_STAGE_FOLDERS.items()
                              if folder == stage_folder), None)
            if stage_key is None:
                raise ValueError("Unknown compact case stage")
            case_id = compact_case_id(stage_key, original_case_id, digest)
            case_label_mode = "COMPACT_SOURCE_BOUND"
            compact_source_basis = (
                "MODEL_SHA256" if model_sha256 is not None else
                "SOURCE_EDB_SHA256" if source_edb_sha256 is not None else
                "SOURCE_SCRIPT_SHA256")
    # Refuse existing linked ancestors rather than writing outside the
    # selected export case through a redirected stage/state/case folder.
    # Only inspect paths below the already resolved case root; older results
    # remain untouched and readable through their existing consumers.
    parent = root
    segments = (stage_folder, "RUNS", state)
    if run_layout == "CASE_RUN":
        segments += (case_id,)
    for segment in segments:
        parent = parent / segment
        if is_linked_path(parent):
            raise ValueError("Refusing linked run-output directory: " + str(parent))
    parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    timestamp_format = "%Y%m%dT%H%M%SZ" if run_layout == "STATE_RUN" else "%Y%m%dT%H%M%S_%fZ"
    run_id = now.strftime(timestamp_format) + "_" + uuid4().hex[:8]
    run = parent / run_id
    run.mkdir(exist_ok=False)
    subfolders = _run_subfolders(stage_folder, run_layout)
    for name in subfolders:
        (run / name).mkdir()
    manifest = {
        "schema": SCHEMA, "stage": stage_folder, "state": state,
        "case_id": case_id, "original_case_id": original_case_id,
        "case_label_mode": case_label_mode,
        "compact_source_basis": compact_source_basis,
        "run_layout": run_layout,
        "run_id": run_id, "created_utc": now.isoformat(),
        "units": units, "source_edb_sha256": source_edb_sha256,
        "source_script_sha256": source_script_sha256,
        "model_sha256": model_sha256, "solver_status": "CREATED",
        "structural_acceptance": "NOT_VERIFIED",
        "files": [],
        "subfolders": list(subfolders),
    }
    atomic_json(run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json", manifest)
    return run


def _run_subfolders(stage_folder, run_layout):
    if stage_folder == canonical_stage_folder("MODAL") and run_layout == "STATE_RUN":
        return RUN_SUBFOLDERS[:-1]
    return RUN_SUBFOLDERS


def assembled_builder_fingerprints(model_script, role):
    """Bind a generated local builder to the assembly and config it reads.

    [REF docs/source/components/inputs/output_contract.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.shared.file_hashing import sha256_file

    model = require_unlinked_export_path(Path(model_script).absolute())
    folder = model.parent
    manifest_path = require_unlinked_export_path(folder / "OpenSees_Export_Manifest_V118.json")
    if not manifest_path.is_file():
        return None
    manifest = _parse_case_manifest(manifest_path.read_bytes())
    if manifest.get(role) != model.name or manifest.get("elastic_assembled") is not True:
        return None
    source = model.read_bytes()
    if not (source.startswith(b"# Generated complete-model entry;")
            and b"MODEL_REPORT = build_complete_model(HERE," in source):
        return None
    assembly = require_unlinked_export_path(folder / "OpenSees_Complete_Model_Data_V118.json")
    config = require_unlinked_export_path(folder / "OpenSees_Complete_Model_Config_V118.json")
    model_bytes = assembly.read_bytes()
    config_sha256 = sha256_file(config)
    if json.loads(model_bytes).get("config_sha256") != config_sha256:
        raise ValueError("Selected builder's model and assembly config disagree")
    from hashlib import sha256
    return {"model_sha256": sha256(model_bytes).hexdigest(),
            "source_script_sha256": sha256(source).hexdigest(),
            "model_config_sha256": config_sha256}


def record_gui_analysis_outputs(export, stage, case_id, state, *, model_sha256, status, files, snapshot=False):
    """Register existing GUI outputs by digest.

    [REF docs/source/components/inputs/output_contract.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.shared.file_hashing import sha256_file

    paths = [require_unlinked_export_path(Path(path).absolute()) for path in files]
    run = create_case_run(export, stage, case_id, state=state, model_sha256=model_sha256)
    evidence = []
    for path in paths:
        if not path.is_file():
            continue
        digest = sha256_file(path)
        if snapshot:
            from shutil import copyfile
            saved = run / "02_RESULTS" / path.name
            copyfile(path, saved)
            if sha256_file(saved) != digest or sha256_file(path) != digest:
                record_case_status(run, "INCOMPLETE", message="The GUI output changed during publication")
                raise ValueError("GUI output changed during publication: " + path.name)
            path = saved
        evidence.append({"path": str(path), "sha256": digest})
    atomic_json(run / "00_INPUT_SOURCE" / "GUI_ANALYSIS_OUTPUTS.json", evidence)
    record_case_status(run, status)
    return run


def _has_direct_manifest(run):
    from components.inputs.export_mirror import is_linked_path

    source = run / "00_INPUT_SOURCE"
    manifest = source / "CASE_MANIFEST.json"
    return is_linked_path(source) or is_linked_path(manifest) or manifest.exists()


def _looks_like_historical_run(path):
    from components.inputs.export_mirror import is_linked_path

    generated_name = CASE_RUN_ID.fullmatch(path.name) is not None
    if is_linked_path(path):
        return generated_name
    if not path.is_dir():
        return False
    source = path / "00_INPUT_SOURCE"
    return generated_name or is_linked_path(source) or source.is_dir()


def iter_stage_case_runs(stage_dir):
    """Yield (path, linked level) for both manifested run layouts.

    [REF docs/source/components/inputs/output_contract.py.md]
    A None level marks a run to inspect. Linked paths are reported without
    traversal. Inspect the two contract depths only, so archived manifests
    inside result artifacts cannot appear as independent runs.
    """
    from components.inputs.export_mirror import is_linked_path

    stage = Path(stage_dir)
    runs = stage / "RUNS"
    for path, level in ((stage, "STAGE"), (runs, "RUNS")):
        if is_linked_path(path):
            yield path, level
            return
    if not runs.is_dir():
        return

    for state in sorted(runs.iterdir()):
        if is_linked_path(state):
            yield state, "STATE"
            continue
        if not state.is_dir():
            continue
        for entry in sorted(state.iterdir()):
            compact_name = STATE_RUN_ID.fullmatch(entry.name) is not None
            if is_linked_path(entry):
                yield entry, "RUN" if compact_name else "CASE"
                continue
            if not entry.is_dir():
                continue
            direct_manifest = _has_direct_manifest(entry)
            if direct_manifest:
                yield entry, None

            children = sorted(entry.iterdir())
            if compact_name or direct_manifest:
                # A historical case label can look exactly like a compact
                # run ID, and a misplaced manifest can look like a compact
                # run. Keep historical children when their own layout exists.
                children = [child for child in children if child.name not in RUN_SUBFOLDERS]
                if not any(_looks_like_historical_run(child) for child in children):
                    if not direct_manifest:
                        yield entry, None
                    continue
            for run in children:
                if is_linked_path(run):
                    yield run, "RUN"
                elif run.is_dir():
                    yield run, None




def _history_presentation_directory(results, stage, section, artifact):
    from components.inputs.export_mirror import require_unlinked_export_path

    directory = require_unlinked_export_path(results).resolve()
    if os.path.normcase(directory.name) == os.path.normcase("02_RESULTS"):
        owner = inspect_case_manifest(directory.parent, expected_stage=stage)
        if owner.get("manifest_problem") != "MISSING_CASE_MANIFEST":
            if not owner["valid"]:
                raise ValueError(f"Invalid {stage} run for {artifact} export: " + ", ".join(owner["issues"]))
            directory = directory.parent / section
    return directory


def publish_history_workbook(workbook, results, *, stage, filename):
    """Publish a verified history workbook and return its SHA-256.

    [REF docs/source/components/inputs/output_contract.py.md]
    """
    from components.gravity.workbook_publishing import publish_workbook

    directory = _history_presentation_directory(results, stage, "03_EXCEL", "Excel")
    return publish_workbook(workbook, directory / filename,
                            temp_prefix=".history_", temp_suffix=".xlsx.tmp")


@contextmanager
def stage_history_figures(results, *, stage, filenames):
    """Render all figures before replacing any saved image.

    [REF docs/source/components/inputs/output_contract.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    names = tuple(filenames)
    if (not names or any(safe_component(name, max_length=255) != name for name in names)
            or len({name.casefold() for name in names}) != len(names)):
        raise ValueError("History figure filenames must be distinct portable basenames")
    directory = _history_presentation_directory(results, stage, "04_FIGURES", "figure")
    targets = [require_unlinked_export_path(directory / name) for name in names]
    with tempfile.TemporaryDirectory(prefix=".figures_", dir=directory) as scratch:
        staged = Path(scratch)
        yield staged
        sources = [require_unlinked_export_path(staged / name) for name in names]
        for source in sources:
            if not source.is_file() or not source.stat().st_size:
                raise ValueError(f"History figure was not rendered: {source.name}")
        for source, target in zip(sources, targets, strict=True):
            source.replace(require_unlinked_export_path(target))


def copy_history_presentation(run, results, log, complete, *, exclude_names=()):
    """Copy optional files except those already written in their owning folder.

    [REF docs/source/components/inputs/output_contract.py.md]
    """
    from shutil import copy2

    copies = [(log, results / log.name, None)]
    if complete:
        excluded = {name.casefold() for name in exclude_names}
        folders = {".xlsx": "03_EXCEL", ".png": "04_FIGURES", ".pdf": "04_FIGURES"}
        copies.extend(
            (artifact, run / folder / artifact.name, 25 * 1024 * 1024)
            for suffix, folder in folders.items() for artifact in results.glob("*" + suffix)
            if artifact.name.casefold() not in excluded
        )
    for source, destination, max_size in copies:
        if source == destination:
            continue
        try:
            if max_size is None or source.stat().st_size <= max_size:
                copy2(source, destination)
        except OSError as exc:
            yield f"Could not copy {source.name} to {destination.parent.name}: {exc}"


def log_history_presentation_warning(log, message):
    """Log a presentation warning. [REF docs/source/components/inputs/output_contract.py.md]"""
    warning = f"[WARNING] {message}\n"
    try:
        with log.open("a", encoding="utf-8") as stream:
            stream.write(warning)
    except OSError as exc:
        print(f"{warning.rstrip()} (could not append to {log.name}: {exc})", flush=True)
    return warning


def _unique_manifest_keys(pairs):
    """Reject repeated keys at every level of a case manifest."""
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError('Duplicate case manifest key: ' + key)
        data[key] = value
    return data


def _parse_case_manifest(content):
    """Parse one unambiguous UTF-8 case manifest."""
    return json.loads(content.decode('utf-8-sig'),
                      object_pairs_hook=_unique_manifest_keys)


def modal_run_requires_manifest(run_dir):
    """Recognize manifest-backed and compact modal runs, including missing manifests.

    [REF docs/source/components/inputs/output_contract.py.md]
    Older pre-manifest results retain their historical discovery path.
    """
    run = Path(run_dir)
    manifest = run / '00_INPUT_SOURCE' / 'CASE_MANIFEST.json'
    for parent in run.parents:
        if parent.name == 'RUNS' and parent.parent.name == canonical_stage_folder('MODAL'):
            return (manifest.exists() or manifest.is_symlink()
                    or (run.parent.parent == parent and bool(STATE_RUN_ID.fullmatch(run.name))))
    return False


def read_saved_modal_result(path, *, case_manifest=None):
    """Read and verify the same modal result bytes. [REF docs/source/components/inputs/output_contract.py.md]"""
    from hashlib import sha256
    from components.inputs.export_mirror import require_unlinked_export_path

    path = require_unlinked_export_path(path)
    run = path.parent.parent
    if case_manifest is None and modal_run_requires_manifest(run):
        case_manifest = inspect_case_manifest(run, expected_stage="MODAL")
        if path.parent.name != "02_RESULTS":
            raise ValueError("Saved modal result must be under the run's 02_RESULTS folder")
    expected = None
    if case_manifest is not None:
        if (not case_manifest["valid"]
                or case_manifest["solver_status"] != "COMPLETED_SOLVER_ONLY"):
            raise ValueError("Saved modal result requires a valid completed case manifest")
        expected = case_manifest.get("modal_result_sha256")
    content = path.read_bytes()
    if expected is not None and sha256(content).hexdigest() != expected.lower():
        raise ValueError("Saved modal result SHA-256 differs from its completed case manifest")
    data = json.loads(content.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Saved modal result must be a JSON object")
    return data, content


def inspect_case_manifest(run_dir, *, expected_stage=None):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Read-only structural check shared by every producing module.

    Reports missing/inconsistent evidence as issues. Never converts solver
    status into engineering compliance, and never modifies archived outputs.
    """
    from hashlib import sha256
    from components.inputs.export_mirror import is_linked_path

    raw_run=Path(run_dir).expanduser()
    # Inspect the unresolved path before .resolve() erases symlink evidence.
    # A linked ancestor can redirect an otherwise convincing case manifest.
    if any(is_linked_path(component) for component in (raw_run, *raw_run.parents)):
        return {"run":str(raw_run),"valid":False,
                "issues":["LINKED_CASE_MANIFEST_PATH"],
                "solver_status":"UNKNOWN","engineering_acceptance":"NOT_VERIFIED"}
    run=raw_run.resolve()
    path=run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json"
    issues=[]
    linked_input = is_linked_path(path.parent)
    if linked_input or is_linked_path(path):
        return {"run":str(run),"valid":False,
                "issues":["LINKED_CASE_MANIFEST_PATH"],
                "manifest_problem": ("SYMLINKED_RUN_INPUT_SOURCE_REFUSED" if linked_input
                                     else "SYMLINKED_RUN_MANIFEST_REFUSED"),
                "solver_status":"UNKNOWN","engineering_acceptance":"NOT_VERIFIED"}
    if not path.is_file():
        return {"run":str(run),"valid":False,"issues":["MISSING_CASE_MANIFEST"],
                "manifest_problem":"MISSING_CASE_MANIFEST",
                "solver_status":"UNKNOWN","engineering_acceptance":"NOT_VERIFIED"}
    try:
        content = path.read_bytes()
        data = _parse_case_manifest(content)
    except (OSError,ValueError,TypeError):
        return {"run":str(run),"valid":False,"issues":["UNREADABLE_CASE_MANIFEST"],
                "manifest_problem":"UNREADABLE_OR_INVALID_JSON",
                "solver_status":"UNKNOWN","engineering_acceptance":"NOT_VERIFIED"}
    manifest_problem = None
    if not isinstance(data, dict):
        manifest_problem = "NONOBJECT_CASE_MANIFEST"
        data = {}
    elif data.get("schema") != SCHEMA:
        manifest_problem = "UNKNOWN_MANIFEST_SCHEMA"
    if manifest_problem:
        issues.append("UNKNOWN_SCHEMA")
    solver_status = data.get("solver_status")
    if not isinstance(solver_status, str) or solver_status not in STATUSES:
        issues.append("INVALID_SOLVER_STATUS")
        solver_status = "UNKNOWN"
    if data.get("units") not in ("kN-m-s","kN-mm-s"):
        issues.append("UNDECLARED_MODEL_UNITS")
    for name in ("case_id","state","run_id"):
        try:
            value=data.get(name)
            if not isinstance(value,str) or safe_component(value)!=value:
                raise ValueError("Noncanonical or missing identifier")
        except ValueError:
            issues.append("INVALID_"+name.upper())
    run_layout = data.get("run_layout", "CASE_RUN")
    if run_layout not in ("CASE_RUN", "STATE_RUN"):
        issues.append("INVALID_RUN_LAYOUT")
    hierarchy = ("RUNS", data.get("state"))
    if run_layout != "STATE_RUN":
        hierarchy += (data.get("case_id"),)
    stage_depth = len(hierarchy)
    if tuple(run.parts[-stage_depth-1:-1]) != hierarchy:
        issues.append("RUN_DIRECTORY_IDENTITY_MISMATCH")
    if (run.name!=data.get("run_id")
            or (run_layout == "STATE_RUN" and not STATE_RUN_ID.fullmatch(run.name))):
        issues.append("RUN_ID_MISMATCH")
    # A readable manifest is not sufficient: its recorded stage must match
    # the directory physically containing the RUNS hierarchy even when the
    # caller omitted expected_stage. Reject a forged/misfiled stage identity.
    try:
        recorded_stage = canonical_stage_folder(data.get("stage"))
    except ValueError:
        issues.append("UNKNOWN_RECORDED_STAGE")
    else:
        if recorded_stage != data.get("stage"):
            issues.append("NONCANONICAL_RECORDED_STAGE")
        if len(run.parents) <= stage_depth or run.parents[stage_depth].name != recorded_stage:
            issues.append("RUN_STAGE_DIRECTORY_MISMATCH")
    if expected_stage is not None:
        if data.get("stage")!=canonical_stage_folder(expected_stage):
            issues.append("WRONG_STAGE")
    for field in ("model_sha256","source_edb_sha256","source_script_sha256"):
        value=data.get(field)
        if value is not None and (not isinstance(value,str)
                 or re.fullmatch("[a-fA-F0-9]{64}",value) is None):
            issues.append("INVALID_"+field.upper())
    modal_digest = data.get("modal_result_sha256")
    if "modal_result_sha256" in data and (
            data.get("stage") != "04_MODAL" or not isinstance(modal_digest, str)
            or re.fullmatch("[a-fA-F0-9]{64}", modal_digest) is None):
        issues.append("INVALID_MODAL_RESULT_SHA256")
    subfolders = _run_subfolders(data.get("stage"), run_layout)
    for folder in subfolders:
        sub=run/folder
        if not sub.is_dir() or is_linked_path(sub):
            issues.append("MISSING_"+folder)
    # New labels carry an exact full-name/hash proof rather than relying on
    # truncated directory names. Older manifests lacking these optional fields
    # remain readable without rewriting any historical run.
    compact_fields = ("case_label_mode", "original_case_id", "compact_source_basis")
    if any(field in data for field in compact_fields):
        mode = data.get("case_label_mode")
        original = data.get("original_case_id")
        basis = data.get("compact_source_basis")
        if not isinstance(original, str):
            issues.append("COMPACT_CASE_ID_MISMATCH")
        else:
            try:
                original = safe_component(original)
                if mode == "EXACT":
                    if original != data.get("case_id") or basis is not None:
                        issues.append("COMPACT_CASE_ID_MISMATCH")
                elif mode == "COMPACT_SOURCE_BOUND":
                    basis_field = {
                        "MODEL_SHA256": "model_sha256",
                        "SOURCE_EDB_SHA256": "source_edb_sha256",
                        "SOURCE_SCRIPT_SHA256": "source_script_sha256",
                    }.get(basis) if isinstance(basis, str) else None
                    stage_key = next(
                        (key for key, folder in ALL_STAGE_FOLDERS.items()
                         if folder == data.get("stage")), None)
                    source_digest = data.get(basis_field) if basis_field else None
                    if (not stage_key or not isinstance(source_digest, str)
                            or not re.fullmatch(r"[a-fA-F0-9]{64}", source_digest)
                            or len(original) <= 48
                            or compact_case_id(stage_key, original, source_digest)
                            != data.get("case_id")):
                        issues.append("COMPACT_CASE_ID_MISMATCH")
                else:
                    issues.append("COMPACT_CASE_ID_MISMATCH")
            except ValueError:
                issues.append("COMPACT_CASE_ID_MISMATCH")

    acceptance=data.get("structural_acceptance","NOT_VERIFIED")
    if acceptance not in ("NOT_VERIFIED","VERIFIED_BY_ENGINEERING_REVIEW"):
        issues.append("UNKNOWN_ACCEPTANCE_STATUS")
    if solver_status=="VERIFIED_ETABS_EQUIVALENCE":
        # No automated tool may certify a model from a manifest string alone.
        issues.append("MANUAL_ENGINEERING_CERTIFICATION_REQUIRED")
    return {"run":str(run),"valid":not issues,"issues":issues,
            "manifest_sha256":sha256(content).hexdigest(),
            "manifest_problem":manifest_problem,
            "stage":data.get("stage"),"state":data.get("state"),
            "case_id":data.get("case_id"),"run_id":data.get("run_id"),
            "case_label": data.get("original_case_id", data.get("case_id")) if not issues else data.get("case_id"),
            "run_layout":run_layout,"required_subfolders":subfolders,
            "solver_status":solver_status,
            "engineering_acceptance":acceptance,
            "model_sha256":data.get("model_sha256") if not issues else None,
            "modal_result_sha256":modal_digest if not issues else None,
            "model_sha256_recorded":bool(data.get("model_sha256")),
            "source_edb_sha256_recorded":bool(data.get("source_edb_sha256")),
            "source_script_sha256_recorded":bool(data.get("source_script_sha256")),
            "units":data.get("units")}



def prepare_history_run(model_script, stage, state, scope, *, model_length_unit):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Create one immutable analysis-run directory, preserving source units.

    This does NOT certify source motions, model readiness or a full-duration
    transient. Users' explicit external output paths are handled by callers.
    """
    import hashlib
    model=Path(model_script).expanduser().resolve(strict=True)
    if not model.is_file() or model.suffix.casefold()!=".py":
        raise ValueError("A real OpenSees model-builder Python file is required")
    method=str(stage).strip().upper()
    if method not in ("LTHA","NLTHA"):
        raise ValueError("History run must be LTHA or NLTHA")
    if model_length_unit not in ("m","mm"):
        raise ValueError("Model length unit must be explicitly m or mm")
    state=safe_component(state)
    if state.upper() not in ("ULS","SLS"):
        raise ValueError("One ULS or SLS stiffness source is required per history case")
    scope=safe_component(scope)
    # Short source-fingerprinted ID: retain the full model filename and digest
    # in HISTORY_INPUT_PROVENANCE instead of building a >120-char run folder.
    model_digest=hashlib.sha256(model.read_bytes()).hexdigest()
    role = {"LTHA": "linear_model_script", "NLTHA": "nonlinear_model_script"}[method]
    binding = assembled_builder_fingerprints(model, role) if model_length_unit == "m" else None
    if binding is not None and binding["source_script_sha256"] != model_digest:
        raise ValueError("History model builder changed while its inputs were bound")
    assembly_sha = binding["model_sha256"] if binding else None
    case_id=compact_case_id(method,scope,model_digest)
    export=export_root_for(model.parent)
    run=create_case_run(export,method,case_id,state=state,
                        source_script_sha256=model_digest,
                        model_sha256=assembly_sha,
                        units="kN-m-s" if model_length_unit=="m" else "kN-mm-s",
                        run_layout="STATE_RUN")
    atomic_json(run/"00_INPUT_SOURCE"/"HISTORY_INPUT_PROVENANCE.json",{
        "model_script":str(model),
        "model_script_sha256":model_digest,
        "assembled_model_sha256":assembly_sha,
        "model_config_sha256":binding["model_config_sha256"] if binding else None,
        "source_edb_sha256":None,
        "state":state,
        "method":method,
        "scope":scope,
        "model_length_unit":model_length_unit,
        "status":"GENERATED_ASSEMBLY_BOUND" if binding else "SOURCE_SCRIPT_FINGERPRINT_ONLY_NOT_NATIVE_VERIFIED",
    })
    return run


def record_case_status(run_dir, status, *, message=None):
    """[REF docs/source/components/inputs/output_contract.py.md]
    Update the existing case manifest without inventing validation or load data.
    """
    from hashlib import sha256

    status = str(status)
    if status not in STATUSES:
        raise ValueError("Unsupported solver status")
    requested = Path(run_dir).expanduser()
    run = requested.absolute()
    inspected = inspect_case_manifest(run)
    if not inspected["valid"]:
        raise ValueError("Refusing status update for invalid case manifest: " +
                         ", ".join(inspected["issues"]))
    relative_manifest = Path("00_INPUT_SOURCE", "CASE_MANIFEST.json")
    file = run / relative_manifest
    _refuse_linked_output_target(file)
    content = file.read_bytes()
    inspected_sha = inspected["manifest_sha256"]
    if sha256(content).hexdigest() != inspected_sha:
        raise ValueError("Case manifest changed after inspection: " + str(file))
    data = _parse_case_manifest(content)
    if data.get("schema") != SCHEMA:
        raise ValueError("Unknown case manifest schema")
    data["solver_status"] = status
    data["updated_utc"] = datetime.now(timezone.utc).isoformat()
    if message is not None:
        data["message"] = str(message)
    method = {canonical_stage_folder("LTHA"): "linear_model_script",
              canonical_stage_folder("NLTHA"): "nonlinear_model_script"}.get(data["stage"])
    if method and data.get("model_sha256") and status not in ("CREATED", "RUNNING"):
        provenance = run / "00_INPUT_SOURCE" / "HISTORY_INPUT_PROVENANCE.json"
        if provenance.is_file():
            _refuse_linked_output_target(provenance)
            source = _parse_case_manifest(provenance.read_bytes())
            if source.get("status") == "GENERATED_ASSEMBLY_BOUND":
                try:
                    binding = assembled_builder_fingerprints(source["model_script"], method)
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    binding = None
                if binding != {"model_sha256": source["assembled_model_sha256"],
                               "model_config_sha256": source["model_config_sha256"],
                               "source_script_sha256": source["model_script_sha256"]}:
                    data["model_sha256"] = None
                    data["studio_binding_status"] = "SOURCE_CHANGED_DURING_RUN"
    # Solver completion is explicitly not equivalence. This can only be
    # certified with externally reviewed source/physical comparison evidence.
    if status != "VERIFIED_ETABS_EQUIVALENCE":
        data["structural_acceptance"] = "NOT_VERIFIED"
    elif data.get("structural_acceptance") != "VERIFIED_BY_ENGINEERING_REVIEW":
        raise ValueError("A solver cannot self-certify ETABS equivalence")
    atomic_json(file, data, expected_sha256=inspected_sha)
    return requested / relative_manifest


def reserve_fresh_calibration_directory(destination, *, allowed_logs=()):
    """Reserve a calibration directory without replacing earlier evidence.
    [REF docs/source/components/inputs/output_contract.py.md]
    Only explicitly allowed regular, unlinked GUI logs may pre-exist.
    An exclusive marker prevents reuse even after a failed run.
    This is not a filesystem transaction or a lock against external swaps.
    """
    from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
    target = require_unlinked_export_path(destination)
    target.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(target)
    if any(p.name not in allowed_logs or is_linked_path(p) or not p.is_file()
           for p in target.iterdir()):
        raise FileExistsError("Calibration requires a fresh empty output directory: " + str(target))
    with (target / ".calibration_started").open("x", encoding="utf-8") as stream:
        stream.write("Reserved; final report identifies run status.\n")
    return target
