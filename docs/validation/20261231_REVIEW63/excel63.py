"""Build Trial3_Review63.xlsx from published compact tables. No solver or worker access.
[REF docs/source/docs/validation/20261231_REVIEW63/excel63.py.md]

Use the bundled Python and pass the input folder, a fresh output directory,
bundled node.exe, and the spreadsheet skill container_tools directory.
Run from the repository root for FINAL_SIZES/Column_Strength.csv (cbd04b98c).
Other source files can be flat or grouped under Review, Members, Cuts, Bounds and Summary.
"""

import argparse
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

for key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"

PINS = {
    "M1Beam63": "bba14a65412ffd89b0492336b064ce8a1232cf1d7bbe194a8405e0588c5a6fb7",
    "M1Axial63": "66e44572b2271e082fa886d7dd9a8a74464ea2f2f5cba75767b76cb9d5abe51f",
    "M1Column63": "fdab38ba8d6808fefce0e4e1749f17a6aab62d63da7295abfc1ff402e6bf3f19",
    "M1Coverage63": "bfe58fa60fb699f4fb4273b70879b2f69aa9057ce2c38e8850f2e01bc6a74958",
    "M1Brace63": "6d8309e80a5e6ef150059e67101ade0034d7c1e09bb389a7e05d210880eabe97",
    "M1BraceCounts63": "c7c1606ba3c61e24cddde49c1a8c3e8c8da565895a28153edb0bb98fec51c5c1",
    "M1Receiver63": "901f971627477c2350daf117558e018a8b9ccddb87b19abfc1372d364f67d77c",
    "M1Strains63": "181ead727584ed63df889caffdaca355ad5ecaeb64860799fab2f28e3ee59098",
    "M1Peaks63": "82aa40f89c3d8cfabaf8d26d87eb99eaff9096c4c97638b62fcaa6c6e5957d0f",
    "M1Window63": "2dbb9dafa7fb35af1d0f804f02028a0686147bc5420bed880e12c04acae54b85",
    "M1WallSummary63": "d95466f1a27ad920f961fdaf336aa95d2c93aca2134ee56d7f7f374738d348f5",
    "M1WallHeaders63": "e6eaf35abd40e9fc47f40b47007d8ce4be820bd1a66b2cf11ecc89538f4c46a5",
    "M3Beam63": "83e08855cb5df2de19e310fc624aa081e4940293b8f77543b1953cb04629e2f8",
    "M3Axial63": "e9c786c36c462cfd1673f34aec9b39adba16f1dd539934479f0f665024cfd19f",
    "M3Column63": "5f377031faf549213cd1e28623dd79aff41a52caa5bc536a441d3715a14b2b6b",
    "M3Coverage63": "94fe60970aaf0f3baa686797d67dc5ff0c118e2bd017e155e1c75d74d8e005a4",
    "M3Brace63": "c4da13d11405dd5bae214a5281c2cb96c9bb181f1bad2e8363ffc2cfdf2182f4",
    "M3BraceCounts63": "d3cd6f965c2f179d1d3110f9846610c7d346cd695ffa65fa961169ac6f7027a3",
    "M3Receiver63": "47fe8ddc6aa4e39b0acc516851e3656134aae8fa65f3127a00c8779a641c0034",
    "M3Strains63": "d6dc38a5ccc15837368f36b7be5946def84771078fdf7121b166cc180302b615",
    "M3Peaks63": "1a23ec7a1394051cd7041888b2dfa04a5ef4222b7f7834c07465a8aede80f733",
    "M3Window63": "6b531dd6af398990b27a30888f862cda6d17b7d6f94c714617cda2ba807b0af2",
    "M3WallSummary63": "6e525931e60400a1eae1fcc2d28fd4160f6fd7065e9f86e74b12108beee60468",
    "M3WallHeaders63": "6a984d8a5f470db75499176709d30487da6d8a5da6af25de30b7b66ef9af83f8",
    "JointSummary63": "902af8e1b37a47e27e57a29611e858547a5cad4d17ea26b78d1218f7e45c5e7d",
    "RestraintBounds63": "7a49f397ea205e87c8d86dd8abcfee03c297fba73caccb377be9ca57cf4b5c3b",
    "Decisions63": "0b1c06b86b10945932a61869e24e6302d72041fa7a004bfbd2daac8423b78f61",
    "Column_Strength": "1a328b27c478e3682a025beaf5b7c6e7996684e69122bbdf1c06160c30468e8d",
}
RUNS = ("M1", "M3")
N, F, T, R = "#,##0", "#,##0.00", "0.00000", "0.000000"


def _read(folder):
    tables = {}
    for name, pin in PINS.items():
        choices = (
            [
                Path(
                    "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/Column_Strength.csv"
                )
            ]
            if name == "Column_Strength"
            else list(folder.rglob(name + ".csv"))
        )
        if not choices and name[2:6] == "Wall":
            choices = [folder / "Cuts" / name[:2] / (name[6:-2] + ".csv")]
        (path,) = choices
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError(f"Input changed: {path}")
        tables[name] = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    return tables


def _sheet(name, title, scope, widths, headers):
    return dict(
        name=name,
        title=title,
        scope=scope,
        widths=widths,
        headers=headers,
        groups=[],
        notes=[],
    )


def _group(sheet, label, source, body):
    sheet["groups"].append(dict(label=label, source=source, rows=list(body)))


def _row(values, formats, mark=False):
    return dict(v=values, fmts=formats, mark=mark)


def _peak(values, key):
    return max(values, key=lambda row: float(row[key]))


def _case(tables, layout):
    def get(key):
        return tables[layout + key + "63"]

    (w,) = get("Window")
    (c,) = get("Coverage")
    (cut,) = get("WallSummary")
    assert (
        w["job"]
        == c["job"]
        == cut["job"]
        == f"OutriggerBeamsT3_{layout}_Gorkha_XY_ULS_1"
    )
    assert w["states"] == c["states"] == cut["states"]
    assert w["model"] == cut["model_sha256"] and cut["cuts"] == "375"
    assert float(w["tolerance"]) == 1e-7 and w["relaxed"] == "0"
    assert float(w["start_s"]) == 41.785 and float(w["end_s"]) == 49.285
    assert c["matched_samples"] == cut["samples"] == "376"
    assert c["devices"] == "0" and float(w["device_kJ"]) == 0
    assert c["dynamic_joint_history"] == "UNAVAILABLE"
    p = {x["check"]: x for x in get("Peaks")}
    for tab, count in (
        ("Beam", 750),
        ("Column", 900),
        ("Axial", 450),
        ("Brace", int(c["braces"])),
        ("Receiver", int(c["receiver_count"])),
        ("BraceCounts", 8),
    ):
        assert len(get(tab)) == count and all(r["job"] == c["job"] for r in get(tab))
    assert len(get("WallHeaders")) == 100
    beam = _peak(get("Beam"), "sampled_equivalent_use")
    receiver = _peak(get("Receiver"), "sampled_equivalent_use")
    assert beam["beam"] == receiver["beam"] == "287"
    assert float(beam["width_mm"]) == 950 and float(beam["depth_mm"]) == 1150
    assert (
        abs(
            float(p["beam_shear_torsion"]["use"])
            - float(beam["sampled_equivalent_use"])
        )
        < 1e-6
    )
    assert sum(int(r["above"]) for r in get("Column")) == int(c["pmm_flags"])
    counts = {}
    for row in get("BraceCounts"):
        if row["storey"] == "all":
            basis = row["basis"]
            level = float(row["threshold"])
            sets = [
                set(
                    r["brace"]
                    for r in get("Brace")
                    if float(r[basis + "_" + k]) >= level
                )
                for k in ("compression", "tension")
            ]
            assert list(map(len, [*sets, sets[0] & sets[1], sets[0] | sets[1]])) == [
                int(row[k]) for k in ("compression", "tension", "both", "either")
            ]
            counts[basis, level] = row
    (matched,) = [r for r in tables["Column_Strength"] if r["run"] == w["job"]]
    assert float(matched["ends"]) == 900
    assert (
        abs(
            float(matched["design_use"]) - float(_peak(get("Column"), "ratio")["ratio"])
        )
        < 5.1e-6
    )
    return dict(
        w=w,
        c=c,
        matched=matched,
        cut=cut,
        peaks=p,
        beam=beam,
        receiver=receiver,
        col=_peak(get("Column"), "ratio"),
        axial=_peak(get("Axial"), "compression_over_080P0"),
        squash=_peak(get("Axial"), "compression_over_confined_squash"),
        tension=_peak(get("Axial"), "max_T_over_FyAs"),
        over=_peak(get("Axial"), "compression_over_040"),
        over_count=sum(float(r["compression_over_040"]) > 1 for r in get("Axial")),
        counts=counts,
        brace=_peak(get("Brace"), "nominal_compression"),
        short=_peak(get("Brace"), "post_buckling_use"),
        tensile=_peak(get("Brace"), "nominal_tension"),
        header=_peak(get("WallHeaders"), "sampled_combined_ref"),
        strains={(r["region"], r["material"]): r for r in get("Strains")},
    )


def _pair_row(cases, label, select, unit, note, fmt=R, highlight=True):
    values = [select(c) for c in cases]
    return _row(
        [label, *[v if fmt == "@" else float(v) for v in values], unit, note],
        ["@", fmt, fmt, "@", "@"],
        highlight and fmt == R,
    )


def _pair(name, title, intro):
    return _sheet(
        name, title, intro, [38, 15, 15, 16, 48], ["Measure", *RUNS, "Unit", "Basis"]
    )


def _rows(cases, specs):
    for label, tag, key, unit, note, fmt in specs:
        yield _pair_row(cases, label, lambda c: c[tag][key], unit, note, fmt)


def _figure(cases):
    s = _pair(
        "Gorkha",
        "Gorkha XY  |  Trial 3 member demand in M1 and M3",
        "Review 63 covers 41.785–49.285 s. Both models used storey 13 braces. Neither layout has a damper.",
    )
    s["headers"][0] = "Comparison"
    _group(
        s,
        "Peak demand divided by its stated reference",
        "Review 63. Beam, Column, WallSummary and Brace tables. Values above 1 are highlighted.",
        _rows(
            cases,
            [
                (
                    "Beam shear",
                    "beam",
                    "sampled_equivalent_use",
                    "Ratio",
                    "Beam 287 with torsion, sampled",
                    R,
                ),
                (
                    "Column P–M–M",
                    "col",
                    "ratio",
                    "Ratio",
                    "Column 193/J, sampled design reference",
                    R,
                ),
                (
                    "Axial stress",
                    "over",
                    "compression_over_040",
                    "Ratio",
                    "0.40 fck Ag at the original M45 grade",
                    R,
                ),
                (
                    "Plate N–M–V",
                    "cut",
                    "NMV_reference",
                    "Ratio",
                    "All accepted states at 0.9 Fy",
                    R,
                ),
                (
                    "Coupling beam",
                    "cut",
                    "sampled_combined_ref",
                    "Ratio",
                    "Sampled combined design reference",
                    R,
                ),
                (
                    "Brace buckling",
                    "brace",
                    "nominal_compression",
                    "Ratio",
                    "Nominal compression resistance",
                    R,
                ),
            ],
        ),
    )
    s["notes"] = [
        "The confined sum of moments exceeds its reference in M1. The directional comparison is below 1 in both cases. See Frame.",
        "A ratio above 1 flags its specific comparison. It does not establish collapse or govern every deformation check.",
        "See All layouts for the seven cases. Their earthquake windows differ, so the ratios cannot rank damper effectiveness.",
    ]
    s["chart"] = True
    return s


def _all(tables):
    groups = {}
    for r in tables["Decisions63"]:
        group = r["group"]

        def convert(v):
            try:
                return float(v)
            except ValueError:
                return v or "Open"

        values = [convert(r[f"M{i}"]) for i in range(7)]
        count = r["kind"] == "Count"
        fmt = N if count else R
        # Preserve each screening basis and leave unknowns visible.
        row = _row(
            [r["check"], *values, r["kind"]], ["@", *([fmt] * 7), "@"], not count
        )
        row["note"] = r["note"]
        groups.setdefault(group, []).append(row)
        if r["check"] == "Confined P–M–M":
            columns = sorted(tables["Column_Strength"], key=lambda x: x["run"])
            assert [float(item["M45_confined_use"]) for item in columns] == values
            extra = _row(
                [
                    "Directional P–M–M",
                    *[float(item["both_axes_use"]) for item in columns],
                    "Sampled",
                ],
                ["@", *([R] * 7), "@"],
                True,
            )
            extra["note"] = (
                "FINAL_SIZES/Column_Strength.csv at cbd04b98c. M45 confined directional surface."
            )
            groups[group].append(extra)
    s = _sheet(
        "All layouts",
        "Seven layouts  |  Trial 3 screens and reference ratios",
        "One peak window per layout. Amber marks a numeric ratio above 1. Counts and unavailable checks remain separate.",
        [34, *([13] * 7), 17],
        ["Measure", *[f"M{i}" for i in range(7)], "Basis"],
    )
    for group, lines in groups.items():
        _group(s, group, "", lines)
    s["notes"] = [
        "M0 and M4 used Loma Prieta. M2 used Kocaeli. M1, M3, M5 and M6 used Gorkha. Each case is XY, part 1.",
        "Confined P–M–M uses |My| + |Mz| divided by uniaxial capacity. The directional surface checks both moments together.",
        "These short windows do not establish whole-record acceptance. Notes on the measure cells identify the comparison bases.",
    ]
    return s


def _frame(cases):
    s = _pair(
        "Frame",
        "Column interaction, axial demand and beam reinforcement",
        "Compression is positive. Record times belong to the stated criterion. Axial strengths exclude bending interaction.",
    )
    _group(
        s,
        "Design interaction at both ends of all 450 columns",
        "Column63.csv and Coverage63.csv for each layout.",
        _rows(
            cases,
            [
                (
                    "Design interaction",
                    "col",
                    "ratio",
                    "Ratio",
                    "Maximum over 900 column ends",
                    R,
                ),
                (
                    "Governing column",
                    "col",
                    "column",
                    "Member",
                    "End J at storey 25",
                    "@",
                ),
                (
                    "Interaction time",
                    "col",
                    "record_s",
                    "s",
                    "Original record clock",
                    T,
                ),
                (
                    "Axial force",
                    "col",
                    "compression_kN",
                    "kN",
                    "At peak design interaction",
                    F,
                ),
                ("Moment about y", "col", "My_kNm", "kN·m", "At the same sample", F),
                ("Moment about z", "col", "Mz_kNm", "kN·m", "At the same sample", F),
                (
                    "Samples per layout",
                    "c",
                    "pmm_points",
                    "End samples",
                    "376 times × 900 ends",
                    N,
                ),
                (
                    "Samples above 1",
                    "c",
                    "pmm_flags",
                    "End samples",
                    "Design reference",
                    N,
                ),
                (
                    "Affected ends",
                    "c",
                    "pmm_ends",
                    "Ends",
                    "At least one sample above 1",
                    N,
                ),
            ],
        ),
    )
    _group(
        s,
        "Published column interaction at storey 25, column 193",
        "FINAL_SIZES/Column_Strength.csv, cbd04b98c.",
        _rows(
            cases,
            [
                (
                    "M45, plain",
                    "matched",
                    "M45_plain_use",
                    "Ratio",
                    "Sum of absolute moments / capacity",
                    R,
                ),
                (
                    "M45, confined",
                    "matched",
                    "M45_confined_use",
                    "Ratio",
                    "Sum of absolute moments / capacity",
                    R,
                ),
                (
                    "Ends above 1, confined",
                    "matched",
                    "over_M45_confined_use",
                    "Ends",
                    "900 ends per layout",
                    N,
                ),
                (
                    "M45, directional",
                    "matched",
                    "both_axes_use",
                    "Ratio",
                    "Confined biaxial surface",
                    R,
                ),
                (
                    "Ends above 1, directional",
                    "matched",
                    "over_both_axes_use",
                    "Ends",
                    "900 ends per layout",
                    N,
                ),
            ],
        ),
    )
    _group(
        s,
        "Separate axial checks on all accepted states",
        "Axial63.csv. Each criterion uses its own peak.",
        [
            *_rows(
                cases,
                [
                    (
                        "Axial stress comparison",
                        "over",
                        "compression_over_040",
                        "Ratio",
                        "0.40 fck Ag using the cube grade",
                        R,
                    ),
                    (
                        "Governing column",
                        "over",
                        "column",
                        "Member",
                        "Highest compression / 0.40 fck Ag",
                        "@",
                    ),
                    (
                        "Time of peak compression",
                        "over",
                        "compression_record_s",
                        "s",
                        "For this stress comparison",
                        T,
                    ),
                ],
            ),
            _pair_row(
                cases,
                "Above axial stress reference",
                lambda c: c["over_count"],
                "Columns",
                "Original 1,300 mm square section",
                N,
            ),
            *_rows(
                cases,
                [
                    (
                        "Compression / 0.80 P₀",
                        "axial",
                        "compression_over_080P0",
                        "Ratio",
                        "Plain concrete and actual bar area",
                        R,
                    ),
                    (
                        "Governing column",
                        "axial",
                        "column",
                        "Member",
                        "Compression / 0.80 P₀",
                        "@",
                    ),
                    (
                        "Time of peak ratio",
                        "axial",
                        "compression_record_s",
                        "s",
                        "Compression / 0.80 P₀",
                        T,
                    ),
                    (
                        "Compression / core strength",
                        "squash",
                        "compression_over_confined_squash",
                        "Ratio",
                        "Confined core and bars after cover loss",
                        R,
                    ),
                    (
                        "Tension / steel yield",
                        "tension",
                        "max_T_over_FyAs",
                        "Ratio",
                        "Recorded tension divided by Fy As",
                        R,
                    ),
                    (
                        "Governing column in tension",
                        "tension",
                        "column",
                        "Member",
                        "Maximum tension / steel yield",
                        "@",
                    ),
                    (
                        "Time of peak tension ratio",
                        "tension",
                        "min_N_record_s",
                        "s",
                        "Original record clock",
                        T,
                    ),
                ],
            ),
        ],
    )
    _group(
        s,
        "Beam 287 at storey 13",
        "Beam63.csv and Receiver63.csv. Initial chord geometry for the apex projection.",
        _rows(
            cases,
            [
                (
                    "Shear with torsion",
                    "beam",
                    "sampled_equivalent_kN",
                    "kN",
                    "Maximum sampled equivalent shear",
                    F,
                ),
                (
                    "Design shear limit",
                    "beam",
                    "limit_kN",
                    "kN",
                    "950 × 1,150 mm section",
                    F,
                ),
                (
                    "Shear with torsion / limit",
                    "beam",
                    "sampled_equivalent_use",
                    "Ratio",
                    "Four-leg section in Trial 3",
                    R,
                ),
                (
                    "Time of peak ratio",
                    "beam",
                    "shear_torsion_record_s",
                    "s",
                    "Sampled peak",
                    T,
                ),
                (
                    "Apex projection",
                    "receiver",
                    "abs_vertical_proxy_kN",
                    "kN",
                    "Signed brace forces at one instant",
                    F,
                ),
                (
                    "Time of peak projection",
                    "receiver",
                    "record_s",
                    "s",
                    "Separate from the beam shear peak",
                    T,
                ),
            ],
        ),
    )
    s["notes"] = [
        "The independent check covers design interaction. It lacks the matched curves for replaying the published confined comparisons.",
        "The column summary does not report separate peak times for the confined and directional checks.",
    ]
    return s


def _braces(cases):
    s = _pair(
        "Braces",
        "Storey 13 braces and post-buckling deformation",
        "Each count refers to a brace in that case. A member can exceed a compression and tension reference at different times.",
    )
    _group(
        s,
        "CHS 406.4 × 20 mm with effective length factor 1",
        "Brace63.csv and Coverage63.csv.",
        _rows(
            cases,
            [
                ("Installed braces", "c", "braces", "Members", "Storey 13 only", N),
                (
                    "Receiver beams",
                    "c",
                    "receiver_count",
                    "Members",
                    "Two braces at each apex",
                    N,
                ),
                (
                    "Compression / buckling",
                    "brace",
                    "nominal_compression",
                    "Ratio",
                    "Nominal resistance",
                    R,
                ),
                (
                    "Governing brace",
                    "brace",
                    "brace",
                    "Member",
                    "Nominal compression comparison",
                    "@",
                ),
                (
                    "Compression peak",
                    "brace",
                    "compression_record_s",
                    "s",
                    "Original record clock",
                    T,
                ),
                (
                    "Tension / yield",
                    "tensile",
                    "nominal_tension",
                    "Ratio",
                    "Nominal resistance",
                    R,
                ),
                (
                    "Governing brace",
                    "tensile",
                    "brace",
                    "Member",
                    "Nominal tension comparison",
                    "@",
                ),
                (
                    "Tension peak",
                    "tensile",
                    "tension_record_s",
                    "s",
                    "Original record clock",
                    T,
                ),
                (
                    "Post-buckling shortening",
                    "short",
                    "post_buckling_use",
                    "Ratio",
                    "Deformation / allowance",
                    R,
                ),
                (
                    "Governing brace",
                    "short",
                    "brace",
                    "Member",
                    "Post-buckling shortening",
                    "@",
                ),
            ],
        ),
    )
    for key in ("nominal", "design"):
        _group(
            s,
            key.title() + " resistance thresholds",
            "BraceCounts63.csv. Counts verified against Brace63.csv.",
            [
                _pair_row(
                    cases,
                    f"{label} at ≥ {level:.0%}",
                    lambda c: c["counts"][key, level][field],
                    "Members",
                    key.title() + " resistance",
                    N,
                )
                for level in (0.95, 1.0)
                for field, label in [
                    ("compression", "Compression"),
                    ("tension", "Tension"),
                    ("both", "Both"),
                    ("either", "Either"),
                ]
            ],
        )
    s["notes"] = [
        "The post-buckling comparison measures shortening after buckling. The compression ratio measures force."
    ]
    return s


def _wall(cases, tables):
    s = _pair(
        "Walls",
        "Composite wall, steel plate and coupling beam response",
        "The numerical model assumes full bond and retains a continuous plate inside a 600 mm wall. Each layout has 375 cuts.",
    )
    _group(
        s,
        "Wall shear and plate interaction",
        "WallSummary63.csv and Peaks63.csv for M1 and M3.",
        [
            *_rows(
                cases,
                [
                    (
                        "Storey shear",
                        "cut",
                        "storey_screen",
                        "Ratio",
                        "Composite storey comparison",
                        R,
                    ),
                    (
                        "Pier shear",
                        "cut",
                        "pier_screen",
                        "Ratio",
                        "Composite pier shear screen",
                        R,
                    ),
                    (
                        "Net RC shear reference",
                        "cut",
                        "RC_stress_reference",
                        "Ratio",
                        "Signed RC share at the critical cut",
                        R,
                    ),
                    (
                        "Cuts at or above RC reference",
                        "cut",
                        "RC_at_or_above",
                        "Cuts",
                        "Individual cut count",
                        N,
                    ),
                    (
                        "Cuts with varying link forces",
                        "cut",
                        "varying_links",
                        "Cuts",
                        "Separate RC, plate and link forces",
                        N,
                    ),
                    (
                        "Plate shear",
                        "cut",
                        "plate_screen",
                        "Ratio",
                        "In-plane shear",
                        R,
                    ),
                    (
                        "Plate interaction at 0.9 Fy",
                        "cut",
                        "NMV_reference",
                        "Ratio",
                        "All accepted states",
                        R,
                    ),
                    (
                        "Cuts above 1 at 0.9 Fy",
                        "cut",
                        "NMV_above",
                        "Cuts",
                        "Reduced yield strength",
                        N,
                    ),
                ],
            ),
            _pair_row(
                cases,
                "Plate interaction at 1.1 Fy",
                lambda c: c["peaks"]["plate_use"]["use"],
                "Ratio",
                "Sampled only, higher yield reference",
            ),
        ],
    )
    (exact,) = [
        r for r in tables["Decisions63"] if r["check"] == "1.1 Fy · upper bound"
    ]
    (witness,) = [
        r for r in tables["Decisions63"] if r["check"] == "1.1 Fy · lower bound"
    ]
    assert all(exact[k] == witness[k] for k in RUNS)
    s["groups"][-1]["rows"].append(
        _pair_row(
            cases,
            "Plate interaction at 1.1 Fy",
            lambda c: exact[c["w"]["job"].split("_")[1]],
            "Ratio",
            "All accepted states, Decisions63.csv",
        )
    )
    _group(
        s,
        "Coupling beam deformation and force",
        "WallHeaders63.csv and WallSummary63.csv for M1 and M3.",
        _rows(
            cases,
            [
                ("Coupling beams", "cut", "headers", "Members", "600 × 1,500 mm", N),
                (
                    "Yielded hinges",
                    "cut",
                    "yielded",
                    "Members",
                    "Classification from the member records",
                    N,
                ),
                (
                    "Hinge rotation / limit",
                    "cut",
                    "rotation_screen",
                    "Ratio",
                    "Start of strength loss",
                    R,
                ),
                (
                    "Diagonal shear / design strength",
                    "cut",
                    "diagonal_shear_ref",
                    "Ratio",
                    "Shear only",
                    R,
                ),
                (
                    "Above design shear",
                    "cut",
                    "header_design_over",
                    "Beams",
                    "Shear only",
                    N,
                ),
                (
                    "Combined / design strength",
                    "cut",
                    "sampled_combined_ref",
                    "Ratio",
                    "Concurrent force and moment sample",
                    R,
                ),
                (
                    "Above combined design reference",
                    "cut",
                    "header_combined_over",
                    "Beams",
                    "At least one sampled exceedance",
                    N,
                ),
                (
                    "Governing beam",
                    "header",
                    "beam",
                    "Member",
                    "Combined interaction",
                    "@",
                ),
                ("Storey", "header", "storey", "Level", "Governing beam", N),
                (
                    "Time",
                    "header",
                    "sample_record_s",
                    "s",
                    "Peak combined interaction",
                    T,
                ),
                ("Shear", "header", "sample_V_kN", "kN", "At that sample", F),
                ("Axial force", "header", "sample_N_kN", "kN", "At that sample", F),
                (
                    "Bending moment",
                    "header",
                    "sample_M_kNm",
                    "kN·m",
                    "At that sample",
                    F,
                ),
            ],
        ),
    )
    s["notes"] = [
        "All layouts shows the full pier demand against RC alone. Net RC shear here uses the recorded RC share after separating plate and link forces.",
        "The plate yield strength is 345 MPa. The two 1.1 Fy values show the sampled peak and the peak over all accepted states.",
        "Rotation stays below its limit while the combined force reference exceeds 1 in both layouts.",
    ]
    return s


def _materials(cases, tables):
    s = _pair(
        "Restraint",
        "Strain checks, restraint assumptions and joint shear bounds",
        "Original strain checks and reduced restraint estimates use different limits. An upper bound above 1 leaves a comparison open.",
    )
    for case, layout in zip(cases, RUNS, strict=True):
        for item in tables["RestraintBounds63"]:
            if item["layout"] == layout:
                case[item["region"]] = item
        for item in tables["JointSummary63"]:
            if item["layout"] == layout:
                assert int(item["direct_joint_histories"]) == 0
                case[item["direction"]] = item
    _group(
        s,
        "Recorded strain / assigned terminal strain",
        "Strains63.csv for both layouts.",
        [
            _pair_row(
                cases,
                title,
                lambda c: c["strains"][k, m]["max_over_limit_strain"],
                "Ratio",
                basis,
            )
            for title, k, m, basis in [
                ("Beam cover", "BEAM", "plain", "Plain concrete, 0.006 loss strain"),
                ("Beam core", "BEAM", "confined", "Assigned confinement"),
                (
                    "Column cover",
                    "COLUMN",
                    "plain",
                    "Plain concrete, 0.006 loss strain",
                ),
                ("Column core", "COLUMN", "confined", "Assigned confinement"),
                ("Wall end", "WALL_END_ZONE", "confined", "Confined panel comparison"),
                ("Wall web", "WALL_WEB", "plain", "Plain panel comparison"),
            ]
        ],
    )
    _group(
        s,
        "Restraint sensitivities at fixed recorded strains",
        "RestraintBounds63.csv.",
        _rows(
            cases,
            [
                (
                    "Beam, outer hoop only",
                    "BEAM",
                    "sample_over_outer_only_limit_upper",
                    "Bound",
                    "Sampled strain / limit",
                    R,
                ),
                (
                    "Beam, conditional strain floor",
                    "BEAM",
                    "sample_over_conditional_limit_floor_upper",
                    "Bound",
                    "Sampled strain / lower limit bound",
                    R,
                ),
                (
                    "Wall end, outer hoop only",
                    "WALL_END_ZONE",
                    "sample_over_outer_only_limit_upper",
                    "Bound",
                    "Sampled strain / limit",
                    R,
                ),
                (
                    "Wall end, conditional strain floor",
                    "WALL_END_ZONE",
                    "sample_over_conditional_limit_floor_upper",
                    "Bound",
                    "Sampled strain / lower limit bound",
                    R,
                ),
            ],
        ),
    )
    for axis in "XY":
        _group(
            s,
            "Joint link demand / assumed area along " + axis,
            "JointSummary63.csv.",
            _rows(
                cases,
                [
                    (
                        "Upper column ends",
                        axis,
                        "upper_end_bounds",
                        "Bounds",
                        "Excludes 18 roof joints",
                        N,
                    ),
                    (
                        "Base case",
                        axis,
                        "base_max_link_use",
                        "Ratio",
                        "Fe550, no face confinement credit",
                        R,
                    ),
                    (
                        "Including side bars",
                        axis,
                        "side_max_link_use",
                        "Ratio",
                        "Heavier half of bars, Fe550",
                        R,
                    ),
                    (
                        "Side bars at 415 MPa",
                        axis,
                        "side_415_max_link_use",
                        "Ratio",
                        "Sensitivity only",
                        R,
                    ),
                ],
            ),
        )
    s["notes"] = [
        "M1 has one beam cover strain above 0.006. Its confined core comparison remains below 1.",
        "These ratios compare sampled material strains to assigned limits. All layouts shows the original hoop fracture screens.",
        "The hoop and joint bounds assume effective restraint. No direct nonlinear joint histories are available.",
    ]
    return s


def _records(cases):
    s = _pair(
        "Records",
        "Record coverage and input verification",
        "Source tables are keyed to the completed part 1 Gorkha XY windows. Fingerprints below identify the archived inputs.",
    )
    _group(
        s,
        "Short-window response",
        "Window63.csv and Coverage63.csv for M1 and M3.",
        _rows(
            cases,
            [
                ("Start in original record", "w", "start_s", "s", "Gorkha XY", T),
                ("End in original record", "w", "end_s", "s", "Gorkha XY", T),
                ("Duration reached", "w", "achieved_s", "s", "Peak window", F),
                (
                    "Accepted states",
                    "w",
                    "states",
                    "States",
                    "Includes initial state",
                    N,
                ),
                (
                    "Member history samples",
                    "c",
                    "matched_samples",
                    "Samples",
                    "Matched to accepted states",
                    N,
                ),
                ("Bisections", "w", "bisected", "Count", "Solver diagnostics", N),
                ("Relaxed steps", "w", "relaxed", "Count", "Tolerance 1 × 10⁻⁷", N),
                ("Peak drift in X", "w", "drift_X", "%", "Building response", "0.000%"),
                ("Peak drift in Y", "w", "drift_Y", "%", "Building response", "0.000%"),
                ("Peak base shear in X", "w", "base_X_kN", "kN", "Independent peak", F),
                ("Peak base shear in Y", "w", "base_Y_kN", "kN", "Independent peak", F),
                (
                    "Device work",
                    "w",
                    "device_kJ",
                    "kJ",
                    "No viscous dampers installed",
                    F,
                ),
                (
                    "Maximum balance error",
                    "w",
                    "balance_error_max",
                    "Relative",
                    "Energy balance",
                    "0.0000000",
                ),
            ],
        ),
    )
    _group(
        s,
        "Model coverage",
        "Coverage63.csv for both layouts.",
        _rows(
            cases,
            [
                (
                    "Frame beam pieces",
                    "c",
                    "beam_segments",
                    "Pieces",
                    "Original model segments",
                    N,
                ),
                (
                    "Distinct beams",
                    "c",
                    "beams",
                    "Members",
                    "Each member counted once",
                    N,
                ),
                (
                    "Beams with a yield indication",
                    "c",
                    "beam_yield_flags",
                    "Members",
                    "At least one segment",
                    N,
                ),
                ("Columns", "c", "columns", "Members", "Both ends checked", N),
                ("Devices", "c", "devices", "Members", "Both layouts are undamped", N),
            ],
        ),
    )
    _group(
        s,
        "SHA-256 prefixes for the two verified windows",
        "Window63.csv. Full SHA-256 values are in the original compact tables.",
        [
            _pair_row(
                cases,
                label,
                lambda c: c["w"][key][:11],
                "Prefix",
                "Full digest in Window63.csv",
                "@",
            )
            for key, label in [
                ("model", "Model"),
                ("identity", "Job identity"),
                ("record", "Record"),
                ("finished_sha256", "Completion marker"),
            ]
        ],
    )
    s["notes"] = [
        "Each measure is a comparison for the stated window. Completion establishes neither full-record coverage nor construction approval."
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
      if (last==='F') {
        get('E'+i).format.horizontalAlignment='center';
        get('F'+i).format.horizontalAlignment='left';
      }
      if(r.note) book.notes.add({id:s.name+i,target:{cell:{sheetName:s.name,sheetId:s.sheetId,address:'B'+i}},
        authorId:'',createdAt:'',body:{plainText:r.note}});
      if(r.mark) get('C'+i+':'+(last==='F'?'D':'I')+i).conditionalFormats.addCustom('AND(COUNT(C'+i+')=1,C'+i+'>1)',
        {fill:'#FDEAD2',font:{bold:true,color:'#943D13'}});
      i++;
    }
  }
  for(const t of d.notes) cell('B'+(i++),t);
  if(d.chart) {
    const chart=s.charts.add("bar",{from:{row:17,col:1},extent:{widthPx:860,heightPx:295}});
    chart.barOptions.direction='column';
    chart.barOptions.grouping='clustered';
    chart.barOptions.gapWidth=75;
    chart.hasLegend=true;
    chart.legend.position="bottom";
    chart.title="Peak demand / reference for the same Gorkha XY interval";
    chart.titleTextStyle.fontSize=13;
    chart.yAxis={min:0,max:1.6,majorUnit:0.4,numberFormatCode:"0.0"};
    const entries=d.groups[0].rows;
    for(const [k,colour] of [[1,'#196481'],[2,'#C37529']]) {
      const series=chart.series.add(d.headers[k]);
      series.categories=entries.map(r=>r.v[0]);
      series.values=entries.map(r=>r.v[k]);
      series.categoryFormula="'Gorkha'!$B$8:$B$13";
      series.formula="'Gorkha'!$"+col(k)+"$8:$"+col(k)+"$13";
      series.fill=colour;
    }
  }
}
book.recalculate();
console.log((await book.inspect({kind:'table',range:'Gorkha!B8:F10',include:'values,formulas',tableMaxRows:3,tableMaxCols:7})).ndjson);
console.log((await book.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:10}})).ndjson);
for (const d of data) {
  const image=await book.render({sheetName:d.name,range:'A1:'+col(d.widths.length-1)+d.end,format:'png',scale:1});
  await fs.writeFile(d.name+'.png',new Uint8Array(await image.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(book)).save('Trial3_Review63.xlsx');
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
        charts = [
            p for p in book.namelist() if "/charts/chart" in p and p.endswith(".xml")
        ]
        assert len(charts) == 1
        series = ET.fromstring(book.read(charts[0])).findall(".//{*}ser")
        assert len(series) == 2
        for column, part in zip("CD", series, strict=True):
            assert part.find(".//{*}val//{*}f").text.endswith(
                f"${column}$8:${column}$13"
            )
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
    source = _read(args.tables)
    cases = [_case(source, x) for x in RUNS]
    assert cases[0]["w"]["record"] == cases[1]["w"]["record"]
    sheets = [
        _figure(cases),
        _all(source),
        _frame(cases),
        _braces(cases),
        _wall(cases, source),
        _materials(cases, source),
        _records(cases),
    ]
    for sheet in sheets:
        sheet["end"] = (
            6 + sum(1 + len(g["rows"]) for g in sheet["groups"]) + len(sheet["notes"])
        )
        if sheet.get("chart"):
            sheet["end"] = 35
        assert len(sheet["headers"]) == len(sheet["widths"])
        for g in sheet["groups"]:
            for r in g["rows"]:
                assert len(r["v"]) == len(r["fmts"]) == len(sheet["headers"])
    target = args.output.resolve()
    target.mkdir(exist_ok=True, parents=True)
    f = target / "Trial3_Review63.xlsx"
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
