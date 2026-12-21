"""Rebuild the scheduled Maxwell legs before gravity. [REF layout_native_inverted.py.md]"""

import math
from collections import Counter

from . import inverted_design as design
from .m6_shared_modal import require

COUNTS = {"M2": 20, "M4": 20, "M6": 40}
ASSIGNMENT = "Native_Device_Assignment.json"
SIZING = "FVD_Sizing.json"


def selection(home, layout, model):
    """Load the published geometry and pin the exact input used for this run."""
    path = home / "Layouts_Study/Inverted/Selected" / f"{layout}.json"
    digest = design.sha(path)
    doc = design.schedule(layout, home=home)
    require(
        doc["model_sha256"] == model and digest == design.sha(path),
        "Changed inverted V model or schedule",
    )
    return doc, digest


def _beam_nodes(ops):
    """Find incident segments in the assembled frame, independently of the mesh export."""
    neighbours = {}
    for t in ops.getEleTags():
        if ops.eleType(t) == "ForceBeamColumn3d":
            a, b = ops.eleNodes(t)
            neighbours.setdefault(a, []).append(b)
            neighbours.setdefault(b, []).append(a)
    return neighbours


def _check_apex(ops, neighbours, link, source):
    i, j = link["nodes"]
    k = "XY".index(link["axis"])
    a, b, mid = (ops.nodeCoord(n) for n in (*source["nodes"], j))
    require(
        i == source["nodes"][0]
        and abs(abs(b[k] - a[k]) - 6.0) < 1e-7
        and abs(b[2] - a[2] - 3.8) < 1e-7
        and abs(b[2] - 3.8 * link["storey"]) < 1e-7
        and a[1 - k] == b[1 - k]
        and abs(mid[k] - (a[k] + b[k]) / 2) < 1e-7
        and abs(mid[1 - k] - a[1 - k]) < 1e-7
        and abs(mid[2] - b[2]) < 1e-7
        and abs(math.dist(a, mid) - link["length_m"]) < 1e-7,
        "Wrong inverted V work point",
    )
    sides = {
        x[k] > mid[k]
        for x in (ops.nodeCoord(n) for n in neighbours.get(j, ()))
        if abs(x[2] - mid[2]) < 1e-7
        and abs(x[1 - k] - mid[1 - k]) < 1e-7
        and abs(x[k] - mid[k]) > 1e-7
    }
    require(sides == {True, False}, f"Missing native beam segment at apex {j}")


def validate(ops, doc, parent, inventory):
    """Verify all chords and device cards before touching a single element."""
    layout = doc["layout"]
    n = COUNTS[layout]
    live = {r["tag"]: r for r in inventory}
    old = {r["solver_tag"]: r for r in parent["links"]}
    target = {r["tag"]: r for r in doc["links"]}
    require(
        doc["selected"] == "Inverted"
        and doc["units_per_bay"] == 2
        and parent["layout"] == layout
        and parent["model_sha256"] == doc["model_sha256"]
        and parent["workbook_sha256"] == doc["workbook_sha256"]
        and len(live)
        == len(inventory)
        == len(parent["links"])
        == parent["active"]
        == len(doc["links"])
        == n
        and live.keys()
        == old.keys()
        == target.keys()
        == {t for t in ops.getEleTags() if ops.eleType(t) == "TwoNodeLink"}
        and ops.getTime() == 0.0,
        "Inconsistent native device inventory",
    )
    neighbours = _beam_nodes(ops)
    rows, feet = [], {}
    for t, link in target.items():
        source, device = old[t], live[t]
        require(
            source["nodes"]
            == [device["node_i"], device["node_j"]]
            == list(ops.eleNodes(t))
            and source["tag"] == t
            and source["level"] == link["storey"]
            and source["source_frame"] == device["source_frame"] == link["source_frame"]
            and source["bay"] == link["bay"]
            and source["axis"] == link["axis"]
            and device["kind"] == link["kind"] == "FVD"
            and link["nodes"] == [link["node_i"], link["node_j"]]
            and link["parameters"] == dict(device["parameters"], Cd=doc["nominal"]),
            f"Changed source or card for link {t}",
        )
        _check_apex(ops, neighbours, link, source)
        feet.setdefault(link["node_j"], set()).add(link["node_i"])
        rows.append(
            dict(
                link,
                level=source["level"],
                group=source["group"],
                solver_tag=t,
                parent_nodes=source["nodes"],
                material_tag=1_900_000 + t,
            )
        )
    require(
        len(feet) * 2 == n and all(len(p) == 2 for p in feet.values()),
        "Expected two feet at each apex",
    )
    return rows


def install(h, folder, result, doc, digest):
    """Replace checked parent links on the fresh unloaded model, retaining source receipts."""
    from components.sections.devices import add_fvd_link, define_fvd_material

    ops, inventory, scope = h.ops, result[4], result[7]
    parent = h.read(folder / ASSIGNMENT)
    rows = validate(ops, doc, parent, inventory)
    require(
        scope["layout"] == doc["layout"]
        and scope["model_sha256"] == doc["model_sha256"]
        and sorted(r["tag"] for r in rows) == sorted(scope["active_fvd_tags"]),
        "Wrong inverted V scope",
    )
    for filename in (SIZING, ASSIGNMENT):
        with (folder / ("Parent_" + filename)).open("xb") as f:
            f.write((folder / filename).read_bytes())
    before = set(ops.getEleTags())
    for row in rows:
        tag, mat = row["tag"], row["material_tag"]
        define_fvd_material(ops, material_tag=mat, **row["parameters"])
        ops.remove("element", tag)
        add_fvd_link(
            ops,
            element_tag=tag,
            i_node=row["node_i"],
            j_node=row["node_j"],
            material_tag=mat,
        )
    require(
        before == set(ops.getEleTags())
        and all(
            ops.eleType(r["tag"]) == "TwoNodeLink"
            and list(ops.eleNodes(r["tag"])) == r["nodes"]
            for r in rows
        ),
        "Native inverted V installation failed",
    )
    counts = Counter(r["group"] for r in rows)
    groups = {r["group"]: dict(r["parameters"], count=counts[r["group"]]) for r in rows}
    # The pinned transient driver binds displacement, velocity and force samplers
    # to result[4] after gravity. Match the original inventory schema exactly.
    inventory[:] = [
        {
            k: r[k]
            for k in ("tag", "kind", "source_frame", "node_i", "node_j", "parameters")
        }
        for r in rows
    ]
    stamp = {
        "layout": doc["layout"],
        "configuration": "Inverted",
        "selection_sha256": digest,
        "nominal": doc["nominal"],
        "model_sha256": doc["model_sha256"],
        "workbook_sha256": doc["workbook_sha256"],
    }
    h.atomic_json(
        folder / SIZING,
        dict(
            stamp,
            basis="INVERTED_V_SCREEN",
            groups=groups,
            engineering_acceptance="RESEARCH_ONLY",
        ),
    )
    h.atomic_json(
        folder / ASSIGNMENT, dict(stamp, active=len(rows), links=rows, selected=groups)
    )
    scope.update(
        device_layout="Inverted",
        selection_sha256=digest,
        device_assignment_sha256=design.sha(folder / ASSIGNMENT),
        device_sizing_sha256=design.sha(folder / SIZING),
    )
