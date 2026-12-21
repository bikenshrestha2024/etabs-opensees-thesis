"""FVD layout study: which braces carry the dampers, sized on two bases from one common device set.

A layout is one assembled export (its outrigger storey fixes the height) plus a set of brace roles and a
direction:
- roles: CO (core-outrigger diagonals), CO+BT (with the belt truss), CO+CT (with the cap truss), CO+BT+CT;
- direction: X, Y or both (XY), from the plan direction of each diagonal.
Roles come from brace_lot_plan.classify_model_brace_roles and storeys from input_identity, the same functions
the existing FVD lots use. The height scan uses one export per outrigger storey, built with the existing
outrigger_layout builder.

Device values come from one existing sized lot (the user chose the Storey 13 exterior-diagonal set): its
override file is read with device_recording.active_device_catalog, which resolves each device to its
assembled frame. Per direction the set must hold one (K, Cd, alpha); alpha must be common.

Two sizing bases (both are reported for every layout):
- SAME_DEVICE: every device in the layout equals the device set's device of that direction. The device
  count follows the layout, so more braces means more damping.
- EQUAL_TOTAL: per direction, the total horizontal damping coefficient sum(Cd_j cos^(1+alpha) theta_j) equals
  the device set's. theta_j is the diagonal's angle to the horizontal; the cos^(1+alpha) projection is the
  one the repository already uses for diagonal dampers (L010 Korkmaz and Kircil 2026, in
  fvd_outrigger_integration.diagonal_cd). Cd is shared equally per direction, and K keeps the device set's
  ratio rho = K / Cd. This is a simplification: the device set's K came from the L158 series rule
  K = rho Cd (modelling_validation_literature.l158_rho, Eq. 15), where rho itself depends on Cd, the brace
  stiffness and the amplitude; rho is not re-solved per layout here.

Every override file written here is inactive with weight_reviewed false, so mapping_audit.validate_device
refuses activation until a named reviewer signs it. Research layout study only, not a calibration, a device
qualification or NBC 105:2025 acceptance. Units: m, kN, s; K in kN/m; Cd in kN/(m/s)^alpha.

[REF docs/source/components/sections/fvd_layout_study.py.md]
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

ROLE_SETS = {"CO": ("CO",), "CO_BT": ("CO", "BT"), "CO_CT": ("CO", "CT"), "CO_BT_CT": ("CO", "BT", "CT")}
DIRECTIONS = ("X", "Y", "XY")
BASES = ("SAME_DEVICE", "EQUAL_TOTAL")
MODEL = "OpenSees_Complete_Model_Data_V118.json"
STATUS = "LAYOUT_STUDY_CANDIDATE_INACTIVE"
PLANAR_TOL = 1e-6


def diagonal_geometry(xyz_i, xyz_j):
    """Plan axis (X or Y), horizontal cosine and length of one diagonal. [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    dx, dy, dz = (float(b) - float(a) for a, b in zip(xyz_i, xyz_j))
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if not length > 0:
        raise ValueError("Zero-length brace.")
    if abs(dx) <= PLANAR_TOL and abs(dy) > PLANAR_TOL:
        axis = "Y"
    elif abs(dy) <= PLANAR_TOL and abs(dx) > PLANAR_TOL:
        axis = "X"
    else:
        axis = None  # vertical or skewed in plan: not an X or Y diagonal
    return dict(axis=axis, cos_horizontal=math.hypot(dx, dy) / length, length_m=length)


def horizontal_coefficient(cd, alpha, cos_horizontal):
    """Cd cos^(1+alpha) theta: the horizontal damping coefficient of one diagonal (L010 projection). [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    return cd * cos_horizontal ** (1 + alpha)


def candidates(model):
    """Every BRACE of an assembled model with its role, axis and geometry. [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    from components.sections.brace_lot_plan import classify_model_brace_roles
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    roles = classify_model_brace_roles(model)
    segments = Counter(str(f["object"]) for f in model["frames"] if f["category"] == "BRACE")
    out = []
    for tag, frame in enumerate(model["frames"], FRAME_SOLVER_TAG_BASE):
        if frame["category"] != "BRACE":
            continue
        obj = str(frame["object"])
        i, j = (model["nodes"][str(n)] for n in frame["nodes"])
        geo = diagonal_geometry(i, j)
        out.append(dict(object=obj, solver_tag=tag, nodes=[int(n) for n in frame["nodes"]],
                        role=roles[frame["object"]]["role"], z_mid_m=roles[frame["object"]]["z_mid_m"],
                        segments=segments[obj], **geo))
    return out


def device_set(folder):
    """Per-direction K, Cd, alpha and total horizontal coefficient of a sized lot (inactive allowed). [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    from components.nonlinear_time_history.device_recording import active_device_catalog
    folder = Path(folder)
    model = json.loads((folder / MODEL).read_bytes())
    devices = [d for d in active_device_catalog(folder, model["frames"], include_inactive=True) if d["kind"] == "FVD"]
    if not devices:
        raise ValueError(f"No FVD assignment in the device-set folder {folder}.")
    per_axis = {}
    for d in devices:
        geo = diagonal_geometry(model["nodes"][str(d["node_i"])], model["nodes"][str(d["node_j"])])
        if geo["axis"] is None:
            raise ValueError(f"Device {d['source_frame']} is not an X or Y diagonal.")
        p = d["parameters"]
        values = tuple(float(p[k]) for k in ("K", "Cd", "alpha"))
        if not all(math.isfinite(v) and v > 0 for v in values) or values[2] > 1:
            raise ValueError(f"Device {d['source_frame']} needs K > 0, Cd > 0 and 0 < alpha <= 1.")
        entry = per_axis.setdefault(geo["axis"], dict(values=set(), n=0, total=0.0, cos=[]))
        entry["values"].add(values)
        entry["n"] += 1
        entry["total"] += horizontal_coefficient(values[1], values[2], geo["cos_horizontal"])
        entry["cos"].append(geo["cos_horizontal"])
    result = {}
    for axis, entry in sorted(per_axis.items()):
        if len(entry["values"]) != 1:
            raise ValueError(f"The device set holds more than one (K, Cd, alpha) in {axis}; "
                             "a common device set needs one per direction.")
        (k, cd, alpha), = entry["values"]
        result[axis] = dict(K=k, Cd=cd, alpha=alpha, n=entry["n"], horizontal_total=entry["total"])
    if len({v["alpha"] for v in result.values()}) != 1:
        raise ValueError("The device set uses different alpha in X and Y; the layout study needs one alpha.")
    first = devices[0]
    return dict(folder=str(folder.resolve()), model_sha256=_sha256(folder / MODEL), axes=result,
                citation=_citation(folder, first), provenance=first.get("source_provenance"))


def _citation(folder, device):
    from components.sections.mapping_audit import OVERRIDES, read
    config = read(folder, OVERRIDES)
    for key in (f"SOLVER:{device['tag']}", f"FRAME:{device['source_frame']}"):
        if key in config.get("assignments", {}):
            return str(config["assignments"][key].get("citation", ""))
    return ""


def _sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def layout_id(identity, roles, direction):
    """Stable layout name, e.g. S13_CO_BT_XY. [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    storeys = identity.get("outrigger_storeys") or []
    level = "S" + "_".join(f"{s:02d}" for s in storeys) if storeys else "SNONE"
    return f"{level}_{roles}_{direction}"


def enumerate_layouts(model, *, role_sets=tuple(ROLE_SETS), directions=DIRECTIONS):
    """Layouts of one export: each role set and direction with at least one diagonal. [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    from components.model.input_identity import input_identity
    identity = input_identity(model)
    pool = candidates(model)
    layouts, skipped = [], []
    for roles in role_sets:
        for direction in directions:
            chosen = [c for c in pool if c["role"] in ROLE_SETS[roles] and c["axis"] and c["axis"] in direction]
            name = layout_id(identity, roles, direction)
            missing = [r for r in ROLE_SETS[roles] if not any(c["role"] == r for c in chosen)]
            if missing:
                skipped.append(dict(layout=name, reason=f"no {'/'.join(missing)} diagonal in {direction}"))
                continue
            split = sorted({c["object"] for c in chosen if c["segments"] != 1})
            if split:
                skipped.append(dict(layout=name, reason=f"segmented braces need per-segment review: {split[:3]}"))
                continue
            layouts.append(dict(layout=name, roles=roles, direction=direction,
                                outrigger_storeys=identity.get("outrigger_storeys", []),
                                cap_truss_storeys=identity.get("cap_truss_storeys", []),
                                devices=chosen,
                                counts=dict(Counter(c["role"] + "_" + c["axis"] for c in chosen))))
    return dict(identity=identity, layouts=layouts, skipped=skipped)


def size(layout, devices, basis):
    """Per-device K, Cd, alpha for a layout on one basis. [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    if basis not in BASES:
        raise ValueError(f"Basis must be one of {BASES}.")
    axes = devices["axes"]
    missing = sorted({d["axis"] for d in layout["devices"]} - set(axes))
    if missing:
        raise ValueError(f"The device set has no device in {missing}.")
    out = []
    for axis in sorted({d["axis"] for d in layout["devices"]}):
        ref = axes[axis]
        group = [d for d in layout["devices"] if d["axis"] == axis]
        if basis == "SAME_DEVICE":
            cd = ref["Cd"]
        else:
            cd = ref["horizontal_total"] / sum(d["cos_horizontal"] ** (1 + ref["alpha"]) for d in group)
        k = ref["K"] * cd / ref["Cd"]
        out += [dict(d, K=k, Cd=cd, alpha=ref["alpha"],
                     horizontal_coefficient=horizontal_coefficient(cd, ref["alpha"], d["cos_horizontal"]))
                for d in group]
    return out


def overrides(layout, sized, devices, basis, export_sha256):
    """Inactive override file for one layout and basis, keyed FRAME:<object>. [REF docs/source/components/sections/fvd_layout_study.py.md]"""
    run_id = f"{layout['layout']}_{basis}"
    tag = f"FVD_LAYOUT_STUDY:{run_id}"
    citation = f"{tag}; device set: {devices['citation'] or 'see device_set'}; " \
               "EQUAL_TOTAL scaling: L010 cos^(1+alpha) projection; K / Cd of the device set kept (L158 rho not re-solved)"
    assignments = {}
    for d in sized:
        assignments[f"FRAME:{d['object']}"] = dict(
            target="FVD_MAXWELL", citation=citation, status=STATUS, study_role=d["role"], layout_basis=basis,
            parameters=dict(K=d["K"], Cd=d["Cd"], alpha=d["alpha"], weight_reviewed=False,
                            source_provenance=devices.get("provenance")))
    return dict(schema_version=125, active=False, lot=run_id, assignments=assignments,
                layout=dict(id=layout["layout"], roles=layout["roles"], direction=layout["direction"], basis=basis,
                            outrigger_storeys=layout["outrigger_storeys"], counts=layout["counts"],
                            export_model_sha256=export_sha256, device_set_folder=devices["folder"],
                            device_set_model_sha256=devices["model_sha256"]),
                note="Inactive research layout. A named reviewer must check the device values, capacity and "
                     "connections and set weight_reviewed before any NLTHA. Not engineering acceptance.")


def study_entry(override):
    """Run entry in the fvd_study format, so check-lot and the ledger work unchanged. [REF docs/source/components/sections/fvd_study.py.md]"""
    lay = override["layout"]
    alphas = {a["parameters"]["alpha"] for a in override["assignments"].values()}
    return dict(id=override["lot"], lot=f"FVD layout {lay['id']} ({lay['basis']})",
                citation_contains=f"FVD_LAYOUT_STUDY:{override['lot']}",
                expected_device_count=len(override["assignments"]), requires=[],
                alpha=alphas.pop(), levels=lay["outrigger_storeys"], notes=json.dumps(lay["counts"]))
