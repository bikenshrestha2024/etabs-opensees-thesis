"""[REF docs/source/docs/validation/20261231_REVIEW63/compare63.py.md]
Build the seven-layout comparison from the five frozen columns and the two new windows.
"""

import csv
import math
from pathlib import Path
import sys

ROOT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")


def _rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _load(folder):
    data = _rows(ROOT / "REVIEW_62/Decisions62.csv")
    assert len(data) == 32 and all(x["M1"] == x["M3"] == "Pending" for x in data)

    def get(m, name):
        if (folder / (m + name + "63.csv")).exists():
            return _rows(folder / (m + name + "63.csv"))
        if name.startswith("Wall"):
            return _rows(folder / "Cuts" / m / (name[4:] + ".csv"))
        (match,) = (
            folder.glob("*/*/" + m + name + "63.csv")
            if m
            else folder.glob("Bounds/" + name + "63.csv")
        )
        return _rows(match)

    for m in ("M1", "M3"):
        peaks = {x["check"]: x for x in get(m, "Peaks")}
        job = "OutriggerBeamsT3_" + m + "_Gorkha_XY_ULS_1"
        (window,) = get(m, "Window")
        assert (
            window["job"] == job
            and len(peaks) == 34
            and float(window["achieved_s"]) == 7.5
        )
        (c,) = (
            x
            for x in _rows(ROOT / "FINAL_SIZES/Column_Strength.csv")
            if x["run"] == job
        )
        assert float(c["ends"]) == 900
        axial = get(m, "Axial")
        assert len(axial) == 450
        (summary,) = get(m, "WallSummary")
        assert summary["job"] == job and summary["states"] == window["states"]
        table = get(m, "WallYield")
        joints = [r for r in get("", "JointSummary") if r["layout"] == m]
        assert sum(int(x["upper_end_bounds"]) for x in joints) == 864

        def put(i, value):
            v = float(value)
            assert math.isfinite(v) and v >= 0
            data[i][m] = f"{v:.6f}" if i != 5 else str(int(v))

        for i, k in {
            0: "drift",
            4: "column_axial",
            6: "column_core",
            7: "column_shear",
            10: "beam_core",
            11: "beam_shear_torsion",
            12: "wall_core",
            13: "wall_shear_pier",
            14: "wall_shear_pier_concrete",
            15: "plate_shear",
            20: "coupling_shear",
            22: "coupling_turn",
            26: "brace_compression",
            27: "brace_tension",
            28: "brace_shortening",
            29: "brace_extension",
        }.items():
            assert peaks[k]["role"] == data[i]["kind"], k
            put(i, peaks[k]["use"])
        put(1, c["M45_confined_use"])
        put(2, max(float(r["compression_over_080P0"]) for r in axial))
        put(3, max(float(r["max_T_over_FyAs"]) for r in axial))
        put(5, peaks["column_axial"]["over"])
        for i, region in [(8, "BEAM"), (9, "WALL")]:
            (row,) = (
                x
                for x in get("", "RestraintBounds")
                if x["layout"] == m and x["region"].startswith(region)
            )
            put(i, row["sample_over_conditional_limit_floor_upper"])
        for i, basis, crit in [
            (16, "all_f64", "NMV_0.9Fy"),
            (17, "sampled_f32", "NMV_1.1Fy"),
            (18, "all_f64", "NMV_1.1Fy"),
            (19, "all_f64", "NMV_1.1Fy"),
        ]:
            cuts = [x for x in table if x["basis"] == basis and x["criterion"] == crit]
            assert len(cuts) == len({x["cut"] for x in cuts}) == 375
            put(i, max(float(x["use"]) for x in cuts))
        put(21, 0.87 * float(summary["sampled_combined_ref"]))
        for i, k in [(23, "base"), (24, "side"), (25, "side_415")]:
            put(i, max(float(x[k + "_max_link_use"]) for x in joints))
        assert not any(k.startswith("damper") for k in peaks)
        data[30][m] = data[31][m] = "Absent"
        assert all(x[m] != "Pending" for x in data)
    data[1][
        "note"
    ] = "Sampled confined interaction from the M45 column table. The separate biaxial comparison uses a different surface."
    data[2][
        "note"
    ] = "Plain P₀ at the member’s actual bar area. Maxima are independent of the interaction locations."
    data[5]["note"] = "Column occurrences per layout above the axial reference."
    for i in (18, 19):
        data[i][
            "note"
        ] += " M1 and M3 have exact all-state peaks, so their bounds coincide."
    return data


def main(source, target):
    """[REF docs/source/docs/validation/20261231_REVIEW63/compare63.py.md] Write a fresh matrix after checking case identity and complete coverage."""
    data = _load(source)
    with target.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
