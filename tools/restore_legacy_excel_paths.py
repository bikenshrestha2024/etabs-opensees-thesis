"""Plan or restore byte-identical workbook copies for historical launchers."""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.lfs_workbook_recovery import is_lfs_pointer
from components.shared.file_hashing import sha256_file


def _catalog_path(root, name):
    relative = Path(name)
    if not relative.parts or PureWindowsPath(name).anchor or "\\" in name or ".." in relative.parts:
        raise ValueError("Workbook path must be relative to the checkout: " + name)
    return require_unlinked_export_path(root / relative)


def _existing_workbook(source, target, digest):
    if not target.is_file() or source.samefile(target) or sha256_file(target) != digest:
        raise ValueError("Refusing to overwrite different or aliased workbook: " + str(target))
    return "ALREADY_IDENTICAL"


def _restore_workbook(source, target, digest):
    require_unlinked_export_path(source)
    require_unlinked_export_path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    require_unlinked_export_path(target)
    with tempfile.TemporaryDirectory(prefix=".w", dir=target.parent) as directory:
        staged = Path(directory) / "w"
        shutil.copy2(source, staged)
        if sha256_file(staged) != digest:
            raise ValueError("Workbook copy does not match the catalog: " + str(source))
        require_unlinked_export_path(target)
        try:
            # Windows rename and POSIX link both refuse an existing destination.
            if os.name == "nt":
                staged.rename(target)
            else:
                os.link(staged, target)
        except FileExistsError:
            require_unlinked_export_path(target)
            return _existing_workbook(source, target, digest)
    return "RESTORED"


def restore_legacy_workbooks(root, *, apply=False):
    """Restore catalogued old paths without overwriting existing workbooks.

    Check the whole catalog before creating any compatibility copies.
    Each copy is staged and SHA256-checked before exclusive publication.
    Default is a read-only plan. Current workflows use excel/ directly.
    [REF docs/review/EXCEL_AND_LAUNCHER_PUBLICATION_DECISIONS.md]
    """
    root = Path(root).resolve()
    folder = root / "excel"
    catalog_path = require_unlinked_export_path(folder / "WORKBOOK_CATALOG.json")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    targets = set()
    plan = []
    for entry in catalog["workbooks"]:
        legacy_path = entry.get("legacy_path")
        if not legacy_path:
            continue
        source = _catalog_path(root, entry["path"])
        target = _catalog_path(root, legacy_path)
        if not source.is_relative_to(folder) or target.relative_to(root).parts[0].casefold() == "excel":
            raise ValueError("Workbook catalog must restore from excel/ to a historical path")
        target_key = target.relative_to(root).as_posix().casefold()
        if target_key in targets:
            raise ValueError("Duplicate historical workbook path: " + legacy_path)
        targets.add(target_key)
        for relative_parent in target.relative_to(root).parents:
            parent = root / relative_parent
            if parent.exists() and not parent.is_dir():
                raise NotADirectoryError(parent)
        if not source.is_file():
            raise FileNotFoundError(source)
        if is_lfs_pointer(source):
            raise ValueError("Source workbook is a Git LFS pointer. Run git lfs pull for " + entry["path"])
        digest = entry["sha256"]
        if sha256_file(source) != digest:
            raise ValueError("Source workbook hash mismatch: " + entry["path"])
        status = "PLANNED"
        if target.exists():
            status = _existing_workbook(source, target, digest)
        plan.append((legacy_path, source, target, digest, status))

    for legacy_path, _, target, _, _ in plan:
        if any(parent.as_posix().casefold() in targets for parent in target.relative_to(root).parents):
            raise ValueError("Historical workbook path overlaps another destination: " + legacy_path)

    result = []
    for legacy_path, source, target, digest, status in plan:
        if apply and status == "PLANNED":
            status = _restore_workbook(source, target, digest)
        result.append({"legacy_path": legacy_path, "status": status})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Create missing compatibility copies; never overwrite")
    args = parser.parse_args()
    rows = restore_legacy_workbooks(ROOT, apply=args.restore)
    print(json.dumps(rows, indent=2))
