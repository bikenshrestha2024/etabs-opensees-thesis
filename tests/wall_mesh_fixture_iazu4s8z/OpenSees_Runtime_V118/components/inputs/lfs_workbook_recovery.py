"""Git LFS workbook recovery for the Windows ETABS conversion workflow.

Attempts local Git LFS only in an actual repository checkout. A downloaded
GitHub ZIP has no Git metadata, so the UI instead offers to locate the original
workbook. Original source files and Git-tracked registries are never modified.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path


LFS_MAGIC = b"version https://git-lfs.github.com/spec/v1"


def is_lfs_pointer(path):
    """[REF docs/source/components/inputs/lfs_workbook_recovery.py.md] Source contract and engineering limitations in linked guide."""
    path = Path(path)
    if not path.is_file():
        return False
    with path.open("rb") as handle:
        return handle.read(len(LFS_MAGIC)) == LFS_MAGIC


def digest(path):
    """[REF docs/source/components/inputs/lfs_workbook_recovery.py.md] Source contract and engineering limitations in linked guide."""
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)


def _checkout_candidate(path):
    """Find nearby metadata for Git to validate before attempting LFS."""
    for parent in Path(path).resolve().parents:
        if (parent / ".git").exists():
            return parent
    return None


def recover_lfs_pointer(path, *, expected_sha256, timeout_seconds=180, log=None):
    """[REF docs/source/components/inputs/lfs_workbook_recovery.py.md]

    Try git lfs pull in place, verify bytes, report nonfatal failure.

    No direct arbitrary download URLs or manual credential prompts.
    A failed/absent Git LFS process leaves the pointer in place.
    """
    target = Path(path).resolve()
    if not is_lfs_pointer(target):
        if target.is_file() and digest(target) == expected_sha256:
            return True, "VALID_EXISTING_WORKBOOK"
        return False, "MISSING_OR_HASH_MISMATCH"
    root = _checkout_candidate(target)
    if root is None:
        return False, "ARCHIVE_WITHOUT_GIT_METADATA"
    git = shutil.which("git")
    if not git:
        return False, "GIT_NOT_INSTALLED"
    relative = target.relative_to(root).as_posix()
    try:
        checkout = subprocess.run([git, "-C", str(root), "rev-parse", "--show-toplevel"],
                                  capture_output=True, encoding="utf-8", errors="surrogateescape",
                                  timeout=15, check=False)
        reported_root = checkout.stdout.rstrip("\r\n")
        if checkout.returncode or not reported_root or Path(reported_root).resolve() != root:
            return False, "ARCHIVE_WITHOUT_GIT_METADATA"
        tracked = subprocess.run([git, "-C", str(root), "--literal-pathspecs", "ls-files",
                                  "--error-unmatch", "--", relative],
                                 capture_output=True, timeout=15, check=False)
        if tracked.returncode == 1:
            return False, "WORKBOOK_NOT_TRACKED"
        if tracked.returncode:
            return False, "GIT_LFS_RECOVERY_UNAVAILABLE"
        version = subprocess.run([git,"-C",str(root),"lfs","version"],
                                 capture_output=True,text=True,
                                 timeout=15,check=False)
        if version.returncode:
            return False, "GIT_LFS_NOT_INSTALLED"
        if log:
            log("[LFS] Recovering source workbook from checked-out repository: "+relative)
        result = subprocess.run(
            [git,"-C",str(root),"lfs","pull","--include="+relative,"--exclude="],
            capture_output=True,text=True,timeout=timeout_seconds,check=False)
        if result.returncode:
            if log:
                log("[LFS] Git LFS pull failed (exit "+str(result.returncode)+")")
            return False, "GIT_LFS_PULL_FAILED"
        if is_lfs_pointer(target):
            return False, "GIT_LFS_POINTER_REMAINS"
        if not target.is_file() or digest(target) != expected_sha256:
            return False, "RECOVERED_CONTENT_HASH_MISMATCH"
        return True, "RECOVERED_AND_SHA256_VERIFIED"
    except (OSError,subprocess.TimeoutExpired,ValueError) as exc:
        if log:
            log("[LFS] Automatic recovery unavailable: "+type(exc).__name__)
        return False, "GIT_LFS_RECOVERY_UNAVAILABLE"


def _registered_source(runtime_root, edb, role, export_dir=None, *, edb_hash=None, registries=None):
    """Pick only SHA-bound sources matching the selected physical EDB.

    [REF docs/source/components/inputs/lfs_workbook_recovery.py.md]
    Reuse the already computed EDB digest within ONE immutable preflight.
    """
    root = Path(runtime_root).resolve()
    if edb_hash is None:
        edb_hash = digest(edb)
    if registries is None:
        registries = ([Path(export_dir).resolve() / "project_sources.private.json"]
                      if export_dir is not None else [])
        registries.extend([root / "project_sources.private.json", root / "excel" / "SOURCE_REGISTRY.json"])
    for registry in registries:
        if not registry.is_file():
            continue
        data = json.loads(registry.read_text(encoding="utf-8-sig"))
        if data.get("source_edb_sha256") != edb_hash:
            continue
        entry = (data.get("sources") or {}).get(role)
        if not entry:
            continue
        path = Path(entry["path"])
        if not path.is_absolute():
            path = registry.parent / path
        return path, str(entry["sha256"]), registry, edb_hash
    return None


def audit_optional_gui_workbooks(runtime_root, export_dir, edb, *, log=None):
    """[REF docs/source/components/inputs/lfs_workbook_recovery.py.md]
    Noninteractive audit only; conversion is driven by the immutable EDB.

    A registered workbook with a mismatched SHA is NEVER accepted. This
    preflight only records evidence availability. Missing optional Excel data
    cannot stop ETABS OAPI conversion or be mislabeled native validation.
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json
    from components.inputs.output_layout import canonical_stage_folder, export_root_for

    runtime_root = Path(runtime_root).resolve()
    export_dir = export_root_for(require_unlinked_export_path(export_dir))
    manifest_dir = export_dir / canonical_stage_folder("ETABS_EXPORT") / "00_MANIFEST"
    target = require_unlinked_export_path(manifest_dir / "Optional_Workbook_Conversion_Audit.json")
    canonical_registry = require_unlinked_export_path(manifest_dir / "PROJECT_SOURCES.private.json")
    registries = (canonical_registry,) if canonical_registry.is_file() else None
    edb = Path(edb).resolve()
    if not edb.is_file():
        raise FileNotFoundError("Selected source EDB does not exist: " + str(edb))
    sha = digest(edb)
    roles = ("etabs_full_table", "etabs_assignment", "nbc_calculator", "slab_load_path")
    rows = {}
    for role in roles:
        found = _registered_source(runtime_root, edb, role, export_dir,
                                   edb_hash=sha, registries=registries)
        if found is None:
            rows[role] = {"status": "NOT_REGISTERED_OPTIONAL"}
            continue
        path, expected, registry, edb_hash = found
        if edb_hash != sha:
            raise ValueError("EDB SHA changed during source audit")
        if not path.is_file():
            status = "MISSING_OPTIONAL_WORKBOOK"
        elif is_lfs_pointer(path):
            status = "GIT_LFS_POINTER_ONLY"
        elif digest(path) != expected:
            status = "SHA256_MISMATCH_NOT_ACCEPTED"
        else:
            status = "SHA256_VERIFIED"
        rows[role] = {"status": status, "registry": str(registry),
                      "expected_sha256": expected}
        if log:
            log("[OPTIONAL_WORKBOOK] " + role + ": " + status)
    result = {"source_edb_sha256": sha, "roles": rows,
              "evidence_status": ("AVAILABLE" if all(
                  r["status"] == "SHA256_VERIFIED" for r in rows.values()
              ) else "INCOMPLETE_OPTIONAL_GRAVITY_VALIDATION"),
              "conversion_blocked": False}
    # A private sidecar preserves source identity without copying original
    # ETABS or Excel bytes into the public Git repository.
    atomic_json(target, result)
    return result


def ensure_gui_workbooks(runtime_root, export_dir, edb, *, parent, log=None):
    """[REF docs/source/components/inputs/lfs_workbook_recovery.py.md]

    Recover (or browse for) only registered LFS-pointer source workbooks.

    The dialog is triggered only after automatic Git LFS fails; exact source
    SHA256 and EDB identity are mandatory. Overrides are written solely to a
    private file in the selected export directory, never to tracked JSON.
    """
    from tkinter import filedialog, messagebox
    runtime_root = Path(runtime_root).resolve()
    export_dir = Path(export_dir).resolve()
    edb = Path(edb).resolve()
    if not edb.is_file():
        raise FileNotFoundError("Selected ETABS source EDB does not exist: "+str(edb))
    for role in ("etabs_full_table","etabs_assignment","nbc_calculator","slab_load_path"):
        found = _registered_source(runtime_root, edb, role, export_dir)
        if found is None:
            continue
        path, expected, registry, edb_hash = found
        if path.is_file() and not is_lfs_pointer(path):
            if digest(path) == expected:
                continue
            raise ValueError("Registered "+role+" workbook has changed; source SHA256 mismatch: "+str(path))
        if not is_lfs_pointer(path):
            raise FileNotFoundError("Registered "+role+" workbook missing: "+str(path))
        recovered,status = recover_lfs_pointer(path,expected_sha256=expected,log=log)
        if recovered:
            if log: log("[LFS] "+role+": "+status)
            continue
        if log: log("[LFS] "+role+": "+status+"; requesting original workbook")
        messagebox.showwarning(
            "Original ETABS Excel workbook required",
            "The repository contains only a Git LFS pointer, not the actual workbook.\n\n"
            "Automatic recovery status: "+status+"\n\n"
            "Select the ORIGINAL Excel workbook for "+role+".\n"
            "Its SHA256 must match the approved project registry.\n"
            "The original file will be used read-only, without copying or overwriting it.",
            parent=parent)
        candidate = filedialog.askopenfilename(
            parent=parent,title="Select original workbook — "+path.name,
            filetypes=[("Excel workbooks","*.xlsx"),("All files","*.*")])
        if not candidate:
            raise FileNotFoundError("Original workbook not selected for "+role+
                ". Conversion was stopped without substituting an unverified file.")
        candidate = Path(candidate).resolve()
        if is_lfs_pointer(candidate) or not candidate.is_file() or digest(candidate) != expected:
            raise ValueError("Selected workbook does not match registered SHA256 for "+role+
                             "; conversion stopped. Choose the original unmodified file.")
        # The local override is private and bound to the selected actual EDB.
        private = export_dir / "project_sources.private.json"
        if private.exists():
            data = json.loads(private.read_text(encoding="utf-8-sig"))
            if data.get("source_edb_sha256") != edb_hash:
                raise ValueError("Existing private source registry belongs to another EDB: "+str(private))
        else:
            data = {"source_edb_sha256":edb_hash,"sources":{}}
        data.setdefault("sources",{})[role] = {
            "path":str(candidate),"sha256":expected}
        export_dir.mkdir(parents=True,exist_ok=True)
        private.write_text(json.dumps(data,indent=2),encoding="utf-8")
        if log:
            log("[LFS] Source-verified "+role+" selected in private registry (original unchanged).")


def select_original_workbook_for_registered_pointer(
    *, pointer, expected_sha256, export_dir, edb_hash, role, status):
    """[REF docs/source/components/inputs/lfs_workbook_recovery.py.md]

    Interactive fallback at the *actual* registered-source resolution point.

    The main GUI preflight can miss a source that is resolved only after the
    converter has written current-model manifests. Do not fail there with a
    suggestion to reopen the GUI; use the already-open Tk root, and register
    the verified original workbook for the next run.
    """
    import tkinter as tk
    from tkinter import filedialog, messagebox
    root = getattr(tk, "_default_root", None)
    if root is None:
        raise ValueError(
            "Workbook is a Git LFS pointer (" + str(status) + "): " + str(pointer) +
            ". Automatic git lfs pull requires a real Git checkout and cannot operate on a ZIP without .git metadata. Interactive original workbook selection is unavailable. "
            "Use the main ETABS GUI or provide a verified private source registry.")
    messagebox.showwarning(
        "Select original ETABS workbook",
        "The repository ZIP contains a Git LFS pointer, not the actual workbook.\n\n"
        "Automatic LFS recovery: " + str(status) + "\n\n"
        "Select your ORIGINAL workbook for " + str(role) +
        ". It must match the registered SHA256. Your EDB and source Excel "
        "files will not be edited.", parent=root)
    selected = filedialog.askopenfilename(
        parent=root, title="Original source workbook: " + Path(pointer).name,
        filetypes=[("Excel workbooks", "*.xlsx"), ("All files", "*.*")])
    if not selected:
        raise FileNotFoundError("Original Excel workbook not selected for " +
                                str(role) + "; ETABS conversion stopped safely.")
    source = Path(selected).resolve()
    if not source.is_file() or is_lfs_pointer(source):
        raise ValueError("Selected file is missing or itself a Git LFS pointer: " +
                         str(source))
    if digest(source) != expected_sha256:
        raise ValueError("Selected original workbook SHA256 does not match the "
                         "EDB-bound source registry for " + str(role) +
                         ". No unverified workbook was substituted.")
    private = Path(export_dir).resolve() / "project_sources.private.json"
    if private.is_file():
        data = json.loads(private.read_text(encoding="utf-8-sig"))
        if data.get("source_edb_sha256") != edb_hash:
            raise ValueError("Existing private registry is for a different EDB; "
                             "refusing to change it: " + str(private))
    else:
        data = {"source_edb_sha256": edb_hash, "sources": {}}
    data.setdefault("sources", {})[role] = {
        "path": str(source), "sha256": expected_sha256}
    private.parent.mkdir(parents=True, exist_ok=True)
    private.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return source
