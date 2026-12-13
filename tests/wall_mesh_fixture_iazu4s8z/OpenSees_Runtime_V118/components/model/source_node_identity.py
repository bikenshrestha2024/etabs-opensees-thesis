"""Guard the ETABS point-ID -> OpenSees node-tag coordinate contract.

A coincident physical ETABS point pair can carry independent DOFs or a
native MP/edge relation. It must not be silently collapsed to one node tag
by the converter's XYZ lookup. No native ETABS COM or OpenSees calls here.
[REF docs/source/components/model/source_node_identity.py.md]
"""
from __future__ import annotations

from collections import defaultdict
import math


def coordinate_key(xyz, *, decimals=8):
    """Return a finite kN-m-s model XYZ rounded for deterministic mesh matching.

    [REF components/model/assembly.py source coordinate matching contract]
    """
    if not isinstance(xyz, (list, tuple)) or len(xyz) != 3:
        raise ValueError("ETABS source joint must have three XYZ coordinates")
    values = []
    for number in xyz:
        if isinstance(number, bool):
            raise ValueError("Boolean ETABS joint coordinate is invalid")
        try:
            value = float(number)
        except (ValueError, TypeError) as exc:
            raise ValueError("Non-numeric ETABS source joint coordinate") from exc
        if not math.isfinite(value):
            raise ValueError("Nonfinite ETABS source joint coordinate")
        values.append(round(value, decimals))
    return tuple(values)


def _node_tag_key(tag):
    if isinstance(tag, bool):
        raise ValueError("Boolean solver node tag is invalid")
    if isinstance(tag, int):
        value = tag
    elif isinstance(tag, str) and tag.isdecimal():
        value = int(tag)
    else:
        raise ValueError("Invalid solver node tag")
    if value <= 0:
        raise ValueError("Nonpositive solver node tag")
    return str(value)


def unique_coordinate_lookup(source_nodes):
    """Map XYZ -> tag, rejecting ambiguous distinct source point identities.

    Source points at the same XYZ can be independent or MPC-linked. Without
    native relationship evidence, neither sharing a solver node nor creating
    an automatic rigid/equalDOF relation is safe.
    [REF docs/source/components/model/source_node_identity.py.md source tag identity]
    """
    lookup = {}
    seen_tags = set()
    for tag, xyz in source_nodes.items():
        normalized = _node_tag_key(tag)
        if normalized in seen_tags:
            raise ValueError("Duplicate normalized source node tag " + normalized)
        seen_tags.add(normalized)
        key = coordinate_key(xyz)
        if key in lookup:
            raise ValueError(
                "Ambiguous coincident ETABS source point tags at XYZ "
                + repr(key) + ": " + str(lookup[key]) + " and " + str(tag)
                + "; native joint merge, release and constraint identities "
                  "must be verified before an automatic shell/frame mesh lookup"
            )
        lookup[key] = tag
    return lookup


def audit_node_map_identity(node_map):
    """Audit original source and solver point identities without modifying them.

    Args:
        node_map: Source point rows containing ETABS names, OpenSees node tags
            and three coordinates in metres.

    Returns:
        Diagnostic status, complete conflict counts and ordered conflict samples.

    References:
        [REF docs/source/components/model/source_node_identity.py.md point identity preflight]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations:
        Unique coordinates do not establish native six-DOF constraint or
        physical support equivalence. Existing coordinate precision is retained.
    """
    if not isinstance(node_map, list):
        return dict(status="SOURCE_NODE_MAP_UNAVAILABLE", records=0,
                    parsed=0, missing_rows=0, duplicate_coordinate_groups=[],
                    duplicate_solver_tags=[], duplicate_etabs_point_count=0,
                    duplicate_etabs_points=[], native_constraint_equivalence="NOT_VERIFIED")
    coordinates = defaultdict(list)
    tags = defaultdict(list)
    points = defaultdict(list)
    missing = []
    for index, row in enumerate(node_map):
        if not isinstance(row, dict):
            missing.append(index)
            continue
        tag = row.get("opensees_node_tag")
        xyz = row.get("coordinates_m")
        raw_name = row.get("etabs_point_name")
        if (type(raw_name) not in (str, int) or not str(raw_name).strip()
                or tag is None or xyz is None):
            missing.append(index)
            continue
        try:
            key = coordinate_key(xyz)
            normalized = _node_tag_key(tag)
        except ValueError:
            missing.append(index)
            continue
        name = str(raw_name).strip()
        coordinates[key].append(dict(opensees_tag=normalized, etabs_point=name))
        tags[normalized].append(dict(coordinates=key, etabs_point=name))
        points[name].append(dict(opensees_tag=normalized, coordinates=key))
    # Only groups with multiple rows can contain conflicting identities.
    # Keep the original sorted conflict order and all distinct-value checks.
    duplicates = [
        dict(coordinates_m=list(key), identities=rows)
        for key, rows in sorted((key, rows) for key, rows in coordinates.items() if len(rows) > 1)
        if len({v["opensees_tag"] for v in rows}) > 1
    ]
    reused = [
        dict(opensees_tag=tag, identities=rows)
        for tag, rows in sorted((tag, rows) for tag, rows in tags.items() if len(rows) > 1)
        if len({v["etabs_point"] for v in rows}) > 1
        or len({v["coordinates"] for v in rows}) > 1
    ]
    duplicate_points = [
        dict(etabs_point=name, identities=rows)
        for name, rows in sorted((name, rows) for name, rows in points.items() if len(rows) > 1)
        if len({v["opensees_tag"] for v in rows}) > 1
        or len({v["coordinates"] for v in rows}) > 1
    ]
    status = (
        "SOURCE_NODE_MAP_UNAVAILABLE" if not node_map else
        "COINCIDENT_DISTINCT_SOURCE_NODES_REQUIRE_NATIVE_REVIEW" if duplicates else
        "NONUNIQUE_SOURCE_TO_SOLVER_TAGS_REQUIRE_NATIVE_REVIEW" if reused or duplicate_points else
        "SOURCE_NODE_COORDINATES_INCOMPLETE" if missing else
        "SOURCE_NODE_IDENTITY_UNIQUE_NOT_NATIVE_VERIFIED"
    )
    return dict(
        status=status,
        records=len(node_map),
        parsed=len(node_map)-len(missing),
        missing_rows=len(missing),
        missing_row_indices_sample=missing[:12],
        duplicate_coordinate_group_count=len(duplicates),
        duplicate_coordinate_groups=duplicates[:20],
        duplicate_solver_tag_count=len(reused),
        duplicate_solver_tags=reused[:20],
        duplicate_etabs_point_count=len(duplicate_points),
        duplicate_etabs_points=duplicate_points[:20],
        native_constraint_equivalence="NOT_VERIFIED",
        note="Coordinate uniqueness does not prove ETABS shell auto-edge, frame split, diaphragm MPC, support or local-axis equivalence.",
    )
