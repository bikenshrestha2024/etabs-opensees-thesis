#!/usr/bin/env python3
"""[REF LITERATURE/UPLOAD_INVENTORY_20261114.md]
Private, offline SHA256 inventory of uploaded scientific PDFs.

No PDF is uploaded, changed, deleted or copied. The audit JSON must remain in
a private local project folder: it includes filenames and local path metadata.
Only standard-library Python 3.12 is required.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path  # noqa: E402
from components.inputs.output_contract import atomic_json, refuse_source_overwrite  # noqa: E402
from components.shared.file_hashing import sha256_file  # noqa: E402


def hash_file(path: Path) -> str:
    """[REF LITERATURE/UPLOAD_INVENTORY_20261114.md] SHA256 full bytes."""
    return sha256_file(path)


def _pdf_fingerprint(path: Path):
    """Read the signature, size and digest together. [REF LITERATURE/UPLOAD_INVENTORY_20261114.md]"""
    require_unlinked_export_path(path)
    selected = path.lstat()
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if not os.path.samestat(selected, before):
            raise ValueError(f"PDF changed before being read: {path}")
        prefix = stream.read(5)
        hasher = hashlib.sha256(prefix)
        byte_size = len(prefix)
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
            byte_size += len(block)
        after = os.fstat(stream.fileno())
        require_unlinked_export_path(path)
        current = path.lstat()
        # Keep ctime comparisons on the descriptor because path stat can
        # report creation time on Windows.
        if (not os.path.samestat(before, current) or byte_size != before.st_size
                or byte_size != after.st_size or byte_size != current.st_size
                or selected.st_mtime_ns != current.st_mtime_ns or before.st_mtime_ns != after.st_mtime_ns
                or before.st_ctime_ns != after.st_ctime_ns):
            raise ValueError(f"PDF changed while being read: {path}")
    return byte_size, hasher.hexdigest(), prefix == b"%PDF-"


def _raise_walk_error(error):
    """Keep an unreadable directory from appearing complete. [REF LITERATURE/README.md]"""
    raise error


def _pdf_paths(root: Path):
    """Find regular PDF files without following linked entries. [REF LITERATURE/README.md]"""
    for folder, subfolders, filenames in root.walk(on_error=_raise_walk_error):
        subfolders[:] = [name for name in subfolders if not is_linked_path(folder / name)]
        for name in filenames:
            candidate = folder / name
            if candidate.suffix.casefold() == ".pdf" and not is_linked_path(candidate) and candidate.is_file():
                yield candidate


def inventory(source_folder: Path):
    """[REF LITERATURE/UPLOAD_INVENTORY_20261114.md] Read-only PDF audit."""
    root = source_folder.resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(root)
    records = []
    for candidate in sorted(_pdf_paths(root), key=lambda path: (path.as_posix().casefold(), path.as_posix())):
        byte_size, sha256, is_pdf_signature = _pdf_fingerprint(candidate)
        records.append({
            "relative_filename": candidate.relative_to(root).as_posix(),
            "byte_size": byte_size,
            "sha256": sha256,
            "is_pdf_signature": is_pdf_signature,
            "status": "HASHED_NOT_BIBLIOGRAPHICALLY_VALIDATED",
        })
    hashes = defaultdict(list)
    for row in records:
        hashes[row["sha256"]].append(row["relative_filename"])
    return {
        "schema": "THESIS_PRIVATE_PDF_SHA256_AUDIT_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_folder": str(root),
        "file_count": len(records),
        "duplicate_sha256_groups": [
            {"sha256": k, "filenames": v}
            for k, v in sorted(hashes.items()) if len(v) > 1
        ],
        "files": records,
        "note": "Equal SHA256 proves byte identity. Unequal SHA256 does not prove different publications/editions. Review metadata and pages before deduplicating.",
    }


def save_private_json(report, target: Path):
    """[REF LITERATURE/UPLOAD_INVENTORY_20261114.md] Atomic local write."""
    target = target.expanduser()
    root = Path(report["source_folder"])
    refuse_source_overwrite(target, (root / row["relative_filename"] for row in report["files"]))
    atomic_json(target, report)


def main(argv=None):
    """Write a local manifest and print its location. [REF LITERATURE/README.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_folder", type=Path, help="Private folder containing original uploaded PDFs")
    parser.add_argument("--output", required=True, type=Path,
                        help="Private output JSON path, outside PUBLIC GitHub")
    args = parser.parse_args(argv)
    try:
        report = inventory(args.pdf_folder.expanduser())
        save_private_json(report, args.output)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print("PDF_COUNT=" + str(report["file_count"]))
    print("DUPLICATE_SHA256_GROUPS=" + str(len(report["duplicate_sha256_groups"])))
    print("PRIVATE_MANIFEST=" + str(args.output.expanduser().resolve()))


if __name__ == "__main__":
    main()
