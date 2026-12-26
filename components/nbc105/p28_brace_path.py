"""P28 alternate brace paths at frozen demands, no analysis or model writes.
[REF docs/source/components/nbc105/p28_brace_path.py.md]
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from math import isclose, isfinite, pi, sqrt
from pathlib import Path

import numpy as np

from components.nbc105 import p28_joint_report as joint
from components.nbc105 import p28_leg as leg
from components.nbc105.p28_linear import NAMES, require, rows
from components.ui import r90_revit as rev

# Exterior size and nominal wall in mm. "Box" uses flat plates, "CHS" a round section.
SECTIONS = {
    "R90": (350, 16),
    "Box350": (350, 20),
    "Box300": (300, 25),
    "Box275": (275, 30),
    "CHS30": (323.9, 30),
    "CHS32": (323.9, 32),
    "CHS35": (323.9, 35),
    "CHS38": (323.9, 38),
    "CHS40": (323.9, 40),
}
TAPER, LAND, END = 200.0, 50.0, 85.0
NLEGS = dict(zip(NAMES, (0, 20, 0, 56, 36, 112, 72), strict=True))
FY = leg.FY
E = leg.E_STEEL


def area(d, t):
    """Area of a round tube from its outside diameter and wall. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    return pi * t * (d - t)


def section(trial):
    """mm and MPa to kN. Use nominal area for transfer, reduced wall for resistance. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    d, t = SECTIONS[trial]
    circular = trial.startswith("CHS")
    if circular:
        # AISC 360 B4.2 and AISC 341 A3.2, D1.1a. Ry is a sensitivity, not a product claim.
        tw = 0.93 * t
        gross, net = area(d, t), area(d, tw)
        inertia = pi * (d**4 - (d - 2 * tw) ** 4) / 64
        expected = 1.3 * FY
        flat = (d / tw) / (0.053 * E / expected)
        label = f"CHS {d} x {t}"
    elif trial == "R90":
        ref = leg.detail("R90")
        gross = net = ref["area_mm2"]
        inertia, expected, flat = (
            ref["inertia_mm4"],
            leg.EXPECTED,
            ref["width_unrestrained"],
        )
        label = "SHS 350 x 16 + four 90 x 14"
    else:
        gross = net = 4 * t * (d - t)
        inertia = (d**4 - (d - 2 * t) ** 4) / 12
        expected = leg.EXPECTED
        flat = (d - 2 * t) / t / (0.65 * sqrt(E / expected))
        label = f"Box {d} x {t}"
    radius = sqrt(inertia / net)
    slender = leg.L_MM / radius
    # Full pin length, IS 800 curve c sensitivity except the project's ribbed reference.
    y, c = leg.rd.brace_strengths(net, slender, FY, 0.34 if trial == "R90" else 0.49)
    target = gross * expected / 1000
    annex = 1.1 * 1.25 * FY * gross / 1000
    bare = 4 * 16 * (350 - 16) if trial == "R90" else net
    end = area(d, END * 0.93) if circular else bare
    resistance = 0.9 * end * FY / 1000
    # Separate bending action per AISC 341 F2.6c.3, without concurrent capacity credit.
    moment = 1.1 * expected * (d**3 - (d - 2 * t) ** 3) / 6e6 if circular else None
    return {
        "trial": trial,
        "section": label,
        "area_mm2": gross,
        "design_area_mm2": net,
        "area_ratio": gross / leg.AREA,
        "design_I_mm4": inertia,
        "r_mm": radius,
        "KL_r": slender,
        "expected_MPa": expected,
        "flat_use": flat,
        "IS_tension_kN": y,
        "IS_compression_kN": c,
        "AISC_tension_kN": 0.9 * net * FY / 1000,
        "AISC_compression_kN": 0.9 * net * leg.buckling(FY, slender) / 1000,
        "F2_kN": target,
        "annex_kN": annex,
        "plain_CJP_F2_use": target * 1000 / (0.9 * bare * FY),
        "end_mm": END if circular else None,
        "end_area_mm2": end,
        "end_CJP_F2_use": target / resistance,
        "end_CJP_annex_use": annex / resistance,
        "min_Fu_MPa_at_annex": annex * 1000 / (0.75 * end),
        "F2_bending_kNm": moment,
        "end_bending_use": moment
        / (0.9 * FY * (d**3 - (d - 2 * END * 0.93) ** 3) / 6e6)
        if circular
        else None,
        "release": "OPEN - fixed demand only",
    }


def motion(sec, length, shorter, longer):
    """AISC 342 Table C3.4 LS plastic movement screen in mm, no gusset credit. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    require(
        all(isfinite(x) for x in (length, shorter, longer))
        and length > 0
        and min(shorter, longer) >= 0,
        "invalid movement",
    )
    slender = length / sec["r_mm"]
    fy = sec["expected_MPa"]
    critical = length * leg.buckling(fy, slender) / E
    tensile = length * fy / E
    scale = slender * sqrt(FY / E)
    flag = sec["flat_use"]
    if sec["trial"].startswith("CHS"):
        nc, nt = 4.7 * flag**-1.7 * scale**0.45, 2.8 * flag**-1.7 * scale**0.45
    else:
        nc, nt = 3 * scale / flag, 4.7 * scale**0.24 / flag
    return max(
        0.0,
        (shorter - critical) / (0.7 * nc * critical),
        (longer - tensile) / (0.7 * nt * tensile),
    )


def geometry(sec, length):
    """Axial compliance integral over straight, linear inside taper and end lands. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    d, t = SECTIONS[sec["trial"]]
    straight = length - 2 * (TAPER + LAND)
    require(
        straight > 0 and d > 2 * END and sec["trial"].startswith("CHS"),
        "no straight CHS",
    )
    thickness = np.linspace(t, END, 201)
    a = area(d, thickness)
    weights = np.ones(len(a))
    weights[[0, -1]] = 0.5
    weights *= TAPER / (len(a) - 1)
    volume = straight * a[0] + 2 * (weights @ a + LAND * a[-1])
    stiffness = (
        leg.MODEL_E / (straight / a[0] + 2 * (weights @ (1 / a) + LAND / a[-1])) / 1000
    )
    baseline = leg.MODEL_E * leg.AREA / leg.L_MM / 1000
    return {
        "straight_mm": straight,
        "body_kg": volume * 7.85e-6,
        "body_kN_mm": stiffness,
        "body_over_model": stiffness / baseline,
        "each_end_kN_mm_for_model": 2 / (1 / baseline - 1 / stiffness),
    }


def unique(data, key):
    """Rows by layout and key. A repeated key is an error. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    result = {}
    for r in data:
        k = r["layout"], str(r[key])
        require(k not in result, "duplicate leg")
        result[k] = r
    return result


def sources(root):
    """Match actual saved steel legs to the sealed baseline, 18 joint runs and IFC cuts. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    index = joint.page(leg.load_case(root / "M0"))
    require(index is not None, "Rebuild the P28 joint study first")
    folder = index.parent
    baseline = joint.p28_transfer._saved(root)
    require(
        leg.sha256_file(baseline / "Braces.csv")
        == json.loads((baseline / "Evidence.json").read_bytes())["files"]["Braces.csv"],
        "changed baseline brace forces",
    )
    ref = unique(
        (r for r in rows(baseline / "Braces.csv") if r["rib_mm"] == "90"), "brace"
    )
    cuts = unique(
        (r for r in rows(folder / "IFC/Clearance.csv") if r["variant"] == "R90"),
        "brace",
    )
    load = defaultdict(list)
    for n in NAMES:
        design = leg.history._json(leg.rd.latest_design(root / n, leg.PINS[n][0]))
        require(len(design["braces"]) == NLEGS[n], "brace count")
        for r in design["braces"]:
            key = n, str(r["brace"])
            require(
                isclose(float(ref[key]["model_use"]), r["use"])
                and r["brace_layout"] == "Inverted V"
                and isclose(1000 * r["length_m"], leg.L_MM),
                "stale baseline",
            )
            load[key].append(("P28", r["tension_kN"], r["compression_kN"]))
    require(ref.keys() == cuts.keys() == load.keys(), "unmatched brace")
    for row in rows(folder / "End_travel.csv"):
        k = row["layout"], row["member"]
        require(k in cuts, "unknown brace")
        load[k].append(
            (row["trial"], float(row["tension_kN"]), float(row["compression_kN"]))
        )
    for (n, b), env in load.items():
        required = {t for t, m in joint.COMBINATIONS if n == m}
        require(
            len(env) == len(required)
            and {x[0] for x in env} == required
            and all(isfinite(x) and x >= 0 for _, p, q in env for x in (p, q)),
            "incomplete envelope",
        )
    return folder, cuts, load


def exchange(case, cuts, out):
    """One hollow tube per physical brace, with 50 mm lands and stepped internal taper. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    name = case.root.name
    tag = "CHS35_" + name
    model = rev.Ifc(tag)
    d, t = SECTIONS["CHS35"]
    ids = set()
    xyz = case.payload["nodes"]
    for frame in case.payload["frames"]:
        if frame["category"] != "BRACE" or not frame["properties"].get("ribs_m"):
            continue
        b = str(frame["object"])
        row = cuts[name, b]
        a, z = (np.array(xyz[str(p)]) for p in frame["nodes"])
        axis = (z - a) / np.linalg.norm(z - a)
        i, j, length = (
            float(row[k]) for k in ("face_i_mm", "face_j_mm", "face_shs_mm")
        )
        level = int(row["storey"])
        require(
            axis[2] > 0
            and isclose(np.linalg.norm(z - a) * 1000, i + j + length, abs_tol=0.001)
            and int(row["face_contacts"]) == 0,
            "invalid cut",
        )
        across = np.cross(rev.Z, axis)
        across /= np.linalg.norm(across)
        part = rev.Part(
            "BRACE", "F" + b, level, "Trial CHS 323.9x35 with integral lands", ()
        )
        segments = [(LAND, END)] + [
            (TAPER / 4, END - (END - t) * (k + 0.5) / 4) for k in range(4)
        ]
        solids = []
        for h, w in segments + [(length - 2 * (LAND + TAPER), t)] + segments[::-1]:
            require(h > 0, "short leg")
            point = a + axis * i / 1000 - [0, 0, 3.8 * (level - 1)]
            profile = model.entity(
                "IFCCIRCLEHOLLOWPROFILEDEF",
                ".AREA.",
                "$",
                model.profile_axis,
                rev.real(d / 2000),
                rev.real(w / 1000),
            )
            solid = model.entity(
                "IFCEXTRUDEDAREASOLID",
                profile,
                model.axis(point, axis, across),
                model.up,
                rev.real(h / 1000),
            )
            model.entity("IFCSTYLEDITEM", solid, model.styles["BRACE"], "$")
            solids.append(solid)
            i += h
        ids.add(model.product(part, solids))
    path = out / (tag + ".ifc")
    text = model.finish().replace(f"R90_{tag}_P25.ifc", path.name)
    require(
        len(ids) == NLEGS[name]
        and text.count("=IFCCIRCLEHOLLOWPROFILEDEF(") == 11 * len(ids)
        and set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text)),
        "IFC mismatch",
    )
    path.write_text(text, encoding="ascii")
    return {
        "layout": name,
        "file": path.name,
        "legs": len(ids),
        "sha256": leg.sha256_file(path),
        "model": case.model_sha256,
    }


def anchor(sec, n, b, row):
    """Resolve one nominal transfer envelope. No capacity assigned to the RC host. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    demand = max(sec["F2_kN"], sec["annex_kN"])
    h, v = demand * 3000 / leg.L_MM, demand * 3800 / leg.L_MM
    return {
        "layout": n,
        "brace": b,
        "lower": row["I_150_families"],
        "upper": row["J_150_families"],
        "target_kN": demand,
        "horizontal_kN": h,
        "vertical_kN": v,
        "lower_tie_area_mm2": demand * 1000 / (0.9 * FY),
        "apex_two_leg_vertical_bound_kN": 2 * v,
        "apex_two_leg_horizontal_bound_kN": 2 * h,
        "apex_vertical_tie_area_mm2": 2 * v * 1000 / (0.9 * FY),
        "apex_horizontal_tie_area_mm2": 2 * h * 1000 / (0.9 * FY),
        "required_fc_MPa_480x2500": 2 * v * 1000 / (0.65 * 0.85 * 480 * 2500),
        "direct_cjp_min_Fu_MPa": sec["min_Fu_MPa_at_annex"],
        "lower_gap_mm": row["face_i_mm"],
        "upper_gap_mm": row["face_j_mm"],
        "release": "OPEN - collector and RC anchorage",
    }


def build(root, out):
    """Read sealed member envelopes and accepted motion windows. Write CSV and IFC overlays. [REF docs/source/components/nbc105/p28_brace_path.py.md]"""
    root = Path(root).resolve()
    out = Path(out)
    folder, cuts, loads = sources(root)
    out.mkdir(parents=True, exist_ok=True)
    data = defaultdict(list)
    records = defaultdict(list)
    for n in NAMES:
        if not NLEGS[n]:
            continue
        case = leg.load_case(root / n)
        data["Index"].append(exchange(case, cuts, out))
        leg.records(case, "R90", records, {})
        other = root.with_name(root.name + "_Apex") / n
        if other.is_dir():
            apex = leg.load_case(other)
            require(
                apex.model_sha256 == case.model_sha256
                and apex.config_sha256 == case.config_sha256,
                "unmatched Apex",
            )
            leg.records(apex, "Apex", records, {})
    data["History"] = records["History"]
    excursions = [r for r in records["Excursions"] if r["rib"] == "R90"]
    require(
        excursions and all(r["status"] != "REJECTED" for r in records["History"]),
        "incomplete movement review",
    )
    for trial in SECTIONS:
        sec = section(trial)
        data["Sections"].append(sec)
        detail = trial.startswith("CHS")
        envelope = []
        moves = []
        mass = defaultdict(float)
        for (n, b), env in loads.items():
            row = cuts[n, b]
            face = float(row["face_shs_mm"])
            if detail:
                geo = geometry(sec, face)
                data["Cut"].append(
                    dict(trial=trial, layout=n, brace=b, face_mm=face, **geo)
                )
                mass[n] += geo["body_kg"]
            if trial == "CHS35":
                data["Anchorage"].append(anchor(sec, n, b, row))
            for study, p, q in env:
                limit = {
                    "IS_use": max(
                        p / sec["IS_tension_kN"], q / sec["IS_compression_kN"]
                    ),
                    "AISC_use": max(
                        p / sec["AISC_tension_kN"], q / sec["AISC_compression_kN"]
                    ),
                }
                envelope.append(
                    dict(
                        trial=trial,
                        layout=n,
                        brace=b,
                        source=study,
                        tension_kN=p,
                        compression_kN=q,
                        **limit,
                        use=max(limit.values()),
                    )
                )
        for n in NAMES:
            items = [v for v in envelope if v["layout"] == n]
            full = leg.L_MM * NLEGS[n] * 7.85e-6
            data["Layout"].append(
                {
                    "trial": trial,
                    "layout": n,
                    "legs": NLEGS[n],
                    "envelopes": len(items),
                    "peak": max((x["use"] for x in items), default=None),
                    "steel_change_full_axis_kg": full * (sec["area_mm2"] - leg.AREA),
                    "ideal_axis_change_kN": full
                    * (sec["area_mm2"] - leg.AREA)
                    * 9.81
                    / 1000,
                    "cut_body_kg": mass[n] if detail else None,
                    "status": "OPEN" if items else "NO STEEL BRACE",
                }
            )
        for r in excursions:
            n, b = r["layout"], str(r["brace"])
            face = float(cuts[n, b]["face_shs_mm"])
            straight = face - 2 * (TAPER + LAND) if detail else face
            pull, push = r["longer_mm"], r["shorter_mm"]
            moves.append(
                {
                    "trial": trial,
                    "layout": n,
                    "brace": b,
                    "study": r["study"],
                    "run": r["run"],
                    "event": r["event"],
                    "status": r["status"],
                    "shorter_mm": push,
                    "longer_mm": pull,
                    "clear_mm": r["clear_mm"],
                    "clear_use": motion(sec, r["clear_mm"], push, pull),
                    "face_mm": face,
                    "face_use": motion(sec, face, push, pull),
                    "straight_mm": straight,
                    "straight_use": motion(sec, straight, push, pull),
                }
            )
        data["Envelope"].extend(envelope)
        data["Movement"].extend(moves)
        worst = max(envelope, key=lambda v: v["use"])
        data["Summary"].append(
            {
                "trial": trial,
                "section": sec["section"],
                "legs": len(cuts),
                "envelopes": len(envelope),
                "flat_use": sec["flat_use"],
                "linear_use": worst["use"],
                "linear_over": sum(r["use"] > 1 for r in envelope),
                "controlling_layout": worst["layout"],
                "controlling_brace": worst["brace"],
                "source": worst["source"],
                "motion_use": max(m["straight_use"] for m in moves),
                "movement_over": sum(m["straight_use"] > 1 for m in moves),
                "area_ratio": sec["area_ratio"],
                "F2_kN": sec["F2_kN"],
                "annex_kN": sec["annex_kN"],
                "end_CJP_F2_use": sec["end_CJP_F2_use"],
                "end_CJP_annex_use": sec["end_CJP_annex_use"],
                "end_bending_use": sec["end_bending_use"],
                "release": sec["release"],
            }
        )
    data["Source"].append(
        {"report": folder.name, "evidence": leg.sha256_file(folder / "Evidence.json")}
    )
    for key, table in data.items():
        leg.history._write(out / (key + ".csv"), table)
    return data


if __name__ == "__main__":
    import argparse

    from components.validation.report_folder import TOGETHER, reports_root

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root.resolve()
    result = build(root, reports_root(root / "M0") / TOGETHER / "P28_detail" / "Brace")
    print({k: len(v) for k, v in result.items()})
