# -*- coding: utf-8 -*-
"""Local, privacy-conscious review exports and Tk text scrolling.

No network calls. Original solver outputs remain untouched. ZIP files are
review evidence, not engineering acceptance; input earthquake files outside
the run directory are NOT copied automatically.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from datetime import datetime
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from components.shared.timing import timed_operation


_HISTORY_LAYOUT = {"linear": ("Linear", "LTHA"), "nonlinear": ("Nonlinear", "NLTHA")}
_REVIEW_FOLDERS = {"review_zips", "07_export_zip", "zip_exports", "review_snapshots",
                   "organized_results", "seismic_review_packages", "00_processing_metadata"}


def _history_case_root(folder, stage):
    """Find the manifest-backed owner without interpreting its solver status."""
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_layout import canonical_stage_folder

    expected = canonical_stage_folder(stage)
    for run in (folder, *folder.parents):
        manifest = require_unlinked_export_path(run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json")
        if manifest.is_file():
            data = json.loads(manifest.read_text(encoding="utf-8-sig"))
            if (not isinstance(data, dict)
                    or canonical_stage_folder(data.get("stage")) != expected):
                raise ValueError(f"Selected run does not belong to {expected}: {run}")
            return run
    return None


def attach_text_scrollbar(parent, text):
    """Pack a Text widget and its vertical/horizontal scrollbar in a shared frame.

    text must have parent as its Tk master. The GUI/event loop owns all widgets.
    [REF components/ui/history_results.py] GUI scroll interaction convention.
    """
    from tkinter import ttk
    text.configure(wrap="none")
    yscroll = ttk.Scrollbar(parent, orient="vertical", command=text.yview)
    xscroll = ttk.Scrollbar(parent, orient="horizontal", command=text.xview)
    text.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)
    text.grid(row=0, column=0, sticky="nsew")
    yscroll.grid(row=0, column=1, sticky="ns")
    xscroll.grid(row=1, column=0, sticky="ew")
    return yscroll, xscroll


def choose_history_run_folder(folder, analysis):
    """Choose newest run containing a matching config, log or summary.

    Args:
        folder: Existing local analysis-results root.
        analysis: "linear" or "nonlinear".

    Returns:
        The matching canonical run, or the legacy directory owning the latest marker.

    References:
        [REF docs/review/20261111_HISTORY_GUI_SECURITY_AND_PHYSICS.md]
        [REF docs/source/components/ui/history_review_tools.py.md]

    Limitations:
        Folder selection only; not a completed-history acceptance check.
        Keep traversal and timestamp tie order. Do not automatically archive
        unrelated Gravity/ESM/MRSM folders from the common results root.
        Metadata of unrelated names need not be accessible.
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    root = require_unlinked_export_path(folder).resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    module, stage = _HISTORY_LAYOUT[analysis]
    owner = _history_case_root(root, stage)
    if owner is not None:
        return owner
    candidates = [
        p for p in root.rglob("*")
        # Reject unrelated names before filesystem metadata queries.
        if module + "_Time_History_" in p.name
        and (p.name.endswith(".log") or p.name.endswith(".json"))
        and any(token in p.name for token in ("RunConfig", "Run_V", "Summary"))
        and not any(part.casefold() in _REVIEW_FOLDERS for part in p.relative_to(root).parts)
        and p.is_file() and not p.is_symlink()
    ]
    if not candidates:
        raise FileNotFoundError(
            "No matching " + module + " Time History run found below " + str(root)
            + ". Run or select the correct analysis output first.")
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    selected = require_unlinked_export_path(candidates[0].parent)
    return _history_case_root(selected, stage) or selected


def _category(path):
    suffix = path.suffix.lower()
    name = path.name.lower()
    if suffix == ".log" or "error" in name or "timing" in name:
        return "Logs"
    if any(token in name for token in ("runconfig", "input_record", "source_provenance")):
        return "Inputs"
    if suffix in {".png", ".jpg", ".jpeg", ".svg"}:
        return "Plots"
    if suffix == ".pdf":
        return "Reports"
    if suffix in {".csv", ".xlsx", ".xls", ".tsv"}:
        return "Tables"
    return "Analysis"


def saved_history_workbook(summary_path):
    """Find the exact workbook for a selected summary without scanning other runs.

    [REF docs/source/components/ui/history_review_tools.py.md]
    Prefer the owning run's 03_EXCEL and check the publication digest when
    the summary records it. Historical flat exports may keep the workbook
    next to the summary.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.shared.file_hashing import sha256_file

    summary = require_unlinked_export_path(summary_path)
    marker = "_Time_History_Summary"
    stage = next((stage for module, stage in _HISTORY_LAYOUT.values()
                  if f"{module}{marker}" in summary.stem), None)
    if stage is None or summary.suffix.lower() != ".json" or not summary.is_file():
        return None
    publication = None
    report = json.loads(summary.read_text(encoding="utf-8-sig"))
    if isinstance(report, dict) and "workbook_publication" in report:
        publication = report["workbook_publication"]
        if not isinstance(publication, dict) or publication.get("status") != "PUBLISHED":
            raise ValueError("The Excel report for this summary was not published.")
    workbook_name = summary.stem.replace(marker, "_Time_History", 1) + ".xlsx"
    owner = _history_case_root(summary.parent, stage)
    folders = (owner / "03_EXCEL", summary.parent) if owner is not None else (summary.parent,)
    mismatched = False
    for folder in folders:
        workbook = require_unlinked_export_path(folder / workbook_name)
        if workbook.is_file():
            if publication is not None and sha256_file(workbook) != publication.get("sha256"):
                mismatched = True
                continue
            return workbook
    if mismatched:
        raise ValueError("The saved file does not match the workbook published for this summary.")
    return None


def export_review_zip(output_dir, analysis, *, max_file_bytes=512 * 1024 * 1024):
    """Archive existing local run evidence, not source models or external records.

    Archive path: <run>/07_EXPORT_ZIP/<analysis>_<timestamp>.zip.
    Excludes symbolic links, existing archives, hidden files, generated ZIPs,
    and unusually large files. Manifest records exclusions, file SHA256 and
    explicit diagnostic/non-acceptance status. No original file is moved.
    [REF engineering/rules/PROVENANCE.md] Immutable source evidence and hashes.
    """
    from components.inputs.export_mirror import require_unlinked_export_path

    root = require_unlinked_export_path(output_dir).resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    module, stage = _HISTORY_LAYOUT[analysis]
    root = _history_case_root(root, stage) or root
    return _publish_history_zip(root, module + "_Time_History", max_file_bytes)


@timed_operation("History review ZIP export", "output_dir")
def _publish_history_zip(output_dir, analysis, max_file_bytes):
    from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
    from components.inputs.output_contract import stage_new_report_bundle
    from components.inputs.review_zip_paths import ensure_review_zip_directory
    from components.shared.file_hashing import sha256_file

    root = output_dir
    target_dir = ensure_review_zip_directory(root)
    dest = target_dir / (analysis + "_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".zip")
    manifest = {
        "schema": "history-review-evidence-v1", "analysis": analysis,
        "status": "REVIEW_EVIDENCE_NOT_ENGINEERING_ACCEPTANCE",
        "source_directory": str(root),
        "warning": "May contain local paths, coordinates and engineering data. Review before sharing publicly. Ground motions outside source directory are not included.",
        "files": [], "excluded": [],
    }
    manifest_name = "REVIEW_EVIDENCE_MANIFEST.json"
    staged_name = "review.zip"
    with stage_new_report_bundle(target_dir, (dest.name,),
                                 staging_filenames=(staged_name,)) as (_, staged):
        pending = staged / staged_name
        with ZipFile(pending, "x", compression=ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
            for path in sorted(root.rglob("*")):
                relative = path.relative_to(root)
                if any(part.startswith(".") or part.casefold() in _REVIEW_FOLDERS
                       for part in relative.parts):
                    continue
                if is_linked_path(path) or not path.is_file():
                    continue
                require_unlinked_export_path(path)
                rel = relative.as_posix()
                if path.suffix.lower() in {".zip", ".rar", ".7z", ".edb", ".p12", ".pem", ".key", ".env"}:
                    manifest["excluded"].append({"file": rel, "reason": "archive/model/credential file excluded"})
                    continue
                size = path.stat().st_size
                if size > max_file_bytes:
                    manifest["excluded"].append({"file": rel, "reason": "size limit", "bytes": size})
                    continue
                digest = sha256_file(path)
                arcname = analysis + "/" + _category(path) + "/" + rel
                archive.write(path, arcname=arcname)
                manifest["files"].append({"path": rel, "archive_path": arcname,
                                           "bytes": size, "sha256": digest})
            encoded = json.dumps(manifest, indent=2).encode("utf-8")
            archive.writestr(manifest_name, encoded)
        with ZipFile(pending) as archive:
            names = archive.namelist()
            expected = {manifest_name, *(entry["archive_path"] for entry in manifest["files"])}
            if len(names) != len(expected) or set(names) != expected:
                raise OSError("History ZIP members do not match the evidence manifest")
            if archive.read(manifest_name) != encoded:
                raise OSError("History ZIP manifest verification failed")
            for entry in manifest["files"]:
                member = archive.getinfo(entry["archive_path"])
                with archive.open(member) as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                if member.file_size != entry["bytes"] or digest != entry["sha256"]:
                    raise OSError("History evidence changed during ZIP export: " + entry["path"])
    return dest, manifest


def export_review_zip_dialog(parent, output_dir, analysis):
    """User-triggered local export with privacy confirmation and clear errors.

    [REF engineering/rules/CORE_RULES.md] Keep source data private and unmodified.
    """
    from tkinter import messagebox
    try:
        selected_run = choose_history_run_folder(output_dir, analysis)
    except (OSError, ValueError, KeyError) as exc:
        messagebox.showerror("Review ZIP requires a matching history run", str(exc), parent=parent)
        return None
    if not messagebox.askyesno(
        "Export local review evidence",
        "Export this analysis run only?\\n\\n" + str(selected_run)
        + "\\n\\nIt may contain local model paths and project details. "
          "Inspect the ZIP before sharing. This does NOT establish NBC compliance.",
        parent=parent,
    ):
        return None
    try:
        dest, manifest = export_review_zip(selected_run, analysis)
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        messagebox.showerror("Review ZIP export failed", str(exc), parent=parent)
        return None
    messagebox.showinfo(
        "Review ZIP exported",
        f"{dest}\nIncluded: {len(manifest['files'])} files; "
        f"excluded: {len(manifest['excluded'])}. Original results unchanged.",
        parent=parent,
    )
    return dest
