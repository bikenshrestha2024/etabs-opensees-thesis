"""Nonlinear Kobe and registered five-second diagnostics for the full Export 5 wall core.

[REF R01 PEER 2015/12 Appendix B.3]
[REF L007 Kolozvari, Lopez & Massone (2023)]
[REF L189 Lee (2022), section 2.6, tables 2-17 and 2-19]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import math
from pathlib import Path
from time import monotonic

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs, write_table
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history.coupled_wall_history import _gravity, _material, _motion, _nodal_weights
from components.nonlinear_time_history.coupling_beam_probe import (
    _case3_beam, _check_newmark, _trial_wall_material, _trial_wall_steel,
)
from components.nonlinear_time_history.material_source_sets import peer_single_source
from components.sections.modelling_validation_literature import rayleigh_coefficients
from components.sections.verified_source_values import value
from components.shared.runtime_utilities import native_solver_identity, uniform_acceleration
from components.ui.opensees_studio_case import load_case

ACTION = "EXPORT5_CORE_KOBE"
LABEL = "Full core Kobe NLTHA"
STATE = "EXPORT5_FULL_CORE_KOBE_5S"
STATES_BY_DURATION = {3.5: "EXPORT5_FULL_CORE_KOBE_3P5S", 5.: STATE}
FULL_RECORD_STATE = "EXPORT5_FULL_CORE_KOBE_FULL"
STATES = (*STATES_BY_DURATION.values(), FULL_RECORD_STATE)
RECEIPT = "Core_Diagnostic.json"
METRICS = "Core_Metrics.csv"
HISTORY = "Core_History.csv"
OPTIONS = ("BEAM", "PANEL")
FORMULATIONS = {"ESFI": "E-SFI-MVLEM-3D", "LAYERED_DAMAGE": "ShellMITC4 layered damage (research)"}
DURATION_S = 5.
PROGRESS = "Core_Progress.json"
DAMPING_SENSITIVITY = "NIST example Rayleigh sensitivity"


def _core_geometry(payload):
    panels = [panel for panel in payload["shells"] if panel["category"] == "SHEAR WALL"]
    nodes = {tag for panel in panels for tag in panel["nodes"]}
    coords = {tag: payload["nodes"][str(tag)] for tag in nodes}
    base = payload["base_z_m"]
    elevations = sorted({round(xyz[2], 7) for xyz in coords.values()})
    stories = {"Story" + str(row["storey_number"]) for row in payload["diaphragms"]}
    plan = lintel_beam_hinge_plan(payload, "TBI", with_demand=False)
    locations = {(row["story"], row["bay"]) for row in plan.values()}
    bays = {row["bay"] for row in plan.values()}
    if len(stories) != 25 or len(bays) != 4 or len(locations) != 100:
        raise ValueError("The diagnostic requires all 25 Export 5 storeys and four lintel bays at each level.")
    if {row["story"] for row in plan.values()} != stories or not math.isclose(elevations[0], base):
        raise ValueError("The wall mesh and lintel storeys must match the full-height source.")
    supports = sorted(set(PROJECT_PRIMARY_32).intersection(nodes))
    if any(not math.isclose(coords[tag][2], base) or payload["supports"].get(str(tag)) != [1] * 6
           for tag in supports) or not supports:
        raise ValueError("The retained physical support restraints differ from the source.")
    return panels, coords, plan, supports



def _conform_vertical_seams(geometry):
    """Propagate existing elevations across wall cells until both faces share the edge nodes."""
    panels, coords, plan, supports = geometry
    # [REF Liu et al. (2022), DOI 10.1007/s00466-022-02159-w, section 1]
    # A hanging node needs shared connectivity or an interpolation constraint.
    # Use the source coordinate precision scale so both walls reuse node IDs.
    # Vertical splits preserve width, panel normal and fiber ordering.
    def point_key(point):
        return tuple(round(component, 7) for component in point)

    points = {point_key(point): tag for tag, point in coords.items()}
    if len(points) != len(coords):
        raise ValueError("The source wall mesh has coincident node tags.")
    elevations = defaultdict(set)
    for x, y, z in points:
        elevations[x, y].add(z)
    bounds = []
    for panel in panels:
        a, b, c, d = (point_key(coords[tag]) for tag in panel["nodes"])
        if not (a[:2] == d[:2] and b[:2] == c[:2] and a[2] == b[2] < c[2] == d[2]):
            raise ValueError(f"Wall {panel['object']} is incompatible with vertical seam refinement.")
        bounds.append((a[:2], b[:2], a[2], c[2]))

    unmatched = {(side, z) for left, right, low, high in bounds
                 for side in (left, right) for z in elevations[side] if low < z < high}
    while True:
        additions = set()
        for left, right, low, high in bounds:
            for z in elevations[left] ^ elevations[right]:
                if low < z < high:
                    additions.add((right if z in elevations[left] else left, z))
        if not additions:
            break
        for side, z in additions:
            elevations[side].add(z)

    new_coords = dict(coords)
    next_node = max(coords) + 1

    def node(side, elevation):
        nonlocal next_node
        xyz = (*side, elevation)
        if xyz not in points:
            points[xyz] = next_node
            new_coords[next_node] = xyz
            next_node += 1
        return points[xyz]

    refined = []
    for panel, (left, right, low, high) in zip(panels, bounds, strict=True):
        levels = sorted(z for z in elevations[left] if low <= z <= high)
        if len(levels) == 2:
            refined.append(panel)
            continue
        for z0, z1 in zip(levels, levels[1:]):
            refined.append(dict(panel, nodes=[node(left, z0), node(right, z0),
                                             node(right, z1), node(left, z1)],
                                area=panel["area"] * (z1 - z0) / (high - low)))

    repairs = dict(source_unmatched_vertical_seam_nodes=len(unmatched),
                   added_wall_nodes=len(new_coords)-len(coords), added_wall_panels=len(refined)-len(panels))
    return (refined, new_coords, plan, supports), repairs


def _define_layered_wall(ops, props, peer):
    # [REF OpenSees LayeredShell, PlateRebar, PlasticDamageConcretePlaneStress]
    # Concrete properties and SteelMPF reinforcement are PEER 2015/12 web transfers.
    # Use the documented plastic-damage defaults. The symmetric equivalent
    # reinforcement layers do not assume a project cover or bar diameter.
    concrete = peer["wall_concrete"]
    web = peer["fsam_panels"]["web"]
    modulus, tension, compression = (1000. * abs(concrete[key]) for key in ("Ec", "ft", "fpcc"))
    nu = props["nu"]
    thickness = props["thickness"]
    steel_x, steel_y = (thickness * web[key] for key in ("rho_x", "rho_y"))
    concrete_depth = thickness - steel_x - steel_y
    _trial_wall_steel(ops, peer["wall_steel"])
    ops.nDMaterial("PlasticDamageConcretePlaneStress", 11, modulus, nu, tension, compression)
    ops.nDMaterial("PlateFromPlaneStress", 12, 11, modulus / (2. * (1. + nu)))
    ops.nDMaterial("PlateRebar", 13, 1, 0.)
    ops.nDMaterial("PlateRebar", 14, 1, 90.)
    ops.section("LayeredShell", 11, 7,
                12, concrete_depth/4, 13, steel_x/2, 14, steel_y/2, 12, concrete_depth/2,
                14, steel_y/2, 13, steel_x/2, 12, concrete_depth/4)
    return 11


def _assemble(ops, geometry, weights, representation, peer, *, formulation="ESFI"):
    panels, coords, plan, supports = geometry
    props = panels[0]["properties"]
    if any(panel["properties"] != props for panel in panels):
        raise ValueError("The Export 5 diagnostic expects the single source wall section throughout.")
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, xyz in sorted(coords.items()):
        ops.node(tag, *xyz)
        mass = weights[tag] / GRAVITY_M_S2
        ops.mass(tag, mass, mass, mass, 0., 0., 0.)
    for tag in supports:
        ops.fix(tag, *([1] * 6))
    section = None
    if formulation == "LAYERED_DAMAGE":
        section = _define_layered_wall(ops, props, peer)
    else:
        _trial_wall_material(ops, _material(props, peer), props["property"])
    for tag, panel in enumerate(panels, 1):
        if representation == "BEAM" and str(panel["object"]) in plan:
            continue
        nodes = panel["nodes"]
        if section is not None:
            ops.element("ShellMITC4", tag, *nodes, section)
            continue
        width = math.dist(coords[nodes[0]], coords[nodes[1]])
        ops.element("E_SFI_MVLEM_3D", tag, *nodes, 5,
                    "-thick", *([props["thickness"]] * 5), "-width", *([width / 5] * 5),
                    "-mat", *([3] * 5), "-CoR", value("element3d.CoR_default"), "-Density", 0.)
    springs = {}
    if representation == "BEAM":
        first_node, first_element = max(coords) + 1, len(panels) + 1
        for index, (source, row) in enumerate(plan.items()):
            if row["axis"] != 0:
                raise ValueError("The transferred W42 beam orientation requires an X-direction lintel.")
            top = [row[key] for key in ("left_top", "mid_top", "right_top")]
            bottom = [row[key] for key in ("left_bottom", "mid_bottom", "right_bottom")]
            node = first_node + 5 * index
            tags, _ = _case3_beam(ops, coords, top, bottom, props, node, first_element + 4 * index,
                                  research_tag_offset=index)
            ops.rigidLink("beam", node + 2, bottom[1])
            springs[source] = tags
    return springs


def _sample(ops, supports, roof, springs):
    gx, gy = uniform_acceleration(ops, (2, 3))
    ops.reactions("-dynamic")
    row = dict(time_s=ops.getTime(), ground_X_m_s2=gx, ground_Y_m_s2=gy)
    totals = [0.] * 6
    for tag in supports:
        x, y, z = ops.nodeCoord(tag)
        fx, fy, fz, mx, my, mz = ops.nodeReaction(tag)
        reactions = (fx, fy, fz, mx + y*fz - z*fy, my + z*fx - x*fz, mz + x*fy - y*fx)
        for i, reaction in enumerate(reactions):
            totals[i] += reaction
    row.update(zip(("base_FX_kN", "base_FY_kN", "base_FZ_kN", "base_MX_kNm", "base_MY_kNm", "base_MZ_kNm"),
                   totals, strict=True))
    for direction, i, inform in ((1, "X", gx), (2, "Y", gy)):
        row[f"roof_U{i}_m"] = sum(ops.nodeDisp(tag, direction) for tag in roof) / len(roof)
        row[f"roof_V{i}_m_s"] = sum(ops.nodeVel(tag, direction) for tag in roof) / len(roof)
        row[f"roof_relative_A{i}_m_s2"] = sum(ops.nodeAccel(tag, direction) for tag in roof) / len(roof)
        row[f"roof_A{i}_m_s2"] = row[f"roof_relative_A{i}_m_s2"] + inform
    if springs:
        force = [(abs(ops.eleForce(tag, 9)), obj, tag) for obj, tags in springs.items() for tag in tags]
        peak, obj, tag = max(force)
        row.update(max_hinge_force_kN=peak, governing_lintel_object=int(obj), governing_hinge_tag=tag)
    if not all(math.isfinite(x) for x in row.values()):
        raise FloatingPointError("The committed wall-core state contains a nonfinite recorded response.")
    return row



def _newmark_roof_row(row):
    # Adapt the core CSV's existing headings to the shared Newmark check.
    result = {"time_s": row["time_s"]}
    for axis in ("X", "Y"):
        result.update({
            f"ground_Accel{axis}_m_s2": row[f"ground_{axis}_m_s2"],
            f"roof_{axis}_m": row[f"roof_U{axis}_m"],
            f"roof_{axis}_velocity_m_s": row[f"roof_V{axis}_m_s"],
            f"roof_{axis}_relative_accel_m_s2": row[f"roof_relative_A{axis}_m_s2"],
            f"roof_{axis}_absolute_accel_m_s2": row[f"roof_A{axis}_m_s2"],
        })
    return result



def _intervals(duration, dt):
    # Include the final short interval when the chosen analysis grid does not
    # divide the registered record length. Keep the original nominal step.
    count = math.ceil(round(duration / dt, 10))
    rest = duration - (count - 1) * dt
    return (dt if i < count or math.isclose(rest, dt, abs_tol=1.e-12) else rest
            for i in range(1, count + 1))


def _committed_equilibrium_norm(ops):
    # printB recomputes the equation residual after material commit. The raw
    # equation vector mixes force and moment coordinates, as in NormUnbalance.
    residual = ops.printB("-ret")
    if len(residual) != ops.systemSize() or not all(map(math.isfinite, residual)):
        raise ValueError("OpenSees returned an invalid committed equation residual.")
    return math.hypot(*residual)


def _apply_inherent_damping(ops):
    """[REF L204 NIST GCR 17-917-46v3 §B.4.7] Optional sensitivity from the native gravity state."""
    eigenvalues = ops.eigen("-genBandArpack", 3)
    if len(eigenvalues) != 3 or not all(math.isfinite(x) and x > 0. for x in eigenvalues):
        raise ValueError("The core damping sensitivity requires three positive native eigenvalues after gravity.")
    period = 2. * math.pi / math.sqrt(min(eigenvalues))
    periods = [period * value(f"nist_rc_frame_example.rayleigh_period_{name}") for name in ("long", "short")]
    ratio = value("nist_rc_frame_example.rayleigh_ratio")
    alpha, beta = rayleigh_coefficients(ratio, *(2. * math.pi / t for t in periods))
    ops.rayleigh(alpha, 0., beta, 0.)
    return dict(method=DAMPING_SENSITIVITY, fundamental_period_s=period, target_damping_ratio=ratio,
                anchor_periods_s=periods, alpha_mass_per_s=alpha, beta_initial_stiffness_s=beta,
                source_doi="10.6028/NIST.GCR.17-917-46v3", source_locator="§B.4.7, printed p. B-18")


def _validate_screen(event, duration_s, publish):
    if event is not None and (duration_s != 5. or publish):
        raise ValueError("The registered screen is an unpublished five-second diagnostic only.")


def _screen_motion(case, event, orientation):
    """Read registered A/B files unchanged for the common 0–5 s diagnostic window.

    [REF docs/validation/20261207_STOREY3_NLTHA_SHORT_EARTHQUAKES.md]
    This bounded comparison cannot authorize a full record or reconcile its tail.
    """
    from components.nonlinear_time_history.soil_c_nltha_suite import EVENT_ORDER, register_rows
    from components.ui.opensees_studio_inputs import linked_gui_pairs
    from tools.verify_matched_waveforms import read_checked_matched

    if event not in EVENT_ORDER or orientation not in ("XY", "YX"):
        raise ValueError("Expected a registered Soil C event and an XY or YX orientation.")
    matches = [m for m in linked_gui_pairs(case) if m["pair_id"] == event.replace(" ", "-")]
    if len(matches) != 1:
        raise ValueError("Expected one source-linked pair for the requested event.")
    link, = matches
    register = register_rows()
    records, checks = [], []
    for axis, component in zip("xy", "AB", strict=True):
        entry = register[event, component]
        if link[axis + "_sha256"] != entry["matched_sha256"]:
            raise ValueError("Source link identity differs from the registered A/B pair.")
        check, values = read_checked_matched(Path(link[axis + "_path"]), entry)
        if check["status"] != "SOURCE_REGISTER_MATCH" or check["sha256"] != entry["matched_sha256"]:
            raise ValueError("Source identity or matched waveform metadata changed.")
        dt = check["dt_s"]
        # Retain the real sample beyond 5 s for Path interpolation at floating-point endpoints.
        count = math.ceil(5. / dt) + 2
        if len(values) < count or len(values) != check["samples"]:
            raise ValueError("Both raw sources must cover the window and the next interpolation point.")
        records.append(values[:count])
        checks.append(check)
    if checks[0]["dt_s"] != checks[1]["dt_s"]:
        raise ValueError("The two registered components have different time steps.")
    note = {"Gorkha": "322.940 s matched source. Original matching session remains unverified.",
            "Loma Prieta": "39.975/39.980 s endpoints outside the window. No tail correction applied."}
    info = dict(event=event, target_soil="C", source_sha256_A=checks[0]["sha256"],
                source_sha256_B=checks[1]["sha256"], source_sample_counts=[c["samples"] for c in checks],
                source_end_times_s=[c["end_time_s"] for c in checks], runtime_dt_s=checks[0]["dt_s"],
                runtime_duration_s=5., additional_spectral_scale=1., acceleration_source_units="g",
                opensees_path_unit_factor=GRAVITY_M_S2, full_record_approved=False,
                source_review=note.get(event, "Registered short diagnostic only."),
                seismomatch_source_scaling_logs_verified=False, path_sample_count=len(records[0]),
                applied_components="AB" if orientation == "XY" else "BA")
    return info, tuple(records if orientation == "XY" else reversed(records))


def _wall_gauges(ops, panels, coords):
    """Global bottom-edge nodal resisting forces in kN and vertical chord strains.

    [REF docs/source/components/nonlinear_time_history/core_wall_history.py.md]
    Use only the bottom row of shell forces, including both incident panels at shared nodes.
    """
    groups = {}
    for wall in ("405", "476", "479"):
        cells = [(tag, p["nodes"]) for tag, p in enumerate(panels, 1) if str(p["object"]) == wall]
        if not cells:
            raise ValueError(f"Missing wall {wall} in the diagnostic geometry.")
        low = min(coords[n][2] for _, nodes in cells for n in nodes)
        tags, edges = [], set()
        for tag, (a, b, c, d) in cells:
            if not math.isclose(coords[a][2], coords[b][2], abs_tol=1.e-8):
                raise ValueError("Expected horizontal shell bottom edges.")
            if math.isclose(coords[a][2], low, abs_tol=1.e-8):
                tags.append(tag)
            for i, j in ((a, d), (b, c)):
                dz = coords[j][2] - coords[i][2]
                if dz <= 0 or math.dist(coords[i][:2], coords[j][:2]) > 1.e-8:
                    raise ValueError("Expected upward vertical shell edges.")
                edges.add((i, j, dz))
        groups["wall_" + wall] = tags, edges

    def read():
        values = {}
        for key, (tags, edges) in groups.items():
            forces = [ops.eleForce(t) for t in tags]
            if any(len(f) != 24 or not all(map(math.isfinite, f)) for f in forces):
                raise ValueError("Invalid shell force vector.")
            for k, axis in enumerate("XYZ"):
                values[f"{key}_bottom_F{axis}_kN"] = math.fsum(f[k] + f[k+6] for f in forces)
            strain = [(ops.nodeDisp(j, 3) - ops.nodeDisp(i, 3)) / dz for i, j, dz in edges]
            if not all(map(math.isfinite, strain)):
                raise ValueError("Nonfinite vertical edge strain.")
            values[key + "_min_vertical_strain"] = min(strain)
            values[key + "_max_vertical_strain"] = max(strain)
        return values
    return read


def run(export, output, *, representation, orientation, dt=.01, publish=False, conforming=True,
        duration_s=DURATION_S, formulation="ESFI", damping_sensitivity=False, screen_event=None):
    """[REF docs/source/components/nonlinear_time_history/core_wall_history.py.md] Solve and archive one core case."""
    import openseespy.opensees as ops
    from components.nonlinear_time_history.runner_and_gui import (
        STRICT_CONVERGENCE_TOLERANCE, _advance_nonlinear_interval, _configure_nonlinear_transient,
        _rebuild_transient_after_rejection,
    )

    _validate_screen(screen_event, duration_s, publish)
    if screen_event is not None and (representation != "BEAM" or formulation != "LAYERED_DAMAGE"
                                     or not conforming or not damping_sensitivity):
        raise ValueError("Use the conforming layered beam core with damping sensitivity for the screen.")
    if representation not in OPTIONS or orientation not in ("XY", "YX") or dt not in (.01, .005, .0025):
        raise ValueError("Select a supported lintel case, Kobe orientation and analysis step.")
    if formulation not in FORMULATIONS:
        raise ValueError("Choose a supported nonlinear wall formulation.")
    layered = formulation == "LAYERED_DAMAGE"
    full_record = duration_s is None
    if not full_record and duration_s not in STATES_BY_DURATION:
        raise ValueError("Select a 3.5 or 5.0 second Kobe diagnostic or the full matched record.")
    case = load_case(export)
    out = require_unlinked_export_path(Path(output).absolute()).resolve()
    if out == case.root or case.root in out.parents:
        raise ValueError("Choose a working folder outside the source export.")
    geometry = _core_geometry(case.payload)
    source_wall_panels, source_wall_nodes = len(geometry[0]), len(geometry[1])
    mesh_repairs = {}
    if conforming:
        geometry, mesh_repairs = _conform_vertical_seams(geometry)
    panels, coords, plan, supports = geometry
    weights = _nodal_weights(panels)
    pair, records = (_motion(case, orientation) if screen_event is None else
                     _screen_motion(case, screen_event, orientation))
    if full_record:
        duration_s = pair["runtime_duration_s"]
    if dt > pair["runtime_dt_s"] or duration_s > pair["runtime_duration_s"]:
        raise ValueError("The registered input does not cover the chosen diagnostic grid.")
    peer = peer_single_source()
    top = max(xyz[2] for xyz in coords.values())
    roof = sorted(tag for tag, xyz in coords.items() if math.isclose(xyz[2], top))
    report = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  source_edb_sha256=case.source_edb_sha256, motion=pair, orientation=orientation,
                  representation=representation, dt_s=dt, requested_duration_s=duration_s, full_record=full_record,
                  source_wall_panels=source_wall_panels, source_wall_nodes=source_wall_nodes, story_count=25,
                  wall_panels=len(panels), wall_nodes=len(coords), wall_mesh_repairs=mesh_repairs,
                  wall_mesh="CONFORMING" if conforming else "SOURCE",
                  height_m=top - case.payload["base_z_m"], retained_physical_supports=supports,
                  lintel_openings=len(plan), beam_count=len(plan) if representation == "BEAM" else 0,
                  wall_formulation=FORMULATIONS[formulation], material_basis=peer["fsam_panels"]["citation"],
                  engineering_acceptance="NOT_VERIFIED",
                  damping_model=DAMPING_SENSITIVITY if damping_sensitivity else "No added viscous damping",
                  gravity_and_mass="wall self-weight with nodal mass W/g", status="RUNNING")
    if layered:
        report["layered_shell_basis"] = ("ShellMITC4, seven symmetric layers, PEER web concrete and steel, "
                                         "OpenSees default plastic-damage parameters")
    out.mkdir(parents=True, exist_ok=False)
    atomic_json(out / RECEIPT, report)
    started = monotonic()
    rows = []
    tolerance = STRICT_CONVERGENCE_TOLERANCE
    diagnostics = dict(convergence_tolerance=tolerance, newmark_reference_dt_s=dt,
                       report_recovery=True)
    max_newmark_error = None
    energy = None
    phase = "ASSEMBLY"
    ops.wipe()
    try:
        springs = _assemble(ops, geometry, weights, representation, peer, formulation=formulation)
        phase = "GRAVITY"
        report.update(native_solver_identity(ops))
        report["gravity"] = _gravity(ops, weights, {"pier_left": supports, "pier_right": []},
                                     min(tolerance, 1.e-9) if layered else tolerance,
                                     reequilibrate=layered)
        if damping_sensitivity:
            phase = "DAMPING"
            report["inherent_damping_sensitivity"] = _apply_inherent_damping(ops)
        if screen_event is not None:
            from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder
            from components.nonlinear_time_history.pilot_recording import checked_path_pair
            check_input = checked_path_pair(ops, (2, 3), records, dt=pair["runtime_dt_s"],
                                            factor=pair["opensees_path_unit_factor"])
            gauges = _wall_gauges(ops, panels, coords)
            damping = report["inherent_damping_sensitivity"]
            energy = EnergyBalanceRecorder(
                ops, structural_tags=ops.getEleTags(), append_only_history=True,
                ground_accel={1: lambda t: ops.getLoadFactor(2), 2: lambda t: ops.getLoadFactor(3)},
                alpha_m=damping["alpha_mass_per_s"], beta_k=damping["beta_initial_stiffness_s"],
                stiffness_basis="initial")
            report.update(phase="TRANSIENT", scope="ISOLATED_CORE_FIVE_SECOND_SCREEN")
            atomic_json(out / RECEIPT, report)
        else:
            for dof, samples in enumerate(records, 1):
                tag = dof + 1
                ops.timeSeries("Path", tag, "-dt", pair["runtime_dt_s"], "-values", *samples,
                               "-factor", pair["opensees_path_unit_factor"], "-useLast")
                ops.pattern("UniformExcitation", tag, dof, "-accel", tag)
        _configure_nonlinear_transient(ops, tolerance=tolerance, linear_solver="UmfPack")
        phase = "TRANSIENT"

        def record():
            nonlocal max_newmark_error
            row = _sample(ops, supports, roof, springs)
            row["committed_equation_residual_norm"] = _committed_equilibrium_norm(ops) if rows else None
            if rows:
                # A restored clock and rc=0 cannot certify a recovered state.
                # [REF OpenSees Newmark, average acceleration kinematic equations]
                try:
                    check = _check_newmark(
                        [_newmark_roof_row(rows[-1]), _newmark_roof_row(row)], ("roof_X", "roof_Y"))
                except ValueError:
                    report["kinematically_rejected_sample"] = row
                    raise
                error = check["max_displacement_mismatch_m"]
                max_newmark_error = max(max_newmark_error or 0., error)
            if screen_event is not None:
                if rows:
                    check_input(row["time_s"])
                row.update(gauges())
                for i, tag in enumerate(springs["474"], 1):
                    row[f"lintel_474_spring_{i}_FZ_kN"] = ops.eleForce(tag, 9)
                if not all(math.isfinite(v) for v in row.values() if v is not None):
                    raise ValueError("Nonfinite committed core measurement.")
                if rows:
                    energy.step(row["time_s"])
                else:
                    energy.start()
                if not all(map(math.isfinite, energy.rows[-1].values())):
                    raise ValueError("Nonfinite core energy.")
            rows.append(row)
            if screen_event is not None and (len(rows) == 2 or len(rows) % 10 == 0):
                atomic_json(out / "Core_Latest.json", dict(sample=row, energy=energy.rows[-1],
                            elapsed_s=monotonic()-started, retries=diagnostics.get("failed_attempts", 0)))

        def rebuild_transient():
            _rebuild_transient_after_rejection(ops, diagnostics, tolerance=tolerance, linear_solver="UmfPack")

        record()
        rebuild = rebuild_transient if representation == "BEAM" else None
        for index, interval in enumerate(_intervals(duration_s, dt), 1):
            _advance_nonlinear_interval(ops, interval, on_accept=record, diagnostics=diagnostics, on_reject=rebuild)
            if index % 25 == 0:
                atomic_json(out / PROGRESS, dict(status="RUNNING", requested_duration_s=duration_s,
                                                 reached_time_s=rows[-1]["time_s"], accepted_steps=len(rows)-1,
                                                 wall_time_s=monotonic()-started,
                                                 failed_attempts=diagnostics.get("failed_attempts", 0)))
                print(f"{representation} {orientation}  t={rows[-1]['time_s']:.3f} s  wall={monotonic()-started:.1f} s",
                      flush=True)
        if not math.isclose(rows[-1]["time_s"], duration_s, rel_tol=0., abs_tol=1.e-8):
            raise RuntimeError(f"The native solver did not reach {duration_s:.2f} s.")
        report["status"] = "COMPLETE_CORE_DIAGNOSTIC"
    except Exception as error:
        report.update(status="INCOMPLETE_CORE_DIAGNOSTIC", error=f"{type(error).__name__}: {error}")
    finally:
        ops.wipe()
        report.update(phase=phase, accepted_steps=max(len(rows) - 1, 0),
                      reached_time_s=rows[-1]["time_s"] if rows else 0.,
                      wall_time_s=monotonic() - started, solver_diagnostics=diagnostics,
                      max_checked_newmark_roof_displacement_mismatch_m=max_newmark_error)
        if energy is not None and energy.rows:
            report["energy_check"] = energy.write(out)
        measured = [row for row in rows if row["committed_equation_residual_norm"] is not None]
        peak = max(measured, key=lambda row: row["committed_equation_residual_norm"], default=None)
        if peak is not None:
            report["maximum_committed_equation_residual_norm"] = peak["committed_equation_residual_norm"]
            report["maximum_committed_residual_time_s"] = peak["time_s"]
        atomic_json(out / RECEIPT, report)
        atomic_json(out / PROGRESS, {key: report[key] for key in (
            "status", "requested_duration_s", "reached_time_s", "accepted_steps", "wall_time_s")})
        if rows:
            write_table(out / HISTORY, rows, columns=tuple(rows[0]))
    metrics = {key: report[key] for key in ("representation", "orientation", "dt_s", "requested_duration_s", "wall_mesh", "status", "phase",
                                            "reached_time_s", "accepted_steps", "wall_time_s")}
    metrics["wall_formulation"] = report["wall_formulation"]
    metrics["damping_model"] = report["damping_model"]
    metrics["failed_attempts"] = diagnostics.get("failed_attempts", 0)
    metrics["maximum_committed_equation_residual_norm"] = report.get("maximum_committed_equation_residual_norm")
    metrics["maximum_committed_residual_time_s"] = report.get("maximum_committed_residual_time_s")
    for key in ("roof_UX_m", "roof_UY_m", "base_FX_kN", "base_FY_kN", "base_FZ_kN",
                "base_MX_kNm", "base_MY_kNm", "base_MZ_kNm", "max_hinge_force_kN"):
        metrics[f"peak_abs_{key}"] = max((abs(row[key]) for row in rows if key in row), default=None)
    for axis in "XYZ":
        key = f"base_M{axis}_kNm"
        metrics[f"peak_abs_increment_{key}"] = max((abs(row[key] - rows[0][key]) for row in rows), default=None)
    write_table(out / METRICS, [metrics], columns=tuple(metrics))
    if publish:
        current = load_case(case.root)
        keys = ("model_sha256", "config_sha256", "source_edb_sha256")
        if any(getattr(current, key) != report[key] for key in keys):
            raise ValueError("The selected source changed during the diagnostic.")
        paths = [out / name for name in (METRICS, HISTORY, RECEIPT) if (out / name).is_file()]
        case_id = f"KOBE_FULL_CORE_{representation}_{orientation}_{duration_s:g}S_{dt:g}"
        if conforming:
            case_id += "_CONFORMING"
        if representation == "BEAM":
            mesh_label = "CONFORMING" if conforming else "SOURCE"
            case_id = f"KOBE_BEAM_{orientation}_{duration_s:g}S_{dt:g}_{mesh_label}_RETRY"
        if layered:
            mesh_label = "CONFORMING" if conforming else "SOURCE"
            case_id = f"KOBE_LAYERED_{representation}_{orientation}_{duration_s:g}S_{dt:g}_{mesh_label}"
        if damping_sensitivity:
            case_id += "_RAYLEIGH_SENSITIVITY"
        saved = record_gui_analysis_outputs(
            case.root, "NLTHA", case_id,
            FULL_RECORD_STATE if full_record else STATES_BY_DURATION[duration_s],
            model_sha256=case.model_sha256, files=paths, snapshot=True,
            status="COMPLETED_SOLVER_ONLY" if report["status"] == "COMPLETE_CORE_DIAGNOSTIC" else "INCOMPLETE")
        print(f"Saved {saved}", flush=True)
    return report


def main():
    """[REF docs/source/components/nonlinear_time_history/core_wall_history.py.md] Run the core diagnostic CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--representation", choices=OPTIONS, default="BEAM")
    parser.add_argument("--orientation", choices=("XY", "YX"), default="XY")
    parser.add_argument("--dt", type=float, default=.01)
    duration = parser.add_mutually_exclusive_group()
    duration.add_argument("--seconds", type=float, choices=tuple(STATES_BY_DURATION), default=DURATION_S)
    duration.add_argument("--full-record", action="store_true", help="Use the duration of the registered Kobe pair.")
    parser.add_argument("--wall-formulation", choices=tuple(FORMULATIONS), default="ESFI")
    parser.add_argument("--damping-sensitivity", action="store_true", help=DAMPING_SENSITIVITY)
    parser.add_argument("--screen-event", help="Registered Soil C event for the independent 5 s layered core screen.")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--source-mesh", action="store_true", help="Replay the original nonconforming wall mesh.")
    args = parser.parse_args()
    report = run(args.export, args.output, representation=args.representation,
                 orientation=args.orientation, dt=args.dt, publish=args.publish, conforming=not args.source_mesh,
                 duration_s=None if args.full_record else args.seconds, formulation=args.wall_formulation,
                 damping_sensitivity=args.damping_sensitivity, screen_event=args.screen_event)
    print(report["status"], report["reached_time_s"], report.get("error", ""), flush=True)
    return 0 if report["status"] == "COMPLETE_CORE_DIAGNOSTIC" else 1


if __name__ == "__main__":
    raise SystemExit(main())
