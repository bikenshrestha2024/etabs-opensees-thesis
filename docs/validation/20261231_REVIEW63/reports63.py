"""[REF docs/source/docs/validation/20261231_REVIEW63/reports63.py.md]
Prepare public copies of two completed, verified Critical reports. No solver or queue calls.
"""

import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys
from docx import Document


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _copy(source, dest):
    with source.open("rb") as src, dest.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    assert _sha(source) == _sha(dest)


def _detail(m, source, dest, native):
    (window,) = _rows(source / "Review" / m / (m + "Window63.csv"))
    job = f"OutriggerBeamsT3_{m}_Gorkha_XY_ULS_1"
    assert (
        window["job"] == job
        and float(window["achieved_s"]) == 7.5
        and int(window["relaxed"]) == 0
    )
    office = native / job
    (receipt,) = (source / "Archive" / m).glob("*.zip.verified.json")
    proof = json.loads(receipt.read_bytes())
    assert proof["job"] == job and proof["finished_sha256"] == window["finished_sha256"]
    assert proof["model_sha256"] == window["model"] and proof["read_back_utc"]
    for fmt in ("docx", "xlsx"):
        assert _sha(office / ("Run_Report." + fmt)) == window["original_" + fmt]
    for name in (
        "Coverage",
        "Beam",
        "Column",
        "Axial",
        "Brace",
        "BraceCounts",
        "ColumnFlags",
        "MomentDemand",
        "Receiver",
    ):
        path = source / "Members" / m / (m + name + "63.csv")
        if name != "Receiver":
            _copy(path, dest / path.name)
        else:
            data = _rows(path)
            keys = [k for k in data[0] if k != "node"]
            with (dest / path.name).open("x", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, keys, lineterminator="\n")
                w.writeheader()
                w.writerows({k: r[k] for k in keys} for r in data)
    for name in ("Checks", "Peaks", "Strains", "Window", "Exchange"):
        path = source / "Review" / m / (m + name + "63.csv")
        _copy(path, dest / path.name)
    for name in ("Peaks", "Headers", "Summary", "Cuts", "Floors", "Sources", "Yield"):
        _copy(
            source / "Cuts" / m / (name + ".csv"), dest / (m + "Wall" + name + "63.csv")
        )
    title = f"Depth650_Review_63_{m}_Gorkha_XY"
    _copy(office / "Run_Report.xlsx", dest / (title + ".xlsx"))

    def table(name):
        return _rows(dest / (m + name + "63.csv"))

    peaks = {r["check"]: float(r["use"]) for r in table("Peaks")}
    counts = {
        float(r["threshold"]): r
        for r in table("BraceCounts")
        if r["basis"] == "nominal" and r["storey"] == "all"
    }
    nominal = counts[1]
    near = counts[0.95]
    (cover,) = (r for r in _rows(source / "Bounds/Cover63.csv") if r["layout"] == m)
    (wall,) = table("WallSummary")
    design = max(table("Column"), key=lambda r: float(r["ratio"]))
    (pm,) = (
        r
        for r in _rows(
            Path(
                "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/Column_Strength.csv"
            )
        )
        if r["run"] == job
    )
    doc = Document(office / "Run_Report.docx")
    head = doc.paragraphs[2]
    assert head.text == "Main results"
    head.paragraph_format.page_break_before = True
    add = head.insert_paragraph_before
    add(f"Review 63   /   {m}   •   Original four-leg interval", "Heading 1")
    add(
        f"All 21 numerical screens were within their limits over this 7.5 s window. Seven of 13 reference comparisons exceeded unity. These checks do not establish full-record performance."
    )
    add("Concrete and reinforcement", "Heading 2")
    add(
        f"M45 is the common cube grade. Confined core and wall-end properties vary by cage. Beam 287 at storey 13 reached a sampled cover strain of {float(cover['cover_compression']):.7f} at {cover['peak_record_s']} s. Its cover ratio was {float(cover['cover_ratio']):.5f} and concurrent core ratio was {float(cover['same_sample_core_ratio']):.5f}."
    )
    add(
        f"Column {design['column']} at storey {design['storey']} reached a design interaction of {float(design['ratio']):.5f}. The peak confined linear sum was {float(pm['M45_confined_use']):.5f} and the directional surface gave {float(pm['both_axes_use']):.5f}. These are separate comparisons at 376 sampled states."
    )
    add("Wall, coupling beams and braces", "Heading 2")
    add(
        f"Peak pier shear was {peaks['wall_shear_pier']:.5f} of capacity. The signed plate interaction at 0.9 Fy reached {float(wall['NMV_reference']):.5f}. Force balance at 375 cuts assumes perfect bond. Plate restraint remains open."
    )
    add(
        f"Coupling shear reached {peaks['coupling_shear']:.6f} of nominal yield. The sampled interaction reached {float(wall['sampled_combined_ref']):.5f} on the reduced design basis. Hinge rotation reached {peaks['coupling_turn']:.5f} of its plateau."
    )
    (old,) = [
        p
        for p in doc.paragraphs
        if "reached at least 95% of the buckling load" in p.text
    ]
    old.text = f"Of {near['members']} braces, {near['compression']} reached 95% of nominal compression resistance and {near['tension']} reached 95% of nominal tension resistance. The corresponding counts at full resistance were {nominal['compression']} and {nominal['tension']}."
    add(
        f"At storey 13, {nominal['compression']} of {nominal['members']} braces reached nominal compression resistance and {nominal['tension']} reached nominal tension resistance. This layout has no dampers. The next pages retain the automatic comparisons with brace counts checked numerically."
    )
    with (dest / (title + ".docx")).open("xb") as f:
        doc.save(f)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    source, native, dest = map(Path, sys.argv[1:])
    dest.mkdir(exist_ok=False)
    for m in ("M1", "M3"):
        _detail(m, source, dest, native)
