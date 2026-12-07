"""Atomic XLSX evidence publisher for gravity, mesh, ESM and MRSM exports.

[REF docs/source/components/gravity/workbook_publishing.py.md]
No ETABS access, finite-element calculations or source workbook modification.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path


def publish_workbook(
    workbook, destination, *, temp_prefix=".gravity_", temp_suffix=".xlsx"
) -> str:
    """Save and hash a large XLSX without corrupting an existing destination.

    [REF docs/source/components/gravity/workbook_publishing.py.md]
    Returns SHA256 of exactly the newly published XLSX bytes. Saves in an
    exclusive temporary file under the destination directory, checks that it
    opens in read-only mode with all expected sheets, streams SHA256
    using 1-MiB blocks, and atomically replaces the destination.
    Failed serialization, ZIP validation or hashing preserves any old file.
    Callers may use a temporary suffix their evidence collectors exclude.
    The read-only check does not iterate worksheet cells or evaluate formulas.
    """
    from openpyxl import load_workbook

    target=Path(destination)
    if target.suffix.casefold()!=".xlsx":
        raise ValueError("XLSX destination requires .xlsx suffix")
    for part in (target,*target.parents):
        if part.is_symlink():
            raise ValueError("Refusing linked XLSX output destination")
    target.parent.mkdir(parents=True,exist_ok=True)
    for part in (target,*target.parents):
        if part.is_symlink():
            raise ValueError("Refusing linked XLSX output destination")
    fd,name=tempfile.mkstemp(prefix=temp_prefix,suffix=temp_suffix,dir=target.parent)
    os.close(fd)
    staged=Path(name)
    try:
        workbook.save(staged)
        try:
            # Pass a stream so openpyxl accepts staging paths ending in .tmp.
            with staged.open("rb") as stream:
                checked = load_workbook(stream, read_only=True, keep_links=False)
                try:
                    if checked.sheetnames != workbook.sheetnames:
                        raise ValueError("workbook sheet names differ from the report")
                finally:
                    checked.close()
        except Exception as exc:
            raise ValueError(f"invalid XLSX: {exc}") from exc
        sha=hashlib.sha256()
        with staged.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024*1024),b""):
                sha.update(chunk)
        for part in (target,*target.parents):
            if part.is_symlink():
                raise ValueError("Refusing linked XLSX output destination")
        os.replace(staged,target)
        return sha.hexdigest()
    finally:
        staged.unlink(missing_ok=True)
