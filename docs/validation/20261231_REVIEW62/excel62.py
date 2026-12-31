"""Rebuild Trial3_Review62.xlsx from repo root using the bundled Python.
[REF docs/source/docs/validation/20261231_REVIEW62/excel62.py.md]

Arguments: Review 62 tables directory, fresh output directory, bundled Node executable,
spreadsheet container_tools directory. Table input may be flat or grouped by discipline.
Review 61 summaries are read from the repository. Only pinned source tables are used.
"""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
LAYOUTS = ("M0", "M2", "M4", "M5", "M6")
PINS = {
    "MemberChecks61": "c716095cbee27b7bd69f12e63b8271649bebd7969cc1a7f021e77e6ef19d8506",
    "ColumnBasis61": "56b98b09af7277b2c372572c87b9a2c3a01218cb6ed7b288c6ece724b50cf4b4",
    "ColumnCages62": "620fc61c3d029aa66a15de0da2b119038e74fac009370334a7287f5c628a2a97",
    "ColumnDemand62": "0ccdfc800cda1197fb29f59676505f010afe2360efd8ad1b02f83e1b09963c3b",
    "ColumnEnvelope62": "7185877b03f6285b1d06e1565d96a50983653c95148c9b7a143a38f44e08d40f",
    "BeamRestraint62": "1501a0a381fbd8e72265bec99c21b3bda6ca5eb7be3418f5bb0d3dca7b7af90f",
    "RestraintBounds62": "366c4da711bc928b49581e7fab248f73a3a87a1b6473537b288a7b268b2c85d5",
    "WallRestraint62": "d42c117db94ce20c74d2f32e4ee0ec71dcb14a9fcb42e110b7f1422355c89c35",
    "JointCages62": "c881021b86803695f551116276075f38e1f152bc3308b8dd4e6aaca34f869cb7",
    "JointDirections62": "2d82b0b9f5684696ac89e967bf626d00f5c14b86cf39205e64376cb1fe2c8f0c",
    "JointSummary62": "683f5bb0aded554f98d202c692b62bf05d6ae511fb76e3979c8ce7500a8f90a8",
    "PlateFlags62": "59440ebd5e5fa8e97e686427f67fe64835815f0492dbd776d58e86204d39841e",
    "PlateSummary62": "d8ae868ffce249c7b76cb40679f7fbcf850b8e58a32aa3369fea18f960afd37e",
    "HeaderSummary62": "77e04d6a01cdee3a668f42cf0ab0c830a282fbc83c96a0ef7c17249f2a1c8f6d",
}


def _load(folder):
    data = {}
    for key, pin in PINS.items():
        source = BASE / "REVIEW_61" if key.endswith("61") else folder
        (path,) = source.rglob(key + ".csv")
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError(f"Source version changed: {path}")
        data[key] = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    return data


N = "#,##0"
F = "#,##0.00"
R = "0.00000"
STRAIN = "0.000000"


def _sheet(name, title, scope, widths=None, headers=None):
    return dict(
        name=name,
        title=title,
        scope=scope,
        widths=widths or [51] + [15] * 5,
        headers=headers or ["Measure", *LAYOUTS],
        groups=[],
        notes=[],
    )


def _group(s, label, source, rows):
    s["groups"].append(dict(label=label, source=source, rows=list(rows)))


def _row(label, numbers, fmt=R):
    vals = [label] + list(numbers)
    return dict(v=vals, fmts=["@"] + [fmt] * (len(vals) - 1), mark=fmt in (R, STRAIN))


def _fields(records, specs):
    for label, key, fmt in specs:
        yield _row(
            label, ((r[key] if fmt == "@" else float(r[key])) for r in records), fmt
        )


def _order(rows):
    assert len(rows) == 5 and {r["layout"] for r in rows} == set(LAYOUTS)
    return sorted(rows, key=lambda r: r["layout"])


def _columns(data):
    c = _order(data["ColumnEnvelope62"])
    d = data["ColumnDemand62"]
    b = _order(data["ColumnBasis61"])
    g = sorted(data["ColumnCages62"], key=lambda r: int(r["bars"]))
    assert len(d) == 21 and sum(int(t["columns"]) for t in g) == 450
    for r, old in zip(c, b, strict=True):
        assert int(r["PMM_flags"]) == sum(
            int(t["flags"]) for t in d if t["layout"] == r["layout"]
        )
        assert r["sampled_confined_PMM_reported"] == old["confined_reported"]
    s = _sheet(
        "Columns",
        "Column forces and axial limits",
        "All 450 columns per layout. The recorded axial extrema and the sampled interaction come from separate tables.",
    )
    _group(
        s,
        "Independent axial checks on recorded force envelopes",
        "ColumnEnvelope62.csv and ColumnCages62.csv",
        _fields(
            c,
            [
                ("Maximum compression (kN)", "max_compression_kN", F),
                ("Members with compression and tension", "reversed", N),
                ("Peak compression / (0.80 P₀)", "cap_080P0_use", R),
                ("Governing column for 0.80 P₀", "cap_080P0_column", "@"),
                ("Governing storey", "cap_080P0_storey", N),
                ("Peak compression / confined axial strength", "confined_use", R),
                ("Peak tension / (Fy As)", "tension_use", R),
                ("Governing column in tension", "tension_column", "@"),
                ("Governing storey", "tension_storey", N),
            ],
        ),
    )
    _group(
        s,
        "Sampled column ends and curve coverage",
        "ColumnEnvelope62.csv and ColumnBasis61.csv",
        _fields(
            c,
            [
                ("Sampled compression / (0.80 P₀)", "sampled_080P0_reported", R),
                (
                    "Ends in tension at peak design interaction",
                    "tensile_at_design_peak",
                    N,
                ),
                ("Ends at zero axial force at that peak", "zero_at_design_peak", N),
                ("Samples above the design reference", "PMM_flags", N),
                ("Members above the design reference", "flagged_members", N),
                (
                    "Distance to tension end of curve (kN)",
                    "tension_curve_reserve_kN",
                    F,
                ),
                (
                    "Distance to compression end of curve (kN)",
                    "compression_curve_reserve_kN",
                    F,
                ),
            ],
        ),
    )
    _group(
        s,
        "Axial stress comparison at fixed recorded forces",
        "ColumnEnvelope62.csv",
        _fields(
            c,
            [
                ("0.40 fck Ag at M45 and 1,300 mm (kN)", "reference_kN", N),
                ("Members above this comparison", "over_reference", N),
                ("Highest storey above this comparison", "highest_storey_over", N),
                ("Also above the design interaction reference", "shared_with_axial", N),
                ("0.40 fck Ag at M50 and 1,400 mm (kN)", "fixed_force_ceiling_kN", N),
                ("Members still above at fixed force", "over_ceiling", N),
            ],
        ),
    )
    s["notes"] = [
        "The 0.40 fck Ag reference uses the cube grade for factored design actions. The archived forces include gravity.",
        "The M50 comparison holds force fixed. A different column would also change the building response.",
        "P₀ uses plain concrete. Confined axial strength uses the core after cover loss plus reinforcement.",
        "The curve distances describe the axial range only. A positive distance cannot establish bending resistance.",
    ]
    t = _sheet(
        "Column ends",
        "Simultaneous demand at the 21 flagged column ends",
        "Each row covers design interaction above 1. N is positive in compression. The time belongs to the largest |My| + |Mz|.",
        [19, 11, 10, 11, 14, 14, 14, 16, 14, 11],
        [
            "Column / end",
            "Storey",
            "Flags",
            "Tension",
            "Min N (kN)",
            "Max N (kN)",
            "Sum (kN·m)",
            "N at sum (kN)",
            "Record (s)",
            "Bars",
        ],
    )
    for case in LAYOUTS:
        part = [r for r in d if r["layout"] == case]
        if part:
            _group(
                t,
                case,
                "ColumnDemand62.csv",
                [
                    dict(
                        v=[
                            r["column"] + " / " + r["end"],
                            int(r["storey"]),
                            int(r["flags"]),
                            int(r["tensile"]),
                            float(r["min_N_kN"]),
                            float(r["max_N_kN"]),
                            float(r["max_required_M_kNm"]),
                            float(r["simultaneous_N_kN"]),
                            float(r["required_M_record_s"]),
                            int(r["bars"]),
                        ],
                        fmts=["@", N, N, N, F, F, F, F, "0.000", N],
                    )
                    for r in part
                ],
            )
    t["notes"] = [
        "M6 has no sampled design interaction above 1. Tension counts apply only to the flagged samples.",
        "The moment sum is the simultaneous demand in the linear biaxial comparison. Its maximum can differ from peak interaction.",
        "The archived confined interaction peaks have no exported times. Reproducing their exact values requires the section curves.",
    ]
    return s, t


def _cages(data):
    s = _sheet(
        "Cages",
        "Installed column and wall end reinforcement",
        "Column limits use actual bar areas. Wall end comparisons keep the confined core geometry of each pier group.",
        [45, 18, 18, 18, 19],
        ["Column cage", "20Ø36", "28Ø36", "48Ø36", "12Ø36 + 44Ø40"],
    )
    cages = sorted(data["ColumnCages62"], key=lambda t: int(t["bars"]))
    links = sorted(data["JointCages62"], key=lambda t: int(t["bars"]))
    assert (
        [r["bars"] for r in cages]
        == [r["bars"] for r in links]
        == ["20", "28", "48", "56"]
    )
    _group(
        s,
        "Column geometry and pure axial strengths",
        "ColumnCages62.csv",
        _fields(
            cages,
            [
                ("Columns per layout", "columns", N),
                ("Longitudinal steel (mm²)", "steel_mm2", F),
                ("Core area to hoop centreline (mm²)", "core_mm2", N),
                ("Confined peak stress (MPa)", "fcc_MPa", F),
                ("Steel yield in tension (kN)", "tension_kN", F),
                ("Plain concrete and steel (kN)", "plain_kN", F),
                ("Confined core and steel (kN)", "confined_kN", F),
                ("0.80 P₀ using plain concrete (kN)", "cap_080P0_kN", F),
            ],
        ),
    )
    _group(
        s,
        "Hoop assumption within the joint",
        "JointCages62.csv",
        _fields(
            links,
            [
                ("Hoop diameter (mm)", "diameter_mm", N),
                ("Pitch (mm)", "pitch_mm", N),
                ("Legs", "legs", N),
                ("Minimum area / provided at Fe550", "Ash_use_550", R),
                ("Same comparison at 415 MPa", "Ash_use_415_sensitivity", R),
            ],
        ),
    )
    for floors in ("1-5", "6-25"):
        part = [t for t in data["WallRestraint62"] if t["storeys"] == floors]
        assert len(part) == 3
        rows = [
            _row(
                "Pier length (mm)",
                ["Ends", "Bars per end", "Plate (mm)", "Core (MPa)"],
                "@",
            )
        ]
        rows += [
            dict(
                v=[
                    f"{float(t['pier_mm']):,.0f}",
                    int(t["ends"]),
                    f"{t['bars_per_end']}Ø{float(t['bar_mm']):g}",
                    int(float(t["plate_mm"])),
                    float(t["T3_fcc_MPa"]),
                ],
                fmts=["@", N, "@", N, F],
            )
            for t in part
        ]
        _group(
            s,
            "Wall ends on storeys " + floors.replace("-", "–"),
            "WallRestraint62.csv",
            rows,
        )
    s["notes"] = [
        "The wall has two curtains and a central steel plate. The calculated core strength relies on the assumed hoop restraint.",
        "Each column strength is for pure axial loading. Bending with axial load needs its own interaction check.",
    ]
    return s


def _restraint(data):
    s = _sheet(
        "Restraint",
        "How assumed confinement affects strain comparisons",
        "These bounds keep the recorded response fixed. The outer hoop and the conditional strain floor are sensitivity assumptions.",
    )
    for name, key in (("Beam", "BEAM"), ("Wall end", "WALL_END_ZONE")):
        series = _order([r for r in data["RestraintBounds62"] if r["region"] == key])
        _group(
            s,
            name + " strain bounds",
            "RestraintBounds62.csv",
            _fields(
                series,
                [
                    ("Original strain / assigned limit", "T3_native_ratio", R),
                    ("Upper bound on recorded strain", "native_strain_upper", STRAIN),
                    ("Sampled compression strain", "sampled_compression", STRAIN),
                    (
                        "Recorded bound / outer hoop peak strain",
                        "native_over_outer_only_peak_upper",
                        R,
                    ),
                    (
                        "Recorded bound / outer hoop limit",
                        "native_over_outer_only_limit_upper",
                        R,
                    ),
                    (
                        "Sample bound / outer hoop limit",
                        "sample_over_outer_only_limit_upper",
                        R,
                    ),
                    (
                        "Sample bound / conditional strain floor",
                        "sample_over_conditional_limit_floor_upper",
                        R,
                    ),
                ],
            ),
        )
    beams = data["BeamRestraint62"]
    walls = data["WallRestraint62"]
    assert sum(int(r["pieces"]) for r in beams) == 3300
    assert sum(int(r["piers"]) for r in walls) == 225
    count = lambda k: sum(int(r["zones"]) for r in beams if r["T3_geometry"] == k)
    changed = sum(
        int(r["zones"]) for r in beams if r["T3_legs_y"] != r["schedule_legs_y"]
    )
    assert changed == 84
    s["notes"] = [
        "Peak strain marks peak concrete stress. It is distinct from the terminal strain used in the limit comparison.",
        "The native beam estimate uses corner bars. Wall results cover web and end panels. Samples can represent other locations.",
        f"Beam zones in Trial 3 include {count('Face count short')} with too few face bars and {count('No exact alignment')} without exact alignment.",
        f"The other {count('Tangent lines available')} zones have possible tangent lines. Placement remains unverified.",
        "Only 28 storey 13 beams change from four to six legs in the later schedule. The 770-zone sketch remains untested.",
        f"The six pier groups cover {sum(int(r['ends']) for r in walls)} wall ends. Restraint through the steel plate remains unverified.",
    ]
    return s


def _joints(data):
    g, d, j = data["JointCages62"], data["JointDirections62"], data["JointSummary62"]
    assert len(g) == 4 and len(d) == 900 and len(j) == 14
    assert not any(int(r["direct_joint_histories"]) for r in j)
    s = _sheet(
        "Joints",
        "Joint shear bounds and hoop assumptions",
        "Each axis covers 432 upper column ends and 18 roof joints. Direct joint histories are unavailable.",
    )
    for axis in "XY":
        rows = _order(
            [x for x in j if x["layout"] in LAYOUTS and x["direction"] == axis]
        )
        _group(
            s,
            f"Axis {axis} link demand / assumed link area",
            "JointSummary62.csv. The 415 MPa case is a sensitivity.",
            _fields(
                rows,
                [
                    ("Base bound at Fe550", "base_max_link_use", R),
                    ("Column below the governing joint", "base_column_below", "@"),
                    ("Base with face confinement credit", "faces_max_link_use", R),
                    (
                        "Heavier half of bars including side bars",
                        "side_max_link_use",
                        R,
                    ),
                    ("Column below this joint", "side_column_below", "@"),
                    (
                        "Heavier half with face confinement credit",
                        "side_faces_max_link_use",
                        R,
                    ),
                    ("Heavier half at 415 MPa", "side_415_max_link_use", R),
                    ("Directions above 1 at 415 MPa", "side_415_above_1", N),
                ],
            ),
        )
    _group(
        s,
        "Separate elastic comparison",
        "JointSummary62.csv",
        _fields(
            _order([x for x in j if x["layout"] in LAYOUTS and x["direction"] == "X"]),
            [("Both axes, elastic peak ratio", "T3_elastic_combined_max_both_axes", R)],
        ),
    )
    extra = [x for x in j if x["layout"] not in LAYOUTS and x["direction"] == "X"]
    assert all(not int(r["upper_end_bounds"]) for r in extra)
    s["notes"] = [
        "The upper column shear bound is adverse. No direct distortion, anchorage or cyclic panel history is available.",
        "The base case assumes the weaker adjacent hoop cage continues through the joint. Its actual placement remains unverified.",
        "Face confinement and the heavier rebar grouping are separate sensitivities. They use the same recorded response.",
        "At 300 mm assumed cells, the highest hoop requirement / area is "
        f"{max(float(r['Ash_use_550']) for r in g):.5f} at Fe550 and {max(float(r['Ash_use_415_sensitivity']) for r in g):.5f} at 415 MPa.",
        "Elastic only for "
        + " and ".join(
            f"{r['layout']} ({float(r['T3_elastic_combined_max_both_axes']):.5f})"
            for r in extra
        )
        + ". Neither layout has a completed window in this comparison.",
    ]
    return s


def _walls(data):
    p, h = _order(data["PlateSummary62"]), _order(data["HeaderSummary62"])
    flags = data["PlateFlags62"]
    assert len(flags) == 29 and len({(f["layout"], f["cut"]) for f in flags}) == 29
    for r in p:
        here = [x for x in flags if x["layout"] == r["layout"]]
        assert int(r["over_09"]) == len(here)
        assert (
            int(r["above"]) + int(r["uncertain"]) + int(r["within_bound"])
            == int(r["cuts"])
            == 375
        )
        assert max(float(x["design_peak"]) for x in here) == float(
            r["original_09_peak"]
        )
    s = _sheet(
        "Walls",
        "Steel plate interaction and coupling beam forces",
        "Each layout covers 375 wall cuts and 100 coupling beams. The numerical model assumes full composite action.",
    )
    _group(
        s,
        "Plate interaction at three strength levels",
        "PlateSummary62.csv",
        _fields(
            p,
            [
                ("All states at 0.9 Fy", "original_09_peak", R),
                ("Cuts above 1 at 0.9 Fy", "over_09", N),
                ("Lower bound at nominal Fy", "nominal_lower", R),
                ("Sampled interaction at 1.1 Fy", "sampled_11", "0.000000"),
                ("Lower bound from saved extrema at 1.1 Fy", "expected_lower", R),
                ("Upper bound at 1.1 Fy", "expected_upper", R),
                ("Cuts bounded at or below 1", "within_bound", N),
                ("Cuts above 1", "above", N),
                ("Cuts unresolved", "uncertain", N),
            ],
        ),
    )
    _group(
        s,
        "Coupling beam rotation and shear",
        "HeaderSummary62.csv",
        _fields(
            h,
            [
                ("Hinges classified as yielded", "yield_class_count", N),
                ("Peak rotation / start of strength loss", "peak_rotation_ratio", R),
                ("Beam governing rotation", "rotation_beam", "@"),
                ("Peak shear / nominal strength", "peak_shear_over_nominal", R),
                ("Beams above design shear", "over_design_shear", N),
                (
                    "Sampled combined force / design strength",
                    "sampled_combined_design",
                    R,
                ),
                (
                    "Sampled combined force / nominal strength",
                    "sampled_combined_nominal",
                    R,
                ),
                (
                    "Beams above the combined nominal reference",
                    "sampled_over_nominal",
                    N,
                ),
            ],
        ),
    )
    _group(
        s,
        "Simultaneous actions at the sampled combined peak",
        "HeaderSummary62.csv",
        _fields(
            h,
            [
                ("Coupling beam", "combined_beam", "@"),
                ("Storey", "storey", N),
                ("Record time (s)", "record_s", "0.000"),
                ("Shear term (kN)", "shear_term_kN", F),
                ("Moment term (kN)", "moment_term_kN", F),
                ("Axial term (kN)", "axial_term_kN", F),
                ("Nominal force (kN)", "nominal_kN", F),
            ],
        ),
    )
    s["notes"] = [
        "The 1.1 Fy comparison uses 13 saved extrema per cut and an upper bound from the 0.9 Fy peak.",
        "Samples and saved extrema cover different instants. The sampled value may be larger than the extrema-based lower bound.",
        "Rotation stays below its limit. Combined force exceeds the nominal comparison in every layout.",
    ]
    t = _sheet(
        "Plate cuts",
        "The 29 cuts above the 0.9 Fy reference",
        "The range at 1.1 Fy brackets the peak. Times refer to the saved state used for the lower bound.",
        [29, 11, 10, 14, 14, 15, 15, 18, 14],
        [
            "Cut",
            "Storey",
            "mm",
            "0.9 Fy",
            "Fy lower",
            "1.1 Fy low",
            "1.1 Fy high",
            "At 1.1 Fy",
            "Record (s)",
        ],
    )
    for case in LAYOUTS:
        part = [r for r in flags if r["layout"] == case]
        _group(
            t,
            case,
            "PlateFlags62.csv",
            [
                dict(
                    v=[
                        r["cut"],
                        int(r["storey"]),
                        int(float(r["plate_mm"])),
                        float(r["design_peak"]),
                        float(r["nominal_witness"]),
                        float(r["expected_lower"]),
                        float(r["expected_upper"]),
                        r["expected_status"],
                        float(r["record_s"]),
                    ],
                    fmts=["@", N, N, R, R, R, R, "@", "0.00000"],
                    flag=r["expected_status"],
                )
                for r in part
            ],
        )
    t["notes"] = [
        "A lower bound above 1 establishes an exceedance for this comparison. An interval crossing 1 leaves the cut unresolved.",
        "The wall has a central 55 mm plate on storeys 1–5 and a 36 mm plate above. Full bond remains an assumption.",
    ]
    return s, t


def _overview(data):
    s = _sheet(
        "Overview",
        "Trial 3  |  Where member checks remain open",
        "Review 62 uses five completed XY windows. Amber marks ratios above 1. The results do not establish design approval.",
        [51] + [15] * 6,
        ["Demand / reference", *LAYOUTS, "Highest"],
    )
    s["top"] = True
    values = {
        (r["layout"], r["check"]): float(r["peak_use"]) for r in data["MemberChecks61"]
    }

    def old(label, key):
        return _row(label, (values.get((layout, key), "Absent") for layout in LAYOUTS))

    def current(label, tab, field):
        return _row(label, (float(r[field]) for r in _order(data[tab])))

    _group(
        s,
        "Columns",
        "ColumnBasis61.csv, MemberChecks61.csv and ColumnEnvelope62.csv",
        [
            current(
                "Sampled interaction, design basis", "ColumnBasis61", "design_peak"
            ),
            current(
                "Sampled interaction, plain M45", "ColumnBasis61", "plain_reported"
            ),
            current(
                "Sampled interaction, confined M45",
                "ColumnEnvelope62",
                "sampled_confined_PMM_reported",
            ),
            old("Compression / (0.40 fck Ag)", "column_axial"),
            current(
                "Compression / (0.80 P₀), envelope", "ColumnEnvelope62", "cap_080P0_use"
            ),
            old("Confined core strain / limit", "column_core"),
            old("Column shear / design strength", "column_shear"),
        ],
    )
    _group(
        s,
        "Walls, central steel plate and coupling beams",
        "MemberChecks61.csv, PlateSummary62.csv and HeaderSummary62.csv",
        [
            old("Pier shear / plate resistance", "wall_shear_pier"),
            old("Plate shear / reduced resistance", "plate_shear"),
            current(
                "Plate interaction, all states at 0.9 Fy",
                "PlateSummary62",
                "original_09_peak",
            ),
            current(
                "Plate interaction, lower bound at 1.1 Fy",
                "PlateSummary62",
                "expected_lower",
            ),
            current(
                "Plate interaction, upper bound at 1.1 Fy",
                "PlateSummary62",
                "expected_upper",
            ),
            current(
                "Coupling beam rotation / limit",
                "HeaderSummary62",
                "peak_rotation_ratio",
            ),
            current(
                "Combined force / nominal strength",
                "HeaderSummary62",
                "sampled_combined_nominal",
            ),
        ],
    )
    _group(
        s,
        "Drift, beams, braces and viscous dampers",
        "Review 61, MemberChecks61.csv. Original Trial 3 response.",
        [
            old("Drift / 2.5%", "drift"),
            old("Beam core strain / limit", "beam_core"),
            old("Beam shear with torsion / design strength", "beam_shear_torsion"),
            old("Brace compression / nominal buckling", "brace_compression"),
            old("Brace tension / nominal yield", "brace_tension"),
            old("Post-buckling shortening / allowance", "brace_shortening"),
            old("Damper force with margin / 3,000 kN", "damper_force"),
            old("Damper stroke with margin / 125 mm", "damper_stroke"),
        ],
    )
    s["notes"] = [
        "M0 and M4 used Loma Prieta. M2 used Kocaeli. M5 and M6 used Gorkha. Each window covers part of the record.",
        "Confinement improves the sampled column comparison. It does not change the cube grade in the separate axial stress check.",
        "At 1.1 Fy, one M2 plate cut is above 1. Two more cuts remain unresolved. See Plate cuts for locations.",
        "The 50 MPa limit applies to cube strength. Trial 3 used 0.8 × 45 = 36 MPa unconfined and stronger confined cores.",
        "Checks carried from Review 61 retain original strengths, including the four-leg beams at storey 13.",
    ]
    return s


NODE = r"""
import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const lib=createRequire(process.execPath).resolve('@oai/artifact-tool');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(lib).href);
let input='';
for await (const chunk of process.stdin) input+=chunk;
const data=JSON.parse(input);
const book=Workbook.create();
const font={name:'Helvetica Neue',size:10,color:'#223E56'};
const col=i=>String.fromCharCode(66+i);
for (const d of data) {
  const s=book.worksheets.add(d.name);
  s.showGridLines=false;
  const last=col(d.widths.length-1);
  const get=ref=>s.getRange(ref);
  const cell=(ref,x)=>get(ref).values=[[x]];
  const row=i=>get('B'+i+':'+last+i);
  const block=get('A2:'+last+d.end);
  block.format.font=font;
  block.format.rowHeight=14;
  block.format.verticalAlignment='center';
  get('A2').format.columnWidth=2.83203125;
  d.widths.forEach((w,j)=>get(col(j)+'2').format.columnWidth=w);
  row(2).format.borders={bottom:{style:'thin',color:'#33718A'}};
  get('B2').format.rowHeight=23;
  get('B2').format.font={...font,bold:true,size:14};
  cell('B2',d.title); cell('B3',d.name); cell('B5',d.scope);
  get('B5').format.font={...font,italic:true};
  row(6).values=[d.headers];
  row(6).format={fill:'#F2F2F2',font:{...font,bold:true},horizontalAlignment:'center',verticalAlignment:'center'};
  s.freezePanes.freezeRows(6);
  let i=7;
  for (const g of d.groups) {
    cell('A'+i,'x');
    get('A'+i).format.font={...font,color:'#ADC2CF'};
    cell('B'+i,g.label);
    row(i).format={fill:'#DFEBF1',font:{...font,bold:true}};
    if(g.source) book.notes.add({id:s.name+i,target:{cell:{sheetName:s.name,sheetId:s.sheetId,address:'B'+(i+1)}},
      authorId:'',createdAt:'',body:{plainText:g.source}});
    ++i;
    for(const r of g.rows) {
      row(i).values=[r.v];
      get('C'+i+':'+last+i).format.horizontalAlignment='right';
      r.fmts.forEach((fmt,k)=>get(col(k)+i).setNumberFormat(fmt));
      if(d.top) {
        get('H'+i).formulas=[['=MAX(C'+i+':G'+i+')']];
        get('H'+i).format.font={...font,bold:true};
      }
      if(r.flag && r.flag!=='Within bound') get('I'+i).format={fill:r.flag==='Above'?'#FBE1D7':'#FDEAD2',font:{...font,bold:true,color:'#893D13'}};
      if(r.mark) get('C'+i+':'+last+i).conditionalFormats.addCustom('AND(COUNT(C'+i+')=1,C'+i+'>1)',
        {fill:'#FDEAD2',font:{bold:true,color:'#943D13'}});
      i++;
    }
  }
  for(const t of d.notes) cell('B'+(i++),t);
}
book.recalculate();
console.log((await book.inspect({kind:'table',range:'Overview!B8:H10',include:'values,formulas',tableMaxRows:3,tableMaxCols:7})).ndjson);
console.log((await book.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:10}})).ndjson);
for (const d of data) {
  const image=await book.render({sheetName:d.name,range:'A1:'+col(d.widths.length-1)+d.end,format:'png',scale:1});
  await fs.writeFile(d.name+'.png',new Uint8Array(await image.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(book)).save('Trial3_Review62.xlsx');
"""


def _verify(f, tools, sheets):
    common = ["--middle"]
    style = []
    for sheet in sheets:
        name, last = sheet["name"], chr(65 + len(sheet["widths"]))
        common += ["--print-output", name]
        style += [
            "--title",
            f"{name}!B2:{last}2",
            "--gutter",
            name + "!A",
            "--neutral-header",
            f"{name}!B6:{last}6",
        ]
    for tool, flags in (
        ("set_default_font", common),
        ("check_style", common + style),
        ("check_formulas", []),
        ("check_worksheet_order", []),
    ):
        invoke = [sys.executable, "-B", "-X", "utf8"]
        if tool == "set_default_font" and os.name == "nt" and not hasattr(os, "fchmod"):
            # Windows Python lacks POSIX file mode bits on a temporary file descriptor.
            invoke += [
                "-c",
                "import runpy,sys,os;sys.argv.pop(0);"
                "sys.path.insert(0,os.path.dirname(sys.argv[0]));"
                "os.fchmod=lambda fd,mode:None;runpy.run_path(sys.argv[0],run_name='__main__')",
            ]
        subprocess.run(
            [*invoke, str(tools / (tool + ".py")), str(f), *flags], check=True
        )
    assert f.stat().st_size < 4_000_000
    with ZipFile(f) as book:
        assert book.testzip() is None
        for i, sheet in enumerate(sheets, 1):
            root = ET.fromstring(book.read(f"xl/worksheets/sheet{i}.xml"))
            values = {c.get("r"): c.findtext("{*}v") for c in root.iterfind(".//{*}c")}
            assert not root.findall(".//{*}c[@t='e']")
            idx = 7
            for g in sheet["groups"]:
                idx += 1
                for row in g["rows"]:
                    for j, v in enumerate(row["v"], 66):
                        if isinstance(v, (float, int)):
                            assert abs(float(values[f"{chr(j)}{idx}"]) - v) < 1e-8
                    idx += 1
    print(f"Checked {f.name}")


def _make(args):
    if not __debug__:
        raise ValueError("Use Python with assertions enabled")
    source = _load(args.tables)
    sheets = [
        _overview(source),
        *_columns(source),
        _cages(source),
        _restraint(source),
        *_walls(source),
        _joints(source),
    ]
    for sheet in sheets:
        sheet["end"] = (
            6 + sum(1 + len(g["rows"]) for g in sheet["groups"]) + len(sheet["notes"])
        )
        assert len(sheet["headers"]) == len(sheet["widths"])
        for g in sheet["groups"]:
            for r in g["rows"]:
                if sheet.get("top"):
                    r["v"].append(max(v for v in r["v"] if isinstance(v, (int, float))))
                    r["fmts"].append(R)
                assert len(r["v"]) == len(r["fmts"]) == len(sheet["headers"])
    target = args.output.resolve()
    target.mkdir(exist_ok=True, parents=True)
    f = target / "Trial3_Review62.xlsx"
    if f.exists():
        raise FileExistsError(f)
    subprocess.run(
        [args.node, "--input-type=module", "--eval", NODE],
        check=True,
        cwd=target,
        input=json.dumps(sheets, allow_nan=False).encode(),
    )
    _verify(f, args.tools, sheets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("tables", "output", "node", "tools"):
        parser.add_argument(arg, type=Path)
    _make(parser.parse_args())
