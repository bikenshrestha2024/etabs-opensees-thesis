"""Reusable OpenSees analysis stacks for the V110 gravity / nonlinear workflow.

The helper configures solver objects only. It does not create loads, freeze
gravity, assign masses, or start an analysis automatically. Call it only after
the model, constraints, load patterns, and analysis stage are reviewed.

The supplied tutorial's Linear algorithm is appropriate for an elastic static
solve. This project uses nonlinear forceBeamColumn/fiber sections, so the
gravity preload and NLTHA defaults use Newton iteration.

SparseGeneral is the default general sparse solver. ProfileSPD is an optional
solver for symmetric positive-definite systems only; nonlinear tangent systems
can cease to satisfy that condition. RCM remains the DOF numberer. Transformation
is recommended for rigid diaphragms, but the model must not contain chained or
overlapping multi-point constraints.
"""
from __future__ import annotations

__release__ = '134'
# Command reference: Transformation handler / rigidDiaphragm constraint notes:
# https://openseespydoc.readthedocs.io/en/latest/src/TransformationMethod.html
# https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html
# loadConst sequencing: https://openseespydoc.readthedocs.io/en/latest/src/loadConst.html
# See README_V110.md for the limits and meaning of each analysis stage.
import json
import math
import numbers
import time
from pathlib import Path

ANALYSIS_MODE_CHOICES = (
    "LINEAR_ELASTIC_CHECK",
    "NONLINEAR_STATIC",
    "NONLINEAR_NLTHA",
)
PRIMARY_ANALYSIS_MODE = "NONLINEAR_NLTHA"
NONLINEAR_ALGORITHM_CHOICES = ("Newton", "KrylovNewton", "NewtonLineSearch")
DEFAULT_SYSTEM = "SparseGeneral"
DEFAULT_NUMBERER = "RCM"
DEFAULT_CONSTRAINTS = "Transformation"
# Elastic elements with P-Delta frame transformations: only the small geometric term changes during the load steps, so
# modified Newton can keep the factorisation of the first tangent. The convergence test is unchanged and the state
# reached is the full-Newton one (docs/validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md). Never use it for fibre,
# hinge or damper models.
ELASTIC_SOLVER = dict(system="SparseGeneral", system_options=("-piv",), algorithm=("ModifiedNewton", "-factoronce"))
ELASTIC_STEPS = 5


def _positive_exact_steps(value, label="nsteps"):
    """Do not silently truncate structural integration/load steps."""
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a positive integer")
    if isinstance(value, numbers.Integral):
        steps = int(value)
    elif isinstance(value, str) and value.isascii() and value.isdecimal():
        steps = int(value)
    elif isinstance(value, float) and math.isfinite(value) and value.is_integer():
        steps = int(value)
    else:
        raise ValueError(f"{label} must be a positive integer")
    if steps < 1:
        raise ValueError(f"{label} must be a positive integer")
    return steps


def _finite_load_quantity(value, label, *, positive=False):
    """Reject invalid inputs before numerical work or equilibrium acceptance."""
    if isinstance(value, bool):
        raise ValueError(label + " must be a finite numerical value")
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(label + " must be a finite numerical value") from exc
    if not math.isfinite(numeric) or (positive and numeric <= 0.0):
        raise ValueError(label + (" must be finite and positive" if positive
                                  else " must be finite"))
    return numeric



def _validated_support_tags(support_nodes):
    """Reject duplicate/invalid foundation reaction tags before solver work.

    Reaction sums must not count one physical support more than once. This
    check validates the supplied selection, not source restraint semantics.
    """
    if isinstance(support_nodes, (str, bytes)):
        raise ValueError("support_nodes must be a sequence of unique positive integer node tags")
    try:
        supplied = list(support_nodes)
    except TypeError as exc:
        raise ValueError("support_nodes must be a sequence of node tags") from exc
    if not supplied:
        raise ValueError("support_nodes must contain at least one node tag")
    tags = []
    for tag in supplied:
        if isinstance(tag, bool):
            raise ValueError("support node tags cannot be boolean")
        if isinstance(tag, numbers.Integral):
            value = int(tag)
        elif isinstance(tag, str) and tag.isascii() and tag.isdecimal():
            value = int(tag)
        else:
            raise ValueError("support node tags must be positive exact integers")
        if value < 1:
            raise ValueError("support node tags must be positive exact integers")
        tags.append(value)
    if len(tags) != len(set(tags)):
        raise ValueError("Duplicate support node tags would double-count reactions")
    return tags


def _configure_common(ops, *, system=DEFAULT_SYSTEM, system_options=(),
                      numberer=DEFAULT_NUMBERER,
                      constraints=DEFAULT_CONSTRAINTS, constraint_options=()):
    """Reset analysis objects and configure the common equation solution stack."""
    ops.wipeAnalysis()
    # Transformation is required for the model's rigid-diaphragm MP constraints.
    ops.constraints(str(constraints), *constraint_options)
    ops.numberer(str(numberer))
    ops.system(str(system), *tuple(system_options))


def save_gravity_diagnostics(ops, output_path, *, last_committed_factor,
                             attempted_factor, return_code, system,
                             system_options=(), element_labels=None,
                             max_items=40):
    """Persist a bounded first-failure snapshot; responses may be trial state.

    Args:
        ops: The openseespy.opensees module.
        output_path: JSON file to write (parent folders are created).
        last_committed_factor: Last load factor committed before the failure.
        attempted_factor: Load factor being attempted when the failure occurred.
        return_code: OpenSees analyze status.
        system: Linear system name, recorded as the linear system setting.
        system_options: Linear system options, recorded as the linear system
            setting.
        element_labels: Optional mapping of element tags to model labels.
        max_items: Cap on each listed group (default 40).

    Returns: the report dict, also written to output_path as JSON.

    Units: displacements in model units (kN-m model: metres).

    References:
        [REF OpenSees 'nodeDisp' command; OpenSees 'eleResponse' command]

    Limitations: solver-failure evidence only; not a stiffness or connectivity
    diagnosis. After a failed analysis the sampled responses may be a trial
    state rather than a valid equilibrium state.
    """
    report = {
        "status": "FAILED_GRAVITY_SOLVE_DIAGNOSTIC_SNAPSHOT",
        "scope": "Solver failure evidence only; not a stiffness or connectivity diagnosis",
        "last_committed_load_factor": float(last_committed_factor),
        "attempted_load_factor": float(attempted_factor),
        "analysis_time_after_failure": float(ops.getTime()),
        "return_code": int(return_code),
        "linear_system": str(system),
        "linear_system_options": list(system_options),
        "response_state_warning": (
            "A failed analysis may revert to committed state; element responses "
            "are diagnostic samples and may not represent a valid equilibrium state."
        ),
        "nodes_scanned": 0,
        "elements_scanned": 0,
        "nonfinite_nodes": [],
        "node_response_errors": [],
        "largest_displacement_nodes": [],
        "nonfinite_element_responses": [],
        "element_response_errors": [],
    }
    element_labels = element_labels or {}
    node_rows = []
    for tag in ops.getNodeTags():
        try:
            displacement = [float(value) for value in ops.nodeDisp(tag)]
        except Exception as exc:
            report["node_response_errors"].append({
                "tag": int(tag),
                "error": f"{type(exc).__name__}: {exc}",
            })
            continue
        report["nodes_scanned"] += 1
        if not all(math.isfinite(value) for value in displacement):
            report["nonfinite_nodes"].append({
                "tag": int(tag), "displacement": displacement
            })
        else:
            magnitude = math.sqrt(sum(value * value for value in displacement[:3]))
            node_rows.append((magnitude, int(tag), displacement))
    node_rows.sort(reverse=True)
    report["largest_displacement_nodes"] = [
        {"tag": tag, "translation_norm_model_units": magnitude,
         "displacement": displacement}
        for magnitude, tag, displacement in node_rows[:max_items]
    ]
    for tag in ops.getEleTags():
        report["elements_scanned"] += 1
        for response_name in ("localForce", "basicDeformation"):
            try:
                raw = ops.eleResponse(tag, response_name)
                if raw is None:
                    continue
                values = [float(value) for value in raw]
            except Exception as exc:
                report["element_response_errors"].append({
                    "tag": int(tag), "response": response_name,
                    "error": f"{type(exc).__name__}: {exc}",
                })
                if int(tag) in element_labels:
                    report["element_response_errors"][-1]["model_element"] = element_labels[int(tag)]
                continue
            if not all(math.isfinite(value) for value in values):
                report["nonfinite_element_responses"].append({
                    "tag": int(tag), "response": response_name,
                    "values": values,
                })
                if int(tag) in element_labels:
                    report["nonfinite_element_responses"][-1]["model_element"] = element_labels[int(tag)]
    for key in ("nonfinite_nodes", "node_response_errors", "element_response_errors",
                "nonfinite_element_responses"):
        report[key] = report[key][:max_items]
    report["output_path"] = str(Path(output_path))
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def configure_nonlinear_static(ops, *, tolerance=1.0e-8, max_iterations=50,
                               nsteps=10, algorithm="Newton", system=DEFAULT_SYSTEM,
                               system_options=(),
                               numberer=DEFAULT_NUMBERER,
                               constraints=DEFAULT_CONSTRAINTS):
    """Configure nonlinear, load-controlled static analysis (e.g. gravity).

    Args:
        ops: The openseespy.opensees module.
        tolerance: NormDispIncr convergence tolerance.
        max_iterations: NormDispIncr maximum iteration count.
        nsteps: Number of load steps; the LoadControl increment is 1/nsteps.
        algorithm: Nonlinear solution algorithm (default Newton).
        system: Equation system (default SparseGeneral).
        system_options: Extra options passed to the equation system.
        numberer: DOF numberer (default RCM).
        constraints: Constraint handler (default Transformation).

    Raises: ValueError when nsteps is not a positive exact integer.

    References:
        [REF OpenSees 'test' command; OpenSees 'algorithm' command;
             OpenSees 'integrator LoadControl' command; OpenSees 'analysis Static' command]

    Limitations: configures solver objects only; it creates no loads, runs no
    analysis and freezes nothing.
    """
    nsteps = _positive_exact_steps(nsteps)
    _configure_common(ops, system=system, system_options=system_options, numberer=numberer,
                     constraints=constraints)
    ops.test("NormDispIncr", float(tolerance), int(max_iterations), 0)
    ops.algorithm(str(algorithm))
    ops.integrator("LoadControl", 1.0 / nsteps)
    ops.analysis("Static")


def run_static_analysis(ops, nsteps, *, tolerance=1.0e-8,
                        max_iterations=50, algorithm="Newton",
                        system=DEFAULT_SYSTEM, system_options=(), numberer=DEFAULT_NUMBERER,
                        constraints=DEFAULT_CONSTRAINTS, diagnostic_path=None,
                        element_labels=None, on_accept=None, constraint_options=()):
    """Run static steps and raise if OpenSees reports failure.

    For incremental gravity, set nsteps and the LoadControl increment to suit
    the actual pattern factors; review the generated loads before calling.

    Args:
        ops: The openseespy.opensees module.
        nsteps: Number of equal load steps (LoadControl increment 1/nsteps).
        tolerance: As in configure_nonlinear_static.
        max_iterations: As in configure_nonlinear_static.
        algorithm: Name as in configure_nonlinear_static, or a tuple with
            options such as ELASTIC_SOLVER["algorithm"]. A step that a tuple
            algorithm cannot converge is repeated with Newton.
        system: As in configure_nonlinear_static.
        system_options: As in configure_nonlinear_static.
        numberer: As in configure_nonlinear_static.
        constraints: As in configure_nonlinear_static.
        diagnostic_path: Optional path receiving a first-failure snapshot
            (save_gravity_diagnostics).
        element_labels: Optional element labels for that snapshot.
        on_accept: Optional callable run after each accepted step (the steps are
            then taken one at a time).

    Returns: 0, the OpenSees status of a fully successful run.

    Raises: ValueError when nsteps is not a positive exact integer;
    RuntimeError when OpenSees reports a nonzero status.

    References:
        [REF OpenSees 'analyze' command; OpenSees 'integrator LoadControl' command;
             OpenSees 'analysis Static' command]
    """
    nsteps = _positive_exact_steps(nsteps)
    _configure_common(ops, system=system, system_options=system_options, numberer=numberer,
                     constraints=constraints, constraint_options=constraint_options)
    ops.test("NormDispIncr", float(tolerance), int(max_iterations), 0)
    ops.algorithm(*((algorithm,) if isinstance(algorithm, str) else algorithm))
    ops.integrator("LoadControl", 1.0 / nsteps)
    ops.analysis("Static")
    if on_accept is None and isinstance(algorithm, str):
        status = int(ops.analyze(nsteps))
    else:
        accepted = 0
        while accepted < nsteps:
            status = int(ops.analyze(1))
            if status != 0:
                if not isinstance(algorithm, str):
                    print(f"[STATIC] {' '.join(algorithm)} stopped at step {accepted + 1}; continuing with Newton", flush=True)
                    algorithm = "Newton"  # the failed step was not committed; repeat it with a fresh tangent
                    ops.algorithm(algorithm)
                    continue
                break
            accepted += 1
            if on_accept is not None:
                on_accept()
    if status != 0:
        diagnostic_note = ""
        if diagnostic_path is not None:
            committed_factor = float(ops.getTime())
            save_gravity_diagnostics(
                ops, diagnostic_path,
                last_committed_factor=committed_factor,
                attempted_factor=committed_factor + 1.0 / nsteps,
                return_code=status, system=system,
                system_options=system_options,
                element_labels=element_labels,
            )
            diagnostic_note = f" First-failure snapshot: {diagnostic_path}."
        raise RuntimeError(
            f"Static analysis failed: OpenSees returned {status} after "
            f"requesting {nsteps} steps. Check load factors, constraints, "
            "convergence, and model stability." + diagnostic_note
        )
    return status


def freeze_gravity_loads(ops, *, pseudo_time=0.0):
    """Freeze successfully converged gravity patterns before dynamic loading.

    Args:
        ops: The openseespy.opensees module.
        pseudo_time: Time passed to loadConst -time (default 0.0).

    Assumptions: call only after the gravity equilibrium check has succeeded;
    loadConst fixes the currently defined load patterns at their converged values
    and resets domain time. It does not release the pattern tags.

    References:
        [REF OpenSees 'loadConst' command]
    """
    ops.loadConst("-time", float(pseudo_time))


def run_gravity_stage(ops, support_nodes, total_applied_vertical_load_kN, *,
                     model_nodes=None, nsteps=10, tolerance=1.0e-8, max_iterations=50,
                     algorithm="Newton", equilibrium_tolerance_percent=0.5,
                     freeze=True, system=DEFAULT_SYSTEM, numberer=DEFAULT_NUMBERER,
                     constraints=DEFAULT_CONSTRAINTS, system_options=(),
                     diagnostic_path=None, element_labels=None, adaptive=False,
                     response_output_dir=None, story_masters=(), constraint_options=(),
                     support_reaction=None):
    """Run incremental gravity, check vertical equilibrium, and freeze loads.

    ``total_applied_vertical_load_kN`` is the verified positive magnitude of
    the downward loads actually applied to the OpenSees model. It must include
    each source exactly once (including any self-weight not already in ETABS DL).
    Supply the support node tags whose vertical reactions are to be summed.
    Gravity preload levels are model inputs set by the caller's load patterns.
    For the seismic cases ESM, MRSM, LTHA and NLTHA the seismic weight and mass
    follow NBC 105:2025 §5.2 Table 5-1, not a copied tutorial's ULS factors.

    Raises on analysis failure or an equilibrium error above the configured
    tolerance. Gravity is frozen with loadConst('-time', 0.0) only after the
    equilibrium check succeeds.

    Args:
        ops: The openseespy.opensees module.
        support_nodes: Unique positive integer node tags whose vertical reactions
            are summed (for the project's primary case, the 32 physical foundation
            supports; the 44 shear-wall mesh points are not supports).
        total_applied_vertical_load_kN: Positive downward load applied.
        model_nodes: Optional node tags limiting the vertical-displacement check
            and the node CSV.
        nsteps: Number of load steps.
        tolerance: Convergence tolerance of the static analysis.
        max_iterations: Maximum iterations of the static analysis.
        algorithm: Solution algorithm (adaptive=True always uses Newton).
        equilibrium_tolerance_percent: Allowed percentage difference between the
            summed Fz reaction and the applied load (default 0.5).
        freeze: Whether to apply the final loadConst.
        system: Equation system of the static analysis.
        numberer: DOF numberer of the static analysis.
        constraints: Constraint handler of the static analysis.
        constraint_options: Arguments passed to the selected constraint handler.
        support_reaction: Optional callable (node, dof) for solved support actions
            when the constraint handler requires explicit reaction recovery.
        system_options: Extra options passed to the equation system.
        diagnostic_path: Optional path of the failure snapshot.
        element_labels: Optional element labels for the failure snapshot.
        adaptive: Halve the LoadControl increment after a failed step, until the
            increment would fall below 1/128 of the initial one, instead of
            failing at once.
        response_output_dir: Optional folder for Gravity_Node_Displacements.csv,
            Gravity_Support_Reactions.csv, Gravity_Load_Settlement.csv and a
            recorder index.
        story_masters: Adds selected storey-node vertical displacements to the
            settlement CSV in addition to the most downward monitored node.

    Returns: a dict with steps, applied_vertical_load_kN,
    support_vertical_reaction_kN, equilibrium_error_percent,
    max_downward_vertical_displacement_m, gravity_frozen, elapsed seconds and,
    when requested, the response-recorder file paths.

    Raises: ValueError for invalid step counts, support tags or numeric inputs;
    RuntimeError for non-convergence, a non-finite reaction, error or
    displacement, or an equilibrium error above the tolerance (gravity is then
    not frozen).

    Units: kN, m (kN-m model).

    Assumptions: the applied vertical load level is set by the caller's load
    patterns; this function chooses no combination factors. The project's
    primary full-gravity comparison case is 1.0 D + 1.0 L including assigned roof
    live (GRAVITY_1.0D_1.0L). NBC 105:2025 §5.2 Table 5-1 seismic weight is a
    separate accounting purpose and is never a gravity factor. The Table 5-1
    seismic-case load (dead 1.00, storage live 0.60, other live 0.30, roof live
    0.00 where that Table 5-1 classification applies) is a different declared
    purpose from GRAVITY_1.0D_1.0L (contract B1, B2, B3): label it separately,
    never as GRAVITY_1.0D_1.0L, and never apply the 1.0 D + 1.0 L benchmark or
    the seismic weight fractions interchangeably.

    References:
        [REF OpenSees 'analyze' command; OpenSees 'loadConst' command]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
        [REF docs/source/components/gravity/solver_stack.py.md]

    Limitations: the "[GRAVITY] PASS" line means only that the summed support Fz
    matches the applied total within the tolerance. It is not engineering
    acceptance, per-support equivalence with ETABS or validation of native
    mesh load transfer.
    """
    nsteps = _positive_exact_steps(nsteps)
    supports = _validated_support_tags(support_nodes)
    applied = _finite_load_quantity(total_applied_vertical_load_kN,
                                    "total_applied_vertical_load_kN", positive=True)
    limit = _finite_load_quantity(equilibrium_tolerance_percent,
                                  "equilibrium_tolerance_percent")
    if limit < 0.0:
        raise ValueError("equilibrium_tolerance_percent cannot be negative")
    started = time.perf_counter()
    diagnostics = None
    gravity_samples = []
    if model_nodes is not None:
        model_nodes = tuple(model_nodes)
    monitored_nodes = model_nodes
    if response_output_dir is not None and not monitored_nodes:
        monitored_nodes = tuple(ops.getNodeTags())

    def reaction_at(node, dof):
        if support_reaction is None:
            return ops.nodeReaction(node, dof)
        return support_reaction(node, dof)

    def capture_gravity_sample():
        ops.reactions()
        factor = float(ops.getTime())
        vertical = [(float(ops.nodeDisp(int(node), 3)), int(node)) for node in monitored_nodes]
        if not vertical or any(not math.isfinite(uz) for uz, _ in vertical):
            raise RuntimeError("Missing or non-finite gravity recorder displacement; gravity not frozen")
        uz, node = min(vertical)
        row = {
            "load_factor": factor,
            "applied_vertical_load_kN": applied * factor,
            "support_reaction_Fz_kN": sum(
                float(reaction_at(node, 3)) for node in supports
            ),
            "min_Uz_m": uz,
            "min_Uz_node_tag": node,
        }
        for story in story_masters:
            name = str(story["story_name"])
            row[name + "_Uz_m"] = float(ops.nodeDisp(int(story["node"]), 3))
        gravity_samples.append(row)

    if adaptive:
        _configure_common(ops,system=system,system_options=system_options,
                          numberer=numberer,constraints=constraints,
                          constraint_options=constraint_options)
        ops.test('NormDispIncr',float(tolerance),int(max_iterations),0)
        ops.algorithm('Newton');ops.integrator('LoadControl',1./int(nsteps));ops.analysis('Static')
        increment=1./int(nsteps);minimum=increment/128.;last=started;accepted=0;recoveries=0
        while ops.getTime()<1.-1e-10:
            before=ops.getTime();step=min(increment,1.-before)
            ops.integrator('LoadControl',step);ops.algorithm('Newton')
            code=ops.analyze(1)
            if code:
                recoveries+=1
                if diagnostic_path is not None:
                    if diagnostics is None:
                        diagnostics = save_gravity_diagnostics(
                            ops, diagnostic_path,
                            last_committed_factor=before,
                            attempted_factor=before + step,
                            return_code=code, system=system,
                            system_options=system_options,
                            element_labels=element_labels,
                        )
                        diagnostics["failed_attempts"] = []
                    diagnostics["failed_attempts"].append({
                        "last_committed_factor": float(before),
                        "attempted_increment": float(step),
                        "return_code": int(code),
                    })
                    Path(diagnostic_path).write_text(
                        json.dumps(diagnostics, indent=2), encoding="utf-8"
                    )
                # analyze(1) reverts a failed trial to the last committed state.
                # Never freeze a partial gravity state or relax equilibrium.
                if abs(ops.getTime()-before)>1e-9:raise RuntimeError('Unexpected gravity time after failed step')
                increment=step/2.
                print(f'[GRAVITY RECOVERY] committed factor={before:.6f}; retry increment={increment:g}; code={code}',flush=True)
                if increment<minimum:
                    detail = f"; first-failure snapshot: {diagnostic_path}" if diagnostic_path else ""
                    raise RuntimeError(
                        f"Nonlinear gravity cannot converge at factor {before:g}; "
                        f"minimum increment reached{detail}"
                    )
                continue
            accepted+=1
            if response_output_dir is not None:
                capture_gravity_sample()
            if time.perf_counter()-last>5:
                last=time.perf_counter();print(f'[GRAVITY PROGRESS] factor={ops.getTime():.6f}/1; accepted={accepted}; recoveries={recoveries}; wall={last-started:.1f}s',flush=True)
        print(f'[GRAVITY STEPS] accepted={accepted} recovery_attempts={recoveries}',flush=True)
    else:
        run_static_analysis(
            ops,nsteps=nsteps,tolerance=tolerance,max_iterations=max_iterations,
            algorithm=algorithm,system=system,system_options=system_options,
            numberer=numberer,constraints=constraints,
            diagnostic_path=diagnostic_path,element_labels=element_labels,
            constraint_options=constraint_options,
            on_accept=capture_gravity_sample
            if response_output_dir is not None else None)
    ops.reactions()
    reaction = sum(float(reaction_at(n, 3)) for n in supports)
    # NaN reactions make (error_percent > tolerance) false in Python. Such
    # states must never be mistaken for converged gravity equilibrium.
    if not math.isfinite(reaction):
        raise RuntimeError("Non-finite gravity support reaction; gravity not frozen")
    error_percent = 100.0 * abs(reaction - applied) / applied
    if not math.isfinite(error_percent):
        raise RuntimeError("Non-finite gravity equilibrium error; gravity not frozen")
    elapsed = time.perf_counter() - started
    max_downward = None
    if model_nodes is not None:
        vertical_displacements = {
            int(n): float(ops.nodeDisp(int(n), 3)) for n in model_nodes
        }
        if not all(math.isfinite(value) for value in vertical_displacements.values()):
            raise RuntimeError("Non-finite gravity vertical displacement; gravity not frozen")
        max_downward = min(vertical_displacements.values(), default=0.0)
    result = {
        "steps": int(nsteps),
        "applied_vertical_load_kN": applied,
        "support_vertical_reaction_kN": reaction,
        "equilibrium_error_percent": error_percent,
        "equilibrium_tolerance_percent": float(equilibrium_tolerance_percent),
        "max_downward_vertical_displacement_m": max_downward,
        "elapsed_seconds_before_freeze": elapsed,
        "gravity_frozen": False,
    }
    if error_percent > float(equilibrium_tolerance_percent):
        raise RuntimeError(
            "Gravity equilibrium check failed: applied downward load="
            f"{applied:.6g} kN, summed support reaction={reaction:.6g} kN, "
            f"error={error_percent:.6g}% (limit "
            f"{float(equilibrium_tolerance_percent):.6g}%). Gravity was not frozen."
        )
    if freeze:
        freeze_gravity_loads(ops, pseudo_time=0.0)
        result["gravity_frozen"] = True
    if response_output_dir is not None:
        import csv
        from components.shared.response_recorders import write_recorder_index

        response_dir = Path(response_output_dir)
        response_dir.mkdir(parents=True, exist_ok=True)
        displacement_path = response_dir / "Gravity_Node_Displacements.csv"
        with displacement_path.open("w", newline="", encoding="utf-8-sig") as stream:
            fields = ["node_tag", "x_m", "y_m", "z_m", "Ux_m", "Uy_m",
                      "Uz_m", "Rx_rad", "Ry_rad", "Rz_rad"]
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for node in model_nodes or ops.getNodeTags():
                tag = int(node)
                xyz = list(ops.nodeCoord(tag)) + [0.0] * 3
                displacement = list(ops.nodeDisp(tag)) + [0.0] * 6
                writer.writerow(dict(
                    node_tag=tag, x_m=float(xyz[0]), y_m=float(xyz[1]),
                    z_m=float(xyz[2]),
                    **{fields[i + 4]: float(displacement[i])
                       for i in range(6)}))
        ops.reactions()
        reaction_path = response_dir / "Gravity_Support_Reactions.csv"
        with reaction_path.open("w", newline="", encoding="utf-8-sig") as stream:
            fields = ["node_tag", "Fx_kN", "Fy_kN", "Fz_kN",
                      "Mx_kNm", "My_kNm", "Mz_kNm"]
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for node in supports:
                reactions = [float(reaction_at(node, dof))
                             for dof in range(1, 7)]
                writer.writerow(dict(node_tag=node, **dict(zip(fields[1:], reactions))))
        settlement_path = response_dir / "Gravity_Load_Settlement.csv"
        with settlement_path.open("w", newline="", encoding="utf-8-sig") as stream:
            fields = list(dict.fromkeys(
                key for row in gravity_samples for key in row))
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(gravity_samples)
        result["response_recorder_files"] = {
            "node_displacements": str(displacement_path),
            "support_reactions": str(reaction_path),
            "load_settlement": str(settlement_path),
        }
        result["response_recorder_index"] = str(write_recorder_index(
            response_dir, "gravity",
            [
                (displacement_path.name, [
                    "node_tag", "x_m", "y_m", "z_m", "Ux_m", "Uy_m",
                    "Uz_m", "Rx_rad", "Ry_rad", "Rz_rad"]),
                (reaction_path.name, ["node_tag", "Fx_kN", "Fy_kN",
                                      "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"]),
                (settlement_path.name, ["load_factor",
                                        "applied_vertical_load_kN",
                                        "support_reaction_Fz_kN", "min_Uz_m", "min_Uz_node_tag"] + [
                    str(story["story_name"]) + "_Uz_m"
                    for story in story_masters]),
            ],
            notes=[
                "Gravity_Load_Settlement.csv records each accepted fixed or adaptive increment.",
                "min_Uz_m is the minimum signed vertical displacement among monitored structural nodes. Fixed-foundation settlement is a separate physical quantity.",
                "Node displacements are total gravity-preloaded state in model units (kN-m model: m).",
            ],
        ))
    result["elapsed_seconds"] = time.perf_counter() - started
    print(
        "[GRAVITY] PASS | "
        f"steps={result['steps']} | applied={applied:.6f} kN | "
        f"support reactions={reaction:.6f} kN | "
        f"equilibrium error={error_percent:.6g}% | "
        f"max downward Uz={max_downward if max_downward is not None else 'not requested'} m | "
        f"frozen={result['gravity_frozen']} | "
        f"elapsed={result['elapsed_seconds']:.3f} s"
    )
    return result


def configure_nonlinear_transient(ops, *, tolerance=1.0e-7,
                                  max_iterations=30, algorithm="Newton",
                                  gamma=0.5, beta=0.25,
                                  system=DEFAULT_SYSTEM,
                                  numberer=DEFAULT_NUMBERER,
                                  constraints=DEFAULT_CONSTRAINTS):
    """Configure implicit Newmark transient analysis for nonlinear NLTHA.

    Args:
        ops: The openseespy.opensees module.
        tolerance: NormDispIncr convergence tolerance.
        max_iterations: NormDispIncr maximum iteration count.
        algorithm: Solution algorithm (default Newton).
        gamma: Newmark gamma parameter (default 0.5).
        beta: Newmark beta parameter (default 0.25).
        system: Equation system.
        numberer: DOF numberer.
        constraints: Constraint handler.

    References:
        [REF OpenSees 'integrator Newmark' command; OpenSees 'analysis Transient' command;
             OpenSees 'test' command]

    Limitations: configures solver objects only; it creates no loads, damping or
    ground motion and runs no analysis.
    """
    _configure_common(ops, system=system, numberer=numberer,
                     constraints=constraints)
    ops.test("NormDispIncr", float(tolerance), int(max_iterations), 0)
    ops.algorithm(str(algorithm))
    ops.integrator("Newmark", float(gamma), float(beta))
    ops.analysis("Transient")


def run_transient_analysis(ops, nsteps, dt, *, tolerance=1.0e-7,
                           max_iterations=30, algorithm="Newton",
                           gamma=0.5, beta=0.25, system=DEFAULT_SYSTEM,
                           numberer=DEFAULT_NUMBERER,
                           constraints=DEFAULT_CONSTRAINTS):
    """Run transient steps and raise if OpenSees reports failure.

    Args:
        ops: The openseespy.opensees module.
        nsteps: Number of analysis steps.
        dt: Time step in seconds.
        tolerance: As in configure_nonlinear_transient.
        max_iterations: As in configure_nonlinear_transient.
        algorithm: As in configure_nonlinear_transient.
        gamma: As in configure_nonlinear_transient.
        beta: As in configure_nonlinear_transient.
        system: As in configure_nonlinear_transient.
        numberer: As in configure_nonlinear_transient.
        constraints: As in configure_nonlinear_transient.

    Returns: 0, the OpenSees status of a fully successful run.

    Raises: ValueError when nsteps is not a positive exact integer or dt is not
    finite and positive; RuntimeError when OpenSees returns a nonzero status.

    Units: dt in seconds.

    References:
        [REF OpenSees 'analyze' command; OpenSees 'integrator Newmark' command]
    """
    nsteps = _positive_exact_steps(nsteps)
    dt = _finite_load_quantity(dt, "dt", positive=True)
    configure_nonlinear_transient(
        ops, tolerance=tolerance, max_iterations=max_iterations,
        algorithm=algorithm, gamma=gamma, beta=beta, system=system,
        numberer=numberer, constraints=constraints,
    )
    status = int(ops.analyze(nsteps, dt))
    if status != 0:
        raise RuntimeError(
            f"Transient analysis failed: OpenSees returned {status} after "
            f"requesting {nsteps} steps at dt={dt:g} s. Inspect the last "
            "converged step, time-step sensitivity, convergence test, "
            "material response, damping, and constraint stability."
        )
    return status


def configure_linear_static(ops, *, tolerance=1.0e-10, max_iterations=20,
                            system=DEFAULT_SYSTEM, numberer=DEFAULT_NUMBERER,
                            constraints=DEFAULT_CONSTRAINTS):
    """Configure the tutorial's Linear algorithm for elastic checks only.

    Args:
        ops: The openseespy.opensees module.
        tolerance: NormDispIncr tolerance (default 1e-10).
        max_iterations: NormDispIncr maximum iteration count (default 20).
        system: Equation system.
        numberer: DOF numberer.
        constraints: Constraint handler.

    References:
        [REF OpenSees 'algorithm Linear' command; OpenSees 'integrator LoadControl' command;
             OpenSees 'analysis Static' command]

    Limitations: setting algorithm Linear does not make a fiber or nonlinear
    model elastic; the assembled model itself must use linear elastic
    elements and materials.
    """
    _configure_common(ops, system=system, numberer=numberer,
                     constraints=constraints)
    ops.test("NormDispIncr", float(tolerance), int(max_iterations), 0)
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")


def configure_analysis_mode(ops, mode=PRIMARY_ANALYSIS_MODE, *, stage="transient",
                            nsteps=10, algorithm="Newton", tolerance=None,
                            max_iterations=None, gamma=0.5, beta=0.25,
                            system=DEFAULT_SYSTEM, numberer=DEFAULT_NUMBERER,
                            constraints=DEFAULT_CONSTRAINTS):
    """Choose a solver stack; this does not change the model's material law.

    Purpose: route to the solver configuration. LINEAR_ELASTIC_CHECK uses
    configure_linear_static (static) or configure_nonlinear_transient with
    algorithm Linear (transient); NONLINEAR_STATIC uses
    configure_nonlinear_static; NONLINEAR_NLTHA uses
    configure_nonlinear_transient.

    ``LINEAR_ELASTIC_CHECK`` requires the assembled model itself to use linear
    elastic elements/materials. Setting algorithm='Linear' on a fiber model
    does not turn its constitutive behavior into an elastic model.

    Args:
        ops: The openseespy.opensees module.
        mode: One of ANALYSIS_MODE_CHOICES (default PRIMARY_ANALYSIS_MODE,
            NONLINEAR_NLTHA).
        stage: 'static' or 'transient'.
        nsteps: Forwarded where the chosen configure_* function accepts it.
        algorithm: Forwarded where accepted; LINEAR_ELASTIC_CHECK forces
            algorithm Linear.
        tolerance: Forwarded where accepted; None selects that function's
            mode-specific default.
        max_iterations: Forwarded where accepted; None selects that function's
            mode-specific default.
        gamma: Forwarded where accepted.
        beta: Forwarded where accepted.
        system: Forwarded where accepted.
        numberer: Forwarded where accepted.
        constraints: Forwarded where accepted.

    Returns: the return value of the configure_* function called (None).

    Raises: ValueError for an unknown mode, or a mode and stage that do not
    match. LINEAR_ELASTIC_CHECK accepts both stages; NONLINEAR_STATIC needs
    'static' and NONLINEAR_NLTHA needs 'transient'.

    References:
        [REF components/gravity/solver_stack.py ANALYSIS_MODE_CHOICES]
        [REF OpenSees 'algorithm' command; OpenSees 'integrator' command;
             OpenSees 'analysis' command]
    """
    mode = str(mode).upper()
    if mode not in ANALYSIS_MODE_CHOICES:
        raise ValueError(f"mode must be one of {ANALYSIS_MODE_CHOICES}")
    if mode == "LINEAR_ELASTIC_CHECK":
        if stage == "static":
            return configure_linear_static(
                ops, tolerance=1.0e-10 if tolerance is None else tolerance,
                max_iterations=20 if max_iterations is None else max_iterations,
                system=system, numberer=numberer, constraints=constraints)
        if stage == "transient":
            return configure_nonlinear_transient(
                ops, tolerance=1.0e-10 if tolerance is None else tolerance,
                max_iterations=20 if max_iterations is None else max_iterations,
                algorithm="Linear", gamma=gamma, beta=beta, system=system,
                numberer=numberer, constraints=constraints)
        raise ValueError("stage must be 'static' or 'transient'")
    if mode == "NONLINEAR_STATIC":
        if stage != "static":
            raise ValueError("NONLINEAR_STATIC requires stage='static'")
        return configure_nonlinear_static(
            ops, tolerance=1.0e-8 if tolerance is None else tolerance,
            max_iterations=50 if max_iterations is None else max_iterations,
            nsteps=nsteps, algorithm=algorithm, system=system, numberer=numberer,
            constraints=constraints)
    if mode == "NONLINEAR_NLTHA":
        if stage != "transient":
            raise ValueError("NONLINEAR_NLTHA requires stage='transient'")
        return configure_nonlinear_transient(
            ops, tolerance=1.0e-7 if tolerance is None else tolerance,
            max_iterations=30 if max_iterations is None else max_iterations,
            algorithm=algorithm, gamma=gamma, beta=beta, system=system,
            numberer=numberer, constraints=constraints)
