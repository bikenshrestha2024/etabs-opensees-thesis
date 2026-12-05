"""Read-only structural audit of ETABS export and analysis-stage organization.

Engineering scope: file navigation, reproducible evidence inventory and SHA checks
for existing categorized copies. Does not infer solver convergence or NBC acceptance.
No source EDB is opened; eligible workbook bytes may be hashed for mirror
identity only. No source file is edited, moved, uploaded or deleted.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from components.inputs.export_mirror import (
    classification, _digest, require_unlinked_export_path,
    is_linked_path, eligible_export_artifact,
)
from components.inputs.output_layout import ALL_STAGE_FOLDERS, STAGE_FOLDERS, AUXILIARY_FOLDERS, export_root_for

STAGE_NAMES = set(STAGE_FOLDERS.values())
KNOWN_PROJECT_FOLDERS = (STAGE_NAMES | set(AUXILIARY_FOLDERS.values())
                         | {"00_SOURCE_MANIFEST", "REVIEW_MAIN"})
LEGACY_COMPAT_FOLDERS = {"OpenSees_Analysis_Results", "06_LINEAR_TH", "07_NONLINEAR_TH"}
IGNORED_SOURCE_SUFFIXES = (".processing.json", ".processing.log", ".tmp", ".partial")
STAGE_HINTS = {
    "02_GRAVITY": ("gravity", "support", "reaction", "joint_overlap"),
    "03_ESM": ("esm", "equivalent_static"),
    "04_MODAL": ("modal", "eigen"),
    "05_MRSM": ("mrsm", "response_spectrum", "cqc"),
    "06_LINEAR_TIME_HISTORY": ("linear_time_history", "linear_th", "ltha"),
    "07_NONLINEAR_TIME_HISTORY": ("nonlinear_time_history", "nonlinear_th", "nltha"),
}


def _long_case_directories(root, refused):
    """List only immediate RUNS/<state>/<case> directory metadata.

    Never traverse a source EDB/Excel file, symlink or solver result tree.
    The 220-character threshold is an advisory Windows path budget, not a
    fixed OS prohibition; existing long case folders remain unchanged.
    """
    found=[]
    selected=(root/"OpenSees_Analysis_Results")
    parents=[(key,root/folder/"RUNS") for key,folder in ALL_STAGE_FOLDERS.items()]
    parents.append(("LEGACY",selected))
    for stage,runs in parents:
        # A stage symlink can hide above the RUNS component. Do not follow
        # it merely because the child RUNS path itself is not a symlink.
        if stage != "LEGACY" and is_linked_path(runs.parent):
            refused.add(runs.parent.relative_to(root).as_posix())
            continue
        if is_linked_path(runs):
            refused.add(runs.relative_to(root).as_posix())
            continue
        if not runs.is_dir():
            continue

        def iter_cases():
            if stage == "LEGACY":
                yield from runs.iterdir()
                return
            for state in runs.iterdir():
                if is_linked_path(state):
                    refused.add(state.relative_to(root).as_posix())
                elif state.is_dir():
                    yield from state.iterdir()

        # Stream candidates and sort only the retained findings at the end.
        for case in iter_cases():
            if is_linked_path(case):
                refused.add(case.relative_to(root).as_posix())
                continue
            if not case.is_dir():
                continue
            component_chars=len(case.name)
            full_chars=len(str(case))
            if component_chars<=48 and full_chars<=220:
                continue
            found.append({
                "stage":stage,
                "case_name":case.name,
                "path":case.relative_to(root).as_posix(),
                "case_component_length":component_chars,
                "path_length":full_chars,
                "reason":("LONG_CASE_LABEL" if component_chars>48
                          else "WINDOWS_PATH_BUDGET_REVIEW"),
                "status":"REVIEW_ONLY_NO_FILES_CHANGED",
            })
    return sorted(found,key=lambda x:(x["stage"],x["path"]))


def audit_export_structure(export_dir, *, verify_copies=True):
    """[REF docs/source/components/inputs/folder_audit.py.md]\n    Check stage ownership, uncategorized export files and stale mirror copies.

    Reads directory metadata and hashes original/copy pairs only when both
    exist and verify_copies is true. Source paths are recorded as local diagnostic data:
    do not commit a report generated against a confidential project export.
    """
    selected = require_unlinked_export_path(export_dir)
    if not selected.is_dir():
        raise NotADirectoryError(selected)
    root = export_root_for(selected)
    mirror = root / STAGE_FOLDERS["ETABS_EXPORT"]
    root_files = []
    missing_mirrors = []
    conflicting_mirrors = []
    unsafe_mirror_paths = []
    excluded_sidecars = []
    source_evidence = []
    hash_checked = 0
    metadata_conflicts = 0
    verified_matches = 0
    unreadable_pairs = []
    linked_paths = set()
    root_entries = sorted(root.iterdir(), key=lambda x: x.name.casefold())
    legacy_analysis = root / "OpenSees_Analysis_Results"
    for p in root_entries:
        if is_linked_path(p):
            linked_paths.add(p.name)
            continue
        if not p.is_file():
            continue
        name_lower = p.name.casefold()
        if name_lower.endswith(IGNORED_SOURCE_SUFFIXES):
            excluded_sidecars.append(p.name)
            continue
        root_files.append(p.name)
        if not eligible_export_artifact(p):
            continue
        category = classification(p.name)
        expected = mirror / category / p.name
        source_evidence.append({"file": p.name, "category": category,
                                "mirror": expected.relative_to(root).as_posix()})
        if is_linked_path(mirror) or is_linked_path(expected.parent) or is_linked_path(expected):
            unsafe_mirror_paths.append(expected.relative_to(root).as_posix())
            continue
        if not expected.is_file():
            blocked_parent = next(
                (parent for parent in (mirror, expected.parent)
                 if parent.exists() and not parent.is_dir()),
                None,
            )
            if blocked_parent or expected.exists():
                metadata_conflicts += 1
                conflicting_mirrors.append({
                    "source": p.name,
                    "copy": expected.relative_to(root).as_posix(),
                    "reason": ("MIRROR_PARENT_NOT_DIRECTORY" if blocked_parent
                               else "MIRROR_DESTINATION_NOT_FILE"),
                })
            else:
                missing_mirrors.append(p.name)
        elif verify_copies:
            pair = {"source": p.name, "copy": expected.relative_to(root).as_posix()}
            try:
                require_unlinked_export_path(p)
                require_unlinked_export_path(expected)
                if p.samefile(expected) or p.stat().st_size != expected.stat().st_size:
                    metadata_conflicts += 1
                    conflicting_mirrors.append(pair)
                    continue
                source_digest = _digest(p)
                copy_digest = _digest(expected)
                hash_checked += 1
                if source_digest != copy_digest:
                    conflicting_mirrors.append(pair)
                else:
                    verified_matches += 1
            except (OSError, ValueError) as exc:
                # A failed read is not a match, and must not erase other findings.
                unreadable_pairs.append({**pair, "error_type": type(exc).__name__})
    stage_details = {}
    loose_stage_files = []
    symlinked_stages = []
    for key, stage_name in {**STAGE_FOLDERS, **AUXILIARY_FOLDERS}.items():
        stage = root / stage_name
        if is_linked_path(stage):
            symlinked_stages.append(stage_name)
        usable = stage.is_dir() and not is_linked_path(stage)
        entries = list(stage.iterdir()) if usable else []
        loose = sorted(p.name for p in entries
                       if p.is_file() and not is_linked_path(p))
        if loose:
            loose_stage_files.append({"stage": key, "directory": stage_name,
                                      "files": loose, "count": len(loose)})
        stage_details[key] = {
            "path": stage_name,
            "exists": usable,
            "symlink_refused": is_linked_path(stage),
            "subfolders": sorted(p.name for p in entries
                                 if p.is_dir() and not is_linked_path(p)),
            "loose_files": loose,
            "engineering_status": "NOT_CHECKED_BY_FOLDER_AUDIT",
        }
    legacy_cases = []
    # A legacy result tree must not be traversed through a symbolic link.
    # Unlike canonical stage roots this directory is not enumerated above,
    # so report its redirected state as a separate filesystem finding.
    linked_legacy_analysis = is_linked_path(legacy_analysis)
    if legacy_analysis.is_dir() and not linked_legacy_analysis:
        legacy_cases = sorted(p.name for p in legacy_analysis.iterdir()
                              if p.is_dir() and not is_linked_path(p))
    unexpected_folders = sorted(p.name for p in root_entries
                                if p.is_dir() and not is_linked_path(p)
                                and p.name not in KNOWN_PROJECT_FOLDERS
                                and p.name not in LEGACY_COMPAT_FOLDERS)
    long_case_directories = _long_case_directories(root, linked_paths)
    findings = []
    if linked_paths:
        findings.append({"id": "LINKED_INVENTORY_PATHS_REFUSED", "severity": "BLOCKED",
                         "count": len(linked_paths),
                         "action": "Linked paths were not traversed; review local path ownership."})
    if unreadable_pairs:
        findings.append({"id": "EXPORT_MIRROR_PAIR_UNREADABLE", "severity": "BLOCKED",
                         "count": len(unreadable_pairs),
                         "action": "Resolve inaccessible or changed paths before asserting copy identity."})
    if not verify_copies:
        findings.append({"id": "EXPORT_MIRROR_HASH_CHECK_SKIPPED",
                         "severity": "REVIEW", "count": 1,
                         "action": "Names and presence only; rerun without --skip-hash to compare source and copy bytes."})
    if long_case_directories:
        findings.append({"id":"LONG_CASE_DIRECTORY_NAMES",
                         "severity":"ORGANIZATION",
                         "count":len(long_case_directories),
                         "action":"Prefer the source-hashed compact new-run naming contract. Keep existing long case directories intact until writers and readers are migrated together."})
    if unsafe_mirror_paths:
        findings.append({"id":"UNSAFE_EXPORT_MIRROR_LINK",
                         "severity":"BLOCKED",
                         "count":len(unsafe_mirror_paths),
                         "action":"Refuse to read SHA or compare files through linked mirror paths; inspect locally."})
    if symlinked_stages:
        findings.append({"id": "SYMLINKED_CANONICAL_STAGE_BLOCKED",
                         "severity": "BLOCKED",
                         "count": len(symlinked_stages),
                         "action": "Canonical stages must be real local directories. Do not traverse or write through stage symlinks."})
    if missing_mirrors:
        findings.append({"id": "EXPORT_MIRROR_INCOMPLETE",
                         "severity": "ORGANIZATION",
                         "count": len(missing_mirrors),
                         "action": "Run 03_ORGANIZE_ETABS_EXPORT.py to make SHA-verified copies. Do not move active source files."})
    if conflicting_mirrors:
        findings.append({"id": "EXPORT_MIRROR_HASH_MISMATCH",
                         "severity": "BLOCKED",
                         "count": len(conflicting_mirrors),
                         "action": "Compare original and existing categorized files; do not silently overwrite."})
    if linked_legacy_analysis:
        findings.append({"id": "SYMLINKED_LEGACY_ANALYSIS_ROOT_BLOCKED",
                         "severity": "BLOCKED",
                         "count": 1,
                         "action": "Refuse legacy result inventory through a linked root; inspect target only with explicit authorization."})
    if legacy_cases:
        findings.append({"id": "LEGACY_ANALYSIS_ROOT_PRESENT",
                         "severity": "COMPATIBILITY",
                         "count": len(legacy_cases),
                         "action": "Keep historical runs readable. Migrate each producer and reader together; do not bulk move results."})
    if loose_stage_files:
        findings.append({"id": "LOOSE_STAGE_OUTPUTS",
                         "severity": "ORGANIZATION",
                         "count": sum(item["count"] for item in loose_stage_files),
                         "action": "New writers should use per-case RUNS/EXCEL/JSON/LOGS/PLOTS/ZIP subfolders. Existing files are inventoried only; do not relocate without updating consumers and provenance."})
    if unexpected_folders:
        findings.append({"id": "UNREGISTERED_ROOT_DIRECTORIES",
                         "severity": "REVIEW",
                         "count": len(unexpected_folders),
                         "action": "Inspect unregistered root directories before categorization. Do not assume their contents can be safely moved."})
    if root_files:
        findings.append({"id": "FLAT_SOURCE_FILES_RETAINED",
                         "severity": "COMPATIBILITY",
                         "count": len(root_files),
                         "action": "Active export readers still depend on flat paths; categorized mirrors do not replace them."})
    return {
        "schema": "THESIS_FOLDER_AUDIT_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "selected_export": str(root),
        "status": "FOLDER_NAVIGATION_AND_COPY_CHECK_ONLY_NOT_ENGINEERING_VALIDATION",
        "mirror_hash_verification_requested": bool(verify_copies),
        "mirror_pairs_hash_checked": hash_checked,
        "mirror_pairs_sha256_matched": verified_matches,
        "mirror_pairs_metadata_conflict": metadata_conflicts,
        "unreadable_mirror_pairs": unreadable_pairs,
        "linked_inventory_paths_refused": sorted(linked_paths),
        "files_in_export_root": root_files,
        "excluded_processing_sidecars": excluded_sidecars,
        "eligible_source_artifacts": source_evidence,
        "missing_categorized_copies": missing_mirrors,
        "conflicting_categorized_copies": conflicting_mirrors,
        "unsafe_mirror_paths": unsafe_mirror_paths,
        "legacy_analysis_case_folders": legacy_cases,
        "symlinked_legacy_analysis_root": linked_legacy_analysis,
        "unexpected_top_level_folders": unexpected_folders,
        "long_case_directories": long_case_directories,
        "stages": stage_details,
        "loose_stage_outputs": loose_stage_files,
        "symlinked_stage_directories": symlinked_stages,
        "findings": findings,
    }


def write_folder_audit(export_dir, *, verify_copies=True):
    """[REF docs/source/components/inputs/folder_audit.py.md]\n    Write one local immutable-ish dated audit under 01_ETABS_EXPORT/00_MANIFEST.

    Only an audit output is created. Existing audit files aren't overwritten.
    """
    report = audit_export_structure(export_dir, verify_copies=verify_copies)
    root = Path(report["selected_export"])
    stage_root = root / "01_ETABS_EXPORT"
    manifest_root = stage_root / "00_MANIFEST"
    folder = manifest_root / "FOLDER_AUDITS"
    try:
        require_unlinked_export_path(folder)
    except ValueError as exc:
        raise ValueError("Refusing folder audit write through linked output directories") from exc
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    json_path = folder / ("Folder_Audit_" + stamp + ".json")
    md_path = folder / ("Folder_Audit_" + stamp + ".md")
    for destination in (json_path, md_path):
        if destination.exists() or is_linked_path(destination):
            raise FileExistsError("Existing folder audit retained: " + str(destination))
    json_text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    lines = [
        "# ETABS → OpenSees export folder audit",
        "", "Status: **File structure only — not structural validation**",
        "", "## Source and compatibility",
        f"- Export root: `{root}`",
        f"- Flat root files: {len(report['files_in_export_root'])}",
        f"- Missing categorized copies: {len(report['missing_categorized_copies'])}",
        f"- Mirror SHA-256 checks requested: {report['mirror_hash_verification_requested']}",
        f"- Source/copy pairs SHA-256 checked: {report['mirror_pairs_hash_checked']}",
        f"- Source/copy pairs SHA-256 matched: {report['mirror_pairs_sha256_matched']}",
        f"- Metadata-only conflicts: {report['mirror_pairs_metadata_conflict']}",
        f"- Unreadable mirror pairs: {len(report['unreadable_mirror_pairs'])}",
        f"- Linked inventory paths refused: {len(report['linked_inventory_paths_refused'])}",
        f"- Mirror conflicts: {len(report['conflicting_categorized_copies'])}",
        f"- Unsafe mirror symlinks refused: {len(report['unsafe_mirror_paths'])}",
        f"- Processing sidecars excluded: {len(report['excluded_processing_sidecars'])}",
        f"- Legacy analysis case directories: {len(report['legacy_analysis_case_folders'])}",
        f"- Registered stage/auxiliary directories: {len(report['stages'])}",
        f"- Loose files at stage roots: {sum(item['count'] for item in report['loose_stage_outputs'])}",
        f"- Unregistered top-level directories: {len(report['unexpected_top_level_folders'])}",
        f"- Long/Windows-path-budget case directories (review only): {len(report['long_case_directories'])}",
        f"- Refused symlinked stage directories: {len(report['symlinked_stage_directories'])}",
        "", "## Canonical stages", "",
        "| Stage | Directory present | Subfolders | Loose files |",
        "|---|---|---:|---:|",
    ]
    for key, info in report["stages"].items():
        lines.append(f"| {key} | {info['exists']} | {len(info['subfolders'])} | {len(info['loose_files'])} |")
    lines.extend(["", "## Findings", ""])
    lines.extend(f"- **{finding['id']}** ({finding['severity']}): {finding['action']}"
                 for finding in report["findings"])
    lines.extend(["", "No findings does not imply acceptable ETABS/OpenSees equivalence.",
                  "See sibling JSON for exact filenames, copy conflicts and stage inventory."])
    # Exclusive creation protects old reports; not a multi-file transaction.
    require_unlinked_export_path(folder)
    with json_path.open("x", encoding="utf-8", errors="strict") as stream:
        stream.write(json_text)
    with md_path.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")
    return json_path, md_path
