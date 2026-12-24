"""Design the reinforcement of every member from the saved NBC 105 strength combinations.

[REF NBC105-2025 §3.6 and Annex A §§4.1-4.4, 5.1-5.7, printed pp.60-80]
[REF IS 456:2000 §§38-41 for the section strength that Annex A §5.4 asks for]
[REF docs/source/components/nbc105/reinforcement_design.py.md]

Input: N, V, M and T of the combination stage (gravity and MRSM; ESM on request). Output: bars and hoops of each
beam zone, column, wall pier storey and coupling beam, joint and strong-column checks, brace use, tables, figures and
one JSON file that the nonlinear model can read. It is a calculated design, not the project drawings, and needs an
engineer's review before any other use.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import time

import numpy as np

from components.inputs.output_contract import atomic_json, write_table
from components.nbc105 import rc_section_design as rc
from components.nbc105.annex_a_rc_detailing import (
    coupling_beam_diagonal_required, rc_wall_boundary_length_mm, rc_wall_construction_joint, rc_wall_shear_design)

STATE = "REINFORCEMENT_DESIGN"
DESIGN = "Reinforcement_Design.json"
SCOPE = "CALCULATED_FROM_NBC105_COMBINATIONS_NOT_PROJECT_DRAWINGS"
FY = 500.                                 # user-confirmed Fe500, as in lintel_beam_hinge
COVER = dict(BEAM=25., COLUMN=40.)        # clear cover to the hoop, from the section templates
HOOP_ALLOWANCE = 16.                      # hoop size assumed when the bar position is set
# Horizontal wall bars are sized for this many times the analysis shear, up to the NBC stress limit. A wall that stays strong in
# bending takes more shear in an earthquake than the reduced ULS forces show. NBC 105:2025 has no such factor. 3 is the upper
# limit of Ve = Omega_v x omega_v x Vu in ACI 318-19 Eq. 18.10.3.1. It only adds steel, and 1 gives the NBC minimum.
WALL_SHEAR_FACTOR = 3.
IS_SHEAR, WALL_SCREEN = "IS_16700_8_5_8_SHEAR", "SHEAR_STRESS_ABOVE_WALL_LIMIT"   # comparisons, never a failure
DIAGONAL_DEG = 33.                        # as in lintel_beam_hinge
BRACE_FY, BRACE_GAMMA, BRACE_ALPHA = 345., 1.1, .21   # IS 800:2007 §7.1.2.1, curve a for hot-finished hollow sections
SIGNS3 = np.array([(a, b, c) for a in (1, -1) for b in (1, -1) for c in (1, -1)], dtype=float)


# --- actions -----------------------------------------------------------------------------------------------------

def validate_cuts(keys, *, wall):
    """Require complete, ordered end pairs before reshaping. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    if not keys or len(keys) % 2 or len(set(keys)) != len(keys):
        raise ValueError("Incomplete or repeated member cuts.")
    for a, b in zip(keys[::2], keys[1::2]):
        if wall:
            ends = {"PIER": ("BOTTOM", "TOP"), "COUPLING_BEAM": ("LEFT", "RIGHT")}.get(a[1])
            same = a[:-1] == b[:-1]
        else:
            ends = ("I+", "J-")
            same = a[:-2] == b[:-2] and float(a[-2]) < float(b[-2])
        if not same or (a[-1], b[-1]) != ends:
            raise ValueError(f"Mismatched member or face at {a[0]}.")


def _latest(root, stage, model_sha256, state="LINEAR_FOUNDATION_ULS"):
    """Newest published folder of each strength combination of this exact model."""
    found = {}
    for case in sorted((Path(root) / stage / "RUNS" / state).glob("*")):
        for run in sorted(case.glob("*"), reverse=True):
            card = run / "02_RESULTS" / f"{case.name}.json"
            if card.is_file() and json.loads(card.read_bytes())["model_sha256"] == model_sha256:
                found[case.name] = run / "02_RESULTS"
                break
    return found


def combination_folders(root, model_sha256, *, include_esm=True, source=None, state="ULS"):
    """Folder of every combination used for the design (ULS) or for the serviceability check (SLS).

    ``source`` is a working folder of the combination stage; without it the published runs are used.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.nbc105.linear_foundation_combinations import WALL_ACTIONS

    if source:
        found = {p.name: p for method in ("ESM", "MRSM") for p in (Path(source) / method).glob("*") if p.is_dir()}
        for path in found.values():
            if json.loads(path.with_suffix(".json").read_bytes())["model_sha256"] != model_sha256:
                raise ValueError("The combination folder belongs to another model.")
    else:
        found = {**_latest(root, "03_ESM", model_sha256, f"LINEAR_FOUNDATION_{state}"), **_latest(root, "05_MRSM", model_sha256, f"LINEAR_FOUNDATION_{state}")}
    found = {k: v for k, v in found.items() if k.startswith((f"{state}_GRAVITY", f"MRSM_{state}")) or include_esm and k.startswith(f"ESM_{state}")}
    if state == "ULS" and "ULS_GRAVITY" not in found or not any(k.startswith(f"MRSM_{state}") for k in found):
        raise ValueError(f"Run the NBC load combinations for {state} on this export first (gravity and MRSM).")
    old = [name for name, path in found.items() if not (path / WALL_ACTIONS).is_file()]
    if old:
        raise ValueError(f"{len(old)} saved combinations hold no wall section forces. Run the {state} combinations again.")
    return found


def design_folders(root, model_sha256, *, include_esm=True, source=None):
    """ULS combinations, and the SLS combinations when they are saved. Without them the design covers ULS only.

    The serviceability forces have no ductility reduction (R = 1) and a stiffer model, so they govern some members.
    [REF NBC105-2025 §§2.1.3, 4.2, 5.3.2.2, printed pp. 10, 27, 31]
    """
    found = combination_folders(root, model_sha256, include_esm=include_esm, source=source)
    try:
        return found | combination_folders(root, model_sha256, include_esm=include_esm, state="SLS")
    except ValueError as error:
        print(f"[NOTE] The steel covers ULS only. {error}", flush=True)
        return found


class Actions:
    """Gravity part and earthquake part of every combination pair, for frames and walls.

    A spectrum peak has no sign, so each component of the earthquake part may add or subtract by itself.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """

    def __init__(self, folders):
        from components.nbc105.linear_foundation_combinations import (
            CAPACITY_GRAVITY, MEMBER_ACTIONS, MEMBER_COMPONENTS, MEMBER_ENVELOPES, WALL_ACTIONS)
        from components.nbc105.wall_section_actions import WALL_COMPONENTS

        from components.shared.response_recorders import action_block
        inventory, labels = {}, {}

        def table(path, names, case):
            keys, values = action_block(path, case, names, inventory.get(names))
            if names not in inventory:
                wall = names == WALL_COMPONENTS
                validate_cuts(keys, wall=wall)
                fields = (("member", "kind", "z_low_m", "z_high_m", "length_m", "thickness_m", "material", "cut")
                          if wall else ("object", "tag", "category", "section", "station_m", "cut"))
                labels[names] = [dict(zip(fields, k, strict=True)) for k in keys[::2]]
                inventory[names] = keys
            return labels[names], values.reshape(-1, 2, 6)

        def load(name):
            folder = folders[name]
            member = folder / (MEMBER_ENVELOPES if name.startswith("MRSM") else MEMBER_ACTIONS)
            return table(member, MEMBER_COMPONENTS, name), table(folder / WALL_ACTIONS, WALL_COMPONENTS, name)

        # The serviceability state has no gravity-only combination, so its first earthquake pair gives the member list.
        gravity = "ULS_GRAVITY" in folders
        (self.frames, frame0), (self.walls, wall0) = load("ULS_GRAVITY" if gravity else next(n for n in sorted(folders) if "_POS_" in n))
        self.names, self.signed = ["ULS_GRAVITY"] * gravity, [True] * gravity
        frame, wall = [(frame0, 0 * frame0)] * gravity, [(wall0, 0 * wall0)] * gravity
        for name in sorted(folders):
            if name.startswith("ULS_GRAVITY_"):
                (_, fg), (_, wg) = load(name)
                frame.append((fg, np.zeros_like(fg)))
                wall.append((wg, np.zeros_like(wg)))
                self.names.append(name)
                self.signed.append(True)
                continue
            if name == "ULS_GRAVITY":
                continue
            if "_NEG_" in name and name.replace("_NEG_", "_POS_") in folders:
                continue
            if "_POS_" not in name or name.replace("_POS_", "_NEG_") not in folders:
                raise ValueError(f"Missing signed action pair for {name}.")
            pair = [load(n) for n in (name, name.replace("_POS_", "_NEG_"))]
            for k, store in enumerate((frame, wall)):
                a, b = pair[0][k][1], pair[1][k][1]
                store.append(((a + b) / 2, (a - b) / 2))
            self.names.append(name.replace("_POS_", "_PM_"))
            self.signed.append(name.startswith("ESM"))
        self.frame_g, self.frame_e = (np.array([v[k] for v in frame]) for k in (0, 1))    # case, member, end, component
        self.wall_g, self.wall_e = (np.array([v[k] for v in wall]) for k in (0, 1))
        if gravity:
            _, self.shear_gravity = table(folders["ULS_GRAVITY"] / CAPACITY_GRAVITY, MEMBER_COMPONENTS, "GRAVITY_1.0D_0.5L")

    def sets(self, which, index, components, *, at=None):
        """Every sign combination of the chosen components at both ends: (values, case numbers)."""
        g, e = (self.frame_g, self.frame_e) if which == "frame" else (self.wall_g, self.wall_e)
        g, e = g[:, index][..., components], e[:, index][..., components]
        if at is not None:                               # straight line between the ends; the envelope is convex
            w = np.array([1 - at, at])[None, :, None]
            g, e = (g * w).sum(1, keepdims=True), (e * w).sum(1, keepdims=True)
        signs = SIGNS3[:, :len(components)] if len(components) < 3 else SIGNS3
        signs = np.unique(signs, axis=0)
        same = np.abs(np.abs(signs.sum(1)) - signs.shape[1]) < .5
        out, where = [], []
        for case in range(len(g)):
            s = signs[same] if self.signed[case] else signs
            values = (g[case][:, None, :] + s[None] * e[case][:, None, :]).reshape(-1, signs.shape[1])
            out.append(values)
            where += [case] * len(values)
        return np.concatenate(out), np.array(where)


# --- frames ------------------------------------------------------------------------------------------------------

def _grade(modulus):
    """fck from the exported concrete modulus. [REF IS 456:2000 §6.2.3.1]"""
    return round((modulus / 1e3 / 5000) ** 2, 1)


def _supports(payload):
    """Nodes that hold a beam: column and wall nodes, with the half width of a column."""
    half = {}
    for shell in payload["shells"]:
        if shell["category"] == "SHEAR WALL":
            half.update((n, 0.) for n in shell["nodes"])
    for frame in payload["frames"]:
        if frame["category"] == "COLUMN":
            half.update((n, frame["physical_width_m"] / 2) for n in frame["nodes"])
    return half


def beam_zones(payload):
    """Runs of beam segments between supports, cut into end and middle zones of 2d.

    [REF NBC105-2025 Annex A §4.1.3(f), printed p.63]
    """
    support = _supports(payload)
    beams = defaultdict(list)
    for index, frame in enumerate(payload["frames"]):
        if frame["category"] == "BEAM":
            beams[str(frame["object"])].append(index)
    spans = []
    for name, indices in beams.items():
        indices.sort(key=lambda i: payload["frames"][i]["start"])
        run = []
        for i in indices:
            run.append(i)
            if payload["frames"][i]["nodes"][1] in support or i == indices[-1]:
                spans.append((name, run))
                run = []
    out = []
    for name, run in spans:
        rows = [payload["frames"][i] for i in run]
        start, end = rows[0]["start"], rows[-1]["end"]
        depth = rows[0]["physical_depth_m"]
        reach = 2 * depth
        faces = [support.get(rows[0]["nodes"][0]), support.get(rows[-1]["nodes"][1])]
        kinds = []
        for row in rows:
            middle = (row["start"] + row["end"]) / 2
            kinds.append("START" if faces[0] is not None and middle < start + faces[0] + reach else
                         "END" if faces[1] is not None and middle > end - faces[1] - reach else "MIDDLE")
        out.append(dict(beam=name, segments=run, zones=kinds, start_m=start, end_m=end, half_width_m=faces))
    return out


def zone_actions(payload, actions, place, span, kind):
    """Axial force, hogging moment and torque of one beam zone at its supports' faces: (values, case numbers).

    [REF NBC105-2025 Annex A §4.1.3(f), printed p. 63]
    """
    parts, cases = [], []
    for i, zone in zip(span["segments"], span["zones"]):
        if zone != kind:
            continue
        row, half = payload["frames"][i], span["half_width_m"]
        size = row["end"] - row["start"]
        # Moments are taken at the column face, not at the joint centre.
        low = half[0] if i == span["segments"][0] and half[0] else 0.
        high = size - (half[1] if i == span["segments"][-1] and half[1] else 0.)
        for x in {min(low, size), max(high, 0.)}:
            values, where = actions.sets("frame", place[i], [0, 4, 3], at=x / size)
            parts.append(values)
            cases.append(where)
    return np.concatenate(parts), np.concatenate(cases)


def design_beams(payload, actions, place):
    """Bars and hoops of every beam zone. [REF NBC105-2025 Annex A §4.1, printed pp. 60–64; IS 456 §§38, 40, 41]"""
    edge = COVER["BEAM"] + HOOP_ALLOWANCE
    result = []
    for span in beam_zones(payload):
        rows = [payload["frames"][i] for i in span["segments"]]
        width, depth = 1e3 * rows[0]["physical_width_m"], 1e3 * rows[0]["physical_depth_m"]
        fck, length = _grade(rows[0]["properties"]["E"]), span["end_m"] - span["start_m"]
        clear = length - sum(h or 0. for h in span["half_width_m"])
        data = {}
        for kind in dict.fromkeys(span["zones"]):
            shear, torque, axial = [], [], 0.
            for i, zone in zip(span["segments"], span["zones"]):
                if zone != kind:
                    continue
                at = place[i]
                g, e = actions.frame_g[:, at], actions.frame_e[:, at]
                shear.append((np.abs(g[..., 2]) + np.abs(e[..., 2])).max())
                torque.append((np.abs(g[..., 3]) + np.abs(e[..., 3])).max())
                axial = max(axial, float((np.abs(e[..., 0]) - g[..., 0]).max()))
            values, cases = zone_actions(payload, actions, place, span, kind)
            data[kind] = dict(N=-values[:, 0], M=values[:, 1], T=values[:, 2], case=cases, V=float(max(shear)),
                              Tmax=float(max(torque)), Nmax=axial)
        faces, floor = {}, 0.
        for _ in range(3):
            for kind, d in data.items():
                faces[kind] = rc.select_beam_faces(d["N"], d["M"], d["T"], width=width, depth=depth, edge=edge, fck=fck, fy=FY,
                                                   column_face=kind != "MIDDLE", floor_area=floor)
            need = .25 * max(faces[k][0].area for k in faces if k != "MIDDLE") if set(faces) - {"MIDDLE"} else 0.
            if need <= floor:
                break
            floor = need
        strength = {}
        for kind, (top, bottom, *_rest) in faces.items():
            strength[kind] = [float(rc.moment_capacity(rc.beam_curve(width, depth, a, b, edge, fck, FY), 0.))
                              for a, b in ((top, bottom), (bottom, top))]          # hogging, sagging
        ends = [strength.get("START"), strength.get("END")]
        sway = 0.
        if all(ends):
            sway = rc.OVERSTRENGTH * max(ends[0][1] + ends[1][0], ends[0][0] + ends[1][1]) / clear
        at = [place[i] for i in span["segments"]]
        gravity = actions.shear_gravity[at]
        turn = (gravity[-1, 1, 4] - gravity[0, 0, 4]) / length
        for kind, d in data.items():
            chosen = [k for k, zone in enumerate(span["zones"]) if zone == kind]
            simple = float(np.abs(gravity[chosen][:, :, 2] - turn).max())
            capacity = simple + sway if sway else 0.
            top, bottom, bending, reason = faces[kind]
            hoops = rc.select_beam_hoops(max(d["V"], capacity), d["Tmax"], width=width, depth=depth, edge=edge,
                                         tension=min(top, bottom, key=lambda f: f.area), fck=fck, fy=FY,
                                         hinge=kind != "MIDDLE", smallest_bar=min(top.diameter, bottom.diameter),
                                         tie_centre=COVER["BEAM"] + 6)
            worst = int(np.argmax(np.abs(d["M"])))
            compressed = d["Nmax"] * 1e3 / (width * depth) > .08 * fck
            result.append(dict(
                beam=span["beam"], zone=kind, segments=[span["segments"][k] for k in chosen], width_mm=width, depth_mm=depth,
                fck_MPa=fck, z_m=float(payload["nodes"][str(rows[0]["nodes"][0])][2]), span_m=length,
                case=actions.names[d["case"][worst]], M_kNm=float(d["M"][worst]), M_hogging_kNm=float(d["M"].max()),
                M_sagging_kNm=float(-d["M"].min()), N_compression_kN=float(d["N"].max()), N_tension_kN=float(-d["N"].min()),
                T_kNm=d["Tmax"], V_analysis_kN=d["V"], V_capacity_kN=capacity,
                top=[top.count, top.diameter, top.layers], bottom=[bottom.count, bottom.diameter, bottom.layers], side=list(rc.side_bars(width, depth)),
                Mr_hogging_kNm=strength[kind][0], Mr_sagging_kNm=strength[kind][1], hoops=hoops, bending_use=bending,
                use=max(bending, hoops["use"]),
                reason=";".join(v for v in (reason, hoops["reason"], "COLUMN_RULES_FOR_AXIAL_FORCE" if compressed else "") if v)))
    return result


def _joints(payload, beams):
    """Beam ends at every column node: node -> axis -> side -> strength row."""
    out = defaultdict(lambda: defaultdict(dict))
    columns = {n for f in payload["frames"] if f["category"] == "COLUMN" for n in f["nodes"]}
    for beam in beams:
        if beam["zone"] == "MIDDLE":
            continue
        frame = payload["frames"][beam["segments"][0 if beam["zone"] == "START" else -1]]
        node = frame["nodes"][0 if beam["zone"] == "START" else 1]
        if node in columns:
            direction = np.array(frame["basis"][0]) * (1 if beam["zone"] == "START" else -1)
            axis = int(np.argmax(np.abs(direction[:2])))
            out[node][axis][int(np.sign(direction[axis]))] = beam
    return out


def _beam_sum(sides):
    """Largest beam moment sum at a joint: one side hogs while the other sags."""
    pair = [sides.get(s) for s in (1, -1)]
    value = lambda row, key: row[key] if row else 0.
    return max(value(pair[0], "Mr_hogging_kNm") + value(pair[1], "Mr_sagging_kNm"),
               value(pair[0], "Mr_sagging_kNm") + value(pair[1], "Mr_hogging_kNm"))


def design_columns(payload, actions, place, beams):
    """Cages, hoops, strong-column and joint checks. [REF NBC105-2025 Annex A §§4.2-4.4, printed pp. 64–74; IS 456 §39]"""
    edge = COVER["COLUMN"] + HOOP_ALLOWANCE
    joints = _joints(payload, beams)
    lines = defaultdict(list)
    for index, frame in enumerate(payload["frames"]):
        if frame["category"] == "COLUMN":
            lines[tuple(round(v, 4) for v in payload["nodes"][str(frame["nodes"][0])][:2])].append(index)
    rows, joint_rows = [], []
    for xy, indices in lines.items():
        indices.sort(key=lambda i: payload["frames"][i]["start"] + payload["nodes"][str(payload["frames"][i]["nodes"][0])][2])
        store = []
        for i in indices:
            frame = payload["frames"][i]
            size = 1e3 * frame["physical_width_m"]
            if abs(frame["physical_depth_m"] * 1e3 - size) > 1e-6:
                raise ValueError("Only square columns are designed here.")
            fck = _grade(frame["properties"]["E"])
            values, where = actions.sets("frame", place[i], [0, 4, 5])
            # A longitudinal layout with too few tie positions may pass flexure
            # yet fail the outer link dimension in Annex A §4.3(c). Screen before
            # strength, vertical continuity and joint capacity select a cage.
            g, e = actions.frame_g[:, place[i]], actions.frame_e[:, place[i]]
            analysis = float((np.abs(g[..., 1:3]) + np.abs(e[..., 1:3])).max())
            sides = [s for node in frame["nodes"] for s in joints.get(node, {}).values()]
            capacity = rc.OVERSTRENGTH * max(map(_beam_sum, sides), default=0.) / frame["length"]
            beam_depth = max((s["depth_mm"] for side in sides for s in side.values()), default=0.)
            menu = rc.column_cages(size, edge)
            options = {cage: rc.select_column_hoops(
                max(analysis, capacity), float((-values[:, 0]).min()), size=size, edge=edge, cover=COVER["COLUMN"],
                cage=cage, fck=fck, fy=FY, clear_mm=1e3 * frame["length"] - beam_depth) for cage in menu}
            feasible = tuple(cage for cage in menu if not options[cage]["reason"])
            store.append(dict(index=i, frame=frame, size=size, fck=fck, N=-values[:, 0], My=values[:, 1], Mz=values[:, 2], case=where,
                              menu=feasible or menu, pick=0, options=options, analysis=analysis, capacity=capacity))

        def used(c, k):
            return rc.column_use(c["menu"][k], c["N"], c["My"], c["Mz"], size=c["size"], edge=edge, fck=c["fck"], fy=FY,
                                 height_mm=1e3 * c["frame"]["length"])

        for c in store:
            c["pick"] = next((k for k in range(len(c["menu"])) if used(c, k).max() <= 1), len(c["menu"]) - 1)

        def strength(c):
            quake = c["case"] > 0
            curve = rc.column_curve(c["size"], c["menu"][c["pick"]], edge, c["fck"], FY)
            return float(np.nan_to_num(rc.moment_capacity(curve, c["N"][quake])).min())

        def continuous():
            # Bars may stop going up, never start.
            for below, above in zip(store[-2::-1], store[:0:-1]):
                need = above["menu"][above["pick"]].area
                while below["menu"][below["pick"]].area < need - 1 and below["pick"] < len(below["menu"]) - 1:
                    below["pick"] += 1

        continuous()
        checks = []
        for k, c in enumerate(store):
            node = c["frame"]["nodes"][1]
            above = store[k + 1] if k + 1 < len(store) else None
            for axis, sides in joints.get(node, {}).items():
                need = _beam_sum(sides)
                pair = [c] + ([above] if above else [])
                while above and sum(map(strength, pair)) <= rc.COLUMN_BEAM_RATIO * need:
                    weak = min((p for p in pair if p["pick"] < len(p["menu"]) - 1), key=strength, default=None)
                    if weak is None:
                        break
                    weak["pick"] += 1
                checks.append((k, node, axis, sides, need, above is None))
        continuous()
        for k, c in enumerate(store):
            frame, cage = c["frame"], c["menu"][c["pick"]]
            ratio = used(c, c["pick"])
            worst = int(np.argmax(ratio))
            g, e = actions.frame_g[:, place[c["index"]]], actions.frame_e[:, place[c["index"]]]
            analysis, capacity, hoops = c["analysis"], c["capacity"], c["options"][cage]
            c["hoops"], c["shear"] = hoops, max(analysis, capacity)
            rows.append(dict(
                column=str(frame["object"]), segment=c["index"], x_m=xy[0], y_m=xy[1],
                z_m=float(payload["nodes"][str(frame["nodes"][0])][2]), storey=k + 1, size_mm=c["size"], fck_MPa=c["fck"],
                case=actions.names[c["case"][worst]], N_kN=float(c["N"][worst]), My_kNm=float(c["My"][worst]), Mz_kNm=float(c["Mz"][worst]),
                N_max_kN=float(c["N"].max()), N_min_kN=float(c["N"].min()), V_analysis_kN=analysis, V_capacity_kN=capacity,
                T_kNm=float((np.abs(g[..., 3]) + np.abs(e[..., 3])).max()),
                bars_per_side=cage.per_side, bar_mm=cage.diameter, bars=cage.count, steel_ratio=cage.area / c["size"] ** 2,
                Mr_kNm=strength(c), hoops=hoops, bending_use=float(ratio.max()), use=float(max(ratio.max(), hoops["use"])),
                reason=";".join(v for v in ("SECTION_TOO_SMALL_FOR_BENDING" if ratio.max() > 1 else "", hoops["reason"]) if v)))
        for k, node, axis, sides, need, roof in checks:
            c, above = store[k], store[k + 1] if k + 1 < len(store) else None
            total = strength(c) + (strength(above) if above else 0.)
            faces = sum(len(s) for s in joints[node].values())
            bj, hc = min(max(s["width_mm"] for s in sides.values()), c["size"]), c["size"]
            shear_strength = {4: 1.5, 3: 1.2}.get(faces, 1.) * bj * hc * math.sqrt(c["fck"]) / 1e3
            area = lambda bars: bars[0] * rc.bar_area(bars[1])
            tension = max(area(sides[s]["top"]) + (area(sides[-s]["bottom"]) if -s in sides else 0.) for s in sides)
            # §4.4.1.2 with the column shear that goes with yielding beams (Eq. 4.2.3.1).
            demand = 1.25 * FY * tension / 1e3 - rc.OVERSTRENGTH * need / c["frame"]["length"]
            needed = max(demand - shear_strength, 0.) * 1e3 / FY
            layers = math.floor(min(s["depth_mm"] for s in sides.values()) / c["hoops"].get("spacing_mm", 100.))
            provided = layers * c["hoops"].get("legs", 0) * rc.bar_area(c["hoops"].get("hoop_mm", 0.))
            joint_rows.append(dict(
                node=node, x_m=xy[0], y_m=xy[1], z_m=float(payload["nodes"][str(node)][2]), direction="XY"[axis], beam_faces=faces,
                column_moment_kNm=total, beam_moment_kNm=need, ratio=total / need, needed=rc.COLUMN_BEAM_RATIO, roof=roof,
                strong_column="WAIVED_AT_ROOF" if roof else "PASS" if total > rc.COLUMN_BEAM_RATIO * need else "FAIL",
                joint_shear_kN=demand, joint_strength_kN=shear_strength, joint_steel_needed_mm2=needed, joint_steel_provided_mm2=provided,
                joint_shear="PASS" if needed <= provided else "FAIL"))
    return rows, joint_rows


def design_braces(payload, actions, place):
    """Axial use of the steel outrigger members. [REF IS 800:2007 §§6.2, 7.1.2.1, curve a]"""
    out = []
    for index, at in place.items():
        frame = payload["frames"][index]
        if frame["category"] != "BRACE":
            continue
        p = frame["properties"]
        area = p["A"] * 1e6
        radius = 1e3 * math.sqrt(min(p["Iy"], p["Iz"]) / p["A"])
        slender = 1e3 * frame["length"] / radius
        lam = math.sqrt(BRACE_FY * slender ** 2 / (math.pi ** 2 * 200000.))
        phi = .5 * (1 + BRACE_ALPHA * (lam - .2) + lam ** 2)
        yielding = BRACE_FY / BRACE_GAMMA * area / 1e3
        buckling = yielding * min(1., 1 / (phi + math.sqrt(phi ** 2 - lam ** 2)))
        g, e = actions.frame_g[:, at, :, 0], actions.frame_e[:, at, :, 0]
        pull, push = float((g + abs(e)).max()), float((abs(e) - g).max())
        ratio = max(pull / yielding, push / buckling)
        out.append(dict(brace=str(frame["object"]), segment=index, z_m=float(payload["nodes"][str(frame["nodes"][0])][2]),
                        section=p["section"], brace_layout=frame.get("brace_layout", "X"),
                        length_m=frame["length"], tension_kN=pull, compression_kN=push,
                        yield_kN=yielding, buckling_kN=buckling, slenderness=slender, use=ratio,
                        reason="" if ratio <= 1 else "BRACE_TOO_SMALL"))
    return out


# --- walls -------------------------------------------------------------------------------------------------------

def nbc_failure(member):
    """True when a wall or coupling beam fails an NBC 105 Annex A rule.

    Designs saved before 24 December 2026 keep the side references in the reason, so they are left out here.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    return bool(set(member["reason"].split(";")) - {"", IS_SHEAR, WALL_SCREEN})


def core_limits(*, fck, width, depth, force, axial_min=None):
    """NBC detailing flags and the IS side reference, in mm, kN and MPa. Compression positive, None for a beam.

    NBC 105 decides: ``core_flags`` holds only Annex A violations. ``reference_flags`` names an exceeded IS limit and
    never fails a member.
    [REF NBC105-2025 Annex A §§5.1-5.2; side reference IS 16700:2023 §8.5.8 p.13, IS 456 Table 20]
    """
    from components.nbc105.annex_a_rc_detailing import rc_wall_detailing_screen

    if not all(math.isfinite(v) for v in (fck, width, depth, force)) or min(width, depth) <= 0 or force < 0:
        raise ValueError("Invalid section or factored shear.")
    beam = axial_min is None
    if not beam and not math.isfinite(axial_min):
        raise ValueError("Unknown pier axial envelope.")
    limit = rc.TABLE_20_M40 if fck >= 40 else {15: 2.5, 20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7}.get(fck)
    if limit is None:
        raise ValueError("Check concrete grade against IS 456 Table 20.")
    half = beam or axial_min < 0
    if half:
        limit *= .5
    # Gross D gives a lower bound on V/(b*d) until actual beam steel centroids are known.
    d = depth if beam else .8 * depth
    stress = 1000 * force / (width * d)
    reasons = [] if beam else rc_wall_detailing_screen(
        thickness_mm=width, wall_length_mm=depth, coupled=True)["violations"]
    return dict(is_shear_MPa=stress, is_limit_MPa=limit, is_shear_use=stress / limit,
                is_basis="COUPLING_GROSS_DEPTH_LOWER_BOUND" if beam else
                ("PIER_TENSION" if half else "NO_TENSION_IN_CHECKED_CASES"),
                is_min_width_at_fixed_V_mm=1000 * force / (d * limit),
                is_min_effective_depth_mm=1000 * force / (width * limit),
                core_review="VERIFY_EFFECTIVE_DEPTH_ANCHORAGE_AND_SUPPORT" if beam else "VERIFY_COMPLETE_AXIAL_ENVELOPE",
                core_flags=";".join(reasons), reference_flags=IS_SHEAR if stress > limit else "")


def end_zone_hoops(zone, thickness, bar, fck):
    """Smallest hoop that confines a wall end, sizes in mm. None when no listed hoop is enough.

    [REF NBC105-2025 Annex A §4.3(c), printed pp. 67–70, with a hoop link of at most 300 mm on 12 or 16 mm hoops]
    """
    pitch = float(25 * math.floor(min(min(zone, thickness) / 4, 8 * bar, 100.) / 25))
    term = max(.18 * (zone * thickness / ((zone - 80) * (thickness - 80)) - 1), .05) * pitch * fck / FY
    return next((dict(hoop_mm=d, link_mm=h, spacing_mm=pitch, ash_needed_mm2=term * h, ash_provided_mm2=rc.bar_area(d))
                 for d in (12., 16.) for h in (300., 250., 200., 150.) if rc.bar_area(d) >= term * h), None)


def design_walls(actions, shear_factor=WALL_SHEAR_FACTOR):
    """Web bars, end zones and horizontal bars of every pier storey. [REF NBC105-2025 Annex A §§5.1-5.8, printed pp. 76–80]

    The shear check uses the analysis shear. Only the horizontal bars follow ``shear_factor``.
    """
    piers = defaultdict(list)
    for at, row in enumerate(actions.walls):
        if row["kind"] == "PIER":
            piers[row["member"]].append(at)
    stacks = defaultdict(list)
    for name, rows in piers.items():
        plane, _, extent = name.split("_", 2)
        stacks[plane, extent].append((float(actions.walls[rows[0]]["z_low_m"]), name, rows))
    out = []
    for (plane, extent), storeys in stacks.items():
        storeys.sort()
        store = []
        for low, name, rows in storeys:
            first = actions.walls[rows[0]]
            length, t = 1e3 * float(first["length_m"]), 1e3 * float(first["thickness_m"])
            length, fck = round(length, 3), float(first["material"].lstrip("M"))
            zone = round(rc_wall_boundary_length_mm(length), 3)
            parts = [actions.sets("wall", at, [0, 4]) for at in rows]
            values, where = (np.concatenate([p[k] for p in parts]) for k in (0, 1))
            n, m = -values[:, 0], np.abs(values[:, 1])
            stress = float((n * 1e3 / (length * t) + 6 * m * 1e6 / (t * length ** 2)).max())
            g, e = np.abs(actions.wall_g[:, rows]), np.abs(actions.wall_e[:, rows])
            at = np.unravel_index((g[..., 1] + e[..., 1]).argmax(), g.shape[:-1])
            store.append(dict(name=name, low=low, length=length, t=t, fck=fck, zone=zone, n=n, m=m, where=where, stress=stress,
                              shear_case=actions.names[at[0]], shear_face=("BOTTOM", "TOP")[at[2]],
                              v=float((g[..., 1] + e[..., 1]).max()), out=float((g[..., 5] + e[..., 5]).max()), pick=0,
                              menu=rc.wall_choices(length, t, zone),
                              push=float((n * zone / length + m * 1e3 / (length - zone)).max())))
        started = False
        for c in store:
            # §5.3(1): start above 0.2 fck, stop only below 0.15 fck.
            started = c["stress"] > .2 * c["fck"] or started and c["stress"] >= .15 * c["fck"]
            c["edge"] = started
            c["joint"] = rc_wall_construction_joint(
                gross_area_mm2=c["t"] * c["length"], shear_stress_mpa=c["v"] * 1e3 / (.8 * c["t"] * c["length"]),
                axial_force_kn=float(c["n"].min()), fy_mpa=FY)["minimum_vertical_mm2"]

        def short(c, k):
            """Axial strength of an end zone as a short column. [REF Annex A §5.3(3); IS 456 §39.3]"""
            ratio, area = c["menu"][k][4], c["t"] * c["zone"]
            return (.4 * c["fck"] * area * (1 - ratio) + .67 * FY * ratio * area) / 1e3

        def across(c, k):
            """Out-of-plane use at the smallest and largest axial force."""
            curve = rc.wall_weak_curve(c["length"], c["t"], c["menu"][k][0], c["fck"], FY)
            return float(rc.use(c["out"], rc.moment_capacity(curve, np.array([c["n"].min(), c["n"].max()]))).max())

        def allowed(c, k, web=0., edge=0.):
            steel, _, w, ends, e = c["menu"][k]
            return (steel >= c["joint"] and w >= web and e >= edge and across(c, k) <= 1
                    and (not c["edge"] or ends is not None and c["push"] <= short(c, k)))

        def used(c, k):
            _, _, web, _, edge = c["menu"][k]
            curve = rc.wall_curve(c["length"], c["t"], web, edge, c["zone"], c["fck"], FY)
            return rc.use(c["m"], rc.moment_capacity(curve, c["n"]))

        for c in store:
            c["pick"] = next((k for k in range(len(c["menu"])) if allowed(c, k) and used(c, k).max() <= 1), len(c["menu"]) - 1)
        for below, above in zip(store[-2::-1], store[:0:-1]):
            need = above["menu"][above["pick"]]
            if not allowed(below, below["pick"], need[2], need[4]):
                below["pick"] = next((k for k in range(len(below["menu"])) if allowed(below, k, need[2], need[4])
                                      and used(below, k).max() <= 1), below["pick"])
        for c in store:
            steel, web_bars, web, ends, edge = c["menu"][c["pick"]]
            ratio = used(c, c["pick"])
            worst = int(np.argmax(ratio))
            shear = rc_wall_shear_design(thickness_mm=c["t"], wall_length_mm=c["length"], fck_mpa=c["fck"], fy_mpa=FY,
                                         vertical_ratio=steel / (c["t"] * c["length"]), horizontal_spacing_mm=100.,
                                         factored_shear_kn=c["v"], rectangular=True)
            too_small = shear["required_horizontal_mm2"] is None
            # A section over its shear limit keeps the bars for that limit, and the reason stays on the row.
            most = .999 * c["v"] * shear["maximum_shear_strength_mpa"] / shear["shear_stress_mpa"] if c["v"] else 0.
            strong = min(shear_factor * c["v"], most)
            needed = rc_wall_shear_design(thickness_mm=c["t"], wall_length_mm=c["length"], fck_mpa=c["fck"], fy_mpa=FY,
                                          vertical_ratio=steel / (c["t"] * c["length"]), horizontal_spacing_mm=100., rectangular=True,
                                          factored_shear_kn=strong)["required_horizontal_mm2"]
            level = rc.horizontal_bars(needed / 100, c["t"], c["length"])
            push, strength = c["push"], short(c, c["pick"])
            hoops = end_zone_hoops(c["zone"], c["t"], ends[1], c["fck"]) if ends else None
            sideways = across(c, c["pick"])
            core = core_limits(fck=c["fck"], width=c["t"], depth=c["length"], force=c["v"], axial_min=float(c["n"].min()))
            reasons = [core["core_flags"], "SECTION_TOO_SMALL_FOR_BENDING" if ratio.max() > 1 else "", "OUT_OF_PLANE_BENDING" if sideways > 1 else "",
                       "SECTION_TOO_SMALL_FOR_SHEAR" if too_small or level is None else "",
                       "END_ZONE_COMPRESSION" if c["edge"] and push > strength else "",
                       "CONSTRUCTION_JOINT_STEEL" if c["joint"] > steel else "",
                       "NO_END_ZONE_HOOP" if ends and hoops is None else ""]
            out.append(dict(
                pier=c["name"], stack=f"{plane}_{extent}", z_m=c["low"], length_mm=c["length"], thickness_mm=c["t"], fck_MPa=c["fck"],
                case=actions.names[c["where"][worst]], N_kN=float(c["n"][worst]), M_kNm=float(c["m"][worst]), N_max_kN=float(c["n"].max()),
                N_min_kN=float(c["n"].min()), M_max_kNm=float(c["m"].max()), M_out_of_plane_kNm=c["out"], V_kN=c["v"],
                edge_stress_MPa=c["stress"], end_zone_required=bool(c["edge"]), end_zone_mm=c["zone"],
                web_bars=list(web_bars), web_ratio=web, end_bars=list(ends[:2]) if ends else None, end_ratio=edge, end_hoops=hoops,
                horizontal_bars=list(level) if level else None, horizontal_ratio=rc.web_ratio(level, c["t"]) if level else None,
                horizontal_steel_shear_kN=strong,
                shear_stress_MPa=shear["shear_stress_mpa"], shear_stress_limit_MPa=shear["maximum_shear_strength_mpa"],
                end_zone_push_kN=push, end_zone_strength_kN=strength, vertical_steel_mm2=steel, joint_steel_needed_mm2=c["joint"], bending_use=float(ratio.max()), out_of_plane_use=sideways,
                shear_use=shear["shear_stress_mpa"] / shear["maximum_shear_strength_mpa"],
                **core, shear_case=c["shear_case"], shear_face=c["shear_face"],
                use=float(max(ratio.max(), sideways, shear["shear_stress_mpa"] / shear["maximum_shear_strength_mpa"], push / strength if c["edge"] else 0.)),
                length_over_thickness=c["length"] / c["t"], more_end_steel_than_4_percent=edge > .04,
                reason=";".join(v for v in reasons if v)))
    return out


def design_coupling_beams(actions):
    """Diagonal bars from V with the moment that goes with it. [REF NBC105-2025 Annex A §5.5, printed pp.78-80]"""
    out = []
    for at, row in enumerate(actions.walls):
        if row["kind"] != "COUPLING_BEAM":
            continue
        span, depth, t = float(row["length_m"]), float(row["z_high_m"]) - float(row["z_low_m"]), float(row["thickness_m"])
        fck = float(row["material"].lstrip("M"))
        g, e = np.abs(actions.wall_g[:, at]), np.abs(actions.wall_e[:, at])
        total = g + e
        # A straight diagonal pair carries M = V x span / 2 at the wall face, so the larger of the two governs.
        shear = float(max(total[..., 1].max(), 2 * total[..., 4].max() / span))
        quake = float(e[..., 1].max() / (t * depth) / 1e3)
        needed = coupling_beam_diagonal_required(shear_stress_mpa=quake, fck_mpa=fck, clear_span_mm=1e3 * span, depth_mm=1e3 * depth)
        count, db, area = rc.coupling_beam_bars(shear, fy=FY, angle_deg=DIAGONAL_DEG)
        provided = count * rc.bar_area(db) if count else 0.
        stress = shear / (t * depth) / 1e3
        limit = .62 * math.sqrt(fck)
        forces = total[..., 1]
        case, face = np.unravel_index(forces.argmax(), forces.shape)
        core = core_limits(fck=fck, width=t * 1000, depth=depth * 1000, force=float(forces.max()))
        # §5.5 asks for diagonal steel and sets no maximum stress. The wall limit of §5.2(3) is a comparison only.
        core["reference_flags"] = ";".join(v for v in (core["reference_flags"], WALL_SCREEN if stress > limit else "") if v)
        out.append(dict(
            **core, shear_case=actions.names[case], shear_face=("LEFT", "RIGHT")[face],
            beam=row["member"], z_m=float(row["z_low_m"]), span_m=span, depth_m=depth, thickness_m=t, fck_MPa=fck,
            V_kN=float(total[..., 1].max()), M_kNm=float(total[..., 4].max()), N_kN=float(total[..., 0].max()), design_shear_kN=shear,
            earthquake_stress_MPa=quake, diagonals_required=bool(needed), diagonal_bars=[count, db] if count else None,
            diagonal_needed_mm2=area, diagonal_provided_mm2=provided, design_strength_kN=1.74 * provided * FY * math.sin(math.radians(DIAGONAL_DEG)) / 1e3,
            hoop_spacing_limit_mm=100., anchorage_mm=1.5 * 36 * db if db else None, shear_stress_MPa=stress, wall_shear_stress_limit_MPa=limit,
            use=area / provided if provided else math.inf,
            reason=";".join(v for v in (core["core_flags"], "" if count else "NO_DIAGONAL_BAR_CHOICE") if v)))
    return out


# --- run ---------------------------------------------------------------------------------------------------------

def _flat(rows):
    out = []
    for row in rows:
        flat = {}
        for key, value in row.items():
            if isinstance(value, dict):
                flat.update((f"{key}_{k}", v) for k, v in value.items())
            else:
                flat[key] = " ".join(map(str, value)) if isinstance(value, (list, tuple)) else value
        out.append(flat)
    names = list(dict.fromkeys(k for row in out for k in row))
    return [{k: row.get(k, "") for k in names} for row in out]


def summarize(design):
    """Counts and governing members of each group. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    out = {}
    for group, label in (("beams", "beam"), ("columns", "column"), ("walls", "pier"), ("coupling_beams", "beam"), ("braces", "brace")):
        rows = design[group]
        if not rows:
            out[group] = dict(designed=0, not_satisfied=0)
            continue
        worst = max(rows, key=lambda r: r["use"])
        reasons = defaultdict(int)
        for row in rows:
            for reason in filter(None, row["reason"].split(";")):
                reasons[reason] += 1
        out[group] = dict(designed=len(rows), not_satisfied=sum(bool(r["reason"]) for r in rows), reasons=dict(reasons),
                          highest_use=worst["use"] if math.isfinite(worst["use"]) else None, highest_use_member=str(worst[label]), highest_use_z_m=worst["z_m"])
    joints = design["joints"]
    out["joints"] = dict(designed=len(joints), strong_column_fail=sum(j["strong_column"] == "FAIL" for j in joints),
                         joint_shear_fail=sum(j["joint_shear"] == "FAIL" for j in joints),
                         not_satisfied=sum("FAIL" in (j["strong_column"], j["joint_shear"]) for j in joints))
    return out


def design(payload, model_sha256, folders, *, wall_shear_factor=WALL_SHEAR_FACTOR):
    """Design every member and return one dictionary. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    actions = Actions(folders)
    place = {}
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    for at, row in enumerate(actions.frames):
        index = int(row["tag"]) - FRAME_SOLVER_TAG_BASE
        if str(payload["frames"][index]["object"]) != row["object"]:
            raise ValueError("The saved member forces do not match the model's member list.")
        place[index] = at
    beams = design_beams(payload, actions, place)
    columns, joints = design_columns(payload, actions, place, beams)
    result = dict(scope=SCOPE, model_sha256=model_sha256, steel_fy_MPa=FY, cover_mm=COVER, combinations=sorted(folders),
                  basis="NBC 105:2025 Annex A with IS 456:2000 section strength. IS 16700:2023 §8.5.8 is a side reference and decides nothing", approved=False,
                  beams=beams, columns=columns, joints=joints, walls=design_walls(actions, wall_shear_factor),
                  wall_shear_factor=wall_shear_factor,
                  coupling_beams=design_coupling_beams(actions), braces=design_braces(payload, actions, place))
    result["summary"] = summarize(result)
    return result, actions, place


def _clean(value):
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    return None if isinstance(value, float) and not math.isfinite(value) else value


def run(export, output=None, *, include_esm=True, source=None, figures=True, wall_shear_factor=WALL_SHEAR_FACTOR):
    """Design one saved export and publish the result inside it.

    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.ui.opensees_studio_case import load_case

    started = time.perf_counter()
    case = load_case(export)
    folders = design_folders(case.root, case.model_sha256, include_esm=include_esm, source=source)
    result, actions, place = design(case.payload, case.model_sha256, folders, wall_shear_factor=wall_shear_factor)
    result["earthquake_method"] = "MRSM and ESM" if any(name.startswith("ESM") for name in folders) else "MRSM scaled to the ESM base shear"
    result["limit_states"] = [state for state in ("ULS", "SLS") if any(f"{state}_" in name for name in folders)]
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = Path(output) if output else Path(case.root) / "09_SOFTWARE_DIAGNOSTICS" / STATE / stamp
    out.mkdir(parents=True, exist_ok=False)
    files = [out / DESIGN]
    for group, name in (("beams", "Beam_Design.csv"), ("columns", "Column_Design.csv"), ("joints", "Joint_Checks.csv"),
                        ("walls", "Wall_Pier_Design.csv"), ("coupling_beams", "Coupling_Beam_Design.csv"), ("braces", "Brace_Checks.csv")):
        if result[group]:
            rows = _flat(result[group])
            for row in rows:
                if "NO_HOOP_CHOICE" in str(row.get("reason", "")).split(";"):
                    for key in ("hoops_use", "use"):
                        if row.get(key) == math.inf:
                            row[key] = "UNAVAILABLE_NO_HOOP_CHOICE"
            write_table(out / name, rows, columns=tuple(rows[0]))
            files.append(out / name)
    if figures:
        from components.nbc105.reinforcement_figures import draw

        files += draw(case.payload, result, actions, place, out)
    atomic_json(out / DESIGN, _clean(result))
    for group, row in result["summary"].items():
        text = f"{row['designed']} designed · {row['not_satisfied']} not satisfied"
        if row.get("highest_use"):
            text += f" · highest use {row['highest_use']:.2f} ({row['highest_use_member']}, z {row['highest_use_z_m']:.1f} m)"
        if group == "joints":
            text += f" · strong column fails {row['strong_column_fail']} · joint shear fails {row['joint_shear_fail']}"
        print(f"[RESULT] {group.replace('_', ' ')}: {text}", flush=True)
    print(f"[DONE] Reinforcement design in {time.perf_counter() - started:.0f} s", flush=True)
    print("[OUTPUT]", out, flush=True)
    return out, result


def latest_design(root, model_sha256):
    """Newest saved design of this exact model, or None. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    for path in sorted((Path(root) / "09_SOFTWARE_DIAGNOSTICS" / STATE).glob(f"*/{DESIGN}"), reverse=True):
        if json.loads(path.read_bytes())["model_sha256"] == model_sha256:
            return path
    return None


def main(argv=None):
    """[REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--combinations", type=Path, help="Working folder of the ULS combination stage")
    parser.add_argument("--spectrum-only", action="store_true", help="Leave the ESM combinations out of the design")
    parser.add_argument("--no-figures", action="store_true")
    parser.add_argument("--wall-shear-factor", type=float, default=WALL_SHEAR_FACTOR,
                        help="Horizontal wall bars for this many times the analysis shear (default %(default)g, NBC minimum 1)")
    args = parser.parse_args(argv)
    run(args.export, args.output, include_esm=not args.spectrum_only, source=args.combinations, figures=not args.no_figures,
        wall_shear_factor=args.wall_shear_factor)


if __name__ == "__main__":
    main()
