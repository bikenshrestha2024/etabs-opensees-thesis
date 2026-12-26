"""One CHS457 bar trial on the seven captured domains. [REF docs/validation/CHS457_DETAIL.md]"""

import json
from collections import defaultdict
from copy import deepcopy

import numpy as np

from components.nbc105 import chs457_forces as ff
from components.nbc105 import p28_joint_bars as joint
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_linear import NAMES, rd, require, rows, save, sha256_file

EDGE = rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE
FACES = ("top", "bottom")
SEISMIC = ("ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS")
ACTIONS = ("gravity", "ULS_gravity", *SEISMIC)


def _read(source, study, name, geometry=None, *, net45=False):
    info, _, _, case, current, files = ff.verify(source, study, name, geometry=geometry,net45=net45)
    a, place, groups = ff._actions(source, study, name, case.payload, current, files)
    return info, case.payload, a, place, groups


def _load(source, study, case_folder=None, *, net45=False):
    # Only the shared 3750 RC frame segments are stacked. The arm steel varies.
    blocks = []
    actions = joint.BeamActions.__new__(joint.BeamActions)
    actions.names, actions.signed, actions.adjacent = [], [], {}
    labels = []
    first = schedule = identity = None
    for name in NAMES:
        info, p, a, place, groups = _read(source, study, name, case_folder,net45=net45)
        path = (
            source
            / name
            / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"
        )
        require(
            sha256_file(path) == ff.DESIGN[name] == info["reinforcement"],
            "schedule identity",
        )
        d = json.loads(path.read_bytes())
        require(d["model_sha256"] == info["reference"], "schedule source")
        idx = [
            i for i, f in enumerate(p["frames"]) if f["category"] in ("BEAM", "COLUMN")
        ]
        require(idx == list(range(3750)) and len(d["beams"]) == 1786, "RC count")
        geometry = [
            (
                f["object"],
                f["nodes"],
                f["basis"],
                f["start"],
                f["end"],
                [p["nodes"][str(n)] for n in f["nodes"]],
            )
            for f in p["frames"][:3750]
        ]
        bars = [
            (
                r["beam"],
                r["zone"],
                r["segments"],
                r["top"],
                r["bottom"],
                r["side"],
                r.get("apex_node"),
                *[r["hoops"][k] for k in ("hoop_mm", "spacing_mm", "legs")],
            )
            for r in d["beams"]
        ]
        columns = [
            (r["segment"], rc.saved_cage(r), r["longitudinal_fy_MPa"])
            for r in d["columns"]
        ]
        if first is None:
            first, schedule, identity = p, d, (geometry, bars, columns)
        require(identity == (geometry, bars, columns), "inconsistent reference layout")
        keep = []
        for key in ACTIONS:
            cases = list(range(*groups[key].indices(len(a.names))))
            keep.extend(cases)
            labels.extend((name, key, a.names[i]) for i in cases)
        at = [place[i] for i in idx]
        blocks.append([v[np.ix_(keep, at)] for v in (a.frame_g, a.frame_e)])
        actions.signed.extend(a.signed[i] for i in keep)
        actions.names.extend(f"{name} {a.names[i]}" for i in keep)
    actions.frame_g, actions.frame_e = [
        np.concatenate(b) for b in zip(*blocks, strict=True)
    ]
    require(
        len(labels) == 266
        and np.isfinite(actions.frame_g).all()
        and np.isfinite(actions.frame_e).all(),
        "case coverage",
    )
    return first, schedule, actions, {i: i for i in range(3750)}, labels


def _layout(payload, beams):
    apex = {r["apex_node"] for r in beams if "apex_node" in r}
    spans = rd.beam_zones(payload, apex)
    return {s["beam"]: s for s in spans}


def _moments(row, top, bottom):
    return [
        float(
            rc.moment_capacity(
                rc.beam_curve(
                    row["width_mm"], row["depth_mm"], t, c, EDGE, row["fck_MPa"], rd.FY
                ),
                0.0,
            )
        )
        for t, c in ((top, bottom), (bottom, top))
    ]


def _sway(end, span):
    # [REF NBC105-2025 Annex A §4.1.3, printed pp. 62–63]
    clear = span["end_m"] - span["start_m"] - sum(x or 0 for x in span["half_width_m"])
    require(clear > 0, "clear span")
    if not {"START", "END"} <= end.keys():
        return 0.0
    a, b = end["START"], end["END"]
    return (
        rc.OVERSTRENGTH
        * max(
            a["Mr_hogging_kNm"] + b["Mr_sagging_kNm"],
            b["Mr_hogging_kNm"] + a["Mr_sagging_kNm"],
        )
        / clear
    )


def _propose(payload, beams, a, place, old):
    spans = _layout(payload, beams)
    new = deepcopy(beams)
    groups = defaultdict(dict)
    for i, r in enumerate(new):
        groups[r["beam"]][r["zone"]] = i
    for beam, zone in groups.items():
        span = spans[beam]
        ends = {k: beams[i] for k, i in zone.items()}
        old_sway = _sway(ends, span)
        floor = 0.0
        for kind in sorted(zone, key=lambda z: z == "MIDDLE"):
            i = zone[kind]
            r = new[i]
            if old[i].max() > 1 or min(joint._areas(r)) < floor:
                forces, _ = rd.zone_actions(payload, a, place, span, kind)
                top, bot, use, reason = rc.select_beam_faces(
                    -forces[:, 0],
                    forces[:, 1],
                    forces[:, 2],
                    width=r["width_mm"],
                    depth=r["depth_mm"],
                    edge=EDGE,
                    fck=r["fck_MPa"],
                    fy=rd.FY,
                    column_face=kind != "MIDDLE",
                    floor_area=floor,
                    minimum_areas=joint._areas(r),
                )
                require(not reason and use <= 1, "no reinforcement candidate")
                r["top"], r["bottom"] = (
                    [f.count, f.diameter, f.layers] for f in (top, bot)
                )
                r["Mr_hogging_kNm"], r["Mr_sagging_kNm"] = _moments(r, top, bot)
            if kind != "MIDDLE":
                floor = max(floor, 0.25 * joint._areas(r)[0])
        new_sway = _sway({k: new[i] for k, i in zone.items()}, span)
        require(
            all(min(joint._areas(new[i])) >= floor - 1e-8 for i in zone.values()),
            "end continuity",
        )
        for kind, i in zone.items():
            r = new[i]
            # Keep the common gravity contribution. Carry forward any larger old
            # shear and brace pull as a floor, without crediting a new connection.
            cap = max(r["V_capacity_kN"], r["V_capacity_kN"] + new_sway - old_sway)
            f = np.abs(a.frame_g[:, r["segments"]]) + np.abs(
                a.frame_e[:, r["segments"]]
            )
            r["V_analysis_kN"] = max(r["V_analysis_kN"], float(f[..., 2].max()))
            r["T_kNm"] = max(r["T_kNm"], float(f[..., 3].max()))
            r["V_capacity_kN"] = cap
            r["hoops"] = joint._hoops(
                r, max(cap, r.get("V_brace_pull_kN", 0)), r, beams[i]["hoops"]
            )
            if "apex_node" in r:
                r["hoops"]["spacing_mm"] = min(100.0, r["hoops"]["spacing_mm"])
    return new


def _face(v):
    return f"{v[0]} × {v[1]:g} in {v[2]} layer(s)"


def _links(h):
    return f"{h['legs']} × {h['hoop_mm']:g} @ {h['spacing_mm']:g}"


def _schedule(old, new):
    for b, r in zip(old, new, strict=True):
        h = r["hoops"]
        yield {
            "beam": r["beam"],
            "zone": r["zone"],
            "level": round(r["z_m"] / 3.8),
            "face_change": any(b[k] != r[k] for k in FACES),
            "link_change": _links(b["hoops"]) != _links(h),
            "old_top": _face(b["top"]),
            "top": _face(r["top"]),
            "old_bottom": _face(b["bottom"]),
            "bottom": _face(r["bottom"]),
            "side": _face([*r["side"], 1]),
            "links_before": _links(b["hoops"]),
            "links": _links(h),
            "V_capacity_kN": r["V_capacity_kN"],
            "V_analysis_kN": r["V_analysis_kN"],
            "T_kNm": r["T_kNm"],
            "V_pull_floor_kN": r.get("V_brace_pull_kN", 0),
            "combined_hoop_use": h["use"],
            "status": h["reason"] or ("CHECK" if h["use"] > 1 else "SCREENED"),
            "straight_Ld_mm": 36 * max(r[k][1] for k in FACES),
        }


def _check(p, beams, a, place):
    v = np.stack(list(ff.combos._beams(p, beams, a, place)))
    require(v.shape == (1786, len(a.names)) and np.isfinite(v).all(), "beam recovery")
    return v


def _joint_checks(payload, d, new, a, place):
    # Recheck both directions with retained column longitudinal cages.
    cages = {c["segment"]: c for c in d["columns"]}
    require(
        len(cages) == 450
        and {c["longitudinal_fy_MPa"] for c in cages.values()} == {500.0},
        "column cage",
    )
    ca = rd.Actions.__new__(rd.Actions)
    ca.frame_g, ca.frame_e, ca.names, ca.signed, ca.adjacent = (
        a.frame_g,
        a.frame_e,
        a.names,
        a.signed,
        {},
    )
    columns, joints = rd.design_columns(payload, ca, place, new, fixed_cages=cages)
    require(len(joints) == 900, "joint count")
    return columns, joints


def _exterior(payload, beams, columns):
    # [REF NBC105-2025 Annex A §4.4.2, printed pp. 72–73] Fig. 4-12 geometry only.
    from components.nbc105.size480_cages import source_hook

    sizes = {payload["frames"][c["segment"]]["nodes"][1]: c["size_mm"] for c in columns}
    for node, pairs in rd._joints(payload, beams).items():
        for axis, sides in pairs.items():
            if len(sides) != 1:
                continue
            r = next(iter(sides.values()))
            size = round(sizes[node], 4)
            hook = source_hook(size, r["top"], r["bottom"])
            yield dict(
                node=node,
                axis="XY"[axis],
                beam=r["beam"],
                zone=r["zone"],
                level=round(r["z_m"] / 3.8),
                column_mm=size,
                **hook,
                release="PROPOSED STUB ONLY",
            )


def _wall_alternatives(study, designs):
    # [REF NBC105-2025 Annex A §5.2, printed p. 77] Preserve the gross design result.
    lookup = {(n, r["pier"]): r for n, d in designs.items() for r in d["walls"]}
    for r in rows(study / "Modes/WallChecks.csv"):
        if r["action"] != "ESM_ULS" or float(r["gross_index"]) <= 1:
            continue
        key = (r["layout"], r["pier"])
        w = lookup[key]
        b, L, t, fck = [
            w[k] for k in ("thickness_mm", "length_mm", "plate_mm", "fck_MPa")
        ]
        require((b, L, t, fck) == (600, 6000, 28, 45), "changed wall geometry")
        d = 0.8 * L
        tau = float(r["gross_MPa"])
        vmax = 0.62 * np.sqrt(fck)
        require(np.isclose(tau / vmax, float(r["gross_index"])), "wall criterion")
        shear = tau * b * d / 1000
        # Entire shear on net concrete alone (intentionally conservative), and
        # minimum transfer through a separately qualified composite mechanism.
        min_transfer = max(0.0, shear - vmax * (b - t) * d / 1000)
        trial_d = L - w["end_zone_mm"] / 2
        db, spacing = w["horizontal_bars"]
        yield {
            "layout": key[0],
            "pier": key[1],
            "V_kN": shear,
            "gross_MPa": tau,
            "limit_MPa": vmax,
            "gross_index": tau / vmax,
            "net_all_V_index": tau / vmax * b / (b - t),
            "bonded_RC_index": float(r["rc_net_index"]),
            "demand_reduction_kN": shear - vmax * b * d / 1000,
            "min_net_transfer_kN": min_transfer,
            "required_d_gross_mm": d * tau / vmax,
            "trial_boundary_d_mm": trial_d,
            "trial_boundary_gross_index": tau * d / (vmax * trial_d),
            "trial_boundary_net_index": tau * d * b / (vmax * trial_d * (b - t)),
            "trial_width_mm": 25 * np.ceil(tau * b / vmax / 25),
            "trial_fck_MPa": 5 * np.ceil((tau / 0.62) ** 2 / 5),
            "horizontal_mm2_m": 2 * rc.bar_area(db) * 1000 / spacing,
            "release": "OPEN - original 0.8L gross limit exceeded",
        }


def build(source, study, out, *, geometry=None):
    """Envelope CHS457 signed cuts and scaled spectrum bounds. [REF docs/validation/CHS457_DETAIL.md]"""
    p, d, a, place, labels = _load(source, study, geometry)
    b = d["beams"]
    old = _check(p, b, a, place)
    new = _propose(p, b, a, place, old)
    after = _check(p, new, a, place)
    original = {
        (r["layout"], r["member"], r["zone"]): r
        for r in rows(study / "Forces/Frames.csv")
        if r["family"] == "beams"
    }
    require(len(original) == len(b) * 7, "baseline coverage")
    tables = {"Summary": [], "Flags": [], "Schedule": list(_schedule(b, new))}
    for name in NAMES:
        for key in ACTIONS:
            ix = [i for i, t in enumerate(labels) if t[:2] == (name, key)]
            prev, trial = (v[:, ix].max(axis=1) for v in (old, after))
            ref = [float(original[name, r["beam"], r["zone"]][key]) for r in b]
            require(np.allclose(prev, ref, atol=1e-9, rtol=0), "baseline changed")
            k = int(trial.argmax())
            tables["Summary"].append(
                {
                    "layout": name,
                    "action": key,
                    "checked": len(b),
                    "baseline_over": int((prev > 1).sum()),
                    "baseline_peak": prev.max(),
                    "trial_over": int((trial > 1).sum()),
                    "trial_peak": trial.max(),
                    "beam": b[k]["beam"],
                    "zone": b[k]["zone"],
                    "case": labels[ix[after[k, ix].argmax()]][2],
                }
            )
            for i in np.flatnonzero(np.maximum(prev, trial) > 1):
                tables["Flags"].append(
                    {
                        "layout": name,
                        "action": key,
                        "beam": b[i]["beam"],
                        "zone": b[i]["zone"],
                        "before": prev[i],
                        "after": trial[i],
                        "case": labels[ix[old[i, ix].argmax()]][2],
                    }
                )
    columns, joints = _joint_checks(p, d, new, a, place)
    tables["Joints"] = joints
    tables["Ends"] = list(_exterior(p, new, columns))
    designs = {
        n: json.loads(
            (
                source
                / n
                / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"
            ).read_bytes()
        )
        for n in NAMES
    }
    if geometry is None:
        tables["Walls"] = list(_wall_alternatives(study, designs))
        require(len(tables["Walls"])==6,"unexpected M45 wall coverage")
    # The net study checks every cut with its own material in chs457_modes.
    tables["Columns"] = [
        {
            "column": c["column"],
            "storey": c["storey"],
            "bending": c["bending_use"],
            "shear": c["hoops"]["use"],
            "use": c["use"],
            "reason": c["reason"],
            "hoops": _links(c["hoops"]),
            "case": c["case"],
        }
        for c in columns
    ]
    require(
        len(tables["Ends"]) == 550,
        "unexpected wall or hook coverage",
    )
    for k, v in tables.items():
        save(out / (k + ".csv"), v)
    return tables
