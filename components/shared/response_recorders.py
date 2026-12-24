"""Shared response recorder exports for gravity and seismic analysis cases."""
from __future__ import annotations

import csv
import json
from pathlib import Path


REACTION_COMPONENTS = (
    "support_reaction_Fx_kN",
    "support_reaction_Fy_kN",
    "support_reaction_Fz_kN",
    "support_reaction_Mx_kNm",
    "support_reaction_My_kNm",
    "support_reaction_Mz_kNm",
)
FRAME_SOLVER_TAG_BASE = 100001


def action_block(path, case, channels, previous):
    """Validate scope and cut order. [REF docs/source/components/shared/response_recorders.py.md]"""
    import numpy as np

    def check(condition, message):
        if not condition:
            raise ValueError(message)

    scope = "CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT" if case.startswith("MRSM_") else "CONCURRENT_SIGNED_STATIC_ACTIONS"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        check(header and header[0] == "combination" and tuple(header[-7:]) == ("scope", *channels), f"Wrong axes in {path}")
        rows = list(reader)
    check(rows and all(len(r) == len(header) and r[0] == case and r[-7] == scope for r in rows),
          f"Unexpected case or scope in {path}")
    keys = [tuple(r[1:-7]) for r in rows]
    check(keys == previous if previous is not None else len(set(keys)) == len(rows), f"Check cut IDs in {path}")
    values = np.array([r[-6:] for r in rows], dtype=float)
    check(np.isfinite(values).all(), f"Nonfinite section actions in {path}")
    return keys, values


def frame_solver_tag_catalog(frames):
    """Map stable assembled frame solver tags to original ETABS objects.

    Args:
        frames: Ordered assembled frame elements.

    Returns:
        Source-object identities, solver tags, end nodes and release flags.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]
        [REF components/model/assembly.py]

    Limitations:
        The catalog identifies objects, not native force equivalence.
    """
    return [
        {
            "solver_tag": FRAME_SOLVER_TAG_BASE + index,
            "source_object": str(element.get("object", "")),
            "category": str(element.get("category", "")),
            "section_property": str(element.get("properties", {}).get("section", "")),
            "node_i": int(element["nodes"][0]),
            "node_j": int(element["nodes"][1]),
            "release_i": bool(element.get("release_i", False)),
            "release_j": bool(element.get("release_j", False)),
        }
        for index, element in enumerate(frames)
    ]


def support_resultants(ops, support_nodes, *, vectorized=False):
    """Return signed support reaction resultants after calling reactions().

    Args:
        ops: Active OpenSees-compatible domain.
        support_nodes: Ordered physical or explicitly diagnostic node tags.
        vectorized: Opt-in all-component query; default remains scalar.

    Returns:
        Six force (kN) and moment (kN m) components.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations:
        Reject empty or duplicate support lists and vector reactions with fewer than six DOFs.
        Verify native scalar/vector equivalence before production use.
        No change to summation, query ordering or support classification.
    """
    supports = [int(node) for node in support_nodes]
    if not supports:
        raise ValueError("At least one support node is required for reaction recording.")
    if len(set(supports)) != len(supports):
        raise ValueError("Duplicate support node tags are not permitted for reaction recording.")
    ops.reactions()
    if vectorized:
        result = [0.0] * len(REACTION_COMPONENTS)
        for node in supports:
            values = ops.nodeReaction(node)
            if len(values) < len(result):
                raise ValueError(
                    f"Node {node} returned {len(values)} reaction DOFs; "
                    "six required for six-component base-shear recording."
                )
            for i in range(len(result)):
                result[i] += float(values[i])
        return dict(zip(REACTION_COMPONENTS, result))
    values = [sum(float(ops.nodeReaction(node, dof)) for node in supports)
              for dof in range(1, 7)]
    return dict(zip(REACTION_COMPONENTS, values))


def _ordered_fields(rows):
    """Discover the first-occurrence union of response channel names.

    Args:
        rows: Ordered response mappings.

    Returns:
        Ordered field names, with each distinct key appearing once.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]

    Limitations:
        Plain dictionaries use the native update fast path. Other mappings
        retain their original iteration order. Values are never modified.
        Source mappings must remain stable during the export.
    """
    fields = {}
    for row in rows:
        if type(row) is dict:
            fields.update(row)
        else:
            for key in row:
                fields.setdefault(key, None)
    return list(fields)


def write_rows(path, rows):
    """Write all response rows with the ordered union of their field names.

    Args:
        path: Derived CSV destination.
        rows: Iterable of response mappings.

    Returns:
        Path to the written UTF-8-BOM CSV.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]

    Limitations:
        Empty input raises ValueError. Callers validate channels and units.
    """
    rows = list(rows)
    if not rows:
        raise ValueError(f"Cannot write an empty response recorder: {path}")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=_ordered_fields(rows))
        writer.writeheader()
        writer.writerows(rows)
    return target


def write_recorder_index(output_dir, analysis, files, notes=(),
                         filename="Response_Recorder_Index.json"):
    """Publish a response-file/channel index with the existing unit schema.

    Args:
        output_dir: Derived output directory.
        analysis: Analysis identifier.
        files: Filename and channel-list pairs.
        notes: Existing evidence notes.
        filename: Index filename.

    Returns:
        Path to the written JSON index.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]

    Limitations:
        The index documents channels, not solver or engineering acceptance.
    """
    target = Path(output_dir) / str(filename)
    payload = {
        "analysis": str(analysis),
        "files": [dict(name=str(name), channels=list(channels))
                  for name, channels in files],
        "notes": list(notes),
        "units": {"displacement": "m", "rotation": "rad", "force": "kN",
                  "moment": "kN m", "time": "s", "drift": "dimensionless"},
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def append_base_shear(row, ops, support_nodes, baseline=None, *, vectorized=False):
    """Add gravity-relative support resultants and signed base shears in place.

    Args:
        row: Current response sample.
        ops: Active OpenSees-compatible domain.
        support_nodes: Ordered support node tags.
        baseline: Optional gravity-reference reactions.
        vectorized: Opt-in vector reaction query.

    Returns:
        Updated row with forces in kN and moments in kN m.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]

    Limitations:
        The supplied baseline and support set must match the active case.
    """
    current = support_resultants(ops, support_nodes, vectorized=vectorized)
    reference = baseline or {}
    for key, value in current.items():
        row[key] = value - float(reference.get(key, 0.0))
    row["base_shear_X_kN"] = -row["support_reaction_Fx_kN"]
    row["base_shear_Y_kN"] = -row["support_reaction_Fy_kN"]
    return row


def write_base_shear_roof_curve(path, rows, roof_story_name):
    """Write synchronized accepted base-shear and roof-displacement samples.

    Args:
        path: Derived CSV destination.
        rows: Existing accepted response samples, in source order.
        roof_story_name: Exact roof-story channel prefix.

    Returns:
        Path to the UTF-8-BOM CSV with the unchanged five-column schema.

    Raises:
        ValueError: No samples contain both base-shear channels.
        KeyError: A selected sample lacks a required time or roof channel.

    References:
        [REF docs/source/components/shared/response_recorders.py.md]

    Limitations:
        Samples lacking either base-shear component retain the existing
        exclusion rule. This is not an envelope or a completion gate.
    """
    roof = str(roof_story_name)
    ux, uy = roof + "_UX_m", roof + "_UY_m"
    # Validate/project all selected rows before opening the destination.
    # Fixed columns avoid per-sample mappings and repeated schema discovery.
    selected = [
        (row["time_s"], row[ux], row[uy],
         row["base_shear_X_kN"], row["base_shear_Y_kN"])
        for row in rows
        if "base_shear_X_kN" in row and "base_shear_Y_kN" in row
    ]
    if not selected:
        raise ValueError("No synchronized base-shear and roof-displacement samples.")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("time_s", "roof_UX_m", "roof_UY_m",
                         "base_shear_X_kN", "base_shear_Y_kN"))
        writer.writerows(selected)
    return target


def selected_member_response(ops, element_tag, node_tags, node_coordinates,
                            baseline_displacements):
    """Capture local end forces and gravity-relative member axial extension.

    Args:
        ops: Active OpenSees-compatible domain.
        element_tag: Solver element identifier.
        node_tags: Ordered member end nodes.
        node_coordinates: Original node coordinates (m).
        baseline_displacements: Gravity-reference nodal displacements (m).

    Returns:
        Element tag, axial extension (m) and local force/moment components
        (kN and kN m, according to the element response).

    References:
        [REF docs/source/components/shared/response_recorders.py.md]

    Limitations:
        Uses the original member axis and existing localForce/axialForce
        fallback; not a native ETABS member-force equivalence proof.
    """
    return prepare_member_sampler(ops, element_tag, node_tags, node_coordinates,
                                  baseline_displacements)()


def prepare_member_sampler(ops, element_tag, node_tags, node_coordinates,
                           baseline_displacements):
    """Prepare fixed original member geometry once per rebuilt domain.

    [REF docs/source/components/shared/response_recorders.py.md]
    No live native response is cached. Preserve the original axis,
    arithmetic order, force response and fallback for every accepted step.
    Recreate the callable for each case or geometry change.
    """
    i_node, j_node = (int(node) for node in node_tags)
    start = [float(value) for value in node_coordinates.get(str(i_node), node_coordinates.get(i_node))]
    end = [float(value) for value in node_coordinates.get(str(j_node), node_coordinates.get(j_node))]
    axis = [b - a for a, b in zip(start, end)]
    length = sum(value * value for value in axis) ** .5
    if not length > 0:
        raise ValueError(f"Element {element_tag} has zero initial length.")
    axis = [value / length for value in axis]

    def translation(node):
        values = list(ops.nodeDisp(node))
        if len(values) < 3:
            raise ValueError(f"Node {node} displacement has fewer than three translational DOFs.")
        return [float(value) for value in values[:3]]

    initial_i = baseline_displacements[i_node][:3]
    initial_j = baseline_displacements[j_node][:3]
    def sample():
        current_i, current_j = translation(i_node), translation(j_node)
        extension = sum(
            ((current_j[k] - current_i[k]) - (initial_j[k] - initial_i[k])) * axis[k]
            for k in range(3)
        )
        def response_vector(response):
            if response is None:
                return []
            try:
                return [float(value) for value in response]
            except TypeError:
                return [float(response)]

        forces = response_vector(ops.eleResponse(int(element_tag), "localForce"))
        if not forces:
            axial = response_vector(ops.eleResponse(int(element_tag), "axialForce"))
            if axial:
                forces = [float(axial[0]), -float(axial[0])]
        if not forces:
            raise ValueError(f"Element {element_tag} returned neither localForce nor axialForce.")
        return {
            "element_tag": int(element_tag),
            "axial_extension_m": extension,
            "local_end_forces_kN_kNm": forces,
        }
    return sample
