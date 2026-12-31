"""Verify the Review 60 publication offline.
[REF docs/source/docs/validation/20261231_REVIEW60/verify60.py.md]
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
report = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_60"
cases = {"M0": ("Loma-Prieta", 2258, 29329, 18, 6, 0, 8, 123, 0, 0, 35, 6, 55, 85, 85)}
archives = {
    "M0": (
        275325998,
        "9fb3e239d84cc3611c0fc693f95d9e4175c608e82b2aa97441b66ac6aae7b456",
    )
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
        path = report / f"{m}{key}60.csv"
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
        int(w["states"]) == states == int(w["steps"]) + 1 == 2201 + int(w["bisected"])
    )
    assert float(w["start_s"]) == float(original["start_s"])
    assert math.isclose(float(w["end_s"]) - float(w["start_s"]), 5.5)
    assert (
        float(w["achieved_s"]) == 5.5
        and float(w["tolerance"]) == 1e-7
        and int(w["relaxed"]) == 0
    )
    assert max(float(w["drift_X"]), float(w["drift_Y"])) < 0.025
    assert float(w["balance_error_max"]) < 0.0001
    _archive(m, job, w)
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
    peaks = table("Peaks", screens + 7)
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
        int(coverage["matched_samples"]) == 276
        and int(coverage["pmm_points"]) == 276 * 900
    )
    assert coverage["dynamic_joint_history"] == "UNAVAILABLE"
    beams = table("Beam", 750)
    assert len({x["beam"] for x in beams}) == 750
    assert all(float(b["width_mm"]) < float(b["depth_mm"]) <= 1200 for b in beams)
    assert not table("Receiver", nr) and int(coverage["receiver_count"]) == 0
    columns = table("Column", 900)
    assert len({(x["column"], x["end"]) for x in columns}) == 900
    over = table("ColumnFlags", points)
    assert len({(x["column"], x["end"]) for x in over}) == ends
    assert sum(int(x["above"]) for x in columns) == points and all(
        float(x["ratio"]) > 1 for x in over
    )
    assert sum(float(x["ratio"]) > 1 for x in columns) == ends
    assert not table("Device", nd)
    assert float(w["device_kJ"]) == 0
    assert nd == nb == int(coverage["devices"]) == int(coverage["braces"]) == 0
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
    stem = report / f"Depth650_Review_60_{m}_{event}_XY"
    xlsx = stem.with_suffix(".xlsx")
    assert _hash(xlsx) == w["original_xlsx"]
    with ZipFile(xlsx) as z:
        assert z.testzip() is None
    book = load_workbook(xlsx, read_only=True, data_only=True)
    assert len(book.sheetnames) == 27
    doc = Document(stem.with_suffix(".docx"))
    prose = " ".join(p.text for p in doc.paragraphs)
    assert (
        len(doc.inline_shapes) == pics
        and f"{flags} of {len(peaks)-screens} separate references" in prose
    )
    assert f"{max(float(x['ratio']) for x in columns):.5f}" in prose
    assert not legs and "26 of 168 beam schedules" in prose
    assert "51.37–62.13 MPa" in prose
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


def _archive(m, job, w):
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


def _confinement():
    def read(name):
        return _read(report / (name + "60.csv"))

    inputs = read("Confinement")
    done = {"M0", "M2", "M4", "M5", "M6"}
    assert len(inputs) == 7 and {x["layout"] for x in inputs} == {
        f"M{i}" for i in range(7)
    }
    frames = read("FrameCores")
    zones = read("WallZones")
    assert len(frames) == 172 and len(zones) == 6
    assert sum(int(x["declarations"]) for x in frames) == 181
    assert sum(int(x["piers"]) for x in zones) == 225
    assert sum(int(x["boundary_shells"]) for x in zones) == 1150
    assert sum(int(x["web_shells"]) for x in zones) == 2050
    for x in frames + zones:
        assert float(x["fcc_MPa"]) > float(x["plain_MPa"]) == 36
        assert float(x["eps_cu"]) > float(x["eps_cc"]) > 0
        assert math.isclose(float(x["margin"]), float(x["eps_cu"]) - float(x["eps_cc"]))
    beams = [x for x in frames if x["family"] == "BEAM"]
    columns = [x for x in frames if x["family"] == "COLUMN"]
    assert len(beams) == 168 and len(columns) == 4
    assert sum(int(x["elements"]) for x in beams) == 3300
    assert sum(int(x["elements"]) for x in columns) == 450
    check = [
        x
        for x in beams
        if 2 * (int(x["legs_y"]) + int(x["legs_z"])) - 4 > int(x["bar_count"])
    ]
    assert len(check) == 26 and sum(int(x["elements"]) for x in check) == 1366
    flagged = read("BeamRestraint")
    assert len(flagged) == 682 and len({(x["beam"], x["zone"]) for x in flagged}) == 682
    assert (
        len({x["beam"] for x in flagged}) == 342
        and len({x["section"] for x in flagged}) == 26
    )
    assert sum(int(x["pieces"]) for x in flagged) == 1366
    assert all(int(x["model_positions"]) > int(x["section_bars"]) for x in flagged)
    floors = {x["beam"]: int(x["storey"]) for x in read("M0Beam")}
    assert {floors[x["beam"]] for x in flagged} == set(range(1, 13)) | {25}
    for x in zones:
        assert float(x["plate_mm"]) + float(x["net_RC_mm"]) == 600
        model = 2 * (int(x["model_nw"]) + int(x["model_nd"])) - 4
        assert (model, int(x["end_bars"])) == {
            2000: (14, 6),
            4000: (14, 12),
            6000: (16, 18),
        }[float(x["length_mm"])]
    for x in inputs:
        assert x["evidence"] == (
            "Completed window" if x["layout"] in done else "Prepared only"
        )
        assert [
            int(x[k])
            for k in (
                "grade_MPa",
                "plain_MPa",
                "fy_MPa",
                "beam_pieces",
                "columns",
                "wall_piers",
                "confined_end_shells",
                "plain_web_shells",
                "shear_hinges",
            )
        ] == [45, 36, 550, 3300, 450, 225, 1150, 2050, 100]
        for group, items in (("beam", beams), ("column", columns), ("wall_end", zones)):
            for label, fn in (("min", min), ("max", max)):
                assert float(x[f"{group}_{label}_MPa"]) == fn(
                    float(y["fcc_MPa"]) for y in items
                )
            assert math.isclose(
                float(x[group + "_min_margin"]), min(float(y["margin"]) for y in items)
            )
    hoops = read("HeaderHoops")
    assert (
        len(hoops) == 4
        and sum(int(x["beams"]) for x in hoops) == 100
        and all(x["separate_confined_core"] == "No" for x in hoops)
    )
    strains = read("Strains")
    assert len(strains) == 30 and {x["layout"] for x in strains} == done
    assert len({(x["layout"], x["region"], x["material"]) for x in strains}) == 30
    assert all(
        float(x["max_over_peak_strain"]) < 1
        for x in strains
        if x["material"] == "confined"
    )
    assert {
        x["layout"]
        for x in strains
        if x["region"] == "BEAM"
        and x["material"] == "plain"
        and float(x["max_over_peak_strain"]) > 1
    } == done
    sources = read("SourcesConfinement")
    assert len(sources) == 82 and all(len(x["sha256"]) == 64 for x in sources)
    print("7 input sets, 5 completed windows, 172 frame schedules and 6 wall groups")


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
    index = [x for x in _read(root / "REPORTS/INDEX.csv") if "/REVIEW_60/" in x["file"]]
    assert len(index) == 23 and {root / "REPORTS" / i["file"] for i in index} == set(
        report.iterdir()
    )
    for i in index:
        assert _hash(root / "REPORTS" / i["file"]) == i["sha256"]
    _confinement()
    for m in cases:
        _layout(m)
    print(
        "Review 60 verified",
        len(files),
        "hashes, 23 indexed files and one archive receipt",
    )


if __name__ == "__main__":
    _check()
