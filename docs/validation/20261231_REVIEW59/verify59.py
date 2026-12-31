"""Verify the three Review 59 publications offline.
[REF docs/source/docs/validation/20261231_REVIEW59/verify59.py.md]
"""

from pathlib import Path
import csv
import hashlib
import json
import math
from collections import defaultdict
from zipfile import ZipFile
from docx import Document
from openpyxl import load_workbook

here = Path(__file__).resolve().parent
root = here.parents[2]
report = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59"
cases = {
    "M2": ("Kocaeli", 3096, 29350, 20, 6, 10, 5, 87, 20, 0, 37, 8, 13, 84, 84),
    "M5": ("Gorkha", 3117, 29863, 20, 8, 56, 2, 8, 0, 112, 36, 4, 36, 76, 77),
    "M6": ("Gorkha", 3135, 29679, 22, 8, 56, 0, 0, 40, 72, 38, 5, 24, 73, 76),
}
archives = {
    "M2": (
        370943695,
        "42d5e601e2df0e6f38c923c172795c4e928303f6cacf4bbba868435ab667dc71",
    ),
    "M5": (
        375985114,
        "f668c655db7f529efd69c5ef3be4706f51b6f54d24cffbd6ca1d81e27f91f607",
    ),
    "M6": (
        380026628,
        "bf5fadc21a8b33d16f3c002d8a1564406a9ee9f1b502a471b600fedc55701ca2",
    ),
}


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _bytes(path):
    raw = path.read_bytes()
    return (
        raw.replace(b"\r\n", b"\n") if path.suffix in (".md", ".json", ".py") else raw
    )


def _hash(path):
    return hashlib.sha256(_bytes(path)).hexdigest()


def _layout(m):
    (
        event,
        states,
        n,
        screens,
        flags,
        nr,
        ends,
        points,
        nd,
        nb,
        pics,
        nmv,
        rc,
        diag,
        combined,
    ) = cases[m]
    job = f"OutriggerBeamsT3_{m}_{event}_XY_ULS_1"

    def table(key, num):
        path = report / f"{m}{key}59.csv"
        if not num:
            assert not path.exists()
            return []
        rows = _read(path)
        assert len(rows) == num and all(x.get("job", job) == job for x in rows), key
        return rows

    (w,) = table("Window", 1)
    (original,) = [
        x for x in _read(report.parent / "REVIEW_57/T3_Inputs57.csv") if x["job"] == job
    ]
    assert (
        w["identity"] == original["identity_sha256"]
        and w["model"] == original["model_sha256"]
    )
    assert (
        int(w["states"]) == states == int(w["steps"]) + 1 == 3001 + int(w["bisected"])
    )
    assert float(w["start_s"]) == float(original["start_s"])
    assert math.isclose(float(w["end_s"]) - float(w["start_s"]), 7.5)
    assert (
        float(w["achieved_s"]) == 7.5
        and float(w["tolerance"]) == 1e-7
        and int(w["relaxed"]) == 0
    )
    assert max(float(w["drift_X"]), float(w["drift_Y"])) < 0.025
    assert float(w["balance_error_max"]) < 0.0001
    proof = json.loads((here / f"Archive{m}.json").read_bytes())
    assert (
        proof["job"] == job
        and proof["finished_sha256"] == w["finished_sha256"]
        and proof["read_back_utc"]
    )
    assert (
        proof["model_sha256"] == w["model"]
        and (proof["bytes"], proof["sha256"]) == archives[m]
    )
    assert proof["url"].endswith(".zip") and f"trial_{job}_" in proof["url"]
    assert table("Exchange", 3) == [
        x for x in _read(report.parent / "REVIEW_57/Exchange57.csv") if x["layout"] == m
    ]
    checks = defaultdict(list)
    for x in table("Checks", n):
        use = float(x["use"])
        assert math.isfinite(use) and math.isclose(
            use, float(x["demand"]) / float(x["limit"])
        )
        checks[x["check"]].append(use)
    peaks = table("Peaks", screens + (10 if nb else 7))
    assert len(peaks) == len(checks) and set(checks) == {x["check"] for x in peaks}
    for x in peaks:
        v = checks[x["check"]]
        assert len(v) == int(x["rows"]) and max(v) == float(x["use"])
        assert sum(u > 1 for u in v) == int(x["over"])
    assert sum(p["role"] == "Screen" and float(p["use"]) <= 1 for p in peaks) == screens
    assert sum(p["role"] == "Reference" and float(p["use"]) > 1 for p in peaks) == flags
    assert 1 < max(checks["coupling_shear"]) < 1.0001
    (coverage,) = table("Coverage", 1)
    assert (
        int(coverage["matched_samples"]) == 376
        and int(coverage["pmm_points"]) == 376 * 900
    )
    assert coverage["dynamic_joint_history"] == "UNAVAILABLE"
    beams = table("Beam", 750)
    assert len({x["beam"] for x in beams}) == 750
    assert all(float(b["width_mm"]) < float(b["depth_mm"]) <= 1200 for b in beams)
    receivers = table("Receiver", nr)
    assert len({x["beam"] for x in receivers}) == nr and "node" not in receivers[0]
    assert (
        max(receivers, key=lambda x: float(x["sampled_equivalent_use"]))["beam"]
        == "287"
    )
    columns = table("Column", 900)
    assert len({(x["column"], x["end"]) for x in columns}) == 900
    over = table("ColumnFlags", points)
    assert len({(x["column"], x["end"]) for x in over}) == ends
    assert sum(int(x["above"]) for x in columns) == points and all(
        float(x["ratio"]) > 1 for x in over
    )
    assert sum(float(x["ratio"]) > 1 for x in columns) == ends
    devices = table("Device", nd)
    assert len({x["tag"] for x in devices}) == nd
    assert math.isclose(
        sum(float(x["work_Fdu_kJ"]) for x in devices),
        float(w["device_kJ"]),
        abs_tol=0.001,
    )
    if nd:
        for k in ["force", "stroke"]:
            assert math.isclose(
                max(float(x[k + "_use"]) for x in devices),
                max(checks["damper_" + k]),
                rel_tol=1e-5,
            )
        assert all(int(x["states"]) == states for x in devices)
    cuts = table("WallCuts", 375)
    assert len({x["cut"] for x in cuts}) == 375
    assert all(
        float(x["gross_mm"]) == 600
        and float(x["plate_mm"]) == (55 if int(x["storey"]) <= 5 else 36)
        for x in cuts
    )
    assert sum(float(x["NMV_reference"]) > 1 for x in cuts) == nmv
    assert sum(float(x["RC_stress_reference"]) >= 1 for x in cuts) == rc
    (summary,) = table("WallSummary", 1)
    assert int(summary["state_cut_pairs"]) == 375 * states
    for key in ["NMV_reference", "RC_stress_reference", "plate_screen", "pier_screen"]:
        assert max(float(x[key]) for x in cuts) == float(summary[key])
    snaps = table("WallPeaks", 4875)
    assert len({(x["cut"], x["criterion"]) for x in snaps}) == 4875
    for x in snaps:
        for k in ["V_kN", "N_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm"]:
            assert (
                abs(
                    float(x["total_" + k])
                    - sum(float(x[p + "_" + k]) for p in ["rc", "plate", "link"])
                )
                < 1e-7
            )
    assert max(float(x["storey_screen"]) for x in table("WallFloors", 50)) < 1
    headers = table("WallHeaders", 100)
    assert sum(float(x["diagonal_shear_ref"]) > 1 for x in headers) == diag
    assert sum(float(x["sampled_combined_ref"]) > 1 for x in headers) == combined
    assert max(float(x["rotation_screen"]) for x in headers) < 1
    assert all(":" not in x["path"] for x in table("WallSources", 24))
    legs = table("Brace", nb)
    stem = report / f"Depth650_Review_59_{m}_{event}_XY"
    xlsx = stem.with_suffix(".xlsx")
    assert _hash(xlsx) == w["original_xlsx"]
    with ZipFile(xlsx) as z:
        assert z.testzip() is None
    book = load_workbook(xlsx, read_only=True, data_only=True)
    assert len(book.sheetnames) == (29 if nb and nd else 28)
    doc = Document(stem.with_suffix(".docx"))
    prose = " ".join(p.text for p in doc.paragraphs)
    assert (
        len(doc.inline_shapes) == pics
        and f"{flags} of {len(peaks)-screens} separate references" in prose
    )
    assert f"{max(float(x['ratio']) for x in columns):.5f}" in prose
    if nb:
        values = {
            str(row[1]): (row[10], row[7])
            for row in book["Braces"].iter_rows(
                min_row=5, max_row=4 + nb, values_only=True
            )
        }
        assert len(values) == nb
        for leg in legs:
            assert all(
                math.isclose(float(leg[k]), v, rel_tol=1e-7)
                for k, v in zip(
                    ("nominal_compression", "nominal_tension"), values[leg["brace"]]
                )
            )
        for row in table("BraceCounts", 12):
            limit = float(row["threshold"])
            pop = [x for x in legs if row["storey"] in ("all", x["storey"])]
            a, b = [
                {x["brace"] for x in pop if float(x[row["basis"] + "_" + k]) >= limit}
                for k in ["compression", "tension"]
            ]
            assert [len(x) for x in [pop, a, b, a & b, a | b]] == [
                int(row[k])
                for k in ["members", "compression", "tension", "both", "either"]
            ]
        ct = sum(v[0] >= 0.95 for v in values.values())
        assert (
            f"Of {nb} braces, {ct} reached 95%" in prose
            and f"0 of {nb} braces" not in prose
        )
    book.close()
    print(
        m,
        states,
        "states,",
        n,
        "check rows,",
        screens,
        "screens within,",
        flags,
        "references over,",
        ends,
        "column ends over,",
        nd,
        "devices,",
        nb,
        "braces",
    )


def _check():
    if not __debug__:
        raise ValueError("Keep assertions enabled")
    files = _read(here / "Evidence.csv")
    expected = (
        set(report.iterdir())
        | set((root / "docs/source" / here.relative_to(root)).glob("*.md"))
        | {f for f in here.iterdir() if f.is_file() and f.name != "Evidence.csv"}
    )
    assert len(files) == len(expected) and {root / i["path"] for i in files} == expected
    for item in files:
        path = root / item["path"]
        assert (
            len(_bytes(path)) == int(item["bytes"]) and _hash(path) == item["sha256"]
        ), path
    index = [x for x in _read(root / "REPORTS/INDEX.csv") if "/REVIEW_59/" in x["file"]]
    assert len(index) == 56 and {root / "REPORTS" / i["file"] for i in index} == set(
        report.iterdir()
    )
    for i in index:
        assert _hash(root / "REPORTS" / i["file"]) == i["sha256"]
    for m in cases:
        _layout(m)
    print(
        "Review 59 verified",
        len(files),
        "hashes, 56 indexed files and three archive receipts",
    )


if __name__ == "__main__":
    _check()
