"""Coupled shear walls with openings: pier forces, coupling-beam forces and rotations, degree of coupling.

[REF docs/source/components/validation/coupled_wall.py.md]

Elastic NBC 105:2025 route on an assembled export, with the lintels either as the default wall shells or as
the existing TBI / Naish beam-plus-hinge candidate (elastic stage: rigid mid-span spring):

* Pier forces: the walls are cut horizontally at every floor level. The resultant force and moment that the
  part of a pier above the cut applies to the part below is the sum of the element end forces at the cut
  nodes of the wall elements just above the cut, taken about the gross-section centroid of that cut.
* Coupling-beam shear: shells, a vertical cut at lintel mid-span (sum of the end forces of the lintel panels
  left of the cut at the cut nodes); beam-hinge model, the force in the mid-span spring.
* Chord rotation: relative vertical displacement of the two jambs over the clear span, minus the mean end
  rotation of the beam, taken as the in-plane rotation of the vertical jamb line (bottom and top jamb nodes),
  so a rigid rotation of the whole wall group gives zero.
* Degree of coupling (equivalent static load case only): DC = (M_group - sum M_i) / M_group, where M_group is
  the overturning moment of all pier resultants about the centroid of the cut and M_i the moment of pier i
  about its own centroid. The difference is the couple of the pier axial forces, carried by the beams.
* Response spectrum: one static solve per mode and direction with Gamma Sa M phi (as in
  lintel_demand_opensees), CQC, and the NBC section 7.5 force scale; rotations are not scaled and are
  multiplied by R_mu for ULS (section 5.5.1.1).

Earthquake load only: gravity, P-Delta and accidental eccentricity are not included. Not acceptance.
"""
from __future__ import annotations

import json
import math
import re
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

STATUS = "ELASTIC_COUPLED_WALL_SCREEN_NOT_ACCEPTANCE"
LINTEL_MODELS = ("SHELL", "TBI", "NAISH")
AXES = ("X", "Y")
TOL = 1e-6
SMALL_SHARE = 0.05  # reporting threshold for DC rows, not a code value


def fck_from_material(name):
    """Characteristic strength in MPa from an 'M<grade>' material name, else None.

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    match = re.fullmatch(r"M(\d+(?:\.\d+)?)", str(name or "").strip())
    return float(match.group(1)) if match else None


def bending(axis):
    """(moment component, sign) giving a positive overturning moment for a positive load along axis.

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    return (1, 1.0) if axis == "X" else (0, -1.0)


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def geometry(data, sets=None, plan=None):
    """Piers, levels and lintels of an assembled model (no solver).

    sets: wall_sets.wall_sets(data); plan: lintel_beam_hinge_plan(data, 'TBI', with_demand=False).

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
    from components.model.wall_sets import wall_sets
    sets = wall_sets(data) if sets is None else sets
    plan = lintel_beam_hinge_plan(data, "TBI", with_demand=False) if plan is None else plan
    piers = {k: v["objects"] for k, v in sets.items() if v["kind"] == "PIER"}
    if len(piers) < 2:
        raise ValueError("A coupled wall needs at least two piers")
    coords = {int(n): xyz for n, xyz in data["nodes"].items()}
    thickness, materials, pier_nodes = {}, set(), {p: set() for p in piers}
    owner = {o: p for p, objs in piers.items() for o in objs}
    for cell in data["shells"]:
        obj = str(cell["object"])
        if cell["category"] != "SHEAR WALL":
            continue
        thickness.setdefault(obj, float(cell["properties"]["thickness"]))
        if obj in owner:
            pier_nodes[owner[obj]].update(int(n) for n in cell["nodes"])
        if obj in plan:
            materials.add(cell["properties"].get("material"))
    base = min(coords[n][2] for nodes in pier_nodes.values() for n in nodes)
    top = max(coords[n][2] for nodes in pier_nodes.values() for n in nodes)
    floors = sorted({round(g["master_xyz"][2], 9) for g in data["diaphragms"]})
    levels = [base] + [z for z in floors if base + TOL < z < top - TOL]
    lintels = {}
    for oid, r in plan.items():
        ax = r["axis"]
        sides = {}
        for side, nodes in (("L", (r["left_bottom"], r["left_top"])), ("R", (r["right_bottom"], r["right_top"]))):
            home = [p for p, ns in pier_nodes.items() if all(int(n) in ns for n in nodes)]
            if len(home) != 1:
                raise ValueError(f"Lintel {oid}: the {side} jamb belongs to {len(home)} piers")
            bottom, top = (int(n) for n in nodes)
            if coords[top][2] - coords[bottom][2] < TOL:
                raise ValueError(f"Lintel {oid}: the {side} jamb has no height")
            sides[side] = dict(pier=home[0], jamb=[bottom, top])
        stations = r.get("header_stations")
        cut = sorted({int(n) for n in (stations[len(stations) // 2] if stations else (r["mid_bottom"], r["mid_top"]))})
        lintels[oid] = dict(object=oid, story=r["story"], spandrel=r["spandrel"], axis=ax,
                            s_mid=0.5 * (r["s_left"] + r["s_right"]), ln_m=r["ln_m"], depth_m=r["depth_m"],
                            tw_m=r["tw_m"], e_kpa=r["e_kpa"], nu=r["nu"], z_bottom=r["z_bottom"], z_top=r["z_top"],
                            cut_nodes=cut, left=sides["L"], right=sides["R"])
    return dict(piers=piers, pier_nodes={p: sorted(v) for p, v in pier_nodes.items()}, levels=levels,
                thickness=thickness, coords=coords, lintels=lintels, lintel_materials=sorted(m for m in materials if m))


def cut_plan(geo, element_map, element_nodes, shell_lintels=True):
    """Wall elements just above each level, their nodes on the cut and the gross section of the cut.

    element_map: {'AREA:<object>': [tags]}; element_nodes: {tag: [node tags]}. shell_lintels: also find the
    lintel panels left of each mid-span cut (False for the beam-hinge model, whose spring is read directly).

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    coords, plan = geo["coords"], {}
    for pier, objects in geo["piers"].items():
        rows = []
        for level, z in enumerate(geo["levels"]):
            items, area, moment = [], 0.0, [0.0, 0.0, 0.0]
            for obj in objects:
                for tag in element_map.get("AREA:" + obj, ()):
                    nodes = [int(n) for n in element_nodes[tag]]
                    zmin = min(coords[n][2] for n in nodes)
                    if abs(zmin - z) > TOL:
                        continue
                    bottom = [n for n in nodes if abs(coords[n][2] - z) < TOL]
                    if len(bottom) != 2:
                        raise ValueError(f"Pier {pier}: element {tag} does not have one horizontal bottom edge")
                    a, b = (coords[n] for n in bottom)
                    piece = math.dist(a, b) * geo["thickness"][obj]
                    area += piece
                    for i in range(3):
                        moment[i] += piece * 0.5 * (a[i] + b[i])
                    items.append((int(tag), bottom))
            if not items:
                raise ValueError(f"Pier {pier} has no wall element just above level {z:g} m")
            rows.append(dict(level=level, z=z, items=items, area_m2=area, centre=[m / area for m in moment]))
        plan[pier] = rows
    for oid, lintel in (geo["lintels"].items() if shell_lintels else ()):
        tags = element_map.get("AREA:" + oid, ())
        left = []
        for tag in tags:
            nodes = [int(n) for n in element_nodes[tag]]
            if sum(coords[n][lintel["axis"]] for n in nodes) / len(nodes) < lintel["s_mid"] - TOL:
                left.append((int(tag), [n for n in nodes if n in lintel["cut_nodes"]]))
        lintel["left_panels"] = [row for row in left if row[1]]
    return plan


def _resultant(ops, items, centre, coords):
    force, moment = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    for tag, nodes in items:
        values, enodes = ops.eleForce(tag), [int(n) for n in ops.eleNodes(tag)]
        if len(values) != 6 * len(enodes):
            raise ValueError(f"Element {tag} does not report six end forces per node")
        for n in nodes:
            i = enodes.index(n)
            f = [-v for v in values[6 * i:6 * i + 3]]
            m = [-v for v in values[6 * i + 3:6 * i + 6]]
            arm = _cross(_sub(coords[n], centre), f)
            for k in range(3):
                force[k] += f[k]
                moment[k] += arm[k] + m[k]
    return force, moment


def measure(ops, geo, plan, hinge_tags=None):
    """Pier resultants, group moment per level and lintel shear, chord and rotation in the current state.

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    coords, out = geo["coords"], dict(piers={}, groups=[], lintels={})
    for pier, rows in plan.items():
        out["piers"][pier] = [_resultant(ops, r["items"], r["centre"], coords) for r in rows]
    for level, z in enumerate(geo["levels"]):
        areas = [plan[p][level]["area_m2"] for p in plan]
        centre = [sum(plan[p][level]["centre"][i] * a for p, a in zip(plan, areas)) / sum(areas) for i in range(3)]
        moment = [0.0, 0.0, 0.0]
        for p in plan:
            f, m = out["piers"][p][level]
            arm = _cross(_sub(plan[p][level]["centre"], centre), f)
            for k in range(3):
                moment[k] += m[k] + arm[k]
        out["groups"].append(dict(centre=centre, moment=moment))
    for oid, lintel in geo["lintels"].items():
        if hinge_tags:
            shear = -float(ops.eleForce(hinge_tags[oid])[2])
        else:
            if not lintel.get("left_panels"):
                raise ValueError(f"Lintel {oid} has no shell panel left of its mid-span cut")
            shear = 0.0
            for tag, nodes in lintel["left_panels"]:
                values, enodes = ops.eleForce(tag), [int(n) for n in ops.eleNodes(tag)]
                shear += sum(values[6 * enodes.index(n) + 2] for n in nodes)
        ax, slopes, uz = lintel["axis"], [], {}
        for side in ("left", "right"):
            bottom, top = lintel[side]["jamb"]
            uz[side] = 0.5 * (ops.nodeDisp(bottom, 3) + ops.nodeDisp(top, 3))
            # slope d(uz)/ds of the beam end section, the vertical jamb line rotating in the wall plane
            slopes.append(-(ops.nodeDisp(top, ax + 1) - ops.nodeDisp(bottom, ax + 1)) / (coords[top][2] - coords[bottom][2]))
        chord = (uz["right"] - uz["left"]) / lintel["ln_m"]
        out["lintels"][oid] = dict(shear_kN=shear, chord_rad=chord, rotation_rad=chord - 0.5 * (slopes[0] + slopes[1]))
    return out


def flatten(geo, state, axis):
    """Signed scalars of one solved state for modal combination.

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    comp, sign = bending(axis)
    d = "XY".index(axis)
    values = {}
    for pier, rows in state["piers"].items():
        for level, (f, m) in enumerate(rows):
            values[f"pier|{pier}|{level}|V"] = f[d]
            values[f"pier|{pier}|{level}|N"] = f[2]
            values[f"pier|{pier}|{level}|M"] = sign * m[comp]
    for level, g in enumerate(state["groups"]):
        values[f"group|{level}|M"] = sign * g["moment"][comp]
    for oid, row in state["lintels"].items():
        for key in ("shear_kN", "chord_rad", "rotation_rad"):
            values[f"lintel|{oid}|{key}"] = row[key]
    return values


def coupling_rows(geo, state, axis, storey_forces):
    """Degree of coupling, wall shares and beam-to-pier axial transfer for one static load case.

    storey_forces: [(z, F_kN)] applied along axis at the floor masters.

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    comp, sign = bending(axis)
    d = "XY".index(axis)
    rows = []
    for level, z in enumerate(geo["levels"]):
        above = [(zj, f) for zj, f in storey_forces if zj > z + TOL]
        shear = sum(f for _, f in above)
        applied = sum(f * (zj - z) for zj, f in above)
        piers = {p: state["piers"][p][level] for p in state["piers"]}
        wall_shear = sum(f[d] for f, _ in piers.values())
        group = sign * state["groups"][level]["moment"][comp]
        own = sum(sign * m[comp] for _, m in piers.values())
        transfer = {}
        for p, (f, _) in piers.items():
            beams = 0.0
            for oid, lintel in geo["lintels"].items():
                if lintel["z_bottom"] <= z + TOL:
                    continue
                v = state["lintels"][oid]["shear_kN"]
                beams += v if lintel["left"]["pier"] == p else -v if lintel["right"]["pier"] == p else 0.0
            transfer[p] = dict(N_kN=f[2], beam_shear_sum_kN=beams)
        rows.append(dict(level=level, z_m=z, storey_shear_kN=shear, applied_overturning_kNm=applied,
                         wall_shear_kN=wall_shear, wall_shear_share=wall_shear / shear if shear else None,
                         wall_overturning_kNm=group, pier_moment_sum_kNm=own,
                         axial_couple_kNm=group - own,
                         degree_of_coupling=(group - own) / group if abs(group) > TOL else None,
                         wall_overturning_share=group / applied if applied else None,
                         note=_coupling_note(group, applied), piers=transfer))
    return rows


def _coupling_note(group, applied):
    """Rows where DC is not a meaningful ratio: reversed, or walls carry under SMALL_SHARE of the overturning."""
    if group * applied < 0:
        return "WALL_OVERTURNING_REVERSED"
    if applied and abs(group / applied) < SMALL_SHARE:
        return "WALL_OVERTURNING_SMALL"
    return ""


def _static_setup(ops):
    ops.wipeAnalysis()
    ops.system("UmfPack")
    ops.numberer("RCM")
    ops.constraints("Transformation")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")


def _solve_pattern(ops, tag, loads):
    ops.timeSeries("Constant", tag)
    ops.pattern("Plain", tag, tag)
    for node, f in loads:
        ops.load(node, *f)
    if ops.analyze(1) != 0:
        raise RuntimeError(f"Static solve failed for pattern {tag}")


def _clear_pattern(ops, tag):
    ops.remove("loadPattern", tag)
    ops.remove("timeSeries", tag)
    ops.reset()


def spectrum_config(config):
    """Validate the spectrum JSON (limit state, soil, Z, I, R_mu, Omega, damping, adopted T1_X and T1_Y).

    [REF components/model/lintel_demand_opensees.py spectrum_inputs]
    """
    from components.model.lintel_demand_opensees import spectrum_inputs
    cfg = spectrum_inputs(config)
    for key in ("T1_X", "T1_Y", "Z", "I", "rmu", "omegau", "omegas"):
        value = config.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Spectrum {key} must be a finite positive number")
        cfg[key] = float(value)
    return cfg


def esm_forces(folder, cfg, axis):
    """NBC 105:2025 equivalent static storey forces at the floor masters, from the export's storey weights.

    [REF components/equivalent_static/code_basis.py calculate_esm] [REF NBC105-2025 §6, printed pp. 38-39]
    """
    from components.equivalent_static.calculation_and_gui import read_story_csv
    from components.equivalent_static.code_basis import calculate_esm
    folder = Path(folder)
    manifest = json.loads((folder / "OpenSees_Export_Manifest_V118.json").read_text(encoding="utf-8-sig"))
    stories = read_story_csv(folder / manifest["esm_story_weight_csv"])
    esm = calculate_esm(stories, period_s=cfg["T1_" + axis], soil_type=cfg["soil"], zoning_factor_z=cfg["Z"],
                        importance_factor_i=cfg["I"], limit_state=cfg["limit_state"], r_mu=cfg["rmu"],
                        omega_u=cfg["omegau"], omega_s=cfg["omegas"], irregular=True, diagnostic_reference=True)
    rows = [(int(r["master_node_tag"]), float(r["lateral_force_kN"])) for r in esm["stories"]]
    return esm, rows


def analyse(ops, built, geo, plan, folder, cfg, nmodes):
    """Equivalent static per axis, then modal response spectrum per axis, on the open elastic domain.

    [REF docs/source/components/validation/coupled_wall.py.md] [REF NBC105-2025 §§6, 7.2-7.5, printed pp. 38-41]
    """
    from components.model.lintel_demand_opensees import cqc_combine, cqc_matrix
    from components.nbc105.clause_07_modal_response_spectrum import (
        force_scale_factor, modal_combination_readiness, modal_participation_profile)
    from components.nbc105.constants import GRAVITY_M_S2
    from components.response_spectrum.model_analysis import design_cd
    from components.shared.eigen_solver import solve_eigen

    hinge = built.get("lintel_hinge_tags") or None
    if hinge is not None and set(hinge) != set(geo["lintels"]):
        raise ValueError("Expected one mid-span spring per lintel")
    for tag in ops.getPatterns():
        ops.remove("loadPattern", tag)
    if ops.getPatterns():
        raise RuntimeError("Could not isolate the earthquake loads")
    z_of = {int(n): ops.nodeCoord(n)[2] for n in ops.getNodeTags()}
    result = dict(esm={}, rsa={})
    # A sparse system first: the builder's default profile system overflows on finer wall meshes
    # (wall_max_cell_size_m) when the eigen call sizes it.
    _static_setup(ops)
    omegas = [math.sqrt(e) for e in solve_eigen(ops, nmodes)]
    periods = [2 * math.pi / w for w in omegas]
    if "MISSING_MASS_CORRECTION_NOT_VERIFIED" in modal_combination_readiness(
            mass_percent=0, highest_frequency_hz=1 / min(periods))["missing"]:
        raise ValueError("Modes at or above 33 Hz need a missing-mass correction before CQC")
    _static_setup(ops)
    for axis in AXES:
        esm, forces = esm_forces(folder, cfg, axis)
        dof = "XY".index(axis)
        missing = [n for n, _ in forces if n not in z_of]
        if missing:
            raise ValueError(f"Storey-weight master nodes {missing[:3]} are not in the model")
        loads = [(n, [f if i == dof else 0.0 for i in range(6)]) for n, f in forces]
        _solve_pattern(ops, 8_200_001 + dof, loads)
        state = measure(ops, geo, plan, hinge)
        _clear_pattern(ops, 8_200_001 + dof)
        result["esm"][axis] = dict(base_shear_kN=esm["base_shear_kN"], period_s=cfg["T1_" + axis],
                                   rows=coupling_rows(geo, state, axis, [(z_of[n], f) for n, f in forces]),
                                   lintels={o: r["shear_kN"] for o, r in state["lintels"].items()})
    rho = cqc_matrix(omegas, cfg["damping"])
    mass = {n: ops.nodeMass(n) for n in ops.getNodeTags()}
    mass = {n: m for n, m in mass.items() if any(m)}
    for axis in AXES:
        dof = "XY".index(axis)
        total = math.fsum(m[dof] for m in mass.values())
        modal, base, participation = [], [], []
        for mode, period in enumerate(periods, 1):
            phi = {n: ops.nodeEigenvector(n, mode) for n in mass}
            den = math.fsum(m[d] * phi[n][d] ** 2 for n, m in mass.items() for d in range(6))
            num = math.fsum(m[dof] * phi[n][dof] for n, m in mass.items())
            gamma = num / den
            participation.append(100 * num * gamma / total)
            sa = design_cd(period, cfg) * GRAVITY_M_S2
            loads = [(n, [m[d] * phi[n][d] * gamma * sa for d in range(6)]) for n, m in mass.items()]
            base.append(math.fsum(f[dof] for _, f in loads))
            _solve_pattern(ops, 8_100_000 + 2 * mode + dof, loads)
            modal.append(flatten(geo, measure(ops, geo, plan, hinge), axis))
            _clear_pattern(ops, 8_100_000 + 2 * mode + dof)
        combined = {k: cqc_combine([m[k] for m in modal], rho) for k in modal[0]}
        raw = cqc_combine(base, rho)
        scale = force_scale_factor(result["esm"][axis]["base_shear_kN"], raw)
        profile = modal_participation_profile(participation, direction=axis)
        result["rsa"][axis] = dict(values=combined, base_shear_kN=raw, force_scale=scale,
                                   mass_ratio=profile["total_percent"] / 100,
                                   mass_90_met=profile["minimum_90_percent_met"],
                                   first_mode_90=profile["first_mode_meeting_90_percent"])
    result.update(periods_s=periods, modes=len(periods))
    return result


def lintel_rows(geo, analysed, cfg, *, fck, fck_source, fy, alpha, basis):
    """Per lintel: design shear and stress, the Annex A section 5.5.2(a) trigger, and the rotation screen.

    The rotation screen (basis 'TBI' or 'NAISH') needs the beam-hinge model, whose lintel stiffness is the one
    the yield rotation uses; basis None (shell lintels) reports the rotation without the screen.

    [REF NBC105-2025 Annex A §5.5.2(a), printed p.78] [REF NBC105-2025 §5.5.1.1, printed p.36]
    [REF L112 Naish et al. 2013 Table 5, repo citation]
    """
    from components.nbc105.annex_a_rc_detailing import coupling_beam_diagonal_required
    from components.nbc105.clause_05_dynamic_characteristics import uls_design_deflection
    from components.sections.lintel_diagonal_design import hinge_for_demand, trigger_shear_kN
    rows = []
    for oid, lintel in geo["lintels"].items():
        per = {}
        for axis in AXES:
            rsa = analysed["rsa"][axis]
            v_raw = rsa["values"][f"lintel|{oid}|shear_kN"]
            rot = rsa["values"][f"lintel|{oid}|rotation_rad"]
            per[axis] = dict(v=v_raw * rsa["force_scale"], rot_raw=rot, v_raw=v_raw,
                             rot=uls_design_deflection(rot, cfg["rmu"]) if cfg["limit_state"] == "ULS" else rot)
        gov = max(AXES, key=lambda a: per[a]["v"])
        v, rot = per[gov]["v"], per[gov]["rot"]
        ln, depth, tw = lintel["ln_m"], lintel["depth_m"], lintel["tw_m"]
        tau = v / (1000.0 * tw * depth)
        trigger_v, trigger_tau = trigger_shear_kN(fck_mpa=fck, ln_m=ln, depth_m=depth, tw_m=tw)
        row = dict(object=oid, story=lintel["story"], spandrel=lintel["spandrel"], z_bottom_m=lintel["z_bottom"],
                   left_pier=lintel["left"]["pier"], right_pier=lintel["right"]["pier"],
                   v_esm_X_kN=analysed["esm"]["X"]["lintels"][oid], v_esm_Y_kN=analysed["esm"]["Y"]["lintels"][oid],
                   v_rsa_X_kN=per["X"]["v"], v_rsa_Y_kN=per["Y"]["v"], governing_axis=gov, v_design_kN=v,
                   tau_ve_mpa=tau, trigger_tau_mpa=trigger_tau, trigger_shear_kN=trigger_v,
                   diagonals_required=coupling_beam_diagonal_required(
                       shear_stress_mpa=tau, fck_mpa=fck, clear_span_mm=ln * 1000.0, depth_mm=depth * 1000.0),
                   fck_mpa=fck, fck_source=fck_source, rotation_design_rad=rot,
                   rotation_design_max_axis_rad=max(per[a]["rot"] for a in AXES))
        if basis is None:
            row.update(rotation_basis=None, rotation_screen="NOT_APPLICABLE_SHELL_LINTEL")
        elif v > 0 and per[gov]["v_raw"] > 0:
            hinge = hinge_for_demand(vu_kN=v, fck_mpa=fck, fy_mpa=fy, alpha_deg=alpha, ln_m=ln, depth_m=depth,
                                     tw_m=tw, e_kpa=lintel["e_kpa"], nu=lintel["nu"], basis=basis, tau_ve_mpa=tau)
            vn = hinge["design"]["vn_nominal_kN"]
            # rotation per unit spring shear of this model (elastic stage), so yield is where the spring reaches Vn
            yield_rot = vn * per[gov]["rot_raw"] / per[gov]["v_raw"]
            plastic = max(0.0, rot - yield_rot)
            t5 = hinge["backbone"]["table5"]
            row.update(vn_candidate_kN=vn, yield_rotation_rad=yield_rot, plastic_rotation_rad=plastic,
                       naish_a_rad=t5["a"], naish_b_rad=t5["b"], plastic_over_a=plastic / t5["a"],
                       plastic_over_b=plastic / t5["b"], rotation_basis=basis,
                       rotation_screen="ELASTIC" if plastic == 0 else "WITHIN_A" if plastic <= t5["a"]
                       else "BETWEEN_A_AND_B" if plastic <= t5["b"] else "BEYOND_B")
        rows.append(row)
    return rows


def pier_rows(geo, analysed):
    """Pier forces per level: equivalent static (signed) and scaled response spectrum (CQC).

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    rows = []
    for axis in AXES:
        rsa = analysed["rsa"][axis]
        for erow in analysed["esm"][axis]["rows"]:
            level = erow["level"]
            for pier, t in erow["piers"].items():
                values = rsa["values"]
                rows.append(dict(axis=axis, pier=pier, level=level, z_m=erow["z_m"],
                                 esm_N_kN=t["N_kN"], esm_beam_shear_sum_kN=t["beam_shear_sum_kN"],
                                 beam_transfer_ratio=t["beam_shear_sum_kN"] / t["N_kN"] if abs(t["N_kN"]) > 1.0 else None,
                                 rsa_V_kN=values[f"pier|{pier}|{level}|V"] * rsa["force_scale"],
                                 rsa_N_kN=values[f"pier|{pier}|{level}|N"] * rsa["force_scale"],
                                 rsa_M_kNm=values[f"pier|{pier}|{level}|M"] * rsa["force_scale"]))
    return rows


def run_export(folder, cfg, *, lintel_model="SHELL", nmodes=30, fck=None, fy=None, alpha=None, scratch_dir=None):
    """Build one export elastic and unloaded with the chosen lintel model, analyse, wipe.

    [REF docs/source/components/validation/coupled_wall.py.md]
    """
    from components.model.assembly import build_complete_model
    from components.model.lintel_beam_hinge import ALPHA_DEG_DEFAULT, FY_MPA_DEFAULT, model_identity
    from components.model.lintel_demand_opensees import _converted_model
    from components.shared.eigen_solver import validated_mode_count
    import openseespy.opensees as ops

    if lintel_model not in LINTEL_MODELS:
        raise ValueError(f"Lintel model must be one of {LINTEL_MODELS}")
    folder = Path(folder)
    nmodes = validated_mode_count(nmodes)
    data = json.loads((folder / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    geo = geometry(data)
    grades = {fck_from_material(m) for m in geo["lintel_materials"]}
    if fck is None:
        if len(grades) != 1 or None in grades:
            raise ValueError(f"Cannot read one concrete grade from lintel materials {geo['lintel_materials']}; pass fck")
        fck, fck_source = grades.pop(), f"lintel material grade {geo['lintel_materials'][0]} (characteristic strength)"
    else:
        fck_source = "user supplied"
    identity = model_identity(folder)
    basis = None if lintel_model == "SHELL" else lintel_model
    try:
        with TemporaryDirectory(dir=scratch_dir) as scratch, \
                (_converted_model(lintel_model) if lintel_model != "SHELL" else nullcontext()):
            map_path = Path(scratch) / "element_map.json"
            built = build_complete_model(folder, mode="elastic", preload=False, limit_state=cfg["limit_state"],
                                         element_map_output=map_path)
            element_map = json.loads(map_path.read_text(encoding="utf-8"))
        tags = {t for o in geo["piers"].values() for obj in o for t in element_map.get("AREA:" + obj, ())}
        if lintel_model == "SHELL":
            tags |= {t for oid in geo["lintels"] for t in element_map.get("AREA:" + oid, ())}
        plan = cut_plan(geo, element_map, {t: ops.eleNodes(t) for t in tags}, shell_lintels=lintel_model == "SHELL")
        analysed = analyse(ops, built, geo, plan, folder, cfg, nmodes)
    finally:
        ops.wipe()
    if identity != model_identity(folder):
        raise RuntimeError("Model changed during the coupled-wall analysis")
    lintels = lintel_rows(geo, analysed, cfg, fck=fck, fck_source=fck_source,
                          fy=FY_MPA_DEFAULT if fy is None else fy, alpha=ALPHA_DEG_DEFAULT if alpha is None else alpha,
                          basis=basis)
    return dict(export=str(folder), lintel_model=lintel_model, identity=identity, input_identity=built["input_identity"],
                support_case=built["gravity_support_strategy"], seismic_mass_policy=built["seismic_mass_policy"],
                levels=geo["levels"], piers={p: len(v) for p, v in geo["piers"].items()},
                periods_s=analysed["periods_s"], modes=analysed["modes"],
                esm={a: {k: v for k, v in r.items() if k != "lintels"} for a, r in analysed["esm"].items()},
                rsa={a: {k: v for k, v in r.items() if k != "values"} for a, r in analysed["rsa"].items()},
                lintels=lintels, piers_by_level=pier_rows(geo, analysed), status=STATUS)
