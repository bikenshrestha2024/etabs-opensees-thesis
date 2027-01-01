"""[REF docs/source/docs/validation/20261231_REVIEW63/matched63.py.md]
Attribute seven published critical-window joint shear peaks to their actual job IDs.

Run from the repository root with matched63.py NEW_CSV. Only these seven rows
of the expanding Checks.csv are pinned. Use the b59f6cfd2 checkout for the other
tables and method sources. The three files defining the computation are checked
as text only. No solver or run directory is accessed.

check_runs.joint obtains each lever arm from the run's stored beam reinforcement.
The joint capacity comes from the first queue's model-matched linear check. The
geometry check alone does not verify bar identity. The archived peak table gives
only a rounded ratio, direction and location. Exact kN reactions and peak times
are absent. Below we infer the nominal denominator for the listed location from
the public schedule using check_trials.installed_joints. This is conditional on
the same column cage being used in that linear check. The receiver beam's four
or six shear legs are not the legs of the column hoops in the joint.

The alternative uses the same face factor but the weaker adjacent column cage
from Review 62. The reported sensitivity is specific to the original governing
location. The Review 62 bar-force test uses a different numerator and compares
supplemental link area, so it has no equivalent total shear ratio. No direct
panel history or continuous roof reversal bound follows from these samples.
"""

import argparse
import json
from pathlib import Path
import csv, math, hashlib, io

ROOT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
SRC = Path("docs/validation")
SIZES = SRC / "20261230_FINAL_SIZES/Tables"
FINAL = SRC / "20261231_FINAL_RUNS"
FILES = (
    ROOT / "REVIEW_57/T3_Inputs57.csv",
    ROOT / "REVIEW_62/JointDirections62.csv",
    SIZES / "Map.csv",
    SIZES / "Sections.csv",
    Path("components/nonlinear_time_history/joint_shear.py"),
    FINAL / "check_runs.py",
    SRC / "20261230_OUTRIGGER_BEAMS/check_trials.py",
)
SOURCE = FINAL / "QuickResults/Sizes/Checks.csv"


def _read(path):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return data


def _records(path):
    return csv.DictReader(io.StringIO(_read(path).decode("utf-8-sig")))


def _select():
    jobs = {r["job"]: r for r in _records(FILES[0])}
    rows = sorted(
        (
            r
            for r in _records(SOURCE)
            if r["run"] in jobs and r["check"] == "joint_shear"
        ),
        key=lambda r: r["layout"],
    )
    return jobs, rows


PINS = (
    "fc843310c55a41c30ae8625fda00becb54e24153706d292c6ea7ca75de2fc20c",
    "2d82b0b9f5684696ac89e967bf626d00f5c14b86cf39205e64376cb1fe2c8f0c",
    "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
    "840dbe733dbd3a149059fba40ab19fc0684bd2f9eb4e79330cbac615184565fb",
    "ae17b573bca8b92485da45d7af9579dcdcab87c63d6f329bdfec14cf908f55e6",
    "6e945c106833208f46e5204b5ad9d1db30ff8e65d0b096400e57d69be80a72ef",
    "d32251b164956dcb72e148edce1418bb9e0ffd910e62f4e5282f17525bf2dd4a",
)
ROWS = "954a6729be7efead12435b6e96ac4be0324c241e25465a22a8a391364da0da4c"
BASE = "b59f6cfd274571b5418cdc78525980329cc5ae3a"


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def _compare():
    for file, pin in zip(FILES, PINS, strict=True):
        _require(hashlib.sha256(_read(file)).hexdigest() == pin, file.name)
    jobs, rows = _select()
    _require(
        len(jobs) == 7 and [x["layout"] for x in rows] == [f"M{i}" for i in range(7)],
        "layout coverage",
    )
    _require(
        hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest() == ROWS,
        "The seven published rows changed",
    )
    joints = {(r["column_below"], r["axis"]): r for r in _records(FILES[1])}
    _require(len(joints) == 900, "joint coverage")
    cards = {r["id"]: r for r in _records(FILES[3])}
    columns = {}
    beams = {}
    for r in _records(FILES[2]):
        card = cards[r["matched_id"]]
        if r["kind"] == "COLUMN":
            columns[r["member"]] = card
        elif r["kind"] == "BEAM":
            beams.setdefault(r["member"], set()).add(
                (float(card["width_mm"]), float(card["depth_mm"]))
            )
    for row in rows:
        job = jobs[row["run"]]
        _require(
            job["axis"] == row["direction"] == "XY"
            and job["layout"] == row["layout"]
            and job["event"] == row["event"]
            and job["part"] == row["part"] == "1",
            "job identity",
        )
        column, axis = row["place"].split()
        j = joints[column, axis]
        _require(j["storey"] == row["storey"] == "13", "critical storey")
        _require(
            all(beams[k] == {(950.0, 1150.0)} for k in j["beams"].split()), "beam size"
        )
        lower, upper = columns[column], columns[j["column_above"]]
        for c in (lower, upper):
            _require(
                c["legs_y"] == c["legs_z"]
                and tuple(
                    float(c[k])
                    for k in (
                        "width_mm",
                        "depth_mm",
                        "fck_MPa",
                        "fy_MPa",
                        "link_mm",
                        "pitch_mm",
                    )
                )
                == (1300.0, 1300.0, 45.0, 550.0, 12.0, 75.0),
                "column schedule",
            )
        concrete = (
            {2: 1.0, 3: 1.2, 4: 1.5}[int(j["faces"])]
            * 950.0
            * 1300.0
            * math.sqrt(45.0)
            / 1000
        )
        hoop_row = math.floor(1150 / 75) * math.pi * 12**2 / 4
        area = hoop_row * int(lower["legs_y"])
        weak = hoop_row * min(int(c["legs_y"]) for c in (lower, upper))
        _require(
            abs(concrete - float(j["Vjc_faces_kN"])) < 1e-6
            and abs(weak - float(j["assumed_Ajh_mm2"])) < 1e-6,
            "Review 62 section mismatch",
        )
        strength = concrete + 0.55 * area
        other = concrete + 0.55 * weak
        use = float(row["use"])
        yield dict(
            layout=row["layout"],
            job=row["run"],
            part=1,
            storey=row["storey"],
            column_below=column,
            axis=axis,
            check=row["check"],
            published_use=row["use"],
            numerator="sampled max abs(sum of signed beam pulls (M/z plus or minus N/2) minus column shear), z = 0.9d",
            denominator="joint concrete with face factor plus lower column hoops at Fe550",
            faces=j["faces"],
            beam_mm="950 x 1150",
            column_mm="1300 x 1300",
            fck_MPa=45,
            link_mm=12,
            pitch_mm=75,
            lower_legs=lower["legs_y"],
            upper_legs=upper["legs_y"],
            reconstructed_concrete_kN=round(concrete, 5),
            conditional_lower_hoops_kN=round(0.55 * area, 5),
            conditional_total_kN=round(strength, 5),
            conditional_weaker_total_kN=round(other, 5),
            weaker_at_same_location_approx=round(use * strength / other, 5),
            limitation="Reconstructed denominator conditional on linear cage identity. No peak time or roof reversal envelope in this table.",
            source_commit=BASE,
            selected_rows_sha256=ROWS,
        )


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    rows = list(_compare())
    with parser.parse_args().target.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    _main()
