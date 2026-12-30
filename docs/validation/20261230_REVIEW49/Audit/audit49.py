"""Reconcile M5 Kocaeli YX references with Review 48 and optionally the original signed records.

Run from the repository root, with Python 3.12. Positional argument is the directory of
audit tables. --raw reads the original study tree. --write requires --raw and an empty
destination. This program never invokes a solver or modifies the source histories.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled.")
for k in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[k] = "1"

JOB = "L5R40_M5_Kocaeli_YX_ULS_1"
EVIDENCE = Path("docs/validation/20261230_REVIEW48")
REPORT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_48")
MODEL = "a6a4ca9b488e0e9761b261fac168522a95740c7d12e3a5a536f2c8163ea133c0"
NOTES = {
    "beam_yield": (
        "Native bar strain reached 11.76 times yield. Time of peak is unavailable.",
        "Check cyclic demand and the steel probes. Twenty elements miss a main face.",
    ),
    "column_axial": (
        "Gravity plus compression exceeds the 0.40 fck Ag comparison.",
        "Check coincident axial force and biaxial moments. A core strain screen alone cannot settle this.",
    ),
    "coupling_design_ref": (
        "Shear exceeds the diagonal design reference in 88 beams.",
        "Review diagonal strength and hinge force together for the same 88 beams.",
    ),
    "coupling_shear": (
        "Peak shear exceeds the nominal hinge yield force by about 0.175 kN.",
        "Retain the unrounded flag. The separate rotation screen is 0.34948.",
    ),
    "brace_design_tension": (
        "Tension exceeds the reduced design resistance. Nominal tension stays below yield.",
        "Check opposing leg forces at the same instant and receiver actions.",
    ),
    "brace_compression": (
        "Compression exceeds the nominal buckling comparison in ten braces.",
        "Use recorded shortening and the two leg forces at the same time.",
    ),
    "brace_design_compression": (
        "The reduced compression comparison flags sixteen braces, including the ten nominal flags.",
        "Check both brace levels and the simultaneous force at the apex.",
    ),
    "plate_nmv": (
        "Combined plate axial force, bending and shear exceed the project interaction reference.",
        "Review plastic strains and section recovery at these six cuts. Pure shear alone is insufficient.",
    ),
    "rc_stress": (
        "The RC share alone exceeds the stress comparison at 33 cuts on 32 piers.",
        "Review shear transfer and concrete response separately from the whole-pier screen.",
    ),
}
COVER_FIELDS = [
    "key",
    "member",
    "check",
    "role",
    "entries",
    "above_one",
    "distinct_above",
    "peak",
    "storey",
    "object",
    "status",
]
REF_FIELDS = [
    "key",
    "member",
    "check",
    "entries",
    "above_one",
    "distinct_above",
    "peak",
    "storey",
    "object",
    "record_s",
    "demand",
    "capacity",
    "unit",
    "meaning",
    "follow_up",
]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rows(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, strict=True))


def doc(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def near(a, b, rel=1e-9):
    assert math.isclose(float(a), float(b), rel_tol=rel, abs_tol=1e-8), (a, b)


def evidence():
    catalog = EVIDENCE / "Evidence.csv"
    assert digest(catalog) == "ad62011d106204cbe3e0255bbd4ae5e239955a494d107759a2f4566beea70234"
    for row in rows(catalog):
        assert digest(Path(row["path"])) == row["sha256"], row["path"]
    inputs = doc(EVIDENCE / "Trial/Inputs.json")
    assert not inputs["devices"] and inputs["model_sha256"] == MODEL
    assert [inputs["plan"][x] for x in ("event", "orientation", "start_s", "duration_s")] == [
        "Kocaeli",
        "YX",
        2.125,
        5.5,
    ]
    buckets = defaultdict(list)
    for a in rows(EVIDENCE / "Members" / JOB / "Details.csv.gz"):
        assert a["model_sha256"] == MODEL and a["source"] == JOB and a["direction"] == "YX"
        near(float(a["demand"]) / float(a["capacity"]), a["ratio"])
        buckets[a["key"]].append(a)
    assert sum(map(len, buckets.values())) == 39409
    inventory = {r["key"]: r for r in rows(REPORT / "L5Inventory.csv")}
    assert len(inventory) == 28 and inventory.keys() == buckets.keys()
    for key, batch in buckets.items():
        assert int(inventory[key]["entries"]) == len(batch)
        assert len({(a["storey"], a["object"]) for a in batch}) == len(batch)
        near(max(float(a["ratio"]) for a in batch), inventory[key]["peak"])
    cuts = rows(REPORT / "L5Cuts.csv")
    assert len(cuts) == len({a["cut"] for a in cuts}) == 375
    for a in cuts:
        L, t = float(a["length_mm"]), float(a["plate_mm"])
        assert t == (55 if int(a["storey"]) <= 5 else 36)
        cap = 0.9 * 0.6 * 345 * L * t / 1000
        near(cap, a["capacity_kN"])
        near(1.3 * abs(float(a["total_V_kN"])) / cap, a["pier_screen"])
        near(float(a["plate_peak_abs_kN"]) / cap, a["plate_screen"])
        near(float(a["rc_peak_abs_kN"]) * 1000 / (0.8 * L * (600 - t)), a["rc_peak_stress_MPa"])
        near(float(a["rc_peak_stress_MPa"]) / float(a["rc_reference_MPa"]), a["RC_stress_reference"])
        for key, member, title, field, clock in (
            ("pier_screen", "Shear wall", "Whole pier shear", "pier_screen", "total_record_s"),
            ("plate_screen", "Steel plate", "In-plane shear", "plate_screen", "plate_record_s"),
            ("plate_nmv", "Steel plate", "Concurrent N, M and V", "NMV_reference", "NMV_record_s"),
            ("rc_stress", "Shear wall", "Net RC shear stress", "RC_stress_reference", "rc_record_s"),
        ):
            x = {
                "key": key,
                "member": member,
                "check": title,
                "role": "Comparison" if key in NOTES else "Screen",
                "ratio": a[field],
                "storey": a["storey"],
                "object": a["cut"],
                "time_s": a[clock],
                "demand": a[field],
                "capacity": "1",
                "unit": "ratio",
            }
            if key == "rc_stress":
                x.update(demand=a["rc_peak_stress_MPa"], capacity=a["rc_reference_MPa"], unit="MPa")
            buckets[key].append(x)
    for a in rows(REPORT / "L5Floors.csv"):
        near(1.3 * abs(float(a["V_kN"])) / float(a["capacity_kN"]), a["storey_screen"])
        buckets["storey_screen"].append(
            {
                "key": "storey_screen",
                "member": "Shear wall",
                "check": "Storey shear",
                "role": "Screen",
                "ratio": a["storey_screen"],
                "storey": a["storey"],
                "object": a["axis"],
            }
        )
    assert len(buckets["storey_screen"]) == 50
    return buckets, cuts


def summarize(groups, times):
    coverage, refs, flags = [], [], []
    union = defaultdict(set)
    for key, batch in groups.items():
        best = max(batch, key=lambda x: float(x["ratio"]))
        over = [x for x in batch if float(x["ratio"]) > 1]
        physical = {(x["storey"], x["object"].split(" / ")[0].split("@")[0]) for x in over}
        item = {k: best[k] for k in ("key", "member", "check", "role", "storey", "object")}
        item.update(
            entries=len(batch),
            above_one=len(over),
            distinct_above=len(physical),
            peak=best["ratio"],
            status="REVIEW" if over else "WITHIN",
        )
        coverage.append(item)
        if not over:
            continue
        assert key in NOTES and item["role"] == "Comparison"
        union[item["member"]].update(physical)
        item = item.copy()
        item.update(
            record_s=times.get((key, best["object"]), best.get("time_s", "")),
            demand=best["demand"],
            capacity=best["capacity"],
            unit=best["unit"],
            meaning=NOTES[key][0],
            follow_up=NOTES[key][1],
        )
        refs.append(item)
        for x in over:
            flags.append(
                {
                    "key": key,
                    "member": x["member"],
                    "storey": x["storey"],
                    "object": x["object"],
                    "ratio": x["ratio"],
                    "record_s": times.get((key, x["object"]), x.get("time_s", "")),
                }
            )
    assert {a["key"] for a in refs} == NOTES.keys() and len(refs) == 9
    assert {k: len(v) for k, v in union.items()} == {
        "Beam": 481,
        "Column": 98,
        "Brace": 24,
        "Coupling beam": 88,
        "Shear wall": 32,
        "Steel plate": 6,
    }
    assert Counter(x["role"] for x in coverage) == {"Screen": 18, "Comparison": 15}
    coverage.append(
        {
            "key": "damper_absent",
            "member": "FVD",
            "check": "Absent in M5",
            "role": "Coverage",
            "entries": 0,
            "status": "N/A",
        }
    )
    return {
        "Coverage": [{k: a.get(k, "") for k in COVER_FIELDS} for a in coverage],
        "References": [{k: a[k] for k in REF_FIELDS} for a in refs],
        "Flagged": flags,
    }


def histories(folder, groups, clock):
    def series(name):
        path = folder / (name + ".csv")
        with path.open(encoding="utf-8-sig", newline="") as f:
            header = next(csv.reader(f))
        data = np.loadtxt(path, delimiter=",", skiprows=1)
        assert data.shape == (2359, len(header)) and len(set(header)) == len(header)
        assert np.isfinite(data).all() and np.allclose(data[:, 0], clock, atol=1e-7, rtol=0)
        return dict(zip(header, data.T, strict=True))

    cols = series("Column_Axial_History")
    couplings = series("Coupling_Beam_History")
    braces = series("Brace_History")
    legs = {str(b["source"]): b for b in doc(folder / "Buckling_Braces.json")["braces"]}
    headers = {r["object"]: r for r in rows(folder.parents[5] / "Adapter/L5R40/HeaderMap.csv")}
    records = []
    for key in (
        "column_axial",
        "coupling_design_ref",
        "coupling_shear",
        "brace_design_tension",
        "brace_design_compression",
        "brace_compression",
    ):
        for x in groups[key]:
            obj = x["object"]
            if key == "column_axial":
                values = cols[f"C{obj}_S{x['storey']}_N_kN"]
                cap = 0.4 * 45 * 1300**2 / 1000
            elif key.startswith("coupling"):
                values = np.abs(couplings[f"L{obj}_V_kN"])
                cap = float(
                    headers[obj]["design_strength_kN" if key == "coupling_design_ref" else "hinge_nominal_kN"]
                )
            else:
                values = braces[f"B{obj}_N_kN"]
                if key.endswith("compression"):
                    values = -values
                cap = legs[obj][
                    key.removeprefix("brace_") + "_kN" if "design" in key else "nominal_compression_kN"
                ]
            j = int(values.argmax())
            demand = max(0.0, values[j])
            near(cap, x["capacity"], 2e-5)
            near(demand, x["demand"], 8e-6)
            assert (demand / float(x["capacity"]) > 1) == (float(x["ratio"]) > 1)
            if x["time_s"]:
                near(x["time_s"], clock[j] + 2.125)
            records.append(
                {
                    "key": key,
                    "object": obj,
                    "demand_kN": format(demand, ".12g"),
                    "record_s": round(float(clock[j]) + 2.125, 7) if demand else "",
                }
            )
    return records


def cuts_raw(root, cuts):
    """Verify component balance and recalculate the four reference maxima across all states."""
    path = root / "SignedCuts/Actions.f64"
    receipt = doc(EVIDENCE / "Trial/Receipt.json")
    assert digest(path) == receipt["data_sha256"] and receipt["states"] == 2359
    assert path.stat().st_size == 2359 * 9001 * 8
    block = np.memmap(path, mode="r", dtype="<f8", shape=(2359, 9001))
    times = block[:, 0]
    assert times[0] == 0 and np.all(np.diff(times) > 0) and np.diff(times).max() <= 0.0025000001
    near(times[-1], 5.5)
    points = block[:, 1:].reshape(2359, 375, 4, 6)
    keyed = {a["cut"]: a for a in cuts}
    for j, (pier, z) in enumerate(receipt["cuts"]):
        a = keyed[f"{pier}@{z:g}"]
        part = points[:, j]
        assert np.isfinite(part).all()
        assert np.allclose(part[:, 0], part[:, 1:].sum(axis=1), atol=1e-8, rtol=0)
        V, N, M = part[:, 1, :3].T
        L, t = float(a["length_mm"]), float(a["plate_mm"])
        A = L * t
        stress2 = (0.9 * 345) ** 2 - 3 * (V * 1000 / A) ** 2
        assert stress2.min() > 0
        stress = np.sqrt(stress2)
        plate = np.abs(V) / float(a["capacity_kN"])
        nmv = np.maximum(plate, (N * 1000 / (A * stress)) ** 2 + np.abs(M) * 4e6 / (stress * A * L))
        rc = np.abs(part[:, 2, 0]) * 1000 / (0.8 * L * (600 - t) * float(a["rc_reference_MPa"]))
        pier_ratio = 1.3 * np.abs(part[:, 0, 0]) / float(a["capacity_kN"])
        for v, field, time in (
            (nmv, "NMV_reference", "NMV_record_s"),
            (rc, "RC_stress_reference", "rc_record_s"),
            (plate, "plate_screen", "plate_record_s"),
            (pier_ratio, "pier_screen", "total_record_s"),
        ):
            near(v.max(), a[field])
            near(times[v.argmax()] + 2.125, a[time])
    return times


def actuals(D, meta, native_index, index, all_data):
    """Replay linear strains at actual bars and compare with the envelope proxy and nearest corner bar.

    Full concrete patches are symmetric about the origin. The bars also contribute
    to the centroid of this Fiber section. Retain the sampled interval and do not
    assign its times to all-state extrema. Coordinates are in metres.
    """
    fy, E = meta["steel_fy_MPa"], meta["steel_E_MPa"]
    y0 = fy / E
    base = native_index["frame_tag_base"]
    layouts = {s["section_tag"]: s for s in meta["layouts"] if "section_tag" in s}
    fmap = {i + base: a for a in D["frame_map"] for i in a["indices"]}
    (group,) = [x for x in index["groups"] if x["category"] == "BEAM"]
    channels = group["channels"]
    tags = group["tags"]
    H = all_data[:, 1 + group["first"] : 1 + group["first"] + len(tags) * len(channels)].reshape(
        len(all_data), len(tags), len(channels)
    )
    groups = defaultdict(list)
    for i, tag in enumerate(tags):
        groups[fmap[tag]["matched_id"]].append(i)
    result = {}
    for section_id, inds in groups.items():
        sec = D["sections"][section_id]
        bars = np.array(json.loads(sec["fibres_y_z_mm_area_mm2"]))
        pair = bars[:, :2] / 1e3
        cg = (pair * bars[:, 2:]).sum(axis=0) / (
            float(sec["width_mm"]) * float(sec["depth_mm"]) + bars[:, 2].sum()
        )
        nearest = np.array(
            [np.argmin(np.sum((pair - z) ** 2, axis=1)) for z in ((10, 10), (10, -10), (-10, 10), (-10, -10))]
        )
        mx = pair.max(axis=0)
        low, high = pair[:, 1].min(), pair[:, 1].max()
        miss = pair[nearest, 1].min() != low or pair[nearest, 1].max() != high
        for i in inds:
            lay = layouts[meta["frame_section"][str(tags[i] - base)]]
            assert np.allclose(lay["fibre_points_m"]["STEEL"], mx)
        outs = []
        for end in "IJ":
            eps, kz, ky = [H[:, inds, channels.index(k + "_" + end)].astype("f8") for k in ["EPS", "KZ", "KY"]]
            raw = np.abs(eps) + mx[0] * np.abs(kz) + mx[1] * np.abs(ky)
            best = np.zeros_like(raw)
            sel = np.zeros_like(raw)
            for k, (y, z) in enumerate(pair - cg):
                vals = np.abs(eps - y * kz + z * ky)
                np.maximum(best, vals, out=best)
                if k in nearest:
                    np.maximum(sel, vals, out=sel)
            outs.append((raw, best, sel))
        for a, i in enumerate(inds):
            tag = str(tags[i])
            m, n, p = (np.maximum(outs[0][k][:, a], outs[1][k][:, a]) for k in range(3))
            result[tag] = (
                m.max() / y0,
                n.max() / y0,
                round(2.125 + float(all_data[n.argmax(), 0]), 6),
                p.max() / y0,
                miss,
            )
    return result


def beam_data(data, groups):
    root = data.parents[1]
    D = doc(root / "Reinforcement_Design.json")
    model = doc(data / "Designed_Reinforcement_In_Model.json")
    idx = doc(data / "Full_Recorder_Index.json")
    index = doc(data / "Member_History_Index.json")
    all_data = np.memmap(data / "Member_History.f32", mode="r", dtype="<f4").reshape(-1, index["columns"])
    assert len(all_data) == 276 and np.all(np.diff(all_data[:, 0]) > 0)
    mem = {z["element"]: z for z in rows(data / "Member_States.csv") if z["category"] == "BEAM"}
    mat = {z["element"]: z for z in rows(data / "Material_States.csv") if z["category"] == "BEAM"}
    bars = [a for a in idx["native"] if a["file"].startswith("Beam_Peak_Bar")]
    assert len(bars) == 8 and all(a["tags"] == bars[0]["tags"] for a in bars)
    assert all(abs(z) == 10 for a in bars for z in a["request"][3:5])
    strain = np.stack([np.loadtxt(data / a["file"]).reshape(3, 3300, 2)[:2, :, 1] for a in bars])
    assert np.isfinite(strain).all() and model["steel_fy_MPa"] == 550
    eps = model["steel_fy_MPa"] / model["steel_E_MPa"]
    native = {
        str(t): float(v) / eps for t, v in zip(bars[0]["tags"], np.abs(strain).max(axis=(0, 1)), strict=True)
    }
    sample = actuals(D, model, idx, index, all_data)
    assert len(mem) == 3300 and native.keys() == mem.keys() == sample.keys() == mat.keys()
    for a in groups["beam_yield"]:
        uid, tag = a["object"].split(" / ")
        assert uid == mem[tag]["member"] == mat[tag]["member"]
        near(native[tag], a["ratio"], 6e-6)
    allrows = []
    for t, v in native.items():
        box, actual, when, nearest, miss = sample[t]
        proxy = max(abs(float(mat[t][k])) for k in ("steel_tension_strain", "steel_compression_strain")) / eps
        near(box, proxy, 8e-6)
        assert nearest <= v + 3e-6
        assert (proxy > 1) == bool(mat[t]["STEEL_YIELDED_s"])
        allrows.append(
            {
                "storey": mem[t]["storey"],
                "member": mem[t]["member"],
                "element": t,
                "native_ratio": round(v, 9),
                "material_ratio": round(proxy, 9),
                "bar_sample_ratio": round(float(actual), 9),
                "sample_record_s": when,
                "matched_probe_sample": round(float(nearest), 9),
                "probe_gap": int(miss),
            }
        )
    return allrows


def crosscheck(allrows):
    summary = []
    gaps = []
    reasons = {
        "100286": "The corner probe reads a side bar. The sampled envelope combines coordinates from different bars.",
        "100363": "The corner probe reads a side bar. The sampled envelope combines coordinates from different bars.",
        "102799": "The native strain crosses yield. The peak falls outside the sampled envelope.",
        "102740": "Both sources identify this beam as the highest bar strain reference.",
    }
    assert len(allrows) == len({x["element"] for x in allrows}) == 3300
    for field, n, m in (
        ("native_ratio", 938, 481),
        ("material_ratio", 939, 482),
        ("bar_sample_ratio", 937, 480),
    ):
        over = [x for x in allrows if float(x[field]) > 1]
        assert len(over) == n and len({x["member"] for x in over}) == m
        assert max(over, key=lambda x: float(x[field]))["element"] == "102740"
    for row in allrows:
        if int(row["probe_gap"]):
            gaps.append(row)
        if ((float(row["native_ratio"]) > 1) != (float(row["material_ratio"]) > 1)) or row[
            "element"
        ] == "102740":
            keys = [
                "storey",
                "member",
                "element",
                "native_ratio",
                "material_ratio",
                "bar_sample_ratio",
                "sample_record_s",
            ]
            summary.append({**{k: row[k] for k in keys}, "explanation": reasons[row["element"]]})
    assert len(gaps) == 20 and len({x["member"] for x in gaps}) == 16 and len(summary) == 4
    return {"BeamCrosscheck": summary, "ProbeGaps": gaps}


def serialized(records):
    f = io.StringIO()
    out = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(records)
    return f.getvalue().encode("utf-8")


def hull(points):
    """Convex hull in the section plane. Linear strain extrema occur on a vertex."""

    def boundary(sequence):
        stack = []
        for x, y in sequence:
            while len(stack) >= 2:
                a, b = stack[-2]
                c, d = stack[-1]
                if (c - a) * (y - b) - (d - b) * (x - a) > 0:
                    break
                stack.pop()
            stack.append((x, y))
        return stack[:-1]

    pts = sorted(points)
    return sorted(set(boundary(pts) + boundary(reversed(pts))))


def target_rows(data, gaps):
    D = doc(data.parents[1] / "Reinforcement_Design.json")
    meta = doc(data / "Designed_Reinforcement_In_Model.json")
    idx = doc(data / "Full_Recorder_Index.json")
    bars = [x for x in idx["native"] if x["file"].startswith("Beam_Peak_Bar_")]
    (material,) = {x["request"][5] for x in bars}
    sections = sorted({int(x["request"][1]) for x in bars})
    assert sections == [1, 5]
    fmap = {i: x for x in D["frame_map"] for i in x["indices"]}
    result = []
    for row in gaps:
        index = int(row["element"]) - idx["frame_tag_base"]
        section_id = fmap[index]["matched_id"]
        assert str(fmap[index]["member"]) == str(row["member"])
        section = D["sections"][section_id]
        tag = meta["frame_section"][str(index)]
        fibres = json.loads(section["fibres_y_z_mm_area_mm2"])
        points = {(y, z): a for y, z, a in fibres}
        assert len(points) == len(fibres)
        zs = [z for y, z in points]
        for number in sections:
            for y, z in hull(points):
                face = "top" if z == max(zs) else "bottom" if z == min(zs) else "side"
                result.append(
                    {
                        "storey": row["storey"],
                        "member": row["member"],
                        "element": row["element"],
                        "section_id": section_id,
                        "section_tag": tag,
                        "bar_material": material,
                        "section_number": number,
                        "y_m": y / 1000,
                        "z_m": z / 1000,
                        "area_mm2": points[y, z],
                        "face": face,
                    }
                )
    return result


def raw(groups, cuts):
    global np
    import numpy as np

    folder = Path("../outputs/Study42/Trials/Runs") / JOB / JOB[6:]
    data = folder / "NONLINEAR_RC/YX"
    sources = {a["path"]: a["sha256"] for a in rows(EVIDENCE / "Members" / JOB / "Sources.csv")}
    files = [folder / "Reinforcement_Design.json", folder.parents[3] / "Adapter/L5R40/HeaderMap.csv"]
    files.extend(
        data / f
        for f in (
            "Designed_Reinforcement_In_Model.json",
            "Full_Recorder_Index.json",
            "Member_History_Index.json",
            "Member_History.f32",
            "Member_States.csv",
            "Material_States.csv",
            "Column_Axial_History.csv",
            "Brace_History.csv",
            "Coupling_Beam_History.csv",
            "Buckling_Braces.json",
        )
    )
    files.extend(sorted(data.glob("Beam_Peak_Bar_*.out")))
    for p in files:
        assert digest(p) == sources[p.as_posix().removeprefix("../")], p.name
    clock = cuts_raw(folder, cuts)
    hist = histories(data, groups, clock)
    beams = beam_data(data, groups)
    return {
        "BeamEvidence.csv.gz": beams,
        "HistoryEvidence.csv.gz": hist,
        "ProbeTargets.csv": target_rows(data, crosscheck(beams)["ProbeGaps"]),
    }


PINNED = {
    "BeamEvidence.csv.gz": "c425b2ad693e59f8ef552d42ca16d34a2fb54b08f14f91f94d493eb255555010",
    "HistoryEvidence.csv.gz": "463221c31d88f410ca4a5ac4f2fe1defa10ed4b4ae048efaa7b73de75ed55d6c",
    "ProbeTargets.csv": "98a182349c06f52f079cb1e6931d08cf1a4e812b8c97e4b655a4d222f8e410ad",
}


def verify(ledgers, groups):
    for k, digest_value in PINNED.items():
        assert hashlib.sha256(serialized(ledgers[k])).hexdigest() == digest_value, k
    times = {(r["key"], r["object"]): r["record_s"] for r in ledgers["HistoryEvidence.csv.gz"]}
    assert len(times) == 986
    batch = ledgers["BeamEvidence.csv.gz"]
    for rec in ledgers["HistoryEvidence.csv.gz"]:
        name = rec["key"]
        (a,) = (r for r in groups[name] if r["object"] == rec["object"])
        near(rec["demand_kN"], a["demand"], 8e-6)
        if rec["record_s"] != "":
            assert 2.125 <= float(rec["record_s"]) <= 7.625
    extras = crosscheck(batch)
    targets = ledgers["ProbeTargets.csv"]
    assert (
        len(targets) == len({(x["element"], x["section_number"], x["y_m"], x["z_m"]) for x in targets}) == 320
    )
    assert {x["element"] for x in targets} == {x["element"] for x in extras["ProbeGaps"]}
    return summarize(groups, times) | extras


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tables", type=Path, help="Folder holding the five Review 49 audit tables")
    parser.add_argument("--raw", action="store_true", help="Also verify the original signed output tree")
    parser.add_argument(
        "--write", action="store_true", help="Recreate tables and ledgers in a new empty folder with --raw"
    )
    args = parser.parse_args()
    if args.write and not args.raw:
        parser.error("--write requires --raw")
    dest = args.tables
    groups, cuts = evidence()
    if args.write:
        dest.mkdir(parents=True, exist_ok=True)
        if any(dest.iterdir()):
            parser.error("Use a fresh empty destination")
        ledgers = raw(groups, cuts)
    else:
        ledgers = {name: rows(Path(__file__).with_name(name)) for name in PINNED}
        if args.raw:
            assert verify(raw(groups, cuts), groups)
    output = verify(ledgers, groups)
    for name, table in output.items():
        if not args.write:
            assert serialized(rows(dest / (name + ".csv"))) == serialized(table), name
    if args.write:
        for name, table in list(ledgers.items()) + [(k + ".csv", v) for k, v in output.items()]:
            b = serialized(table)
            with (dest / name).open("xb") as f:
                f.write(gzip.compress(b, mtime=0) if name.endswith(".gz") else b)
    print("M5 Kocaeli YX verified", "including original records" if args.raw else "offline")
    print("18 screens within limits, 9 references above one, 20 probe gaps on 16 beams. No design release.")


if __name__ == "__main__":
    main()
