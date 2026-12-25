"""Independent 25% frame screen using the saved Size480 linear actions.

[REF docs/source/components/nbc105/frame_quarter.py.md]
"""
import argparse
import csv
from datetime import datetime
from html import escape
import json
import math
from pathlib import Path
import webbrowser

import numpy as np

from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105 import linear_foundation_combinations as lin
from components.nbc105 import reinforcement_design as design
from components.nbc105 import rc_section_design as rc
from components.nbc105.clause_01_scope_definitions import DUAL_SYSTEM_MIN_FRAME_SHARE
from components.shared.file_hashing import sha256_file
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
from components.validation import report_folder


SOURCE = lin.FOUNDATION_RECEIPT                          # saved beside every combination: site, periods and base shears
CASES = "FRAME25_"                                      # start of the names of the extra combinations of the bar design
SWAY_CASES = "FRAME25_PD_"                              # the same with the floor loads acting on the swayed frame


def target(reference, spectrum):
    """Full-system §7.5 shear governs. Do not recompute V from a softer frame period.

    [REF NBC105-2025 §§1.3, 7.5, printed pp. 3, 41; docs/source/components/nbc105/frame_quarter.py.md]
    """
    if len(spectrum) != 3 or not all(math.isfinite(v) and v > 0 for v in [reference, *spectrum]):
        raise ValueError("Need positive ESM and all three MRSM reference shears")
    return DUAL_SYSTEM_MIN_FRAME_SHARE * max(reference, *spectrum)


def verdict(rows):
    """Balance only proves delivery of the prescribed loading.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    if not rows or any(not math.isfinite(x["ratio"]) or x["ratio"] < 0 for x in rows):
        raise ValueError("No valid resistance evidence")
    return "EXCEEDS" if any(x["ratio"] > 1 for x in rows) else "WITHIN SCREEN"


def retained(data, spans):
    """Frame segments whose spans end on a column at both ends, and all columns.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    frames = data["frames"]
    keep = {i for i, f in enumerate(frames) if f["category"] == "COLUMN"}
    columns = {n for i in keep for n in frames[i]["nodes"]}
    for span in spans:
        ids = span["segments"]
        if frames[ids[0]]["nodes"][0] in columns and frames[ids[-1]]["nodes"][-1] in columns:
            keep.update(ids)
    return keep


def domain(ops, data, keep, groups, *, second_order=False):
    """Use only the actual column bases of the 32 supports. No wall constraints.

    [REF NBC105-2025 Table 3-1, printed p. 19; docs/source/components/nbc105/frame_quarter.py.md]
    """
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    tags = {n for i in keep for n in data["frames"][i]["nodes"]}
    xyz = {n: data["nodes"][str(n)] for n in tags}
    bases = sorted(n for n in tags if abs(xyz[n][2]) < 1e-7)
    physical = set(PROJECT_PRIMARY_32)
    if len(bases) != 18 or not set(bases) <= physical or len(groups) != 25:
        raise ValueError("Expected Size480 column bases and storeys")
    for n, pos in xyz.items():
        ops.node(n, *pos)
    for n in bases:
        if data["supports"][str(n)] != [1]*6:
            raise ValueError(f"Review column base {n}")
        ops.fix(n, *([1]*6))
    tied = set(bases)
    for group in groups:
        master = int(group["master_tag"])
        members = sorted(tags.intersection(group["slave_node_tags"]))
        if not members or tied.intersection(members) or master in xyz:
            raise ValueError("Invalid diaphragm assignment")
        xyz[master] = group["master_xyz"]
        ops.node(master, *xyz[master])
        ops.fix(master, 0, 0, 1, 1, 1, 0)
        ops.rigidDiaphragm(3, master, *members)
        tied.update(members)
    if tied != tags:
        raise ValueError("Missing diaphragm assignment")
    for i in sorted(keep):
        f = data["frames"][i]
        if f["release_i"] or f["release_j"] or f["category"] not in ("BEAM", "COLUMN"):
            raise ValueError(f"Review frame segment {i}")
        p = f["properties"]
        # Table 3-1, ULS cracked section. 10% torsion only for compatibility beams.
        beam = f["category"] == "BEAM"
        flex = .35 if beam else .70
        tag = FRAME_SOLVER_TAG_BASE + i
        ops.geomTransf("PDelta" if second_order and not beam else "Linear", tag, *f["basis"][2])
        ops.element("elasticBeamColumn", tag, *f["nodes"], p["A"], p["E"], p["G"],
                    p["J"] * (.10 if beam else 1.), flex*p["Iy"], flex*p["Iz"], tag)
    return bases, xyz


def excitation(ops, data, keep, groups, folder, esm, spectra, actions, place, *, patterns=None):
    """Put 25% of the design base shear on the frame alone and keep its member forces in ``actions``.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    demands = {}
    for axis in "XY":
        ref = esm["esm_axes"][axis]["base_shear_kN"]
        cases = [spectra[axis + "_E" + suffix] for suffix in ("0", "minus", "plus")]
        for v in cases:
            if (v["model_sha256"] != esm["model_sha256"] or v["limit_state"] != "ULS"
                    or v["support_case"] != "PHYSICAL_32" or v["mass_participation_percent"] < 90
                    or not math.isclose(v["reference_ESM_base_shear_kN"], ref, rel_tol=1e-7)
                    or not math.isclose(v["scaled_modal_base_shear_kN"],
                                        max(ref, v["unscaled_modal_base_shear_kN"]), rel_tol=1e-7)):
                raise ValueError("Check saved spectrum identity, mass and scaling")
        demands[axis] = target(ref, [v["scaled_modal_base_shear_kN"] for v in cases])
    lateral, balances = frame_forces(ops, data, keep, groups, folder, esm, demands, patterns=patterns)
    ids = sorted(keep)
    actions.adjacent = {}  # No brace load path in this domain. Keep Annex B outside.
    actions.frame_e[:] = 0.
    for j, case in enumerate(actions.names):
        if case != "ULS_GRAVITY":
            actions.frame_e[j, [place[i] for i in ids]] = lateral[case.split("_")[-1]]
    return balances


def frame_forces(ops, data, keep, groups, folder, esm, demands, *, patterns=None):
    """Member forces of the frame alone under ``demands`` in kN for X and Y: ({axis and eccentricity: member, end, component}, balance rows).

    [REF NBC105-2025 §§1.3, 5.6, 6.3, printed pp. 3, 37, 39; docs/source/components/nbc105/frame_quarter.py.md]
    """
    bases, xyz = domain(ops, data, keep, groups)
    stories = lin.read_story_csv(folder / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    widths = lin._floor_geometry(data, groups)
    site = esm["site"]
    balances, lateral = [], {}
    ids = sorted(keep)
    for ai, axis in enumerate("XY"):
        info = esm["esm_axes"][axis]
        ref = info["base_shear_kN"]
        dist = lin.calculate_esm(stories, period_s=info["adopted_s"], soil_type=site["soil"],
                                 zoning_factor_z=site["Z"], importance_factor_i=site["I"], limit_state="ULS",
                                 r_mu=site["rmu"], omega_u=site["omegau"], omega_s=site["omegas"],
                                 diagnostic_reference=True)
        if not math.isclose(dist["base_shear_kN"], ref, rel_tol=1e-7):
            raise ValueError("Storey weights or site changed")
        demand = demands[axis]
        for sign, suffix in [(-1, "minus"), (1, "plus")]:
            loads = lin._esm_loads(dist, ai, widths[axis], sign)
            loads = {k: v*demand/ref for k, v in loads.items()}
            if patterns is not None:
                patterns[axis + "E" + suffix] = loads
            rx, _ = lin._solve_static(ops, bases, xyz, loads)
            residual = lin._resultant(rx, np.array([xyz[n] for n in bases])) + lin._resultant(
                np.array(list(loads.values())), np.array([xyz[n] for n in loads]))
            if not np.isfinite(residual).all() or abs(sum(rx[:, ai])+demand) > .005:
                raise ValueError("Frame reaction does not balance the target")
            # Same I+ and J- sign convention as the saved gravity recorder.
            ends = lin._member_actions(ops, [(FRAME_SOLVER_TAG_BASE+i, None) for i in ids])
            ends[:, :6] *= -1
            lateral[axis + "E" + suffix] = ends.reshape(-1, 2, 6)
            balances.append(dict(axis=axis, eccentricity=sign*.05, design_kN=4*demand,
                                 target_kN=demand, resisted_kN=-sum(rx[:, ai]),
                                 force_error_kN=max(abs(residual[:3])), moment_error_kNm=max(abs(residual[3:]))))
    return lateral, balances


def seismic_weights(folder, source):
    """Seismic weight of each storey in kN from the bottom up, from the saved storey table.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30; docs/source/components/nbc105/frame_quarter.py.md]
    """
    site, info = source["site"], source["esm_axes"]["X"]
    found = lin.calculate_esm(lin.read_story_csv(folder / "NBC105_ESM_Story_Weights_Assembled_V118.csv"), period_s=info["adopted_s"],
                              soil_type=site["soil"], zoning_factor_z=site["Z"], importance_factor_i=site["I"], limit_state="ULS",
                              r_mu=site["rmu"], omega_u=site["omegau"], omega_s=site["omegas"], diagnostic_reference=True)
    return [row["seismic_weight_kN"] for row in found["stories"]]


def sway_forces(ops, data, keep, groups, weights, patterns):
    """Member forces of the frame alone when the floor loads act on the swayed shape (P-Delta), in kN and kN·m.

    ``weights`` are the seismic floor weights in kN from the bottom up and ``patterns`` the floor forces of ``frame_forces``. The columns of a
    storey share its weight by axial stiffness. The forces of the weight alone are taken off, because the bar design has the gravity part already.
    [REF NBC105-2025 §§1.3, 5.2, printed pp. 3, 30; docs/source/components/nbc105/frame_quarter.py.md]
    """
    from components.nbc105 import esm_drift_pdelta as pd

    bases, xyz = domain(ops, data, keep, groups, second_order=True)
    masters, ids = [int(g["master_tag"]) for g in groups], sorted(keep)
    targets = [(FRAME_SOLVER_TAG_BASE+i, None) for i in ids]
    floors = {}
    for i in ids:
        f = data["frames"][i]
        if f["category"] == "COLUMN":
            floors.setdefault(round(xyz[f["nodes"][-1]][2], 5), {})[f["nodes"][-1]] = f["properties"]["A"]*f["properties"]["E"]
    gravity = {}
    for group, weight in zip(groups, weights, strict=True):
        shares = floors[round(group["master_xyz"][2], 5)]
        gravity.update({n: np.array([0., 0., -weight*ea/sum(shares.values()), 0., 0., 0.]) for n, ea in shares.items()})
    pd._solve(ops, bases, xyz, gravity, masters, pdelta=True)
    alone = lin._member_actions(ops, targets)
    forces = {}
    for name, lateral in patterns.items():
        loads = pd._add({n: v.copy() for n, v in gravity.items()}, lateral)
        pd._solve(ops, bases, xyz, loads, masters, pdelta=True)
        ends = lin._member_actions(ops, targets)-alone
        ends[:, :6] *= -1
        forces[name] = ends.reshape(-1, 2, 6)
    return forces


def saved_demands(folders, model_sha256):
    """The saved base shear record and 25% of the larger ULS shear of the static and spectrum method for X and Y, in kN.

    [REF NBC105-2025 §§1.3, 7.5, printed pp. 3, 41; docs/source/components/nbc105/frame_quarter.py.md]
    """
    def record(method):
        name = next((n for n in sorted(folders) if n.startswith(method + "_ULS_")), None)
        path = next((p for base in ([folders[name], folders[name].parent] if name else ()) if (p := Path(base) / SOURCE).is_file()), None)
        if path is None:
            raise ValueError(f"The saved ULS combinations hold no {method} base shear. Run the ULS combinations again.")
        found = json.loads(path.read_bytes())
        if found["model_sha256"] != model_sha256:
            raise ValueError("The saved base shears belong to another model.")
        return found

    esm, spectrum = record("ESM"), record("MRSM")["modal"]["cases"]
    return esm, {axis: DUAL_SYSTEM_MIN_FRAME_SHARE * max(esm["esm_axes"][axis]["base_shear_kN"],
                                                         *(spectrum[f"{axis}_E{s}"]["scaled_base_shear_kN"] for s in ("minus", "plus"))) for axis in "XY"}


def add_cases(actions, place, keep, lateral, prefix=CASES):
    """Add the frame alone to the forces of the bar design: one more combination for each static ULS pair.

    Its gravity part is the one of the pair in the whole building. Members outside the frame get no earthquake part.
    [REF NBC105-2025 §§1.3, 3.6.1, printed pp. 3, 19-20; docs/source/components/nbc105/frame_quarter.py.md]
    """
    pairs = [j for j, name in enumerate(actions.names) if name.startswith("ESM_ULS_")]
    frame = np.zeros_like(actions.frame_g[pairs])
    for k, j in enumerate(pairs):
        frame[k, [place[i] for i in sorted(keep)]] = lateral[actions.names[j].split("_")[-1]]
    actions.frame_g = np.concatenate((actions.frame_g, actions.frame_g[pairs]))
    actions.wall_g = np.concatenate((actions.wall_g, actions.wall_g[pairs]))
    actions.frame_e = np.concatenate((actions.frame_e, frame))
    actions.wall_e = np.concatenate((actions.wall_e, np.zeros_like(actions.wall_e[pairs])))
    actions.names = actions.names + [prefix + actions.names[j].removeprefix("ESM_") for j in pairs]
    actions.signed = actions.signed + [True] * len(pairs)


def design_cases(folder, data, model_sha256, folders, actions, place):
    """Solve the frame alone and add its forces to the bar design. Returns what the design file says about it.

    [REF NBC105-2025 §1.3, printed p. 3; docs/source/components/nbc105/frame_quarter.py.md]
    """
    import openseespy.opensees as ops

    source, demands = saved_demands(folders, model_sha256)
    spans = design.beam_zones(data)
    keep = retained(data, spans)
    groups = sorted(data["diaphragms"], key=lambda g: g["master_xyz"][2])
    patterns = {}
    try:
        lateral, balances = frame_forces(ops, data, keep, groups, Path(folder), source, demands, patterns=patterns)
        weights = seismic_weights(Path(folder), source)
        swayed = sway_forces(ops, data, keep, groups, weights, patterns)
    finally:
        ops.wipe()
    add_cases(actions, place, keep, lateral)
    add_cases(actions, place, keep, swayed, SWAY_CASES)
    return dict(share=DUAL_SYSTEM_MIN_FRAME_SHARE, base_shear_kN=demands, spans=sum(set(s["segments"]) <= keep for s in spans),
                columns=sum(data["frames"][i]["category"] == "COLUMN" for i in keep),
                force_error_kN=max(b["force_error_kN"] for b in balances), sway_weight_kN=sum(weights), basis="NBC 105:2025 §1.3 dual system, printed p. 3")


def check_saved(data, spans, keep, actions, place, schedule):
    """Check existing bars. Never replace, optimise, or apply a brace overstrength factor.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    fy = schedule["steel_fy_MPa"]
    columns = {c["segment"]: c for c in schedule["columns"]}
    beams = {(b["beam"], b["zone"]): b for b in schedule["beams"]}
    if len(columns) != len(schedule["columns"]) or len(columns) != 450 or len(beams) != len(schedule["beams"]):
        raise ValueError("Incomplete or ambiguous saved design")

    # Retain concurrent action signs and identify the governing +/- pair.
    def record(member, kind, station, component, values, cases):
        i = int(np.argmax(values))
        if not np.isfinite(values).all() or np.any(values < 0):
            raise ValueError(f"Invalid {component} result on {member}")

        def peak(axis):
            indices = [j for j, key in enumerate(actions.names) if key.endswith((axis+"Eplus", axis+"Eminus"))]
            if len(indices) != 4:
                raise ValueError("Review the signed ULS combination set")
            return float(max(values[np.isin(cases, indices)]))
        return dict(member=member, family=kind, station=station, check=component,
                    governing_pair=actions.names[int(cases[i])], ratio=float(values[i]),
                    X_ratio=peak("X"), Y_ratio=peak("Y"), gravity_ratio=float(max(values[cases == 0])),
                    beam_face="", N_tension_kN="", T_kNm="", M_equivalent_kNm="", M_resistance_kNm="")

    for i, c in columns.items():
        at = place[i]
        f = data["frames"][i]
        if i not in keep or c["column"] != str(f["object"]):
            raise ValueError("Column identity changed")
        v, k = actions.sets("frame", at, [0, 4, 5])
        cage = rc.Cage(c["bars_per_side"], c["bar_mm"], c["bundle"])
        size = c["size_mm"]
        edge = design.COVER["COLUMN"] + design.HOOP_ALLOWANCE
        use = rc.column_use(cage, -v[:, 0], v[:, 1], v[:, 2], size=size, edge=edge,
                            fck=c["fck_MPa"], fy=fy, height_mm=1e3*f["length"])
        yield record(c["column"], "Column", c["storey"], "P-My-Mz", use, k)
        # Use the least effective provided transverse steel, no axial compression credit.
        v, k = actions.sets("frame", at, [1, 2])
        d = size - edge - cage.diameter/2
        hoop = c["hoops"]
        transverse = hoop["legs"]*rc.bar_area(hoop["hoop_mm"])/max(hoop["spacing_mm"], hoop["middle_spacing_mm"])
        concrete = rc.table_19(100*cage.area/2/(size*d), c["fck_MPa"])
        cap = min(rc.table_20(c["fck_MPa"]), concrete + transverse*rc.STEEL_FACTOR*min(fy, rc.STIRRUP_FY_LIMIT)/size)
        shear = np.max(abs(v), axis=1)*1000/(size*d*cap)
        yield record(c["column"], "Column", c["storey"], "Shear", shear, k)

    for span in spans:
        if not set(span["segments"]) <= keep:
            continue
        for zone in dict.fromkeys(span["zones"]):
            name = span["beam"]
            b = beams[name, zone]
            ids = [i for i, z in zip(span["segments"], span["zones"]) if z == zone]
            if b["segments"] != ids:
                raise ValueError("Beam stations changed")
            width, depth, fck = b["width_mm"], b["depth_mm"], b["fck_MPa"]
            edge = design.COVER["BEAM"] + design.HOOP_ALLOWANCE
            top, bottom = rc.Face(*b["top"]), rc.Face(*b["bottom"])
            v, k = design.zone_actions(data, actions, place, span, zone)
            extra = rc.torsion_moment(v[:, 2], width, depth)
            uses, demands, capacities = [], [], []
            for moment, a, other in [(v[:, 1], top, bottom), (-v[:, 1], bottom, top)]:
                curve = rc.beam_curve(width, depth, a, other, edge, fck, fy)
                demands.append(np.maximum(moment+extra, 0.))
                capacities.append(rc.moment_capacity(curve, -v[:, 0]))
                uses.append(rc.use(demands[-1], capacities[-1]))
            row = record(name, "Beam", zone, "P-M-T", np.maximum(*uses), k)
            j = int(np.argmax(np.maximum(*uses)))
            face = int(uses[1][j] > uses[0][j])
            row.update(beam_face=("top", "bottom")[face], N_tension_kN=v[j, 0], T_kNm=v[j, 2],
                       M_equivalent_kNm=demands[face][j], M_resistance_kNm=capacities[face][j])
            yield row
            cuts = [actions.sets("frame", place[i], [2, 3]) for i in ids]
            v, k = (np.concatenate(x) for x in zip(*cuts))
            shear, torque = abs(v).T
            # Same shear/torsion expressions as rc_section_design.select_beam_hoops,
            # evaluated against the saved legs, including the two outside legs.
            bar = min(top, bottom, key=lambda face: face.area)
            d = rc.effective_depth(depth, bar, edge)
            b1, d1 = (x - 2*(edge + bar.diameter/2) for x in (width, depth))
            stress = (shear + 1600*torque/width)*1000/(width*d)
            conc = rc.table_19(100*bar.area/(width*d), fck)
            fs = rc.STEEL_FACTOR*min(fy, rc.STIRRUP_FY_LIMIT)
            outer = np.where(stress > conc, torque*1e6/(b1*d1*fs), 0.)
            required = np.maximum(np.where(stress > conc, outer+shear*1000/(2.5*d1*fs), 0.),
                                  np.maximum(stress-conc, .4)*width/fs)
            hoop = b["hoops"]
            leg = rc.bar_area(hoop["hoop_mm"])/hoop["spacing_mm"]
            use = np.maximum.reduce([stress/rc.table_20(fck), required/(leg*hoop["legs"]), outer/(2*leg)])
            yield record(name, "Beam", zone, "V-T", use, k)


def read_csv(path):
    """Rows of a saved table as dictionaries.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def evaluate(root, review, name):
    """Bind the study, signed gravity actions, full-building targets and reinforcement.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    import openseespy.opensees as ops
    from components.ui.opensees_studio_case import load_case
    folder = root / name
    case = load_case(folder)
    data, digest = case.payload, case.model_sha256

    def local(path):
        p = Path(path).resolve(strict=True)
        if not p.is_relative_to(folder.resolve()):
            raise ValueError("Regenerate the linear review with local case paths")
        return p

    sources = [x for x in read_csv(review / "Sources.csv") if x["layout"] == name and x["state"] == "ULS"]
    if (sorted(x["axis"] for x in sources) != ["X", "Y"] or
            any(x["model"] != digest or x["config"] != case.config_sha256 for x in sources)
            or any(sources[0][k] != sources[1][k] for k in ("ESM", "MRSM"))):
        raise ValueError(f"Update the saved linear review for {name}")
    esm, spectra = [json.loads(local(sources[0][k]).read_bytes()) for k in ("ESM", "MRSM")]
    if esm["model_sha256"] != digest or esm["config_sha256"] != case.config_sha256 or esm["limit_state"] != "ULS":
        raise ValueError("Stale ULS reference")
    path = design.latest_design(folder, digest)
    if not path:
        raise ValueError("Missing saved reinforcement")
    path = local(path)
    schedule = json.loads(path.read_bytes())
    if schedule["model_sha256"] != digest:
        raise ValueError("Saved reinforcement identity changed")
    folders = {}
    for row in read_csv(review / "Combinations.csv"):
        key = row["case"]
        if row["layout"] == name and row["file"] and (key.startswith("ESM_ULS_") or key == "ULS_GRAVITY"):
            directory = local(row["file"]).parent
            card = json.loads((directory / (key+".json")).read_bytes())
            if card["model_sha256"] != digest or card["model_config_sha256"] != case.config_sha256 or card["case"] != key:
                raise ValueError("Stale combination")
            folders[key] = directory
    if len(folders) != 17 or "ULS_GRAVITY" not in folders or not set(folders) <= set(schedule["combinations"]):
        raise ValueError("Require the 17 paired-system ULS static records and their design")
    actions = design.Actions(folders)
    place = {int(f["tag"])-FRAME_SOLVER_TAG_BASE:j for j, f in enumerate(actions.frames)}
    spans = design.beam_zones(data)
    keep = retained(data, spans)
    if sum(set(s["segments"]) <= keep for s in spans) != 500:
        raise ValueError("Expected 500 independent Size480 frame spans")
    if any(actions.frames[place[i]]["object"] != str(data["frames"][i]["object"]) for i in keep):
        raise ValueError("Frame recorder identity mismatch")
    groups = sorted(data["diaphragms"], key=lambda g:g["master_xyz"][2])
    try:
        balance = excitation(ops, data, keep, groups, folder, esm, spectra, actions, place)
    finally:
        ops.wipe()
    checks = list(check_saved(data, spans, keep, actions, place, schedule))
    status = verdict(checks)
    peak = max(checks, key=lambda x:x["ratio"])
    summary = dict(layout=name, status=status, peak=peak["ratio"], member=peak["member"], family=peak["family"],
                   check=peak["check"], governing_pair=peak["governing_pair"],
                   beam_spans=sum(set(s["segments"]) <= keep for s in spans),
                   columns=len(schedule["columns"]), checks=len(checks),
                   over=sum(x["ratio"] > 1 for x in checks), model=digest, config=case.config_sha256,
                   design=sha256_file(path))
    for family in ("Beam", "Column"):
        summary[family.lower()+"s_over"] = len({x["member"] for x in checks if x["family"] == family and x["ratio"] > 1})
    for axis in ("X", "Y", "gravity"):
        summary[axis+"_peak"] = max(x[axis+"_ratio"] for x in checks)
    return summary, [dict(layout=name, **x) for x in balance], [dict(layout=name, **x) for x in checks]


def page(summaries, balance):
    """Build the page of the results as HTML text.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    def row(s):
        xy = [next(b["target_kN"] for b in balance if b["layout"] == s["layout"] and b["axis"] == a)
              for a in "XY"]
        values = [s["layout"], *(f"{v:,.2f}" for v in xy), s["beams_over"], s["columns_over"],
                  f'{s["X_peak"]:.3f}', f'{s["Y_peak"]:.3f}', f'{s["family"]} {s["member"]} · {s["check"]}', s["status"]]
        return "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in values) + "</tr>"
    return """<!doctype html><html lang="en"><meta charset="utf-8"><title>Independent moment frames</title>
<style>body{max-width:1200px;margin:4% auto;padding:1em;font:17px/1.55 system-ui;color:#16304a}
table{width:100%;border-collapse:collapse;text-align:right}td,th{padding:.6em}th{background:#16304a;color:white}
tr:nth-child(even){background:#edf4f6}td:last-child{font-weight:bold}a{color:#066067}p{max-width:90ch}</style>
<h1>Independent moment frames · 25% of ULS base shear</h1>
<p>Size480 · NBC 105:2025 §1.3 · Research check of the saved reinforcement. Counts are distinct
members with a demand/capacity ratio above 1. Equilibrium alone cannot establish strength.</p>
<table><tr><th>Layout<th>X kN<th>Y kN<th>Beams over<th>Columns over<th>X peak<th>Y peak<th>Governing member<th>Result</tr>
""" + "".join(map(row, summaries)) + """
</table><p><a href="Summary.csv">Summary and model hashes</a> · <a href="Balance.csv">Applied and reacted loads</a> ·
<a href="Members.csv">Member ratios and governing pairs</a></p>
<h2>How to read the check</h2>
<p>For each direction take 25% of the larger full-building ESM reference and scaled MRSM envelope.
Apply the §6 vertical distribution and both ±5% eccentricities to a first-order OpenSees frame with rigid floors.
Only column-to-column spans and columns resist the lateral loads. No wall, coupling beam, brace,
slab bending or damper resistance is credited. Annex B sensitivity stays separate.</p>
<p>Combine each signed frame response with the intact building’s gravity actions from the paired ULS
records. PM identifies the pair. Check saved beam axial, bending, torsion and shear interaction and column
biaxial interaction and shear. The static distribution is a modelling choice. This screen does not
establish second-order stability, capacity design, joint strength, anchorage, detailing or collector adequacy.</p>
<a href="https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf">NBC 105:2025</a></html>"""


def run(root):
    """Run the study of all layouts and save its tables and page.

    [REF docs/source/components/nbc105/frame_quarter.py.md]
    """
    from components.ui.opensees_studio_run_all import linear_study
    root, source = linear_study(root)
    review = max((d for d in (root / "Linear_review").glob("20*") if d.is_dir()), default=None)
    if not review:
        raise ValueError("Run Compare M0–M6 before checking the independent frames.")
    summaries, balance, members = [], [], []
    for i in range(7):
        s, b, c = evaluate(root, review, f"M{i}")
        summaries.append(s)
        balance.extend(b)
        members.extend(c)
        print(s["layout"], s["status"], s["peak"], s["beams_over"], s["columns_over"], flush=True)
    if linear_study(root)[1] != source:
        raise ValueError("Study changed during analysis")
    out = root / report_folder.NAME / "Frame25" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    for name, rows in (("Summary", summaries), ("Balance", balance), ("Members", members)):
        with (out / (name+".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    (out / "Frame25.html").write_text(page(summaries, balance), encoding="utf-8")
    report_folder.save_index(out, [
        dict(layout="M0-M6", stage="Frame25", report=p.stem, basis=root.name, file=p.name,
             saved=datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
             size_kB=round(p.stat().st_size/1024, 2), state="Generated", sha256=sha256_file(p), source="")
        for p in sorted(out.iterdir())])
    return out / "Frame25.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    report = run(args.root)
    print(f"[RESULT] {report}")
    if args.open:
        webbrowser.open(report.as_uri())
