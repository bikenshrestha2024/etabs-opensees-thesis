"""Organize a legacy flat ETABS export without breaking current flat-path readers.

READS ONLY files in the selected export root and COPIES them to an audit
mirror. Never moves, deletes, edits or renames the original source evidence.
REF docs/source/components/inputs/export_mirror.py.md
"""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import os
import shutil
import tempfile

from components.inputs.project_output_layout import sha256_file as _digest

EXTS = {".json", ".csv", ".xlsx", ".xlsm", ".html", ".py", ".txt"}
PRIVATE_NAMES = {"project_sources.private.json", "gravity_evidence_manifest.json"}
LIVE_CONVERSION_LOG = "etabs_opensees_conversion_log.txt"
MIRROR_CATEGORY_FOLDERS = {
    "source": "01_SOURCE",
    "mapping": "02_MAPPING",
    "loads": "03_LOADS",
    "visualization": "04_VISUALIZATION",
    "audits": "05_AUDITS",
    "configuration": "06_CONFIG",
    "logs": "07_LOGS",
    "processing": "08_PROCESSING",
    "review": "09_REVIEW",
}


def is_linked_path(path):
    """Refuse symbolic links and detectable Windows junctions.

    [REF docs/source/components/inputs/export_mirror.py.md]
    """
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def require_unlinked_export_path(path):
    """Check lexical input and ancestors before resolution (including junctions).

    [REF docs/source/components/inputs/export_mirror.py.md]
    This preflight is not a lock against concurrent directory substitution.
    """
    supplied = Path(path).expanduser().absolute()
    if any(is_linked_path(p) for p in (supplied, *supplied.parents)):
        raise ValueError("Refusing symlinked selected export root or linked path: " + str(supplied))
    return supplied


def eligible_export_artifact(path):
    """Shared mirror/audit eligibility; never interpret engineering contents.

    [REF docs/source/components/inputs/export_mirror.py.md]
    """
    lowered = path.name.casefold()
    return (path.suffix.casefold() in EXTS and lowered not in PRIVATE_NAMES
            and not lowered.endswith((".processing.json", ".processing.log",
                                       ".partial", ".tmp")))


def classification(name):
    """Classification for generated ETABS export artifacts only.

    [REF docs/source/components/inputs/export_mirror.py.md]
    """
    s = name.lower()
    if "log" in s or "diagnostic" in s:
        return MIRROR_CATEGORY_FOLDERS["logs"]
    if "visual" in s or "3d" in s or "floor_plan" in s or s.endswith(".html"):
        return MIRROR_CATEGORY_FOLDERS["visualization"]
    if "mapping" in s or "lookup" in s or "node_map" in s or "connectivity" in s:
        return MIRROR_CATEGORY_FOLDERS["mapping"]
    if "load" in s or "mass" in s or "gravity" in s:
        return MIRROR_CATEGORY_FOLDERS["loads"]
    if "review" in s or "error" in s or "issue" in s:
        return MIRROR_CATEGORY_FOLDERS["review"]
    if "audit" in s or "reconciliation" in s:
        return MIRROR_CATEGORY_FOLDERS["audits"]
    if "config" in s or "parameter" in s:
        return MIRROR_CATEGORY_FOLDERS["configuration"]
    if s.endswith(".py"):
        return MIRROR_CATEGORY_FOLDERS["processing"]
    return MIRROR_CATEGORY_FOLDERS["source"]


def export_mirror(export_dir, *, exclude_live_conversion_log=False):
    """Create categorized copies after a fail-closed, whole-batch preflight.

    [REF docs/source/components/inputs/export_mirror.py.md]
    The preflight detects source/destination conflicts before copying ANY new
    files. Source files and existing mirror copies are never overwritten.
    This is not a filesystem transaction: an unexpected I/O error during the
    copy phase can still leave copies; a manifest is published only on success.
    """
    supplied = require_unlinked_export_path(export_dir)
    root = supplied.resolve()
    if not root.is_dir():
        raise FileNotFoundError(root)
    target = root / "01_ETABS_EXPORT"
    manifest_dir = target / "00_MANIFEST"
    manifest_path = manifest_dir / "export_mirror_manifest.json"
    require_unlinked_export_path(manifest_path)
    if any(p.exists() and not p.is_dir() for p in (target, manifest_dir)):
        raise ValueError("Categorized manifest parent is not a directory")
    if manifest_path.exists() and not manifest_path.is_file():
        raise ValueError("Categorized manifest destination is not a regular file")
    # A complete source/destination plan is necessary: failing halfway through
    # the copy phase creates a misleading partially refreshed mirror.
    plan = []
    excluded_live_logs = []
    for original in sorted(root.iterdir()):
        if is_linked_path(original) or not original.is_file():
            continue
        lowered = original.name.casefold()
        if exclude_live_conversion_log and lowered == LIVE_CONVERSION_LOG:
            excluded_live_logs.append(str(original))
            continue
        if not eligible_export_artifact(original):
            continue
        relative = Path(classification(original.name)) / original.name
        dest = target / relative
        require_unlinked_export_path(dest)
        if dest.parent.exists() and not dest.parent.is_dir():
            raise ValueError("Categorized destination parent is not a directory: " + str(dest.parent))
        if dest.exists() and not dest.is_file():
            raise ValueError("Categorized destination is not a regular file: " + str(dest))
        size = original.stat().st_size
        if dest.exists():
            if original.samefile(dest):
                raise ValueError("Categorized copy aliases original; review manually: " + str(dest))
            # Unequal byte lengths prove nonidentity without reading large files.
            if dest.stat().st_size != size:
                raise ValueError("Existing categorized copy differs; review manually: " + str(dest))
        original_hash = _digest(original)
        if dest.exists() and _digest(dest) != original_hash:
            raise ValueError("Existing categorized copy differs; review manually: " + str(dest))
        plan.append((original, dest, relative, original_hash, size))

    # No directory is created before preflight completes successfully.
    entries = []
    for original, dest, relative, original_hash, size in plan:
        require_unlinked_export_path(original)
        require_unlinked_export_path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_file():
            if original.samefile(dest):
                raise ValueError("Categorized copy aliases original; review manually: " + str(dest))
            if _digest(original) != original_hash:
                raise IOError("Source changed after preflight; review manually: " + original.name)
            if _digest(dest) != original_hash:
                raise ValueError("Existing categorized copy changed during mirroring: " + str(dest))
        else:
            with tempfile.NamedTemporaryFile(dir=dest.parent, suffix=".partial",
                                             delete=False) as temp:
                part = Path(temp.name)
            try:
                shutil.copy2(original, part)
                require_unlinked_export_path(original)
                require_unlinked_export_path(dest)
                if part.stat().st_size != size or _digest(part) != original_hash:
                    raise IOError("Source changed during copy; review manually: " + original.name)
                # Publish without replacing a path another producer just created.
                try:
                    if os.name == "nt":
                        os.rename(part, dest)
                    else:
                        os.link(part, dest)
                except FileExistsError as exc:
                    raise ValueError("Destination created during copy: " + str(dest)) from exc
            finally:
                part.unlink(missing_ok=True)
        entries.append({"original": str(original), "categorized": str(dest),
                        "category": relative.parent.name, "sha256": original_hash,
                        "size_bytes": size})

    manifest = {"schema": 1, "status": "MIRRORED_LEGACY_PATHS_PRESERVED",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "selected_export": str(root), "files": entries,
                "excluded_live_logs": excluded_live_logs}
    require_unlinked_export_path(manifest_path)
    from components.inputs.output_contract import atomic_json
    return atomic_json(manifest_path, manifest)
