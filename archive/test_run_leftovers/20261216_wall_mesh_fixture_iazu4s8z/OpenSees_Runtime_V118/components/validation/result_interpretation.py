"""Part IV helpers: force-output interpretation and modal-shape snapshots.

These functions run against an already-built and analyzed OpenSeesPy model.
The 12-component mapping applies to 3D beam-column elements returning the
standard localForce response. Other element formulations may return different
vectors; their responses are preserved as indexed values rather than guessed.
"""
from __future__ import annotations

__release__ = '134'

import csv
import json
import math
from pathlib import Path


LOCAL_FORCE_3D_BEAM_COLUMN = (
    "N_i", "Vy_i", "Vz_i", "T_i", "My_i", "Mz_i",
    "N_j", "Vy_j", "Vz_j", "T_j", "My_j", "Mz_j",
)


def _float_list(values):
    return [float(value) for value in values]


def get_element_force_record(ops, element_tag, node_i=None, node_j=None):
    """Return separate global/local force records for one element.

    ``ops.eleForce`` is the element resisting-force vector in global axes;
    ``ops.eleResponse(tag, 'localForce')`` is the local resisting-force vector.
    Both are element resisting forces and exclude inertial forces. The result
    is not a code design envelope; call it after the desired load case/step.

    [REF OpenSees 'eleForce' / eleResponse localForce commands (12-component 3D beam-column mapping)]
    """
    tag = int(element_tag)
    global_force = _float_list(ops.eleForce(tag))
    try:
        local_force = _float_list(ops.eleResponse(tag, "localForce"))
    except Exception as exc:
        local_force = []
        local_error = str(exc)
    else:
        local_error = ""

    record = {
        "element_tag": tag,
        "node_i": node_i,
        "node_j": node_j,
        "global_resisting_force": global_force,
        "local_resisting_force": local_force,
        "local_response_error": local_error,
        "local_response_interpretation": "standard 3D beam-column end forces"
        if len(local_force) == 12 else "raw indexed response; component mapping not assumed",
    }
    if len(local_force) == 12:
        record["local_force_components"] = dict(zip(LOCAL_FORCE_3D_BEAM_COLUMN, local_force))
    else:
        record["local_force_components"] = {f"response_{i}": v for i, v in enumerate(local_force)}
    return record


def write_element_force_snapshot(ops, element_rows, output_dir, case_name="analysis_case"):
    """Write JSON plus a flat CSV from ``[(tag, node_i, node_j), ...]``.

    Capture immediately after each case/step of interest. ``element_rows``
    can contain tuples of length one, two, or three: tag[, i-node[, j-node]].

    [REF OpenSees 'eleForce' / eleResponse localForce commands (12-component 3D beam-column mapping)]
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for row in element_rows:
        values = tuple(row) if isinstance(row, (list, tuple)) else (row,)
        if not 1 <= len(values) <= 3:
            raise ValueError("Each element row must be (tag,), (tag, node_i), or (tag, node_i, node_j)")
        values += (None,) * (3 - len(values))
        records.append(get_element_force_record(ops, *values))

    stem = f"{case_name}_element_forces"
    json_path = out / f"{stem}.json"
    csv_path = out / f"{stem}.csv"
    with json_path.open("w", encoding="utf-8") as stream:
        json.dump({"case": case_name, "force_convention_note":
                   "Global and local resisting forces are separate outputs; inertial forces are excluded.",
                   "elements": records}, stream, indent=2)
    columns = ["case", "element_tag", "node_i", "node_j", "global_resisting_force",
               "local_response_interpretation", "local_response_error", *LOCAL_FORCE_3D_BEAM_COLUMN]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for rec in records:
            row = {**rec, "case": case_name,
                   "global_resisting_force": json.dumps(rec["global_resisting_force"])}
            for key in LOCAL_FORCE_3D_BEAM_COLUMN:
                row[key] = rec["local_force_components"].get(key, "")
            writer.writerow(row)
    return {"json": str(json_path), "csv": str(csv_path), "element_count": len(records)}


def normalized_mode_shape(ops, node_ids, mode, dof=1):
    """Read one DOF at supplied nodes and normalize by maximum absolute value.

    The returned normalization is for plotting/comparison only; eigenvectors
    are arbitrarily scaled and this does not change physical response.
    Supply nodes ordered by floor/position for a meaningful profile.

    [REF OpenSees 'nodeEigenvector' command (plot-only normalization)]
    """
    mode, dof = int(mode), int(dof)
    raw = [float(ops.nodeEigenvector(int(node), mode, dof)) for node in node_ids]
    peak = max((abs(value) for value in raw), default=0.0)
    normalized = [value / peak for value in raw] if peak else raw[:]
    return [{"node": int(node), "mode": mode, "dof": dof,
             "eigenvector_component": value, "normalized_component": norm}
            for node, value, norm in zip(node_ids, raw, normalized)]


def write_modal_shape_snapshot(ops, mode_specs, output_dir, periods_s=None,
                               report_prefix="NBC105_V115_modal_shapes"):
    """Export normalized mode vectors for explicitly supplied node/DOF sets.

    ``mode_specs`` is an iterable of dicts with ``mode``, ``dof``, ``axis``
    and floor-ordered ``node_ids``. Modal character labels remain user-reviewed.

    [REF OpenSees 'nodeEigenvector' command (plot-only normalization)]
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for spec in mode_specs:
        shape = normalized_mode_shape(ops, spec["node_ids"], spec["mode"], spec["dof"])
        for item in shape:
            rows.append({**item, "axis_or_component": spec.get("axis", "unspecified"),
                         "period_s": (periods_s[int(spec["mode"]) - 1]
                                      if periods_s and int(spec["mode"]) <= len(periods_s) else ""),
                         "mode_character_review": spec.get("character", "REVIEW actual mode shape")})
    path = out / f"{report_prefix}.csv"
    fields = ["axis_or_component", "mode", "period_s", "mode_character_review", "node", "dof",
              "eigenvector_component", "normalized_component"]
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return str(path)


def period_from_eigenvalue(eigenvalue):
    """Convert a positive eigenvalue lambda=omega**2 to period in seconds. [REF OpenSees 'eigen' command (lambda = omega^2; T = 2*pi/omega)]"""
    value = float(eigenvalue)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Eigenvalue must be finite and positive")
    return 2.0 * math.pi / math.sqrt(value)


def _section_vector(values, count, label):
    if not isinstance(values, (tuple, list)) or len(values) != count:
        raise ValueError(f"{label}: expected {count} components")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in values):
        raise ValueError(f"{label}: numeric components required")
    try:
        result = tuple(float(v) for v in values)
    except OverflowError as exc:
        raise ValueError(f"{label}: nonfinite component") from exc
    if not all(math.isfinite(v) for v in result):
        raise ValueError(f"{label}: nonfinite component")
    return result


def _section_dot(a, b):
    return math.fsum(x*y for x, y in zip(a, b))


def _section_axes(values, label):
    if not isinstance(values, (tuple, list)) or len(values) != 3:
        raise ValueError(f"{label}: three global direction vectors required")
    x, y, z = axes = tuple(_section_vector(v, 3, label) for v in values)
    tol = 1e-8
    if (any(abs(_section_dot(a, b) - float(i == j)) > tol
            for i, a in enumerate(axes) for j, b in enumerate(axes))
            or math.dist((x[1]*y[2]-x[2]*y[1], x[2]*y[0]-x[0]*y[2],
                          x[0]*y[1]-x[1]*y[0]), z) > tol):
        raise ValueError(f"{label}: expected right-handed orthonormal axes")
    return axes


def compare_frame_end_section(*, etabs_values, etabs_axes, etabs_xyz_m,
                              opensees_local_force, opensees_axes,
                              opensees_xyz_m, end, element_type, units,
                              same_section_verified):
    """Compare one reviewed coincident CSI section and ElasticBeam3d end.

    Args:
        etabs_values: CSI P,V2,V3,T,M2,M3 on the positive local-1 face.
        opensees_local_force: Twelve local resisting forces, I then J.
        etabs_axes, opensees_axes: Local unit directions expressed in global
            XYZ (rows), in the same physical configuration.
        etabs_xyz_m, opensees_xyz_m: Actual force reference points in metres,
            not nominal object joints when end offsets are present.
        end: OpenSees end I or J. element_type: ElasticBeam3d only.
        units: Explicit kN-m for both records.
        same_section_verified: Explicit review of element/case/step, section,
            and cut side (including concentrated loads and offsets).
    Returns:
        Global positive-ETABS-face force and moment vectors, and OpenSees
        minus ETABS residuals, ordered FX,FY,FZ,MX,MY,MZ in kN and kN m.
    References:
        [REF docs/source/components/validation/result_interpretation.py.md]
    Limitations:
        Geometry screens are 1e-6 m and 1e-8 for unit axes. No moment
        transport, distributed-load recovery, interpolation, inferred axes,
        other response formulations, or structural acceptance. A matching
        coordinate is not sufficient evidence of the same physical cut.
    """
    if (same_section_verified is not True or element_type != "ElasticBeam3d"
            or units != "kN-m" or end not in ("I", "J")):
        raise ValueError("Reviewed same section, ElasticBeam3d end and kN-m required")
    e = _section_vector(etabs_values, 6, "ETABS force")
    o = _section_vector(opensees_local_force, 12, "OpenSees localForce")
    ea = _section_axes(etabs_axes, "ETABS axes")
    oa = _section_axes(opensees_axes, "OpenSees axes")
    ep = _section_vector(etabs_xyz_m, 3, "ETABS section point")
    op = _section_vector(opensees_xyz_m, 3, "OpenSees end point")
    if math.dist(ep, op) > 1e-6:
        raise ValueError("Different physical section points; verify offsets and loads")
    if math.dist(ea[0], oa[0]) <= 1e-8:
        normal = 1.
    elif math.dist(ea[0], tuple(-v for v in oa[0])) <= 1e-8:
        normal = -1.
    else:
        raise ValueError("Nonparallel section normals")
    # CSI positive M2 compresses +local-3: opposite to right-hand My on +1.
    e = (*e[:4], -e[4], e[5])
    # OpenSees end vectors act on opposite faces; convert to the CSI +1 face.
    sign = normal * (-1. if end == "I" else 1.)
    o = tuple(sign*v for v in (o[:6] if end == "I" else o[6:]))

    def global_vector(values, axes):
        return [math.fsum(values[k+i]*axes[i][j] for i in range(3))
                for k in (0, 3) for j in range(3)]

    eg = global_vector(e, ea)
    og = global_vector(o, oa)
    delta = [b-a for a, b in zip(eg, og)]
    _section_vector(eg, 6, "ETABS global force")
    _section_vector(og, 6, "OpenSees global force")
    _section_vector(delta, 6, "Global force residual")
    return {"etabs_global": eg, "opensees_global": og, "difference": delta,
            "engineering_acceptance": "NOT_CERTIFIED"}
