"""Finished run files take less disk space and keep their contents. [REF docs/source/components/shared/disk_space.py.md]"""
import os
import sys

import pytest

from components.shared import disk_space

windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows file compression")


def _files(root):
    (root / "XY").mkdir(parents=True)
    history, small, book = root / "XY" / "Building_history.csv", root / "Inputs.json", root / "Report.xlsx"
    history.write_text("time_s,force_kN\n" + "0.005,1234.5\n" * 60_000)
    small.write_text("{}")
    book.write_bytes(b"0" * 400_000)            # already a zip in a real run
    return history, small, book


@windows
def test_large_run_files_shrink_and_keep_contents_and_dates(tmp_path):
    history, small, book = _files(tmp_path)
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (history, small, book)}
    done = disk_space.compress(tmp_path)
    assert (done["files"], done["bytes_before"]) == (1, history.stat().st_size)
    assert disk_space.size_on_disk(history) == done["bytes_after"] < .2 * history.stat().st_size
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before} == before
    assert disk_space.size_on_disk(book) >= 400_000
    assert disk_space.compress(tmp_path)["files"] == 0           # nothing is done twice


@windows
def test_only_files_written_since_the_start_are_touched(tmp_path):
    history, *_ = _files(tmp_path)
    os.utime(history, (1000., 1000.))
    assert disk_space.compress(tmp_path, since=2000.)["files"] == 0
    assert disk_space.compress(tmp_path, skip=("XY",))["files"] == 0
    assert disk_space.compress(tmp_path, since=500.)["files"] == 1


def test_a_failed_compression_never_stops_a_run(tmp_path, monkeypatch, capsys):
    _files(tmp_path)

    def broken(*args, **kwargs):
        raise OSError("disk error")
    monkeypatch.setattr(disk_space.subprocess, "run", broken)
    monkeypatch.setattr(disk_space, "AVAILABLE", True)
    disk_space.after_run(tmp_path)
    assert "[DISK] Files were left uncompressed: disk error" in capsys.readouterr().out
