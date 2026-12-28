"""Model MRSM: mode-by-mode OpenSees RSA, CQC, NBC force scaling and drift."""
from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio
from components.shared.file_hashing import sha256_file
from components.shared.timing import operation_timing
from pathlib import Path
import csv,json,math,time
import numpy as np


def _runtime_repo_root():
    """Repository/runtime root in both direct-module and exec facade contexts.

    Root-level compatibility facades set _component_source to the actual
    components/<package>/<module>.py. __file__ alone then names the facade
    and its parents[2] would point outside the active project.
    """
    from components.shared.repository_paths import runtime_repo_root
    return runtime_repo_root(__file__, globals().get("_component_source"))
from OpenSees_Timing_V130 import timed_outputs
from NBC105_Spectrum_Scaling_V115 import spectral_shape_ch
from OpenSees_Response_Checks_V132 import write_csv,drift_check

def cqc_matrix(omega,zeta=.05):
    """Return the shared Clause 7 modal correlation matrix.

    Args:
        omega: Modal circular frequencies (rad/s).
        zeta: Common dimensionless damping ratio.

    Returns:
        NumPy floating-point CQC correlation matrix.

    References:
        [REF components/nbc105/clause_07_modal_response_spectrum.py]
        [REF Wilson, Der Kiureghian and Bayo (1981), pp. 187–192, doi:10.1002/eqe.4290090207]
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Equal modal damping; the shared Clause 7 owner defines validation.
    """
    from components.nbc105.clause_07_modal_response_spectrum import cqc_correlation_matrix
    return np.asarray(cqc_correlation_matrix(omega,zeta),dtype=float)

def combine(values,rho):
    """Combine modal ordinates through the existing quadratic CQC expression.

    Args:
        values: Signed modal response array, with mode as the first dimension.
        rho: Modal correlation matrix.

    Returns:
        Nonnegative component-wise CQC envelope in the input response units.

    References:
        [REF components/nbc105/clause_07_modal_response_spectrum.py]
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Envelopes do not represent simultaneous physical response states.
    """
    a=np.asarray(values,float)
    return np.sqrt(np.maximum(0.,np.einsum('i...,ij,j...->...',a,rho,a)))

def design_cd(T,cfg):
    """Evaluate the existing canonical Clause 7 design spectral ordinate.

    Args:
        T: Modal period (s).
        cfg: Declared NBC spectrum, hazard, limit-state and system factors.

    Returns:
        Dimensionless modal design acceleration coefficient.

    References:
        [REF components/nbc105/clause_07_modal_response_spectrum.py]
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Source hazard and structural-system applicability require verification.
    """
    from components.nbc105.clause_07_modal_response_spectrum import modal_design_coefficient
    elastic=spectral_shape_ch(T,cfg['soil'],'dynamic')*float(cfg['Z'])*float(cfg['I'])
    return modal_design_coefficient(elastic if cfg['limit_state']=='ULS' else .2*elastic,
            ductility=float(cfg['rmu']) if cfg['limit_state']=='ULS' else None,
            overstrength=float(cfg['omegau']) if cfg['limit_state']=='ULS' else float(cfg['omegas']),
            limit_state=cfg['limit_state'])


def _validate_structural_system_rows(config):
    """Check any declared X/Y Table 5-2 rows against the shared MRSM factors."""
    if "structural_system_rows" not in config:
        return None

    from components.nbc105.clause_05_dynamic_characteristics import table_5_2_system_factors

    rows = config["structural_system_rows"]
    if not isinstance(rows, dict) or set(rows) != {"X", "Y"}:
        raise ValueError("structural_system_rows must give exact NBC Table 5-2 row numbers for X and Y")
    x_factors = table_5_2_system_factors(rows["X"])
    y_factors = table_5_2_system_factors(rows["Y"])
    if x_factors["row"] != y_factors["row"]:
        raise ValueError(
            "NBC 105:2025 §5.3.4 requires separate factors for different systems "
            f"in X (Table 5-2 row {rows['X']}) and Y (row {rows['Y']}). "
            "This MRSM runner uses shared factors and cannot run that configuration."
        )

    for config_key, table_key in (("rmu", "Rmu"), ("omegau", "Omega_u"), ("omegas", "Omega_s")):
        expected = x_factors[table_key]
        message = f"NBC Table 5-2 row {rows['X']} requires {config_key}={expected:g} for both axes"
        try:
            actual = float(config.get(config_key))
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(message) from exc
        if actual != expected:
            raise ValueError(message)
    return dict(rows)


def _floor_member_tags(data, groups, ns):
    """Prepare the existing geometric floor membership in original node order.

    Coordinates and sorted groups remain fixed during one assembled-axis run.
    Preserve the exact two-sided tolerance and lower-floor predicate, including
    empty or overlapping groups; do not replace this with seismic-mass allocation.
    """
    result = []
    for g in groups:
        z = g['master_xyz'][2]
        lower = max([data['base_z_m']] + [
            q['master_xyz'][2] for q in groups if q['master_xyz'][2] < z - 1e-7])
        result.append(tuple(n for n in ns
                            if lower + 1e-7 < data['nodes'][str(n)][2] <= z + 1e-7))
    return tuple(result)


def _floor_eccentricity_properties(data, groups, floor_members, axis):
    """Prepare invariant source floor breadth and mass for accidental torsion.

    Args:
        data: Fixed assembled source coordinates and nodal mass mapping.
        groups: Ordered diaphragm descriptors.
        floor_members: Ordered original geometric floor membership.
        axis: MRSM excitation direction, X or Y.

    Returns:
        Ordered (master tag, perpendicular breadth in m, source mass) tuples.

    References:
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Reuse only within one axis and fixed assembled mass/geometry state.
        Retain original breadth and sum expressions; this is not proof of
        native mass distribution or accidental-torsion engineering acceptance.
    """
    result = []
    for g, members in zip(groups, floor_members):
        floor_nodes = [data['nodes'][str(n)] for n in g['slave_node_tags']
                       if str(n) in data['nodes']]
        breadth = (max(v[1 if axis == 'X' else 0] for v in floor_nodes)
                   - min(v[1 if axis == 'X' else 0] for v in floor_nodes))
        mass = sum(float(data['nodal_mass'].get(str(n), 0.)) for n in members)
        result.append((g['master_tag'], breadth, mass))
    return tuple(result)


def _prepare_floor_edges(data, groups, axis):
    """Prepare fixed storey edge offsets for one assembled MRSM axis.

    Args:
        data: Source coordinates and base elevation (m).
        groups: Original ordered diaphragm descriptors.
        axis: Excitation direction, X or Y.

    Returns:
        Ordered edge tuples containing upper/lower master tags, lower-floor
        presence, perpendicular offsets (m), and storey heights (m).

    References:
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Geometry must remain fixed for the axis run. Preserve the original
        min/max edge order and source node inclusion. Not native validation.
    """
    result = []
    perp = 1 if axis == 'X' else 0
    for index, g in enumerate(groups):
        lower = groups[index-1] if index else None
        h = g['master_xyz'][2]-(lower['master_xyz'][2] if lower else data['base_z_m'])
        pts = [data['nodes'][str(n)] for n in g['slave_node_tags']
               if str(n) in data['nodes']]
        for position in (min(p[perp] for p in pts), max(p[perp] for p in pts)):
            result.append((g['master_tag'], lower['master_tag'] if lower else None,
                           bool(lower), position-g['master_xyz'][perp],
                           position-lower['master_xyz'][perp] if lower else 0., h))
    return tuple(result)


def _modal_floor_edge_drifts(properties, axis, ops, dof, response_sign):
    """Calculate ordered edge drift ratios from current solver displacements.

    Args:
        properties: Fixed edge tuples from _prepare_floor_edges.
        axis: Excitation direction, X or Y.
        ops: Active OpenSees interface.
        dof: Translational direction index.
        response_sign: Existing modal response sign.

    Returns:
        Signed edge drift ratios in original floor and edge order.

    References:
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Preserve the original displacement-query order, base zero, arithmetic
        and sign. Do not cache solver responses between modes.
    """
    sign = -1 if axis == 'X' else 1
    edges = []
    for upper, lower, has_lower, upper_offset, lower_offset, h in properties:
        upper_u = ops.nodeDisp(upper, dof)+sign*ops.nodeDisp(upper, 6)*upper_offset
        lower_u = (ops.nodeDisp(lower, dof)+sign*ops.nodeDisp(lower, 6)*lower_offset) if has_lower else 0.
        edges.append((upper_u-lower_u)/h*response_sign)
    return edges


def _prepare_floor_shear_masses(data, floor_members):
    """Prepare source nodal masses for the existing modal floor-shear sum.

    Args:
        data: Fixed assembled nodal mass mapping.
        floor_members: Ordered source floor membership, including duplicates.

    Returns:
        Per-floor tuples of original node tags and float source masses.

    References:
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Reuse only within one axis and fixed source mass state. Preserve
        zero defaults, conversion, membership and order; no mass rescaling
        or native mass-operator acceptance.
    """
    return tuple(tuple((n, float(data['nodal_mass'].get(str(n), 0.)))
                       for n in members) for members in floor_members)


def _modal_floor_shear_forces(prepared, ops, mode, dof, gamma, Sa):
    """Return ordered per-floor modal inertia forces before cumulative sum.

    Args:
        prepared: Ordered node/mass pairs from _prepare_floor_shear_masses.
        ops: Active OpenSees interface.
        mode: Current mode index.
        dof: Translational excitation DOF.
        gamma: Existing desired modal participation factor.
        Sa: Existing spectral acceleration (m/s2).

    Returns:
        Per-floor signed modal inertia forces (kN in the model unit system).

    References:
        [REF docs/source/components/response_spectrum/model_analysis.py.md]

    Limitations:
        Retain the original eigenvector queries, multiplication sequence
        and sequential additions. No response cache or solver changes.
    """
    force_by_level = []
    for members in prepared:
        f = 0.
        for n, m in members:
            f += m*ops.nodeEigenvector(n, mode, dof)*gamma*Sa
        force_by_level.append(f)
    return force_by_level


def _share_modal_files(out):
    """Keep axis-specific readers working with one live solve. [REF docs/source/components/response_spectrum/model_analysis.py.md]"""
    source, target = out / "Modal_X", out / "Modal_Y"
    target.mkdir(exist_ok=True)
    for name in ("Modal_Story_Mode_Shapes.csv", "NBC105_Modal_V111.csv", "NBC105_Modal_V111.txt"):
        (target / name).write_bytes((source / name).read_bytes())
    name = "NBC105_Modal_V111.json"
    report = json.loads((source / name).read_bytes())
    report.update(shared_modal_basis_from="X",
                  story_mode_shapes_csv=str((target / "Modal_Story_Mode_Shapes.csv").resolve()))
    (target / name).write_text(json.dumps(report, indent=2), encoding="utf8")


def _spectrum_tangent(ops, built, elements, supports, frames):
    """Save pre-RSA axial forces for the offset-free elastic frame family in assembly.py.

    The cached X/Y basis must also keep the original gravity axial forces.
    [REF docs/validation/NET20_TANGENT.md]
    """
    if built.get("geometric_transformation") != "PDelta":
        return None
    if (not built.get("preload_completed") or built.get("mode") != "elastic"
            or built.get("stiffness_basis", "").startswith("ETABS_")):
        raise ValueError("MRSM tangent recovery requires preloaded elastic frames without offsets")
    # Damper replacements deliberately omit the original elastic host. No other
    # missing frame is permitted. Preserve the complete frame_set for local reports.
    omitted = {str(obj) for obj in (built.get("damper_hosts") or {}).get("frames", ())}
    inactive = {m["solver_tag"] for m in frames if m["source_object"] in omitted}
    if inactive.intersection(elements) or omitted - {m["source_object"] for m in frames}:
        raise ValueError("MRSM host replacement conflicts with the assembled domain")
    tags = {m["solver_tag"] for m in frames} - inactive
    if tags.intersection(ops.getEleLoadTags()):
        raise ValueError("MRSM tangent recovery requires nodal frame loads")
    from components.model.portable_linear import _preload_frames
    return _preload_frames(ops, elements, supports, tags)


@timed_outputs('Model modal response spectrum analysis','output_dir')
def run_model_spectrum(folder,config,output_dir):
    """Execute the existing elastic modal response-spectrum cases and reports.

    Args:
        folder: Source-bound assembled model and export manifest directory.
        config: Declared limit state, spectrum, model and solver selections.
        output_dir: Derived per-run result directory.

    Returns:
        Direction/eccentricity case results with source and response provenance.

    References:
        [REF docs/source/components/response_spectrum/model_analysis.py.md]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
        [REF KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md]

    Limitations:
        Native ETABS equivalence, member-design combinations, generalized mass
        for changed mass operators, and unresolved missing-mass requirements
        need independent verification. Solver completion is not code acceptance.
    """
    structural_system_rows = _validate_structural_system_rows(config)
    folder=Path(folder).resolve();out=Path(output_dir)
    from components.inputs.project_workbooks import require_source_state
    require_source_state(folder,config['limit_state'])
    manifest=json.loads((folder/'OpenSees_Export_Manifest_V118.json').read_text(encoding='utf-8-sig'))
    if manifest.get('elastic_assembled') is False:
        raise ValueError('Complete export is blocked. See OpenSees_Complete_Export_Report_V118.json.')
    import openseespy.opensees as ops
    from OpenSees_Complete_Export_V118 import build_complete_model
    from components.model.support_case_contract import (normalize_support_case, require_runtime_support_case, solver_reaction_support_tags)
    from NBC105_Analysis_Settings_V109 import calculate_esm
    from OpenSees_Earthquake_Analysis_NBC105_V111 import read_story_csv
    from OpenSees_Modal_Analysis_NBC105_V111 import run_nbc105_modal_audit
    out.mkdir(parents=True,exist_ok=True)
    data=json.loads((folder/'OpenSees_Complete_Model_Data_V118.json').read_text(encoding='utf-8-sig'))
    stories=read_story_csv(folder/manifest['esm_story_weight_csv']);groups=sorted(data['diaphragms'],key=lambda g:g['master_xyz'][2]);state=config['limit_state']
    overrides=folder/'OpenSees_Element_Overrides_V125.json'
    if overrides.is_file() and json.loads(overrides.read_text(encoding='utf-8-sig')).get('active'):raise ValueError('MRSM requires the elastic baseline; nonlinear replacements are unsupported.')
    if not all(math.isfinite(float(config[k])) and float(config[k])>0 for k in ('Z','I','rmu','omegau','omegas','T1_X','T1_Y')):raise ValueError('Spectrum inputs and adopted periods must be positive.')
    if not 0<float(config.get('damping',.05))<=.05:raise ValueError('Damping must be positive and no greater than 5 percent.')
    from components.shared.eigen_solver import validated_mode_count
    requested_modes = validated_mode_count(config.get('nmodes',40), name='nmodes')
    from components.model.load_and_diaphragm_audit import (
        implementation_digest, modal_builder_digest, modal_numeric_digest)
    source_signature=implementation_digest();numeric_signature=modal_numeric_digest()
    builder_signature=modal_builder_digest(build_complete_model)
    model_signature=sha256_file(folder/'OpenSees_Complete_Model_Data_V118.json')
    model_config_path=folder/'OpenSees_Complete_Model_Config_V118.json'
    model_config=json.loads(model_config_path.read_text(encoding='utf-8-sig'))
    model_config_signature=sha256_file(model_config_path)
    from components.nbc105.linear_combination_schedule import build_schedule, write_schedule
    schedule=build_schedule(data,model_config,method="MRSM",state=state,zoning=config["Z"],
                            model_sha256=model_signature,model_config_sha256=model_config_signature)
    combination_path=write_schedule(out,schedule)
    from components.modal.analysis import modal_model_basis_report
    modal_basis=modal_model_basis_report(data,model_config,state)
    results={}
    shared = None
    for axis,dof in [('X',1),('Y',2)]:
        if axis not in config.get('axes',['X','Y']):continue
        from components.model.load_case_purpose import require_seismic_profile, require_seismic_build_report
        __import__('os').environ['OPENSEES_GRAVITY_PROFILE']=require_seismic_profile(config.get('gravity_profile'))
        import os
        selected_support=normalize_support_case(config.get('support_case','PHYSICAL_32'))
        os.environ['OPENSEES_SUPPORT_CASE']=selected_support
        selected_mass=str(config.get('seismic_mass_policy','SOURCE_DISTRIBUTED')).strip().upper()
        if selected_mass not in ('SOURCE_DISTRIBUTED','STORY_LUMPED_NBC'):
            raise ValueError('Unknown selected MRSM mass policy')
        os.environ['OPENSEES_SEISMIC_MASS_POLICY']=selected_mass
        print('[MRSM START]',state,axis,'support_case='+selected_support,'mass='+selected_mass,flush=True)
        if shared is None:
            with operation_timing(out, f"MRSM {axis} model assembly and gravity preload"):
                built=build_complete_model(folder,mode='elastic',preload=True,limit_state=state)
                require_seismic_build_report(built)
                support_evidence=require_runtime_support_case(selected_support,built)
            print('[MRSM SELECTED SUPPORT CASE VERIFIED]',support_evidence,flush=True)
            print('[MRSM STAGE]',state,axis,'gravity converged; solving eigenmodes, then CQC response and NBC force scaling. This is one state of the selected batch.',flush=True)
            from components.modal.analysis import modal_response_nodes
            modal=run_nbc105_modal_audit(
                ops, nmodes=requested_modes,
                output_dir=out/('Modal_'+axis),
                story_nodes=modal_response_nodes(data))
        else:
            if (sha256_file(model_config_path) != model_config_signature or
                    sha256_file(folder/'OpenSees_Complete_Model_Data_V118.json') != model_signature):
                raise ValueError("Model changed between spectrum directions")
            print('[MRSM SHARED BASIS]',state,axis,'same gravity state and live X eigenvectors',flush=True)
            _share_modal_files(out)
        modal.update(limit_state=state, model_sha256=model_signature,
                     model_config_sha256=model_config_signature,
                     implementation_sha256=source_signature, modal_numeric_sha256=numeric_signature,
                     modal_builder_sha256=builder_signature,
                     gravity_profile=os.environ['OPENSEES_GRAVITY_PROFILE'],
                     selected_support_case_verification=support_evidence,
                     seismic_mass_policy=selected_mass, modal_model_basis_audit=dict(
                         modal_basis, case_stiffness_basis=built.get(
                             'stiffness_basis', modal_basis['case_stiffness_basis'])))
        # This modal reference belongs to this MRSM model/gravity state.
        # Never populate legacy all-stage results with a hidden cache copy.
        # Keep it with the originating MRSM solver outputs and case provenance.
        from components.inputs.output_contract import safe_component
        gravity_label=safe_component(
            __import__('os').environ.get('OPENSEES_GRAVITY_PROFILE','AS_CONFIGURED'))
        cache=out/'Modal_Reference'/state/gravity_label
        cache.mkdir(parents=True,exist_ok=True)
        from OpenSees_Timing_V130 import StageTimer
        cache_timer=StageTimer(cache,'MRSM modal reference cache export')
        (cache/'NBC105_Modal_V111.json').write_text(json.dumps(modal,indent=2),encoding='utf-8')
        cache_timer.finish('completed')
        rows=modal['rows'];props=ops.modalProperties('-return')
        if float(modal['cumulative_U'+axis+'_percent'] or 0)<90:raise ValueError(axis+' modal mass is below 90 percent; increase modes.')
        # [REF NBC105-2025 §7.3, printed p. 41] production gate: modes at/above 33 Hz need the missing-mass correction (clause_07_missing_mass); its integration here (storey mode shapes + ZPA coefficient) is still open, so the gate stays closed with the exact missing inputs.
        from components.nbc105.clause_07_missing_mass import missing_mass_gate
        gate=missing_mass_gate([r['frequency_Hz'] for r in rows],[r['U'+axis+'_participation_percent'] for r in rows])
        if gate['status'].startswith('BLOCKED'):raise ValueError('Returned modes at/above 33 Hz require the NBC 7.3 missing-mass correction, whose model-data integration is not wired in this MRSM engine (missing inputs: '+', '.join(gate['missing'])+'). No design result exported.')
        # Actual assembled supports, never the unfiltered exported 76-point
        # source map, determine MRSM reaction recorder node identities.
        # 32 real foundations remain primary; 76/97 are diagnostic only.
        ns=sorted(map(int,data['nodes']));elements=sorted(ops.getEleTags());support_tags=solver_reaction_support_tags(built,selected_support)
        # Source geometry is unchanged across modes and eccentricity cases.
        floor_members = _floor_member_tags(data, groups, ns)
        # Prepare only if an eccentric case is actually requested.
        eccentricity_properties = None
        # Prepare edge geometry only at the first actual modal edge evaluation.
        floor_edge_properties = None
        # Convert fixed source masses only at the first floor-shear evaluation.
        floor_shear_masses = None
        display_nodes=dict(data['nodes'],**{str(g['master_tag']):g['master_xyz'] for g in groups});display_ns=sorted(map(int,display_nodes))
        display_index = {tag: i for i, tag in enumerate(display_ns)}
        # Frame axial, shear, torsion and moment per mode (SFD/BMD stations). [REF components/shared/member_actions.py]
        from components.shared import member_actions as member_actions_module
        frame_set=member_actions_module.frame_members(data);frame_lengths=[m['length_m'] for m in frame_set]
        from components.shared import shell_actions as shell_actions_module
        shell_set=shell_actions_module.shell_elements(ops)
        from components.shared import component_transfer as component_module
        eccentricity_signs=(0,1,-1) if config.get('accidental_torsion',True) else (0,)
        with operation_timing(out, f"MRSM {axis} modal response and force recovery"):
            # A modal response is proportional to its participation factor, so each mode is recovered once, at the largest
            # participation of the eccentricity cases, and scaled for every case.
            modes=[]
            from components.model.portable_linear import _recover_tangent
            if shared is None:
                tangent = _spectrum_tangent(ops, built, elements, support_tags, frame_set)
            ops.responseSpectrumAnalysis(1,'-Tn',0.,6.,'-Sa',0.,0.,'-mode',rows[0]['mode'])
            baseline=[np.asarray(ops.eleForce(e),float) for e in elements]
            zero_force = np.concatenate(baseline)
            sizes = [len(v) for v in baseline]
            baseline_local=member_actions_module.capture_local_end_forces(ops,frame_set)
            baseline_shell=shell_actions_module.capture_resultants(ops,shell_set)
            component_state=component_module.capture_state(ops)
            if shared is None:
                baseline_reactions=np.asarray([ops.nodeReaction(n) for n in support_tags])
                if axis == "X" and config.get("share_modal_basis") is True:
                    # nodeReaction holds the last recovered reactions until the next reactions() call.
                    shared = baseline_reactions.copy()
            else:
                baseline_reactions = shared
            component_nodes=component_state['node_tags'].tolist()
            component_mass=np.asarray([ops.nodeMass(n) for n in component_nodes])
            try:component_plan=component_module.build_plan(data,component_state,roles=model_config.get('display_member_roles'))
            except (KeyError,ValueError) as error:
                component_plan=None;print('[MRSM COMPONENT TRANSFER NOT WRITTEN]',repr(error),flush=True)
            for row in rows:
                T=row['period_s'];Sa=design_cd(T,config)*GRAVITY_M_S2
                gamma_x=float(props['partiFactorM'+axis][row['mode']-1])
                gm=sum(float(data['nodal_mass'].get(str(n),0.))*sum(float(ops.nodeEigenvector(n,row['mode'],j))**2 for j in (1,2,3)) for n in ns)
                torque_generalized=0.
                if any(eccentricity_signs):
                    if eccentricity_properties is None:
                        eccentricity_properties = _floor_eccentricity_properties(
                            data, groups, floor_members, axis)
                    for master_tag, breadth, mass in eccentricity_properties:
                        torque_generalized += .05*breadth*mass*ops.nodeEigenvector(master_tag,row['mode'],6)
                case_gamma={sign:gamma_x+(sign*torque_generalized/gm if gm else 0.) for sign in eccentricity_signs}
                gamma=max(case_gamma.values(),key=abs)
                # Native RSA can generate the same eigenvector displacement using any nonzero participation factor.
                factors=[float(props.get(key,[0.]*len(rows))[row['mode']-1]) for key in ('partiFactorMX','partiFactorMY','partiFactorMZ','partiFactorRMX','partiFactorRMY','partiFactorRMZ')]
                excitation=max(range(6),key=lambda j:abs(factors[j]));input_sa=Sa*gamma/factors[excitation] if abs(factors[excitation])>1e-20 else 0.
                # Exact ordinate at the mode period; the two equal values avoid interpolation error.
                response_sign=1. if input_sa>=0 else -1.
                ops.responseSpectrumAnalysis(excitation+1,'-Tn',0.,6.,'-Sa',abs(input_sa),abs(input_sa),'-mode',row['mode'])
                ops.reactions();reactions=(np.asarray([ops.nodeReaction(n) for n in support_tags])-baseline_reactions)*response_sign
                u=np.asarray([ops.nodeDisp(n) for n in display_ns]);forces=[np.asarray(ops.eleForce(e),float)-b for e,b in zip(elements,baseline)]
                element_force=np.concatenate(forces)*response_sign
                # Correct global end shears and the incident support translations together.
                # Material local section actions exclude transformation forces by definition.
                native_sum = float(reactions[:, dof-1].sum())
                _recover_tangent(ops, tangent, sizes, zero_force, element_force, reactions, response_sign)
                local=(member_actions_module.capture_local_end_forces(ops,frame_set)-baseline_local)*response_sign
                floor=np.asarray([ops.nodeDisp(g['master_tag'],dof) for g in groups]);h=np.diff([0.]+[g['master_xyz'][2]-data['base_z_m'] for g in groups])
                if floor_edge_properties is None:
                    floor_edge_properties = _prepare_floor_edges(data, groups, axis)
                if floor_shear_masses is None:
                    floor_shear_masses = _prepare_floor_shear_masses(data, floor_members)
                force_by_level = _modal_floor_shear_forces(
                    floor_shear_masses, ops, row['mode'], dof, gamma, Sa)
                component_u=np.asarray([ops.nodeDisp(n) for n in component_nodes])*response_sign
                modes.append(dict(
                    share={sign:value/gamma if gamma else 0. for sign,value in case_gamma.items()},
                    u=u*response_sign,f=element_force,reactions=reactions,native_sum=native_sum,
                    drift=np.diff(np.r_[0.,floor])/h*response_sign,
                    edge=np.asarray(_modal_floor_edge_drifts(floor_edge_properties, axis, ops, dof, response_sign)),
                    member=member_actions_module.section_actions(local,frame_lengths),
                    residual=member_actions_module.end_residuals(local,frame_lengths),
                    shell=(shell_actions_module.capture_resultants(ops,shell_set)-baseline_shell)*response_sign,
                    shear=np.cumsum(force_by_level[::-1])[::-1],base_shear=gm*gamma_x*gamma*Sa,
                    component=None if component_plan is None else component_module.evaluate(
                        component_plan,element_force,component_u,row['omega_rad_s']**2*component_mass*component_u)))
        for ecc_sign in eccentricity_signs:
            case_axis=axis+('_Eplus' if ecc_sign==1 else '_Eminus' if ecc_sign==-1 else '_E0')
            print('[MRSM CASE START]',state,axis+'_'+('E0' if ecc_sign==0 else 'Eplus' if ecc_sign==1 else 'Eminus'),flush=True)
            def signed(key):
                return [mode['share'][ecc_sign]*mode[key] for mode in modes]
            modal_u,modal_f,modal_d,modal_edge,modal_shear,modal_V,modal_reactions,modal_member,modal_shell=(
                signed(key) for key in ('u','f','drift','edge','shear','base_shear','reactions','member','shell'))
            member_residual=np.fmax.reduce([np.abs(value) for value in signed('residual')])
            force_checks=[]
            for row,expected,reactions,native in zip(rows,modal_V,modal_reactions,signed('native_sum'),strict=True):
                reaction=float(reactions[:,dof-1].sum())
                force_checks.append(dict(mode=row['mode'],modal_inertia_base_shear_kN=expected,modal_support_reaction_kN=reaction,native_support_kN=native,tangent_increment_kN=reaction-native,error_kN=reaction+expected,error_percent=100*abs(reaction+expected)/max(1.,abs(expected))))
            with operation_timing(out, f"MRSM {case_axis} CQC combination and case exports"):
                damping=float(config.get('damping',.05))
                rho=cqc_matrix([r['omega_rad_s'] for r in rows],damping)
                raw_V=float(combine(modal_V,rho));reference=calculate_esm(stories,period_s=float(config['T1_'+axis]),soil_type=config['soil'],zoning_factor_z=float(config['Z']),importance_factor_i=float(config['I']),limit_state=state,r_mu=float(config['rmu']),omega_u=float(config['omegau']),omega_s=float(config['omegas']),irregular=True,diagnostic_reference=True)
                from components.nbc105.clause_07_modal_response_spectrum import force_scale_factor
                scale=force_scale_factor(reference['base_shear_kN'],raw_V);u=combine(modal_u,rho);d=combine(modal_d,rho);shear=combine(modal_shear,rho)*scale;f=combine(modal_f,rho)*scale
                amp=float(config['rmu']) if state=='ULS' else 1.
                edge_d=combine(modal_edge,rho)*amp
                # NBC force scale is deliberately not applied to displacement/drift; ESM kd is not an MRSM factor.
                story_result=[dict(story_number=g['storey_number'],height_m=g['master_xyz'][2]-data['base_z_m'],elastic_displacement_m=float(u[display_ns.index(int(g['master_tag'])),dof-1]),design_displacement_m=float(u[display_ns.index(int(g['master_tag'])),dof-1]*amp),elastic_drift_ratio=float(d[i]),design_drift_ratio=float(max(edge_d[2*i:2*i+2])),master_design_drift_ratio=float(d[i]*amp),scaled_story_shear_kN=float(shear[i])) for i,g in enumerate(groups)]
                for group, story in zip(groups, story_result, strict=True):
                    master = display_index[int(group["master_tag"])]
                    story["diaphragm_Rz_envelope_rad"] = float(u[master, 5])
                write_csv(out/(state+'_'+case_axis+'_Drift_V132.csv'),drift_check(story_result,state,'ETABS_COMPARISON'))
                write_csv(out/(state+'_'+case_axis+'_Modal_Force_Equilibrium_V132.csv'),force_checks)
                support_envelope=combine(modal_reactions,rho)*scale
                write_csv(out/(state+'_'+case_axis+'_Support_Reactions_V132.csv'),[dict(node_tag=n,**{('F'+str(j+1)+'_kN' if j<3 else 'M'+str(j-2)+'_kNm'):float(v) for j,v in enumerate(support_envelope[i])}) for i,n in enumerate(support_tags)])
                sizes=[len(v) for v in forces];offset=0;force_rows=[]
                for tag,size in zip(elements,sizes):
                    for j,value in enumerate(f[offset:offset+size]):force_rows.append(dict(element_tag=tag,global_component_index=j+1,scaled_modal_force=float(value),unit='kN for translational components; kN m for rotational components',note='CQC seismic envelope only; combine gravity separately and preserve action correlations for member design.'))
                    offset+=size
                write_csv(out/(state+'_'+case_axis+'_Element_Force_Envelopes_V132.csv'),force_rows)
                member_envelope=member_actions_module.cqc_envelope(modal_member,rho)*scale
                member_paths=member_actions_module.write_member_actions(
                    out,state+'_'+case_axis,frame_set,member_envelope,case=case_axis,state=state,method='MRSM',
                    basis='CQC_ENVELOPE_SCALED_NBC_7_5',model_sha256=model_signature,residuals=member_residual,
                    missing=[m['solver_tag'] for m,row in zip(frame_set,member_envelope) if not np.isfinite(row).all()],
                    notes=['Each station and component is an independent positive CQC envelope; not a simultaneous state. '
                           'The NBC 7.5 force scale is applied. Combine with gravity separately for design.',
                           'end_equilibrium_residual is the largest modal residual of the member.'])
                shell_paths=shell_actions_module.write_shell_actions(
                    out,state+'_'+case_axis,shell_set,member_actions_module.cqc_envelope(modal_shell,rho)*scale,
                    case=case_axis,state=state,method='MRSM',basis='CQC_ENVELOPE_SCALED_NBC_7_5',model_sha256=model_signature,
                    notes=['Each resultant is an independent positive CQC envelope; not a simultaneous state. '
                           'The NBC 7.5 force scale is applied. Combine with gravity separately for design.'])
                component_paths=[] if component_plan is None else component_module.record_modal(
                    out,state+'_'+case_axis,component_plan,signed('component'),omega=[r['omega_rad_s'] for r in rows],rho=rho,
                    force_scale=scale,case=case_axis,state=state,method='MRSM',basis='CQC_ENVELOPE_SCALED_NBC_7_5',
                    model_sha256=model_signature,displacement_factor=amp,
                    notes=['Every value is an independent positive CQC envelope, so the rows of a joint or floor do not add to zero; '
                           'the closures are those of the signed modes.',
                           'Forces carry the NBC 7.5 scale; elongation, rotation and velocity do not. Design columns include R_mu (ULS).',
                           'Brace pseudo-velocity is the CQC of omega times modal elongation.',
                           'Modal forces are recovered from the modal displacement alone, so a modal storey cut differs from the modal '
                           'inertia by the P-Delta storey shear.'])
                profile_path=out/(state+'_'+case_axis+'_CQC_Story_Response_Profile.csv')
                write_csv(profile_path,[
                    dict(story_number=r["story_number"],height_m=r["height_m"],
                         elastic_displacement_m=r["elastic_displacement_m"],
                         design_displacement_m=r["design_displacement_m"],
                         elastic_drift_ratio=r["elastic_drift_ratio"],
                         design_drift_ratio=r["design_drift_ratio"],
                         scaled_story_shear_kN=r["scaled_story_shear_kN"],
                         diaphragm_Rz_envelope_rad=r["diaphragm_Rz_envelope_rad"])
                    for r in story_result
                ])
                deformation=dict(nodes=display_nodes,limit_state=state,response_case=case_axis,dof_names=['Ux','Uy','Uz','Rx','Ry','Rz'],dof_availability=[True]*6,eccentricity_sign=ecc_sign,elements=[e['nodes'] for e in data['frames']+data['shells']],displacements={str(n):(u[j]*amp).tolist() for j,n in enumerate(display_ns)},note=state+' '+axis+' MRSM component-wise positive CQC envelope; not a simultaneous physical shape. Force base-shear scale is not applied.')
                deformation['model_sha256']=model_signature
                deformation_path=out/('Deformation_MRSM_'+state+'_'+case_axis+'_V132.json')
                deformation_path.write_text(json.dumps(deformation),encoding='utf-8')
                deformation_digest=sha256_file(deformation_path)
                result=dict(model_sha256=model_signature,implementation_sha256=source_signature,modal_numeric_sha256=numeric_signature, support_case=selected_support, seismic_mass_policy=selected_mass, support_case_evidence=support_evidence, gravity_profile=__import__('os').environ.get('OPENSEES_GRAVITY_PROFILE','AS_CONFIGURED'),limit_state=state,axis=axis,accidental_eccentricity_sign=ecc_sign,unscaled_modal_base_shear_kN=raw_V,reference_ESM_base_shear_kN=reference['base_shear_kN'],force_scale=scale,scaled_modal_base_shear_kN=raw_V*scale,displacement_scale_from_7_5=1.,drift_amplification=amp,drift_basis='ETABS_COMPARISON',combination='CQC, equal modal damping',mass_participation_percent=modal['cumulative_U'+axis+'_percent'],stories=story_result,modal_base_shears_kN=modal_V,modal_rows=rows,units='kN m s; dimensionless Cd converted to m/s2 using 9.81',scope='Elastic model with inherent torsion plus signed 5 percent per-floor eccentric inertia torque; lumped floor influence vector on unchanged eigenmodes. Orthogonal member design combinations require review; member design not performed.',status='ANALYSIS COMPLETE / DESIGN COMBINATIONS REQUIRE REVIEW')
                # NBC §7.5 uses the ESM reference calculated within this MRSM run.
                # A separately saved ESM analysis may have different system factors.
                result['spectrum_basis']={
                    'source': 'NBC 105:2025 §§4.1–4.2 and 7.1–7.5, pp. 21–27 and 40–41',
                    'cqc_doi': '10.1002/eqe.4290090207', 'modal_damping_ratio': damping,
                    'soil': config['soil'], 'Z': float(config['Z']), 'I': float(config['I']),
                    'R_mu': float(config['rmu']), 'Omega_u': float(config['omegau']),
                    'Omega_s': float(config['omegas']),
                    'esm_reference_period_s': reference['period_s'],
                    'esm_reference_weight_kN': reference['total_seismic_weight_kN'],
                    'esm_reference_design_cd': reference['design_coefficient_Cd'],
                    'esm_reference_calculated_in_this_run': True,
                }
                result['deformation_sha256']=deformation_digest
                result["member_envelope_sha256"] = sha256_file(member_paths[0])
                result['nbc105_design_combination_schedule']=combination_path.name
                result['member_actions_index']=member_paths[2].name
                result['shell_actions_index']=shell_paths[1].name
                if component_paths: result['component_transfer_index']=component_paths[-1].name
                if structural_system_rows is not None:
                    result['structural_system_rows'] = structural_system_rows
                relevant=[r['error_percent'] for r in force_checks if abs(r['modal_inertia_base_shear_kN'])>max(1.,max(abs(v) for v in modal_V)*1e-4)]
                wall_basis=built.get('wall_flexural_stiffness_basis','GROSS')
                result['wall_flexural_stiffness_basis']=wall_basis;result['wall_stiffness_factor']=built.get('wall_stiffness_factor',1.)
                if built.get("elastic_wall_edges"):
                    result["elastic_wall_edges"] = built["elastic_wall_edges"]
                result['stiffness_review']=('Gross in-plane elastic wall stiffness: review NBC Table 3-1; no compliance certification.'
                    if wall_basis=='GROSS' else f"Walls {wall_basis} (E x {built.get('wall_stiffness_factor')}), NBC 105:2025 Table 3-1; no compliance certification.")
                result['modal_force_equilibrium_max_relevant_percent']=max(relevant or [0.])
                # Sum the signed support contributions in each mode before combining.
                support_V = float(combine([r["modal_support_reaction_kN"] for r in force_checks], rho))
                result["modal_support_recovery"] = "GRAVITY_TANGENT" if tangent is not None else "LINEAR"
                result["modal_tangent_frame_count"] = 0 if tangent is None else len(tangent[0])
                result["scaled_support_base_shear_kN"] = scale * support_V
                result["support_cqc_error_percent"] = 100 * abs(support_V - raw_V) / raw_V
                result['modal_force_equilibrium_note']='Signed pre-CQC modal equilibrium and independent CQC of signed support sums. Native forces retained in the CSV. Review thresholds are numerical, not NBC limits.'
                if (not np.isfinite(result["support_cqc_error_percent"]) or
                        result["support_cqc_error_percent"] > 0.01 or max(relevant or [0.]) > 1.):
                    result['status']='FORCE EQUILIBRIUM NEEDS REVIEW - do not use member force envelopes for design'
                from components.shared.response_recorders import write_recorder_index
                write_recorder_index(
                    out, "modal_response_spectrum",
                    [
                        (profile_path.name, [
                            "story displacement", "story drift", "scaled story shear"]),
                        (state+'_'+case_axis+'_Support_Reactions_V132.csv', [
                            "component-wise CQC support reaction envelope"]),
                        (state+'_'+case_axis+'_Element_Force_Envelopes_V132.csv', [
                            "component-wise CQC element force envelope"]),
                        (member_paths[0].name, [
                            "frame N, Vy, Vz, T, My, Mz CQC envelope at five stations (SFD/BMD)"]),
                        (member_paths[1].name, [
                            "per-member peak axial, shear, torsion and moment"]),
                        (member_paths[2].name, ["member action schema and sign convention"]),
                        (shell_paths[0].name, [
                            "wall and slab shell resultant CQC envelope (Nxx, Nyy, Nxy, Mxx, Myy, Mxy, Vxz, Vyz)"]),
                        (shell_paths[1].name, ["shell action schema and category peaks"]),
                        ('Deformation_MRSM_'+state+'_'+case_axis+'_V132.json', [
                            "component-wise CQC nodal displacement envelope"]),
                        ('Modal_'+axis+'/Modal_Story_Mode_Shapes.csv', [
                            "raw and normalized diaphragm/perimeter mode shapes"]),
                    ]+[(path.name, ["component demands and load transfer"]) for path in component_paths],
                    notes=[
                        "CQC displacement, drift, support-reaction and force envelopes are independently combined components; they are not one simultaneous physical response state and must not be interpreted as a hysteresis path.",
                        "Gravity effects and correlated member design combinations require separate review.",
                    ],
                    filename="Response_Recorder_Index_"+state+"_"+case_axis+".json",
                )
            results[case_axis]=result;print('[MRSM COMPLETE]',state,case_axis,'| '+('centered e=0' if ecc_sign==0 else ('signed eccentricity +5% breadth' if ecc_sign==1 else 'signed eccentricity -5% breadth')),'| Vraw=',raw_V,'| force S=',scale,flush=True)
    with operation_timing(out, "MRSM batch results and profile plots"):
        (out/'MRSM_Results_V132.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig,ax=plt.subplots(1,2,figsize=(11,6),layout='constrained')
        for axis,res in results.items():
            z=[r['height_m'] for r in res['stories']];ax[0].plot([r['scaled_story_shear_kN'] for r in res['stories']],z,label=axis);ax[1].plot([r['design_drift_ratio'] for r in res['stories']],z,label=axis)
        ax[0].set(xlabel='Force-scaled storey shear (kN)',ylabel='Height (m)');ax[1].set(xlabel='Unscaled design drift ratio');ax[1].axvline(drift_limit_ratio(state),color='r',ls='--')
        for a in ax:a.grid(alpha=.2);a.legend()
        fig.savefig(out/'MRSM_Profiles_V132.png',dpi=160);plt.close(fig)
    from OpenSees_MRSM_Reports_V134 import export_reports
    export_reports(out)
    return results


def validate_mrsm_case_output(output, *, state, expected_model_sha256=None,
                              expected_support_case=None, expected_mass_policy=None,
                              expected_structural_system_rows=None):
    """[REF docs/source/components/response_spectrum/model_analysis.py.md]
    Verify exact, independently saved six-case MRSM output before solver-only
    completion status. This verifies *file completeness*, not physical validity.
    """
    root=Path(output)
    file=root/"MRSM_Results_V132.json"
    if not file.is_file():
        raise ValueError("MRSM solver returned without MRSM_Results_V132.json")
    import re
    data=json.loads(file.read_text(encoding="utf-8-sig"))
    if not isinstance(data,dict):
        raise ValueError("MRSM saved result must be a case-keyed JSON object")
    expected={axis+suffix for axis in ("X","Y")
              for suffix in ("_E0","_Eplus","_Eminus")}
    if set(data)!=expected:
        raise ValueError("Incomplete or unexpected MRSM cases: "
                         +repr(sorted(expected-set(data)))+" missing, "
                         +repr(sorted(set(data)-expected))+" unexpected")
    hashes=set()
    for key in sorted(expected):
        result=data[key]
        if not isinstance(result,dict):
            raise ValueError("MRSM case result is not a JSON object: "+key)
        if result.get("limit_state")!=state:
            raise ValueError("MRSM state mismatch: "+key)
        if result.get("axis")!=key[0]:
            raise ValueError("MRSM response direction mismatch: "+key)
        if 'deformation_sha256' in result:
            from components.response_spectrum.reports import _case_deformation
            _case_deformation(file,key,result)
        if "member_envelope_sha256" in result:
            from components.inputs.export_mirror import require_unlinked_export_path
            name = (f"{state}_{key}_Member_Actions.csv" if "member_actions_index" in result
                    else f"Native_Member_Component_Envelopes_{state}_{key}.csv")
            member_table = require_unlinked_export_path(root / name)
            if not member_table.is_file() or sha256_file(member_table) != result["member_envelope_sha256"]:
                raise ValueError("MRSM member component envelope is missing or changed: " + key)
        # A serialized model SHA does not encode the runtime-selected
        # foundation constraints or mass operator. Require those identities
        # whenever this is a saved current-run numerical-completeness gate.
        if expected_support_case is not None:
            if result.get("support_case")!=expected_support_case:
                raise ValueError("MRSM executed support profile mismatch: "+key)
            evidence=result.get("support_case_evidence")
            if (not isinstance(evidence,dict)
                    or evidence.get("selected_profile")!=expected_support_case):
                raise ValueError("MRSM runtime support evidence mismatch: "+key)
        if (expected_mass_policy is not None
                and result.get("seismic_mass_policy")!=expected_mass_policy):
            raise ValueError("MRSM executed seismic mass operator mismatch: "+key)
        if expected_structural_system_rows is not None:
            saved_rows = result.get("structural_system_rows")
            if (not isinstance(saved_rows, dict)
                    or saved_rows != expected_structural_system_rows
                    or any(type(row) is not int for row in saved_rows.values())):
                raise ValueError("MRSM executed structural system rows mismatch: " + key)
        if not isinstance(result.get("stories"),list) or not result["stories"]:
            raise ValueError("MRSM case has no storey results: "+key)
        # A six-case JSON with only drift values is not a complete response.
        # Verify the scalar force/mass outputs before treating saved files as
        # solver-only complete. This is still NOT an ETABS/NBC acceptance gate.
        numeric_scalars = (
            "unscaled_modal_base_shear_kN",
            "reference_ESM_base_shear_kN",
            "force_scale",
            "scaled_modal_base_shear_kN",
            "mass_participation_percent",
        )
        values = {}
        for field in numeric_scalars:
            try:
                raw = result[field]
                if isinstance(raw, bool):
                    raise TypeError("Boolean is not a numeric result")
                values[field] = float(raw)
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"MRSM {key} missing/invalid required numeric {field}"
                ) from exc
            if not math.isfinite(values[field]):
                raise ValueError(f"MRSM {key} nonfinite {field}")
        if any(values[field] <= 0 for field in (
            "unscaled_modal_base_shear_kN",
            "reference_ESM_base_shear_kN",
            "scaled_modal_base_shear_kN",
        )):
            raise ValueError(f"MRSM {key} base shear must be positive")
        if values["force_scale"] < 1.0:
            raise ValueError(f"MRSM {key} force scale cannot be below one")
        if not 90.0 <= values["mass_participation_percent"] <= 100.0 + 1e-6:
            raise ValueError(f"MRSM {key} insufficient/invalid modal mass")
        # Reuse the same Clause 7 force scale as the production calculation.
        # Consistency of raw * scale alone cannot prove the stored scale is correct.
        from components.nbc105.clause_07_modal_response_spectrum import force_scale_factor
        required_scale = force_scale_factor(
            values["reference_ESM_base_shear_kN"], values["unscaled_modal_base_shear_kN"]
        )
        if not math.isclose(values["force_scale"], required_scale, rel_tol=1e-6, abs_tol=1e-9):
            raise ValueError(f"MRSM {key} inconsistent NBC force scale")
        expected_scaled = (
            values["unscaled_modal_base_shear_kN"] * values["force_scale"]
        )
        if not math.isclose(
            expected_scaled, values["scaled_modal_base_shear_kN"],
            rel_tol=1e-6, abs_tol=1e-5,
        ):
            raise ValueError(f"MRSM {key} inconsistent force-scaled base shear")
        response_status = result.get("status")
        if not isinstance(response_status, str) or not response_status.strip():
            raise ValueError(f"MRSM {key} missing response-status review flag")

        for position,row in enumerate(result["stories"],start=1):
            if not isinstance(row,dict):
                raise ValueError(f"MRSM {key} story {position} is not a response object")
            for required in ("story_number", "scaled_story_shear_kN",
                             "design_displacement_m", "design_drift_ratio"):
                if required not in row:
                    raise ValueError(
                        f"MRSM {key} story {position} missing {required}"
                    )
                if row[required] is None or isinstance(row[required], bool):
                    raise ValueError(f"MRSM {key} story {position} invalid {required}")
            try:
                drift=float(row["design_drift_ratio"])
            except (ValueError,TypeError,OverflowError) as exc:
                raise ValueError(f"MRSM {key} story {position} has invalid drift") from exc
            if not math.isfinite(drift) or drift<0:
                raise ValueError(f"MRSM {key} story {position} has nonfinite/negative drift")
            for numeric_key in ("height_m","scaled_story_shear_kN",
                                "elastic_displacement_m","design_displacement_m",
                                "elastic_drift_ratio"):
                if numeric_key in row and row[numeric_key] is not None:
                    try:
                        number=float(row[numeric_key])
                    except (ValueError,TypeError,OverflowError) as exc:
                        raise ValueError(f"MRSM {key} story {position} invalid {numeric_key}") from exc
                    if not math.isfinite(number):
                        raise ValueError(f"MRSM {key} story {position} nonfinite {numeric_key}")
        digest=result.get("model_sha256")
        if not isinstance(digest,str) or re.fullmatch("[a-fA-F0-9]{64}",digest) is None:
            raise ValueError("MRSM model fingerprint missing/invalid: "+key)
        hashes.add(digest)
    if len(hashes)!=1:
        raise ValueError("MRSM response cases refer to different assembled models")
    if expected_model_sha256 is not None and next(iter(hashes))!=expected_model_sha256:
        raise ValueError("Saved MRSM response is not the requested model SHA")
    return {"status":"COMPLETE_SAVED_CASES_ONLY",
            "case_count":6,"limit_state":state,
            "model_sha256":next(iter(hashes)),
            "file":str(file)}



def mrsm_period_defaults(folder, values, state='ULS'):
    """Return NBC §5.1.3 adopted periods only with current-model Rayleigh+Aw.

    The legacy workbook C14/C15 references are NOT the sole proof of a
    calculated Rayleigh period or the adopted T=min(Tr,1.25*T_emp).
    This is for the thesis concrete shear-wall structural system. The
    associated source/period audit must still be independently reviewed.

    [REF NBC105-2025 §5.1.3, printed p. 30]
    """
    from components.modal.analysis import nbc105_period_estimate
    folder=Path(folder)
    values=dict(values)
    aw_note=''
    if values.get("awx") in (None,"") or values.get("awy") in (None,""):
        # [REF NBC105-2025 §5.1.2, printed pp. 28–30; components/inputs/aw_sources.py] same-EDB
        # ETABS-linked Excel method first, then the OpenSees geometry
        # diagnostic; the label is shown with the adopted periods.
        try:
            from components.inputs.aw_sources import resolve_aw
            res=resolve_aw(folder,state)
            for axis in ("X","Y"):
                if values.get("aw"+axis.lower()) in (None,"") and res.get(axis) is not None:
                    values["aw"+axis.lower()]=res[axis]
            aw_note=" Aw source: "+"; ".join(f"{a}={res['labels'].get(a,'n/a')}" for a in ("X","Y"))+"."
        except Exception as exc:
            aw_note=" Aw source lookup failed: "+str(exc)+"."
    required=("awx","awy","rayleigh_tx","rayleigh_ty")
    missing=[key for key in required if values.get(key) in (None,"")]
    if missing:
        # The user's original ETABS-linked calculator already contains
        # attributed adopted design periods; never substitute them as modal
        # or Rayleigh results. Reuse only a source/state-matched audit.
        if (folder/'OpenSees_Complete_Model_Data_V118.json').is_file():
            from components.inputs.aw_sources import latest_linked_reference
            reference,_=latest_linked_reference(folder,state)
            if reference:
                adopted=reference['values']
                return {'T1_X':adopted['workbook_adopted_tx'],
                        'T1_Y':adopted['workbook_adopted_ty']}, (
                    'Original ETABS-linked workbook adopted design-period references; '
                    'fresh Rayleigh evidence unavailable. Research comparison only. '
                    'Source: '+reference['source_workbook'])
        return {"T1_X":"","T1_Y":""}, ("Validated period defaults unavailable; "
                "missing source-model fields: "+", ".join(missing)+
                ". Run the preliminary Rayleigh analysis (ESM window) for this state, "
                "or type reviewed T1_X / T1_Y."+aw_note)
    model=folder/"OpenSees_Complete_Model_Data_V118.json"
    if not model.is_file():
        return {"T1_X":"","T1_Y":""},"Missing assembled current-model geometry for H."
    data=json.loads(model.read_text(encoding="utf-8-sig"))
    groups=data.get("diaphragms",[])
    if not groups:
        return {"T1_X":"","T1_Y":""},"No mapped floor elevations for seismic height."
    height=max(float(g["master_xyz"][2]) for g in groups)-float(data["base_z_m"])
    periods=nbc105_period_estimate(
        height_m=height,system_type="concrete shear-wall building",
        wall_aw_x_m2=values["awx"],wall_aw_y_m2=values["awy"],
        rayleigh_x_s=values["rayleigh_tx"],rayleigh_y_s=values["rayleigh_ty"])
    return {"T1_X":periods["adopted_design_period_X_s"],
            "T1_Y":periods["adopted_design_period_Y_s"]}, (
            "NBC §5.1.3 adopted period=min(reviewed current-state Rayleigh, "
            "1.25×directional empirical wall period). Verify Aw and model hash."+aw_note)



_MRSM_INPUT_FIELDS = (
    "limit_state", "soil", "Z", "I", "rmu", "omegau", "omegas",
    "T1_X", "T1_Y", "nmodes", "damping", "support_case",
    "seismic_mass_policy", "gravity_profile",
)


def mrsm_input_signature(fields):
    """[REF docs/source/components/response_spectrum/model_analysis.py.md]
    Stable fingerprint of the selected MRSM GUI analysis inputs.

    Model JSON, EDB and source workbook keep separate source fingerprints.
    String-preserving comparison is intentionally conservative; changing
    an input's representation triggers a saved-case review, never silent reuse.
    """
    import hashlib
    if not isinstance(fields, dict):
        raise ValueError("MRSM selected inputs must be a mapping")
    structural_system_rows = _validate_structural_system_rows(fields)
    values = {}
    for key in _MRSM_INPUT_FIELDS:
        item = fields.get(key)
        if item is None or isinstance(item, bool) or not str(item).strip():
            raise ValueError("Missing selected MRSM input: " + key)
        values[key] = str(item).strip()
    if structural_system_rows is not None:
        values["structural_system_rows"] = structural_system_rows
    encoded = json.dumps(values, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def review_saved_mrsm_batch(output_root, source_folder, selected_fields):
    """[REF docs/source/components/response_spectrum/model_analysis.py.md]
    Read-only saved MRSM GUI status, never a physics or NBC approval.

    A legacy/stale case-status ledger alone cannot prove that the current
    source model, selected ULS/SLS inputs and six numeric results agree.
    Re-open only the exact recorded canonical run; never discover a nearby
    result through a latest-file scan or historic snapshot.
    """
    from components.inputs.output_contract import inspect_case_manifest
    stage = Path(output_root).expanduser()
    ledger_file = stage / "MRSM_Batch_Status_V151.json"
    base = {"reported_completed": 0, "numerical_cases_verified": 0,
            "engineering_acceptance": "NOT_VERIFIED"}
    def reviewed(status, reason, **values):
        return dict(base, status=status, reason=reason, **values)

    if ledger_file.is_symlink():
        return reviewed("NUMERIC_EVIDENCE_INCOMPLETE", "Linked batch ledger is not trusted")
    if not ledger_file.is_file():
        return reviewed("NOT_RUN", "No MRSM batch ledger recorded")
    try:
        payload = json.loads(ledger_file.read_text(encoding="utf-8-sig"))
        rows = payload.get("cases") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or any(
                not isinstance(row, dict) for row in rows):
            raise ValueError("Invalid MRSM case rows")
        completed = sum(row.get("status") == "COMPLETED" for row in rows)
    except (OSError, ValueError, TypeError) as exc:
        return reviewed("INVALID_LEDGER", str(exc))
    base["reported_completed"] = completed
    provenance = payload.get("provenance")
    if not isinstance(provenance, dict) or not provenance:
        return reviewed("LEGACY_UNVERIFIED",
                        "Saved process rows lack a model and input fingerprint")
    try:
        state = str(selected_fields["limit_state"]).strip().upper()
        # Source-state/config mismatches take precedence over a case-name
        # count: a saved ULS row viewed in SLS is stale, not an incomplete
        # current-state batch.
        if (provenance.get("state") != state
                or provenance.get("input_sha256") !=
                    mrsm_input_signature(selected_fields)):
            return reviewed("SOURCE_OR_INPUT_MISMATCH",
                            "Saved MRSM ledger belongs to another selected state or input configuration")
        required = {state + " " + axis + "_" + ecc
                    for axis in ("X", "Y")
                    for ecc in ("E0", "Eplus", "Eminus")}
        actual = [row.get("case") for row in rows]
        if (len(actual) != len(required) or len(set(actual)) != len(actual)
                or set(actual) != required or completed != len(required)):
            return reviewed("SAVED_PROCESS_INCOMPLETE",
                            "Six distinct X/Y eccentricity process completions required")
        source = Path(source_folder).expanduser()
        model_file = source / "OpenSees_Complete_Model_Data_V118.json"
        if model_file.is_symlink() or not model_file.is_file():
            return reviewed("SOURCE_UNAVAILABLE",
                            "Current serialized model JSON is missing or linked")
        model_sha = sha256_file(model_file)
        selected_input_sha = mrsm_input_signature(selected_fields)
        if (provenance.get("model_sha256") != model_sha
                or provenance.get("state") != state
                or provenance.get("input_sha256") != selected_input_sha):
            return reviewed("SOURCE_OR_INPUT_MISMATCH",
                            "Saved MRSM ledger belongs to another source, state or input selection")
        location = provenance.get("run_dir")
        if not isinstance(location, str) or not location.strip():
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Saved ledger has no exact created MRSM run directory")
        run_raw = Path(location).expanduser()
        if any(piece.is_symlink() for piece in (run_raw, *run_raw.parents)):
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Linked MRSM saved run is not accepted")
        run = run_raw.resolve()
        state_root = stage.resolve() / "RUNS" / state
        if state_root not in (run.parent, run.parent.parent):
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Saved MRSM run is outside the selected stage/state")
        checked = inspect_case_manifest(run, expected_stage="MRSM")
        if (not checked["valid"]
                or checked["solver_status"] != "COMPLETED_SOLVER_ONLY"):
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Canonical saved MRSM case manifest is missing, incomplete or inconsistent")
        case_manifest = json.loads(
            (run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").read_text(encoding="utf-8-sig"))
        if case_manifest.get("model_sha256") != model_sha:
            return reviewed("SOURCE_OR_INPUT_MISMATCH",
                            "Saved numerical run model SHA differs from selected model")
        gate_file = run / "06_REVIEW" / "SAVED_CASE_COMPLETENESS.json"
        if not gate_file.is_file() or gate_file.is_symlink():
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Saved-case numeric completeness checkpoint missing")
        gate = json.loads(gate_file.read_text(encoding="utf-8-sig"))
        if (not isinstance(gate, dict)
                or gate.get("status") != "COMPLETE_SAVED_CASES_ONLY"
                or gate.get("model_sha256") != model_sha
                or gate.get("case_count") != len(required)):
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Saved-case completeness checkpoint inconsistent")
        # Revalidate the six actual numeric responses, not only their log
        # statuses or a copied review ZIP.
        inspected = validate_mrsm_case_output(
            run / "02_RESULTS", state=state,
            expected_model_sha256=model_sha,
            expected_support_case=selected_fields["support_case"],
            expected_mass_policy=selected_fields["seismic_mass_policy"],
            expected_structural_system_rows=selected_fields.get("structural_system_rows"))
        if inspected.get("case_count") != len(required):
            return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                            "Saved numeric case count differs from configured six cases")
        return reviewed("SAVED_NUMERICALLY_COMPLETE_SOURCE_MATCHED",
                        "Six exact-source saved cases passed numeric completeness screening; ETABS parity/code approval unverified",
                        numerical_cases_verified=len(required), run_dir=str(run))
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        return reviewed("NUMERIC_EVIDENCE_INCOMPLETE",
                        "Saved MRSM evidence could not be revalidated: " + str(exc))


def launch(parent,folder):
    """Open the Model MRSM window with project defaults and run controls. [REF docs/source/components/response_spectrum/model_analysis.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,messagebox
    import threading,subprocess,sys
    from OpenSees_Project_Inputs_V123 import import_project_inputs
    from OpenSees_Research_UI_V123 import scrollable_form
    from components.nbc105.clause_05_dynamic_characteristics import (
        RC_DUAL_SHEAR_WALL_ROW, RC_DUAL_SHEAR_WALL_SOURCE)
    win=tk.Toplevel(parent);win.title('Model MRSM — SLS / ULS, reports and deformation');win.geometry('1100x820');form=scrollable_form(win)
    from components.inputs.project_workbooks import source_limit_state,require_source_state,analysis_output_folder
    model_state,model_state_evidence=source_limit_state(folder)
    initial_state=model_state or 'ULS'
    root=_runtime_repo_root()
    values=import_project_inputs(root,folder,initial_state,
                                 structural_system_row=RC_DUAL_SHEAR_WALL_ROW)['values'];fields={}
    period_defaults,period_note=mrsm_period_defaults(folder,values,initial_state)
    defaults=dict(limit_state=initial_state,soil=values.get('soil',''),Z=values.get('Z',''),I=values.get('I',''),rmu=values.get('rmu',''),omegau=values.get('omegau',''),omegas=values.get('omegas',''),T1_X=period_defaults['T1_X'],T1_Y=period_defaults['T1_Y'],nmodes=40,damping=.05,support_case='PHYSICAL_32',seismic_mass_policy='SOURCE_DISTRIBUTED')
    ttk.Label(form,text='Model response spectrum: mode shapes + site spectrum → CQC actions, force scaling, drift and nodal envelopes',wraplength=1000,font=('Segoe UI',12,'bold')).pack(anchor='w')
    grid=ttk.Frame(form);grid.pack(fill='x')
    for i,(name,value) in enumerate(defaults.items()):
        fields[name]=tk.StringVar(value=str(value));r=i//2;c=(i%2)*2;ttk.Label(grid,text=name,width=20).grid(row=r,column=c,sticky='w',pady=4)
        options=['ULS','SLS'] if name=='limit_state' else ['A','B','C','D'] if name=='soil' else ['PHYSICAL_32','SOURCE_76','WALL_BASE_97'] if name=='support_case' else ['SOURCE_DISTRIBUTED','STORY_LUMPED_NBC'] if name=='seismic_mass_policy' else None
        fixed=name in ('rmu','omegau','omegas')
        widget=ttk.Combobox(grid,textvariable=fields[name],values=options,state='readonly',width=25) if options else ttk.Entry(grid,textvariable=fields[name],width=25,state='readonly' if fixed else 'normal');widget.grid(row=r,column=c+1,sticky='ew',padx=6)
    grid.columnconfigure(1,weight=1);grid.columnconfigure(3,weight=1)
    period_status=tk.StringVar(value=period_note)
    def refresh(*unused, periods_only=False):
        state=fields['limit_state'].get()
        try:
            require_source_state(folder,state)
        except ValueError as exc:
            for axis in ('X','Y'):
                fields['T1_'+axis].set('')
            period_status.set('Period source blocked: '+str(exc))
            if state!=initial_state:
                fields['limit_state'].set(initial_state)
            messagebox.showwarning('Source state mismatch',str(exc),parent=win)
            return
        try:
            v=import_project_inputs(root,folder,state,
                structural_system_row=RC_DUAL_SHEAR_WALL_ROW)['values']
            period_values,note=mrsm_period_defaults(folder,v,state)
            if not periods_only:
                for name,key in [('soil','soil'),('Z','Z'),('I','I'),('rmu','rmu'),('omegau','omegau'),('omegas','omegas')]:
                    if key in v:fields[name].set(str(v[key]))
            for axis in ('X','Y'):
                fields['T1_'+axis].set(str(period_values['T1_'+axis]) if period_values['T1_'+axis] else '')
            period_status.set(note)
        except Exception as exc:
            for axis in ('X','Y'):
                fields['T1_'+axis].set('')
            period_status.set('Period source blocked: '+str(exc))
            messagebox.showerror('MRSM period source',str(exc),parent=win)
    fields['limit_state'].trace_add('write',refresh)
    ttk.Label(form,text='Last adopted-period source lookup (manual edits remain user inputs):').pack(anchor='w')
    ttk.Label(form,textvariable=period_status,wraplength=1000).pack(anchor='w',pady=3)
    ttk.Label(form,text=RC_DUAL_SHEAR_WALL_SOURCE+' · RC shear-wall dual system, X and Y').pack(anchor='w')
    period_actions = ttk.Frame(form)
    period_actions.pack(fill='x', pady=3)
    ttk.Button(period_actions, text='Refresh verified T1 X/Y',
               command=lambda: refresh(periods_only=True)).pack(side='left')
    from components.ui import nbc105_section7
    ttk.Button(period_actions, text='Open §7 calculation review',
               command=lambda: nbc105_section7.launch(win)).pack(side='left', padx=(8, 0))
    ttk.Label(form,text='32 physical foundations primary; 76/97 diagnostic restraints only. Optional floor-master mass changes eigenmodes and needs native ETABS verification.',wraplength=1000).pack(anchor='w',pady=3)
    ttk.Label(form,text='Each state runs X and Y, with E0 / Eplus / Eminus cases (6 cases/state). E0 is centered; Eplus/Eminus are signed 5% perpendicular-breadth eccentric inertia cases. Soil selection requires site evidence. Acceleration conversion is internal for the kN-m-s model. Workbook / PNG / PDF are exported automatically.',wraplength=1000).pack(anchor='w',pady=6)
    from components.inputs.output_layout import export_root_for
    from components.inputs.output_contract import create_case_run,record_case_status,atomic_json
    actions=ttk.Frame(form);actions.pack(fill='x')
    output=export_root_for(folder)/"05_MRSM"
    output.mkdir(parents=True,exist_ok=True)
    latest_result={"folder":None,"run":None}
    operation_status=tk.StringVar(value="READY | No MRSM batch running")
    operation_label=ttk.Label(form,textvariable=operation_status,wraplength=1030,
                              foreground='#165879')
    operation_label.pack(fill='x',pady=3)
    operation_bar=ttk.Progressbar(form,mode='indeterminate')
    operation_bar.pack(fill='x',pady=2)
    def operation(stage,detail):
        # All state and widget updates are applied on Tk's UI thread.
        def render():
            operation_status.set(stage+' | '+detail)
            if stage in ('RUNNING','EXPORTING'):
                operation_bar.start(12)
            else:operation_bar.stop()
        win.after(0,render)
    # Reading a large saved MRSM result must not block Tk startup.
    # Only a same-source, same-state, same-input current numeric run may
    # display as verified; fields changed while checking invalidate it.
    import os
    def current_inputs():
        return dict({key:value.get() for key,value in fields.items()},
                    gravity_profile='SEISMIC_SOURCE',
                    structural_system_rows={axis:RC_DUAL_SHEAR_WALL_ROW for axis in ('X','Y')})

    selected_gui_fields=current_inputs()
    previous_status=output/'MRSM_Batch_Status_V151.json'
    check_label='CHECKING SAVED RUN | validating selected source and six numeric cases'
    def invalidate_saved_review(*unused):
        text=operation_status.get()
        if text.startswith(('CHECKING SAVED RUN','SAVED NUMERIC REVIEW')):
            latest_result.update(folder=None,run=None)
            operation_status.set(
                'REVIEW | MRSM inputs changed; reopen or rerun for current selection')
    for selected in fields.values():
        selected.trace_add('write',invalidate_saved_review)
    if previous_status.is_file() or previous_status.is_symlink():
        operation_status.set(check_label)
        def inspect_previous_saved():
            prior=review_saved_mrsm_batch(output,folder,selected_gui_fields)
            def render_prior():
                if operation_status.get()!=check_label:
                    # The user may have edited inputs or started a new run.
                    return
                current=current_inputs()
                if current!=selected_gui_fields:
                    operation_status.set(
                        'REVIEW | MRSM source inputs changed during saved check')
                elif prior['status']=='SAVED_NUMERICALLY_COMPLETE_SOURCE_MATCHED':
                    latest_result['run']=Path(prior['run_dir'])
                    latest_result['folder']=latest_result['run']/'02_RESULTS'
                    latest_result['input_sha256']=mrsm_input_signature(current)
                    operation_status.set(
                        'SAVED NUMERIC REVIEW | '+
                        str(prior['numerical_cases_verified'])+
                        '/6 cases source-rechecked; ETABS parity still open')
                else:
                    operation_status.set(
                        'REVIEW | '+prior['status']+
                        ' | previously reported '+str(prior['reported_completed'])+
                        ' process completions; current numeric acceptance pending')
            try:
                win.after(0,render_prior)
            except (tk.TclError,RuntimeError):
                pass
        threading.Thread(target=inspect_previous_saved,daemon=True).start()
    log_value=tk.StringVar()
    from OpenSees_Research_UI_V123 import copyable_log
    from components.shared.case_status import panel,CaseLedger
    board=panel(form)
    log=copyable_log(form,log_value,height=12)
    def append(line):
        try:win.after(0,lambda:(log.insert('end',line),log.see('end')))
        except (tk.TclError,RuntimeError):pass
    def run():
        try:
            cfg=current_inputs()
            selected_gui_fields=dict(cfg)
            selected_input_sha=mrsm_input_signature(selected_gui_fields)
            data_file=Path(folder)/'OpenSees_Complete_Model_Data_V118.json'
            if data_file.is_symlink() or not data_file.is_file():
                raise FileNotFoundError('MRSM selected source model JSON missing or linked')
            selected_model_sha=sha256_file(data_file)
            require_source_state(folder,cfg['limit_state'])
            # [REF NBC105-2025 §5.1.3, §7.5, printed pp. 30, 41] name blank inputs instead of
            # failing with "could not convert string to float: ''".
            blank=[k for k in ('Z','I','rmu','omegau','omegas','T1_X','T1_Y','damping','nmodes')
                   if not str(cfg.get(k,'')).strip()]
            if blank:
                raise ValueError('Fill these inputs first: '+', '.join(blank)+
                    '. T1_X/T1_Y are the NBC §5.1.3 adopted periods = min(Rayleigh, 1.25×empirical); '
                    'run the preliminary Rayleigh analysis in the ESM window or enter reviewed values.')
            cfg['nmodes']=int(cfg['nmodes'])
            for k in ['Z','I','rmu','omegau','omegas','T1_X','T1_Y','damping']:cfg[k]=float(cfg[k])
            states=[cfg['limit_state']];button.configure(state='disabled')
            operation('RUNNING','Gravity → eigenmodes → CQC responses for '+', '.join(states))
            ledger=CaseLedger(
                output/"MRSM_Batch_Status_V151.json",
                [state+" "+axis+"_"+ecc for state in states for axis in ("X","Y")
                 for ecc in ("E0","Eplus","Eminus")],
                provenance=dict(model_sha256=selected_model_sha,
                                state=cfg['limit_state'],
                                input_sha256=selected_input_sha))
            board["ledger"]=ledger;board["cancelled"]=False
            def worker():
                current_run=None
                try:
                    append('[BATCH PLAN] '+', '.join(states)+'; each state runs X and Y, centered and +/-5% eccentricity.\n')
                    from components.inputs.project_workbooks import analysis_output_folder
                    for state in states:
                        if board.get("cancelled"):break
                        append('[STATE START] '+state+' | gravity/preload, eigenanalysis, modal RSA, CQC, force scaling, drift and export.\n')
                        operation('RUNNING',state+' | gravity and modal CQC stages underway')
                        current=dict(cfg,limit_state=state,
                                     gravity_profile=cfg['gravity_profile'])
                        data_file=Path(folder)/'OpenSees_Complete_Model_Data_V118.json'
                        if not data_file.is_file() or data_file.is_symlink():
                            raise FileNotFoundError('MRSM source model data missing or linked: '+str(data_file))
                        model_hash=sha256_file(data_file)
                        if model_hash!=selected_model_sha:
                            raise ValueError('MRSM source model changed after batch selection; select current source again')
                        run_root=create_case_run(folder,'MRSM','MRSM_'+current['gravity_profile'],
                                                 state=state,model_sha256=model_hash,
                                                 run_layout="STATE_RUN")
                        current_run=run_root
                        ledger.set_provenance(run_dir=str(run_root))
                        latest_result['run']=run_root
                        out=run_root/'02_RESULTS'
                        latest_result['folder']=out
                        latest_result['input_sha256']=selected_input_sha
                        record_case_status(run_root,'RUNNING')
                        path=run_root/'00_INPUT_SOURCE'/'MRSM_Config_V132.json'
                        atomic_json(path,current)
                        script="import sys,json;sys.path.insert(0,"+repr(str(root))+");from OpenSees_Model_Response_Spectrum_V132 import run_model_spectrum;run_model_spectrum("+repr(str(Path(folder).resolve()))+",json.load(open("+repr(str(path.resolve()))+",encoding='utf-8')),"+repr(str(out.resolve()))+")"
                        log_path=run_root/'01_LOGS'/'MRSM_Run_V132.log'
                        with log_path.open('w',encoding='utf-8') as stream:
                            proc=subprocess.Popen([sys.executable,'-u','-c',script],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**dict(__import__('os').environ),'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
                            board["process"]=proc
                            for line in proc.stdout:
                                stream.write(line);stream.flush();append(line)
                                if '[MRSM START]' in line:
                                    axis=line.split('[MRSM START]',1)[1].split()[1]
                                    for ecc in ('E0','Eplus','Eminus'):ledger.set(state+' '+axis+'_'+ecc,'PREPARING','Shared model/gravity/eigenanalysis; case RSA queued')
                                if '[MRSM STAGE]' in line:
                                    axis=line.split('[MRSM STAGE]',1)[1].split()[1]
                                    for ecc in ('E0','Eplus','Eminus'):ledger.set(state+' '+axis+'_'+ecc,'PREPARING','Shared sparse eigenanalysis; individual RSA queued')
                                if '[MRSM CASE START]' in line:
                                    parts=line.split('[MRSM CASE START]',1)[1].split();ledger.set(parts[0]+' '+parts[1],'RUNNING','Modal RSA / CQC and response export')
                                if '[MRSM COMPLETE]' in line:
                                    parts=line.split('[MRSM COMPLETE]',1)[1].split();key=parts[0]+' '+parts[1]
                                    if key in ledger.rows:ledger.set(key,'COMPLETED',line.strip())
                            rc=proc.wait();append(state+' EXIT '+str(rc)+'\n')
                            if rc:
                                record_case_status(run_root,'FAILED',
                                    message='MRSM child process exit '+str(rc)+'; inspect '+str(log_path))
                                for key,row in ledger.rows.items():
                                    if key.startswith(state+' ') and row['status']!='COMPLETED':ledger.set(key,'FAILED','State child exit '+str(rc)+'; inspect log. Next state will run independently.')
                            else:
                                try:
                                    if sha256_file(data_file)!=model_hash:
                                        raise ValueError('MRSM source model changed during solver execution; native output source invalid')
                                    gate=validate_mrsm_case_output(
                                        out,state=state,
                                        expected_model_sha256=model_hash,
                                        expected_support_case=current["support_case"],
                                        expected_mass_policy=current["seismic_mass_policy"],
                                        expected_structural_system_rows=current.get("structural_system_rows"))
                                    atomic_json(run_root/'06_REVIEW'/'SAVED_CASE_COMPLETENESS.json',gate)
                                    record_case_status(run_root,'COMPLETED_SOLVER_ONLY',
                                        message='Six saved MRSM cases found; physical equivalence unverified')
                                    # Only copy small derived display exports; numerical
                                    # native solver files stay exactly where they were written.
                                    import shutil
                                    for suffix,section in (('.xlsx','03_EXCEL'),('.png','04_FIGURES'),
                                                           ('.pdf','04_FIGURES')):
                                        for artifact in out.glob('*'+suffix):
                                            if artifact.stat().st_size<=25*1024*1024:
                                                shutil.copy2(artifact,run_root/section/artifact.name)
                                except (OSError,ValueError,KeyError) as exc:
                                    record_case_status(run_root,'INCOMPLETE',message=str(exc))
                                    append('[MRSM_SAVED_CASE_GATE_FAILED] '+str(exc)+'\n')
                                    for key,row in ledger.rows.items():
                                        if key.startswith(state+' '):
                                            ledger.set(key,'FAILED',
                                                'Saved case validation failed after child exit: '+str(exc))
                except Exception as e:
                    if current_run is not None:
                        try:record_case_status(current_run,'FAILED',message=str(e))
                        except (OSError,ValueError):pass
                    append('[FAILED] '+str(e)+'\n')
                finally:
                    ledger.finish_pending("Batch interrupted or case completion was not reported; inspect state log")
                    # Keep the exact process ledger with its immutable run
                    # alongside the stage-level latest-run pointer.
                    if current_run is not None:
                        try:
                            import shutil
                            shutil.copy2(ledger.path,
                                current_run/'06_REVIEW'/'MRSM_Batch_Status_V151.json')
                        except (OSError,ValueError) as snapshot_error:
                            append('[MRSM_LEDGER_SNAPSHOT_FAILED] '+str(snapshot_error)+'\n')
                    # Automatically consolidate real MRSM output in a single
                    # upload folder/ZIP, clearly separated from ETABS native
                    # responses. No missing native case is inferred.
                    operation('EXPORTING','Case execution ended; collecting auditable MRSM evidence ZIP')
                    try:
                        from components.validation.seismic_review_bundle import bundle_seismic_review
                        if current_run is None:
                            raise ValueError('No MRSM output created')
                        with operation_timing(current_run, "MRSM review ZIP"):
                            package=bundle_seismic_review(folder,current_run/'02_RESULTS',method="MRSM")
                        append("[MRSM_AUTO_REVIEW_ZIP] "+package["zip"]+"\n")
                    except Exception as pack_exc:
                        append("[MRSM_REVIEW_PACKAGING_FAILED] "+str(pack_exc)+"\\n")
                    reopened=review_saved_mrsm_batch(
                        output,folder,selected_gui_fields)
                    stage=('COMPLETED' if
                        reopened['status']=='SAVED_NUMERICALLY_COMPLETE_SOURCE_MATCHED'
                        else 'REVIEW REQUIRED')
                    operation(stage,str(reopened['numerical_cases_verified'])+
                        '/6 saved numeric cases source-rechecked; '+
                        reopened['status']+'; ETABS equivalence unverified')
                    try:win.after(0,lambda:button.configure(state='normal'))
                    except (tk.TclError,RuntimeError):pass
            threading.Thread(target=worker,daemon=True).start()
        except Exception as e:messagebox.showerror('MRSM inputs',str(e),parent=win)
    button=ttk.Button(actions,text='Run selected state(s)',command=run);button.pack(side='left')
    def selected_evidence_folder():
        selected=latest_result.get('folder')
        from components.inputs.output_contract import inspect_case_manifest
        if (selected is None or latest_result.get('input_sha256')!=mrsm_input_signature(current_inputs())
                or not (selected/'MRSM_Results_V132.json').is_file()):
            raise ValueError('Open a saved MRSM case matching the current inputs, or run the selected state first.')
        case=inspect_case_manifest(selected.parent,expected_stage='MRSM')
        if not case['valid'] or case['solver_status']!='COMPLETED_SOLVER_ONLY':
            raise ValueError('The selected MRSM case has no valid completion manifest.')
        manifest=json.loads((selected.parent/'00_INPUT_SOURCE'/'CASE_MANIFEST.json')
                            .read_text(encoding='utf-8-sig'))
        model=Path(folder)/'OpenSees_Complete_Model_Data_V118.json'
        if (model.is_symlink() or not model.is_file()
                or sha256_file(model)!=manifest.get('model_sha256')):
            raise ValueError('The current model export differs from the saved MRSM case.')
        return selected

    def export_zip():
        try:
            selected=selected_evidence_folder()
        except (OSError,ValueError) as exc:
            messagebox.showerror('MRSM review ZIP',str(exc),parent=win)
            return
        operation('EXPORTING','Creating MRSM review ZIP from existing saved results')
        def worker():
            try:
                from components.validation.seismic_review_bundle import bundle_seismic_review
                run_folder = selected.parent if selected.name == "02_RESULTS" else selected
                with operation_timing(run_folder, "MRSM review ZIP"):
                    package=bundle_seismic_review(folder,selected,method='MRSM')
                append('[MRSM_REVIEW_ZIP] '+package['zip']+'\n')
                operation('EXPORTED','MRSM review ZIP: '+package['zip'])
            except Exception as exc:
                append('[MRSM_REVIEW_PACKAGING_FAILED] '+str(exc)+'\n')
                operation('FAILED','MRSM review ZIP creation: '+str(exc))
        threading.Thread(target=worker,daemon=True).start()
    ttk.Button(actions,text='Export full evidence ZIP',command=export_zip).pack(side='left')
    def export_organized_zip():
        """[REF docs/source/components/ui/organized_results.py.md] Keep legacy MRSM paths."""
        try:
            selected=selected_evidence_folder()
        except (OSError,ValueError) as exc:
            messagebox.showerror('Organized MRSM review ZIP',str(exc),parent=win)
            return
        def worker():
            try:
                from components.ui.organized_results import publish_mrsm_review
                run_folder = selected.parent if selected.name == "02_RESULTS" else selected
                with operation_timing(run_folder, "MRSM organized review ZIP"):
                    result=publish_mrsm_review(selected)
                append('[ORGANIZED_MRSM_RUN_ZIP] '+
                       result['zip_files']['MRSM_RUN']+'\n')
                append('[ORGANIZED_MANIFEST] '+result['manifest']+'\n')
            except Exception as exc:
                append('[ORGANIZED_EXPORT_FAILED] '+str(exc)+'\n')
        threading.Thread(target=worker,daemon=True).start()
    ttk.Button(actions,text='Export organized run ZIP',
               command=export_organized_zip).pack(side='left',padx=4)

    # [REF components/ui/output_folder.py] shared output-folder action.
    from components.ui.output_folder import add_open_output_button
    add_open_output_button(actions,lambda:str(latest_result.get('run') or output),window=win)
    ttk.Button(actions,text='Saved SLS / ULS charts + Excel',command=lambda:__import__('OpenSees_MRSM_Reports_V134').launch(win,latest_result.get('folder') or output)).pack(side='left',padx=4)
    ttk.Button(actions,text='Deformation / node DOFs',command=lambda:__import__('OpenSees_Response_Checks_V132').launch_response_viewer(win,latest_result.get('folder') or output)).pack(side='left')
    ttk.Button(actions,text='Compare true ETABS modal/MRSM results',
        command=lambda:__import__('components.validation.etabs_comparison',
            fromlist=['launch']).launch(
            win,folder,results_root=latest_result.get('folder') or output)).pack(side='left',padx=4)
    win._mrsm_fields=fields;win._mrsm_log=log;return win
