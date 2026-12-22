"""Replay a source-bound elastic wall-edge inventory before analysis.

[REF docs/source/components/model/elastic_wall_edges.py.md]
"""

from collections import Counter
from hashlib import sha256
import json
from math import isfinite

from components.model.input_identity import geometry_sha256


def layout_edge_plan(model, config):
    """Resolve the parent's elastic shell tags after a brace-only layout change.

    [REF docs/source/components/model/elastic_wall_edges.py.md]
    """
    from copy import deepcopy
    from pathlib import Path
    from components.inputs.export_mirror import require_unlinked_export_path

    plan = config["elastic_wall_edge_plan"]
    layout = config.get("outrigger_layout")
    digest = geometry_sha256(model)
    if not layout or plan["geometry_sha256"] == digest:
        return plan

    source = Path(layout["source_export"])
    if not source.is_absolute() or source.drive.startswith("\\\\"):
        raise ValueError("An absolute local parent export is required for wall-edge replay.")

    def parent_file(kind):
        name = f"OpenSees_Complete_Model_{kind}_V118.json"
        raw = require_unlinked_export_path(source / name).read_bytes()
        if sha256(raw).hexdigest() != layout["source_sha256"][name]:
            raise ValueError(f"Layout parent changed. Check {name}.")
        return json.loads(raw)

    def structure(data):
        return [row for row in data["frames"] if row["category"] != "BRACE"]

    base = parent_file("Data")
    if (parent_file("Config").get("elastic_wall_edge_plan") != plan
            or geometry_sha256(base) != plan["geometry_sha256"]
            or any(model[k] != base[k] for k in ("nodes", "shells", "supports", "diaphragms"))
            or structure(base) != structure(model)):
        raise ValueError("Wall-edge replay requires identical parent plan and non-brace structure.")

    # build_complete_model emits frame segments first, then shells, starting at 100001.
    offset = 100000 + len(base["frames"])
    delta = len(model["frames"]) - len(base["frames"])
    result = deepcopy(plan)
    for split in result["splits"]:
        idx = split["parent"] - offset - 1
        if (not 0 <= idx < len(base["shells"]) or base["shells"][idx]["category"] != "SHEAR WALL"
                or base["shells"][idx]["nodes"] != split["parent_nodes"]):
            raise ValueError("Wall split does not identify the original parent shell.")
        split["parent"] += delta
        for child in split["children"]:
            child[0] += delta
    for connector in result["connectors"]:
        connector["tag"] += delta
    result["geometry_sha256"] = digest
    return result


def apply_elastic_wall_edges(ops, model, plan, wall_sections, element_map):
    """Reuse each parent wall section and replay reviewed translation links.

    [REF docs/source/components/model/elastic_wall_edges.py.md]
    """
    if plan["geometry_sha256"] != geometry_sha256(model):
        raise ValueError("Elastic wall-edge plan belongs to different source geometry.")

    existing_nodes = set(ops.getNodeTags())
    existing_elements = set(ops.getEleTags())
    new_nodes = {int(tag): point for tag, point in plan["new_nodes"].items()}
    if len(new_nodes) != len(plan["new_nodes"]) or existing_nodes & new_nodes.keys():
        raise ValueError("Elastic wall-edge plan has a colliding node tag.")
    if any(len(point) != 3 or not all(map(isfinite, point)) for point in new_nodes.values()):
        raise ValueError("Invalid wall return mesh coordinates.")
    available_nodes = existing_nodes | new_nodes.keys()
    reserved = set(existing_elements)
    owners = {tag: tags for key, tags in element_map.items() if key.startswith("AREA:") for tag in tags}
    parents = set()
    for split in plan["splits"]:
        parent = split["parent"]
        branches = split["children"]
        if (parent in parents or parent not in wall_sections or parent not in owners
                or list(ops.eleNodes(parent)) != split["parent_nodes"]
                or len(branches) != 2 or branches[0][0] != parent):
            raise ValueError(f"Wall return split does not match parent shell {parent}.")
        parents.add(parent)
        new_tag = branches[1][0]
        if new_tag in reserved or any(
            len(nodes) != 4 or len(set(nodes)) != 4 or not set(nodes) <= available_nodes
            for _, nodes in branches
        ):
            raise ValueError(f"Invalid child shell for wall return {parent}.")
        reserved.add(new_tag)

    stations = set()
    for link in plan["connectors"]:
        tag, nodes, penalty = link["tag"], link["nodes"], link["penalty_kPa"]
        expected = {"wall-slab": 4, "wall-corner": 5}[link["kind"]]
        if (tag in reserved or len(nodes) != expected or len(set(nodes)) != expected
                or not set(nodes) <= available_nodes or nodes[0] in stations
                or not isfinite(penalty) or penalty <= 0):
            raise ValueError(f"Invalid or duplicate wall-edge connector {tag}.")
        reserved.add(tag)
        stations.add(nodes[0])

    for tag, point in new_nodes.items():
        ops.node(tag, *point)
    for split in plan["splits"]:
        parent = split["parent"]
        ops.remove("element", parent)
        for tag, nodes in split["children"]:
            ops.element("ShellMITC4", tag, *nodes, wall_sections[parent])
        owners[parent].append(split["children"][1][0])
    for link in plan["connectors"]:
        nodes = link["nodes"]
        # OpenSeesPy's optional fourth retained tag is parsed as a string.
        args = nodes if len(nodes) == 4 else [*nodes[:-1], str(nodes[-1])]
        ops.element("ASDEmbeddedNodeElement", link["tag"], *args, "-K", link["penalty_kPa"])
        if list(ops.eleNodes(link["tag"])) != nodes:
            raise ValueError(f"OpenSees did not install connector {link['tag']} as reviewed.")
    counts = Counter(link["kind"] for link in plan["connectors"])
    plan_digest = sha256(json.dumps(plan, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode("utf-8")).hexdigest()
    return dict(geometry_sha256=plan["geometry_sha256"], plan_sha256=plan_digest, new_nodes=len(new_nodes),
                wall_return_splits=len(parents), connectors=dict(counts))
