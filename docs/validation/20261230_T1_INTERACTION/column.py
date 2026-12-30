"""Compare actual column cages at fixed recorded actions. No analysis starts.

[REF docs/source/docs/validation/20261230_T1_INTERACTION/column.py.md]
"""

import csv
import hashlib
import itertools
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [
    str(ROOT),
    str(HERE.parent / "20261230_REVIEW49/Compare"),
    str(HERE.parent / "20261230_REVIEW49/Columns"),
]
import compare49 as audit
import numpy as np
import pmm49 as section_check

from components.nbc105 import reinforcement_design as rd

# Verified common cages and the model-specific elastic summary. Never search parent folders.
PINS = {
    "M0": (
        "9f45ff812721e8d6118aa22c69925922b95e913f8f143dd375a72cb5142cc246",
        "dececdebf705b46966ac8b10f62ddb6a21caddbe1c70c1605943d388f784914b",
    ),
    "M1": (
        "bbd3d7a40fb30bf1f1b721060cec301d38998afe46bd463942a8e9d7d53d7715",
        "5c39db2ecde592ea8f87a9fa56d2997b93aad432d077380e4a85f1b150cc0d3d",
    ),
    "M3": (
        "656ea75aa2ec1a065ee4fbead9202e0f5ec1030cd991ef4eeb722b959486829b",
        "50a360665f288b992611d871bb68baf2c9d8ec0ce412a823e1383cf9fd22786c",
    ),
    "M2": (
        "1a9383739c8b884ccc54fc226df4efbb0b8174d571f1e6d06fda9dc7f5a23118",
        "84f3dd36b6225a3386d0be80b39a1209fbf46b686a07a95ace10a6ddf445a94f",
    ),
    "M4": (
        "ed82ed76c6ea0ead4d22bbb939b8c60b0576259c39f3274945978718b7ef501f",
        "6a44d06bef4e2b2ae9ed3cbdf3f7a71ea35a3de5ecfeb69c98b11acce343fb6a",
    ),
    "M6": (
        "215a82a266301f921c32da7019375bfa6fd8f6cad472a9676958208815af61a3",
        "8e92f19493acd899b9541022bf210a5da070d81246cae0f0315f43a64068adec",
    ),
}
FILES = (
    "Column_Peak_Local_Force.out",
    "Column_Axial_History.csv",
    "Member_History_Index.json",
    "Full_Recorder_Index.json",
    "Concurrent_Final_Frame_Actions.csv",
)
# Finished receipt, digest of the five file hashes in FILES order, accepted states including initial.
RUNS = {
    "M0": (
        "fdb2078f0e0b6e0cb99b788cd21ec60ef1e6f4302a20702ce6e0f8a20eb5f829",
        "6db2ebe4cf197714efe64ea475dd7b1861b12a5332c21ee1e8c08caaf08990ab",
        2274,
    ),
    "M1": (
        "b819d23cc809c28640fb03529b3302d310e23b1ea6da866b0943870ec40a2df2",
        "cd192bb4798564a1adeebbb66ce3be2cf46c4322dfe1fd512dbf1b8defa83269",
        2262,
    ),
    "M2": (
        "2ffb5ab7aa95c56c79e3650a0efa0acb9c7b49819f08c7876a180951bcc0821a",
        "c75c59b3472390146bcd08aa87ed24b97d310531efd51f8cfe5fa3166608770b",
        2249,
    ),
    "M3": (
        "de581eefbd010ccafee5fbc68f687b9783892e80fa5e72482640966c411f47a9",
        "6e608c7545b4928c570c43965a018ddc0a51e425a1f049a2b1592309ccbf33ae",
        2275,
    ),
}
SMALL = "87100a76a6198922"
LARGE = "091c9effa2b58d55"
FOCUS = {"193", "199"}


def _case(cm, layout):
    bars = cm / "Bars" / layout
    verified = audit.read(bars / "Verified.json", PINS[layout][0])
    linear = audit.read(cm / "Linear" / f"T1_{layout}_AISC.json", PINS[layout][1])
    schedule = audit.read(bars / "Reinforcement_Design.json", verified["sha256"]["Reinforcement_Design.json"])
    assert layout == schedule["layout"] == verified["layout"]
    assert linear["model_sha256"] == verified["model_sha256"] == schedule["model_sha256"]
    case = cm.parent / "Cases" / layout
    model = audit.read(case / "OpenSees_Complete_Model_Data_V118.json", verified["model_sha256"])
    audit.sha(case / "OpenSees_Complete_Model_Config_V118.json", verified["config_sha256"])
    objects = {}
    points = {}
    for g in schedule["frame_map"]:
        if g["kind"] != "COLUMN":
            continue
        (idx,) = g["indices"]
        item = model["frames"][idx]
        assert item["category"] == "COLUMN" and item["object"] == g["member"] not in objects
        sid = g["matched_id"]
        cage = schedule["sections"][sid]
        assert [float(cage[k]) for k in ("width_mm", "depth_mm", "fck_MPa", "fy_MPa")] == [1300, 1300, 45, 550]
        pts = [tuple(p) for p in json.loads(cage["fibres_y_z_mm_area_mm2"])]
        assert math.isclose(sum(p[2] for p in pts), float(cage["As_mm2"]), abs_tol=0.001)
        assert len(pts) == int(cage["bars"])
        if g["member"] in FOCUS:
            x = 0.0 if g["member"] == "193" else 24.0
            assert [model["nodes"][str(n)] for n in item["nodes"]] == [[x, 6.0, 95.8], [x, 6.0, 99.6]]
            assert sid == SMALL and float(cage["link_mm"]) == 12 and float(cage["pitch_mm"]) == 75
        points[sid] = pts
        objects[g["member"]] = (idx, sid, round(item["length"] * 1000))
    assert len(objects) == 450 and len(points) == 4
    original = points[SMALL]
    assert set(original) < set(points[LARGE]) and len(original) == 20 and len(points[LARGE]) == 28
    assert all(math.isclose(a, math.pi * 36**2 / 4) for _, _, a in points[LARGE])
    points["Mid"] = original + [(y, z, original[0][2]) for y, z in [(0, 576), (0, -576), (576, 0), (-576, 0)]]
    return case, linear, model, objects, points, verified


def _use(cage, forces, height):
    ratios, outside = section_check.evaluate(cage, *np.moveaxis(forces, -1, 0), height)
    assert np.all(np.isfinite(ratios)) and not np.any(outside)
    return ratios


def _states(cm, verified, columns, cages):
    layout = verified["layout"]
    receipt, digests, count = RUNS[layout]
    run = layout + "_Loma-Prieta_XY_ULS_1"
    top = cm / "Runs" / ("OutriggerBeamsT1_" + run)
    done = audit.read(top / "Finished.json", receipt)
    ident = audit.read(top / "Identity.json", done["identity_sha256"])
    assert ident["bars_sha256"] == PINS[layout][0] and ident["job"]["model_sha256"] == verified["model_sha256"]
    assert ident["job"]["plan"]["start_s"] == 4.355
    assert ident["job"]["motion_x_sha256"] == "0c75255db1d68e679ea653908085c1988a1109ff39959958c42ec5b230262164"
    assert ident["job"]["motion_y_sha256"] == "2411a0d960d5131e0d5e8bf5e2c5d37c678ef4d8d2a7c89347cf464f12a70e16"
    folder = top / run
    audit.sha(folder / "Completed.json", done["completed_sha256"])
    audit.sha(folder / "Reinforcement_Design.json", verified["sha256"]["Reinforcement_Design.json"])
    path = folder / "NONLINEAR_RC/XY"
    hashes = "".join(audit.sha(path / name) for name in FILES)
    assert hashlib.sha256(hashes.encode()).hexdigest() == digests
    audit.sha(path / "Member_History.f32", done["member_sha256"])
    idx = audit.read(path / "Member_History_Index.json")
    full = audit.read(path / "Full_Recorder_Index.json")
    assert "Frame N is positive in tension" in idx["sign"]
    (group,) = [x for x in idx["groups"] if x["category"] == "COLUMN"]
    (native,) = [x for x in full["native"] if x["file"] == "Column_Peak_Local_Force.out"]
    assert native["tags"] == group["tags"] and group["members"] == native["source"]
    assert native["channels"] == [p + "_" + e for e in "IJ" for p in ("N", "Vy", "Vz", "T", "My", "Mz")]
    series = np.memmap(path / idx["data"], dtype="<f4", mode="r").reshape(-1, idx["columns"])
    nchan = len(group["channels"])
    first = 1 + group["first"]
    block = series[:, first : first + 450 * nchan].reshape(-1, 450, nchan)
    axial = np.loadtxt(path / "Column_Axial_History.csv", delimiter=",", skiprows=1)
    with (path / "Column_Axial_History.csv").open(encoding="utf-8-sig") as stream:
        headers = next(csv.reader(stream))
    clock = axial[:, 0]
    assert len(clock) == count == done["gate"]["accepted_states"] and clock[0] == 0 and clock[-1] == 5.5
    assert np.all(np.diff(clock) > 0) and np.isfinite(axial).all()
    sel = np.searchsorted(clock, series[:, 0].astype(float) - 1e-6)
    assert len(sel) == 276 and np.all(np.diff(sel) > 0) and sel[-1] == len(clock) - 1
    np.testing.assert_allclose(clock[sel], series[:, 0], rtol=0, atol=1e-6)
    native_data = np.loadtxt(path / native["file"]).reshape(3, 450, 12)
    peaks = native_data[2]
    np.testing.assert_allclose(peaks, np.abs(native_data[:2]).max(axis=0))
    final = {(int(x["element_tag"]), x["end"]): x for x in audit.rows(path / "Concurrent_Final_Frame_Actions.csv")}
    archive = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_T1"
    saved = {(x["column"], x["end"]): float(x["ratio"]) for x in audit.rows(archive / "ColumnPMM.csv")}
    assert len(saved) == 900
    rows, flags = [], []
    for j, (tag, name) in enumerate(zip(group["tags"], group["members"], strict=True)):
        if layout != "M2" and name not in FOCUS:
            continue
        index, sid, height = columns[name]
        storey = 1 + full["storey_of"][str(tag)]
        assert index + full["frame_tag_base"] == tag and headers[j + 1] == f"C{name}_S{storey}_N_kN"
        n = axial[:, j + 1]
        sample_n = -block[:, j, group["channels"].index("N")].astype(float)
        np.testing.assert_allclose(n[sel], sample_n, rtol=1e-6, atol=0.0001)
        for k, end in enumerate("IJ"):
            my, mz = (block[:, j, group["channels"].index(key + "_" + end)].astype(float) for key in ["MY", "MZ"])
            np.testing.assert_allclose(
                [sample_n[-1] * (1 - 2 * k), my[-1], mz[-1]],
                [float(final[tag, end][c]) for c in ["N_kN", "My_kNm", "Mz_kNm"]],
                rtol=2e-6,
                atol=0.00005,
            )
            np.testing.assert_allclose(
                native_data[:2, j, k * 6], [min(n * (1 - 2 * k)), max(n * (1 - 2 * k))], rtol=1e-6, atol=0.0001
            )
            ymax, zmax = peaks[j, 4 + k * 6 : 6 + k * 6]
            # Native extrema are printed to seven significant digits. Guard rounding outwards.
            ycap, zcap = ymax * 1.00001 + 0.0001, zmax * 1.00001 + 0.0001
            assert max(abs(my)) <= ycap and max(abs(mz)) <= zcap
            for key in [sid, "Mid", LARGE] if name in FOCUS else [sid]:
                cage = cages[key]
                u = _use(cage, np.stack([sample_n, my, mz], axis=1), height)
                if key == sid and layout == "M2":
                    assert math.isclose(max(u), saved[name, end], rel_tol=1e-9)
                # Both monotone moment terms are bounded at each recorded N. Also include the
                # near-concentric branch by checking zero moments at that same compression.
                upper = np.maximum(
                    *[
                        _use(cage, np.column_stack((n, np.full_like(n, y), np.full_like(n, z))), height)
                        for y, z in ((ycap, zcap), (0.0, 0.0))
                    ]
                )
                assert np.all(u <= upper[sel] + 1.0e-5)
                jmax = int(u.argmax())
                row = {
                    "column": name,
                    "storey": storey,
                    "end": end,
                    "cage": key,
                    "bars": cage.bars,
                    "area_mm2": cage.area,
                    "samples": len(u),
                    "above": int((u > 1).sum()),
                    "sample_max": max(u),
                    "record_s": 4.355 + clock[sel[jmax]],
                    "compression_kN": sample_n[jmax],
                    "My_kNm": my[jmax],
                    "Mz_kNm": mz[jmax],
                    "moment_y_envelope_kNm": ymax,
                    "moment_z_envelope_kNm": zmax,
                    "states": len(n),
                    "upper_bound": max(upper),
                    "bound_above": int((upper > 1).sum()),
                }
                rows.append(row)
                if key == sid:
                    for j0 in np.flatnonzero(u > 1):
                        flags.append(
                            {
                                "column": name,
                                "end": end,
                                "record_s": 4.355 + clock[sel[j0]],
                                "compression_kN": sample_n[j0],
                                "My_kNm": my[j0],
                                "Mz_kNm": mz[j0],
                                "sample_ratio": u[j0],
                            }
                        )
    if layout != "M2":
        assert len(rows) == 12 and all(x["sample_max"] <= x["upper_bound"] for x in rows)
        return rows, flags
    assert len(flags) == 5 and len(rows) == 908
    assert {(x["column"], x["end"]) for x in flags} == {("193", "J")}
    prior = {
        (x["column"], x["end"], int(x["bars"])): float(x["ratio"])
        for x in audit.rows(archive / "ColumnSensitivity.csv")
    }
    focus = [x for x in rows if x["column"] in FOCUS]
    assert len(prior) == len(focus) == 12
    assert all(math.isclose(x["sample_max"], prior[x["column"], x["end"], x["bars"]], rel_tol=1e-9) for x in focus)
    # The sampled axial force is float32 while the all-state file is printed to decimal.
    assert all(row["sample_max"] <= row["upper_bound"] + 1e-7 for row in rows)
    return rows, flags


def _elastic(case, linear, model, objects, cages):
    folders = rd.design_folders(case, linear["model_sha256"])
    assert len(folders) == linear["cases"] == 49
    # Actions reads existing end forces. gather(frame_alone=...) would solve a new independent frame.
    actions = rd.Actions(folders)
    place = rd.member_places(model, actions)
    summary = {x["column"]: x for x in linear["columns_present_bars"]}
    assert summary.keys() == objects.keys()
    loc = [place[x[0]] for x in objects.values()]
    history = []
    labels = []
    for k, name in enumerate(actions.names):
        signs = (
            [(1,) * 3]
            if name == "ULS_GRAVITY"
            else ([(-1,) * 3, (1,) * 3] if actions.signed[k] else list(itertools.product((-1, 1), repeat=3)))
        )
        gravity, quake = [x[k, loc][:, :, [0, 4, 5]] for x in (actions.frame_g, actions.frame_e)]
        for sign in signs:
            labels.append((name, "".join("+" if x > 0 else "-" for x in sign)))
            history.append((gravity + quake * sign) * [-1, 1, 1])
    assert len(labels) == 121
    vectors = np.array(history)
    rows = []
    for j, (name, (idx, sid, height)) in enumerate(objects.items()):
        rec = summary[name]
        assert actions.frames[loc[j]]["object"] == name
        for key in [sid, "Mid", LARGE] if name in FOCUS else [sid]:
            cage = cages[key]
            ratios = _use(cage, vectors[:, j], height)
            if key == sid and rec["case"].startswith("FRAME25_"):
                # Published independent 25% frame controls are outside the 49 archived cases.
                assert name not in FOCUS and float(ratios.max()) <= rec["use"] + 1.0e-8
            elif key == sid:
                assert math.isclose(float(ratios.max()), rec["use"], abs_tol=1e-8), (
                    case.name,
                    name,
                    ratios.max(),
                    rec["use"],
                    rec["case"],
                )
            for side, end in enumerate("IJ"):
                for method in ("ULS_GRAVITY", "ESM_ULS", "ESM_SLS", "MRSM_ULS", "MRSM_SLS"):
                    subset = [k for k, (label, _) in enumerate(labels) if label.startswith(method)]
                    p = max(subset, key=lambda k: ratios[k, side])
                    n, y, z = vectors[p, j, side]
                    rows.append(
                        {
                            "layout": case.name,
                            "column": name,
                            "end": end,
                            "storey": rec["storey"],
                            "cage": key,
                            "bars": cage.bars,
                            "group": method,
                            "combinations": len(subset),
                            "case": labels[p][0],
                            "signs": labels[p][1],
                            "compression_kN": n,
                            "My_kNm": y,
                            "Mz_kNm": z,
                            "ratio": ratios[p, side],
                        }
                    )
    return rows


def _save(folder, name, rows):
    with (folder / name).open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _main(out, dest):
    import psutil

    if psutil.virtual_memory().available < 4.25 * 2**30 or shutil.disk_usage(out).free < 18 * 2**30:
        raise RuntimeError("Insufficient memory or disk headroom.")
    if dest.exists() or dest.is_relative_to(out / "OutriggerBeams"):
        raise ValueError("Choose a fresh output outside the live study.")
    cm = out / "OutriggerBeams/T1/Nonlinear_M0_M6"
    elastic = []
    receipts = []
    for layout in ("M2", "M4", "M6"):
        case, linear, model, objects, points, verified = _case(cm, layout)
        if layout == "M2":
            reference = (objects, points)
            cages = {key: section_check.section(1300, pts) for key, pts in points.items()}
            ends, flags = _states(cm, verified, objects, cages)
        else:
            assert (objects, points) == reference
        sources = _elastic(case, linear, model, objects, cages)
        print(layout, len(sources), max(x["ratio"] for x in sources))
        elastic.extend(x for x in sources if x["column"] in FOCUS)
        receipts.append(
            {
                "layout": layout,
                "model_sha256": verified["model_sha256"],
                "verified_sha256": PINS[layout][0],
                "linear_sha256": PINS[layout][1],
                "installed_columns": len(objects),
                "elastic_folders": 49,
                "frame25_governs_elsewhere": sum(
                    row["case"].startswith("FRAME25_") for row in linear["columns_present_bars"]
                ),
                "installed_elastic_peak": max(x["ratio"] for x in sources if x["cage"] == objects[x["column"]][1]),
                "interval": "Loma Prieta XY" if layout == "M2" else "No matched result in this comparison",
            }
        )
    common = []
    for layout in RUNS:
        if layout == "M2":
            selected = [x for x in ends if x["column"] in FOCUS]
        else:
            _, _, _, objects, points, verified = _case(cm, layout)
            assert (objects, points) == reference
            selected, _ = _states(cm, verified, objects, cages)
        common.extend({"layout": layout, **x} for x in selected)
    assert len(common) == 48
    schedule = [
        {
            "cage": key,
            "bars": len(pts),
            "area_mm2": cages[key].area,
            "steel_percent": 100 * cages[key].area / 1300**2,
            "y_mm": y,
            "z_mm": z,
            "diameter_mm": round(math.sqrt(4 * area / math.pi)),
            "bar_area_mm2": area,
        }
        for key in [SMALL, "Mid", LARGE]
        for pts in [points[key]]
        for y, z, area in pts
    ]
    dest.mkdir(parents=True)
    for name, rows in (
        ("ColumnEnds", ends),
        ("ColumnFlags", flags),
        ("ColumnElastic", elastic),
        ("ColumnBars", schedule),
        ("ColumnEvidence", receipts),
        ("CommonEnds", common),
    ):
        _save(dest, name + ".csv", rows)


if __name__ == "__main__":
    _main(*(Path(arg).resolve() for arg in sys.argv[1:]))
