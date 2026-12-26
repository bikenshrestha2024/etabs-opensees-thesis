"""Read saved P28 M1 concurrent shear and torsion, steel share and whole wall.
[REF docs/source/components/nbc105/p28_window_check.py.md]
"""

import json
from math import isclose
from pathlib import Path

import numpy as np

from components.nbc105 import p28_history as h
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_leg import HISTORY
from components.nbc105.p28_linear import (
    FRAME_SOLVER_TAG_BASE,
    rd,
    require,
    rows,
    save,
    schedule,
)
from components.nonlinear_time_history import member_histories as mh


def utilization(row, v, t):
    """Vector form of p28_joint_bars._hoops, V in kN and T in kNm. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    b, d = row["width_mm"], row["depth_mm"]
    edge = rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE
    face = min((rc.Face(*row[k]) for k in ("top", "bottom")), key=lambda f: f.area)
    eff = rc.effective_depth(d, face, edge)
    c = rc.table_19(100 * face.area / (b * eff), row["fck_MPa"])
    stress = (v + 1.6 * t * 1000 / b) * 1000 / (b * eff)
    inset = 2 * edge + face.diameter
    fy = rc.STEEL_FACTOR * min(rd.FY, rc.STIRRUP_FY_LIMIT)
    outer = np.where(stress > c, t * 1e6 / ((b - inset) * (d - inset) * fy), 0.0)
    combined = np.where(stress > c, outer + v * 1000 / (2.5 * (d - inset) * fy), 0.0)
    ties = row["hoops"]
    leg = rc.bar_area(ties["hoop_mm"]) / ties["spacing_mm"]
    required = np.maximum(combined, np.maximum(stress - c, 0.4) * b / fy)
    return np.maximum(
        stress / rc.table_20(row["fck_MPa"]),
        np.maximum(required / (leg * ties["legs"]), outer / (2 * leg)),
    )


def steel(length, thickness, whole, plate):
    """Conditional AISC 341-22 H6-1 resistance of the actual steel area alone. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    require(
        thickness == 28 and length > 0 and min(whole, plate) >= 0, "check P28 inputs"
    )
    phi = (
        h.plates.STRENGTH_FACTOR
        * h.plates.SHEAR_YIELD
        * h.plates.FY
        * thickness
        * length
        / 1000
    )
    factor = h.aci.DEMAND_FACTOR
    return {
        "conditional_phi_kN": phi,
        "demand_kN": whole,
        "whole_use": factor * whole / phi,
        "plate_envelope_kN": plate,
        "plate_use": factor * plate / phi,
        "required_mm_fixed": thickness * factor * whole / phi,
    }


def mapping(design, path):
    """Match beam elements to their proposed zones. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    result = {}
    for b, r in zip(design["beams"], rows(path), strict=True):
        require(
            (b["beam"], b["zone"]) == (r["beam"], r["zone"]), "reserve zone changed"
        )
        item = dict(
            b,
            top=json.loads(r["top"]),
            bottom=json.loads(r["bottom"]),
            hoops={
                "hoop_mm": float(r["db_mm"]),
                "spacing_mm": float(r["pitch_mm"]),
                "legs": float(r["legs"]),
            },
        )
        cap = max(float(r["V_analysis_kN"]), float(r["V_capacity_kN"]))
        require(
            isclose(
                utilization(item, cap, float(r["T_kNm"])),
                float(r["hoop_use"]),
                abs_tol=1e-8,
            ),
            "different hoop calculation",
        )
        for i in b["segments"]:
            key = i + FRAME_SOLVER_TAG_BASE
            require(key not in result, "duplicate beam tag")
            result[key] = item
    require(len(result) == 3300, "missing beam tags")
    return result


def beams(data, mem, steel_by_tag):
    """Beam shear and torsion at the same time in a saved run. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    members, channels, values = mem.group("BEAM")
    tags = next(g["tags"] for g in mem.index["groups"] if g["category"] == "BEAM")
    native, env = h.report_tables.recorders.read_peaks(
        data, "Beam_Peak_Local_Force.out"
    )
    require(
        tags == native["tags"]
        and set(tags) == set(steel_by_tag)
        and len(tags) == len(steel_by_tag)
        and native["channels"][1:4] == ["Vy_I", "Vz_I", "T_I"],
        "beam index",
    )
    y, z, t = (
        np.abs(values[:, :, channels.index(k)].astype(float)) for k in ("VY", "VZ", "T")
    )
    v = np.hypot(y, z)
    for i, tag in enumerate(tags):
        r = steel_by_tag[tag]
        require(r["beam"] == members[i] == native["source"][i], "wrong beam")
        ratio = utilization(r, v[:, i], t[:, i])
        j = int(ratio.argmax())
        upper_v = np.hypot(*env[2, i, 1:3])
        upper_t = env[2, i, 3]
        bound = utilization(r, upper_v, upper_t)
        require(
            np.isfinite(bound) and ratio[j] <= bound + 1e-5,
            "history exceeds force envelope",
        )
        yield {
            "beam": members[i],
            "tag": tag,
            "zone": r["zone"],
            "time_s": mem.time[j],
            "V_kN": v[j, i],
            "T_kNm": t[j, i],
            "use": ratio[j],
            "upper_V_kN": upper_v,
            "upper_T_kNm": upper_t,
            "upper_use": float(bound),
        }


def walls(data, mem, design):
    """Whole pier forces of a saved run. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    members, channels, values = mem.group("PIER")
    cuts = h._json(data / "Wall_Pier_Section_Forces.json")["cuts"]
    dims = {r["pier"]: r for r in design["walls"]}
    saved = {r["member"]: r for r in rows(data / h.aci.FILE) if r["scope"] == "PIER"}
    require(
        len(dims) == len(saved) == 225
        and len(members) == len(set(members)) == len(cuts) == 375,
        "pier inventory",
    )
    peak = {}
    for cut in cuts:
        key = cut["pier"]
        piece = dims[key]
        length = piece["length_mm"]
        i = members.index(f"{key}@{cut['z_m']:g}")
        v = values[:, i, channels.index("V_kN")]
        plate = values[:, i, channels.index("V_PLATE_kN")]
        total = max(map(abs, cut["shear_kN"]))
        p = max(map(abs, cut["plate_shear_kN"]))
        j = int(np.abs(v).argmax())
        require(
            abs(v[j]) <= total + 0.01 and max(abs(plate)) <= p + 0.01,
            "pier sample exceeds envelope",
        )
        result = steel(length, piece["plate_mm"], total, p)
        peak[key] = max(peak.get(key, 0), result["whole_use"])
        yield {
            "pier": key,
            "cut_m": cut["z_m"],
            "length_mm": length,
            "plate_mm": piece["plate_mm"],
            **result,
            "sample_s": mem.time[j],
            "sample_total_kN": v[j],
            "sample_plate_kN": plate[j],
            "sample_nonplate_kN": float(v[j]) - float(plate[j]),
        }
    require(
        peak.keys() == saved.keys()
        and all(
            saved[k]["decides"] == "plate"
            and isclose(v, float(saved[k]["use"]), abs_tol=1e-7)
            for k, v in peak.items()
        ),
        "different saved pier screen",
    )


def ties(beam, lookup):
    """Choose one non-weaker trial per zone across all upper bounds with the same bars. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    groups = {}
    for r in beam:
        groups.setdefault((r["beam"], r["zone"]), []).append(r)
    for (name, zone), samples in groups.items():
        initial = max(s["upper_use"] for s in samples)
        if initial <= 1:
            continue
        row = lookup[samples[0]["tag"]]
        v = np.array([s["upper_V_kN"] for s in samples])
        t = np.array([s["upper_T_kNm"] for s in samples])
        before = row["hoops"]
        options = []
        for legs in (4, 6):
            for db in (10, 12, 16):
                for pitch in (75, 100, 125, 150, 200, 250, 300):
                    if (
                        legs < before["legs"]
                        or db < before["hoop_mm"]
                        or pitch > before["spacing_mm"]
                    ):
                        continue
                    test = dict(
                        row, hoops={"legs": legs, "hoop_mm": db, "spacing_mm": pitch}
                    )
                    peak = float(np.max(utilization(test, v, t)))
                    options.append(
                        (max(peak, 1), legs * db**2 / pitch, legs, db, pitch, peak)
                    )
        _, _, legs, db, pitch, peak = min(options)
        face = min((rc.Face(*row[k]) for k in ("top", "bottom")), key=lambda f: f.area)
        depth = rc.effective_depth(
            row["depth_mm"], face, rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE
        )
        width = row["width_mm"]
        min_d = float(
            np.max(
                (v + 1600 * t / width) * 1000 / (width * rc.table_20(row["fck_MPa"]))
            )
        )
        yield {
            "beam": name,
            "zone": zone,
            "upper_before": initial,
            "upper_after": peak,
            "legs": legs,
            "db_mm": db,
            "pitch_mm": pitch,
            "effective_depth_mm": depth,
            "required_d_bound_mm": min_d,
            "status": "STRESS LIMIT"
            if min_d > depth
            else "TIE LIMIT"
            if peak > 1
            else "TRIAL ONLY",
        }


def build(root, out):
    """Recalculate saved windows only. Write comparison tables beside Beam/. [REF docs/source/components/nbc105/p28_window_check.py.md]"""
    root = Path(root).resolve()
    out = Path(out)
    path = out.parent / "Beam/Reserve_Beams.csv"
    case, design, _ = schedule(root, "M1")
    lookup = mapping(design, path)
    tables = {k: [] for k in ("Beam", "Plate", "History", "Summary")}
    for study, source in (("R90", root), ("Apex", root.with_name(root.name + "_Apex"))):
        for complete in sorted((source / "M1" / HISTORY).glob("*/Completed.json")):
            folder = complete.parent
            inputs = h._json(folder / "Inputs.json")
            p = inputs["plan"]
            require(
                inputs["model_sha256"] == case.model_sha256
                and inputs["config_sha256"] == case.config_sha256
                and p["level"] == "NONLINEAR_RC"
                and not (folder / "Failed.json").exists(),
                "wrong M1 window",
            )
            info = {
                "study": study,
                "event": p["event"],
                "run": folder.name,
                "orientation": p["orientation"],
                "state": p["limit_state"],
            }
            h.review(folder, case, info)
            data = folder / "NONLINEAR_RC" / p["orientation"]
            mem = mh.SavedHistories(data)
            require(
                len(mem.time) > 0
                and np.all(np.diff(mem.time) > 0)
                and np.isfinite(mem.data).all()
                and mem.time[-1] <= info["achieved_s"] + 1e-5
                and mem.data.nbytes == (data / mh.DATA).stat().st_size,
                "bad samples",
            )
            beam = list(beams(data, mem, lookup))
            wall = list(walls(data, mem, h._json(folder / "Reinforcement_Design.json")))
            for table, items in (("Beam", beam), ("Plate", wall)):
                tables[table].extend({"run": folder.name, **v} for v in items)
            tables["History"].append(
                dict(
                    info,
                    reserve_sha256=h.sha256_file(path),
                    sample_sha256=h.sha256_file(data / mh.DATA),
                )
            )
            worst = max(wall, key=lambda r: r["whole_use"])
            tables["Summary"].append(
                {
                    "study": study,
                    "event": p["event"],
                    "run": folder.name,
                    "status": info["status"],
                    "achieved_s": info["achieved_s"],
                    "samples": len(mem.time),
                    "beam_peak": max(r["use"] for r in beam),
                    "beam_331": max(r["use"] for r in beam if r["beam"] == "331"),
                    "upper_peak": max(r["upper_use"] for r in beam),
                    "beam_over": sum(r["use"] > 1 for r in beam),
                    "upper_over": sum(r["upper_use"] > 1 for r in beam),
                    **{
                        k: worst[k]
                        for k in (
                            "pier",
                            "whole_use",
                            "plate_use",
                            "conditional_phi_kN",
                            "demand_kN",
                        )
                    },
                    "plate_peak_use": max(r["plate_use"] for r in wall),
                    "release": "OPEN - saved response only",
                }
            )
    changes = list(ties(tables["Beam"], lookup))
    if changes:
        tables["Hoops"] = changes
    out.mkdir(parents=True, exist_ok=True)
    for key, table in tables.items():
        save(out / (key + ".csv"), table)
    return tables
