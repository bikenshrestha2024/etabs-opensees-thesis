"""Audit published bending references against recorded forces. No section or building solves.

[REF docs/source/docs/validation/20261230_REVIEW57/check_claude57.py.md]
[REF README_column.md]
"""

import argparse
import csv
import hashlib
import json
import os
import shutil
from collections import Counter
from pathlib import Path

import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)
for key in (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import numpy as np

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
CLAUDE = PUBLIC / "FINAL_SIZES"
LOCATIONS = {
    "L5R40": "Study42/Trials",
    "Original": "OutriggerBeams/T1/Nonlinear",
    "Common": "OutriggerBeams/T1/Nonlinear_M0_M6",
    "B21": "OutriggerBeams/B21/Nonlinear",
}


def pin(path, digest):
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == digest, path


def read(path, digest):
    pin(path, digest)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def records(root, src, evidence, bykey, ends, base):
    job = src["job"]
    p = root / LOCATIONS[src["variant"]] / "Runs" / job
    pin(p / "Finished.json", evidence["finished_sha256"])
    done = json.loads((p / "Finished.json").read_bytes())
    pin(p / "Identity.json", done["identity_sha256"])
    meta = json.loads((p / "Identity.json").read_bytes())["job"]
    assert meta["id"] == job and meta["plan"]["orientation"] == src["axis"]
    h = p / done["run"] / "NONLINEAR_RC" / src["axis"]
    pin(h / "Member_History.f32", done["member_sha256"])
    pin(h / "Full_Recorder_Index.json", evidence["index_sha256"])
    pin(h / "Designed_Reinforcement_In_Model.json", evidence["material_sha256"])
    index = json.loads((h / "Member_History_Index.json").read_bytes())
    (group,) = [x for x in index["groups"] if x["category"] == "COLUMN"]
    samples = np.memmap(h / "Member_History.f32", dtype="<f4", mode="r").reshape(
        -1, index["columns"]
    )
    first = 1 + group["first"]
    width = len(group["channels"])
    data = samples[:, first : first + 450 * width].reshape(-1, 450, width)
    m = group["members"]
    assert len(m) == len(set(m)) == 450 and len(samples) == int(src["samples"])
    a = np.loadtxt(h / "Column_Axial_History.csv", delimiter=",", skiprows=1)
    assert a.shape == (int(src["states"]), 451)
    i = np.searchsorted(a[:, 0], samples[:, 0].astype(float) - 1e-6)
    np.testing.assert_allclose(a[i, 0], samples[:, 0], atol=1e-6, rtol=0)
    t = meta["plan"]["start_s"] + a[i, 0]
    axial = -data[:, :, group["channels"].index("N")].astype(float)
    np.testing.assert_allclose(a[i, 1:], axial, atol=0.01, rtol=1e-6)
    limit = np.array(
        [0.8 * (0.85 * 36 * (1300**2 - bykey[c]) + 550 * bykey[c]) / 1000 for c in m]
    )
    selected = [r for r in ends if r["run"] == job]
    for x in selected:
        j = m.index(str(int(float(x["column"]))))
        e = "I" if x["end"] == "foot" else "J"
        k = int(np.argmin(abs(t - float(x["record_s"]))))
        np.testing.assert_allclose(
            [
                t[k],
                axial[k, j],
                *[
                    data[k, j, group["channels"].index("M" + axis + "_" + e)]
                    for axis in "YZ"
                ],
                axial[:, j].max() / limit[j],
            ],
            [
                float(x[q])
                for q in ["record_s", "axial_kN", "My_kNm", "Mz_kNm", "axial_use"]
            ],
            atol=5.1e-6,
            rtol=0,
        )
    worst = max(
        (z for z in base if z["job"] == job and z["geometry"] == "T3 historical"),
        key=lambda r: float(r["pmm_reference"]),
    )
    when = float(worst["record_s"])
    return {
        "published_design_rows_checked": len(selected),
        "sample_080P0_use": float(np.max(axial / limit)),
        "all_axial_080P0_use": float(np.max(a[:, 1:] / limit)),
        "base_net002": worst["pmm_reference"],
        "base_column": worst["column"],
        "base_time_s": when,
        "base_kN": worst["compression_kN"],
        "base_My_kNm": worst["My_kNm"],
        "base_Mz_kNm": worst["Mz_kNm"],
        "same_time_in_samples": int(np.min(abs(t - when)) < 1e-6),
        "nearest_sample_offset_s": round(float(np.min(abs(t - when))), 7),
    }


def run(root, dest, write):
    assert __debug__
    assert (
        psutil.virtual_memory().available > 4.25 * 2**30
        and shutil.disk_usage(root).free > 18 * 2**30
    )
    strength = read(
        CLAUDE / "Column_Strength.csv",
        "8d89457807366698f334bda2a4b56145c3f05bbfc6dbe69c9a49d9ce630fbbad",
    )
    ends = read(
        CLAUDE / "Column_Ends.csv",
        "202ffe54f7c0d045bf452307b55f7efbc3ee9483d50b873bdc5613b630a77427",
    )
    s52 = read(
        PUBLIC / "REVIEW_52/ColumnSummary52.csv",
        "d108a67b65d12934f1a91e7eacb1cab1ccadf2f5f24b2ae8ecfbaf3706abe839",
    )
    subset = read(
        PUBLIC / "REVIEW_52/ColumnOptions52.csv",
        "11374612863030ecf42d69458e7422fdd6272bfd61870e440405f7f08cc5bd3b",
    )
    base = read(
        dest / "ColumnBase57.csv",
        "8b05d3c5b4e1d5059ac76baf63377209d9840b4a0b4c39e856faf3b6bf5ef077",
    )
    source = read(
        dest / "ColumnEvidence57.csv",
        "8dafbba7ce47daed0cff57a52658a136be330db1dc885f8e51370d89633d7d5d",
    )
    members = read(
        dest / "ColumnMembers57.csv",
        "cbf0590c0cb3db9a4b30d2c6d6d3b5af446c1d430c00e5dffa36372b031a1d2f",
    )
    cards = read(
        dest / "ColumnCards57.csv",
        "9fe1a2422fd59c0cd9d27b2b1fd0dba3d63f6f730a45a992382aaa231eedb06e",
    )
    areas = {
        x["card"]: float(x["area_steel_mm2"])
        for x in cards
        if x["geometry"] == "T3 historical"
    }
    bykey = {x["column"]: areas[x["card"]] for x in members if x["study"] == "T3"}
    over = [
        x
        for x in subset
        if x["option"] == x["installed"] and float(x["sample_max"]) > 1
    ]
    assert len(ends) == len({(x["column"], x["end"]) for x in ends}) == 179
    assert (
        len(over) == 32
        and len({r["column"] for r in over}) == 15
        and len({(r["column"], r["end"]) for r in over}) == 20
    )
    assert sum(float(x["design_use"]) > 1 for x in ends) == 20
    assert len({x["run"] for x in strength}) == len(strength) == 9
    out = []
    count = Counter(r["job"] for r in over)
    for row in strength:
        job = row["run"]
        (summary,) = [x for x in s52 if x["job"] == job]
        (ev,) = [x for x in source if x["job"] == job]
        assert int(summary["ends"]) == float(row["ends"]) == 900
        assert int(summary["ends_over"]) == float(row["over_design_use"]) == count[job]
        assert round(float(summary["sample_max"]), 5) == float(row["design_use"])
        held = records(root, summary, ev, bykey, ends, base)
        assert round(held["sample_080P0_use"], 5) == float(row["axial_use"])
        assert float(row["over_M45_confined_use"]) == 0
        peak = [
            z
            for z in ends
            if z["run"] == job and z["M45_confined_use"] == row["M45_confined_use"]
        ]
        assert len(peak) <= 1
        out.append(
            {
                **row,
                "states": summary["states"],
                "samples": summary["samples"],
                "confined_peak_column_if_listed": peak[0]["column"] if peak else "",
                "confined_peak_storey_if_listed": peak[0]["storey"] if peak else "",
                "confined_peak_end_if_listed": peak[0]["end"] if peak else "",
                **held,
            }
        )
    a = max(ends, key=lambda x: float(x["M45_confined_use"]))
    assert (
        a["M45_confined_use"]
        == max(out, key=lambda r: float(r["M45_confined_use"]))["M45_confined_use"]
        == "0.75281"
    )
    assert sum(x["published_design_rows_checked"] for x in out) == 179
    path = dest / "ColumnClaude57.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            assert list(csv.DictReader(f)) == [
                {k: str(v) for k, v in x.items()} for x in out
            ]
    elif write:
        with path.open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, list(out[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(out)
    print(
        "Verified 179 saved action tuples. Published confined maximum",
        a["M45_confined_use"],
        a["column"],
        a["storey"],
        a["end"],
    )
    print("Axial use, all clock points", max(z["all_axial_080P0_use"] for z in out))
    print(
        "Sample and all clock counts",
        sum(int(z["samples"]) for z in out),
        sum(int(z["states"]) for z in out),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("outputs", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    run(args.outputs, args.destination, args.write)
