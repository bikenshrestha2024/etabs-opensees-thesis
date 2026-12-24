"""Shrink the files of a finished run in place, without any loss.

    python -m components.shared.disk_space "<case or run folder>" [more folders] [--idle-minutes 10]

[REF docs/source/components/shared/disk_space.py.md]
[REF Microsoft Learn, compact command, /EXE:LZX: compression for files that are read often and not modified]

Windows keeps the file under the same name, with the same contents and the same date, and every program reads it as before.
A file that is written again returns to its full size by itself. Zip-based files (Excel, Word) and pictures are already small and are left out.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time

from components.shared.file_hashing import sha256_file

AVAILABLE = sys.platform == "win32" and shutil.which("compact.exe") is not None
SMALLEST = 64 * 1024                 # bytes; smaller files save almost nothing
PACKED = {".xlsx", ".xlsm", ".docx", ".pdf", ".png", ".jpg", ".zip", ".npz", ".gz", ".7z", ".edb", ".dll", ".exe", ".pyd"}
COMMAND_CHARACTERS = 24_000          # Windows accepts 32,767 in one command


def size_on_disk(path):
    """Bytes that the file occupies after compression. [REF docs/source/components/shared/disk_space.py.md]"""
    if sys.platform != "win32":
        return Path(path).stat().st_size
    import ctypes

    ask = ctypes.WinDLL("kernel32", use_last_error=True).GetCompressedFileSizeW
    ask.argtypes, ask.restype = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)], ctypes.c_ulong
    high = ctypes.c_ulong(0)
    ctypes.set_last_error(0)
    low = ask(str(path), ctypes.byref(high))
    if low == 0xFFFFFFFF and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    return low + (high.value << 32)


def compress_ntfs(target):
    """FSCTL_SET_COMPRESSION on a previously checked Windows file handle.

    [REF docs/source/components/shared/disk_space.py.md]
    """
    import ctypes
    from ctypes import wintypes
    import msvcrt

    control = ctypes.WinDLL("kernel32", use_last_error=True).DeviceIoControl
    control.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                        wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
    control.restype = wintypes.BOOL
    stamp = ctypes.c_ushort(1)  # COMPRESSION_FORMAT_DEFAULT
    returned = wintypes.DWORD()
    if not control(msvcrt.get_osfhandle(target.fileno()), 0x9C040, ctypes.byref(stamp), 2,
                   None, 0, ctypes.byref(returned), None):
        raise ctypes.WinError(ctypes.get_last_error())


def _linked(path):
    info = path.lstat()
    return (stat.S_ISLNK(info.st_mode) or (stat.S_ISREG(info.st_mode) and info.st_nlink != 1)
            or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))


def candidates(folder, *, since=0., until=None, skip=()):
    """Large files that are still at full size and were written between ``since`` and ``until`` (seconds since 1970).

    [REF docs/source/components/shared/disk_space.py.md]
    """
    found = []
    if _linked(Path(folder)):
        return []
    for parent, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name not in skip and not _linked(Path(parent, name))]
        for name in names:
            path = Path(parent, name)
            if path.suffix.lower() in PACKED or _linked(path):
                continue
            card = path.stat()
            if card.st_size >= SMALLEST and card.st_mtime >= since and (until is None or card.st_mtime <= until) and size_on_disk(path) >= card.st_size:
                found.append(path)
    return found


def _batches(paths):
    batch, used = [], 0
    for path in paths:
        if batch and used + len(str(path)) + 3 > COMMAND_CHARACTERS:
            yield batch
            batch, used = [], 0
        batch.append(path)
        used += len(str(path)) + 3
    if batch:
        yield batch


def compress(folder, *, since=0., until=None, skip=()):
    """Compress the finished files of ``folder`` and check that none of them changed.

    [REF docs/source/components/shared/disk_space.py.md]
    """
    started = time.perf_counter()
    paths = candidates(folder, since=since, until=until, skip=skip) if AVAILABLE else []
    before = {p: (sha256_file(p), p.stat().st_size, p.stat().st_mtime_ns) for p in paths}
    quiet = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    for batch in _batches(paths):
        # A file that another program holds open is left at full size, so the exit code is not an error here.
        subprocess.run(["compact.exe", "/C", "/I", "/Q", "/EXE:LZX", *map(str, batch)], capture_output=True, creationflags=quiet)
    compressed = {}
    for p, (digest, size, date) in before.items():
        if (p.stat().st_size, p.stat().st_mtime_ns) != (size, date):
            raise OSError(f"File changed during compression: {p.name}")
        # compact /I may skip a file without reporting an error. Fall back
        # to native NTFS on ordinary files only, then verify the result.
        if sys.platform == "win32" and size_on_disk(p) >= size and not _linked(p):
            with p.open("r+b") as target:
                compress_ntfs(target)
        if (p.stat().st_size, p.stat().st_mtime_ns) != (size, date) or sha256_file(p) != digest:
            raise OSError(f"Content or timestamp changed during compression: {p.name}")
        allocated = size_on_disk(p)
        if allocated < size:
            compressed[p] = allocated
    return dict(files=len(compressed), skipped=len(paths) - len(compressed),
                bytes_before=sum(before[p][1] for p in compressed), bytes_after=sum(compressed.values()),
                seconds=time.perf_counter() - started)


def report(done):
    """One line for the log. [REF docs/source/components/shared/disk_space.py.md]"""
    if done.get("skipped"):
        return f"[DISK] {done['files']} files reduced and verified. {done['skipped']} had no space saving."
    if not done["files"]:
        return "[DISK] No large file left to compress."
    return (f"[DISK] {done['files']} files compressed from {done['bytes_before'] / 1e6:,.0f} MB to {done['bytes_after'] / 1e6:,.0f} MB "
            f"in {done['seconds']:.0f} s. The contents are the same.")


def after_run(folder, **limits):
    """Compress a finished run. A disk problem is printed and never changes the result of the run.

    [REF docs/source/components/shared/disk_space.py.md]
    """
    try:
        print(report(compress(folder, **limits)), flush=True)
    except OSError as error:
        print(f"[DISK] Files were left uncompressed: {error}", flush=True)


def main(argv=None):
    """[REF docs/source/components/shared/disk_space.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, nargs="+")
    parser.add_argument("--idle-minutes", type=float, default=10., help="Leave out files that were written more recently, because a run may still use them")
    args = parser.parse_args(argv)
    if not AVAILABLE:
        print("[DISK] This computer has no Windows file compression. Nothing was changed.")
        return 0
    for folder in args.folder:
        if not folder.is_dir():
            parser.error(f"Not a folder: {folder}")
        print(folder.name, report(compress(folder, until=time.time() - 60 * args.idle_minutes)), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
