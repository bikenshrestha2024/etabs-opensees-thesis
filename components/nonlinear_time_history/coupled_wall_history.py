"""Transient comparison of the source W42 piers with two lintel representations.

[REF docs/source/components/nonlinear_time_history/coupled_wall_history.py.md]
[REF R01 Kolozvari, Orakcal and Wallace (2015), PEER 2015/12, Appendix B.3]
[REF L007 Kolozvari, Lopez & Massone (2023), doi:10.1016/j.engstruct.2023.116700]
[REF L189 Lee (2022), section 2.6, tables 2-17 and 2-19]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs, write_table
from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history.coupling_beam_probe import _case3_beam, _case3_strip, _trial_wall_material
from components.nonlinear_time_history.material_source_sets import peer_single_source
from components.nonlinear_time_history.soil_c_nltha_suite import register_rows, verify_runner_pair
from components.sections.verified_source_values import value
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import linked_gui_pairs
from tools.verify_matched_waveforms import read_checked_matched

ACTION = "W42_WALL_HISTORY"
LABEL = "W42 coupled-wall time history"
STATE = "W42_ISOLATED_WALL_DIAGNOSTIC"
RECEIPT = "W42_Wall_Diagnostic.json"
METRICS = "W42_Wall_Metrics.csv"
HISTORY = "W42_Wall_History.csv"
OPTIONS = ("PANEL", "BEAM")


def _publish(case, out, representation, orientation, duration, step):
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    names = (METRICS, HISTORY, RECEIPT)
    case_id = f"KOBE_W42_{representation}_{orientation}_{duration:g}S"
    if step != .005:
        case_id += f"_DT_{step:g}S"
    paths = [out / name for name in names]
    digests = {path.name: sha256_file(path) for path in paths}
    for saved in matching_saved_runs(case):
        if saved["state"] == STATE and saved["case_id"] == case_id:
            artifacts = {path.name: sha256_file(path) for path in native_run_artifacts(case, saved)
                         if path.name in names}
            if artifacts == digests:
                return Path(saved["run"])
    return record_gui_analysis_outputs(case.root, "NLTHA", case_id, STATE, model_sha256=case.model_sha256,
                                       status="COMPLETED_SOLVER_ONLY", files=paths, snapshot=True)


def _nodal_weights(panels):
    weights = defaultdict(float)
    for panel in panels:
        prop = panel["properties"]
        weight = panel["area"] * prop["thickness"] * prop["weight"]
        if not math.isfinite(weight) or weight <= 0 or len(set(panel["nodes"])) != 4:
            raise ValueError("Expected a positive source wall weight and four distinct panel nodes.")
        for node in panel["nodes"]:
            weights[node] += weight / 4
    return dict(weights)


def _motion(case, orientation):
    link = next((row for row in linked_gui_pairs(case) if row["pair_id"] == "Kobe"), None)
    if link is None:
        raise ValueError("Link the registered Soil C motion pairs to this export to run the Kobe check.")
    paths = [Path(link[name]) for name in ("x_path", "y_path")]
    pair = verify_runner_pair(*paths, registered_event="Kobe")
    register = register_rows()
    values = [read_checked_matched(path, register["Kobe", name]) for path, name in zip(paths, "AB", strict=True)]
    for (check, _), name in zip(values, "AB", strict=True):
        if check["status"] != "SOURCE_REGISTER_MATCH" or check["sha256"] != pair[f"source_sha256_{name}"]:
            raise ValueError("A registered waveform changed after its identity was checked.")
    return pair, tuple(values[i][1] for i in ((0, 1) if orientation == "XY" else (1, 0)))


def _material(properties, peer):
    web = peer["fsam_panels"]["web"]
    return dict(wall_concrete=peer["wall_concrete"], wall_steel=peer["wall_steel"], fsam=peer["fsam"],
                wall_regions=[dict(property=properties["property"], reinforcement=dict(
                    fsam_rouX_horizontal=web["rho_x"], fsam_rouY_vertical=web["rho_y"]))])


def _assemble(ops, geometry, weights, peer, representation):
    coords, lintel, _, piers, cuts, top, bottom = geometry
    panels = piers["pier_left"] + piers["pier_right"] + lintel
    properties = lintel[0]["properties"]
    if any(panel["properties"] != properties for panel in panels):
        raise ValueError("The two piers and lintel need the same source wall section for this probe.")
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for node, weight in sorted(weights.items()):
        ops.node(node, *coords[node])
        mass = weight / GRAVITY_M_S2
        ops.mass(node, mass, mass, mass, 0., 0., 0.)
    for node in cuts["pier_left"] + cuts["pier_right"]:
        ops.fix(node, 1, 1, 1, 1, 1, 1)
    _trial_wall_material(ops, _material(properties, peer), properties["property"])
    wall_panels = panels if representation == "PANEL" else panels[:-len(lintel)]
    fibers = 5
    for tag, panel in enumerate(wall_panels, 1):
        nodes = panel["nodes"]
        width = math.dist(coords[nodes[0]], coords[nodes[1]])
        ops.element("E_SFI_MVLEM_3D", tag, *nodes, fibers,
                    "-thick", *([properties["thickness"]] * fibers),
                    "-width", *([width / fibers] * fibers), "-mat", *([3] * fibers),
                    "-CoR", value("element3d.CoR_default"), "-Density", 0.)
    if representation == "PANEL":
        return (), tuple(range(len(wall_panels) - len(lintel) + 1, len(wall_panels) + 1)), None
    first_node = max(weights) + 1
    springs, stiffness = _case3_beam(ops, coords, top, bottom, properties, first_node, len(wall_panels) + 1)
    # Preserve the lower midspan source node and its mass in the beam model.
    ops.rigidLink("beam", first_node + 2, bottom[1])
    return springs, (), stiffness


def _gravity(ops, weights, cuts, tolerance, *, reequilibrate=False):
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for node, weight in sorted(weights.items()):
        ops.load(node, 0., 0., -weight, 0., 0., 0.)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", tolerance, 40)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", .1)
    ops.analysis("Static")
    for step in range(1, 11):
        if ops.analyze(1) != 0:
            raise RuntimeError(f"Isolated wall self-weight failed at increment {step}.")
    applied = sum(weights.values())
    supports = cuts["pier_left"] + cuts["pier_right"]
    for correction in range(9 if reequilibrate else 1):
        if correction:
            # Re-establish equilibrium after material commit at the same gravity multiplier.
            ops.integrator("LoadControl", 0.)
            if ops.analyze(1) != 0 or not math.isclose(ops.getTime(), 1.):
                raise RuntimeError("The unchanged-load gravity correction failed.")
        ops.reactions()
        reacted = sum(ops.nodeReaction(node, 3) for node in supports)
        if math.isclose(applied, reacted, abs_tol=1.e-3):
            ops.loadConst("-time", 0.)
            result = dict(applied_kN=applied, reacted_kN=reacted, closure_kN=reacted - applied)
            if reequilibrate:
                result["zero_increment_equilibration_steps"] = correction
            return result
    raise RuntimeError(f"Wall self-weight reaction balance failed: {reacted:.6f} vs {applied:.6f} kN.")


def _history_row(ops, geometry, springs, lintels, records, source_dt):
    coords, panel_lintels, _, _, cuts, top, _ = geometry
    time = float(ops.getTime())
    tick = min(time / source_dt, len(records[0]) - 1)
    i = int(tick)
    after = min(i + 1, len(records[0]) - 1)
    gx, gy = ((samples[i] + (samples[after] - samples[i]) * (tick - i)) * GRAVITY_M_S2 for samples in records)
    ops.reactions()
    row = dict(time_s=time, ground_X_m_s2=gx, ground_Y_m_s2=gy)
    for side, roof in (("left", top[0]), ("right", top[-1])):
        for axis, direction, gd in ((1, "X", gx), (2, "Y", gy)):
            row[f"pier_{side}_top_U{direction}_m"] = ops.nodeDisp(roof, axis)
            row[f"pier_{side}_top_absolute_A{direction}_m_s2"] = ops.nodeAccel(roof, axis) + gd
        for axis, direction in ((1, "X"), (2, "Y"), (3, "Z")):
            row[f"pier_{side}_cut_F{direction}_kN"] = sum(
                ops.nodeReaction(node, axis) for node in cuts[f"pier_{side}"])
    for index, tag in enumerate(springs, 1):
        row[f"hinge_{index}_slip_m"] = ops.eleResponse(tag, "deformation")[0]
        row[f"hinge_{index}_Fz_J_kN"] = ops.eleForce(tag, 9)
    if lintels:
        for side, end in (("left", top[0]), ("right", top[-1])):
            row[f"lintel_{side}_Fz_kN"] = sum(
                ops.eleForce(tag, 6 * k + 3)
                for tag, panel in zip(lintels, panel_lintels, strict=True)
                for k, node in enumerate(panel["nodes"])
                if coords[node][0] == coords[end][0])
    if not all(math.isfinite(x) for x in row.values()):
        raise FloatingPointError("The committed wall history contains a nonfinite response.")
    return row


def run(export, output, *, representation, orientation, duration=None, dt=None, publish=False, check_only=False):
    """Run a fresh-domain local wall trial, retaining accepted states on failure.

    [REF docs/source/components/nonlinear_time_history/coupled_wall_history.py.md]
    """
    from components.nonlinear_time_history.runner_and_gui import (
        STRICT_CONVERGENCE_TOLERANCE, _advance_nonlinear_interval, _configure_nonlinear_transient,
    )

    case = load_case(export)
    if representation not in OPTIONS or orientation not in ("XY", "YX"):
        raise ValueError("Expected PANEL or BEAM and a registered XY or YX orientation.")
    out = require_unlinked_export_path(Path(output).absolute()).resolve()
    if out == case.root or case.root in out.parents:
        raise ValueError("Select a new working folder outside the source export.")
    geometry = _case3_strip(case.payload)
    _, lintel, _, piers, cuts, top, bottom = geometry
    weights = _nodal_weights(piers["pier_left"] + piers["pier_right"] + lintel)
    peer = peer_single_source()
    pair, records = _motion(case, orientation)
    end = pair["runtime_duration_s"] if duration is None else float(duration)
    step = pair["runtime_dt_s"] if dt is None else float(dt)
    if (not (0 < end <= pair["runtime_duration_s"] and 0 < step <= pair["runtime_dt_s"])
            or not math.isclose(end, round(end / step) * step, abs_tol=1.e-9, rel_tol=0.)):
        raise ValueError("Use a positive duration on the analysis grid within the registered record.")
    report = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  source_edb_sha256=case.source_edb_sha256, motion=pair, orientation=orientation,
                  representation=representation, requested_duration_s=end, dt_s=step,
                  source_areas={name: sorted({p["object"] for p in panels}) for name, panels in
                                {**piers, "lintel": lintel}.items()},
                  source_nodes={node: geometry[0][node] for node in weights},
                  lintel_top_nodes=top, lintel_bottom_nodes=bottom,
                  local_cut_nodes={side: cuts[side] for side in piers},
                  nodal_self_weight_kN=weights, material_basis=peer["fsam_panels"]["citation"],
                  status="INPUTS_CHECKED", engineering_acceptance="NOT_VERIFIED")
    out.mkdir(parents=True, exist_ok=False)
    atomic_json(out / RECEIPT, report)
    if check_only:
        return report
    import openseespy.opensees as ops

    rows = []
    tolerance = STRICT_CONVERGENCE_TOLERANCE
    diagnostics = dict(convergence_tolerance=tolerance, newmark_reference_dt_s=step)
    ops.wipe()
    try:
        springs, lintels, stiffness = _assemble(ops, geometry, weights, peer, representation)
        report.update(native_solver=ops.version(), gravity=_gravity(ops, weights, cuts, tolerance),
                      beam_flexure_Ig_factor=stiffness)
        for dof, values in enumerate(records, 1):
            tag = dof + 1
            ops.timeSeries("Path", tag, "-dt", pair["runtime_dt_s"], "-values", *values,
                           "-factor", pair["opensees_path_unit_factor"], "-useLast")
            ops.pattern("UniformExcitation", tag, dof, "-accel", tag)
        _configure_nonlinear_transient(ops, tolerance=tolerance, linear_solver="UmfPack")

        def sample():
            rows.append(_history_row(ops, geometry, springs, lintels, records, pair["runtime_dt_s"]))

        sample()
        for _ in range(round(end / step)):
            _advance_nonlinear_interval(ops, step, on_accept=sample, diagnostics=diagnostics)
        if not math.isclose(rows[-1]["time_s"], end, abs_tol=1.e-8, rel_tol=0.):
            raise RuntimeError("The native solver did not reach the requested diagnostic endpoint.")
        report["status"] = "COMPLETE_WALL_DIAGNOSTIC"
    except BaseException as error:
        report.update(status="INCOMPLETE_WALL_DIAGNOSTIC", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        ops.wipe()
        report.update(accepted_steps=max(len(rows) - 1, 0),
                      reached_time_s=rows[-1]["time_s"] if rows else 0., solver_diagnostics=diagnostics)
        if rows:
            write_table(out / HISTORY, rows, columns=tuple(rows[0]))
        atomic_json(out / RECEIPT, report)
    metrics = dict(orientation=orientation, representation=representation, reached_time_s=rows[-1]["time_s"],
                   failed_attempts=diagnostics.get("failed_attempts", 0), accepted_steps=len(rows) - 1,
                   **{f"peak_abs_{key}": max(abs(row[key]) for row in rows) for key in rows[0]
                      if key.startswith(("pier_", "hinge_", "lintel_"))})
    write_table(out / METRICS, [metrics], columns=tuple(metrics))
    if publish:
        current = load_case(case.root)
        if (current.model_sha256, current.config_sha256, current.source_edb_sha256) != (
                case.model_sha256, case.config_sha256, case.source_edb_sha256):
            raise ValueError("The selected export changed during the diagnostic.")
        saved = _publish(case, out, representation, orientation, end, step)
        print(f"Saved {saved}", flush=True)
    return report


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/coupled_wall_history.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--representation", choices=OPTIONS, required=True)
    parser.add_argument("--orientation", choices=("XY", "YX"), required=True)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--dt", type=float)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    result = run(args.export, args.output, representation=args.representation, orientation=args.orientation,
                 duration=args.seconds, dt=args.dt, publish=args.publish, check_only=args.check_only)
    print(result["status"], result.get("reached_time_s"), flush=True)


if __name__ == "__main__":
    main()
