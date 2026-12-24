"""NBC 105:2025 modal-analysis audit helpers for OpenSeesPy.

This module calculates eigen periods/frequencies and OpenSees modal mass
participation outputs. It audits the NBC 105:2025 §7.3 90% directional
participating-mass criterion and highlights modes above 33 Hz. It does not
perform modal response-spectrum combination, the §7.3 missing-mass correction,
or the §7.5 base-shear scaling; those remain explicitly reported as pending.

Use after the complete model, mass source, diaphragm constraints, and the
reviewed gravity preload have been applied in the same OpenSees process.
References are listed in README_V111.md.
"""
from __future__ import annotations

__release__ = '134'
from OpenSees_Timing_V130 import timed_outputs
from components.shared.timing import operation_timing

import csv
import json
import math
import time
from pathlib import Path


NBC105_MIN_DIRECTIONAL_MASS_PERCENT = 90.0
NBC105_MODAL_COMBINATION_MAX_FREQUENCY_HZ = 33.0


def modal_model_basis_report(model_data, config, limit_state, period_inputs=None):
    """Read-only source and period-provenance gate for modal reports.

    The selected project has 32 user-confirmed physical foundation supports.
    Other mapped source IDs may be shear-wall mesh/constraint-transfer points;
    their number varies with the diagnostic source and must be computed, not
    hard-coded as 44. They are NEVER extra physical foundations.
    This does not modify, remove or create a solver support or MPC relation.

    References:
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
        [REF NBC105-2025 §7.3 printed p.40; §5.1 printed p.28]
    """
    from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
    state=str(limit_state).strip().upper()
    if state not in ("ULS","SLS"):
        raise ValueError("Modal model basis requires single ULS/SLS state")
    data=model_data if isinstance(model_data,dict) else {}
    cfg=config if isinstance(config,dict) else {}
    src=data.get("supports")
    expected={str(x) for x in PROJECT_PRIMARY_32}
    if isinstance(src,dict):
        source_tags={str(x) for x in src}
        source_n=len(source_tags)
        missing=sorted(expected-source_tags,key=lambda x:int(x))
        extra=sorted(source_tags-expected,key=lambda x:int(x) if x.isdigit() else x)
        source_status=("PRIMARY_32_MAPPED_SOURCE_REQUIRES_NATIVE_MPC_REVIEW"
                       if not missing else "SOURCE_MODEL_TAG_MISMATCH_REQUIRES_REVIEW")
    else:
        source_tags=None
        source_n=None
        missing=[]
        extra=[]
        source_status="UNAVAILABLE"
    elastic=cfg.get("elastic_etabs_comparison") or {}
    if isinstance(elastic,dict) and state in elastic:
        layered=bool(elastic[state].get("layered_shell_sections"))
        rigid=bool(elastic[state].get("force_based_rigid_zone_sections"))
        stiffness=("ETABS_ELASTIC_LAYERED_SHELL_AND_RIGID_ZONE_CANDIDATE" if layered and rigid
                   else "ETABS_ELASTIC_FORCE_BASED_RIGID_ZONE_CANDIDATE" if rigid
                   else "ETABS_ELASTIC_LAYERED_SHELL_CANDIDATE" if layered
                   else "ETABS_ELASTIC_COMPARISON")
    else:
        stiffness=str(cfg.get("linear_shell_stiffness_policy") or "LEGACY_GROSS_SHELL")
    inputs=period_inputs if isinstance(period_inputs,dict) else {}
    raw={a:inputs.get("rayleigh_"+a.lower()+"_s") for a in ("X","Y")}
    ray_inputs={}
    for axis,value in raw.items():
        if value is None or str(value).strip()=="":
            ray_inputs[axis]=None
            continue
        val=float(value)
        if not math.isfinite(val) or val<=0:
            raise ValueError("External modal Rayleigh "+axis+" must be finite positive")
        ray_inputs[axis]=val
    warnings=[]
    if source_n is None:
        warnings.append("No assembled source support mapping available; modal physical restraint equivalence NOT VERIFIED.")
    elif source_n!=32 or extra or missing:
        warnings.append(
            str(source_n)+" mapped exported restraint IDs; expected 32 physical foundation tags; "
            +str(len(expected-source_tags))+" expected tags missing, "
            +str(len(extra))+" nonprimary mapped IDs. These additional source IDs are NOT "
            +"independent physical foundations; native shell-edge/MPC and runtime "
            +"constraints require validation.")
    if missing:
        warnings.append("User-confirmed physical tags missing in this source: "+", ".join(missing))
    if stiffness=="LEGACY_GROSS_SHELL":
        warnings.append("LEGACY_GROSS_SHELL: source-consistent ETABS elastic stiffness and model equivalence have not been demonstrated for this selected case.")
    if any(v is not None for v in ray_inputs.values()):
        warnings.append("Rayleigh periods were provided via GUI inputs; this modal eigen run did NOT compute NBC §5.1.1 Rayleigh work sums.")
    return {
        "limit_state":state,
        "source_support_identity_status":source_status,
        "exported_restraint_point_count":source_n,
        "user_confirmed_physical_foundation_count":32,
        "extra_exported_restrained_point_count":len(extra) if source_n is not None else None,
        "missing_primary_support_tag_count":len(missing) if source_n is not None else None,
        "case_stiffness_basis":stiffness,
        "rayleigh_period_provenance":"EXTERNAL_GUI_INPUT_NOT_COMPUTED_BY_MODAL_SOLVER",
        "external_rayleigh_X_s":ray_inputs["X"],
        "external_rayleigh_Y_s":ray_inputs["Y"],
        "physical_model_equivalence":"NOT_VERIFIED",
        "code_design_acceptance":"NOT_VERIFIED",
        "warnings":warnings,
    }




def nbc105_period_estimate(*, height_m, system_type, wall_aw_x_m2=None,
                           wall_aw_y_m2=None, rayleigh_x_s=None,
                           rayleigh_y_s=None):
    """Return NBC 105:2025 §5.1 empirical/amplified/adopted period values.

    For concrete shear-wall buildings, ``wall_aw_*`` is the direction-specific
    effective wall area parameter from §5.1.2:
    Aw = sum(Awi * (0.2 + (Lwi/H)**2)), with Lwi/H <= 0.9 required (not clamped).
    Supply it separately for X and Y using first-storey walls effective in that
    direction. The routine does not infer net wall areas around openings.

    NBC §5.1.3 amplifies the empirical estimate by 1.25. Where a separately
    calculated Rayleigh period is supplied, the adopted period for design action
    is the lesser of the Rayleigh period and amplified empirical estimate.

    Args:
        height_m: Building height H in metres, finite and positive.
        system_type: Structural-system label (case-insensitive; a label
            containing "concrete shear-wall" uses the Aw route).
        wall_aw_x_m2: Direction-specific Aw in m2 (X).
        wall_aw_y_m2: Direction-specific Aw in m2 (Y).
        rayleigh_x_s: Separately calculated Rayleigh period in seconds (X).
        rayleigh_y_s: Separately calculated Rayleigh period in seconds (Y).
            The optional values may be None or an empty string; when supplied
            they must be finite and positive.

    Returns: a dict with the echoed inputs, empirical_X_s / empirical_Y_s,
    amplified_empirical_X_s / amplified_empirical_Y_s,
    adopted_design_period_X_s / adopted_design_period_Y_s and an
    adopted_period_status_X / adopted_period_status_Y message. A value that
    cannot be determined (missing Aw or Rayleigh period) is None with an
    INCOMPLETE status, never a substituted empirical value.

    Raises: ValueError for a non-finite or non-positive height or optional
    input, and for an unsupported system_type (raised by empirical_period_s).

    Units: metres, square metres, seconds.

    References:
        [REF NBC105-2025 §5.1, printed p. 28; §5.1.2, printed p. 29;
             §5.1.3, printed p. 30 (repo citation)]
    """
    h = float(height_m)
    if not math.isfinite(h) or h <= 0:
        raise ValueError("height_m must be finite and positive")
    def positive_optional(value, name):
        if value in (None, ""):
            return None
        number=float(value)
        if not math.isfinite(number) or number<=0:
            raise ValueError(f"{name} must be finite and positive when supplied")
        return number
    aw_x=positive_optional(wall_aw_x_m2,'wall_aw_x_m2')
    aw_y=positive_optional(wall_aw_y_m2,'wall_aw_y_m2')
    rayleigh_x=positive_optional(rayleigh_x_s,'rayleigh_x_s')
    rayleigh_y=positive_optional(rayleigh_y_s,'rayleigh_y_s')
    system_type = str(system_type).strip().lower()
    # [REF NBC105-2025 §5.1.2, printed p. 29] kt and Eq. 5.1(2) live in the
    # shared clause 5 module; this function only routes to it.
    from components.nbc105.clause_05_dynamic_characteristics import (
        amplified_period_s, empirical_period_s)
    empirical = {}
    for axis, aw in (("X", aw_x), ("Y", aw_y)):
        if "concrete shear-wall" in system_type and aw is None:
            empirical[axis] = None
        else:
            empirical[axis] = empirical_period_s(h, system_type, aw)
    out = {"height_m": h, "system_type": system_type,
           "wall_Aw_X_m2": aw_x,
           "wall_Aw_Y_m2": aw_y,
           "rayleigh_X_s": rayleigh_x,
           "rayleigh_Y_s": rayleigh_y,
           "empirical_X_s": empirical["X"], "empirical_Y_s": empirical["Y"],
           "amplified_empirical_X_s": None if empirical["X"] is None else amplified_period_s(empirical["X"]),
           "amplified_empirical_Y_s": None if empirical["Y"] is None else amplified_period_s(empirical["Y"])}
    for axis in ("X", "Y"):
        tr = out[f"rayleigh_{axis}_s"]
        te = out[f"amplified_empirical_{axis}_s"]
        out[f"adopted_design_period_{axis}_s"] = None if tr is None or te is None else min(tr, te)
        out[f"adopted_period_status_{axis}"] = (
            "INCOMPLETE: supply direction-specific wall Aw" if te is None else
            "INCOMPLETE: supply NBC Rayleigh period to determine lesser adopted value" if tr is None else
            "READY: adopted period is lesser of Rayleigh and amplified empirical")
    return out


def _series(modal_properties, key, n, fallback=None):
    values = modal_properties.get(key) if isinstance(modal_properties, dict) else None
    if values is None:
        if fallback is None:
            return [None] * n
        values = fallback
    try:
        values = list(values)
    except TypeError:
        return [None] * n
    values = [float(v) for v in values[:n]]
    return values + [None] * (n - len(values))


def modal_response_nodes(model_data):
    """Choose diaphragm masters and actual perimeter-extreme response nodes.

    Args:
        model_data: Assembled diaphragm groups and original node coordinates (m).

    Returns:
        Ordered unique node tags, story names, roles and coordinates (m).

    References:
        [REF docs/source/components/modal/analysis.py.md]

    Limitations:
        The first source candidate wins tied extrema. Missing slave coordinates
        retain the existing exclusion rule. Selection is for response reporting,
        not proof of native diaphragm or constraint equivalence.
    """
    nodes = model_data["nodes"]
    result = []
    seen = set()
    for group in sorted(model_data.get("diaphragms", []),
                        key=lambda item: item["master_xyz"][2]):
        story = "Storey_" + str(group["storey_number"])
        master = int(group["master_tag"])
        candidates = [(master, "master")]
        # Resolve each slave's original coordinates once; preserve key
        # precedence, missing-node exclusion and source order for tied extrema.
        slaves = [
            (int(tag), xyz)
            for tag in group.get("slave_node_tags", [])
            if (xyz := nodes.get(str(tag), nodes.get(tag))) is not None
        ]
        if slaves:
            for axis, label in ((0, "x_min"), (0, "x_max"),
                                (1, "y_min"), (1, "y_max")):
                extreme = min(slaves, key=lambda item: item[1][axis]) if label.endswith("min") else max(slaves, key=lambda item: item[1][axis])
                candidates.append((extreme[0], label))
        for tag, role in candidates:
            if tag in seen:
                continue
            seen.add(tag)
            xyz = nodes.get(str(tag), nodes.get(tag))
            if xyz is None and tag == master:
                xyz = group["master_xyz"]
            if xyz is None:
                raise ValueError(f"Modal response node {tag} has no coordinates.")
            result.append(dict(
                story_name=story, node_tag=tag, role=role,
                x_m=float(xyz[0]), y_m=float(xyz[1]), z_m=float(xyz[2])))
    return result


def export_story_mode_shapes(ops, eigvals, periods, story_nodes, output_dir):
    """Export raw and per-mode normalized diaphragm/perimeter mode ordinates.

    Args:
        ops: Active OpenSees-compatible domain with computed eigenvectors.
        eigvals: Eigenvalues as omega squared, (rad/s)^2 for the consistent kN-m-s model.
        periods: Corresponding modal periods (s).
        story_nodes: Ordered response-node catalog with coordinates (m).
        output_dir: Derived result directory.

    Returns:
        Path to the mode-shape CSV.

    References:
        [REF docs/source/components/modal/analysis.py.md]

    Limitations:
        Mode ordinates retain solver normalization; the reported translational
        normalization is the maximum absolute selected translational ordinate.
        Reject unequal eigenvalue/period sequences, invalid mode scalars and
        nonfinite six-DOF ordinates before publication. Buffer only one mode;
        atomically publish a complete CSV on success.
        An empty response leaves any existing report unchanged. Linked output
        paths are refused. Atomic replacement is not a power-loss durability
        guarantee. This export does not establish native modal equivalence or
        mass coverage.
    """
    import os
    import tempfile
    from components.inputs.output_contract import _refuse_linked_output_target

    out = Path(output_dir)
    path = out / "Modal_Story_Mode_Shapes.csv"
    _refuse_linked_output_target(path)
    out.mkdir(parents=True, exist_ok=True)
    stream = None
    tmp = None
    writer = None
    try:
        for mode, (eigenvalue, period) in enumerate(zip(eigvals, periods, strict=True), 1):
            eigenvalue, period = float(eigenvalue), float(period)
            if not (math.isfinite(eigenvalue) and eigenvalue > 0
                    and math.isfinite(period) and period > 0):
                raise ValueError(f"Invalid eigenvalue or period for mode {mode}")
            mode_rows = []
            for node in story_nodes:
                vector = [float(ops.nodeEigenvector(
                    int(node["node_tag"]), mode, dof)) for dof in range(1, 7)]
                if not all(map(math.isfinite, vector)):
                    raise ValueError(f"Nonfinite eigenvector for mode {mode}, node {node['node_tag']}")
                mode_rows.append(dict(
                    mode=mode, eigenvalue_s_2=eigenvalue,
                    period_s=period, story_name=node["story_name"],
                    node_tag=int(node["node_tag"]), node_role=node["role"],
                    x_m=node["x_m"], y_m=node["y_m"], z_m=node["z_m"],
                    ux_raw=vector[0], uy_raw=vector[1], uz_raw=vector[2],
                    rx_raw=vector[3], ry_raw=vector[4], rz_raw=vector[5]))
            normalization = max(
                (max(abs(row["ux_raw"]), abs(row["uy_raw"]), abs(row["uz_raw"]))
                 for row in mode_rows), default=0.0)
            for row in mode_rows:
                row["translation_normalization"] = normalization
                row["ux_normalized"] = row["ux_raw"] / normalization if normalization else 0.0
                row["uy_normalized"] = row["uy_raw"] / normalization if normalization else 0.0
                row["uz_normalized"] = row["uz_raw"] / normalization if normalization else 0.0
            if mode_rows:
                if writer is None:
                    _refuse_linked_output_target(path)
                    stream = tempfile.NamedTemporaryFile(
                        mode="w", newline="", encoding="utf-8-sig",
                        dir=out, prefix=".modal_shapes_", suffix=".tmp",
                        delete=False)
                    tmp = Path(stream.name)
                    writer = csv.DictWriter(stream, fieldnames=list(mode_rows[0]))
                    writer.writeheader()
                writer.writerows(mode_rows)
        if stream is not None:
            stream.close()
            _refuse_linked_output_target(path)
            os.replace(tmp, path)
    finally:
        try:
            if stream is not None and not stream.closed:
                stream.close()
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    return path


@timed_outputs('Modal analysis','output_dir')
def run_nbc105_modal_audit(ops, *, nmodes=30, output_dir=".",
                           solver="PythonSparse", target_mass_percent=90.0,
                           max_frequency_hz=33.0, report_prefix="NBC105_Modal_V111",
                           period_inputs=None, fundamental_mode_x=None,
                           fundamental_mode_y=None, story_nodes=()):
    """Run eigenanalysis and write CSV/JSON/text audit files.

    Purpose: run the eigenanalysis, read the OpenSees modal participating-mass
    ratios, check the directional mass target (default 90 percent) and flag modes
    at or above the 33 Hz limit, optionally compare modal periods with the
    NBC 105:2025 §5.1 period estimate, and write the CSV, JSON and text files.

    Args:
        ops: imported ``openseespy.opensees`` module with the model already built.
        nmodes: requested eigenpairs. Increase if either X or Y cumulative
            participation is below the NBC threshold.
        output_dir: folder for all modal audit outputs.
        solver: ``PythonSparse`` is recommended for building-scale models.
            Native OpenSees solvers may fail to return promptly on large sparse
            systems; fallback only occurs after a native call returns or raises.
        target_mass_percent: NBC target defaults to 90% in each horizontal axis.
        max_frequency_hz: NBC §7.3 modal-combination limit, 33 Hz.
        report_prefix: file stem of the .json/.csv/.txt outputs.
        period_inputs: optional dict of keyword arguments for
            nbc105_period_estimate.
        fundamental_mode_x, fundamental_mode_y: optional reviewed 1-based mode
            numbers (otherwise the mode with the largest directional participation
            is reported only as a candidate).
        story_nodes: optionally requests the story mode-shape CSV.

    Returns a JSON-serializable result dictionary. This is a modal audit only;
    no response-spectrum forces or design actions are generated here.

    Raises: ValueError for an invalid nmodes, target_mass_percent,
    max_frequency_hz or fundamental mode number; RuntimeError when OpenSees
    returns no eigenvalues or a non-finite or non-positive eigenvalue.

    Units: periods in seconds, frequencies in Hz, participation in percent
    (OpenSees modalProperties reports percent), eigenvalues as omega squared,
    (rad/s)^2 for the consistent kN-m-s model.

    References:
        [REF NBC105-2025 §7.3, printed pp. 40–41 (repo citation)] 90 percent directional participation and 33 Hz limit.
        [REF NBC105-2025 §5.1, printed pp. 28–30 (repo citation)] optional period check.
        [REF OpenSees 'eigen' command; OpenSees 'modalProperties' command]

    Limitations: this is mass-coverage evidence only. Reaching the target is not
    engineering acceptance; the result records native_etabs_opensees_equivalence
    as NOT_VERIFIED. Modal combination (NBC 105:2025 §7.4), base-shear scaling
    (§7.5) and the missing-mass correction are not performed here.
    """
    from components.shared.eigen_solver import validated_mode_count
    nmodes = validated_mode_count(nmodes, name="nmodes")
    if isinstance(target_mass_percent, bool) or not (
        0.0 < float(target_mass_percent) <= 100.0):
        raise ValueError("target_mass_percent must be in (0, 100]")
    if not math.isfinite(float(max_frequency_hz)) or float(max_frequency_hz) <= 0:
        raise ValueError("max_frequency_hz must be finite and positive")
    # Validate manually selected mode identities before launching the solver.
    for axis, selected in (("X", fundamental_mode_x), ("Y", fundamental_mode_y)):
        if selected is not None:
            validated_mode_count(selected, name=f"fundamental_mode_{axis}")
    started = time.perf_counter()
    from components.shared.eigen_solver import solve_eigen
    with operation_timing(output_dir, "Modal eigensolver"):
        eigvals = [float(x) for x in solve_eigen(ops, nmodes, solver)]
        if not eigvals:
            raise RuntimeError("OpenSees returned no eigenvalues")
        if any(not math.isfinite(x) or x <= 0 for x in eigvals):
            raise RuntimeError("Eigenvalues must be finite and positive; inspect model stability, restraints, and mass")

    # modalProperties reports participation ratios in percent (not fractions).
    with operation_timing(output_dir, "Modal mass participation"):
        props = ops.modalProperties("-return")
    n = len(eigvals)
    periods = _series(props, "eigenPeriod", n,
                      [2.0 * math.pi / math.sqrt(v) for v in eigvals])
    omegas = _series(props, "eigenOmega", n,
                     [math.sqrt(v) for v in eigvals])
    freqs = _series(props, "eigenFrequency", n,
                    [1.0 / t for t in periods])
    ux_pct = _series(props, "partiMassRatiosMX", n)
    uy_pct = _series(props, "partiMassRatiosMY", n)
    rz_pct = _series(props, "partiMassRatiosRMZ", n)
    ux_cum = _series(props, "partiMassRatiosCumuMX", n)
    uy_cum = _series(props, "partiMassRatiosCumuMY", n)
    rz_cum = _series(props, "partiMassRatiosCumuRMZ", n)

    rows = []
    for i in range(n):
        scores=[ux_pct[i] or 0.,uy_pct[i] or 0.,rz_pct[i] or 0.]
        order=sorted(range(3),key=lambda j:scores[j],reverse=True)
        classification='Other / low horizontal participation' if scores[order[0]]<1. else ['Translation X','Translation Y','Rotation Z'][order[0]]
        if scores[order[1]]>=0.5*scores[order[0]]:classification='Mixed '+classification
        rows.append({
            "classification_candidate":classification,
            "classification_basis":"Heuristic from individual UX/UY/RZ effective mass percentages; inspect eigenvector; not a code acceptance rule",
            "mode": i + 1,
            "eigenvalue_lambda_s-2": eigvals[i],
            "omega_rad_s": omegas[i],
            "frequency_Hz": freqs[i],
            "period_s": periods[i],
            "UX_participation_percent": ux_pct[i],
            "UX_cumulative_percent": ux_cum[i],
            "UY_participation_percent": uy_pct[i],
            "UY_cumulative_percent": uy_cum[i],
            "RZ_participation_percent": rz_pct[i],
            "RZ_cumulative_percent": rz_cum[i],
            "below_33_Hz": bool(freqs[i] < float(max_frequency_hz)),
            "mode_in_lateral_resisting_system": "REVIEW_MODE_SHAPE",
            "modal_combination_included_by_frequency_rule": bool(freqs[i] < float(max_frequency_hz)),
            "above_33_Hz_missing_mass_followup_required": bool(freqs[i] >= float(max_frequency_hz)),
        })

    mode_shape_path = None
    if story_nodes:
        with operation_timing(output_dir, "Modal story mode-shape export"):
            mode_shape_path = export_story_mode_shapes(
                ops, eigvals, periods, story_nodes, output_dir)

    ux_final = ux_cum[-1]
    uy_final = uy_cum[-1]
    ux_ok = ux_final is not None and ux_final >= float(target_mass_percent)
    uy_ok = uy_final is not None and uy_final >= float(target_mass_percent)
    first90 = {}
    for axis, seq in (("X", ux_cum), ("Y", uy_cum)):
        first90[axis] = next((i + 1 for i, val in enumerate(seq)
                              if val is not None and val >= float(target_mass_percent)), None)
    high_modes = [r["mode"] for r in rows if r["above_33_Hz_missing_mass_followup_required"]]
    period_check = None
    if period_inputs:
        period_check = nbc105_period_estimate(**period_inputs)
        for axis, mode in (("X", fundamental_mode_x), ("Y", fundamental_mode_y)):
            if mode is None:
                # Candidate only: mixed translation/torsion requires review of mode shapes.
                ratios = ux_pct if axis == "X" else uy_pct
                mode = max(range(n), key=lambda j: ratios[j] if ratios[j] is not None else -1) + 1
                period_check[f"candidate_modal_mode_{axis}"] = mode
                period_check[f"candidate_modal_period_{axis}_s"] = periods[mode - 1]
                period_check[f"modal_period_candidate_note_{axis}"] = "Mode with largest directional participation; inspect shape and confirm manually."
            else:
                mode = validated_mode_count(mode, name=f"fundamental_mode_{axis}")
                if mode < 1 or mode > n:
                    raise ValueError(f"fundamental_mode_{axis} must be between 1 and {n}")
                period_check[f"reviewed_modal_mode_{axis}"] = mode
                period_check[f"reviewed_modal_period_{axis}_s"] = periods[mode - 1]
            modal_t = period_check.get(f"reviewed_modal_period_{axis}_s", period_check.get(f"candidate_modal_period_{axis}_s"))
            adopted = period_check.get(f"adopted_design_period_{axis}_s")
            period_check[f"modal_to_adopted_period_ratio_{axis}"] = None if adopted is None or not adopted else modal_t / adopted
    from components.nbc105.clause_07_modal_response_spectrum import modal_mass_participation_profile
    mass_coverage = {}
    for axis, seq in (("X", ux_pct), ("Y", uy_pct)):
        # [REF NBC105-2025 §7.3, printed p. 40] cumulative to 100 percent with the 90 percent region highlighted
        if all(v is not None for v in seq):
            try:
                profile = modal_mass_participation_profile(seq, periods_s=periods)
            except ValueError as exc:
                profile = {"status": "NOT_EVALUATED", "reason": str(exc)}
            else:
                for row, region in zip(rows, profile["regions"]):
                    row["mass_region_" + axis] = region["region"]
                    row["highlight_90_region_" + axis] = region["highlight_90_region"]
        else:
            profile = {"status": "NOT_EVALUATED", "reason": "missing per-mode participation values"}
        mass_coverage[axis] = profile
    from components.nbc105.clause_07_missing_mass import missing_mass_gate
    mm_gate = {}
    for axis, seq in (("X", ux_pct), ("Y", uy_pct)):
        # [REF NBC105-2025 §7.3, printed p. 41] gate for the 33 Hz missing-mass correction (arithmetic on the returned modes)
        try:
            mm_gate[axis] = missing_mass_gate(freqs, seq) if all(v is not None for v in seq) and all(f is not None for f in freqs) else {"status": "NOT_EVALUATED", "missing": ["PER_MODE_PARTICIPATION_AND_FREQUENCY"]}
        except ValueError as exc:
            mm_gate[axis] = {"status": "NOT_EVALUATED", "missing": [str(exc)]}
    result = {
        "standard": "NBC 105:2025",
        "clauses": ["7.3 Number of Modes to be Considered", "7.4 Combination of Modal Effects", "7.5 Scale Factor for Design Values of the Combined Response"],
        "requested_modes": nmodes,
        "returned_modes": n,
        "eigensolver": str(solver),
        "target_directional_mass_percent": float(target_mass_percent),
        # §7.3 uses an exclusive upper bound. Keep the old JSON key for readers of V111.
        "modal_combination_cutoff_hz_exclusive": float(max_frequency_hz),
        "minimum_modal_combination_frequency_hz": float(max_frequency_hz),
        "cumulative_UX_percent": ux_final,
        "cumulative_UY_percent": uy_final,
        "UX_90_percent_reached": bool(ux_ok),
        "UY_90_percent_reached": bool(uy_ok),
        "first_mode_reaching_target": first90,
        "mass_coverage": mass_coverage,
        "missing_mass_gate": mm_gate,
        "reached_90_at_mode": {k: v.get("reached_90_at_mode") for k, v in mass_coverage.items()},
        "reached_100_at_mode": {k: v.get("reached_100_at_mode") for k, v in mass_coverage.items()},
        "NBC_5_1_period_check": period_check,
        "increase_requested_modes_if_target_not_reached": not (ux_ok and uy_ok),
        "modes_at_or_above_33_Hz": high_modes,
        "missing_mass_correction": "REQUIRED BUT NOT CALCULATED BY THIS AUDIT" if high_modes else f"No returned modes at/above {max_frequency_hz:g} Hz; verify requested mode range is sufficient.",
        "horizontal_resisting_system_mode_review": "REQUIRED: inspect and classify mode shapes; code cannot infer which modes belong to the LFRS.",
        "modal_combination": "NOT PERFORMED: NBC 105:2025 §7.4, p. 41. If using SRSS, first add unsigned responses of modes with frequencies within 15%.",
        "base_shear_scaling": "NOT PERFORMED: compare combined MRSM base shear with ESM base shear and apply §7.5 when required.",
        "rows": rows,
        "mass_coverage_only_status": "TARGET_MET_NATIVE_MODEL_UNVERIFIED" if ux_ok and uy_ok else "TARGET_NOT_MET",
        "native_etabs_opensees_equivalence": "NOT_VERIFIED",
        "rayleigh_input_origin": "EXTERNAL_REFERENCE_NOT_RECOMPUTED_BY_MODAL_SOLVER" if period_inputs else "NO_PERIOD_INPUTS",
        "story_mode_shapes_csv": str(mode_shape_path) if mode_shape_path else None,
    }
    out = Path(output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / f"{report_prefix}.json"
    csv_path = out / f"{report_prefix}.csv"
    txt_path = out / f"{report_prefix}.txt"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    elapsed = time.perf_counter() - started
    result["elapsed_seconds"] = elapsed
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    lines = [
        "NBC 105:2025 MODAL AUDIT — OpenSeesPy",
        f"Modes returned: {n} (requested {nmodes}); solver: {solver}",
        f"90% seismic mass target: UX={ux_final if ux_final is not None else 'unavailable'}% ({'PASS' if ux_ok else 'NOT MET'}), "
        f"UY={uy_final if uy_final is not None else 'unavailable'}% ({'PASS' if uy_ok else 'NOT MET'})",
        f"First mode reaching target: X={first90['X']}, Y={first90['Y']}",
        f"Modes >= {max_frequency_hz:g} Hz: {high_modes or 'none among returned modes'}",
        "NBC §5.1 period check: " + (json.dumps(period_check, sort_keys=True) if period_check else "NOT RUN: supply height/system and (for adopted period) Rayleigh periods."),
        "Missing-mass correction: " + result["missing_mass_correction"],
        result["horizontal_resisting_system_mode_review"],
        result["modal_combination"],
        result["base_shear_scaling"],
        f"Elapsed: {elapsed:.3f} s",
        "",
        "Mode | T(s) | f(Hz) | UX % / cumulative % | UY % / cumulative % | RZ %",
    ]
    for r in rows:
        def fmt(x): return "NA" if x is None else f"{x:.4f}"
        lines.append(f"{r['mode']:>4} | {fmt(r['period_s'])} | {fmt(r['frequency_Hz'])} | "
                     f"{fmt(r['UX_participation_percent'])} / {fmt(r['UX_cumulative_percent'])} | "
                     f"{fmt(r['UY_participation_percent'])} / {fmt(r['UY_cumulative_percent'])} | "
                     f"{fmt(r['RZ_participation_percent'])}")
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[NBC105 MODAL] {'MASS_COVERAGE_PASS_NATIVE_MODEL_UNVERIFIED' if ux_ok and uy_ok else 'MASS_COVERAGE_REVIEW'} | "
          f"UX={ux_final if ux_final is not None else 'NA'}% | "
          f"UY={uy_final if uy_final is not None else 'NA'}% | "
          f">=33Hz modes={len(high_modes)} | elapsed={elapsed:.3f}s")
    return result


def compare_reference_mode_shapes(reference_shapes, reference_periods, centers, native_shapes, *, case):
    """Mass-weighted horizontal diaphragm MAC; diagnostic, not model acceptance.

    Use exact source case, story/diaphragm and common master coordinates.
    Mass weights are the ETABS reference metric, NOT the native mass matrix.
    Ritz vectors need not be independent eigenvectors. Report ambiguous,
    missing and zero-norm shapes; never assign unique modes by ordinal alone.

    References:
        [REF docs/source/components/modal/analysis.py.md]
    """
    import numpy as np
    from collections import Counter
    from components.shared.eigen_solver import validated_mode_count

    def number(value):
        if isinstance(value, bool) or not math.isfinite(float(value)):
            raise ValueError("Nonfinite or boolean mode-shape quantity")
        return float(value)

    def story_number(value, prefix):
        if not isinstance(value, str) or not value.startswith(prefix):
            raise ValueError("Unexpected storey identity: " + str(value))
        n = validated_mode_count(value[len(prefix):], name="storey")
        if value != prefix + str(n):
            raise ValueError("Noncanonical storey identity: " + value)
        return n

    if not isinstance(case, str) or not case.strip():
        raise ValueError("Exact ETABS modal case required")
    floors = {}
    for r in centers:
        s = story_number(r["Story"], "Story")
        if s in floors:
            raise ValueError("Expected one diaphragm reference per storey")
        mx, my = number(r["Mass X"]), number(r["Mass Y"])
        if min(mx, my) <= 0:
            raise ValueError("Nonpositive reference floor mass")
        floors[s] = (r["Diaphragm"], mx, my, number(r["XCM"]), number(r["YCM"]))
    if not floors:
        raise ValueError("Missing diaphragm centers")
    periods = {}
    for r in reference_periods:
        m = validated_mode_count(r["Mode"], name="reference mode")
        p = number(r["Period"])
        if r["Case"] != case or m in periods or p <= 0:
            raise ValueError("Unexpected reference mode period identity")
        periods[m] = p
    ref, native, coords, inertia, native_periods, masters = {}, {}, {}, {}, {}, {}
    for r in reference_shapes:
        if r["Output Case"] != case or r["Step Type"] != "Mode":
            raise ValueError("Expected exact reference modal shape rows")
        m = validated_mode_count(r["Step Number"], name="reference shape mode")
        s = story_number(r["Story"], "Story")
        if m not in periods or s not in floors or s in ref.setdefault(m, {}):
            raise ValueError("Duplicate or unknown reference modal shape identity")
        d,mx,my,x,y = floors[s]
        q = tuple(number(r[k]) for k in ("X", "Y", "Z"))
        j = number(r["Diaphragm MMI RZ"])
        if (r["Diaphragm"] != d or r["Diaphragm Mass X"] != mx or r["Diaphragm Mass Y"] != my
                or math.dist(q[:2], (x,y)) > 1e-6 or j <= 0
                or (s in coords and math.dist(coords[s], q) > 1e-6)
                or (s in inertia and inertia[s] != j)):
            raise ValueError("Reference diaphragm geometry or metric changed across modes")
        coords[s], inertia[s] = q, j
        ref[m][s] = tuple(number(r[k]) for k in ("UX", "UY", "RZ"))
    if not ref or any(set(rows) != set(floors) for rows in ref.values()):
        raise ValueError("Incomplete reference mode-shape floor coverage")
    for r in native_shapes:
        if r["node_role"] != "master":
            continue
        m = validated_mode_count(r["mode"], name="native mode")
        s = story_number(r["story_name"], "Storey_")
        p = number(r["period_s"])
        tag = validated_mode_count(r["node_tag"], name="native master node")
        q = tuple(number(r[k]) for k in ("x_m", "y_m", "z_m"))
        if (s not in floors or s in native.setdefault(m,{}) or p <= 0
                or math.dist(q, coords[s]) > 1e-6
                or (s in masters and masters[s] != tag)
                or (m in native_periods and native_periods[m] != p)):
            raise ValueError("Native master identity, geometry or period mismatch")
        masters[s], native_periods[m] = tag,p
        native[m][s] = tuple(number(r[k]) for k in ("ux_raw", "uy_raw", "rz_raw"))
    if (not native or len(set(masters.values())) != len(floors)
            or any(set(rows) != set(floors) for rows in native.values())):
        raise ValueError("Incomplete or ambiguous native mode-shape floor coverage")
    order = sorted(floors)
    weights = np.sqrt([v for s in order for v in (floors[s][1]/1000, floors[s][2]/1000, inertia[s])])

    def normalized(rows):
        # Scaling before weighting avoids overflow from arbitrary normalization.
        vector = np.array([v for s in order for v in rows[s]], dtype=float)
        scale = float(np.max(np.abs(vector)))
        if scale == 0:
            return None
        vector = (vector / scale) * weights
        norm = float(np.linalg.norm(vector))
        if not math.isfinite(norm) or norm == 0:
            raise ValueError("Invalid weighted shape norm")
        return vector / norm

    nr = {m: normalized(rows) for m, rows in native.items()}
    results = []
    for m, p in sorted(periods.items()):
        item = {"reference_mode":m, "reference_period_s":p, "best_native_mode":None,
                "mac":None, "runner_up_mac":None, "runner_up_native_mode":None}
        v = normalized(ref[m]) if m in ref else None
        if v is None:
            item["status"] = "ZERO_REFERENCE_HORIZONTAL_NORM" if m in ref else "REFERENCE_SHAPE_NOT_EXPORTED"
        else:
            scores = sorted(((min(1., max(0., float(np.dot(v,w))**2)), n)
                             for n,w in nr.items() if w is not None), key=lambda pair:(-pair[0],pair[1]))
            if not scores:
                item["status"] = "NO_NONZERO_NATIVE_HORIZONTAL_SHAPE"
            else:
                mac,n = scores[0]
                item.update(status="BEST_SHAPE_CANDIDATE_NOT_ACCEPTED",best_native_mode=n,mac=mac,
                            native_period_s=native_periods[n],period_difference_percent=100*(native_periods[n]-p)/p)
                if len(scores)>1:
                    item["runner_up_mac"],item["runner_up_native_mode"] = scores[1]
        results.append(item)
    counts = Counter(r["best_native_mode"] for r in results if r["best_native_mode"] is not None)
    for row in results:
        row["shared_best_candidate"] = counts[row["best_native_mode"]] > 1
    return {"status":"ARCHIVED_MODE_SHAPE_DIAGNOSTIC_ONLY", "native_etabs_opensees_equivalence":"NOT_VERIFIED",
            "source_model_identity":"UNVERIFIED", "reference_case":case, "floor_count":len(floors),
            "reference_period_modes":len(periods), "reference_shape_modes":len(ref), "native_shape_modes":len(native),
            "native_zero_horizontal_modes":[m for m,w in sorted(nr.items()) if w is None],
            "metric":"ETABS floor UX/UY mass (tonne) and RZ inertia (tonne-m2); not native mass matrix",
            "rows":results}
