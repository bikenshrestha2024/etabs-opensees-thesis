"""Frame member actions (axial, shears, torsion, moments) for linear seismic cases.

Recovers OpenSees ``localForce`` end forces of the assembled frame elements and
turns them into internal section actions along each member, so ESM and MRSM
report axial force, shear force (SFD), torsion and bending moment (BMD) per
member, in addition to reactions, drift and displacement. The same tables are
the reference set for later LTHA and NLTHA comparison.

Units: kN and kN m (model kN-m-s). Sign convention (internal actions at a
station x from end i, local OpenSees axes of the element's geomTransf):

    N(x)  = -N_i             tension positive
    Vy(x) = -Vy_i            Vz(x) = -Vz_i
    T(x)  = -T_i
    My(x) = -My_i - x Vz_i
    Mz(x) = -Mz_i + x Vy_i

These follow from the equilibrium of the segment between end i and the cut
with no load inside the span. That holds for the seismic increments of ESM
(floor loads at diaphragm masters, gravity held constant) and for each mode of
MRSM. The end-force residual of every member is reported so a span load or
inconsistent response is visible instead of assumed away.

[REF docs/source/components/shared/member_actions.py.md]
[REF https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html]

Limitations: frame elements only (beams, columns, braces, TBI lintel beams are
not in ``data['frames']``). Wall shells are reported through support reactions
and the wall pier cuts of launcher 44. Local y/z are the OpenSees element axes
from each frame's ``basis``; they are not relabelled as ETABS 2/3 axes. Joint
offsets, when present, are not subtracted from the station length. Results are
solver output, not member design or code acceptance.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np

FRAME_SOLVER_TAG_BASE = 100001
STATIONS = (0.0, 0.25, 0.5, 0.75, 1.0)
COMPONENTS = ("N_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm")
SCHEMA = "nbc105-member-actions-v1"
SIGN_CONVENTION = ("Internal section actions from end i in OpenSees element local axes: "
                   "N tension positive; N=-N_i, Vy=-Vy_i, Vz=-Vz_i, T=-T_i, "
                   "My=-My_i-x*Vz_i, Mz=-Mz_i+x*Vy_i (no load inside the span)")


def frame_members(data):
    """List the assembled frame elements with solver tags, ends and length.

    Args:
        data: Assembled model data (``OpenSees_Complete_Model_Data_V118.json``).

    Returns:
        One dict per frame: solver_tag, source_object, category, section,
        node_i, node_j, length_m, z_mid_m, vecxz.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    nodes = data["nodes"]
    members = []
    for index, frame in enumerate(data["frames"]):
        i, j = (int(n) for n in frame["nodes"])
        a = [float(v) for v in nodes[str(i)]]
        b = [float(v) for v in nodes[str(j)]]
        length = math.dist(a, b)
        if not length > 0:
            raise ValueError(f"Frame {frame.get('object')} has zero length")
        basis = frame.get("basis") or [[], [], []]
        members.append(dict(
            solver_tag=FRAME_SOLVER_TAG_BASE + index, source_object=str(frame.get("object", "")),
            category=str(frame.get("category", "")),
            section=str(frame.get("properties", {}).get("section", "")),
            node_i=i, node_j=j, length_m=length, source_start_m=float(frame.get("start", 0.0)), z_mid_m=0.5 * (a[2] + b[2]),
            vecxz=[float(v) for v in basis[2]] if len(basis) > 2 else []))
    return members


def capture_local_end_forces(ops, members):
    """Read the 12 local end forces of every member from the live domain.

    Returns:
        (m, 12) array ordered N, Vy, Vz, T, My, Mz at end i then end j; a row is
        NaN when the element is absent or does not return 12 values.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    present = set(int(t) for t in ops.getEleTags())
    values = np.full((len(members), 12), np.nan)
    for row, member in enumerate(members):
        tag = member["solver_tag"]
        if tag not in present:
            continue
        if [int(n) for n in ops.eleNodes(tag)] != [member["node_i"], member["node_j"]]:
            raise ValueError(f"Solver element {tag} does not connect frame {member['source_object']} end nodes")
        response = ops.eleResponse(tag, "localForce")
        if response is not None and len(response) == 12:
            values[row] = [float(v) for v in response]
    return values


def section_actions(end_forces, lengths, stations=STATIONS):
    """Internal actions at fractional stations from the end-i forces.

    Args:
        end_forces: (m, 12) local end forces.
        lengths: (m,) member lengths (m).
        stations: fractions of the length from end i.

    Returns:
        (m, len(stations), 6) internal N, Vy, Vz, T, My, Mz.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    f = np.asarray(end_forces, float)
    x = np.asarray(lengths, float)[:, None] * np.asarray(stations, float)[None, :]
    out = np.empty((f.shape[0], len(stations), 6))
    out[:, :, 0] = -f[:, [0]]
    out[:, :, 1] = -f[:, [1]]
    out[:, :, 2] = -f[:, [2]]
    out[:, :, 3] = -f[:, [3]]
    out[:, :, 4] = -f[:, [4]] - x * f[:, [2]]
    out[:, :, 5] = -f[:, [5]] + x * f[:, [1]]
    return out


def end_residuals(end_forces, lengths):
    """Equilibrium residual of each member with no span load (kN, kN m).

    The internal actions carried to end j must equal the end-j forces:
    max over the six components of |S(L) - f_j|.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    f = np.asarray(end_forces, float)
    at_j = section_actions(f, lengths, (1.0,))[:, 0, :]
    return np.max(np.abs(at_j - f[:, 6:12]), axis=1)


def cqc_envelope(modal_values, rho):
    """CQC of signed modal values, component-wise, on the last axes.

    Args:
        modal_values: (n_modes, ...) signed modal responses.
        rho: (n_modes, n_modes) CQC correlation matrix.

    Returns:
        Nonnegative envelope with the trailing shape of ``modal_values``.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    v = np.asarray(modal_values, float)
    r = np.asarray(rho, float)
    flat = v.reshape(v.shape[0], -1)
    total = np.einsum("i...,ij,j...->...", flat, r, flat)
    return np.sqrt(np.clip(total, 0.0, None)).reshape(v.shape[1:])


def action_rows(members, actions, *, case, state, method, basis, stations=STATIONS, residuals=None):
    """Long-format station rows for SFD, BMD, axial and torsion diagrams.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    rows = []
    for m, member in enumerate(members):
        if not np.all(np.isfinite(actions[m])):
            continue
        for s, fraction in enumerate(stations):
            row = dict(method=method, response_case=case, limit_state=state, basis=basis,
                       solver_tag=member["solver_tag"], source_object=member["source_object"],
                       category=member["category"], section=member["section"],
                       station_fraction=fraction, x_m=fraction * member["length_m"])
            if "source_start_m" in member:
                row["source_station_m"] = member["source_start_m"] + row["x_m"]
            row.update({name: float(actions[m, s, k]) for k, name in enumerate(COMPONENTS)})
            if residuals is not None:
                row["end_equilibrium_residual"] = float(residuals[m])
            rows.append(row)
    return rows


def summary_rows(members, actions, *, case, state, method, basis):
    """Per-member peak |action| and the station where it occurs.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    rows = []
    for m, member in enumerate(members):
        if not np.all(np.isfinite(actions[m])):
            continue
        row = dict(method=method, response_case=case, limit_state=state, basis=basis,
                   solver_tag=member["solver_tag"], source_object=member["source_object"],
                   category=member["category"], section=member["section"],
                   node_i=member["node_i"], node_j=member["node_j"],
                   length_m=member["length_m"], z_mid_m=member["z_mid_m"])
        for k, name in enumerate(COMPONENTS):
            s = int(np.argmax(np.abs(actions[m, :, k])))
            row["max_abs_" + name] = float(abs(actions[m, s, k]))
            row["at_fraction_" + name.split("_")[0]] = STATIONS[s]
        rows.append(row)
    return rows


def category_peaks(summary):
    """Largest peak of each action by frame category (BEAM, COLUMN, BRACE ...).

    [REF docs/source/components/shared/member_actions.py.md]
    """
    peaks = {}
    for row in summary:
        group = peaks.setdefault(row["category"] or "UNKNOWN", {"members": 0})
        group["members"] += 1
        for name in COMPONENTS:
            key = "max_abs_" + name
            if key not in group or row[key] > group[key]["value"]:
                group[key] = dict(value=row[key], source_object=row["source_object"],
                                  solver_tag=row["solver_tag"])
    return peaks


def _write_csv(path, rows):
    path = Path(path)
    fields = list(dict.fromkeys(k for row in rows for k in row)) or ["solver_tag"]
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_member_actions(output_dir, prefix, members, actions, *, case, state, method, basis,
                         model_sha256=None, residuals=None, missing=(), notes=()):
    """Write the station table, the per-member peaks and a JSON index.

    Files: ``<prefix>_Member_Actions.csv`` (stations), ``<prefix>_Member_Action_Peaks.csv``
    and ``<prefix>_Member_Actions_Index.json``.

    Returns:
        Tuple of the three paths.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stations = action_rows(members, actions, case=case, state=state, method=method, basis=basis,
                           residuals=residuals)
    peaks = summary_rows(members, actions, case=case, state=state, method=method, basis=basis)
    station_path = _write_csv(out / f"{prefix}_Member_Actions.csv", stations)
    peak_path = _write_csv(out / f"{prefix}_Member_Action_Peaks.csv", peaks)
    finite = [float(r) for r in (residuals if residuals is not None else []) if math.isfinite(r)]
    index = dict(
        schema=SCHEMA, method=method, response_case=case, limit_state=state, basis=basis,
        model_sha256=model_sha256, units="kN, kN m, m", sign_convention=SIGN_CONVENTION,
        stations=list(STATIONS), components=list(COMPONENTS),
        members_reported=len(peaks), members_missing=[int(t) for t in missing],
        max_end_equilibrium_residual=max(finite) if finite else None,
        category_peaks=category_peaks(peaks),
        files=[station_path.name, peak_path.name],
        scope=("Frame members only; wall and slab shells in the matching Shell_Actions files (shell_actions.py). "
               "Solver output for later LTHA/NLTHA comparison; not member design or code acceptance."),
        notes=list(notes))
    index_path = out / f"{prefix}_Member_Actions_Index.json"
    index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
    return station_path, peak_path, index_path


def member_table_name(name):
    """Recognize station CSVs and earlier Studio member tables.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    path = Path(name)
    legacy = ("Native_Member_Actions", "Native_Member_Component_Envelopes")
    return path.suffix == ".csv" and (
        path.stem.endswith("_Member_Actions")
        or any(path.stem == stem or path.stem.startswith(stem + "_") for stem in legacy)
    )
