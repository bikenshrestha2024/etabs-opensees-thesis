"""Native 3D trial of the Taylor Maxwell devices in an elastic building.

[REF docs/source/components/nonlinear_time_history/taylor_native_research.py.md]
"""

import argparse
import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path

from components.gravity.solver_stack import run_gravity_stage
from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model.assembly import build_complete_model
from components.model.load_case_purpose import require_seismic_build_report
from components.model.support_case_contract import require_runtime_support_case
from components.nonlinear_time_history.device_recording import prepare_device_sampler
from components.nonlinear_time_history.soil_c_nltha_suite import register_rows, verify_runner_pair
from components.nonlinear_time_history.source_model_handoff import (
    source_file_fingerprints, stage_existing_model_sources,
)
from components.nonlinear_time_history.taylor_case import BOOK, OVERRIDES, REVIEW, _parameters, _resolve, demand_rows
from components.sections.devices import add_fvd_link, define_fvd_material
from components.ui.opensees_studio_case import load_case
from tools.verify_matched_waveforms import read_checked_matched


def _trial_inputs(source, workbook, component_a, component_b, duration, orientation):
    case = load_case(source)
    plan = _resolve(case.root, workbook, "nominal")
    fingerprints = source_file_fingerprints(case.root)
    if any(name in fingerprints for name in (BOOK, REVIEW, OVERRIDES)):
        raise ValueError("Select the clean conversion as the native trial source.")
    if (fingerprints.get(case.model_path.name) != case.model_sha256
            or fingerprints.get(case.config_path.name) != case.config_sha256
            or any(fingerprints.get(name) != digest for name, digest in plan["source_sha256"].items())):
        raise ValueError("Taylor trial source changed during preflight.")
    plan["source_sha256"] = fingerprints
    pair, values, steps = _trial_motion(component_a, component_b, duration, orientation)
    return case, plan, pair, values, steps


def _trial_motion(component_a, component_b, duration, orientation):
    pair = verify_runner_pair(component_a, component_b)
    dt = pair["runtime_dt_s"]
    if duration is None:
        duration = pair["runtime_duration_s"]
    steps = round(duration / dt)
    if not (steps > 0 and duration <= pair["runtime_duration_s"] and math.isclose(steps * dt, duration)):
        raise ValueError("Select a positive, sample-aligned duration within the registered pair.")
    records = register_rows()
    values = []
    for component, path in (("A", component_a), ("B", component_b)):
        evidence, acceleration = read_checked_matched(path, records[pair["event"], component])
        if evidence["status"] != "SOURCE_REGISTER_MATCH":
            raise ValueError("Waveform changed during native trial intake.")
        values.append(acceleration[:steps + 1])
    if orientation == "YX":
        values.reverse()
    elif orientation != "XY":
        raise ValueError("Choose XY or YX.")
    return pair, values, steps


def _attach_devices(ops, plan, *, expected_count=40):
    result = []
    for link in plan["links"]:
        tag = link["tag"]
        if list(ops.eleNodes(tag)) != link["nodes"]:
            raise ValueError(f"Native brace endpoints differ for Taylor link {tag}.")
        result.append(dict(tag=tag, kind="FVD", source_frame=link["source_frame"],
                           node_i=link["nodes"][0], node_j=link["nodes"][1],
                           parameters=_parameters(plan, link)))
    if len(result) != expected_count or len({r["tag"] for r in result}) != expected_count:
        raise ValueError(f"The native trial requires {expected_count} unique Taylor links.")
    for d in result:
        tag = d["tag"]
        ops.remove("element", tag)
        define_fvd_material(ops, material_tag=900000 + tag, **d["parameters"])
        add_fvd_link(ops, element_tag=tag, i_node=d["node_i"],
                     j_node=d["node_j"], material_tag=900000 + tag)
    return result


def _layout_device_plan(case, reference_case, reference_plan, *, damped, levels):
    """Bind retained workbook locations to a derived layout by frame identity and end geometry."""
    frames = {}
    for tag, frame in enumerate(case.payload["frames"], 100001):
        if frame.get("hinged_brace"):
            key = (str(frame["object"]), tuple(frame["nodes"]))
            if key in frames:
                raise ValueError(f"More than one native brace represents {key}.")
            frames[key] = tag
    links, missing = [], []
    if damped:
        for link in reference_plan["links"]:
            if link["level"] not in levels:
                continue
            nodes = tuple(link["nodes"])
            tag = frames.get((str(link["source_frame"]), nodes))
            if tag is None:
                missing.append(link)
                continue
            if any(case.payload["nodes"][str(node)] != reference_case.payload["nodes"][str(node)] for node in nodes):
                raise ValueError(f"Taylor device geometry changed at source frame {link['source_frame']}.")
            links.append({**link, "tag": tag, "solver_tag": tag})
    return {**reference_plan, "links": links, "unmatched_layout_links": missing,
            "source_sha256": source_file_fingerprints(case.root)}


def _write_csv(path, rows):
    if rows:
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


def _build_trial_domain(case, plan, isolated, *, rc_coupling=None):
    if not isolated.exists():
        stage_existing_model_sources(case.root, isolated, expected_fingerprints=plan["source_sha256"])
    elif source_file_fingerprints(isolated) != plan["source_sha256"]:
        raise ValueError("The staged pilot source changed. Use a new result folder.")
    # The settings belong to this CLI process and apply only to the fresh local domain.
    prior = dict(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32",
                 OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED", OPENSEES_GRAVITY_GUI_MODE="")
    if rc_coupling:
        source = require_unlinked_export_path(Path(rc_coupling["input_file"]))
        snapshot = source.read_bytes()
        if sha256(snapshot).hexdigest() != rc_coupling["sha256"]:
            raise ValueError("The checked coupling-beam demand file changed.")
        demand = isolated / "ETABS_Research_Hinge_Inputs.json"
        demand.write_bytes(snapshot)
        prior.update(OPENSEES_LINTEL_BEAM_HINGE="TBI", OPENSEES_LINTEL_ELASTIC_FACTOR="",
                     OPENSEES_LINTEL_DEMAND_JSON=str(demand),
                     OPENSEES_RESEARCH_MATERIAL_BASIS="PUBLISHED_REFERENCE",
                     OPENSEES_RESEARCH_MATERIAL_OVERRIDES=json.dumps(rc_coupling["material_overrides"]),
                     OPENSEES_RESEARCH_FRAME_DETAILING_TRIAL="")
        if trial := rc_coupling.get("frame_detailing_trial"):
            from components.sections.column_confinement_option import ENV_CORE_MODEL, ENV_ECU_COEFFICIENT, ENV_MODE

            prior.update({
                ENV_MODE: trial["column_core"]["mode"],
                ENV_CORE_MODEL: trial["column_core"]["core_model"],
                ENV_ECU_COEFFICIENT: str(trial["column_core"]["ecu_coefficient"]),
                "OPENSEES_RESEARCH_FRAME_DETAILING_TRIAL": json.dumps(trial),
            })
    saved = {key: os.environ.get(key) for key in prior}
    try:
        os.environ.update(prior)
        report = build_complete_model(
            isolated, mode="nonlinear" if rc_coupling else "elastic", preload=False, limit_state="ULS",
            research_profile="LITERATURE_BUILDING_NL_V161" if rc_coupling else None,
            **({"lintel_top_edge_fractions": rc_coupling["top_edge_transfer"]["fractions"]}
               if rc_coupling and "top_edge_transfer" in rc_coupling else {}),
            **({"wall_corner_transfer": rc_coupling["wall_corner_transfer"]}
               if rc_coupling and "wall_corner_transfer" in rc_coupling else {}))
        if rc_coupling and len(report.get("lintel_hinge_tags", {})) != rc_coupling["hinges"]:
            raise ValueError("The nonlinear assembly did not produce the checked coupling-beam inventory.")
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    require_seismic_build_report(report)
    support = require_runtime_support_case("PHYSICAL_32", report)
    return report, support


def _native_trial(ops, case, plan, pair, values, steps, out, summary):
    report, support = _build_trial_domain(case, plan, out / "model")
    before = set(ops.getEleTags())
    devices = _attach_devices(ops, plan)
    if set(ops.getEleTags()) != before:
        raise ValueError("The native device substitution changed the element tag inventory.")
    summary.update(status="RUNNING_NATIVE_RESEARCH_PREFIX", stiffness_basis=report["stiffness_basis"], support=support,
                   device_count=len(devices), opensees_version=ops.version())
    atomic_json(out / "Native_Trial_Summary.json", summary)
    print("Installed 40 active Maxwell links in the native domain. Solving gravity.", flush=True)
    gravity = run_gravity_stage(ops, report["gravity_base_support_tags"], report["applied_vertical_load_kN"],
                                model_nodes=ops.getNodeTags(), nsteps=5, system="UmfPack",
                                diagnostic_path=out / "Gravity_Failure.json")
    atomic_json(out / "Gravity.json", gravity)
    print("Gravity frozen. Starting accepted-step native device recording.", flush=True)
    ops.wipeAnalysis()
    dt = pair["runtime_dt_s"]
    for axis, record in enumerate(values, 1):
        tag = 31000 + axis
        ops.timeSeries("Path", tag, "-dt", dt, "-values", *record, "-factor", pair["opensees_path_unit_factor"])
        ops.pattern("UniformExcitation", tag, axis, "-accel", tag)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-8, 25)
    ops.algorithm("Newton")
    ops.integrator("Newmark", .5, .25)
    ops.analysis("Transient")
    sample = [prepare_device_sampler(ops, d, case.payload["nodes"]) for d in devices]
    initial = [read() for read in sample]
    baseline = {d["element_tag"]: d["signed_force_kN"] for d in initial}
    observed = list(initial)
    for n in range(steps):
        rc = ops.analyze(1, dt)
        if rc or not math.isclose(ops.getTime(), (n + 1) * dt, abs_tol=1e-8):
            _write_csv(out / "Native_Device_History.csv", observed)
            raise RuntimeError(f"Native trial stopped at {n * dt:g} s. OpenSees returned {rc}.")
        observed.extend(read() for read in sample)
        summary.update(accepted_steps=n + 1, reached_time_s=ops.getTime())
        if n % 10 == 0 or n + 1 == steps:
            atomic_json(out / "Native_Trial_Summary.json", summary)
            print(f"Native trial {n + 1}/{steps} steps, t={ops.getTime():g} s.", flush=True)
    _write_csv(out / "Native_Device_History.csv", observed)
    results = demand_rows(plan, observed, baseline)
    _write_csv(out / "Native_Link_Demands.csv", results)
    responding = len({
        row["element_tag"] for row in observed
        if row["signed_force_kN"] != baseline[row["element_tag"]]
    })
    if responding != 40:
        raise ValueError(f"Expected 40 nonzero native device forces, observed {responding}.")
    summary.update(status="COMPLETED_NATIVE_RESEARCH_PREFIX", devices_with_force=responding,
                   max_force_kN=max(row["peak_group_force_kN"] for row in results))


def main(argv=None):
    """Run a bounded native Taylor diagnostic in a disposable model domain.

    [REF docs/source/components/nonlinear_time_history/taylor_native_research.py.md]
    """
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("workbook", type=Path)
    p.add_argument("component_a", type=Path)
    p.add_argument("component_b", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--orientation", choices=("XY", "YX"), required=True)
    p.add_argument("--duration-s", type=float, required=True)
    p.add_argument("--check-only", action="store_true")
    args = p.parse_args(argv)
    if not math.isfinite(args.duration_s) or not 0 < args.duration_s <= 1:
        p.error("--duration-s must be a positive diagnostic prefix of at most 1 s.")
    case, plan, pair, values, steps = _trial_inputs(
        args.source, args.workbook, args.component_a, args.component_b, args.duration_s, args.orientation)
    summary = dict(status="NATIVE_PREFIX_PREFLIGHT", orientation=args.orientation,
                   duration_s=args.duration_s, prescribed_steps=steps, accepted_steps=0,
                   research_scope="Elastic 3D structure with active nonlinear Maxwell devices",
                   structural_acceptance="NOT_VERIFIED", structural_proportional_damping=False,
                   signed_initial_earthquake_pdelta="NOT_RUN", source_edb_sha256=case.source_edb_sha256,
                   model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                   workbook_sha256=plan["workbook_sha256"], source_sha256=plan["source_sha256"],
                   bound="nominal", motion=pair)
    if args.check_only:
        print(json.dumps(summary, indent=2))
        return 0
    import openseespy.opensees as ops

    out = require_unlinked_export_path(args.destination.absolute()).resolve()
    if out == case.root or case.root in out.parents:
        raise ValueError("Choose a diagnostic output directory outside the source export.")
    out.mkdir(parents=True)
    try:
        _native_trial(ops, case, plan, pair, values, steps, out, summary)
    except (OSError, ValueError, RuntimeError) as error:
        summary.update(status="FAILED_NATIVE_RESEARCH_PREFIX", failure=str(error))
        raise
    finally:
        atomic_json(out / "Native_Trial_Summary.json", summary)
        ops.wipe()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
