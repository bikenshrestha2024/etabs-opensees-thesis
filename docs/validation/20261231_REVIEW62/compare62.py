"""[REF docs/source/docs/validation/20261231_REVIEW62/compare62.py.md]
Generate the read-only side-by-side Studio matrix from the published Review 62 tables.
"""

import csv
import math
from pathlib import Path
import sys

ROOT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
LAYOUTS = tuple("M" + str(i) for i in range(7))


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _load(folder):
    def get(name):
        candidates = list(folder.rglob(name + "62.csv"))
        (path,) = candidates
        return _rows(path)

    cols = get("ColumnEnvelope")
    active = [r["layout"] for r in cols]
    assert active == ["M0", "M2", "M4", "M5", "M6"]
    peaks = _rows(ROOT / "REVIEW_61/MemberChecks61.csv")
    assert len(peaks) == len({(x["layout"], x["check"]) for x in peaks}) == 146
    data = []

    def add(group, label, kind, items, explain, count=False):
        row = dict(group=group, check=label, kind=kind)
        for case in LAYOUTS:
            if case not in active:
                row[case] = "Pending"
            elif case not in items:
                assert group in ("FVD", "Brace")
                assert (group == "FVD" and case in ("M0", "M5")) or (
                    group == "Brace" and case in ("M0", "M2")
                )
                row[case] = "Absent"
            else:
                v = float(items[case])
                assert math.isfinite(v) and v >= 0
                row[case] = str(int(v)) if count else f"{v:.6f}"
        row["note"] = explain
        data.append(row)

    def key(records, name):
        return {
            m: max(float(x[name]) for x in records if x["layout"] == m) for m in active
        }

    def peak(family, name, k, kind="Screen"):
        selected = [r for r in peaks if r["check"] == k]
        assert selected and {x["role"] for x in selected} == {kind}, k
        add(
            family,
            name,
            kind,
            {r["layout"]: r["peak_use"] for r in selected},
            "Original T3 • " + selected[0]["unit"],
        )

    peak("Building", "Drift / 2.5%", "drift")
    add(
        "Column",
        "Confined P–M–M",
        "Sampled",
        key(cols, "sampled_confined_PMM_reported"),
        "Sampled simultaneous actions. Peak time was not exported.",
    )
    add(
        "Column",
        "Compression / 0.80 P₀",
        "Envelope",
        key(cols, "cap_080P0_use"),
        "Plain P₀ at the member’s actual bar area. M5 column 1009 at storey 2 governs.",
    )
    add(
        "Column",
        "Tension / steel yield",
        "Envelope",
        key(cols, "tension_use"),
        "No concrete tension credit. Separate from biaxial interaction.",
    )
    peak("Column", "Axial / 0.40 fck Ag", "column_axial", "Reference")
    add(
        "Column",
        "Over axial reference",
        "Count",
        key(cols, "over_reference"),
        "Member occurrences per layout. No overlap with flagged design P–M–M ends.",
        True,
    )
    for label, k in [("Core strain", "column_core"), ("Shear", "column_shear")]:
        peak("Column", label, k)
    u = get("RestraintBounds")
    for family, typ in [("Beam", "BEAM"), ("Wall", "WALL")]:
        selected = [r for r in u if r["region"].startswith(typ)]
        assert len(selected) == 5
        add(
            family,
            "Reduced restraint · strain",
            "Conditional",
            key(selected, "sample_over_conditional_limit_floor_upper"),
            "Upper bound at unchanged sampled compression. Requires an effective outer hoop in each direction.",
        )
    for g, l, k in [
        ("Beam", "Core strain", "beam_core"),
        ("Beam", "Shear and torsion", "beam_shear_torsion"),
        ("Wall", "Confined end strain", "wall_core"),
        ("Wall", "Composite pier shear", "wall_shear_pier"),
        ("Wall", "Pier RC reference", "wall_shear_pier_concrete"),
        ("Plate", "In-plane shear", "plate_shear"),
    ]:
        peak(g, l, k, next(x["role"] for x in peaks if x["check"] == k))
    plates = get("PlateSummary")
    for keyname, label, role, text in [
        (
            "original_09_peak",
            "N–M–V at 0.9 Fy",
            "Reference",
            "Peak over all saved steps. No fixed distribution of shear.",
        ),
        (
            "sampled_11",
            "N–M–V at 1.1 Fy",
            "Sampled",
            "Expected strength sensitivity at sampled times.",
        ),
        (
            "expected_lower",
            "1.1 Fy · lower bound",
            "Witness",
            "Concurrent signed extrema. An exceedance here is demonstrated.",
        ),
        (
            "expected_upper",
            "1.1 Fy · upper bound",
            "Conditional",
            "Bounds all steps. An upper bound above one alone is inconclusive.",
        ),
    ]:
        add("Plate", label, role, key(plates, keyname), text)
    headers = get("HeaderSummary")
    add(
        "Coupling",
        "V / nominal yield",
        "Reference",
        key(headers, "peak_shear_over_nominal"),
        "Full precision matters near the hinge plateau.",
    )
    add(
        "Coupling",
        "N–M–V / nominal",
        "Sampled",
        key(headers, "sampled_combined_nominal"),
        "Simultaneous recorded forces. Independent maxima are not added.",
    )
    peak("Coupling", "Hinge rotation", "coupling_turn")
    joints = get("JointSummary")
    for k, l in [
        ("base", "Bar forces"),
        ("side", "Incl. side bars"),
        ("side_415", "Side bars · 415 MPa"),
    ]:
        add(
            "Joint",
            l,
            "Conditional",
            key(joints, k + "_max_link_use"),
            "Supplemental link demand / assumed provision. No confinement uplift. 864 nonroof directions per window. No panel histories.",
        )
    for k, l in [
        ("brace_compression", "Compression / buckling"),
        ("brace_tension", "Tension / yield"),
        ("brace_shortening", "Shortening"),
        ("brace_extension", "Extension"),
        ("damper_force", "Force"),
        ("damper_stroke", "Stroke"),
    ]:
        peak(
            "Brace" if k.startswith("brace") else "FVD",
            l,
            k,
            next(x["role"] for x in peaks if x["check"] == k),
        )
    return data


def main(source, target):
    """[REF docs/source/docs/validation/20261231_REVIEW62/compare62.py.md] Build one frozen comparison without reading any queue or solver."""
    data = _load(source)
    with target.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
