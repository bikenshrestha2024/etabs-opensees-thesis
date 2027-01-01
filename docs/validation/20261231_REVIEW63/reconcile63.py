"""[REF docs/source/docs/validation/20261231_REVIEW63/reconcile63.py.md]
Reconcile cbd04b98c and Review 63 with published tables only.

From the repo root use python -u -B -X utf8 reconcile63.py INPUT NEW_CSV [--flat].
INPUT is either Study63 with Review and Members subfolders, or a flat folder
containing the two new layouts' Checks63, Beam63, Column63 and Axial63 CSVs.

The M45 linear reference adds absolute moments over uniaxial capacity at N.
The confined directional method divides the resultant by the interpolated
N-angle surface (0, 15, 30, 45 degrees with square symmetry). No angle grid
or all-sample column vector series is republished here. Only compare reported
maxima. Column_Ends.record_s is the design event exclusively. Other criterion
times stay blank unless supplied by a matching independent event.
See docs/validation/20261230_CONFINED_STRENGTH/confined_columns.py.

The 28 revised S13 receivers keep their sampled demands. Recover b*d from each
four-leg expected capacity. The design reference adds two legs with capped
stress per record_demands.shear_strengths. The expected hoop reference uses
the concrete strut ceiling per expected_shear_strengths. The 0.75 comparison
multiplies this latter capacity by 0.75. No mean motion
factor is assumed. Remaining beams retain their recorded checks. No change
to confinement, member response or joint resistance is inferred.
"""

import argparse
import csv
import hashlib
import io
import math
from pathlib import Path

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
PINS = {
    "Column_Strength.csv": "1a328b27c478e3682a025beaf5b7c6e7996684e69122bbdf1c06160c30468e8d",
    "Column_Ends.csv": "0566b5e73d0f6d80e9b1152457e2a54de4be2edf1ff12db0759ba84e5875520a",
    "Wide_Beams.csv": "4c3ed6c3bfeba4f00750c70fb9d3e31a31580fd73111a81ea57f7dade434bce1",
    "Six_Legs.csv": "3b78a5704e0366ae8d36854e42863f0c8a384d1fdf9ca6acb05649686df580fa",
    "Members.csv": "8fc51a211791840aa0f4468a26069c90d54ccd68cb7de118603f1b505cc59f8e",
    "References.csv": "de116fe5b649160ca49a6fef05f497bab0f6ec425a7be665bd25b3d9b996143a",
    "M1Checks63.csv": "d7a44c6242c809e94cf2150f96786b7720288dc8cfcfb44b9e42987291d4213b",
    "M1Beam63.csv": "bba14a65412ffd89b0492336b064ce8a1232cf1d7bbe194a8405e0588c5a6fb7",
    "M1Axial63.csv": "66e44572b2271e082fa886d7dd9a8a74464ea2f2f5cba75767b76cb9d5abe51f",
    "M1Column63.csv": "fdab38ba8d6808fefce0e4e1749f17a6aab62d63da7295abfc1ff402e6bf3f19",
    "M3Checks63.csv": "058858b611d78c45abf72d72c552ea1fa5e522bd376ccf845b5af992bb7774af",
    "M3Beam63.csv": "83e08855cb5df2de19e310fc624aa081e4940293b8f77543b1953cb04629e2f8",
    "M3Axial63.csv": "e9c786c36c462cfd1673f34aec9b39adba16f1dd539934479f0f665024cfd19f",
    "M3Column63.csv": "5f377031faf549213cd1e28623dd79aff41a52caa5bc536a441d3715a14b2b6b",
}


def read(file):
    """[REF docs/source/docs/validation/20261231_REVIEW63/reconcile63.py.md]"""
    data = file.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != PINS[file.name]:
        raise ValueError(f"Source mismatch {file.name}")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def close(a, b, tolerance=5.1e-6):
    """[REF docs/source/docs/validation/20261231_REVIEW63/reconcile63.py.md]"""
    assert abs(float(a) - float(b)) <= tolerance, (a, b)


def reconcile(folder, flat, layout):
    """[REF docs/source/docs/validation/20261231_REVIEW63/reconcile63.py.md]"""
    job = f"OutriggerBeamsT3_{layout}_Gorkha_XY_ULS_1"
    run = layout + " Gorkha XY"
    results = []

    def local(kind):
        prefix = "Review" if kind == "Checks" else "Members"
        path = folder if flat else folder / prefix / layout
        return read(path / f"{layout}{kind}63.csv")

    def add(
        family,
        method,
        scope,
        storey,
        member,
        use,
        above,
        count_unit,
        evidence,
        end="",
        record="",
        demand="",
        capacity="",
    ):
        results.append(
            dict(
                layout=layout,
                family=family,
                method=method,
                scope=scope,
                storey=int(float(storey)),
                member=int(float(member)),
                end=end,
                record_s=round(float(record), 6) if record != "" else "",
                use=round(float(use), 9),
                above_one=int(float(above)),
                count_unit=count_unit,
                demand_kN=demand,
                capacity_kN=capacity,
                evidence=evidence,
            )
        )

    final = BASE / "FINAL_SIZES"
    strength = BASE / "NONLINEAR_STRENGTH"
    (summary,) = [r for r in read(final / "Column_Strength.csv") if r["run"] == job]
    (s13,) = [
        r
        for r in read(strength / "Six_Legs.csv")
        if r["run"] == run and r["storey"] == "13"
    ]
    checks = local("Checks")
    columns, beams, axials = local("Column"), local("Beam"), local("Axial")
    assert all(r["job"] == job for table in (columns, beams, axials) for r in table)
    assert (
        len(columns) == float(summary["ends"]) == 900
        and len(beams) == 750
        and len(axials) == 450
    )
    actual = max(columns, key=lambda r: float(r["ratio"]))
    assert int(actual["samples"]) == 376
    close(actual["ratio"], summary["design_use"])
    assert int(actual["column"]) == float(summary["design_use_column"])
    assert int(actual["storey"]) == float(summary["design_use_storey"])
    assert sum(float(r["ratio"]) > 1 for r in columns) == float(
        summary["over_design_use"]
    )
    for key in (
        "design_use",
        "M45_plain_use",
        "M45_confined_use",
        "both_axes_use",
        "axial_use",
    ):
        column, storey = (
            int(float(summary[key + "_" + k])) for k in ("column", "storey")
        )
        end = actual["end"] if key == "design_use" else ""
        time = actual["record_s"] if key == "design_use" else ""
        if layout == "M1" and key in ("M45_confined_use", "both_axes_use"):
            (witness,) = [
                r
                for r in read(final / "Column_Ends.csv")
                if r["run"] == job
                and float(r["column"]) == column
                and float(r[key]) == float(summary[key])
            ]
            assert witness["end"] == "top"
            end = "J"
        add(
            "Column",
            key,
            "376 sampled states",
            storey,
            column,
            summary[key],
            summary["over_" + key],
            "ends",
            "Column_Strength" + (" and design event" if time else ""),
            end,
            time,
        )
    for key in ("compression_over_080P0", "compression_over_040"):
        row = max(axials, key=lambda r: float(r[key]))
        add(
            "Column",
            key,
            "Native axial envelope",
            row["storey"],
            row["column"],
            row[key],
            sum(float(r[key]) > 1 for r in axials),
            "columns",
            "Axial63",
            record=row["compression_record_s"],
        )
        if key.endswith("P0"):
            assert float(row[key]) >= float(summary["axial_use"]) - 5.1e-6
    for kind in ("column", "beam"):
        series = [r for r in checks if r["check"] == kind + "_core"]
        row = max(series, key=lambda r: float(r["use"]))
        add(
            kind.title(),
            kind + "_core",
            "Native core proxy",
            row["storey"],
            row["member"],
            row["use"],
            sum(float(r["use"]) > 1 for r in series),
            "pieces",
            "Checks63",
        )

    # The S13 label in Six_Legs is assigned on the four-leg design argmax
    # only. Recompute all competing piece ratios before labelling a peak.
    revised = {
        r["beam"]
        for r in read(final / "Wide_Beams.csv")
        if r["storey"] == "13"
        and all(
            r[zone + "_hoops"] == "\u00d816 at 100, 6 legs"
            for zone in ("start", "middle", "end")
        )
    }
    assert int(s13["legs_now"]) == 4 and len(revised) == 28 and "287" in revised
    assert all(
        float(r["width_mm"]) == 950
        and float(r["depth_mm"]) == 1150
        and r["storey"] == "13"
        for r in beams
        if r["beam"] in revised
    )
    steel4 = math.pi * 16**2 / 100 / 950 * 550
    strut = 10 * math.sqrt(1.3 * 36 * 4.4482216152605 / 25.4**2)
    assert steel4 < strut < 1.5 * steel4
    design, expected = (
        [r for r in checks if r["check"] == code]
        for code in ("beam_shear_torsion", "beam_shear_expected")
    )
    assert len(design) == len(expected) == 3300
    pieces = []
    for d, e in zip(design, expected, strict=True):
        assert all(d[k] == e[k] for k in ("storey", "member", "demand"))
        force, c4, h4 = float(d["demand"]), float(d["limit"]), float(e["limit"])
        c6, h6 = c4, h4
        if d["member"] in revised:
            area = h4 / steel4  # b*d / 1000
            assert 900 < area * 1000 / 950 < 1150
            c6 = min(4.0, c4 / area + 0.5 * steel4 * 0.87 * 415 / 550) * area
            h6 = strut * area
            close(c6 / area, 4.0)
        pieces.append(
            dict(
                member=d["member"],
                storey=d["storey"],
                force=force,
                design4=c4,
                expected4=h4,
                factor4=0.75 * h4,
                design6=c6,
                expected6=h6,
                factor6=0.75 * h6,
            )
        )
    changed = [r for r in pieces if r["member"] in revised]
    assert len(changed) == 124
    for key, group in (
        ("design4", pieces),
        ("expected4", pieces),
        ("factor4", pieces),
        ("design6", changed),
        ("expected6", changed),
        ("factor6", changed),
        ("design6", pieces),
        ("factor6", pieces),
    ):
        peak = max(group, key=lambda r: r["force"] / r[key])
        value = peak["force"] / peak[key]
        time = ""
        if key == "design4":
            row = max(beams, key=lambda r: float(r["sampled_equivalent_use"]))
            assert row["beam"] == peak["member"] == s13["beam"]
            close(value, s13["use_now"])
            close(peak["force"], s13["shear_kN"])
            close(row["sampled_equivalent_kN"], peak["force"])
            close(peak["force"] / peak["expected4"], s13["use_real_now"])
            time = row["shear_torsion_record_s"]
        if key in ("design6", "expected6") and group is changed:
            close(
                value, s13["use_six_legs" if key == "design6" else "use_real_six_legs"]
            )
        scope = "28 S13 receivers" if group is changed else "All 750 beams"
        evidence = "Checks63" if key.endswith("4") else "Fixed demand, revised S13 only"
        add(
            "Beam",
            key,
            scope,
            peak["storey"],
            peak["member"],
            value,
            sum(r["force"] > r[key] for r in group),
            "pieces",
            evidence,
            record=time,
            demand=round(peak["force"], 6),
            capacity=round(peak[key], 6),
        )
    comparisons = {
        "Members": {
            "both_axes_use": "Bending in both directions",
            "axial_use": "Axial force over 0.80",
            "expected4": "Shear and torsion over the real strength",
        },
        "References": {
            "M45_confined_use": "Bending with axial force over the confined",
            "design_use": "Bending with axial force over the unconfined",
            "factor4": "Shear and torsion over the real strength",
            "design4": "Shear and torsion over the design",
        },
    }
    for filename, labels in comparisons.items():
        published = read(strength / f"{filename}.csv")
        for method, label in labels.items():
            (row,) = [item for item in published if item["compared"].startswith(label)]
            (item,) = [item for item in results if item["method"] == method]
            close(row[run], item["use"])
            if row["run"] == run:
                assert (
                    float(row["place"]) == item["member"]
                    and float(row["storey"]) == item["storey"]
                )
    return results


if __name__ == "__main__":
    import os
    import psutil

    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
    if not __debug__:
        raise RuntimeError("Enable assertions")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("new_csv", type=Path)
    cli.add_argument("--flat", action="store_true")
    args = cli.parse_args()
    table = [r for m in ("M1", "M3") for r in reconcile(args.input, args.flat, m)]
    with args.new_csv.open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=table[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    print("Verified method rows", len(table))
