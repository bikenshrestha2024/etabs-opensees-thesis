"""P28 moving trials. Screen signed static forces and unsigned modal boxes.
[REF docs/source/components/nbc105/p28_move_members.py.md]
"""

import csv
import hashlib
import json
from math import isclose
from pathlib import Path

import numpy as np

from components.model.p28_transfer_beams import _tracks
from components.nbc105 import p28_move as move
from components.nbc105 import p28_recorders as rec
from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_brace_path import SECTIONS, leg, section
from components.nbc105.p28_channels import align
from components.nbc105.p28_linear import FRAME_SOLVER_TAG_BASE as BASE
from components.nbc105.p28_linear import (
    NAMES,
    rd,
    require,
    rows,
    save,
    schedule,
    sha256_file,
)
from components.nbc105.p28_window_check import mapping, utilization
from components.nbc105.size480_cages import source_hook

EDGE = rd.COVER["BEAM"] + rd.HOOP_ALLOWANCE
SELECTIVE = "4e3d09c4fd9508655567500915390212c151848069a16bbc3cb74200c1ca0856"
RESERVE = "30913251d364df605342328dfc7acd3b95c9b8215aa1ed67b75d41a783c0ad52"


def _cases(inputs):
    result = {"gravity": ["gravity"], "ULS_gravity": ["ULS_gravity"]}
    for state in ("uls", "sls"):
        group = "ESM_" + state.upper()
        table = inputs["schedule"][state]
        expected = set()
        for axis in "XY":
            for sign, way in (("POS", 1), ("NEG", -1)):
                for suffix, e in (("Eplus", 1), ("Eminus", -1)):
                    end = f"{axis}_{sign}_PARALLEL_{axis}{suffix}"
                    expected.add((f"{group}_E_{end}", axis, way, e, 1, 0.3))
                    if state == "uls":
                        expected.add(("ESM_ULS_STABILITY_" + end, axis, way, e, 0.9, 0))
                        expected.add(
                            (
                                f"IS_INITIAL_{axis}_{sign}_{suffix}",
                                axis,
                                1.5 * way,
                                e,
                                1.2,
                                0.5,
                            )
                        )
        require(
            len(table) == len(expected) and set(map(tuple, table)) == expected,
            "signed action labels or factors",
        )
        result[group] = [r[0] for r in table if r[0].startswith(group)]
        if state == "uls":
            result["IS_INITIAL"] = [
                r[0] for r in table if r[0].startswith("IS_INITIAL")
            ]
        result["MRSM_" + state.upper() + "_bound"] = [
            state + "_" + a + "_" + e for a in "XY" for e in ("E0", "Eplus", "Eminus")
        ]
    labels = [v for entries in result.values() for v in entries]
    require(
        len(set(labels)) == len(labels) == 46
        and inputs["strengthGravity"] == [1.2, 1.5],
        "unexpected force cases",
    )
    return result


def _section(data, basis, modal):
    """I is reversed to the positive section face. Spectra are already scaled."""
    if modal:
        require(np.all(data >= 0), "negative CQC magnitude")
        basis = abs(basis)
    out = np.einsum("ijk,ilk->ilj", basis, data.reshape(-1, 4, 3)).reshape(-1, 2, 6)
    if not modal:
        out[:, 0] *= -1
    return out


def _receipt(root, folder, meta, payload):
    files = json.loads((folder / "Verified.json").read_bytes())

    def checked(file):
        path = folder / file
        require(sha256_file(path) == files.get(file), "changed trial output " + file)
        return path

    trial = json.loads(checked("Trial.json").read_bytes())
    complete = json.loads(checked("complete.json").read_bytes())
    name = meta["layout"]
    for k in ("changes", "delta"):
        trial[k] = {int(t): v for t, v in trial[k].items()}
    signature = hashlib.sha256(json.dumps(trial, sort_keys=True).encode()).hexdigest()
    require(
        complete["model_sha256"] == signature
        and all(trial[k] == v for k, v in meta.items())
        and complete["layout"] == name
        and trial["base_script"] == rec.SCRIPTS[name]
        and trial["stub_sha256"] == move.STUBS,
        "trial identity",
    )
    require(
        set(trial["beams"]) == move.select(payload, trial["levels"]),
        "wrong beam tracks",
    )
    batch = root / "OpenSees_Python" / move.SOURCE / "BeamChecks_P28"
    require(
        sha256_file(batch.parent / (name + ".py")) == trial["base_script"],
        "script changed",
    )
    for state in ("uls", "sls"):
        ref = complete[state]["reference"]
        require(
            set(complete[state]["mrsm"])
            == {a + "_" + k for a in "XY" for k in ("E0", "Eplus", "Eminus")},
            "missing spectrum",
        )
        for key, d in complete[state]["mrsm"].items():
            raw = d["raw_kN"]
            require(
                raw > 0
                and d["mass_pct"] >= 90
                and isclose(
                    raw * d["scale"], max(raw, ref[key[0]]["esm_kN"]), abs_tol=0.005
                )
                and isclose(raw * d["scale"], d["scaled_kN"], abs_tol=0.005),
                "modal scaling",
            )
    cases = _cases(complete["inputs"])
    return trial, checked, batch, cases, signature


def _actions(batch, name, p, trial, checked, cases):
    nodes, tags = rec._ids(batch, name)
    widths, _ = rec._family_widths(batch, name, nodes, tags)
    bars = {
        i: f
        for i, f in enumerate(p["frames"], BASE)
        if f["category"] == "BEAM"
        or (f["category"] == "BRACE" and f["properties"].get("ribs_m"))
    }
    selected = [
        t
        for t, f in bars.items()
        if f["category"] == "BRACE" or str(f["object"]) in trial["beams"]
    ]
    require(set(selected) == set(trial["changes"]), "changed tag set")
    for t in selected:
        f = bars[t]
        r = trial["changes"][t]
        require(
            r["kind"] == f["category"]
            and r["member"] == f["object"]
            and r["nodes"] == f["nodes"]
            and np.allclose(
                [r[k] for k in ("area", "iy", "iz", "j")],
                move.geometry(f["category"]),
                rtol=1e-10,
                atol=1e-13,
            ),
            "changed trial member",
        )
    loc = np.searchsorted(tags, list(bars))
    require(np.all(loc < len(tags)), "unknown frame tag")
    require(
        np.array_equal(tags[loc], list(bars)) and np.all(widths[loc] == 12),
        "missing frame vectors",
    )
    basis = np.array([f["basis"] for f in bars.values()])
    require(
        np.allclose(basis @ basis.transpose(0, 2, 1), np.eye(3))
        and np.all(np.linalg.det(basis) > 0),
        "frame basis",
    )
    ids = (widths.cumsum() - widths)[loc, None] + np.arange(12)

    def read(key, modal=False):
        with np.load(
            checked(key + ("_elements.npz" if modal else "_domain.npz")),
            allow_pickle=False,
        ) as x:
            values = align(tags, widths, x["tags"], x["sizes"], x["global_end_forces"])
        return _section(values[ids], basis, modal)

    groups = {}
    labels = []
    central = []
    bounds = []
    for group, keys in cases.items():
        groups[group] = slice(len(labels), len(labels) + len(keys))
        modal = group.startswith("MRSM")
        if modal:
            preload = read(keys[0][:3] + "_preload")
        for key in keys:
            raw = read(key, modal)
            central.append(preload if modal else raw)
            bounds.append(raw if modal else np.zeros_like(raw))
            labels.append(key)
    return bars, groups, labels, np.stack(central), np.stack(bounds)


def _upgrade(row, depth, option):
    """Retain the reserve schedule, close links throughout, add bars to meet b*d."""
    ties = row["hoops"]
    cage = {
        "hoop_mm": max(ties["hoop_mm"], float(option.get("db_mm", 0))),
        "legs": max(ties["legs"], float(option.get("legs", 0))),
        "spacing_mm": min(100, ties["spacing_mm"], float(option.get("pitch_mm", 100))),
    }
    width, grade = row["width_mm"], row["fck_MPa"]
    minimum = rc.beam_minimum_ratio(grade, rd.FY)
    additions = 0
    faces = {}
    for side in ("top", "bottom"):
        face = rc.Face(*row[side])

        def adequate(choice, side=side):
            return choice.area >= minimum * width * rc.effective_depth(
                depth, choice, EDGE
            ) and (
                side == "top"
                or row["zone"] == "MIDDLE"
                or 2 * choice.area >= faces["top"].area
            )

        if not adequate(face):
            larger = next(
                (
                    opt
                    for opt in rc.beam_faces(width, EDGE)
                    if opt.diameter == face.diameter
                    and opt.count >= face.count
                    and adequate(opt)
                ),
                None,
            )
            require(larger is not None, "cannot upgrade beam steel")
            additions += larger.count - face.count
            face = larger
        require(
            face.area
            <= rc.BEAM_MAX_RATIO * width * rc.effective_depth(depth, face, EDGE),
            "longitudinal ratio exceeded",
        )
        faces[side] = face
    return dict(
        row,
        depth_mm=depth,
        hoops=cage,
        added_bars=additions,
        **{key: [v.count, v.diameter, v.layers] for key, v in faces.items()},
    )


def _steel(root, p, design, trial):
    folder = root / "REPORTS/ALL_LAYOUTS/P28_detail"
    reserve = folder / "Beam/Reserve_Beams.csv"
    chosen = folder / "RC/Selective.csv"
    require(
        sha256_file(reserve) == RESERVE and sha256_file(chosen) == SELECTIVE,
        "different rebar proposal",
    )
    original = mapping(design, reserve)
    stubs = {
        (r["beam"], r["zone"]): int(r["stub_mm"]) for r in rows(reserve) if r["stub_mm"]
    }
    options = {(d["beam"], d["zone"]): d for d in rows(chosen)}
    reference = _tracks(p, (13,))
    tracks = _tracks(p, trial["levels"])
    by_name = {s["beam"]: s for s in rd.beam_zones(p)}
    require(len(by_name) == 750 and len(options) == 39, "zone coverage")
    source = {}
    for (_, x, y), (beam, i, *_) in tracks.items():
        key, low, *_ = reference[13, x, y]

        def forward(obj, node):
            return p["frames"][by_name[obj]["segments"][0]]["nodes"][0] == node

        source[beam] = (key, forward(beam, i) == forward(key, low))
    reverse = {"START": "END", "MIDDLE": "MIDDLE", "END": "START"}
    proposed = {}
    for row in design["beams"]:
        beam, zone = row["beam"], row["zone"]
        item = original[BASE + row["segments"][0]]
        key, order = source.get(beam, (beam, True))
        option = options.get((key, zone if order else reverse[zone]), {})
        if beam in source:
            require(option.get("depth_mm") == "1200", "missing source ties")
        proposed[beam, zone] = _upgrade(item, 1200 if beam in source else 1000, option)
        proposed[beam, zone]["stub_mm"] = stubs.get((beam, zone))
    require(len(proposed) == 1750, "overlapping zones")
    for (beam, _), item in proposed.items():
        quarter = (
            max(rc.Face(*proposed[beam, z]["top"]).area for z in ("START", "END")) / 4
        )
        require(
            min(rc.Face(*item[k]).area for k in ("top", "bottom")) >= quarter,
            "continuity",
        )
    return proposed, by_name


def _axial(center, bounds):
    axial = center[..., 0]
    radius = bounds[..., 0]
    return np.maximum(0, (axial + radius).max(axis=-1)), np.maximum(
        0, (radius - axial).max(axis=-1)
    )


def _capacity(curve, axial, radius):
    """Minimum of a piecewise linear capacity over the entire axial interval."""
    low = axial - radius
    high = axial + radius
    result = np.minimum(rc.moment_capacity(curve, low), rc.moment_capacity(curve, high))
    xs, ys = map(np.asarray, curve)
    inside = np.flatnonzero((xs >= low.min()) & (xs <= high.max()))
    for i in inside:
        result = np.where(
            (low <= xs[i]) & (xs[i] <= high), np.minimum(result, ys[i]), result
        )
    return result


def _beam(row, span, frames, indices, center, bounds):
    """V and T at the two ends, N/My and T at the existing design face stations."""
    n = center.shape[0]
    data = center[:, indices]
    radius = bounds[:, indices]
    shear = np.hypot(*(np.abs(data[..., i]) + radius[..., i] for i in (1, 2)))
    torque = np.abs(data[..., 3]) + radius[..., 3]
    ties = utilization(row, shear, torque).reshape(n, -1).max(axis=1)
    stations = []
    for k in row["segments"]:
        length = frames[k]["length"]
        i, j = span["half_width_m"]
        lo = min(1, (i or 0) / length) if k == span["segments"][0] else 0
        hi = max(0, 1 - (j or 0) / length) if k == span["segments"][-1] else 1
        stations.append((lo, hi))
    at = np.array(stations)[None, :, :, None]

    def interpolate(values):
        return (values[:, :, :1] * (1 - at) + values[:, :, 1:] * at).reshape(n, -1, 6)

    f, e = interpolate(data), interpolate(radius)
    width, depth = row["width_mm"], row["depth_mm"]
    top, bottom = (rc.Face(*row[key]) for key in ("top", "bottom"))
    extra = rc.torsion_moment(abs(f[..., 3]) + e[..., 3], width, depth)
    bending = np.zeros(n)
    for a, b, direction in ((top, bottom, 1), (bottom, top, -1)):
        strength = rc.beam_curve(width, depth, a, b, EDGE, row["fck_MPa"], rd.FY)
        cap = _capacity(strength, -f[..., 0], e[..., 0])
        demand = np.maximum(direction * f[..., 4] + e[..., 4] + extra, 0.0)
        bending = np.maximum(bending, rc.use(demand, cap).max(axis=1))
    return bending, ties


def _alternative(row, span):
    """Trial cage on the ten deeper tracks. Preserve larger existing area."""
    end = span["half_width_m"]
    roof = isclose(row["z_m"], 95)
    zone = row["zone"]
    if zone == "MIDDLE":
        target = (4, 25.0, 1) if roof else (6, 25.0, 1)
    elif end[0 if zone == "START" else 1]:
        target = (6, 25.0, 1) if roof else (8, 32.0, 2)
    else:
        target = (7, 25.0, 1) if roof else (10, 32.0, 2)
    width = row["width_mm"]
    floor = max(rc.Face(*v).area for v in (target, row["top"], row["bottom"]))
    candidate = next(
        (
            a
            for a in rc.beam_faces(width, EDGE)
            if a.area >= floor and a.diameter == target[1]
        ),
        None,
    )
    require(candidate is not None, "no symmetric face fits")
    result = [candidate.count, candidate.diameter, candidate.layers]
    return _upgrade(
        dict(row, top=result, bottom=result),
        1200,
        {"db_mm": 12, "legs": 6, "pitch_mm": 75},
    )


def _trial_sway(rows, span, places, groups, center):
    """Extension of rd.design_beams for a capacity-shear sensitivity only."""
    ends = []
    for key in ("START", "END"):
        r = rows[key]
        face = rc.Face(*r["top"])
        curve = rc.beam_curve(
            r["width_mm"], r["depth_mm"], face, face, EDGE, r["fck_MPa"], rd.FY
        )
        ends.append(float(rc.moment_capacity(curve, 0)))
    minimum = 0.25 * max(rc.Face(*rows[k]["top"]).area for k in ("START", "END"))
    require(rc.Face(*rows["MIDDLE"]["top"]).area >= minimum, "revised continuity")
    # Project geometrical deduction from p28_detailing.clear_spans. A wall at
    # one end gives 300 mm. The 625 mm column allowance applies at the other.
    clear = (
        span["end_m"] - span["start_m"] - sum(h or 0.3 for h in span["half_width_m"])
    )
    require(isclose(clear, 5.075), "recheck end assumptions")
    plastic = rc.OVERSTRENGTH * sum(ends) / clear
    ids = [places[BASE + k] for k in span["segments"]]
    gravity = center[
        [groups[k].start for k in ("gravity", "ULS_gravity", "MRSM_ULS_bound")]
    ][:, ids]
    turn = (gravity[:, -1, 1, 4] - gravity[:, 0, 0, 4]) / (
        span["end_m"] - span["start_m"]
    )
    return {
        zone: plastic
        + np.abs(
            gravity[..., 2][:, [span["segments"].index(i) for i in row["segments"]]]
            - turn[:, None, None]
        ).max()
        for zone, row in rows.items()
    }


def _stub(base, proposed):
    """Keep the run mass unchanged. State the extension needed by the proposal."""
    old = base["stub_mm"]
    if not old:
        return "", "", 0.0
    plan = source_hook(1250, proposed["top"], proposed["bottom"])
    require(plan["projection_ok"], "projection infeasible")
    new = plan["extension_mm"]
    return old, new, max(0, new - old) * 0.001 * 0.48 * 1.2 * 25


def _transfer(name, p, trial, steel, spans, places, groups, labels, center, bounds):
    out = []
    for beam in trial["beams"]:
        span = spans[beam]
        zones = {
            z: _alternative(steel[beam, z], span) for z in ("START", "MIDDLE", "END")
        }
        sway = _trial_sway(zones, span, places, groups, center)
        for zone, r in zones.items():
            indices = [places[BASE + k] for k in r["segments"]]
            flex, shear = _beam(r, span, p["frames"], indices, center, bounds)
            torque = np.abs(center[..., 3][:, indices]) + bounds[..., 3][:, indices]
            envelope = max(
                torque[s].max() for g, s in groups.items() if g != "IS_INITIAL"
            )
            old, new, extra = _stub(steel[beam, zone], r)
            line = {
                "layout": name,
                "beam": beam,
                "run_stub_mm": old,
                "trial_stub_mm": new,
                "unmodelled_stub_kN": extra,
                "zone": zone,
                "level": round(r["z_m"] / 3.8),
                "width_mm": 480,
                "depth_mm": 1200,
                "each_face": r["top"],
                "side": list(rc.side_bars(480, 1200)),
                **r["hoops"],
                "sway_proxy_kN": sway[zone],
                "T_box_kNm": envelope,
                "sway_proxy_use": float(utilization(r, sway[zone], envelope)),
                "release": "OPEN",
            }
            for g, s in groups.items():
                line[g + "_NMT"] = float(flex[s].max())
                line[g + "_VT"] = float(shear[s].max())
                line[g + "_case"] = labels[s][
                    int(np.maximum(flex[s], shear[s]).argmax())
                ]
            out.append(line)
    return out


def _report(
    name, p, trial, steel, spans, bars, groups, labels, center, bounds, signature
):
    sec = section("CHS35")
    places = {tag: i for i, tag in enumerate(bars)}
    beams = []
    braces = []
    for (beam, zone), r in steel.items():
        indices = [places[BASE + k] for k in r["segments"]]
        flex, shear = _beam(r, spans[beam], p["frames"], indices, center, bounds)
        line = dict(
            layout=name,
            beam=beam,
            zone=zone,
            level=round(r["z_m"] / 3.8),
            tags=" ".join(str(k + BASE) for k in r["segments"]),
            depth_mm=r["depth_mm"],
            top=r["top"],
            bottom=r["bottom"],
            side=list(rc.side_bars(r["width_mm"], r["depth_mm"])),
            added_bars=r["added_bars"],
            **r["hoops"],
        )
        for g, s in groups.items():
            worst = np.maximum(flex[s], shear[s])
            line[g + "_NMT"] = float(flex[s].max())
            line[g + "_VT"] = float(shear[s].max())
            line[g + "_case"] = labels[s][int(worst.argmax())]
        beams.append(line)
    for tag, f in bars.items():
        if f["category"] != "BRACE":
            continue
        require(
            f["hinged_brace"]
            and f["release_i"]
            and f["release_j"]
            and isclose(1e3 * f["length"], leg.L_MM),
            "CHS length or release",
        )
        at = places[tag]
        tension, compression = _axial(center[:, at], bounds[:, at])
        line = {
            "layout": name,
            "brace": f["object"],
            "tag": tag,
            "section": sec["section"],
        }
        for code in ("IS", "AISC"):
            for kind in ("tension", "compression"):
                key = code + "_" + kind + "_kN"
                line[key] = sec[key]
        line["K1_slenderness"] = sec["KL_r"]
        line["plain_CJP_F2_use"] = sec["plain_CJP_F2_use"]
        for g, s in groups.items():
            line[g + "_T_kN"] = float(tension[s].max())
            line[g + "_C_kN"] = float(compression[s].max())
            ratios = []
            for code in ("IS", "AISC"):
                use = np.maximum(
                    tension[s] / sec[code + "_tension_kN"],
                    compression[s] / sec[code + "_compression_kN"],
                )
                line[g + "_" + code] = float(use.max())
                ratios.append(use)
            line[g + "_case"] = labels[s][int(np.maximum(*ratios).argmax())]
        braces.append(line)
    require(
        len(braces) == trial["steel"]
        and sum(len(r["tags"].split()) for r in beams) == 3300,
        "response coverage",
    )
    transfer = _transfer(
        name, p, trial, steel, spans, places, groups, labels, center, bounds
    )
    revised = transfer + [r for r in beams if r["depth_mm"] != 1200]
    require(len(revised) == len(beams), "trial coverage")
    summary = []
    for g, s in groups.items():
        row = {
            "layout": name,
            "stage": g,
            "records": len(labels[s]),
            "levels": " ".join(map(str, trial["levels"])),
            "beams": len(spans),
            "deep": len(trial["beams"]),
            "zones": len(beams),
            "extra_bar_zones": sum(bool(b["added_bars"]) for b in beams),
            "steel": len(braces),
            "model": signature,
            "scope": "PRELOAD + UNSIGNED CQC BOX"
            if g.startswith("MRSM")
            else {
                "ESM_ULS": "SIGNED STATIC COMPARISON",
                "IS_INITIAL": "P-DELTA SENSITIVITY ONLY",
                "ESM_SLS": "SERVICE STRENGTH SCREEN",
            }.get(g, "SIGNED STATIC"),
            "release": "OPEN",
        }
        for kind, table, keys in (
            ("beam", beams, ("NMT", "VT")),
            ("brace", braces, ("IS", "AISC")),
        ):

            def peak(r, g=g, keys=keys):
                return max(r[g + "_" + k] for k in keys)

            row[kind + "_flags"] = sum(peak(r) > 1 for r in table)
            row[kind + "_members_flagged"] = len(
                {r[kind] for r in table if peak(r) > 1}
            )
            for key in keys:
                values = [r[g + "_" + key] for r in table]
                row[key + "_peak"] = max(values, default="")
                row[key + "_flags"] = sum(v > 1 for v in values)
            worst = max(table, key=peak, default={})
            row[kind + "_worst"] = worst.get(kind, "")
            row[kind + "_case"] = worst.get(g + "_case", "")
        proposal = [max(r[g + "_NMT"], r[g + "_VT"]) for r in revised]
        row.update(
            proposal_peak=max(proposal),
            proposal_flags=sum(v > 1 for v in proposal),
            transfer_sway_proxy=max(r["sway_proxy_use"] for r in transfer),
        )
        row["stub_shortfalls"] = sum(r["unmodelled_stub_kN"] > 0 for r in transfer)
        row["stub_extra_kN"] = sum(r["unmodelled_stub_kN"] for r in transfer)
        summary.append(row)
    return beams, braces, summary, transfer


def _options(name, braces, groups, weight):
    """Axial resistance only. Use one force record across nominal thickness options."""
    if not braces:
        return []
    base_area, i35, _, _ = move.geometry("BRACE")
    options = []
    for t in (35, 38, 40):
        key = f"CHS{t}"
        strength = section(key)
        d, wall = SECTIONS[key]
        require(d == 323.9 and wall == t, "wrong CHS series")
        area = strength["area_mm2"] * 1e-6
        inertia = np.pi * (d**4 - (d - 2 * t) ** 4) / 64e12
        for group in groups:
            row = {
                "layout": name,
                "stage": group,
                "section": strength["section"],
                "t_mm": t,
                "steel": len(braces),
                "added_kN": 0
                if t == 35
                else len(braces) * leg.L_MM / 1000 * weight * (area - base_area),
                "area_change_pct": 0 if t == 35 else 100 * (area / base_area - 1),
                "I_change_pct": 0 if t == 35 else 100 * (inertia / i35 - 1),
            }
            for code in ("IS", "AISC"):
                uses = [
                    max(
                        b[group + "_T_kN"] / strength[code + "_tension_kN"],
                        b[group + "_C_kN"] / strength[code + "_compression_kN"],
                    )
                    for b in braces
                ]
                row[code + "_peak"] = max(uses)
                row[code + "_flags"] = sum(v > 1 for v in uses)
            row.update(
                plain_CJP_F2_use=strength["plain_CJP_F2_use"],
                basis="RUN 35" if t == 35 else "FIXED 35 DEMAND ONLY",
                availability="ASSUMED - VERIFY PRODUCT AND GRADE",
                release="OPEN",
            )
            options.append(row)
    return options


def layout(root, run, out, name):
    """Recheck a completed, hash-matched direct solve without starting OpenSees. [REF docs/source/components/nbc105/p28_move_members.py.md]"""
    root = Path(root)
    folder = Path(run) / name
    target = Path(out) / name
    case, design, meta = schedule(root, name)
    p = case.payload
    trial, checked, batch, cases, signature = _receipt(root, folder, meta, p)
    steel, spans = _steel(root, p, design, trial)
    actions = _actions(batch, name, p, trial, checked, cases)
    beams, braces, summary, transfer = _report(
        name, p, trial, steel, spans, *actions, signature
    )
    save(target / "Beams.csv", beams)
    save(target / "Transfer.csv", transfer)
    if braces:
        save(target / "CHS.csv", braces)
        units = {
            f["properties"]["weight"]
            for f in actions[0].values()
            if f["category"] == "BRACE"
        }
        require(len(units) == 1 and min(units) > 0, "brace unit weight")
        save(
            target / "CHS_options.csv", _options(name, braces, actions[1], units.pop())
        )
    else:
        with (target / "CHS.csv").open("w", encoding="utf8", newline="") as file:
            csv.writer(file).writerow(("layout", "brace", "tag", "section"))
    save(target / "Summary.csv", summary)
    move.compress(target)
    return summary


def build(root, run, out, names=NAMES):
    """Each layout is independent. Avoid implying all seven were reviewed for a partial run. [REF docs/source/components/nbc105/p28_move_members.py.md]"""
    names = tuple(names)
    require(
        names and len(set(names)) == len(names) and set(names) <= set(NAMES),
        "invalid layout list",
    )
    result = [r for name in names for r in layout(root, run, out, name)]
    require(len({r["levels"] for r in result}) == 1, "mixed level trials")
    options = [
        r
        for name in names
        if any(s["layout"] == name and s["steel"] for s in result)
        for r in rows(Path(out) / name / "CHS_options.csv")
    ]
    if options:
        save(Path(out) / "CHS_options.csv", options)
    save(Path(out) / "Summary.csv", result)
    return result
