"""Source-bound elastic layout preloads in kN, m, s. [REF layout_preload.py.md]"""

import argparse
import json
import os
from pathlib import Path
import time
import traceback

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model.elastic_wall_edges import plan_for_model
from components.model.shell_mesh_quality import _hanging_nodes
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.model.wall_sets import wall_sets
from components.ui.opensees_studio_case import load_case


def coverage(model, plan):
    """Check geometric coverage before using the elastic repair. [REF layout_preload.py.md]"""
    nodes = {int(k): v for k, v in model["nodes"].items()}
    shells = model["shells"]
    raw = _hanging_nodes(nodes, shells)
    splits = {tuple(s["parent_nodes"]): s["children"] for s in plan["splits"]}
    revised = [dict(e, nodes=tags) for e in shells
               for _, tags in splits.get(tuple(e["nodes"]), [(None, e["nodes"])])]
    if len(revised) != len(shells) + len(plan["splits"]):
        raise ValueError("Missing or repeated return shell.")
    nodes.update({int(k): v for k, v in plan["new_nodes"].items()})
    stations = _hanging_nodes(nodes, revised)
    connected = {link["nodes"][0] for link in plan["connectors"]}
    if stations != connected or len(connected) != len(plan["connectors"]):
        raise ValueError("Wall-edge station coverage differs from the connector inventory.")
    groups = wall_sets(model)
    lintels = {obj for group in groups.values() if group["kind"] == "SPANDREL" for obj in group["objects"]}
    walls = [e for e in revised if e["category"] == "SHEAR WALL"]
    openings = {n for e in walls if str(e["object"]) in lintels for n in e["nodes"]}
    core = {n for e in walls for n in e["nodes"]}
    # Connectivity without optional braces, dampers, diaphragm ties or artificial fixities.
    graph = {n: set() for n in nodes}
    for e in revised + [r for r in model["frames"] if r["category"] != "BRACE"] + plan["connectors"]:
        for n in e["nodes"]:
            graph[n].update(e["nodes"])
    seen = set()
    stack = [PROJECT_PRIMARY_32[0]]
    while stack:
        node = stack.pop()
        if node not in seen:
            seen.add(node)
            stack.extend(graph[node] - seen)
    for label, tags in (("opening", openings), ("wall", core), ("building", set(nodes))):
        if not tags or tags - seen:
            raise ValueError(f"Check {label} connectivity. Unreached tags: {sorted(tags-seen)[:10]}")
    return dict(opening_nodes=len(openings), wall_nodes=len(core), structural_nodes=len(nodes),
                raw_edge_stations=len(raw), linked_stations=len(connected), spandrels=len(lintels))


def main():
    """Run a single fresh OpenSees domain. [REF layout_preload.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("model_sha256")
    args = parser.parse_args()
    os.environ.update(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                      OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE")
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.gravity.solver_stack import run_gravity_stage

    case = load_case(args.folder)
    if not case.can_launch_analyses or case.model_sha256 != args.model_sha256:
        raise ValueError("Recheck the selected export before solving.")
    cfg = json.loads(case.config_path.read_bytes())
    out = require_unlinked_export_path(case.root / "02_GRAVITY" / "SLS_Edge_Check" / str(time.time_ns()))
    out.mkdir(parents=True)
    result = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  scope="ELASTIC_SLS_SEISMIC_PRELOAD_ONLY", supports=sorted(PROJECT_PRIMARY_32))
    path = out / "Check.json"
    atomic_json(path, dict(result, status="RUNNING"))
    try:
        result["coverage"] = coverage(case.payload, plan_for_model(
            cfg["elastic_wall_edge_plan"], case.payload, cfg.get("outrigger_layout")))
        native = build_complete_model(case.root, limit_state="SLS", preload=False,
                                      element_map_output=out / "Element_Map.json")
        if (native["model_config_sha256"] != case.config_sha256 or not native["elastic_wall_edges"]
                or native["geometric_transformation"] != "PDelta" or native["fvd_parameters"]
                or native["wall_stiffness_factor"] != .70
                or sorted(native["gravity_base_support_tags"]) != result["supports"]):
            raise ValueError("Unexpected support, device, stiffness or assembly settings.")
        result["wall_edges"] = native["elastic_wall_edges"]
        result["gravity"] = run_gravity_stage(
            ops, result["supports"], native["applied_vertical_load_kN"], model_nodes=ops.getNodeTags(),
            nsteps=20, system="UmfPack", response_output_dir=out)
        if not result["gravity"]["gravity_frozen"] or load_case(case.root).model_sha256 != case.model_sha256:
            raise ValueError("Gravity state or model identity changed.")
        atomic_json(path, dict(result, status="SOLVED_PRELOAD_ONLY"))
    except Exception:
        atomic_json(path, dict(result, status="FAILED", traceback=traceback.format_exc()))
        raise
    finally:
        ops.wipe()


if __name__ == "__main__":
    main()
