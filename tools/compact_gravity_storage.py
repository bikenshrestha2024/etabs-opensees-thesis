"""Plan or apply in-place NTFS compression to independent Gravity duplicates.

[REF docs/source/tools/compact_gravity_storage.py.md]
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from components.inputs.export_mirror import require_unlinked_export_path
from tools.audit_output_storage import scan_output


def plan_compaction(gravity_root):
    """Find separate copies by file identity and SHA-256 within Gravity RUNS."""
    root = require_unlinked_export_path(gravity_root).resolve(strict=True)
    if root.name.casefold() != "02_gravity" or not (root / "RUNS").is_dir():
        raise ValueError("Select the project’s 02_GRAVITY folder containing RUNS")
    audit = scan_output(root)
    if audit["scan_errors"]:
        raise OSError(f"Gravity inventory could not be verified: {audit['scan_errors'][0]}")
    plan = []
    for group in audit["exact_duplicate_groups"]:
        if group["distinct_file_count"] < 2:
            continue
        # Preserve an authoritative run file when the group has no shared copy.
        paths = sorted((Path(value) for value in group["paths"]), key=lambda p: (
            not ("02_RESULTS" in p.parts and "06_REVIEW" not in p.parts), p.as_posix().casefold()))
        instances = {}
        for path in paths:
            file = require_unlinked_export_path(root / path)
            if not file.resolve().is_relative_to(root):
                raise ValueError(f"File escaped Gravity workspace: {file}")
            info = file.stat()
            if info.st_ino:
                instances.setdefault((info.st_dev, info.st_ino), []).append((path, info))
        copies = sorted(instances.values(), key=lambda aliases: (
            not ("02_RESULTS" in aliases[0][0].parts and "06_REVIEW" not in aliases[0][0].parts),
            -len(aliases), aliases[0][0].as_posix().casefold()))
        for aliases in copies[1:]:
            path, info = aliases[0]
            attributes = getattr(info, "st_file_attributes", 0)
            if (info.st_nlink != len(aliases) or any(p.parts[0] != "RUNS" for p, _ in aliases)
                    or attributes & (stat.FILE_ATTRIBUTE_COMPRESSED | stat.FILE_ATTRIBUTE_READONLY
                                     | stat.FILE_ATTRIBUTE_ENCRYPTED | stat.FILE_ATTRIBUTE_SPARSE_FILE
                                     | stat.FILE_ATTRIBUTE_REPARSE_POINT)):
                continue
            plan.append(dict(path=path.as_posix(), sha256=group["sha256"],
                             bytes=group["bytes_per_file"], device=info.st_dev, inode=info.st_ino,
                             link_count=info.st_nlink))
    return plan


class _FileStandardInfo(ctypes.Structure):
    _fields_ = [("allocated", ctypes.c_longlong), ("size", ctypes.c_longlong),
                ("links", wintypes.DWORD), ("delete_pending", ctypes.c_ubyte),
                ("directory", ctypes.c_ubyte)]


class _NtfsCompression:
    """Compress the open file itself. Preserve its pathname, identity and ACL."""

    def __init__(self, root):
        if os.name != "nt":
            raise OSError("Applying compression requires Windows and a local NTFS volume")
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        volume = ctypes.create_unicode_buffer(32768)
        filesystem = ctypes.create_unicode_buffer(32)
        if (not kernel.GetVolumePathNameW(str(root), volume, len(volume))
                or kernel.GetDriveTypeW(volume.value) not in (2, 3)
                or not kernel.GetVolumeInformationW(volume.value, None, 0, None, None, None,
                                                    filesystem, len(filesystem))
                or filesystem.value != "NTFS"):
            raise OSError("Applying compression requires a local NTFS volume")

        self.open = kernel.CreateFileW
        self.open.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        self.open.restype = wintypes.HANDLE
        self.close = kernel.CloseHandle
        self.close.argtypes = [wintypes.HANDLE]
        self.information = kernel.GetFileInformationByHandleEx
        self.information.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        self.control = kernel.DeviceIoControl
        self.control.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                 wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
        security = ctypes.WinDLL("advapi32", use_last_error=True)
        self.security = security.GetKernelObjectSecurity
        self.security.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                  ctypes.POINTER(wintypes.DWORD)]

    def allocated_bytes(self, handle):
        info = _FileStandardInfo()
        if not self.information(handle, 1, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        return info.allocated

    def permissions(self, handle):
        needed = wintypes.DWORD()
        fields = 1 | 2 | 4  # Owner, primary group and discretionary ACL.
        self.security(handle, fields, None, 0, ctypes.byref(needed))
        if not needed.value:
            raise ctypes.WinError(ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(needed.value)
        if not self.security(handle, fields, buffer, len(buffer), ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        return buffer.raw

    def change_compression(self, handle, enable):
        compression = ctypes.c_ushort(int(enable))  # DEFAULT or NONE.
        returned = wintypes.DWORD()
        if not self.control(handle, 0x9C040, ctypes.byref(compression), ctypes.sizeof(compression),
                            None, 0, ctypes.byref(returned), None):
            raise ctypes.WinError(ctypes.get_last_error())

    def compact(self, path, item):
        import msvcrt

        # Allow readers only. Refuse open writers and avoid following reparse points.
        handle = self.open(str(path), 0xC0000000, 1, None, 3, 0x00200000, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            fd = msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY)
        except OSError:
            self.close(handle)
            raise
        with os.fdopen(fd, "rb") as source:
            original = os.fstat(fd)
            if (original.st_nlink != item["link_count"] or original.st_file_attributes & (
                    stat.FILE_ATTRIBUTE_COMPRESSED | stat.FILE_ATTRIBUTE_REPARSE_POINT
                    | stat.FILE_ATTRIBUTE_ENCRYPTED | stat.FILE_ATTRIBUTE_SPARSE_FILE)
                    or (original.st_dev, original.st_ino, original.st_size) != (
                        item["device"], item["inode"], item["bytes"])
                    or hashlib.file_digest(source, "sha256").hexdigest() != item["sha256"]):
                raise ValueError("File identity, content or link count changed after planning")
            original_acl = self.permissions(handle)
            before = self.allocated_bytes(handle)
            self.change_compression(handle, True)
            try:
                after = self.allocated_bytes(handle)
                source.seek(0)
                actual = os.fstat(fd)
                if ((original.st_dev, original.st_ino, original.st_size, original.st_mtime_ns, original.st_nlink) !=
                        (actual.st_dev, actual.st_ino, actual.st_size, actual.st_mtime_ns, actual.st_nlink)
                        or original_acl != self.permissions(handle)
                        or hashlib.file_digest(source, "sha256").hexdigest() != item["sha256"]):
                    raise RuntimeError(f"Compaction verification failed: {path}")
            except (OSError, RuntimeError) as exc:
                self.change_compression(handle, False)
                raise RuntimeError(f"Compaction stopped after a verification failure: {path}") from exc
            if after >= before:
                self.change_compression(handle, False)
                return 0
            return before - after


def main(argv=None):
    """Plan by default. Apply compression only for an explicit local Gravity run."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", required=True, type=Path, help="Existing project's 02_GRAVITY folder")
    parser.add_argument("--apply", action="store_true", help="Apply verified in-place NTFS compression")
    args = parser.parse_args(argv)
    plan = plan_compaction(args.root)
    print(f"Independent duplicates to check: {len(plan)} (logical bytes: {sum(p['bytes'] for p in plan):,})")
    if not args.apply or not plan:
        return 0

    root = args.root.resolve(strict=True)
    ntfs = _NtfsCompression(root)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    logs = require_unlinked_export_path(root / "00_INDEXES")
    logs.mkdir(exist_ok=True)
    report = logs / f"Gravity_Storage_Compaction_{stamp}.jsonl"
    failures = 0
    saved = 0
    count = 0
    with report.open("x", encoding="utf-8") as stream:
        for item in plan:
            path = require_unlinked_export_path(root / item["path"])
            try:
                reclaimed = ntfs.compact(path, item)
            except (OSError, ValueError) as exc:
                row = dict(path=item["path"], status="retained", reason=str(exc))
                failures += 1
            else:
                count += bool(reclaimed)
                saved += reclaimed
                row = dict(path=item["path"], sha256=item["sha256"], allocated_bytes_saved=reclaimed,
                           status="compressed" if reclaimed else "no_storage_gain")
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
        summary = dict(compressed_files=count, allocated_bytes_saved=saved, retained_files=failures)
        stream.write(json.dumps(summary) + "\n")
    print(f"Compressed {count} copies | allocation saved {saved:,} bytes | file access skips {failures}")
    print(report)
    return 2 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
