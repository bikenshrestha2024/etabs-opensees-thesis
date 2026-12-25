"""Replay a source-bound elastic wall-edge inventory before analysis.

[REF docs/source/components/model/elastic_wall_edges.py.md]
"""

from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.model.input_identity import geometry_sha256
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE


def rebind_plan(plan, model, parent):
    """Carry a parent's reviewed plan to a layout that differs from it only in brace members.

    Shell and connector solver tags follow the frame records, so removing or adding braces
    shifts every element tag in the plan by the same amount. Node tags are unchanged.
    Any other difference is refused. [REF docs/source/components/model/elastic_wall_edges.py.md]
    """
    if plan["geometry_sha256"] != geometry_sha256(parent):
        raise ValueError("The parent model does not match its own wall-edge plan.")
    for key in ("nodes", "shells", "supports", "diaphragms"):
        if model[key] != parent[key]:
            raise ValueError(f"The layout changed the parent {key}. Review a new wall-edge plan for it.")
    fixed = [[row for row in data["frames"] if row["category"] != "BRACE"] for data in (model, parent)]
    if fixed[0] != fixed[1]:
        raise ValueError("The layout changed a beam or column. Review a new wall-edge plan for it.")
    first_shell = FRAME_SOLVER_TAG_BASE + len(parent["frames"])
    shift = len(model["frames"]) - len(parent["frames"])

    for split in plan["splits"]:
        i = split["parent"] - first_shell
        if (not 0 <= i < len(parent["shells"])
                or parent["shells"][i]["category"] not in ("SHEAR WALL", "WALL")
                or parent["shells"][i]["nodes"] != split["parent_nodes"]):
            raise ValueError("Wall split does not identify the original parent shell.")

    def moved(tag):
        if tag < first_shell:
            raise ValueError(f"Wall-edge plan element {tag} is a frame member.")
        return tag + shift

    return dict(
        plan, geometry_sha256=geometry_sha256(model), parent_geometry_sha256=plan["geometry_sha256"],
        splits=[dict(row, parent=moved(row["parent"]), children=[[moved(tag), nodes] for tag, nodes in row["children"]])
                for row in plan["splits"]],
        connectors=[dict(row, tag=moved(row["tag"])) for row in plan["connectors"]])


def plan_for_model(plan, model, layout):
    """Return the plan for this geometry, rebinding it when a saved layout names a verified parent.

    [REF docs/source/components/model/elastic_wall_edges.py.md]
    """
    if plan["geometry_sha256"] == geometry_sha256(model) or not layout:
        return plan
    name = "OpenSees_Complete_Model_Data_V118.json"
    source = Path(layout["source_export"])
    if not source.is_absolute() or source.drive.startswith(chr(92)*2):
        raise ValueError("An absolute local parent export is required for wall-edge replay.")
    config = "OpenSees_Complete_Model_Config_V118.json"
    if config in layout["source_sha256"]:
        original = require_unlinked_export_path(source / config).read_bytes()
        if (sha256(original).hexdigest() != layout["source_sha256"][config]
                or json.loads(original).get("elastic_wall_edge_plan") != plan):
            raise ValueError("Layout parent configuration or elastic wall-edge plan changed.")
    path = require_unlinked_export_path(source / name)
    if not path.is_file():
        raise FileNotFoundError(f"This layout needs its parent model to place the wall edges. Missing {path}")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != layout["source_sha256"][name]:
        raise ValueError("The parent model changed after this layout was built. Rebuild the layout.")
    parent = json.loads(raw)
    grade = layout.get("concrete_trial_mpa")
    if grade is not None:
        _trial_moduli(parent, grade)
    return rebind_plan(plan, model, parent)


def _trial_moduli(parent, grade):
    """Reconstruct allowed RC changes on the verified in-memory parent before strict comparison."""
    from math import isclose, sqrt
    if type(grade) is not int or grade not in (30, 35, 40):
        raise ValueError("Unknown concrete trial grade.")
    elastic = 5e6 * sqrt(grade)
    for row in parent["frames"] + parent["shells"]:
        if row["category"] == "BRACE":
            continue
        props = row["properties"]
        if not isclose(props["E"], 5e6 * sqrt(45), rel_tol=1e-6):
            raise ValueError("Concrete trial requires an M45 parent.")
        if row["category"] in ("BEAM", "COLUMN"):
            if not isclose(props["G"], props["E"] / 2.4, rel_tol=1e-6):
                raise ValueError("Check parent concrete Poisson ratio.")
            props["G"] = elastic / 2.4
        elif props.get("material") == "M45":
            props["material"] = f"M{grade}"
        else:
            raise ValueError("Unexpected material in M45 trial.")
        props["E"] = elastic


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
    origin = {"parent_geometry_sha256": plan["parent_geometry_sha256"]} if "parent_geometry_sha256" in plan else {}
    return dict(origin, geometry_sha256=plan["geometry_sha256"], plan_sha256=plan_digest, new_nodes=len(new_nodes),
                wall_return_splits=len(parents), connectors=dict(counts))
