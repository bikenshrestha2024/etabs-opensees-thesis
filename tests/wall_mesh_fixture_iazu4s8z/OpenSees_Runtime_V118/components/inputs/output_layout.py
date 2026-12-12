"""Canonical stage paths for copy-only evidence snapshots.

This module never changes source models or moves live analysis files.  Existing
OpenSees_Analysis_Results paths stay valid until a separate writer/reader
migration passes all native engineering and compatibility checks.

REF docs/source/components/inputs/output_layout.py.md
"""
from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone

STAGE_FOLDERS = {
    "ETABS_EXPORT": "01_ETABS_EXPORT",
    "GRAVITY": "02_GRAVITY",
    "ESM": "03_ESM",
    "MODAL": "04_MODAL",
    "MRSM": "05_MRSM",
    "LTHA": "06_LINEAR_TIME_HISTORY",
    "NLTHA": "07_NONLINEAR_TIME_HISTORY",
}
# Auxiliary directories are first-class destinations, but they are not
# analysis stages; keep their existing names without renaming archived runs.
AUXILIARY_FOLDERS = {
    "MODEL": "02_MODEL",
    "ETABS_COMPARISONS": "08_ETABS_COMPARISONS",
    "SOFTWARE_DIAGNOSTICS": "09_SOFTWARE_DIAGNOSTICS",
    "UPLOAD_PACKAGES": "90_UPLOAD_PACKAGES",
}
# Legacy path names are readable aliases; never create them as new canonical stages.
LEGACY_STAGE_ALIASES = {
    "06_LINEAR_TH": "LTHA",
    "07_NONLINEAR_TH": "NLTHA",
}
ALL_STAGE_FOLDERS = {**STAGE_FOLDERS, **AUXILIARY_FOLDERS}
_LEGACY_ROOT = "opensees_analysis_results"
# Project-level supporting folders are owned by the same export root.
# Their descendants must never become new nested ETABS exports.
PROJECT_ROOT_FOLDERS = frozenset({"00_SOURCE_MANIFEST", "REVIEW_MAIN"})
_STAGE_DIRECTORY_NAMES = frozenset(
    name.casefold() for name in (*ALL_STAGE_FOLDERS.values(), *LEGACY_STAGE_ALIASES)
)
_LAYOUT_DIRECTORY_NAMES = _STAGE_DIRECTORY_NAMES | {
    _LEGACY_ROOT, *(name.casefold() for name in PROJECT_ROOT_FOLDERS)
}


def _output_boundary(source):
    """Find the owning layout directory for a resolved selection."""
    chain = (source, *source.parents)
    # Inside a stage's RUNS tree, even nested stage-like names belong to
    # the outer stage. State, case and artifact names can match aliases.
    for location in reversed(chain):
        if (location.name.casefold() == "runs"
                and location.parent.name.casefold() in _STAGE_DIRECTORY_NAMES):
            stage = location.parent
            chain = (stage, *stage.parents)
            break
    for location in chain:
        if location.name.casefold() == _LEGACY_ROOT:
            return location
    return next((location for location in chain
                 if location.name.casefold() in _LAYOUT_DIRECTORY_NAMES), None)


def export_root_for(source_path):
    """[REF docs/source/components/inputs/output_layout.py.md]\n    Infer existing ETABS export root from a legacy model/results path.

    Accepts a selected export root itself or a path nested beneath either
    OpenSees_Analysis_Results or a known stage folder. No directories are
    created and no solver/source files are modified.
    """
    source = Path(source_path).expanduser().resolve()
    boundary = _output_boundary(source)
    return boundary.parent if boundary is not None else source


def saved_project_v156_root(path):
    """Find the named historical snapshot containing a resolved path.

    [REF docs/source/components/inputs/output_layout.py.md]
    The reserved directory name also identifies copied snapshots and the
    centralized Excel archive. Return the outermost match or None.
    """
    resolved = Path(path).expanduser().resolve()
    return next((folder for folder in (*reversed(resolved.parents), resolved)
                 if folder.name.casefold() == "saved_project_v156"), None)



def canonical_stage_folder(stage):
    """[REF docs/source/components/inputs/output_layout.py.md]
    Resolve canonical key/name or supported legacy alias without creating dirs.
    """
    key = str(stage).strip().upper()
    if key in ALL_STAGE_FOLDERS:
        return ALL_STAGE_FOLDERS[key]
    if key in LEGACY_STAGE_ALIASES:
        return STAGE_FOLDERS[LEGACY_STAGE_ALIASES[key]]
    for value in ALL_STAGE_FOLDERS.values():
        if value.casefold() == key.casefold():
            return value
    raise ValueError("Unknown canonical output stage: " + str(stage))


def result_roots(source_path, *, stages=None, include_legacy=True):
    """[REF docs/source/components/inputs/output_layout.py.md]
    Read-only, de-duplicated roots for native result discovery.

    Only actual directories are returned. Never synthesize a result or mix
    case content with unrelated source EDBs; callers must validate identities.
    """
    source = Path(source_path).expanduser().resolve()
    root = export_root_for(source)
    keys = tuple(stages) if stages is not None else (
        "GRAVITY", "ESM", "MODAL", "MRSM", "LTHA", "NLTHA")
    candidates = []
    if include_legacy:
        candidates.append(root / "OpenSees_Analysis_Results")
    for key in keys:
        folder = canonical_stage_folder(key)
        candidates.append(root / folder)
        candidates.extend(root / alias for alias, stage in LEGACY_STAGE_ALIASES.items()
                          if STAGE_FOLDERS[stage] == folder)
    # A selected directory must not bypass the requested stage filter.
    # For example, a 03_ESM/REVIEW_SNAPSHOTS selection cannot become an
    # additional MRSM or MODAL source simply because it was selected in a GUI.
    # Legacy shared results are included only when explicitly permitted.
    if source != root and source.is_dir():
        relative=source.relative_to(root)
        first=relative.parts[0].casefold()
        permitted={canonical_stage_folder(key).casefold() for key in keys}
        permitted.update(
            alias.casefold() for alias, stage in LEGACY_STAGE_ALIASES.items()
            if STAGE_FOLDERS[stage].casefold() in permitted
        )
        if include_legacy:
            permitted.add(_LEGACY_ROOT)
        if first not in _LAYOUT_DIRECTORY_NAMES or first in permitted:
            candidates.append(source)
    found = []
    seen = set()
    for candidate in candidates:
        if not candidate.is_dir() or candidate.is_symlink():
            continue
        resolved = candidate.resolve()
        if any(parent in seen for parent in resolved.parents):
            continue
        # Discard an already selected child when a parent is added later.
        found = [p for p in found if resolved not in p.parents]
        seen = {p for p in seen if resolved not in p.parents}
        if resolved not in seen:
            found.append(resolved)
            seen.add(resolved)
    return tuple(found)



def owned_run_destination(export_dir, stage, case_id, *, selected=None):
    """Resolve a stage-owned output destination without creating directories.

    When a GUI selects the export root, a legacy shared results directory,
    or a *different* stage within the SAME export, do not write new solver
    results there. Resolve to <export>/<stage>/RUNS/<case-id>.
    A user-chosen external directory remains an explicit custom override.
    Existing paths already beneath the correct stage are preserved.
    [REF docs/source/components/inputs/output_layout.py.md]
    """
    from components.inputs.output_contract import safe_component
    source = Path(export_dir).expanduser()
    if any(x.is_symlink() for x in (source, *source.parents)):
        raise ValueError("Refusing linked source/export location")
    root = export_root_for(source).resolve()
    folder = canonical_stage_folder(stage)
    label = safe_component(case_id)
    destination = root / folder / "RUNS" / label
    selected_path = root if selected is None or not str(selected).strip() else (
        Path(selected).expanduser())
    if any(x.is_symlink() for x in (selected_path, *selected_path.parents)):
        raise ValueError("Refusing linked selected output location")
    target = selected_path.resolve()
    if target != root and root not in target.parents:
        # Explicit outside-folder override: never silently replace it.
        return target
    stage_root = root / folder
    if target != stage_root and stage_root in target.parents:
        return target
    if any(x.is_symlink() for x in (destination, *destination.parents)
           if x == root or root in x.parents):
        raise ValueError("Refusing linked output stage destination")
    return destination


def stage_review_owner(export_dir, selected_output, stage):
    """[REF docs/source/components/inputs/output_layout.py.md]
    Keep NEW review artefacts in their owning module, reading originals in place.

    If a GUI still points inside an export's legacy all-stage results or a
    different module, publish beneath <export>/<stage>. A correctly selected
    stage/run path remains case-local. Explicit locations outside this export
    remain explicit user overrides. No files are moved or folders created.
    """
    export_root = export_root_for(export_dir).resolve()
    selected = Path(selected_output).expanduser()
    for part in (selected, *selected.parents):
        if part.is_symlink():
            raise ValueError("Refusing symlinked review output location")
    selected = selected.resolve()
    stage_root = export_root / canonical_stage_folder(stage)
    if selected == stage_root or stage_root in selected.parents:
        return selected
    if selected == export_root or export_root in selected.parents:
        return stage_root
    return selected


def mrsm_review_selection(selected_output):
    """Resolve a selected MRSM run or its result folder to the same source.

    [REF docs/source/components/inputs/output_layout.py.md]
    Return the result directory and optional case manifest. Standalone
    historical result directories keep their existing scope.
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    selected = require_unlinked_export_path(selected_output).resolve()
    run = selected.parent if selected.name == '02_RESULTS' else selected
    manifest = require_unlinked_export_path(run / '00_INPUT_SOURCE' / 'CASE_MANIFEST.json')
    if manifest.is_file():
        return require_unlinked_export_path(run / '02_RESULTS'), manifest
    return selected, None


def review_snapshots_for(source_path, stage):
    """[REF docs/source/components/inputs/output_layout.py.md]\n    Return the single canonical copy-only review parent for a known stage."""
    key = str(stage).upper()
    if key not in STAGE_FOLDERS:
        raise ValueError("Unknown thesis analysis stage: " + str(stage))
    return export_root_for(source_path) / STAGE_FOLDERS[key] / "REVIEW_SNAPSHOTS"


def canonical_gravity_run_root(selected_output):
    """[REF docs/source/components/inputs/output_layout.py.md]
    Redirect a *new* gravity write away from legacy all-stage results.

    Only paths under a named `OpenSees_Analysis_Results` are remapped.
    Already canonical or explicitly user-selected external paths are preserved.
    This does NOT relocate existing results or edit their embedded links.
    """
    selected = Path(selected_output).expanduser().resolve()
    legacy = _output_boundary(selected)
    if legacy is None or legacy.name.casefold() != _LEGACY_ROOT:
        return selected
    relative = selected.relative_to(legacy)
    case_name = relative.parts[0] if relative.parts else "GENERAL"
    # Preserve model/state scope without nesting arbitrary legacy subfolders.
    if case_name in (".", "..") or not case_name:
        raise ValueError("Invalid gravity case folder")
    return legacy.parent / STAGE_FOLDERS["GRAVITY"] / "RUNS" / case_name


def write_stage_index(export_dir):
    """[REF docs/source/components/inputs/output_layout.py.md]\n    Atomically publish a navigation index; never infer engineering pass.

    Create the ETABS manifest directory for this index. Inventory existing
    output directories without reading their payloads or treating folder
    presence as executed or validated analysis.
    """
    from components.inputs.export_mirror import (
        MIRROR_CATEGORY_FOLDERS, is_linked_path, require_unlinked_export_path,
    )
    from components.inputs.output_contract import atomic_json

    try:
        selected = require_unlinked_export_path(export_dir)
    except ValueError as exc:
        raise ValueError("Refusing stage index for linked export root") from exc
    root = selected.resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    output = root / STAGE_FOLDERS["ETABS_EXPORT"] / "00_MANIFEST" / "analysis_stage_index.json"
    require_unlinked_export_path(output)
    # Include the index's own directory in the first published inventory.
    output.parent.mkdir(parents=True, exist_ok=True)

    def navigation(location, *, etabs_export=False):
        section_names = ("00_INDEXES", "01_LOGS", "02_RESULTS", "03_EXCEL", "04_FIGURES",
                         "05_COMPARISONS", "06_REVIEW", "07_EXPORT_ZIP", "RUNS", "STATUS",
                         "REVIEW_SNAPSHOTS", "COMPARISONS")
        if etabs_export:
            section_names += ("00_MANIFEST", *MIRROR_CATEGORY_FOLDERS.values())
        sections = {} if is_linked_path(location) else {
            name: location / name for name in section_names
            if not is_linked_path(location / name) and (location / name).is_dir()
        }
        if "00_MANIFEST" in sections:
            audits = sections["00_MANIFEST"] / "FOLDER_AUDITS"
            if not is_linked_path(audits) and audits.is_dir():
                sections["FOLDER_AUDITS"] = audits
        indicators = sorted(p.relative_to(root).as_posix()
                            for name in ("00_INDEXES", "07_EXPORT_ZIP", "REVIEW_SNAPSHOTS")
                            if name in sections for p in sections[name].glob("LATEST_*.*")
                            if p.suffix.lower() in (".txt", ".json") and p.is_file() and not is_linked_path(p))
        return {"output_folders": {name: path.relative_to(root).as_posix() for name, path in sections.items()},
                "latest_indicators": indicators}

    stages = []
    for name, folder in STAGE_FOLDERS.items():
        location = root / folder
        snapshot_root = location / "REVIEW_SNAPSHOTS"
        snapshot_safe = (location.is_dir() and not is_linked_path(location)
                         and snapshot_root.is_dir() and not is_linked_path(snapshot_root))
        snapshots = (sorted(p.name for p in snapshot_root.iterdir()
                            if p.is_dir() and not is_linked_path(p))
                     if snapshot_safe else [])
        latest = snapshot_root / "LATEST_ORGANIZED_RESULT.txt"
        if name == "ESM":
            latest_esm = snapshot_root / "LATEST_ESM_COMBINED_EXPORT.txt"
            # A linked ESM-specific pointer must not suppress a valid
            # general latest pointer in the published navigation index.
            if latest_esm.is_file() and not is_linked_path(latest_esm):
                latest = latest_esm
        stages.append({
            "stage": name, "folder": folder,
            "present": location.is_dir() and not is_linked_path(location),
            "symlink_refused": is_linked_path(location) or is_linked_path(snapshot_root),
            "review_snapshot_count": len(snapshots),
            "latest_review_folder": (
                (Path(folder) / "REVIEW_SNAPSHOTS" / snapshots[-1]).as_posix()
                if snapshots else None
            ),
            "latest_pointer": (
                (Path(folder) / "REVIEW_SNAPSHOTS" / latest.name).as_posix()
                if snapshot_safe and latest.is_file() and not is_linked_path(latest)
                else None
            ),
            "engineering_status": "NOT_ASSESSED_BY_FILE_INDEX",
            **navigation(location, etabs_export=name == "ETABS_EXPORT"),
        })
    auxiliary_stages = [
        {
            "stage": name,
            "folder": folder,
            "present": (root / folder).is_dir() and not is_linked_path(root / folder),
            "symlink_refused": is_linked_path(root / folder),
            "engineering_status": "NOT_ASSESSED_BY_FILE_INDEX",
            **navigation(root / folder),
        }
        for name, folder in AUXILIARY_FOLDERS.items()
    ]
    manifest = {
        "schema": "THESIS_STAGE_INDEX_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "FILE_NAVIGATION_ONLY_NOT_SOLVER_OR_CODE_VALIDATION",
        "legacy_analysis_results_present": (
            (root / "OpenSees_Analysis_Results").is_dir()
            and not is_linked_path(root / "OpenSees_Analysis_Results")),
        "legacy_analysis_results_link_refused": (
            is_linked_path(root / "OpenSees_Analysis_Results")),
        "stages": stages,
        "auxiliary_stages": auxiliary_stages,
    }
    require_unlinked_export_path(output)
    return atomic_json(output, manifest)


def existing_export_root(selected):
    """Resolve an existing unlinked export for organizer, auditor and GUI.
    [REF docs/source/components/inputs/output_layout.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    path = require_unlinked_export_path(selected)
    if not path.is_dir():
        raise NotADirectoryError(path)
    return export_root_for(path)


def material_lab_destination(selected, module_id, *, repository_root):
    """Return a diagnostics-only material-laboratory parent without writing.
    [REF docs/source/components/inputs/output_layout.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.shared.workflow_registry import OPERATIONS
    allowed = {op.module_id for op in OPERATIONS if 6 <= op.display_number <= 9}
    if module_id not in allowed:
        raise ValueError("Unknown material-laboratory workflow: " + str(module_id))
    root = existing_export_root(selected if selected else repository_root)
    destination = owned_run_destination(root, "SOFTWARE_DIAGNOSTICS", "MATERIAL_LAB") / module_id
    return require_unlinked_export_path(destination)
