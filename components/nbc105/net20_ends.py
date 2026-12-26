"""Beam embedment checks from recorded CHS forces on the NET20 study only.
[REF docs/validation/NET20_ENDS.md]
"""

from collections import defaultdict
from functools import lru_cache
from itertools import product
from math import ceil, hypot, isclose, sqrt
from pathlib import Path
import argparse
import json

import numpy as np

from components.nbc105 import brace_end as be
from components.nbc105 import chs457_beam_bars as bars
from components.nbc105 import chs406, chs406_ends, chs457_net, chs457_transfer as concrete
from components.nbc105 import p28_move_members as members
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file

TUBE = (406.4, 20.0)
BASE = "310 studs"
SHIFT = "336 studs, revised positions"
LENGTH = hypot(be.RUN, be.RISE)
C, S = be.RUN / LENGTH, be.RISE / LENGTH


def _targets():
    # Preserve the distinction between resistance targets and analysis demand.
    pull, push = be.connection_force(TUBE), be.expected_compression(TUBE)
    return {"Pair": (pull, -push), "Residual": (pull, -0.3 * push), "One": (pull, 0)}


def _transfer(left, right, lower):
    """Actions on concrete. Local x along bay, z up, positive M = x V − z H."""
    h, v = C * (left - right), S * (left + right)
    if not lower:
        h, v = -h, -v
    moment = -be.ARM_MM * h / 1000
    if lower:
        # If one plate is asked to collect both feet, they are 6 m apart.
        # Transferring each force to midspan without this term is unsafe.
        moment -= be.RUN * S * (left - right)
    return h, v, moment


@lru_cache(None)
def _geometry(detail):
    # All geometric input is in mm. No added steel inserted in the solver.
    require(detail in (BASE, SHIFT), "unknown brace plate")
    if detail == BASE:
        length, depth, pitch = be.EMBEDDED
        nx, z = 31, (-250, -125, 0, 125, 250)
    else:
        length, depth, pitch = 4250, 660, 150
        nx, z = 28, (-228, -116, -40, 40, 116, 228)
    x = [(i - (nx - 1) / 2) * pitch for i in range(nx)]
    diameter, hef = be.stud.STEM, concrete.HEF
    min_pitch = min(pitch, min(np.diff(z)))
    require(min_pitch >= 4 * diameter and max(pitch, max(np.diff(z))) <= 32 * diameter
            and length / 2 - x[-1] >= be.EDGE_MM and depth / 2 - z[-1] >= be.EDGE_MM,
            "stud pitch or edge")
    # Maximum achievable distance to a 75 mm periodic inner hoop leg, for any phase.
    residues = sorted({p % 75 for p in x})
    largest = max(np.diff(residues + [75 + residues[0]]))
    link_gap = (largest - diameter - 12) / 2
    # Independent cracked 5,000 psi reference, no M45-to-cylinder conversion.
    # ACI 318-25 17.6.2 and 17.7.3. Assume both faces independent and
    # zero eccentricity. Do not increase the projected prism beyond beam depth.
    prism = (2 * x[-1] + 3 * hef) * min(1000, 2 * z[-1] + 3 * hef)
    nb = concrete._concrete(31, 5, 125, concrete.PSI)["Nb_kN"]
    pryout = 2 * .75 * 2 * .95 * nb * prism / (9 * hef**2)
    # 17.7.2.1b and 17.7.2.1.4. Favourable redistribution to farthest row.
    # 17.7.2.2.1b bounds both ordinary and welded basic strengths above.
    ca, leaf = 500 + z[-1], (480 - be.GUSSET) / 2
    edge_area = (2 * x[-1] + 3 * ca) * min(1.5 * ca, leaf)
    vb = 9 * sqrt(concrete.PSI) * (ca / concrete.INCH)**1.5 * concrete.KIP / 1000
    edge = (2 * .75 * .95 * vb * edge_area / (4.5 * ca**2)
            * max(1, sqrt(1.5 * ca / leaf)))
    return dict(
        detail=detail, length_mm=length, depth_mm=depth, stud_count=2 * nx * len(z),
        pitch_mm=pitch, z_offsets_mm=" / ".join(map(str, z)), min_pitch_mm=min_pitch,
        x_max_mm=x[-1], z_max_mm=z[-1], max_link_gap_mm=link_gap,
        max_head_link_gap_mm=(largest - be.stud.HEAD - 12) / 2,
        polar_mm2=2 * sum(i*i + j*j for i in x for j in z),
        pryout_upper_kN=pryout, edge_upper_kN=edge, reference_psi=concrete.PSI,
        plate_weight_kN=length * depth * be.GUSSET * 76.972865 / 1e9,
    )


def _stud_peak(detail, h, v, m):
    # Convex norm over the rectangular group reaches its maximum at a corner.
    g = _geometry(detail)
    rot = abs(m) * 1000 / g["polar_mm2"]
    return hypot(abs(h) / g["stud_count"] + rot * g["z_max_mm"],
                 abs(v) / g["stud_count"] + rot * g["x_max_mm"])


def _pairs(means, bounds, modal):
    # Modal bounds have no common sign. Include all four independent corners.
    for (a, b), (da, db) in zip(means, bounds, strict=True):
        for i, j in (product((-1, 1), repeat=2) if modal else ((0, 0),)):
            yield a + i * da, b + j * db


def _recorded(folder, files, tags, basis, cases):
    """Recover the two signed leg actions before enveloping an apex."""
    def read(key, modal=False):
        name = key + ("_elements.npz" if modal else "_domain.npz")
        require(sha256_file(folder / name) == files[name], "changed brace recorder")
        with np.load(folder / name, allow_pickle=False) as data:
            ids, sizes = data["tags"], data["sizes"]
            lookup = dict(zip(ids, range(len(ids))))
            seq = [lookup[t] for t in tags]
            require(len(lookup) == len(ids) and all(sizes[seq] == 12), "brace channels")
            offsets = (sizes.cumsum() - sizes)[seq, None]
            values = data["global_end_forces"][offsets + np.arange(12)]
        forces = members._section(values, basis, modal)
        require(np.isfinite(forces).all() and
                np.allclose(forces[:, 0, 0], forces[:, 1, 0], atol=1e-6),
                "unbalanced axial channels")
        return forces[:, 0, 0]

    for action, keys in cases.items():
        modal = action.endswith("_bound")
        if modal:
            preload = read(keys[0][:3] + "_preload")
        means, bounds = [], []
        for key in keys:
            values = read(key, modal)
            means.append(preload if modal else values)
            bounds.append(values if modal else np.zeros_like(values))
        yield action, keys, np.stack(means), np.stack(bounds)


def _route(n, layout, study, braces):
    run = study / "Run" / n
    require(layout["manifest"] == sha256_file(run / "Verified.json"), "receipt")
    files = json.loads((run / "Verified.json").read_bytes())
    for name in ("complete.json", "Trial.json"):
        require(sha256_file(run / name) == files[name], "changed solve")
    trial = json.loads((run / "Trial.json").read_bytes())
    result = json.loads((run / "complete.json").read_bytes())
    path = study.parent / chs406.SOURCE20 / n / "OpenSees_Complete_Model_Data_V118.json"
    require(result["layout"] == trial["layout"] == n and result["stage"] == "all"
            and layout["model"] == sha256_file(path) == trial["comparison_sha256"]
            and tuple(trial["section_mm"]) == TUBE
            and trial["wall_trial"] == chs457_net.wall_card(45)
            and int(layout["steel"]) == len(braces) == len(trial["changes"])
            and (not braces) == (n in {"M0", "M2"})
            and int(layout["supports"]) == 32, "wrong net study")
    p = json.loads(path.read_bytes())
    frames = {f["object"]: f for f in p["frames"] if f["category"] == "BRACE"}
    # FVD legs also use category BRACE in the common geometry.
    require(len(frames) == len(braces) + int(layout["dampers"]), "device count")
    if not braces:
        return
    tags, basis, apices = [], [], defaultdict(dict)
    for i, r in enumerate(braces):
        f, leg = frames[r["brace"]], trial["changes"][r["tag"]]
        require(f["object"] == leg["member"] and f["nodes"] == leg["nodes"]
                and tuple(f["properties"]["round_m"]) == chs406.SIZE20
                and isclose(float(r["full_m"]), LENGTH), "brace identity")
        foot, top = [p["nodes"][str(k)] for k in f["nodes"]]
        d = np.subtract(top, foot)
        axis = int(abs(d[1]) > 1e-6)
        require(np.isclose(d[2], be.RISE) and np.isclose(abs(d[axis]), be.RUN)
                and abs(d[1-axis]) < 1e-6 and np.allclose(d / LENGTH, f["basis"][0]),
                "brace plane")
        group = apices[(round(top[2] / be.RISE), top[0], top[1], axis)]
        side = 0 if d[axis] > 0 else 1
        require(side not in group, "duplicate leg")
        group[side] = i
        tags.append(int(r["tag"]))
        basis.append(f["basis"])
    require(len(set(tags)) == len(tags) == 2 * len(apices), "incomplete pair")
    cases = members._cases(result["inputs"])
    for action, keys, g, e in _recorded(run, files, tags, np.array(basis), cases):
        prefix = action.removesuffix("_bound")
        for suffix, v in (("T", e + g), ("C", e - g)):
            recorded = [float(r[f"{prefix}_{suffix}_kN"]) for r in braces]
            require(np.allclose(recorded, np.maximum(0, v.max(axis=0)), rtol=1e-9,
                                atol=1e-6), "brace force mismatch")
        for key, pair in apices.items():
            i, j = pair[0], pair[1]
            choices = list(_pairs(g[:, [i, j]], e[:, [i, j]], action.endswith("_bound")))
            labels = list(keys)
            if action.endswith("_bound"):
                labels = [f"{k} [{a}{b}]" for k in keys for a, b in product("-+", repeat=2)]
            yield key, (braces[i]["brace"], braces[j]["brace"]), action, labels, choices


def _receivers(study):
    ends = rows(study / "BeamBars" / "Ends.csv")
    index = {(r["beam"], r["zone"]): r for r in ends}
    require(len(index) == len(ends), "duplicate receiver")
    return index


def _supports(host, axis, ends):
    reverse = float(host["xy"[axis] + "1_m"]) > float(host["xy"[axis] + "2_m"])
    result, span = {}, 6000
    for i, label in enumerate(("left", "right")):
        r = ends[host["beam"], ("START", "END")[i ^ reverse]]
        width = 600 if r["support"] == "WALL" else int(r["width_mm"])
        require(width in (600, 1100, 1250), "receiver width")
        span -= width / 2
        result[label + "_support"] = r["support"]
        result[label + "_width_mm"] = width
        # Locate 56 links at 75 mm from −2062.5 to +2062.5, then distribute
        # the remaining intervals equally to the first link at each end.
        distance = 3000 - width / 2 - 50 - 2062.5
        count = ceil(distance / 75)
        result[label + "_trial_transition_intervals"] = count
        result[label + "_trial_transition_mm"] = distance / count
        result[label + "_trial_plate_end_gap_mm"] = 3000 - width / 2 - 4250 / 2
    require(isclose(span, float(host["clear_span_mm"])), "support mismatch")
    return result


def _feet(labels, choices):
    result = {}
    for i, side in enumerate(("left", "right")):
        key, forces = max(zip(labels, choices, strict=True), key=lambda x: abs(x[1][i]))
        n = forces[i]
        result[side + "_leg_case"] = key
        result[side + "_leg_N_kN"] = n
        result[side + "_foot_H_kN"] = n * C * (1 - 2 * i)
        result[side + "_foot_V_kN"] = n * S
    return result


def _hosts(study):
    folder = study / "BeamBars"
    marks = {r["mark"]: r for r in rows(folder / "Marks.csv")}
    ends = _receivers(study)
    hosts = {}
    for r in rows(folder / "Members.csv"):
        x, y = [(float(r[k + "1_m"]) + float(r[k + "2_m"])) / 2 for k in ("x", "y")]
        k = int(r["level"]), x, y, int(r["y1_m"] != r["y2_m"])
        require(k not in hosts, "duplicate host beam")
        hosts[k] = dict(r, receivers=_supports(r, k[-1], ends))
    return hosts, marks


def _clearance(r, marks, detail, lower):
    """Projected bar envelopes only. Do not imply the neck clears hoop returns."""
    g = _geometry(detail)
    bars = [marks[r[k]] for k in ("start", "middle", "end") if r[k]]
    require(all(float(b["depth_mm"]) == 1000 and float(b["width_mm"]) == 480
                and float(b["fck_MPa"]) == 45 and float(b["hoop_mm"]) == 12
                and float(b["cover_to_link_mm"]) == 29 for b in bars), "host geometry")
    deepest = max(z + f.diameter / 2 for b in bars for f in chs406_ends._faces(b)
                  for z, area in f.positions(41))
    # Each face must fit on either side of the 40 mm stem. Check a 25 mm
    # working allowance to steel. Final aggregate and bar tolerances are open.
    selected = [bars[0], bars[-1]] if lower else [marks[r["middle"] or r["start"]]]
    width = max(_need(chs406_ends._faces(b)[0 if lower else 1]) for b in selected)
    return dict(
        beam=r["beam"], apex_mark="" if lower else (r["middle"] or r["start"]),
        links=r["link_schedule"], marks="/".join(b["mark"] for b in bars),
        clear_span_mm=float(r["clear_span_mm"]),
        residual_span_mm=float(r["clear_span_mm"]) - g["length_mm"],
        body_gap_mm=(1000 - g["depth_mm"]) / 2 - deepest,
        neck_reserve_mm=(480 - be.GUSSET) / 2 - 41 - 25 - width,
        two_feet_shortfall_mm=(2*g["length_mm"] - float(r["clear_span_mm"])) if lower else "",
    )


def _need(f):
    per_side = ceil(f.count / (2 * f.layers))
    return per_side * f.diameter + (per_side - 1) * max(25, f.diameter)


@lru_cache(None)
def _replacement(top, bottom):
    # Only change the bottom cage in an apex zone. Retain both bending senses.
    available = (480 - be.GUSSET) / 2 - 41 - 25
    before = bars._moments(top, bottom)
    menu = sorted(set(bars._menu(False) + bars._menu(True)) | {bottom},
                  key=lambda f: (f.area, f.layers, f.diameter))
    for f in menu:
        # Avoid an odd row requiring an unpaired central bar at the gusset.
        if f.count % (2 * f.layers) or f.area < bottom.area or _need(f) > available:
            continue
        rho = f.area / (480 * bars.rc.effective_depth(1000, f, 41))
        if not bars.rc.beam_minimum_ratio(45, 500) <= rho <= bars.rc.BEAM_MAX_RATIO:
            continue
        gap = (1000 - _geometry(SHIFT)["depth_mm"]) / 2 - max(
            z + face.diameter / 2 for face in (top, f) for z, _ in face.positions(41)
        )
        if gap < 0:
            continue
        after = bars._moments(top, f)
        if all(a + 1e-7 >= b for a, b in zip(after, before, strict=True)):
            return f, gap, available - _need(f), before, after
    return None


def _apex_bars(details, marks):
    unique = {}
    for r in details:
        if r["end"] == "apex" and r["detail"] == SHIFT:
            unique[r["layout"], r["beam"]] = r
    for (layout, beam), r in unique.items():
        mark = r["apex_mark"]
        top, bottom = chs406_ends._faces(marks[mark])
        option = _replacement(top, bottom)
        if option:
            f, gap, reserve, before, after = option
        else:
            f, gap, reserve = None, "", ""
            before, after = bars._moments(top, bottom), ("", "")
        yield dict(
            layout=layout, beam=beam, level=r["level"], mark=mark,
            original_bottom=marks[mark]["bottom"],
            trial_bottom=f"{f.count} × {f.diameter:g} in {f.layers} layer(s)" if f else "NONE",
            original_mm2=bottom.area, trial_mm2=f.area if f else "",
            original_hog_kNm=before[0], trial_hog_kNm=after[0],
            original_sag_kNm=before[1], trial_sag_kNm=after[1],
            original_neck_reserve_mm=r["neck_reserve_mm"], trial_neck_reserve_mm=reserve,
            trial_body_gap_mm=gap, trial_straight_Ld_mm=36 * f.diameter if f else "",
            release="OPEN",
        )


@lru_cache(None)
def _stations(detail):
    g = _geometry(detail)
    nx = int(2 * g["x_max_mm"] / g["pitch_mm"]) + 1
    return (np.linspace(-g["x_max_mm"], g["x_max_mm"], nx),
            np.array([float(z) for z in g["z_offsets_mm"].split("/")]))


def _ties(cases, detail):
    # Reinforcement quantity screen only. ACI CODE-318-25 §17.5.2.1.2–5.
    # Resolve the local elastic demands before summing. Do not cancel opposite
    # signs or sum absolute brace envelopes. One face, one station, each sense.
    g = _geometry(detail)
    x, z = _stations(detail)
    rot = np.array([r["M_kNm"] for r in cases])[:, None] * 1000 / g["polar_mm2"]
    h = np.array([r["H_kN"] for r in cases])[:, None] / g["stud_count"] - rot * z
    v = np.array([r["V_kN"] for r in cases])[:, None] / g["stud_count"] + rot * x
    n_z, n_x = len(z), len(x)
    # Two parallel, fully developed US No. 5 Gr 60 legs, 0.31 in² each.
    # No credit for the four existing hoop legs. Both load reversals matter.
    cap = .90 * 2 * .31 * 60 * concrete.KIP
    req_h = np.maximum(h, 0).sum(axis=1)
    req_h = np.maximum(req_h, np.maximum(-h, 0).sum(axis=1))
    req_v = np.abs(v).max(axis=1) * n_z
    # Distinct AISC I8.3a(a) alternative with the same 25% sensitivity.
    # A station quantity cannot substantiate development at each anchor.
    aisc_cap = .65 * .75 * 2 * .31 * 60 * concrete.KIP
    return dict(
        stations_per_face=n_x, hairpin_kN=cap,
        aisc_hairpin_kN=aisc_cap,
        aisc_H_hairpins_per_face_station=ceil(req_h.max()/aisc_cap),
        aisc_V_hairpins_per_face_station=ceil(req_v.max()/aisc_cap),
        station_H_kN=req_h.max(), station_V_kN=req_v.max(),
        H_hairpins_per_face_station=ceil(req_h.max()/cap),
        V_hairpins_per_face_station=ceil(req_v.max()/cap),
    )


def _check(detail, lower, labels, choices):
    g = _geometry(detail)
    cases = []
    for label, (left, right) in zip(labels, choices, strict=True):
        h, v, m = _transfer(left, right, lower)
        peak = _stud_peak(detail, h, v, m)
        cases.append(dict(
            case=label, left_kN=left, right_kN=right, H_kN=h, V_kN=v, M_kNm=m,
            peak_stud_kN=peak, stud_use=peak / be.stud.V,
            pryout_use=hypot(h, v) / g["pryout_upper_kN"],
            edge_use=max(abs(v), abs(h)/2) / g["edge_upper_kN"],
            far_row_steel_use=hypot(h, v) / (2 * len(_stations(detail)[0]) * be.stud.V),
        ))
    # Do not report the steel-governing forces against another limit state.
    result = dict(max(cases, key=lambda r: r["stud_use"]))
    for mode in ("pryout", "edge", "far_row_steel"):
        case = max(cases, key=lambda r: r[mode + "_use"])
        for k in ("case", "H_kN", "V_kN"):
            result[mode + "_" + k] = case[k]
        result[mode + "_use"] = case[mode + "_use"]
    result.update(_ties(cases, detail))
    return result


def _detail(n, layout, study, braces, hosts, marks):
    seen = set()
    for key, legs, action, labels, choices in _route(n, layout, study, braces):
        level, x, y, axis = key
        actions = [(action, labels, choices)]
        if key not in seen:
            seen.add(key)
            targets = _targets()
            targets.update({f"{k} mirrored": (b, a) for k, (a, b) in targets.items()})
            actions.append(("AnnexB_sensitivity", targets, targets.values()))
        for lower, detail in product((False, True), (BASE, SHIFT)):
            host = hosts[level - lower, x, y, axis]
            geometry = _clearance(host, marks, detail, lower)
            geometry.update(host["receivers"])
            for name, names, pairs in actions:
                yield dict(layout=n, action=name, detail=detail,
                           end="feet collector trial" if lower else "apex",
                           level=level - lower, x_m=x, y_m=y, axis="XY"[axis],
                           left=legs[0], right=legs[1], **geometry,
                           **_check(detail, lower, names, pairs),
                           **_feet(names, pairs), release="OPEN")


def _summary(n, details):
    grouped = defaultdict(list)
    for r in details:
        grouped[r["action"], r["end"], r["detail"]].append(r)
    if not grouped:
        grouped["N/A", "No CHS", "N/A"] = []
    for (action, end, detail), group in grouped.items():
        record = dict(layout=n, action=action, end=end, detail=detail, bays=len(group),
                      release="OPEN" if group else "N/A")
        for mode in ("stud_use", "pryout_use", "edge_use", "far_row_steel_use"):
            row = max(group, key=lambda r: r[mode], default={})
            record[mode] = row.get(mode, "")
            record[mode + "_beam"] = row.get("beam", "")
        for key in ("body_gap_mm", "neck_reserve_mm", "residual_span_mm"):
            record[key] = min((r[key] for r in group), default="")
        yield record


def build(study):
    """Write independent brace receiver checks. [REF docs/validation/NET20_ENDS.md]"""
    study = Path(study)
    layouts = rows(study / "Forces" / "Layouts.csv")
    braces = rows(study / "Forces" / "Braces.csv")
    require(sorted(r["layout"] for r in layouts) == sorted(NAMES)
            and all(r["layout"] in NAMES for r in braces), "layout coverage")
    hosts, marks = _hosts(study)
    details, summary = [], []
    for layout in layouts:
        n = layout["layout"]
        active = [b for b in braces if b["layout"] == n]
        block = list(_detail(n, layout, study, active, hosts, marks))
        require(bool(block) == bool(active), "missing brace results")
        details.extend(block)
        summary.extend(_summary(n, block))
    dest = study / "BraceEnds"
    save(dest / "Geometry.csv", [_geometry(BASE), _geometry(SHIFT)])
    save(dest / "Steel.csv", be.tube_end(TUBE))
    save(dest / "ApexBars.csv", list(_apex_bars(details, marks)))
    save(dest / "Details.csv", details)
    save(dest / "Summary.csv", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    print(len(build(parser.parse_args().study)), "receiver summaries")
