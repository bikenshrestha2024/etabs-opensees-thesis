"""Solve equivalent-static and spectrum combinations at the physical foundations.

[REF docs/source/components/nbc105/linear_foundation_combinations.py.md]
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from components.equivalent_static.calculation_and_gui import read_story_csv
from components.equivalent_static.code_basis import calculate_esm
from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.opensees_nbc_sync import _source_snapshot
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs, write_table
from components.inputs.project_workbooks import import_project_inputs, require_source_state
from components.model.assembly import build_complete_model
from components.model.load_case_purpose import require_seismic_build_report
from components.model.damper_hosts import hosts_for_case
from components.model.support_case_contract import require_runtime_support_case, solver_reaction_support_tags
from components.nbc105.clause_05_dynamic_characteristics import (
    RC_DUAL_SHEAR_WALL_ROW, adopted_period_s, empirical_period_s, rayleigh_period_s,
)
from components.nbc105.clause_07_modal_response_spectrum import force_scale_factor
from components.nbc105.clause_07_missing_mass import MISSING_MASS_CUTOFF_HZ, zpa_period_s
from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as _T5_1  # Table 5-1, printed p. 30
from components.nbc105.linear_combination_schedule import (
    FOUNDATION_RECEIPT, FOUNDATION_STATES, build_schedule, write_schedule,
)
from components.nonlinear_time_history.source_model_handoff import (
    source_file_fingerprints, stage_existing_model_sources,
)
from components.response_spectrum.model_analysis import combine, cqc_matrix, design_cd
from components.shared.eigen_solver import solve_eigen
from components.nbc105.wall_section_actions import WallSections
from components.nonlinear_time_history.wall_steel_plates import concrete_basis
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case


COMPONENTS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
MEMBER_COMPONENTS = ("P_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm")
MEMBER_ACTIONS = "Native_Member_Actions.csv"
MEMBER_ENVELOPES = "Native_Member_Component_Envelopes.csv"
WALL_ACTIONS = "Native_Wall_Section_Actions.csv"
# Vertical load of the capacity-design beam shear: 1.0 dead + 0.5 live [REF NBC105-2025 Annex A §4.1.3(e), p.63]
CAPACITY_GRAVITY = "Native_Member_Gravity_1.0D_0.5L.csv"
AXES = ("X", "Y")
ECCENTRICITY = {"Eplus": 1., "Eminus": -1.}
SITE_KEYS = ("soil", "Z", "I", "rmu", "omegau", "omegas")
_STATIC_TAG = 990001


def _vectors(payload, factors):
    loads = {}
    for pattern, factor in factors.items():
        for tag, v in payload["unfactored_patterns"][pattern].items():
            values = loads.setdefault(int(tag), np.zeros(6))
            values += factor * np.asarray(v, dtype=float)
    return loads


def _resultant(vectors, xyz):
    force = np.sum(vectors[:, :3], axis=0)
    moment = np.sum(vectors[:, 3:] + np.cross(xyz, vectors[:, :3]), axis=0)
    return np.concatenate([force, moment])


def _reactions(ops, supports):
    ops.reactions()
    values = np.asarray([ops.nodeReaction(tag) for tag in supports])
    if values.shape != (len(supports), 6) or not np.isfinite(values).all():
        raise ValueError("Missing or nonfinite six-component foundation reactions.")
    return values


def _clean_state(ops):
    for tag in ops.getPatterns():
        ops.remove("loadPattern", tag)
    ops.remove("timeSeries", _STATIC_TAG)
    ops.reset()
    ops.wipeAnalysis()


def _solve_static(ops, supports, coords, loads, displacements=()):
    _clean_state(ops)
    ops.timeSeries("Linear", _STATIC_TAG)
    ops.pattern("Plain", _STATIC_TAG, _STATIC_TAG)
    for node, vec in loads.items():
        ops.load(node, *vec)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1):
        raise RuntimeError("The first-order OpenSees solve failed.")
    response = _reactions(ops, supports)
    applied = _resultant(np.asarray(list(loads.values())), np.asarray([coords[tag] for tag in loads]))
    restored = _resultant(response, np.asarray([coords[tag] for tag in supports]))
    # Balance all six global actions about the same origin. Use absolute
    # force/moment tolerances for channels whose resultant is near zero.
    if not np.allclose(applied, -restored, rtol=1e-7, atol=.005):
        raise RuntimeError(f"32-support equilibrium failed: {(applied + restored).tolist()}")
    return response, [ops.nodeDisp(tag, dof) for tag, dof in displacements]


def _floor_geometry(payload, groups):
    widths = {}
    for axis, perpendicular in (("X", 1), ("Y", 0)):
        widths[axis] = []
        for group in groups:
            coordinates = [payload["nodes"][str(n)][perpendicular] for n in group["slave_node_tags"]]
            widths[axis].append(max(coordinates) - min(coordinates))
    return widths


def _esm_loads(esm, axis_index, widths, ecc_sign):
    loads = {}
    for story, width in zip(esm["stories"], widths, strict=True):
        force = float(story["lateral_force_kN"])
        v = np.zeros(6)
        v[axis_index] = force
        v[5] = (-1 if axis_index == 0 else 1) * ecc_sign * .05 * width * force
        loads[int(story["master_node_tag"])] = v
    return loads


def entered_site(values):
    """Check site and system values typed by the user. They replace workbook values for that run only.

    [REF NBC105-2025 §§4.1.2, 4.1.4, 4.1.5, 5.1.2, 5.4.1, printed pp. 22–24, 26, 28–30, 33–34 and
    docs/source/components/nbc105/linear_foundation_combinations.py.md]
    """
    from components.nbc105.clause_04_seismic_hazard import validate_zoning_factor

    unknown = set(values) - {*SITE_KEYS, "aw_x_m2", "aw_y_m2"}
    missing = [key for key in SITE_KEYS if values.get(key) in (None, "")]
    if unknown or missing:
        raise ValueError(f"Site inputs need {', '.join(SITE_KEYS)}. Missing: {missing}. Unknown: {sorted(unknown)}.")
    site = {key: float(values[key]) for key in SITE_KEYS if key != "soil"}
    site["soil"] = str(values["soil"]).strip().upper()
    if site["soil"] not in ("A", "B", "C", "D"):
        raise ValueError("Soil type must be A, B, C or D.")
    validate_zoning_factor(site["Z"])
    areas = {axis: values.get(f"aw_{axis.lower()}_m2") for axis in AXES}
    areas = {axis: float(area) for axis, area in areas.items() if area not in (None, "")}
    if not all(np.isfinite(v) and v > 0 for k, v in {**site, **areas}.items() if k != "soil"):
        raise ValueError("Site, system and wall-area inputs must be positive numbers.")
    return site, areas


def _site_inputs(case, state, entered=None):
    source = _source_snapshot(case.root, state)
    if (source["source_edb_sha256"] != case.source_edb_sha256
            or source["assembled_model_sha256"] != case.model_sha256):
        raise ValueError("The NBC period inputs do not match the selected export.")
    from components.model.run_all_checks import study_wall_areas

    config_path = getattr(case, "config_path", None)
    config = json.loads(config_path.read_bytes()) if config_path else {}
    trial = study_wall_areas(config, entered)
    areas = dict(trial or source["aw_candidate_m2"])
    if entered is None:
        values = import_project_inputs(Path(__file__).resolve().parents[2], case.root, state,
                                       structural_system_row=RC_DUAL_SHEAR_WALL_ROW)["values"]
        missing = [key for key in SITE_KEYS if values.get(key) in (None, "")]
        if missing:
            raise ValueError(f"No matched workbook gives {', '.join(missing)} for this export. "
                             "Enter the site values (--site FILE, or Run all checks).")
        site = {k: float(values[k]) for k in SITE_KEYS if k != "soil"}
        site.update(soil=values["soil"], structural_system_rows=values["structural_system_rows"],
                    structural_system_basis=values["structural_system_basis"])
    else:
        site, typed = entered_site(entered)
        if not trial:
            areas.update(typed)
        site["basis"] = "ENTERED_BY_USER"
    source = dict(source, aw_candidate_m2=areas)
    if trial:
        source["aw_evidence"] = {axis: dict(basis="core_trial.aw_m2", selected_m2=value,
                                             diagnostic=source["aw_evidence"].get(axis))
                                 for axis, value in areas.items()}
    if not all(areas.get(a, 0) for a in AXES):
        raise ValueError("The selected case has no source-screened wall Aw in both directions.")
    return site, {key: source[key] for key in
                  ("seismic_height_m", "aw_candidate_m2", "aw_evidence", "source_parameters")}


def _esm_basis(ops, supports, coords, stories, widths, site, wall, state, member_sample=None):
    records, axes = {}, {}
    for index, axis in enumerate(AXES):
        empirical = empirical_period_s(wall["seismic_height_m"], "concrete shear-wall",
                                       wall["aw_candidate_m2"][axis])
        inputs = dict(soil_type=site["soil"], zoning_factor_z=site["Z"], importance_factor_i=site["I"],
                      limit_state=state, r_mu=site["rmu"], omega_u=site["omegau"],
                      omega_s=site["omegas"], diagnostic_reference=True)
        seed = calculate_esm(stories, period_s=empirical, **inputs)
        locations = [(int(r["master_node_tag"]), index + 1) for r in stories]
        _, disp = _solve_static(ops, supports, coords, _esm_loads(seed, index, widths[axis], 0), locations)
        weights = [r["seismic_weight_kN"] for r in seed["stories"]]
        forces = [r["lateral_force_kN"] for r in seed["stories"]]
        rayleigh = rayleigh_period_s(weights, disp, forces)
        period = adopted_period_s(empirical, rayleigh)["adopted_s"]
        adopted = calculate_esm(stories, period_s=period, **inputs)
        axes[axis] = dict(empirical_s=empirical, rayleigh_s=rayleigh, adopted_s=period,
                          seismic_weight_kN=adopted["total_seismic_weight_kN"],
                          base_shear_kN=adopted["base_shear_kN"],
                          eligible=adopted["code_eligible"], eligibility=adopted["esm_eligibility"])
        print(f"[ESM] {axis} T={period:.5f} s; V={adopted['base_shear_kN']:.1f} kN.", flush=True)
        for ecc, sign in ECCENTRICITY.items():
            loads = _esm_loads(adopted, index, widths[axis], sign)
            reactions = _solve_static(ops, supports, coords, loads)[0]
            records[(axis, ecc)] = (reactions, loads, member_sample() if member_sample else None)
    return records, axes


def _mrsm_basis(ops, supports, coords, stories, widths, site, esm_axes, state, modes, member_sample=None, collect=None):
    _clean_state(ops)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    # wipeAnalysis also removed the static system. Avoid an implicit ProfileSPD
    # allocation during domainChanged before the PythonSparse eigen callback.
    ops.system("UmfPack")
    omega = np.sqrt(solve_eigen(ops, modes))
    props = ops.modalProperties("-return")
    frequencies = omega / (2 * np.pi)
    active = frequencies < MISSING_MASS_CUTOFF_HZ
    mass_pct = np.asarray([props["partiMassRatiosM" + a] for a in AXES])[:, active].sum(axis=1)
    if len(omega) != modes or any(mass_pct < 90.):
        raise ValueError(f"MRSM needs at least 90% mass participation below 33 Hz: {mass_pct}")
    factors = np.asarray([props["partiFactor" + dof]
                          for dof in ("MX", "MY", "MZ", "RMX", "RMY", "RMZ")])
    effective = np.asarray([props["partiMass" + dof] for dof in ("MX", "MY", "MZ", "RMX", "RMY", "RMZ")])
    informative = abs(factors) > .001
    if not np.allclose(effective[informative], factors[informative] ** 2, rtol=5e-5, atol=1e-7):
        raise ValueError("The modal basis failed the unit generalized mass check.")
    master_tags = [int(r["master_node_tag"]) for r in stories]
    floor_mass = np.asarray([float(r["dead_load_kN"]) + _T5_1["storage_live"] * float(r["storage_live_load_kN"])
                             + _T5_1["other_live"] * float(r["other_live_load_kN"]) for r in stories]) / GRAVITY_M_S2
    cfg = dict(site, limit_state=state)
    cases = {(axis, ecc): [] for axis in AXES for ecc in ECCENTRICITY}
    member_modes = {key: [] for key in cases} if member_sample else {}
    mass_nodes = {tag: np.asarray(ops.nodeMass(tag)) for tag in ops.getNodeTags()}
    mass_nodes = {tag: mass for tag, mass in mass_nodes.items() if np.any(mass) or tag in master_tags}
    tags = list(mass_nodes)
    index_by_tag = {tag: j for j, tag in enumerate(tags)}
    master_indices = [index_by_tag[tag] for tag in master_tags]
    mass = np.asarray(list(mass_nodes.values()))
    input_torques = {axis: (-1 if axis == "X" else 1) * .05 * floor_mass * widths[axis] for axis in AXES}
    residual = {}
    for index, axis in enumerate(AXES):
        for ecc, sign in ECCENTRICITY.items():
            influence = np.zeros_like(mass)
            influence[:, index] = mass[:, index]
            influence[master_indices, 5] += sign * input_torques[axis]
            residual[(axis, ecc)] = influence
    support_xyz = np.asarray([coords[tag] for tag in supports])
    modes_used = 0
    balance_max_kN = 0.
    member_mode_reference = None
    for j in np.flatnonzero(active):
        w = omega[j]
        ref = int(np.argmax(abs(factors[:, j])))
        gamma_ref = factors[ref, j]
        mode = int(j + 1)
        phi = np.asarray([ops.nodeEigenvector(tag, mode) for tag in tags])
        mass_phi = mass * phi
        rz = phi[master_indices, 5]
        if abs(gamma_ref) < 1e-12:
            # For modes with zero global participation, an eccentric floor
            # torque can still excite torsion. Solve their unit inertia loads.
            modal_load = {tag: v for tag, v in zip(tags, mass_phi, strict=True) if v.any()}
            unit = _solve_static(ops, supports, coords, modal_load)[0]
            member_unit = member_sample() if member_sample else None
            _clean_state(ops)
        else:
            # Unit spectrum into the strongest participating DOF provides the
            # same modal displacement operator for all directions and signs.
            ops.responseSpectrumAnalysis(ref + 1, "-Tn", 0., 100., "-Sa", 1., 1., "-mode", mode)
            unit = _reactions(ops, supports) / gamma_ref
            member_unit = member_sample() / gamma_ref if member_sample else None
            balance = unit[:, :3].sum(axis=0) + factors[:3, j]
            balance_max_kN = max(balance_max_kN, float(np.max(abs(balance))))
            if not np.allclose(unit[:, :3].sum(axis=0), -factors[:3, j], rtol=1e-5, atol=.001):
                raise RuntimeError(f"Mode {mode} support reaction does not balance the normalized inertia: {balance}.")
            if member_sample and member_mode_reference is None:
                modal_load = {tag: v for tag, v in zip(tags, mass_phi, strict=True) if v.any()}
                member_mode_reference = mode, modal_load, member_unit
        if collect is not None:
            collect.setdefault("unit", []).append(member_unit)
            collect.setdefault("phi", []).append(phi[master_indices][:, [0, 1, 5]])
        sa = design_cd(2 * np.pi / w, cfg) * GRAVITY_M_S2
        for index, axis in enumerate(AXES):
            # Eigenvectors from the existing sparse solver are M-normalized.
            # Match the elastic static convention for +/- perpendicular offset.
            torque = np.dot(input_torques[axis], rz)
            for ecc, sign in ECCENTRICITY.items():
                gamma = factors[index, j] + sign * torque
                cases[(axis, ecc)].append(unit * gamma * sa)
                if member_sample:
                    member_modes[(axis, ecc)].append(member_unit * gamma * sa)
                residual[(axis, ecc)] -= gamma * mass_phi
        modes_used += 1
        if mode % 12 == 0:
            print(f"[MRSM] recovered native modal reactions through mode {mode}.", flush=True)
    # A direct static comparison rebuilds the AnalysisModel, so defer it
    # until responseSpectrumAnalysis has consumed all of the eigenmodes.
    member_mode_check = None
    if member_mode_reference is not None:
        mode, modal_load, member_unit = member_mode_reference
        _solve_static(ops, supports, coords, modal_load)
        direct = member_sample()
        if not np.allclose(direct, member_unit, rtol=1e-6, atol=.005):
            raise RuntimeError("Direct modal inertia solve disagrees with native spectrum member actions.")
        member_mode_check = dict(mode=mode, max_residual=float(np.max(abs(direct - member_unit))))
    rho = cqc_matrix(omega[active], .05)
    zpa = design_cd(zpa_period_s(), cfg) * GRAVITY_M_S2
    responses, details, members = {}, {}, {}
    for (axis, ecc), values in cases.items():
        # Combine the global load path after summing signed modal reactions
        # and moments. Summing individual support peaks would be a different quantity.
        resultant_modes = [_resultant(v, support_xyz) for v in values]
        residual_loads = {tag: v * zpa for tag, v in zip(tags, residual[(axis, ecc)], strict=True) if v.any()}
        residual_reactions, _ = _solve_static(ops, supports, coords, residual_loads)
        residual_resultant = _resultant(residual_reactions, support_xyz)
        cqc_base = combine(resultant_modes, rho)
        base = np.hypot(cqc_base, residual_resultant)
        index = AXES.index(axis)
        scale = force_scale_factor(esm_axes[axis]["base_shear_kN"], base[index])
        responses[(axis, ecc)] = (np.hypot(combine(values, rho), residual_reactions) * scale, base * scale)
        if collect is not None:                          # both eccentricities together leave the plain direction
            collect.setdefault("residual", {}).setdefault(axis, []).append(member_sample() / zpa / len(ECCENTRICITY))
        if member_sample:
            members[(axis, ecc)] = np.hypot(combine(member_modes[(axis, ecc)], rho), member_sample()) * scale
        details[axis + "_" + ecc] = dict(unscaled_base_shear_kN=float(base[index]),
                                        cqc_base_shear_kN=float(cqc_base[index]),
                                        residual_base_reaction_kN=float(residual_resultant[index]),
                                        force_scale=float(scale),
                                        scaled_base_shear_kN=float(base[index] * scale))
    if collect is not None:
        collect.update(omega=omega[active], factors=factors[:2][:, active], mass_t=np.asarray([mass[:, k].sum() for k in range(2)]),
                       weight_kN=floor_mass * GRAVITY_M_S2, unit=np.asarray(collect["unit"]), phi=np.asarray(collect["phi"]),
                       residual=np.stack([sum(collect["residual"][axis]) for axis in AXES]))
    return responses, dict(modes=modes, modes_recovered=modes_used, mass_percent=dict(zip(AXES, mass_pct)),
                           highest_frequency_hz=float(max(frequencies[active])), damping=.05, cases=details,
                           omitted_force_treatment="Residual-rigid nodal inertia, SRSS with CQC",
                           residual_zpa_m_s2=zpa,
                           member_inertia_balance_check=member_mode_check,
                           normalized_modal_balance_max_kN=balance_max_kN), members


def _signed_response_terms(row):
    return [(axis, factor, ecc) for axis, factor, ecc in (
        ("X", row["Ex_factor"], row["X_eccentricity"]), ("Y", row["Ey_factor"], row["Y_eccentricity"]),
    ) if factor]


def _case_reactions(row, gravity, esm, mrsm, xyz):
    result = gravity.copy()
    total = _resultant(result, xyz)
    for axis, factor, ecc in _signed_response_terms(row):
        if row["method"] == "MRSM":
            peak, base = mrsm[(axis, ecc)]
        else:
            peak = esm[(axis, ecc)][0]
            base = _resultant(peak, xyz)
        result += factor * peak
        total += factor * base
    return result, total


def _capacity_gravity_factors(payload, config):
    """Pattern factors 1.0 dead + 0.5 live. [REF NBC105-2025 Annex A §4.1.3(e), printed p.63]"""
    from components.nbc105.linear_combination_schedule import _patterns

    factors = {name: 1. if kind == "DEAD" else .5 for name, kind in _patterns(payload["unfactored_patterns"], config, {}).items()
               if kind == "DEAD" or kind.endswith("LIVE")}
    return factors


def check_mesh_exclusions(source, supports, excluded, wall_nodes, live, fixed):
    """Use this export's identities. Refining a wall does not add foundations.

    [REF docs/source/components/nbc105/linear_foundation_combinations.py.md]
    """
    expected = {int(tag) for tag in source} - set(supports)
    if (len(excluded) != len(expected) or set(excluded) != expected
            or not expected <= set(live) & wall_nodes or expected & set(fixed)):
        raise ValueError("Excluded source restraints must match live unrestrained shear-wall nodes.")


def _member_actions(ops, targets):
    actions = np.asarray([ops.eleResponse(tag, "localForce") for tag, _ in targets], dtype=float)
    if actions.shape != (len(targets), 12) or not np.isfinite(actions).all():
        raise ValueError("OpenSees did not return finite local end actions for every RC frame segment.")
    return actions


def _member_rows(combination, targets, actions, envelopes=None):
    # Reverse the I resisting action and keep the J action to express both
    # cuts on the same positive face. Source lengths are from the ETABS I end.
    # The ESM inputs in this module are applied at nodes.
    for index, ((tag, frame), vector) in enumerate(zip(targets, actions, strict=True)):
        section_values = np.concatenate((-vector[:6], vector[6:]))
        scope = "CONCURRENT_SIGNED_STATIC_ACTIONS"
        if envelopes is not None:
            section_values += envelopes[index]
            scope = "CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT"
        for end, station, section in (
            ("I+", frame["start"], section_values[:6]), ("J-", frame["end"], section_values[6:]),
        ):
            yield dict(combination=combination, object=frame["object"], tag=tag,
                       category=frame["category"], section=frame["properties"]["section"],
                       station_m=station, cut=end, scope=scope,
                       **dict(zip(MEMBER_COMPONENTS, section, strict=True)))


def _write_method(case, out, rows, report, supports, coords, gravity, esm, mrsm, publish,
                  *, targets=(), member_gravity=None, member_mrsm=None, walls=None, capacity_gravity=None):
    xyz = np.asarray([coords[n] for n in supports])
    stage = report["method"]
    stage_dir = out / stage
    receipt = stage_dir / FOUNDATION_RECEIPT
    atomic_json(receipt, report)
    results = []
    for row in rows:
        if row["status"] not in ("STATIC_LOADS_BOUND", "REQUIRES_RESPONSE_BASIS"):
            continue
        key = tuple(sorted(row["load_pattern_factors"].items()))
        result, total = _case_reactions(row, gravity[key], esm, mrsm, xyz)
        scope = ("Component-wise gravity ± CQC with residual-mass correction" if row["method"] == "MRSM"
                 else "Signed first-order equilibrium")
        if row["method"] == "ESM" and not all(r["eligible"] for r in report["esm_axes"].values()):
            scope += f" · {row['state']} ESM comparison under §3.2.1"
        entries = [dict(combination=row["case"], support_tag=n, scope=scope, **dict(zip(COMPONENTS, v)))
                   for n, v in zip(supports, result, strict=True)]
        entries.append(dict(combination=row["case"], support_tag="GLOBAL_RESULTANT", scope=scope,
                            **dict(zip(COMPONENTS, total))))
        path = stage_dir / (row["case"] + ".csv")
        write_table(path, entries, columns=("combination", "support_tag", *COMPONENTS, "scope"))
        inputs = path.with_suffix(".json")
        atomic_json(inputs, row)
        additional = []
        if targets:
            actions = member_gravity[key].copy()
            envelopes = np.zeros_like(actions) if row["method"] == "MRSM" else None
            for axis, factor, ecc in _signed_response_terms(row):
                if envelopes is None:
                    actions += factor * esm[(axis, ecc)][2]
                else:
                    envelopes += factor * member_mrsm[(axis, ecc)]
            count = len(targets)
            records = list(_member_rows(row["case"], targets, actions[:count],
                                        None if envelopes is None else envelopes[:count]))
            member_path = stage_dir / row["case"] / (MEMBER_ACTIONS if envelopes is None else MEMBER_ENVELOPES)
            write_table(member_path, records, columns=tuple(records[0]))
            additional.append(member_path)
            if walls is not None:
                last = count + len(walls.cuts)
                if report.get("plate"):
                    steel_path = member_path.with_name("Plate_cuts.npz")
                    np.savez_compressed(steel_path, static=actions[last:], spectrum=(
                        np.zeros_like(actions[last:]) if envelopes is None else envelopes[last:]),
                        members=[w["member"] for w in walls.cuts])
                    additional.append(steel_path)
                records = list(walls.rows(row["case"], actions[count:last], None if envelopes is None else envelopes[count:last]))
                write_table(member_path.with_name(WALL_ACTIONS), records, columns=tuple(records[0]))
                additional.append(member_path.with_name(WALL_ACTIONS))
            if row["case"] == "ULS_GRAVITY" and capacity_gravity is not None:
                records = list(_member_rows("GRAVITY_1.0D_0.5L", targets, capacity_gravity[:count]))
                write_table(member_path.with_name(CAPACITY_GRAVITY), records, columns=tuple(records[0]))
                additional.append(member_path.with_name(CAPACITY_GRAVITY))
        if publish:
            saved = record_gui_analysis_outputs(
                case.root, stage, row["case"], FOUNDATION_STATES[row["state"]],
                model_sha256=case.model_sha256, status="COMPLETED_SOLVER_ONLY",
                files=[path, inputs, receipt, *additional], snapshot=True,
            )
            print(f"[{stage} SAVED] {saved}", flush=True)
        results.extend(entries)
    write_table(stage_dir / "All_32_Support_Combination_Responses.csv", results,
                columns=("combination", "support_tag", *COMPONENTS, "scope"))
    print(f"[{stage}] saved {len(results) // (len(supports) + 1)} numerical combinations.", flush=True)


def modal_member_basis(source, *, modes=48, state="ULS", site=None, legs=()):
    """Member forces of gravity and of the inertia load of every mode, for a time history of every member. Saves nothing.

    The forces come from the same solution as the spectrum combinations. The arrays have one row for each member with both ends.
    ``legs`` lists damper legs as (node i, node j). Their stretch under the same loads, and the member forces and stretches under a unit
    pull of each leg, are then returned as ``leg_unit``, ``leg_residual``, ``leg_gravity``, ``pull`` and ``leg_pull``.
    [REF NBC105-2025 §8.1.1, printed p. 42 and docs/source/components/linear_time_history/member_check.py.md]
    """
    found = dict(legs=[tuple(map(int, leg)) for leg in legs]) if legs else {}
    with TemporaryDirectory(prefix="nbc-modal-members-") as folder:
        run(source, Path(folder) / "basis", modes=modes, state=state, site=site, collect=found)
    return found


def _leg_directions(legs, coords):
    """Unit vector from end i to end j of every damper leg."""
    along = np.asarray([np.subtract(coords[j], coords[i]) for i, j in legs], float)
    return along / np.linalg.norm(along, axis=1)[:, None]


def _leg_pull(leg, along):
    """Forces of 1 kN tension in a leg on its two end nodes. Tension pulls both ends towards each other."""
    force = np.r_[along, 0, 0, 0]
    return {leg[0]: force, leg[1]: -force}


def _split_legs(values, legs):
    """(member values, stretch of the legs) of an array whose last rows are the legs."""
    return (values[..., :-legs, :], values[..., -legs:, 0]) if legs else (values, None)


def _both_ends(values, frames):
    """(..., member, end, component) with the frame I end turned to the positive face, as in the saved tables."""
    values = values.reshape(*values.shape[:-1], 2, 6).copy()
    values[..., :frames, 0, :] *= -1
    return values


def run(source, output, *, modes=48, publish=False, esm_only=False, mrsm_only=False,
        expected_source=None, state="ULS", site=None, collect=None, line_beams=False, plate_spec=None, interaction=None):
    """Recover source-bound first-order ULS or SLS reactions at the 32 physical supports.

    ``site`` holds typed site values and optional wall areas. Without it the matched workbook is read.

    [REF NBC105-2025 §§3.2, 3.6, 5.6, 6, 7, printed pp. 17–21, 37–41 and docs/source/components/nbc105/linear_foundation_combinations.py.md]
    """
    import openseespy.opensees as ops

    case = load_case(source)
    if expected_source is not None and tuple(expected_source) != (
        case.model_sha256, case.config_sha256 or "", case.source_edb_sha256 or ""
    ):
        raise ValueError("The linked source changed. Reopen the converted model before solving.")
    state = str(state).strip().upper()
    if state not in FOUNDATION_STATES:
        raise ValueError("Select ULS or SLS.")
    require_source_state(case.root, state)
    out = require_unlinked_export_path(Path(output).expanduser().absolute())
    if out == case.root or case.root in out.parents:
        raise ValueError("Choose a fresh working folder outside the converted export.")
    out.mkdir(parents=True, exist_ok=False)
    fingerprint = source_file_fingerprints(case.root)
    hosts = hosts_for_case(case)
    config = json.loads(case.config_path.read_bytes())
    site, wall = _site_inputs(case, state, site)
    ledger = require_unlinked_export_path(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    story_sha = sha256_file(ledger)
    stories = read_story_csv(ledger)
    rows = build_schedule(case.payload, config, state=state, zoning=site["Z"], review_root=case.root,
                          model_sha256=case.model_sha256, model_config_sha256=case.config_sha256)
    if any(r["status"] in ("REVIEW_LATERAL_SYSTEM", "REVIEW_SOURCE_PATTERNS", "MISSING_DEAD_LOAD")
           for r in rows):
        raise ValueError("Resolve the source load and lateral-system mappings before solving.")
    write_schedule(out, rows)
    groups = sorted(case.payload["diaphragms"], key=lambda g: g["master_xyz"][2])
    if [int(r["master_node_tag"]) for r in stories] != [int(g["master_tag"]) for g in groups]:
        raise ValueError("The seismic weight ledger does not match the ordered diaphragm masters.")
    widths = _floor_geometry(case.payload, groups)
    overrides = dict(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32",
                     OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED", OPENSEES_GRAVITY_GUI_MODE="")
    if line_beams:
        if publish:
            raise ValueError("Use a separate beam results folder, never the shell reference.")
        overrides["OPENSEES_LINTEL_BEAM_HINGE"] = "TBI"
    before = {key: os.environ.get(key) for key in overrides}
    try:
        with TemporaryDirectory(prefix="nbc-first-order-") as tmp:
            local, element_map = Path(tmp) / "model", Path(tmp) / "Element_Map.json"
            stage_existing_model_sources(case.root, local, expected_fingerprints=fingerprint)
            os.environ.update(overrides)
            assembled = build_complete_model(local, mode="elastic", preload=False, limit_state=state,
                                             first_order=True, damper_hosts=hosts, element_map_output=element_map)
            study = None
            if interaction is not None:
                if publish or not line_beams or plate_spec is not None or collect is not None:
                    raise ValueError("P28 sensitivities require an isolated first-order TBI run")
                from components.nbc105.p28_interaction import install
                study = install(ops, case, interaction)
            plate = None
            if plate_spec is not None:
                if not line_beams or publish or collect is not None:
                    raise ValueError("Use an isolated plated beam study")
                from components.nbc105.p25_members import install, steel_actions
                plate = install(ops, case, stories, state, plate_spec)
            require_seismic_build_report(assembled)
            require_runtime_support_case("PHYSICAL_32", assembled)
            supports = sorted(solver_reaction_support_tags(assembled, "PHYSICAL_32"))
            mesh = assembled["support_case_evidence"]["excluded_mesh_point_tags"]
            wall_nodes = {int(n) for shell in case.payload["shells"] if shell["category"] == "SHEAR WALL"
                          for n in shell["nodes"]}
            check_mesh_exclusions(case.payload["supports"], supports, mesh, wall_nodes,
                                  ops.getNodeTags(), ops.getFixedNodes())
            coords = {int(n): v for n, v in case.payload["nodes"].items()}
            coords.update({int(g["master_tag"]): g["master_xyz"] for g in groups})
            support_positions = np.asarray([coords[n] for n in supports])
            gravity = {}
            present = set(ops.getEleTags())
            targets = [(tag, frame) for tag, frame in enumerate(case.payload["frames"], 100001)
                       if frame["category"] in ("BEAM", "COLUMN", "BRACE") and tag in present]
            walls = (WallSections(ops, case.payload, case.model_sha256, json.loads(element_map.read_bytes()))
                     if targets and wall_nodes else None)

            if line_beams and (assembled.get("lintel_basis") != "TBI" or walls is None
                               or len(walls.line_faces) != 100):
                raise ValueError("Expected 100 explicit R90 coupling beams")
            legs = (collect or {}).pop("legs", [])
            along = _leg_directions(legs, coords) if legs else None

            def member_values():
                rows = member_forces()
                if not legs:
                    return rows
                stretch = np.zeros((len(legs), rows.shape[1]))
                stretch[:, 0] = [np.dot(np.subtract(ops.nodeDisp(j)[:3], ops.nodeDisp(i)[:3]), a) for (i, j), a in zip(legs, along)]
                return np.vstack([rows, stretch])

            def member_forces():
                frames = _member_actions(ops, targets)
                if plate:
                    return np.vstack([frames, walls.sample(ops), steel_actions(ops, walls)])
                return frames if walls is None else np.vstack([frames, walls.sample(ops)])

            member_gravity = {}
            for r in rows:
                if r["status"] in ("STATIC_LOADS_BOUND", "REQUIRES_RESPONSE_BASIS"):
                    key = tuple(sorted(r["load_pattern_factors"].items()))
                    if key not in gravity:
                        gravity[key] = _solve_static(ops, supports, coords, _vectors(case.payload, dict(key)))[0]
                        if targets:
                            member_gravity[key] = member_values()
            capacity_gravity = None
            if targets and state == "ULS":
                _solve_static(ops, supports, coords, _vectors(case.payload, _capacity_gravity_factors(case.payload, config)))
                capacity_gravity = member_values()
            member_sample = member_values if targets else None
            esm, esm_axes = _esm_basis(ops, supports, coords, stories, widths, site, wall, state, member_sample)
            sample = next(r for r in rows if r["method"] == "ESM" and r["Ex_factor"] < 0)
            sample_pattern = _vectors(case.payload, sample["load_pattern_factors"])
            for axis in AXES:
                factor = sample[f"E{axis.lower()}_factor"]
                if factor:
                    loads = esm[(axis, sample[f"{axis}_eccentricity"])][1]
                    for node, v in loads.items():
                        sample_pattern.setdefault(node, np.zeros(6))[:] += factor * v
            alternate = _solve_static(ops, supports, coords, sample_pattern)[0]
            expected = _case_reactions(sample, gravity[tuple(sorted(sample["load_pattern_factors"].items()))],
                                       esm, {}, support_positions)[0]
            if not np.allclose(alternate, expected, rtol=1e-7, atol=.005):
                raise RuntimeError("Direct combined ESM solve disagrees with signed linear superposition.")
            member_residual = None
            if targets:
                actions = member_gravity[tuple(sorted(sample["load_pattern_factors"].items()))].copy()
                for axis, factor, ecc in _signed_response_terms(sample):
                    actions += factor * esm[(axis, ecc)][2]
                directly_combined = member_values()
                if not np.allclose(directly_combined, actions, rtol=1e-7, atol=.005):
                    raise RuntimeError("Direct combined ESM member actions disagree with signed superposition.")
                member_residual = float(np.max(abs(directly_combined - actions)))
            receipt = dict(plate=plate, limit_state=state, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                           source_edb_sha256=case.source_edb_sha256, site=site, wall=wall, esm_axes=esm_axes,
                           story_weight_sha256=story_sha, source_sha256=fingerprint,
                           native_opensees=ops.version(), physical_supports=supports, wall_mesh_points=mesh,
                           geometry="First-order elastic", damper_hosts_left_out=hosts, equilibrium_scope="32 physical supports",
                           esm_direct_recheck_max_residual=float(np.max(abs(alternate - expected))),
                           esm_member_direct_recheck_max_residual=member_residual,
                           esm_member_segments=len(targets), wall_sections=0 if walls is None else len(walls.cuts),
                           signed_initial_pdelta="Separate engineering check", design_acceptance="NOT_VERIFIED",
                           vertical_applicability="Review NBC §4.3 and provide a matching vertical response",
                           stiffness_basis=assembled["stiffness_basis"],
                           coupling_beam_basis=assembled.get("lintel_basis") or "SHELL", wall_concrete=concrete_basis(case.root))
            if study is not None:
                receipt["interaction"] = study
            if source_file_fingerprints(case.root) != fingerprint or sha256_file(ledger) != story_sha:
                raise ValueError("The selected export changed while computing ESM.")
            if not mrsm_only and collect is None:
                _write_method(case, out, [r for r in rows if r["method"] in ("ESM", "Static")],
                              dict(receipt, method="ESM"), supports, coords, gravity, esm, {}, publish,
                              targets=targets, member_gravity=member_gravity, walls=walls, capacity_gravity=capacity_gravity)
            if esm_only:
                return
            mrsm, info, member_mrsm = _mrsm_basis(
                ops, supports, coords, stories, widths, site, esm_axes, state, modes, member_sample, collect,
            )
            if source_file_fingerprints(case.root) != fingerprint or sha256_file(ledger) != story_sha:
                raise ValueError("The selected export changed while computing MRSM.")
            if collect is not None:
                from components.nbc105.combination_checks import describe

                level = [min(coords[n][2] for n in supports), *(float(g["master_xyz"][2]) for g in groups)]
                corner = [np.asarray([[case.payload["nodes"][str(n)][k] - g["master_xyz"][k] for k in range(2)] for n in g["slave_node_tags"]]) for g in groups]
                low, high = (np.asarray([f(c, axis=0) for c in corner]) for f in (np.min, np.max))
                count = len(targets)
                if legs:
                    pulls = []
                    for leg, a in zip(legs, along):
                        _solve_static(ops, supports, coords, _leg_pull(leg, a))
                        pulls.append(member_values())
                    pull, collect["leg_pull"] = _split_legs(np.asarray(pulls), len(legs))
                    collect["pull"] = _both_ends(pull, count)
                    for name in ("unit", "residual"):
                        collect[name], collect["leg_" + name] = _split_legs(collect[name], len(legs))
                    collect["leg_gravity"] = {key: _split_legs(value, len(legs))[1] for key, value in member_gravity.items()}
                    member_gravity = {key: _split_legs(value, len(legs))[0] for key, value in member_gravity.items()}
                collect.update(
                    unit=_both_ends(collect["unit"], count), residual=_both_ends(collect["residual"], count),
                    gravity={describe(r["case"]).split(" ±")[0]: _both_ends(member_gravity[tuple(sorted(r["load_pattern_factors"].items()))], count)
                             for r in rows if r["method"] == "MRSM" and r["status"] == "REQUIRES_RESPONSE_BASIS"},
                    frames=[dict(object=f["object"], tag=tag, category=f["category"]) for tag, f in targets], walls=[] if walls is None else list(walls.cuts),
                    height_m=np.diff(level), corners_m=[np.array([(x, y) for x in (a[0], b[0]) for y in (a[1], b[1])]) for a, b in zip(low, high)],
                    turn_m2=((high - low) ** 2).sum(1) / 12 + ((high + low) ** 2).sum(1) / 4, dampers_left_out=len(hosts or ()),
                    coupling_beam_basis=assembled.get("lintel_basis") or "SHELL", wall_concrete=concrete_basis(case.root))
                return
            _write_method(case, out, [r for r in rows if r["method"] == "MRSM"],
                          dict(receipt, method="MRSM", modal=info), supports, coords, gravity, esm, mrsm, publish,
                          targets=targets, member_gravity=member_gravity, member_mrsm=member_mrsm, walls=walls)
    finally:
        ops.wipe()
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def main():
    """Run the saved-export solver from the command line.

    [REF docs/source/components/nbc105/linear_foundation_combinations.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export")
    parser.add_argument("output")
    parser.add_argument("--modes", type=int, default=48)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--line-beams", action="store_true")
    parser.add_argument("--state", choices=tuple(FOUNDATION_STATES), default="ULS")
    parser.add_argument("--site", type=Path, help="JSON with soil, Z, I, rmu, omegau, omegas and optional aw_x_m2, aw_y_m2")
    parser.add_argument("--expected-source", nargs=3, metavar=("MODEL", "CONFIG", "EDB"))
    method = parser.add_mutually_exclusive_group()
    method.add_argument("--esm-only", action="store_true", help="Save the signed static and ESM cases only.")
    method.add_argument("--mrsm-only", action="store_true", help="Save the component-wise MRSM cases only.")
    opts = parser.parse_args()
    run(opts.export, opts.output, modes=opts.modes, publish=opts.publish, line_beams=opts.line_beams,
        esm_only=opts.esm_only, mrsm_only=opts.mrsm_only, expected_source=opts.expected_source, state=opts.state,
        site=json.loads(opts.site.read_text(encoding="utf-8")) if opts.site else None)


if __name__ == "__main__":
    main()
