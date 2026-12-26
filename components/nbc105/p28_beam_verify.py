"""Check the P28 trial beam cages in the isolated frame and the full linear system.

[REF docs/source/components/nbc105/p28_beam_verify.py.md]
"""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.nbc105 import frame_quarter as fq
from components.nbc105 import p28_forces, p28_joint
from components.nbc105 import p28_joint_bars as bars
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_linear import (
    BASE,
    FRAME_SOLVER_TAG_BASE,
    NAMES,
    cases_trial,
    rd,
    require,
    rows,
    save,
    schedule,
)
from components.shared.file_hashing import sha256_file

SOURCE = "20261226_105000_396531"


def _forces(batch, case, trial):
    """Retain all 25 ESM/MRSM rows. Append eight isolated frame pairs with and without P–Delta."""
    n = case.root.name
    if trial == BASE:
        files = {
            x.name: x
            for method in ("ESM", "MRSM")
            for x in (batch / "verified" / f"{n}_ULS" / method).iterdir()
            if x.is_dir()
        }
    else:
        files = cases_trial(case, batch, trial, defaultdict(list), "verified")
    actions = p28_forces.locate(batch, n, trial, "verified")
    require(len(actions.names) == 25 and not actions.adjacent, "unexpected action rows")
    place = {
        int(row["tag"]) - FRAME_SOLVER_TAG_BASE: i
        for i, row in enumerate(actions.frames)
    }
    result = fq.design_cases(
        case.root, case.payload, case.model_sha256, files, actions, place
    )
    require(
        result["spans"] == 500
        and result["columns"] == 450
        and result["force_error_kN"] <= 0.005
        and len(actions.names) == 41,
        "independent frame domain",
    )
    ids = [
        i
        for i, f in enumerate(case.payload["frames"])
        if f["category"] in ("COLUMN", "BEAM")
    ]
    require(
        len(ids) == 3750
        and all(
            str(case.payload["frames"][i]["object"])
            == actions.frames[place[i]]["object"]
            for i in ids
        ),
        "mismatched frame inventory",
    )
    order = [place[i] for i in ids]
    return {
        "frame_g": actions.frame_g[:, order],
        "frame_e": actions.frame_e[:, order],
        "gravity": actions.shear_gravity[order],
        "members": ids,
        "names": actions.names,
        "signed": actions.signed,
        "result": json.dumps(result),
    }


def _jobs():
    return [(BASE, n) for n in NAMES] + list(p28_joint.cases())


class _Combined(bars.BeamActions):
    """Beam cuts use the tested vectorized sign expansion. Columns retain the scalar joint routine."""

    def bending_sets(self, index, components, *, at=None, factor=None):
        if at is None:
            return self.sets("frame", index, components)
        values, keys = super().bending_sets(index, components, at=at, factor=factor)
        return values * getattr(self, "target", 1.0), keys


def _load(root, batch):
    ref = root / "REPORTS" / "ALL_LAYOUTS" / "P28_joint" / "Bars"
    guide = {r["layout"]: r for r in rows(ref / "Sources.csv")}
    jobs = _jobs()
    require(len(jobs) == len(set(jobs)) == 25, "joint study inventory")
    actions = object.__new__(_Combined)
    actions.names, actions.signed, actions.adjacent, actions.gravity = [], [], {}, []
    actions.frame_g, actions.frame_e = (
        np.empty((len(jobs) * 41, 3750, 2, 6)) for _ in range(2)
    )
    evidence = []
    spans = None
    blocks = 0
    for name in NAMES:
        case, design, meta = schedule(root, name)
        require(
            all(meta[k] == guide[name][k] for k in ("model", "config", "design")),
            "stale beam proposal",
        )
        if spans is None:
            payload = case.payload
            spans = rd.beam_zones(payload)
            saved = design
            members = [
                i
                for i, f in enumerate(payload["frames"])
                if f["category"] in ("BEAM", "COLUMN")
            ]
        require(
            rd.beam_zones(case.payload) == spans
            and design["columns"] == saved["columns"],
            "mismatched common columns",
        )
        for trial, n in jobs:
            if n != name:
                continue
            b = _forces(batch, case, trial)
            require(
                list(b["members"]) == members
                and np.isfinite(b["frame_g"]).all()
                and np.isfinite(b["frame_e"]).all(),
                "different member map",
            )
            sl = slice(blocks * 41, (blocks + 1) * 41)
            actions.frame_g[sl] = b["frame_g"]
            actions.frame_e[sl] = b["frame_e"]
            actions.names.extend(f"{trial} {name} {key}" for key in b["names"])
            actions.signed.extend(b["signed"])
            actions.gravity.append(b["gravity"])
            blocks += 1
            info = json.loads(b["result"])
            evidence.append(
                {
                    "layout": name,
                    "trial": trial,
                    "X_kN": info["base_shear_kN"]["X"],
                    "Y_kN": info["base_shear_kN"]["Y"],
                    "sway_weight_kN": info["sway_weight_kN"],
                    "balance_error_kN": info["force_error_kN"],
                }
            )
    require(blocks == 25, "incomplete forces")
    return payload, saved, actions, {i: k for k, i in enumerate(members)}, evidence


def _proposal(design, path):
    """Recover face data, recompute both zero-thrust moment capacities, and keep the proposed ties."""
    result = []
    for b, r in zip(design["beams"], rows(path), strict=True):
        require(
            (b["beam"], b["zone"]) == (r["beam"], r["zone"])
            and [FRAME_SOLVER_TAG_BASE + i for i in b["segments"]]
            == list(map(int, r["tags"].split())),
            "misaligned beam zone",
        )
        x = dict(
            b, top=json.loads(r["trial_top"]), bottom=json.loads(r["trial_bottom"])
        )
        x["hoops"] = {
            k: float(r["trial_" + k]) for k in ("hoop_mm", "spacing_mm", "legs")
        }
        require(
            all(u <= v + 1e-8 for u, v in zip(bars._areas(b), bars._areas(x))),
            "reduced steel",
        )
        for side, a, c in (("hogging", "top", "bottom"), ("sagging", "bottom", "top")):
            curve = rc.beam_curve(
                x["width_mm"],
                x["depth_mm"],
                rc.Face(*x[a]),
                rc.Face(*x[c]),
                rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE,
                x["fck_MPa"],
                rd.FY,
            )
            x[f"Mr_{side}_kNm"] = float(rc.moment_capacity(curve, 0.0))
        result.append(x)
    return result


def _ties(joint, sides):
    """Conservative screen with side bars and no column-shear credit, as in r90_plate_detail.joint."""
    area = sum(2 * b["side"][0] * rc.bar_area(b["side"][1]) for b in sides.values())
    area += max(
        sum(
            rc.Face(*b["top" if k == sign else "bottom"]).area for k, b in sides.items()
        )
        for sign in (-1, 1)
    )
    need = max(0.0, 1.25 * area - joint["joint_strength_kN"] * 1000 / rd.FY)
    # If confinement by framing beams is uncertain, take the coefficient as 1.0.
    # [REF NBC 105:2025 Annex A Eq. 4.4.1.1, printed p.70]
    factor = {4: 1.5, 3: 1.2}.get(joint["beam_faces"], 1.0)
    lower = max(0.0, 1.25 * area - joint["joint_strength_kN"] * 1000 / (factor * rd.FY))
    available = joint["joint_steel_provided_mm2"]
    proposed = (
        max(available, 13 * 8 * rc.bar_area(12.0)) if lower > available else available
    )
    return {
        "no_credit_needed_mm2": need,
        "area_option_mm2": proposed,
        "area_change": proposed > available,
        "no_credit_use": need / available,
        "unconfined_needed_mm2": lower,
        "unconfined_use": lower / available,
        "area_option_use": lower / proposed,
    }


def _joint_rows(payload, saved, actions, place, beams):
    fixed = {c["segment"]: c for c in saved["columns"]}
    cols, joints = rd.design_columns(payload, actions, place, beams, fixed_cages=fixed)
    require(len(joints) == 900 and len(cols) == 450, "column domain")
    faces = rd._joints(payload, beams)
    for j in joints:
        j.update(_ties(j, faces[j["node"]]["XY".index(j["direction"])]))
    return cols, joints


def _reserve(payload, actions, place, before):
    """Try 2.5 percent higher concurrent N-M-T for selection only. Verify using unscaled actions."""
    from copy import copy

    selection = copy(actions)
    selection.target = 1.025
    floor = {(b["beam"], b["zone"]): bars._areas(b) for b in before}
    improved = rd.design_beams(payload, selection, place, minimum_faces=floor)
    old_sway = bars._sways(payload, before)
    new_sway = bars._sways(payload, improved)
    for a, b in zip(before, improved, strict=True):
        a["T_kNm"] = b["T_kNm"]
        a["V_analysis_kN"] = b["V_analysis_kN"]
        a["V_capacity_kN"] = (
            b["V_capacity_kN"] - new_sway[b["beam"]] + old_sway[b["beam"]]
        )
        a["hoops"] = bars._hoops(a, a["V_capacity_kN"], a)
        b["hoops"] = bars._hoops(b, b["V_capacity_kN"], b, a["hoops"])
        if b["hoops"]["use"] > 1 / 1.025:
            h = b["hoops"]
            if h["spacing_mm"] > 75.0:
                h["spacing_mm"] -= 25.0
            elif h["hoop_mm"] < 16.0:
                h["hoop_mm"] = 12.0 if h["hoop_mm"] == 10 else 16.0
            b["hoops"] = bars._hoops(b, b["V_capacity_kN"], b)
    return improved


def _details(payload, beams):
    from components.nbc105.size480_cages import source_hook

    menu = rc.beam_faces(480, 41)
    by_key = {(r["beam"], r["zone"]): r for r in beams}
    joints = rd._joints(payload, beams)
    ends = {
        (b["beam"], b["zone"])
        for node in joints.values()
        for sides in node.values()
        if len(sides) == 1
        for b in sides.values()
    }
    for span in rd.beam_zones(payload):
        rows = [by_key[span["beam"], zone] for zone in dict.fromkeys(span["zones"])]
        floor = max(rc.Face(*r["top"]).area for r in rows if r["zone"] != "MIDDLE") / 4
        for r in rows:
            top, bottom = [rc.Face(*r[k]) for k in ("top", "bottom")]
            end = r["zone"] != "MIDDLE"
            fits = True
            for face in (top, bottom):
                effective = rc.effective_depth(1000.0, face, 41.0)
                fits &= (
                    face in menu
                    and max(floor, rc.beam_minimum_ratio(45, 500) * 480 * effective)
                    <= face.area
                    <= rc.BEAM_MAX_RATIO * 480 * effective
                )
            fits &= (not end or bottom.area >= top.area / 2) and r["hoops"][
                "spacing_mm"
            ] <= (100 if end else 300)
            record = {
                "beam": r["beam"],
                "zone": r["zone"],
                "z_m": r["z_m"],
                "top": r["top"],
                "bottom": r["bottom"],
                "legs": r["hoops"]["legs"],
                "db_mm": r["hoops"]["hoop_mm"],
                "pitch_mm": r["hoops"]["spacing_mm"],
                "V_capacity_kN": r["V_capacity_kN"],
                "V_analysis_kN": r["V_analysis_kN"],
                "T_kNm": r["T_kNm"],
                "hoop_use": r["hoops"]["use"],
                "face_pitch_ok": bool(fits),
                "projection_mm": "",
                "stub_mm": "",
                "status": "",
            }
            if (r["beam"], r["zone"]) in ends:
                width = 2000 * span["half_width_m"][0 if r["zone"] == "START" else 1]
                hook = source_hook(width, r["top"], r["bottom"])
                record.update(
                    projection_mm=hook["min_margin_mm"],
                    stub_mm=hook["extension_mm"],
                    status="STUB STUDY ONLY"
                    if hook["projection_ok"]
                    else "REVIEW HOOK",
                )
            yield record


def _review(payload, design, actions, place, evidence, beams, label, out):
    from components.nbc105 import combination_checks as cc

    spans = rd.beam_zones(payload)
    keep = fq.retained(payload, spans)
    inside = {s["beam"] for s in spans if set(s["segments"]) <= keep}
    columns, joints = _joint_rows(payload, design, actions, place, beams)
    ties = ("hoop_mm", "spacing_mm", "legs", "middle_spacing_mm")
    stored = {c["segment"]: c for c in design["columns"]}
    require(
        all(
            all(stored[c["segment"]]["hoops"][k] == c["hoops"][k] for k in ties)
            for c in columns
        ),
        "column hoops changed",
    )
    details = list(_details(payload, beams))
    bv = bars._envelope(payload, beams, actions, place)
    cv = np.array(list(cc._columns(payload, columns, actions, place)))
    require(
        cv.shape == (450, len(actions.names)) and np.isfinite(cv).all(),
        "column envelope",
    )
    selected = np.array([r["beam"] in inside for r in beams])
    for r, v in zip(details, bv, strict=True):
        r["paired_use"] = float(v.max())
        r["governing"] = actions.names[int(v.argmax())]
    checks = []
    for i, row in enumerate(evidence):
        for key, sl in (
            ("System", slice(i * 41, i * 41 + 25)),
            ("Frame25", slice(i * 41 + 25, i * 41 + 33)),
            ("Frame25_PD", slice(i * 41 + 33, i * 41 + 41)),
        ):
            v = bv[:, sl] if key == "System" else bv[selected, sl]
            c = cv[:, sl]
            checks.append(
                {
                    **row,
                    "domain": key,
                    "beam_zones": len(v),
                    "column_count": len(c),
                    "beam_peak": float(v.max()),
                    "beam_flags": int(sum(v.max(1) > 1)),
                    "column_peak": float(c.max()),
                    "column_flags": int(sum(c.max(1) > 1)),
                }
            )
    save(out / (label + "_Beams.csv"), details)
    save(out / (label + "_Joints.csv"), joints)
    save(out / (label + "_Columns.csv"), columns)
    save(out / (label + "_Checks.csv"), checks)
    results = {
        "proposal": label,
        "layouts": len(NAMES),
        "sets": len(evidence),
        "joint_axes": len(joints),
        "roof_waivers": sum(j["roof"] for j in joints),
        "min_hierarchy": min(j["ratio"] for j in joints if not j["roof"]),
        "hierarchy_flags": sum(j["strong_column"] == "FAIL" for j in joints),
        "joint_flags": sum(j["joint_shear"] == "FAIL" for j in joints),
        "no_credit_flags": sum(j["no_credit_use"] > 1 for j in joints),
        "unconfined_flags": sum(j["unconfined_use"] > 1 for j in joints),
        "unconfined_peak": max(j["unconfined_use"] for j in joints),
        "area_option_flags": sum(j["area_option_use"] > 1 for j in joints),
        "area_option_peak": max(j["area_option_use"] for j in joints),
        "stub_gross_estimate_kN": sum((r["stub_mm"] or 0.0) * 0.012 for r in details),
        "no_credit_peak": max(j["no_credit_use"] for j in joints),
        "column_peak": max(c["use"] for c in columns),
        "column_flags": sum(bool(c["reason"]) for c in columns),
        "hoop_peak": max(r["hoop_use"] for r in details),
        "hoop_flags": sum(r["hoop_use"] > 1 for r in details),
        "face_pitch_flags": sum(not r["face_pitch_ok"] for r in details),
        "stub_ends": sum(bool(r["status"]) for r in details),
        "stub_projection_flags": sum(r["status"] == "REVIEW HOOK" for r in details),
        "max_stub_mm": max(r["stub_mm"] or 0 for r in details),
        "balance_error_kN": max(r["balance_error_kN"] for r in evidence),
    }
    for name in ("System", "Frame25", "Frame25_PD"):
        where = [r for r in checks if r["domain"] == name]
        for key in ("beam", "column"):
            results[name + "_" + key] = max(r[key + "_peak"] for r in where)
    return results


def build(root, out, *, include_alternatives=False):
    """25 P28 force sets, including first-order and P–Delta checks on the independent frame. [REF docs/source/components/nbc105/p28_beam_verify.py.md]"""
    root, out = Path(root).resolve(), Path(out)
    batch = root / "OpenSees_Python" / SOURCE / "BeamChecks_P28"
    path = root / "REPORTS" / "ALL_LAYOUTS" / "P28_joint" / "Bars" / "Beams.csv"
    payload, design, actions, place, evidence = _load(root, batch)
    before = _proposal(design, path)
    reserve = _reserve(payload, actions, place, before)
    result = []
    for key, beams in (("Common", before), ("Reserve", reserve)):
        row = _review(payload, design, actions, place, evidence, beams, key, out)
        row["source_sha256"] = sha256_file(path)
        row["status"] = (
            "Linear screen only. Verify termination details, stub loads, joint fit and histories."
        )
        result.append(row)
    save(out / "Summary.csv", result)
    if include_alternatives:
        # The separate perimeter study consumes the same 25 sets of actions.
        _single_rows(root, out, payload, design, actions, place, evidence)
    return result


def _single_section(size, old, option):
    """Individual bar coordinates in mm. Inner bars are 130 mm behind the perimeter on each face."""
    from types import SimpleNamespace

    edge = rd.COVER["COLUMN"] + rd.HOOP_ALLOWANCE
    outer, inner = old, 0
    if old.bundle > 1 and option == "Redistribute":
        outer = rc.Cage(
            {(1100, 60): 12, (1250, 56): 12, (1250, 72): 14}[size, old.count],
            old.diameter,
        )
        inner = old.count - outer.count
    elif old.bundle > 1:
        pair = {
            1100: {"D36": (11, 36), "D40": (10, 40), "Area": (9, 40)},
            1250: {"D36": (13, 36), "D40": (11, 40), "Area": (11, 40)},
        }
        outer = rc.Cage(*pair[size][option])
        inner = 8 if option == "Area" else 0
    db = outer.diameter
    offset = edge + db / 2
    coords = []
    for u in np.linspace(offset, size - offset, outer.per_side):
        coords.extend([(u, offset, db), (u, size - offset, db)])
    for u in np.linspace(offset, size - offset, outer.per_side)[1:-1]:
        coords.extend([(offset, u, db), (size - offset, u, db)])
    inner_pitch = 0.0
    if inner and option == "Redistribute":
        start = offset + 130
        inner_pitch = (size - 2 * start) / (inner // 4)
        line = np.linspace(start, size - start, inner // 4 + 1)
        for u in line:
            coords.extend([(u, start, db), (u, size - start, db)])
        for u in line[1:-1]:
            coords.extend([(start, u, db), (size - start, u, db)])
    elif inner:
        for u in (size / 3, 2 * size / 3):
            for z in (offset + 130, size - offset - 130):
                coords.extend([(u, z, 36), (z, u, 36)])
    count = len(coords)
    inner_db = db if option == "Redistribute" else 36
    area = outer.area + inner * rc.bar_area(inner_db)
    cage = SimpleNamespace(area=area, diameter=db, count=count, per_side=outer.per_side)
    x, y, d = np.transpose(coords)
    distance = np.hypot(x[:, None] - x, y[:, None] - y) - (d[:, None] + d) / 2
    np.fill_diagonal(distance, np.inf)
    gap = float(distance.min())
    pitch = (size - 2 * offset) / (outer.per_side - 1)
    require(
        outer.bundle == 1 and not outer.corner and count == outer.count + inner,
        "incomplete cage",
    )
    layers = [(v, rc.bar_area(bar)) for u, v, bar in coords]
    curve = rc.interaction(size, size, layers, 45.0, rd.FY)
    info = {
        "outer_count": outer.count,
        "outer_db_mm": db,
        "inner_D36": inner if inner_db == 36 else 0,
        "inner_count": inner,
        "inner_db_mm": inner_db if inner else 0,
        "inner_pitch_mm": inner_pitch,
        "clear_min_mm": gap,
        "pitch_mm": pitch,
        "old_mm2": old.area,
        "area_mm2": area,
        "steel_pct": 100 * area / size**2,
        "fit": gap >= max(40, 1.5 * db) - 1e-8
        and max(pitch, inner_pitch) <= 300
        and 0.01 <= area / size**2 <= 0.04,
    }
    return cage, curve, info


def _single_compare(payload, design, actions, place, evidence, beams):
    """Recheck individual bars against all 1,025 pair and gravity rows at both ends."""
    original, joints = _joint_rows(payload, design, actions, place, beams)
    columns, links, domains, summary = [], [], [], []
    options = ("D36", "D40", "Area", "Redistribute")
    shaken = np.array([not n.endswith("ULS_GRAVITY") for n in actions.names])
    results = {q: [] for q in options}
    for c in original:
        segment = c["segment"]
        frame = payload["frames"][segment]
        at = place[segment]
        size = c["size_mm"]
        require(
            c["fck_MPa"] == 45 and c["longitudinal_fy_MPa"] == rd.FY == 500.0,
            "column materials",
        )
        v, where = actions.sets("frame", at, [0, 4, 5])
        n, my, mz = v.T
        shear = max(c["V_analysis_kN"], c["V_capacity_kN"])
        old = rc.saved_cage(c)
        for key in options:
            cage, curve, fit = _single_section(size, old, key)
            if key in ("Area", "Redistribute"):
                require(cage.area >= old.area - 1e-6, "area floor")
            bending = rc.column_use(
                cage,
                -n,
                my,
                mz,
                size=size,
                edge=56,
                fck=45.0,
                fy=rd.FY,
                height_mm=frame["length"] * 1000,
                curve=curve,
            )
            ratio = np.zeros(len(actions.names))
            np.maximum.at(ratio, where, bending)
            capacity = float(rc.moment_capacity(curve, -n[shaken[where]]).min())
            h = rc.select_column_hoops(
                shear,
                float((-n).min()),
                size=size,
                edge=56,
                cover=40,
                cage=cage,
                fck=45,
                fy=rd.FY,
                clear_mm=frame["length"] * 1000 - 1000,
            )
            require(
                np.isfinite(ratio).all() and capacity > 0 and "spacing_mm" in h,
                "invalid alternative",
            )
            # Match the screening convention for capacity shear and confinement through the joint.
            tie = 1000 // h["spacing_mm"] * h["legs"] * rc.bar_area(h["hoop_mm"])
            results[key].append((ratio, capacity, tie))
            columns.append(
                {
                    "option": key,
                    "column": c["column"],
                    "segment": segment,
                    "storey": c["storey"],
                    "size_mm": size,
                    "replaced": old.bundle > 1,
                    "old_bars": old.count,
                    "old_db_mm": old.diameter,
                    **fit,
                    "hoop_mm": h["hoop_mm"],
                    "legs": h["legs"],
                    "spacing_mm": h["spacing_mm"],
                    "middle_mm": h["middle_spacing_mm"],
                    "ld_mm": 36 * cage.diameter,
                    "lap_space_mm": (frame["length"] * 1000 - 1000) / 2,
                    "lap_pitch_option_mm": min(
                        100.0,
                        25
                        * np.floor(rc.bar_area(h["hoop_mm"]) * 50 / cage.diameter / 25),
                    ),
                    "shear_use": h["use"],
                    "tie_reason": h["reason"],
                    "bending_use": float(ratio.max()),
                    "Mr_kNm": capacity,
                    "governing": actions.names[int(ratio.argmax())],
                }
            )
    above = {
        payload["frames"][c["segment"]]["nodes"][0]: i for i, c in enumerate(original)
    }
    below = {
        payload["frames"][c["segment"]]["nodes"][1]: i for i, c in enumerate(original)
    }
    for key in options:
        values, cap, ties = zip(*results[key])
        table = np.array(values)
        cols = [c for c in columns if c["option"] == key]
        own = []
        for j in joints:
            node = j["node"]
            lo, hi = below[node], above.get(node)
            strength = cap[lo] + (cap[hi] if hi is not None else 0.0)
            ratio = strength / j["beam_moment_kNm"]
            received = ties[lo]
            own.append(
                {
                    "option": key,
                    "node": node,
                    "axis": j["direction"],
                    "roof": j["roof"],
                    "hierarchy": ratio,
                    "hierarchy_ok": j["roof"] or ratio > rc.COLUMN_BEAM_RATIO,
                    "provided_mm2": received,
                    "joint_use": j["joint_steel_needed_mm2"] / received,
                    "zero_credit_use": j["no_credit_needed_mm2"] / received,
                    "unconfined_use": j["unconfined_needed_mm2"] / received,
                    "area_option_use": j["unconfined_needed_mm2"]
                    / max(received, j["area_option_mm2"]),
                }
            )
        links.extend(own)
        for i, row in enumerate(evidence):
            for domain, start, end in (
                ("System", 0, 25),
                ("Frame25", 25, 33),
                ("Frame25_PD", 33, 41),
            ):
                a = table[:, i * 41 + start : i * 41 + end]
                domains.append(
                    {
                        "option": key,
                        "trial": row["trial"],
                        "layout": row["layout"],
                        "domain": domain,
                        "peak_bending": float(a.max()),
                        "flags": int(sum(a.max(1) > 1)),
                    }
                )
        changed = [c for c in cols if c["replaced"]]
        summary.append(
            {
                "option": key,
                "columns": len(cols),
                "replaced": len(changed),
                "peak_bending": float(table.max()),
                "bending_flags": int(sum(table.max(1) > 1)),
                "replaced_peak_bending": max(c["bending_use"] for c in changed),
                "lap_length_flags": sum(
                    c["ld_mm"] > c["lap_space_mm"] + 1e-6 for c in cols
                ),
                "peak_shear": max(c["shear_use"] for c in cols),
                "tie_flags": sum(bool(c["tie_reason"]) for c in cols),
                "max_pct": max(c["steel_pct"] for c in cols),
                "fit_flags": sum(not c["fit"] for c in cols),
                "replaced_clear_mm": min(c["clear_min_mm"] for c in changed),
                "area_reductions": sum(
                    c["area_mm2"] < c["old_mm2"] - 1e-6 for c in cols
                ),
                "area_increases_up": sum(
                    cols[above[n]]["area_mm2"] > cols[below[n]]["area_mm2"] + 1e-6
                    for n in above.keys() & below.keys()
                ),
                "min_hierarchy": min(r["hierarchy"] for r in own if not r["roof"]),
                "hierarchy_flags": sum(not r["hierarchy_ok"] for r in own),
                "joint_flags": sum(r["joint_use"] > 1 for r in own),
                "zero_credit_flags": sum(r["zero_credit_use"] > 1 for r in own),
                "unconfined_flags": sum(r["unconfined_use"] > 1 for r in own),
                "area_option_flags": sum(r["area_option_use"] > 1 for r in own),
                "review": "Placement, ties, laps, anchorage, history response and actual supply need verification.",
            }
        )
    return {"Summary": summary, "Columns": columns, "Joints": links, "Checks": domains}


def build_single(root, out):
    """Write a separate comparison. Leave both prior beam proposals intact. [REF docs/source/components/nbc105/p28_beam_verify.py.md]"""

    root, out = Path(root).resolve(), Path(out)
    batch = root / "OpenSees_Python" / SOURCE / "BeamChecks_P28"
    payload, design, actions, place, evidence = _load(root, batch)
    return _single_rows(root, out, payload, design, actions, place, evidence)


def _single_rows(root, out, payload, design, actions, place, evidence):
    bars_path = root / "REPORTS" / "ALL_LAYOUTS" / "P28_joint" / "Bars" / "Beams.csv"
    beams = _proposal(design, bars_path)
    reserve_path = out / "Reserve_Beams.csv"
    for b, r in zip(beams, rows(reserve_path), strict=True):
        require(
            (b["beam"], b["zone"]) == (r["beam"], r["zone"]), "changed beam mapping"
        )
        b.update(top=json.loads(r["top"]), bottom=json.loads(r["bottom"]))
        for key, x, y in (("hogging", "top", "bottom"), ("sagging", "bottom", "top")):
            curve = rc.beam_curve(
                480, 1000, rc.Face(*b[x]), rc.Face(*b[y]), 41, 45, rd.FY
            )
            b[f"Mr_{key}_kNm"] = float(rc.moment_capacity(curve, 0.0))
    result = _single_compare(payload, design, actions, place, evidence, beams)
    for row in result["Summary"]:
        row["reserve_sha256"] = sha256_file(reserve_path)
    for key, data in result.items():
        save(out / ("Single_" + key + ".csv"), data)
    return result["Summary"]
