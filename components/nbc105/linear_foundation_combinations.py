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
from components.model.support_case_contract import require_runtime_support_case, solver_reaction_support_tags
from components.nbc105.clause_05_dynamic_characteristics import (
    RC_DUAL_SHEAR_WALL_ROW, adopted_period_s, empirical_period_s, rayleigh_period_s,
)
from components.nbc105.clause_07_modal_response_spectrum import force_scale_factor
from components.nbc105.clause_07_missing_mass import MISSING_MASS_CUTOFF_HZ, zpa_period_s
from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.linear_combination_schedule import (
    FOUNDATION_RECEIPT, FOUNDATION_STATE, build_schedule, write_schedule,
)
from components.nonlinear_time_history.source_model_handoff import (
    source_file_fingerprints, stage_existing_model_sources,
)
from components.response_spectrum.model_analysis import combine, cqc_matrix, design_cd
from components.shared.eigen_solver import solve_eigen
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case


COMPONENTS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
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


def _site_inputs(case, state):
    source = _source_snapshot(case.root, state)
    if (source["source_edb_sha256"] != case.source_edb_sha256
            or source["assembled_model_sha256"] != case.model_sha256):
        raise ValueError("The NBC period inputs do not match the selected export.")
    values = import_project_inputs(Path(__file__).resolve().parents[2], case.root, state,
                                   structural_system_row=RC_DUAL_SHEAR_WALL_ROW)["values"]
    site = {k: float(values[k]) for k in SITE_KEYS if k != "soil"}
    site.update(soil=values["soil"], structural_system_rows=values["structural_system_rows"],
                structural_system_basis=values["structural_system_basis"])
    areas = source["aw_candidate_m2"]
    if not all(areas.get(a, 0) for a in AXES):
        raise ValueError("The selected case has no source-screened wall Aw in both directions.")
    return site, {key: source[key] for key in
                  ("seismic_height_m", "aw_candidate_m2", "aw_evidence", "source_parameters")}


def _esm_basis(ops, supports, coords, stories, widths, site, wall, state):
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
            records[(axis, ecc)] = (_solve_static(ops, supports, coords, loads)[0], loads)
    return records, axes


def _mrsm_basis(ops, supports, coords, stories, widths, site, esm_axes, state, modes):
    _clean_state(ops)
    ops.constraints("Transformation")
    ops.numberer("RCM")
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
    floor_mass = np.asarray([float(r["dead_load_kN"]) + .6 * float(r["storage_live_load_kN"])
                             + .3 * float(r["other_live_load_kN"]) for r in stories]) / GRAVITY_M_S2
    cfg = dict(site, limit_state=state)
    cases = {(axis, ecc): [] for axis in AXES for ecc in ECCENTRICITY}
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
            _clean_state(ops)
        else:
            # Unit spectrum into the strongest participating DOF provides the
            # same modal displacement operator for all directions and signs.
            ops.responseSpectrumAnalysis(ref + 1, "-Tn", 0., 100., "-Sa", 1., 1., "-mode", mode)
            unit = _reactions(ops, supports) / gamma_ref
            balance = unit[:, :3].sum(axis=0) + factors[:3, j]
            balance_max_kN = max(balance_max_kN, float(np.max(abs(balance))))
            if not np.allclose(unit[:, :3].sum(axis=0), -factors[:3, j], rtol=1e-5, atol=.001):
                raise RuntimeError(f"Mode {mode} support reaction does not balance the normalized inertia: {balance}.")
        sa = design_cd(2 * np.pi / w, cfg) * GRAVITY_M_S2
        for index, axis in enumerate(AXES):
            # Eigenvectors from the existing sparse solver are M-normalized.
            # Match the elastic static convention for +/- perpendicular offset.
            torque = np.dot(input_torques[axis], rz)
            for ecc, sign in ECCENTRICITY.items():
                gamma = factors[index, j] + sign * torque
                cases[(axis, ecc)].append(unit * gamma * sa)
                residual[(axis, ecc)] -= gamma * mass_phi
        modes_used += 1
        if mode % 12 == 0:
            print(f"[MRSM] recovered native modal reactions through mode {mode}.", flush=True)
    rho = cqc_matrix(omega[active], .05)
    zpa = design_cd(zpa_period_s(), cfg) * GRAVITY_M_S2
    responses, details = {}, {}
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
        details[axis + "_" + ecc] = dict(unscaled_base_shear_kN=float(base[index]),
                                        cqc_base_shear_kN=float(cqc_base[index]),
                                        residual_base_reaction_kN=float(residual_resultant[index]),
                                        force_scale=float(scale),
                                        scaled_base_shear_kN=float(base[index] * scale))
    return responses, dict(modes=modes, modes_recovered=modes_used, mass_percent=dict(zip(AXES, mass_pct)),
                           highest_frequency_hz=float(max(frequencies[active])), damping=.05, cases=details,
                           omitted_force_treatment="Residual-rigid nodal inertia, SRSS with CQC",
                           residual_zpa_m_s2=zpa,
                           normalized_modal_balance_max_kN=balance_max_kN)


def _case_reactions(row, gravity, esm, mrsm, xyz):
    result = gravity.copy()
    total = _resultant(result, xyz)
    for axis, factor, ecc in (("X", row["Ex_factor"], row["X_eccentricity"]),
                              ("Y", row["Ey_factor"], row["Y_eccentricity"])):
        if factor:
            if row["method"] == "MRSM":
                peak, base = mrsm[(axis, ecc)]
            else:
                peak = esm[(axis, ecc)][0]
                base = _resultant(peak, xyz)
            result += factor * peak
            total += factor * base
    return result, total


def _write_method(case, out, rows, report, supports, coords, gravity, esm, mrsm, publish):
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
            scope += " · ULS ESM comparison under §3.2.1"
        entries = [dict(combination=row["case"], support_tag=n, scope=scope, **dict(zip(COMPONENTS, v)))
                   for n, v in zip(supports, result, strict=True)]
        entries.append(dict(combination=row["case"], support_tag="GLOBAL_RESULTANT", scope=scope,
                            **dict(zip(COMPONENTS, total))))
        path = stage_dir / (row["case"] + ".csv")
        write_table(path, entries, columns=("combination", "support_tag", *COMPONENTS, "scope"))
        inputs = path.with_suffix(".json")
        atomic_json(inputs, row)
        if publish:
            saved = record_gui_analysis_outputs(
                case.root, stage, row["case"], FOUNDATION_STATE,
                model_sha256=case.model_sha256, status="COMPLETED_SOLVER_ONLY",
                files=[path, inputs, receipt], snapshot=True,
            )
            print(f"[{stage} SAVED] {saved}", flush=True)
        results.extend(entries)
    write_table(stage_dir / "All_32_Support_Combination_Responses.csv", results,
                columns=("combination", "support_tag", *COMPONENTS, "scope"))
    print(f"[{stage}] saved {len(results) // (len(supports) + 1)} numerical combinations.", flush=True)


def run(source, output, *, modes=48, publish=False):
    """Recover source-bound first-order ULS reactions at the 32 physical supports.

    [REF NBC105-2025 §§3.2, 3.6, 5.6, 6, 7 and docs/source/components/nbc105/linear_foundation_combinations.py.md]
    """
    import openseespy.opensees as ops

    case = load_case(source)
    state = "ULS"
    require_source_state(case.root, state)
    out = require_unlinked_export_path(Path(output).expanduser().absolute())
    if out == case.root or case.root in out.parents:
        raise ValueError("Choose a fresh working folder outside the converted export.")
    out.mkdir(parents=True, exist_ok=False)
    fingerprint = source_file_fingerprints(case.root)
    config = json.loads(case.config_path.read_bytes())
    site, wall = _site_inputs(case, state)
    ledger = require_unlinked_export_path(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    story_sha = sha256_file(ledger)
    stories = read_story_csv(ledger)
    rows = build_schedule(case.payload, config, state=state, zoning=site["Z"],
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
    before = {key: os.environ.get(key) for key in overrides}
    try:
        with TemporaryDirectory(prefix="nbc-first-order-") as tmp:
            local = Path(tmp) / "model"
            stage_existing_model_sources(case.root, local, expected_fingerprints=fingerprint)
            os.environ.update(overrides)
            assembled = build_complete_model(local, mode="elastic", preload=False, limit_state=state,
                                             first_order=True)
            require_seismic_build_report(assembled)
            require_runtime_support_case("PHYSICAL_32", assembled)
            supports = sorted(solver_reaction_support_tags(assembled, "PHYSICAL_32"))
            mesh = assembled["support_case_evidence"]["excluded_mesh_point_tags"]
            wall_nodes = {int(n) for shell in case.payload["shells"] if shell["category"] == "SHEAR WALL"
                          for n in shell["nodes"]}
            if (len(mesh) != 44 or not set(mesh) <= set(ops.getNodeTags()) & wall_nodes
                    or set(mesh) & set(ops.getFixedNodes())):
                raise ValueError("The 44 wall mesh nodes must exist outside the physical support restraints.")
            coords = {int(n): v for n, v in case.payload["nodes"].items()}
            coords.update({int(g["master_tag"]): g["master_xyz"] for g in groups})
            support_positions = np.asarray([coords[n] for n in supports])
            gravity = {}
            for r in rows:
                if r["status"] in ("STATIC_LOADS_BOUND", "REQUIRES_RESPONSE_BASIS"):
                    key = tuple(sorted(r["load_pattern_factors"].items()))
                    if key not in gravity:
                        gravity[key] = _solve_static(ops, supports, coords, _vectors(case.payload, dict(key)))[0]
            esm, esm_axes = _esm_basis(ops, supports, coords, stories, widths, site, wall, state)
            sample = next(r for r in rows if r["method"] == "ESM" and r["Ex_factor"] < 0)
            sample_pattern = _vectors(case.payload, sample["load_pattern_factors"])
            for axis in AXES:
                factor = sample[f"E{axis.lower()}_factor"]
                if factor:
                    _, loads = esm[(axis, sample[f"{axis}_eccentricity"])]
                    for node, v in loads.items():
                        sample_pattern.setdefault(node, np.zeros(6))[:] += factor * v
            alternate = _solve_static(ops, supports, coords, sample_pattern)[0]
            expected = _case_reactions(sample, gravity[tuple(sorted(sample["load_pattern_factors"].items()))],
                                       esm, {}, support_positions)[0]
            if not np.allclose(alternate, expected, rtol=1e-7, atol=.005):
                raise RuntimeError("Direct combined ESM solve disagrees with signed linear superposition.")
            receipt = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                           source_edb_sha256=case.source_edb_sha256, site=site, wall=wall, esm_axes=esm_axes,
                           story_weight_sha256=story_sha, source_sha256=fingerprint,
                           native_opensees=ops.version(), physical_supports=supports, wall_mesh_points=mesh,
                           geometry="First-order elastic", equilibrium_scope="32 physical supports",
                           esm_direct_recheck_max_residual=float(np.max(abs(alternate - expected))),
                           signed_initial_pdelta="Separate engineering check", design_acceptance="NOT_VERIFIED",
                           vertical_applicability="Review NBC §4.3 and provide a matching vertical response",
                           stiffness_basis=assembled["stiffness_basis"])
            if source_file_fingerprints(case.root) != fingerprint or sha256_file(ledger) != story_sha:
                raise ValueError("The selected export changed while computing ESM.")
            _write_method(case, out, [r for r in rows if r["method"] in ("ESM", "Static")],
                          dict(receipt, method="ESM"), supports, coords, gravity, esm, {}, publish)
            mrsm, info = _mrsm_basis(ops, supports, coords, stories, widths, site, esm_axes, state, modes)
            if source_file_fingerprints(case.root) != fingerprint or sha256_file(ledger) != story_sha:
                raise ValueError("The selected export changed while computing MRSM.")
            _write_method(case, out, [r for r in rows if r["method"] == "MRSM"],
                          dict(receipt, method="MRSM", modal=info), supports, coords, gravity, esm, mrsm, publish)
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
    opts = parser.parse_args()
    run(opts.export, opts.output, modes=opts.modes, publish=opts.publish)


if __name__ == "__main__":
    main()
