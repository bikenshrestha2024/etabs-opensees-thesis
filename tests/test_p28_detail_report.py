"""Evidence-chain and offline study regressions."""

import json

from components.nbc105 import p28_detail_report as report


def test_detail_dashboard_requires_current_joint_and_each_hash(tmp_path, monkeypatch):
    original = tmp_path / "P28_joint"
    original.mkdir()
    link = original / "index.html"
    parent = original / "Evidence.json"
    parent.write_bytes(b"original")
    folder = tmp_path / "P28_detail_trial"
    folder.mkdir()
    monkeypatch.setattr(report.joint, "page", lambda case: link)
    assert report.page(None) is None
    hashes = {}
    for key in report.REQUIRED:
        f = folder / key
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"first")
        hashes[key] = report.sha256_file(f)
    seal = folder / "Evidence.json"
    seal.write_text(json.dumps({"joint": report.sha256_file(parent), "files": hashes}))
    assert report.page(None) == folder / "index.html"
    parent.write_bytes(b"another study")
    assert report.page(None) is None
    parent.write_bytes(b"original")
    (folder / "RC/Beams.csv").write_bytes(b"stale")
    assert report.page(None) is None


def test_public_sets_are_distinct():
    from pathlib import Path

    root = (
        Path(__file__).resolve().parents[1]
        / "REPORTS/STUDIES/R90/Standalone/Plate28/Detail"
    )
    report_data = report.rows(root / "RC/Selective.csv")
    assert {r["beam"] for r in report_data if int(r["depth_mm"]) > 1000} == {
        "287",
        "303",
        "311",
        "321",
        "331",
    }
    assert all(
        float(r["upper_use"]) < 1 and float(r["missing_min_area_mm2"]) == 0
        for r in report_data
    )
    assert len(report.rows(root / "Channels/Index.csv")) == 1008
    assert all(
        r["acceptance"] == "OPEN" for r in report.rows(root / "History/Completed.csv")
    )
