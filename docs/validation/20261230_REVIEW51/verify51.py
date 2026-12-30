"""Read-only offline checks for Review 51. No local run tree or Office installation required."""
import csv
import hashlib
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
REPORTS = REPO / "REPORTS"
BASE = REPORTS / "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_51"


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    manifest = _read(HERE / "Evidence.csv")
    assert len(manifest) == len({r["path"] for r in manifest})
    for r in manifest:
        p = REPO / r["path"]
        assert p.resolve().is_relative_to(REPO) and p.stat().st_size == int(r["bytes"]) and _sha(p) == r["sha256"], p
    entries = [r for r in _read(REPORTS / "INDEX.csv") if (REPORTS / r["file"]).parent == BASE]
    files = {p.name for p in BASE.iterdir()}
    assert len(entries) == len(files) == 11 and {Path(r["file"]).name for r in entries} == files
    assert all(_sha(REPORTS / r["file"]) == r["sha256"] for r in entries)
    for r in _read(BASE / "DamperSources.csv"):
        assert _sha(REPO / r["file"]) == r["sha256"], r["file"]
    reviews = _read(BASE / "Reviews.csv")
    flags = _read(BASE / "Flags.csv")
    assert len(reviews) == 8 and len(set((r["trial"], r["motion"]) for r in reviews)) == 8
    assert len(flags) == 114 and sum(int(r["screens"]) for r in reviews) == 162
    for r in reviews:
        rows = [f for f in flags if (f["trial"], f["motion"]) == (r["trial"], r["motion"])]
        assert sum(f["status"] == "REVIEW" for f in rows) == int(r["references_above"])
        assert r["receipt"] == "Reviewed" and r["over"] == "0"
    envelope = _read(BASE / "DamperEnvelope.csv")
    assert len(envelope) == 21
    assert all((r["status"], r["cd"], r["alpha"]) == ("WITHIN", "5200", "0.4") for r in envelope)
    assert [r["source"] for r in envelope if float(r["upper120_kN"]) > 3000] == ["Legacy archive"]
    assert len(_read(BASE / "Checks51.csv")) == 86 and len(_read(BASE / "Sections.csv")) == 1603
    schedule = _read(BASE / "Schedule.csv")
    assert len({(r["layout"], r["family"]) for r in schedule}) == len(schedule) == 24
    interfaces = _read(BASE / "Interfaces.csv")
    assert [(r["braces"], r["devices"]) for r in interfaces] == [("0", "20"), ("36", "20"), ("72", "40")]
    launches = _read(HERE / "Launches.csv")
    assert len(launches) == 3
    for launch, item in zip(launches, interfaces, strict=True):
        assert launch["layout"] == item["layout"] and launch["identity"] == item["prepared_sha256"]
        assert _sha(HERE / "critical.py") == launch["script"] and float(launch["member_step_s"]) == 0
        assert int(launch["samples"]) == 3 and all(float(launch[k]) >= v for k, v in
                                                   {"ram": 5, "commit": 7, "disk": 25}.items())
    assert all(float(b["birth"]) - float(a["birth"]) >= 240 for a, b in zip(launches, launches[1:]))
    with zipfile.ZipFile(BASE / "Depth650_Review_51.docx") as z:
        assert z.testzip() is None
        body = ET.fromstring(z.read("word/document.xml"))
        assert len(body.findall(".//{*}tbl")) == 4 and "1.343425" in "".join(body.itertext())
    with zipfile.ZipFile(BASE / "Depth650_Review_51.xlsx") as z:
        assert z.testzip() is None
        sheets = [p for p in z.namelist() if p.startswith("xl/worksheets/sheet") and p.endswith(".xml")]
        assert len(sheets) == 11
        for p in sheets:
            xml = ET.fromstring(z.read(p))
            assert not xml.findall('.//{*}c[@t="e"]'), p
        assert len(ET.fromstring(z.read("xl/worksheets/sheet1.xml")).findall(".//{*}f")) == 30
    print("Verified", len(manifest), "files, 3 launches, 8 reviews, 21 envelopes, 24 member groups and both reports.")


if __name__ == "__main__":
    _verify()
