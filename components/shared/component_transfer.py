"""Component demands and load transfer of one OpenSees state, for gravity, ESM, MRSM and time histories.

[REF docs/source/components/shared/component_transfer.py.md]
[REF OpenSees 'eleForce', 'nodeDisp', 'nodeUnbalance' and 'nodeReaction' commands]

Every table is a linear function of three vectors of the state: the global element end forces ``f``, the nodal
displacements ``u`` and the applied nodal loads ``p``. ``build_plan`` writes that linear map once from the model
geometry and ``evaluate`` applies it to any state, so the same numbers come out of

* gravity: one state (and one increment per load source, ``load_source_paths``);
* ESM: the lateral state minus the frozen gravity state;
* MRSM: one signed state per mode, combined by CQC afterwards, component by component;
* a time history: one state per recorded step.

Tables (kN, m, rad; N tension positive):

``storey_family``  force of the part above a horizontal cut on the part below it, per element family, just above the
                   lower floor (BOTTOM) and just below the upper floor (TOP) of each storey. Moments act about the
                   diaphragm master of the storey's upper floor, projected on the cut.
``diaphragm``      in-plane force the rigid floor passes to each vertical family: V(below) - V(above).
``pier``           N, V, M of the wall piers P1.. and of their planar wall lines P1.1.., with the linear elastic stress
                   at the two ends of each planar piece.
``coupling_beam``  N, V, M at the left face, mid-span and right face of every lintel / spandrel panel, chord rotation.
``brace``          axial force and elongation of every brace (outrigger, belt, cap, generic) for damper sizing.
``floor_path``     net force each element family applies to the joints of a floor, grouped by what stands at the joint.
``joint``          the same transfer joint by joint. The rows of a joint (or joint group) add to zero.
``wall_strain``    (time histories only) vertical strain at the two ends of every planar wall line over the storey and over
                   its lowest panel, and the storey shear strain, from nodal displacements.

Solver results only: not member design, ETABS equivalence or code acceptance. The one-state joint audit with its own
tolerance report stays ``components/validation/nodal_transfer.py`` (launcher 39); the coupled-wall check stays launcher 44.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from contextlib import contextmanager
from importlib import invalidate_caches
from importlib.util import find_spec
from pathlib import Path

import numpy as np

SCHEMA = "component-transfer-v1"
FRAME_SOLVER_TAG_BASE = 100001
LINTEL_TAGS = (9_000_000, 9_500_000, 9_800_000)  # hinge/beam base, rigid-link base, end (components/model/lintel_beam_hinge.py)
TOL = 1e-6
AXES = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
TABLES = ("storey_family", "diaphragm", "pier", "coupling_beam", "brace", "floor_path", "joint")
HEIGHT_TABLES = TABLES[:-1]  # drawn over the height by the result viewers
HISTORY_TABLES = (*TABLES[:-1], "wall_strain")  # every step of a time history; ``joint`` only at stored states
ROLE_FAMILIES = {"CO": "CONVENTIONAL OUTRIGGER", "BT": "BELT TRUSS", "CT": "CAP TRUSS", "BR": "BRACE"}
BRACE_FAMILIES = tuple(ROLE_FAMILIES.values())
VERTICAL = ("COLUMN", "SHEAR WALL", "LINTEL", *BRACE_FAMILIES)
JOINT_ORDER = ("SUPPORT", "COLUMN", "SHEAR WALL", "LINTEL", *BRACE_FAMILIES, "BEAM", "SLAB")
FILES = dict(storey_family="Storey_Family_Actions", diaphragm="Diaphragm_Transfer", pier="Wall_Pier_Actions",
             coupling_beam="Coupling_Beam_Actions", brace="Brace_Damper_Demand", floor_path="Floor_Load_Path",
             joint="Joint_Transfer", wall_strain="Wall_End_Strain")
INDEX_SUFFIX = "Component_Transfer_Index.json"
SIGNS = dict(
    storey_family="force and moment that the part above the cut applies to the part below; Fz positive = tension",
    diaphragm="in-plane force the floor applies to the family (shear just below the floor minus shear just above)",
    pier="as storey_family; N tension positive; M_inplane positive compresses the +axis end (j); end stress tension positive",
    coupling_beam="force of the right part on the left part; V positive up on the left part (as launcher 44); M sagging positive; "
                  "rotation = chord - mean end rotation",
    brace="axial force and elongation positive in tension",
    floor_path="force the family applies to the joints; negative Fz = load delivered downward",
    joint="force the family applies to the joint; APPLIED, DIAPHRAGM, MP_CONSTRAINT and SUPPORT are the actions on the joint",
    wall_strain="tension positive; i and j are the low and high coordinate ends of the wall line; shear strain du/dz + dw/dx")
COVERAGE = (
    ("FVD sizing (stroke, axial velocity, force)", ("brace",), "elongation, pseudo-velocity and axial force of each diagonal"),
    ("Braces: outrigger, belt and cap truss", ("brace", "joint"), "axial force, elongation, force passed to wall and column joints"),
    ("Confined beam", ("member",), "end moments, shear, torsion and axial force at five stations"),
    ("Confined column", ("member", "storey_family"), "axial force with both moments and shears at five stations"),
    ("Confined shear wall (pier and boundary element)", ("pier", "shell"), "N, V, M at the top and bottom of each storey, end stress"),
    ("Shear wall with openings", ("pier", "coupling_beam"), "wall lines either side of each opening and the lintel above it"),
    ("Coupling beam in the wall lintel", ("coupling_beam",), "V, M, N at both faces and mid-span, chord rotation"),
    ("Pier and spandrel alternative", ("pier", "coupling_beam"), "ETABS-style piers P1.. and spandrels S1.."),
    ("Node-to-node transfer", ("member", "joint"), "member end forces and joint equilibrium"),
    ("Element-to-element transfer", ("joint",), "net force of every element family at each shared joint"),
    ("Rigid diaphragm action", ("diaphragm", "storey_family"), "floor force passed to columns, walls and braces"),
    ("Slab self-weight and floor load path", ("floor_path",), "slab to beam, column, wall and brace joints, and onward"),
)
# Force of the part above on the part below: minus the end forces at the lower ends of the elements just above a level,
# plus the end forces at the upper ends of the elements just below it.
_SIGN = dict(BOTTOM=-1.0, TOP=1.0)


@contextmanager
def _own_tree():
    """Import ``components`` from the repository that holds this file.

    A generated ESM runner puts the runtime copy of an exported project first on ``sys.path``; that copy can be older
    than the repository this recorder was loaded from.
    """
    root = Path(__file__).resolve().parents[2]
    try:
        found = find_spec("components.model.wall_sets")
    except ModuleNotFoundError:
        found = None
    if found is not None and Path(found.origin).resolve() == root / "components/model/wall_sets.py":
        yield  # an exported project can sit inside this repository, so the exact file is compared
        return
    held = {k: sys.modules.pop(k) for k in list(sys.modules) if k.split(".")[0] == "components"}
    sys.path.insert(0, str(root))
    invalidate_caches()
    try:
        yield
    finally:
        sys.path.remove(str(root))
        for k in [k for k in sys.modules if k.split(".")[0] == "components"]:
            del sys.modules[k]
        sys.modules.update(held)
        invalidate_caches()


# --------------------------------------------------------------------------- state

def _six(values):
    out = [float(v) for v in values][:6]
    return out + [0.0] * (6 - len(out))


def _element_forces(ops, state):
    pointer = 6 * state["element_pointer"]
    force = np.full(int(pointer[-1]), np.nan)
    for i, tag in enumerate(state["element_tags"].tolist()):
        values = ops.eleForce(tag) or []
        if len(values) == pointer[i + 1] - pointer[i]:
            force[pointer[i]:pointer[i + 1]] = values
    return force


def read_values(ops, state):
    """Element end forces, displacements, applied loads and reactions, in the order of an earlier capture.

    ``ops.reactions()`` is called first: it re-forms every element's resisting force, which a Linear algorithm
    leaves stale after its solve. Elements whose force vector is not six values per node (for example an
    embedded-node tie) are stored as NaN and listed by ``build_plan``.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    ops.reactions()
    nodes = state["node_tags"].tolist()
    return dict(state, element_force=_element_forces(ops, state),
                displacement=np.array([_six(ops.nodeDisp(n)) for n in nodes]),
                applied=np.array([_six(ops.nodeUnbalance(n)) for n in nodes]),
                reaction=np.array([_six(ops.nodeReaction(n)) for n in nodes]))


def capture_state(ops):
    """Topology and response of the open domain as arrays (see ``read_values`` for the response).

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    nodes = np.array(sorted(int(n) for n in ops.getNodeTags()), dtype=np.int64)
    index = {int(n): i for i, n in enumerate(nodes)}
    tags = np.array(sorted(int(t) for t in ops.getEleTags()), dtype=np.int64)
    pointer, members, types = [0], [], []
    for tag in tags.tolist():
        members += [int(n) for n in ops.eleNodes(tag)]
        pointer.append(len(members))
        types.append(str(ops.eleType(tag)))
    fixed = np.zeros((len(nodes), 6), bool)
    for n in ops.getFixedNodes():
        for d in ops.getFixedDOFs(int(n)):
            fixed[index[int(n)], int(d) - 1] = True
    tied = np.zeros((len(nodes), 6), bool)
    retained = np.full(len(nodes), -1, dtype=np.int64)
    for r in sorted({int(v) for v in ops.getRetainedNodes()}):
        for c in {int(v) for v in ops.getConstrainedNodes(r)}:
            retained[index[c]] = r
            for d in ops.getConstrainedDOFs(c, r):
                tied[index[c], int(d) - 1] = True
    return read_values(ops, dict(
        node_tags=nodes, node_xyz=np.array([[float(v) for v in ops.nodeCoord(int(n))] for n in nodes]),
        node_fixed=fixed, node_tied=tied, node_retained=retained,
        element_tags=tags, element_types=np.array(types), element_pointer=np.array(pointer, dtype=np.int64),
        element_nodes=np.array(members, dtype=np.int64)))


def subtract_state(state, baseline):
    """Increment ``state - baseline`` of two captures of the same domain.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    for key in ("node_tags", "element_tags", "element_nodes"):
        if not np.array_equal(state[key], baseline[key]):
            raise ValueError("The two states do not come from the same domain")
    return dict(state, **{key: state[key] - baseline[key]
                          for key in ("displacement", "applied", "reaction", "element_force")})


def save_state(path, state):
    """Write a state as compressed NumPy arrays (all element end forces and nodal values).

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    path = Path(path)
    np.savez_compressed(path, **state)
    return path


def load_state(path):
    """Read a state written by ``save_state``.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    with np.load(Path(path), allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


# --------------------------------------------------------------------------- linear map

class Plan:
    """Tables (row keys and channel names) and the sparse linear map that fills them.

    [REF docs/source/components/shared/component_transfer.py.md]
    """

    def __init__(self, n_force, n_nodes):
        self.offset = dict(f=0, u=n_force, p=n_force + 6 * n_nodes)
        self.width = n_force + 12 * n_nodes
        self.size = 0
        self.tables, self.model = {}, {}
        self.notes, self.unresolved = [], []
        self._chunks = [(np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0))]

    def add(self, row, kind, columns, values):
        columns = np.atleast_1d(np.asarray(columns, dtype=np.int64)) + self.offset[kind]
        self._chunks.append((np.full(columns.size, row, dtype=np.int64), columns,
                             np.broadcast_to(np.asarray(values, float), columns.shape)))

    def freeze(self):
        rows, columns, values = (np.concatenate(part) for part in zip(*self._chunks))
        keep = values != 0.0
        self.rows, self.columns, self.values = rows[keep], columns[keep], values[keep]
        self._chunks = []

    def table(self, name, channels):
        self.tables[name] = dict(keys=[], channels=tuple(channels), first=[])

    def row(self, name, **keys):
        table = self.tables[name]
        start = self.size
        self.size += len(table["channels"])
        table["keys"].append(keys)
        table["first"].append(start)
        return start


def evaluate(plan, element_force, displacement, applied):
    """Channel vector of one state (or one signed mode).

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    x = np.concatenate([np.nan_to_num(np.asarray(element_force, float)).ravel(),
                        np.asarray(displacement, float).ravel(), np.asarray(applied, float).ravel()])
    if x.size != plan.width:
        raise ValueError("The state does not match the plan")
    return np.bincount(plan.rows, weights=plan.values * x[plan.columns], minlength=plan.size)


def table_values(plan, name, values):
    """(rows, channels) array of one table.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    table = plan.tables[name]
    n = len(table["channels"])
    first = np.asarray(table["first"], dtype=np.int64)
    return np.asarray(values)[first[:, None] + np.arange(n)] if len(first) else np.zeros((0, n))


def is_force(channel):
    """True for a channel in kN, kN m or MPa.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    return channel.endswith(("_kN", "_kNm", "_MPa"))


def channel_kinds(plan):
    """'force' for channels in kN, kN m or MPa, else 'displacement', in the order of the channel vector.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    kinds = np.empty(plan.size, dtype="U12")
    for table in plan.tables.values():
        for k, name in enumerate(table["channels"]):
            kinds[np.asarray(table["first"], dtype=np.int64) + k] = "force" if is_force(name) else "displacement"
    return kinds


def _resultant(plan, kind, index, position, centre, sign, targets):
    """Add sign x [F, M about centre] of the six-component values ``index`` to rows {component: [(row, factor)]}."""
    index = np.asarray(index, dtype=np.int64)
    if not len(index):
        return
    x = np.asarray(position, float) - np.asarray(centre, float)
    one = np.ones(len(index))
    terms = {0: [(0, one)], 1: [(1, one)], 2: [(2, one)], 3: [(3, one), (2, x[:, 1]), (1, -x[:, 2])],
             4: [(4, one), (0, x[:, 2]), (2, -x[:, 0])], 5: [(5, one), (1, x[:, 0]), (0, -x[:, 1])]}
    for component, rows in targets.items():
        for row, factor in rows:
            for d, arm in terms[component]:
                plan.add(row, kind, 6 * index + d, sign * factor * arm)


# --------------------------------------------------------------------------- classification

def brace_roles(data, explicit=None):
    """{frame object: family} for every brace; explicit CO/BT/CT/BR roles win over the geometric classifier.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    braces = {str(f["object"]) for f in data["frames"] if f["category"] not in ("BEAM", "COLUMN")}
    roles = dict.fromkeys(braces, "BR")
    if any(f["category"] == "BRACE" for f in data["frames"]):
        with _own_tree():
            from components.sections.brace_lot_plan import classify_model_brace_roles
            roles.update({str(k): v["role"] for k, v in classify_model_brace_roles(data).items()})
    for obj, role in (explicit or {}).items():
        if str(obj) in braces and str(role).strip().upper() in ROLE_FAMILIES:
            roles[str(obj)] = str(role).strip().upper()
    return {obj: ROLE_FAMILIES[role] for obj, role in roles.items()}


def wall_register(data):
    """(wall sets, reviewed lintel objects) of components/model/wall_sets.py and lintel_beam_hinge.py.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    with _own_tree():
        from components.model.lintel_beam_hinge import lintel_objects, spandrel_bay_map
        from components.model.wall_sets import wall_sets
        lintels = lintel_objects()
        return wall_sets(data, lintels, spandrel_bay_map()), lintels


def classify_elements(data, state, roles=None):
    """Family and source object of every element, from its tag and connectivity.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    roles = brace_roles(data, roles)
    frames = {FRAME_SOLVER_TAG_BASE + i: f for i, f in enumerate(data["frames"])}
    cells = {tuple(sorted(int(n) for n in c["nodes"])): c for c in data["shells"]}  # E_SFI_MVLEM_3D reorders its nodes
    family, owner = [], []
    pointer, nodes = state["element_pointer"], state["element_nodes"]
    for i, tag in enumerate(state["element_tags"].tolist()):
        ends = tuple(nodes[pointer[i]:pointer[i + 1]].tolist())
        frame, cell, obj = frames.get(tag), cells.get(tuple(sorted(ends))), ""
        if frame is not None and tuple(int(n) for n in frame["nodes"]) == ends:
            obj = str(frame["object"])
            name = roles.get(obj, frame["category"])
        elif cell is not None:
            obj = str(cell["object"])
            name = "SLAB" if cell["category"] == "FLOOR" else cell["category"]
        else:
            name = "LINTEL" if LINTEL_TAGS[0] <= tag < LINTEL_TAGS[2] else str(state["element_types"][i]).upper()
        family.append(name)
        owner.append(obj)
    return family, owner


# --------------------------------------------------------------------------- plan

class _Mesh:
    """Element and node arrays shared by the table builders."""

    def __init__(self, data, state, family, owner):
        self.data, self.state = data, state
        self.xyz, self.nodes = state["node_xyz"], state["node_tags"]
        self.at = {int(n): i for i, n in enumerate(self.nodes)}
        self.pointer = state["element_pointer"]
        self.slot_node = np.searchsorted(self.nodes, state["element_nodes"])
        self.slot_element = np.repeat(np.arange(len(family)), np.diff(self.pointer))
        self.slot_xyz = self.xyz[self.slot_node]
        self.slot_z = self.slot_xyz[:, 2]
        self.zmin = np.minimum.reduceat(self.slot_z, self.pointer[:-1])
        self.zmax = np.maximum.reduceat(self.slot_z, self.pointer[:-1])
        self.family, self.owner = np.array(family), np.array(owner)
        six = 6 * self.pointer
        self.ok = np.array([np.isfinite(state["element_force"][a:b]).all() for a, b in zip(six[:-1], six[1:])])
        self.registers = None

    def slots(self, element):
        return np.arange(self.pointer[element], self.pointer[element + 1])

    def cut(self, z, side):
        """{family: element ends} at the lower side of a cut just above z, or the upper side of one just below z."""
        if side == "BOTTOM":
            elements, ends = self.ok & (self.zmin <= z + TOL) & (self.zmax > z + TOL), self.slot_z <= z + TOL
        else:
            elements, ends = self.ok & (self.zmax >= z - TOL) & (self.zmin < z - TOL), self.slot_z >= z - TOL
        slots = np.flatnonzero(elements[self.slot_element] & ends)
        names = self.family[self.slot_element[slots]]
        return {str(name): slots[names == name] for name in np.unique(names)}


def _storeys(data):
    floors = sorted(((float(g["master_xyz"][2]), g) for g in data["diaphragms"]), key=lambda t: t[0])
    rows, lower = [], float(data.get("base_z_m", 0.0))
    for z, g in floors:
        rows.append(dict(storey=int(g["storey_number"]), lower=lower, upper=z, master=int(g["master_tag"]),
                         x=float(g["master_xyz"][0]), y=float(g["master_xyz"][1])))
        lower = z
    return rows


def build_plan(data, state, *, roles=None, tables=TABLES):
    """Write the linear map of the requested tables for this model.

    Args:
        data: assembled model data (``OpenSees_Complete_Model_Data_V118.json``).
        state: any capture of the assembled domain (only its topology and force layout are used).
        roles: optional explicit brace roles, ``display_member_roles`` of the model configuration.
        tables: names of the tables to build; leave out ``joint`` for a smaller plan.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    family, owner = classify_elements(data, state, roles)
    plan = Plan(state["element_force"].size, len(state["node_tags"]))
    mesh = _Mesh(data, state, family, owner)
    tags = state["element_tags"]
    plan.unresolved = [int(t) for t in tags[~mesh.ok]]
    if plan.unresolved:
        plan.notes.append(f"{len(plan.unresolved)} elements do not return six end forces per node and are left out of the sums.")
    storeys = _storeys(data)
    plan.model = dict(storeys=len(storeys), elements=len(family), nodes=len(state["node_tags"]),
                      families={name: family.count(name) for name in sorted(set(family))},
                      hinge_lintels=bool(((tags >= LINTEL_TAGS[0]) & (tags < LINTEL_TAGS[1])).any()))
    cuts = {(s["storey"], side): mesh.cut(z, side) for s in storeys
            for side, z in (("BOTTOM", s["lower"]), ("TOP", s["upper"]))}
    if {"pier", "coupling_beam", "floor_path", "joint", "wall_strain"} & set(tables) and any(
            c["category"] == "SHEAR WALL" for c in data["shells"]):
        try:
            mesh.registers = wall_register(data)
        except (FileNotFoundError, KeyError, ValueError) as error:
            plan.notes.append(f"Pier and coupling-beam rows not written: {error}")
    if "storey_family" in tables:
        _add_storeys(plan, mesh, storeys, cuts)
    if "diaphragm" in tables:
        _add_diaphragms(plan, mesh, storeys, cuts)
    if "pier" in tables:
        _add_piers(plan, mesh, storeys)
    if "coupling_beam" in tables:
        _add_lintels(plan, mesh, storeys)
    if "brace" in tables:
        _add_braces(plan, mesh, storeys)
    if "floor_path" in tables or "joint" in tables:
        _add_joints(plan, mesh, storeys, tables)
    if "wall_strain" in tables:
        _add_wall_strains(plan, mesh, storeys)
    plan.freeze()
    return plan


def _add_storeys(plan, mesh, storeys, cuts):
    plan.table("storey_family", AXES)
    level = mesh.xyz[:, 2]
    for s in storeys:
        for side, z in (("BOTTOM", s["lower"]), ("TOP", s["upper"])):
            found, centre = cuts[s["storey"], side], (s["x"], s["y"], z)
            key = dict(storey=s["storey"], cut=side, z_m=z, x_ref_m=s["x"], y_ref_m=s["y"])
            size = {name: len(np.unique(mesh.slot_element[slots])) for name, slots in found.items()}
            rows = {name: plan.row("storey_family", **key, family=name, elements=size[name]) for name in sorted(found)}
            total = plan.row("storey_family", **key, family="TOTAL", elements=sum(size.values()))
            for name, slots in found.items():
                _resultant(plan, "f", slots, mesh.slot_xyz[slots], centre, _SIGN[side],
                           {d: [(rows[name] + d, 1.0), (total + d, 1.0)] for d in range(6)})
            above = np.flatnonzero(level > z + TOL if side == "BOTTOM" else level >= z - TOL)
            row = plan.row("storey_family", **key, family="APPLIED_ABOVE", elements=0)
            _resultant(plan, "p", above, mesh.xyz[above], centre, 1.0, {d: [(row + d, 1.0)] for d in range(6)})


def _add_diaphragms(plan, mesh, storeys, cuts):
    plan.table("diaphragm", ("Fx_kN", "Fy_kN", "Mz_kNm"))
    pick = (0, 1, 5)
    for k, s in enumerate(storeys):
        below = cuts[s["storey"], "TOP"]
        above = cuts[storeys[k + 1]["storey"], "BOTTOM"] if k + 1 < len(storeys) else {}
        centre = (s["x"], s["y"], s["upper"])
        key = dict(floor=s["storey"], z_m=s["upper"], master_node=s["master"])
        rows = {name: plan.row("diaphragm", **key, family=name) for name in sorted(set(below) | set(above))}
        total = plan.row("diaphragm", **key, family="TOTAL")
        for part in (below, above):
            for name, slots in part.items():
                _resultant(plan, "f", slots, mesh.slot_xyz[slots], centre, 1.0,
                           {d: [(rows[name] + i, 1.0), (total + i, 1.0)] for i, d in enumerate(pick)})
        at = np.flatnonzero(np.abs(mesh.xyz[:, 2] - s["upper"]) < TOL)
        row = plan.row("diaphragm", **key, family="APPLIED_AT_FLOOR")
        _resultant(plan, "p", at, mesh.xyz[at], centre, 1.0, {d: [(row + i, 1.0)] for i, d in enumerate(pick)})


def _wall_thickness(data):
    return {str(c["object"]): float(c["properties"]["thickness"]) for c in data["shells"] if c["category"] == "SHEAR WALL"}


def _walls_by_object(mesh):
    out = defaultdict(list)
    for e in np.flatnonzero((mesh.family == "SHEAR WALL") & mesh.ok).tolist():
        out[str(mesh.owner[e])].append(e)
    return out


def _add_piers(plan, mesh, storeys):
    plan.table("pier", ("N_kN", "V_X_kN", "V_Y_kN", "M_X_kNm", "M_Y_kNm", "T_kNm", "V_inplane_kN", "M_inplane_kNm",
                        "end_i_stress_MPa", "end_j_stress_MPa"))
    if mesh.registers is None:
        return
    thickness, by_object = _wall_thickness(mesh.data), _walls_by_object(mesh)
    for name, row in mesh.registers[0].items():
        if row["kind"] not in ("PIER", "PIER_WALL_LINE"):
            continue
        elements = np.array([e for obj in row["objects"] for e in by_object.get(str(obj), ())], dtype=np.int64)
        for s in storeys:
            for side, z in (("BOTTOM", s["lower"]), ("TOP", s["upper"])):
                level = mesh.zmin if side == "BOTTOM" else mesh.zmax
                strips, slots = [], []
                for e in elements[np.abs(level[elements] - z) <= TOL]:
                    ends = mesh.slots(e)
                    ends = ends[np.abs(mesh.slot_z[ends] - z) <= TOL]
                    if len(ends) == 2:
                        strips.append((*mesh.slot_xyz[ends], thickness[str(mesh.owner[e])]))
                        slots += ends.tolist()
                if strips:
                    _add_pier_cut(plan, mesh, dict(set=name, kind=row["kind"], storey=s["storey"], cut=side, z_m=z),
                                  strips, np.array(slots))


def _add_pier_cut(plan, mesh, key, strips, slots):
    a, b = np.array([s[0] for s in strips]), np.array([s[1] for s in strips])
    t = np.array([s[2] for s in strips])
    run = np.linalg.norm(b - a, axis=1)
    area = float((run * t).sum())
    centre = (0.5 * (a + b) * (run * t)[:, None]).sum(axis=0) / area
    key.update(area_m2=area, cx_m=float(centre[0]), cy_m=float(centre[1]), axis="", length_m="", thickness_m="", inertia_m4="")
    line = key["kind"] == "PIER_WALL_LINE"
    if line:
        axis = int(np.ptp(np.r_[a[:, 1], b[:, 1]]) > np.ptp(np.r_[a[:, 0], b[:, 0]]))
        ends = np.c_[a[:, axis], b[:, axis]]
        inertia = float((t * run ** 3 / 12.0 + t * run * (ends.mean(axis=1) - centre[axis]) ** 2).sum())
        key.update(axis="XY"[axis], length_m=float(np.ptp(ends)), thickness_m=float(t.max()), inertia_m4=inertia)
    row = plan.row("pier", **key)
    targets = {d: [(row + channel, 1.0)] for d, channel in {0: 1, 1: 2, 2: 0, 3: 3, 4: 4, 5: 5}.items()}
    if line:
        bending, sense = (4, 1.0) if axis == 0 else (3, -1.0)  # the moment that compresses the +axis end
        targets[axis].append((row + 6, 1.0))
        targets[2] += [(row + 8, 1e-3 / area), (row + 9, 1e-3 / area)]
        targets[bending] += [(row + 7, sense), (row + 8, 1e-3 * sense * (centre[axis] - ends.min()) / inertia),
                             (row + 9, -1e-3 * sense * (ends.max() - centre[axis]) / inertia)]
    _resultant(plan, "f", slots, mesh.slot_xyz[slots], centre, _SIGN[key["cut"]], targets)


def _add_wall_strains(plan, mesh, storeys):
    plan.table("wall_strain", ("storey_i_strain", "storey_j_strain", "panel_i_strain", "panel_j_strain", "shear_strain"))
    if mesh.registers is None:
        return
    by_object = _walls_by_object(mesh)
    for name, row in mesh.registers[0].items():
        if row["kind"] != "PIER_WALL_LINE":
            continue
        slots = [s for obj in row["objects"] for e in by_object.get(str(obj), ()) for s in mesh.slots(e)]
        nodes = np.unique(mesh.slot_node[slots]) if slots else np.zeros(0, np.int64)
        xyz = mesh.xyz[nodes]
        for s in storeys:
            here = (xyz[:, 2] >= s["lower"] - TOL) & (xyz[:, 2] <= s["upper"] + TOL)
            levels = np.unique(np.round(xyz[here, 2], 6))
            if len(levels) < 2 or abs(levels[0] - s["lower"]) > 1e-5 or abs(levels[-1] - s["upper"]) > 1e-5:
                continue
            axis = int(np.ptp(xyz[here, 1]) > np.ptp(xyz[here, 0]))
            corner = {}
            for level in (levels[0], levels[1], levels[-1]):
                line = nodes[here & (np.abs(xyz[:, 2] - level) < 1e-5)]
                order = line[np.argsort(mesh.xyz[line, axis])]
                corner[level] = (int(order[0]), int(order[-1]))
            (i0, j0), (i1, j1), (ip, jp) = corner[levels[0]], corner[levels[-1]], corner[levels[1]]
            height, panel = levels[-1] - levels[0], levels[1] - levels[0]
            length = float(mesh.xyz[j0, axis] - mesh.xyz[i0, axis])
            at = plan.row("wall_strain", set=name, storey=s["storey"], axis="XY"[axis], length_m=length,
                          height_m=float(height), panel_height_m=float(panel))
            for k, (top, bottom, h) in enumerate(((i1, i0, height), (j1, j0, height), (ip, i0, panel), (jp, j0, panel))):
                plan.add(at + k, "u", [6 * top + 2, 6 * bottom + 2], [1.0 / h, -1.0 / h])
            plan.add(at + 4, "u", 6 * np.array([i1, j1, i0, j0]) + axis, np.array([1, 1, -1, -1]) * 0.5 / height)
            plan.add(at + 4, "u", 6 * np.array([j1, j0, i1, i0]) + 2, np.array([1, 1, -1, -1]) * 0.5 / length)


def _add_lintels(plan, mesh, storeys):
    plan.table("coupling_beam", ("V_left_kN", "V_mid_kN", "V_right_kN", "M_left_kNm", "M_mid_kNm", "M_right_kNm",
                                 "N_left_kN", "N_mid_kN", "N_right_kN", "V_out_mid_kN", "chord_rad", "rotation_rad"))
    if mesh.registers is None:
        return
    sets, register = mesh.registers
    home = {str(o): name for name, row in sets.items() if row["kind"] == "PIER" for o in row["objects"]}
    spandrel = {str(o): name for name, row in sets.items() if row["kind"] == "SPANDREL" for o in row["objects"]}
    corners, piers = defaultdict(set), defaultdict(set)
    for cell in mesh.data["shells"]:
        obj = str(cell["object"])
        if cell["category"] == "SHEAR WALL":
            (corners[obj] if obj in register else piers[home.get(obj, "")]).update(int(n) for n in cell["nodes"])
    tags = mesh.state["element_tags"]
    hinges = np.flatnonzero((tags >= LINTEL_TAGS[0]) & (tags < LINTEL_TAGS[1]) & mesh.ok)
    thickness, panels = _wall_thickness(mesh.data), _walls_by_object(mesh)
    floors = {round(s["upper"], 6): s["storey"] for s in storeys}
    for obj in sorted(corners, key=int):
        ids = np.array(sorted(corners[obj]))
        p = mesh.xyz[[mesh.at[n] for n in ids]]
        axis = int(np.ptp(p[:, 1]) > np.ptp(p[:, 0]))
        low, high = float(p[:, axis].min()), float(p[:, axis].max())
        bottom, top, length = float(p[:, 2].min()), float(p[:, 2].max()), high - low
        middle = min(np.unique(np.round(p[:, axis], 6)).tolist(), key=lambda v: abs(v - 0.5 * (low + high)))
        jamb = {}
        for side, s0 in (("left", low), ("right", high)):
            line = np.flatnonzero(np.abs(p[:, axis] - s0) < TOL)
            jamb[side] = (int(ids[line[np.argmin(p[line, 2])]]), int(ids[line[np.argmax(p[line, 2])]]))
        homes = {side: next((name for name, ns in piers.items() if set(pair) <= ns), "") for side, pair in jamb.items()}
        row = plan.row("coupling_beam", object=obj, spandrel=spandrel.get(obj, ""), bay=register[obj].get("bay", ""),
                       storey=floors.get(round(top, 6), ""), axis="XY"[axis], left_pier=homes["left"],
                       right_pier=homes["right"], z_bottom_m=bottom, z_top_m=top, s_left_m=low, s_mid_m=middle,
                       s_right_m=high, ln_m=length, depth_m=top - bottom, tw_m=thickness[obj],
                       representation="SHELL" if panels.get(obj) else "BEAM_HINGE")
        bending, sense = (3, 1.0) if axis else (4, -1.0)  # sagging positive
        for station, s0 in enumerate((low, middle, high)):
            centre = np.array([p[0, 0], p[0, 1], 0.5 * (bottom + top)])
            centre[axis] = s0
            first = s0 <= low + TOL
            slots = (_panel_ends(mesh, panels[obj], axis, s0, first) if panels.get(obj)
                     else _hinge_ends(mesh, hinges, axis, centre, station))
            targets = {2: [(row + station, 1.0)], bending: [(row + 3 + station, sense)], axis: [(row + 6 + station, 1.0)]}
            if station == 1:
                targets[1 - axis] = [(row + 9, 1.0)]
            left_end = first if panels.get(obj) else station < 2  # hinge: node i of the zero-length spring
            _resultant(plan, "f", slots, mesh.slot_xyz[slots], centre, -1.0 if left_end else 1.0, targets)
        for side, sign in (("left", -1.0), ("right", 1.0)):
            lower, upper = (mesh.at[n] for n in jamb[side])
            height = float(mesh.xyz[upper, 2] - mesh.xyz[lower, 2])
            for channel in (10, 11):
                plan.add(row + channel, "u", [6 * lower + 2, 6 * upper + 2], 0.5 * sign / length)
            # minus the mean jamb rotation; the jamb line turns by -(u_top - u_bottom)/height in the wall plane
            plan.add(row + 11, "u", [6 * upper + axis, 6 * lower + axis], [0.5 / height, -0.5 / height])


def _panel_ends(mesh, panels, axis, s0, first):
    """Ends on the cut of the lintel panels right of it (first cut) or left of it (the others)."""
    slots = []
    for e in panels:
        ends = mesh.slots(e)
        s = mesh.slot_xyz[ends, axis]
        if (s.mean() > s0) == first:
            slots += ends[np.abs(s - s0) < TOL].tolist()
    return np.array(slots, dtype=np.int64)


def _hinge_ends(mesh, hinges, axis, centre, station):
    """End on the cut of the lintel beam (faces) or of its zero-length spring (mid-span)."""
    for e in hinges:
        ends = mesh.slots(e)
        q = mesh.slot_xyz[ends]
        if np.any(np.abs(q[:, [1 - axis, 2]] - centre[[1 - axis, 2]]) > TOL):
            continue
        on = ends[np.abs(q[:, axis] - centre[axis]) < TOL]
        if (np.ptp(q[:, axis]) < TOL) == (station == 1) and len(on):
            return on[:1]
    return np.zeros(0, dtype=np.int64)


def _add_braces(plan, mesh, storeys):
    plan.table("brace", ("N_kN", "elongation_m", "horizontal_X_kN", "horizontal_Y_kN", "vertical_kN"))
    stands = defaultdict(set)
    for node, element in zip(mesh.slot_node.tolist(), mesh.slot_element.tolist()):
        stands[node].add(str(mesh.family[element]))

    def joint(node):
        return next((k for k in ("SHEAR WALL", "COLUMN", "BEAM", "SLAB") if k in stands[node]), "")
    for e in np.flatnonzero(np.isin(mesh.family, BRACE_FAMILIES) & mesh.ok).tolist():
        i, j = mesh.slot_node[mesh.slots(e)[[0, -1]]].tolist()
        a, b, end = mesh.xyz[i], mesh.xyz[j], int(mesh.slots(e)[-1])
        length = float(np.linalg.norm(b - a))
        axis, z = (b - a) / length, float(0.5 * (a[2] + b[2]))
        row = plan.row("brace", solver_tag=int(mesh.state["element_tags"][e]), object=str(mesh.owner[e]),
                       family=str(mesh.family[e]),
                       storey=next((s["storey"] for s in storeys if s["lower"] - TOL < z <= s["upper"] + TOL), ""),
                       node_i=int(mesh.nodes[i]), node_j=int(mesh.nodes[j]), joint_i=joint(i), joint_j=joint(j), z_mid_m=z,
                       length_m=length, cos_horizontal=float(np.hypot(axis[0], axis[1])), cos_vertical=float(abs(axis[2])))
        plan.add(row, "f", 6 * end + np.arange(3), axis)
        plan.add(row + 1, "u", np.r_[6 * j + np.arange(3), 6 * i + np.arange(3)], np.r_[axis, -axis])
        for d in range(3):
            plan.add(row + 2 + d, "f", 6 * end + d, 1.0)


def _add_joints(plan, mesh, storeys, tables):
    fixed, tied = mesh.state["node_fixed"], mesh.state["node_tied"]
    masters = {int(g["master_tag"]) for g in mesh.data["diaphragms"]}
    lintels = set(mesh.registers[1]) if mesh.registers else set()
    label = np.array(["LINTEL" if f == "SHEAR WALL" and o in lintels else f for f, o in zip(mesh.family, mesh.owner)])
    slots = np.flatnonzero(mesh.ok[mesh.slot_element])
    slots = slots[np.argsort(mesh.slot_node[slots], kind="stable")]
    nodes, start = np.unique(mesh.slot_node[slots], return_index=True)
    floors = {round(s["upper"], 6): s["storey"] for s in storeys}
    floors[round(storeys[0]["lower"], 6)] = 0
    for name, channels in (("floor_path", AXES[:3]), ("joint", AXES)):
        if name in tables:
            plan.table(name, channels)
    groups = defaultdict(lambda: dict(nodes=[], sources=defaultdict(list), actions=defaultdict(list)))
    for n, here in zip(nodes.tolist(), np.split(slots, start[1:])):
        elements = mesh.slot_element[here]
        names, z = label[elements], mesh.xyz[n, 2]
        present = sorted(set(names.tolist()))
        ties = "DIAPHRAGM" if int(mesh.state["node_retained"][n]) in masters else "MP_CONSTRAINT"
        actions = [(name, np.flatnonzero(mask)) for name, mask in ((ties, tied[n]), ("SUPPORT", fixed[n])) if mask.any()]
        kind = ("SUPPORT" if fixed[n, 2] and not tied[n].any()
                else next((k for k in JOINT_ORDER if k in present), "OTHER"))
        floor = floors.get(round(float(z), 6))
        if floor is not None:
            group = groups[floor, kind]
            group["nodes"].append(n)
            for slot, e, name in zip(here.tolist(), elements.tolist(), names.tolist()):
                side = "" if name not in VERTICAL else " ABOVE" if mesh.zmin[e] >= z - TOL else " BELOW"
                group["sources"][name + side].append(slot)
            for name, dofs in actions:
                group["actions"][name].append((n, here, dofs))
        if "joint" in tables and len(present) > 1:
            _add_joint(plan, mesh, n, here, names, present, actions, "" if floor is None else floor, kind)
    order = {name: i for i, name in enumerate(JOINT_ORDER)}
    for (floor, kind), group in sorted(groups.items(), key=lambda t: (t[0][0], order.get(t[0][1], 99))):
        if "floor_path" not in tables:
            break
        key = dict(floor=floor, joint=kind, joints=len(group["nodes"]))
        for name in sorted(group["sources"]):
            row = plan.row("floor_path", **key, source=name)
            for d in range(3):
                plan.add(row + d, "f", 6 * np.array(group["sources"][name]) + d, -1.0)
        row = plan.row("floor_path", **key, source="APPLIED")
        for d in range(3):
            plan.add(row + d, "p", 6 * np.array(group["nodes"]) + d, 1.0)
        for name, items in sorted(group["actions"].items()):
            row = plan.row("floor_path", **key, source=name)
            for n, here, dofs in items:
                _constraint_force(plan, row, n, here, dofs[dofs < 3])


def _add_joint(plan, mesh, n, here, names, present, actions, floor, kind):
    x, y, z = mesh.xyz[n].tolist()
    key = dict(node=int(mesh.nodes[n]), x_m=x, y_m=y, z_m=z, floor=floor, joint=kind)
    for name in present:
        mine = here[names == name]
        row = plan.row("joint", **key, source=name, elements=len(mine))
        for d in range(6):
            plan.add(row + d, "f", 6 * mine + d, -1.0)
    row = plan.row("joint", **key, source="APPLIED", elements=0)
    for d in range(6):
        plan.add(row + d, "p", 6 * n + d, 1.0)
    for name, dofs in actions:
        _constraint_force(plan, plan.row("joint", **key, source=name, elements=0), n, here, dofs)


def _constraint_force(plan, row, n, here, dofs):
    """Constraint or support force on node n: what the elements need there minus the applied load."""
    for d in dofs.tolist():
        plan.add(row + d, "p", 6 * n + d, -1.0)
        plan.add(row + d, "f", 6 * here + d, 1.0)


# --------------------------------------------------------------------------- checks

def closure(plan, values):
    """Largest storey-cut and floor-transfer difference from the applied load, kN, of one channel vector.

    Meaningful for a state or one signed mode, not for a CQC envelope.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    out = {}
    for name, against, key, n in (("storey_family", "APPLIED_ABOVE", "max_storey_cut_minus_applied_kN", 3),
                                  ("diaphragm", "APPLIED_AT_FLOOR", "max_floor_transfer_minus_applied_kN", 2)):
        if name in plan.tables:
            block = table_values(plan, name, values)[:, :n]
            names = np.array([row["family"] for row in plan.tables[name]["keys"]])
            out[key] = float(np.abs(block[names == "TOTAL"] - block[names == against]).max(initial=0.0))
            if name == "storey_family":
                out["largest_cut_force_kN"] = float(np.abs(block[names == "TOTAL"]).max(initial=0.0))
    return out


def balance_checks(plan, state, values):
    """Free-joint residual of one state together with the closures of its channel vector.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    total = np.zeros((len(state["node_tags"]), 6))
    slot_node = np.searchsorted(state["node_tags"], state["element_nodes"])
    np.add.at(total, slot_node, np.nan_to_num(state["element_force"]).reshape(-1, 6))
    connected = np.zeros(len(total), bool)
    connected[slot_node] = True  # a diaphragm master carries no element
    free = ~state["node_fixed"] & ~state["node_tied"] & connected[:, None]
    residual = np.abs(np.where(free, total - state["applied"], 0.0))
    return dict(max_free_joint_force_residual_kN=float(residual[:, :3].max(initial=0.0)),
                max_free_joint_moment_residual_kNm=float(residual[:, 3:].max(initial=0.0)),
                elements_left_out=len(plan.unresolved), **closure(plan, values))


# --------------------------------------------------------------------------- output

def _text(value):
    if isinstance(value, (float, np.floating)):
        return f"{value:.8g}" if math.isfinite(value) else ""
    return "" if value is None else value


def write_tables(output_dir, prefix, plan, values, *, case, state, method, basis, model_sha256=None, period_s=None,
                 velocity=None, displacement_factor=1.0, checks=None, notes=(), extra_files=()):
    """Write one CSV per table and ``<prefix>_Component_Transfer_Index.json``; return the paths, index last.

    Args:
        values: channel vector (a state, an increment or a combined envelope).
        period_s: period used for the brace pseudo-velocity 2 pi/T when ``velocity`` is not given.
        velocity: optional channel vector of omega times displacement (CQC of the modal pseudo-velocities).
        displacement_factor: elastic to design displacement (NBC 105:2025 5.5.1), written as separate design columns.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    head = dict(method=method, response_case=case, limit_state=state, basis=basis)
    paths, peaks = {}, {}
    for name, table in plan.tables.items():
        block = table_values(plan, name, values)
        extra = {}
        if name == "brace":
            extra["design_elongation_m"] = block[:, 1] * displacement_factor
            speed = (table_values(plan, name, velocity)[:, 1] if velocity is not None
                     else np.abs(block[:, 1]) * 2.0 * math.pi / period_s if period_s else None)
            if speed is not None:
                extra.update(pseudo_velocity_m_per_s=speed, design_pseudo_velocity_m_per_s=speed * displacement_factor)
        elif name == "coupling_beam":
            extra["design_rotation_rad"] = block[:, 11] * displacement_factor
        full = np.column_stack([block, *extra.values()]) if extra else block
        path = out / f"{prefix}_{FILES[name]}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow([*head, *(table["keys"][0] if table["keys"] else ()), *table["channels"], *extra])
            for key, row in zip(table["keys"], full):
                writer.writerow([*head.values(), *map(_text, key.values()), *map(_text, row)])
        paths[name] = path
        if len(block):
            peaks[name] = {c: float(v) for c, v in zip((*table["channels"], *extra), np.abs(full).max(axis=0))}
    elsewhere = dict(member=f"{prefix}_Member_Actions.csv", shell=f"{prefix}_Shell_Actions.csv")
    index = dict(
        schema=SCHEMA, **head, model_sha256=model_sha256, units="kN, kN m, m, rad, MPa", sign_convention=SIGNS,
        displacement_factor=displacement_factor, pseudo_velocity_period_s=period_s, model=plan.model, balance_checks=checks,
        tables={name: dict(file=path.name, rows=len(plan.tables[name]["keys"]), channels=list(plan.tables[name]["channels"]),
                           peak_abs=peaks.get(name)) for name, path in paths.items()},
        coverage=[dict(topic=topic, channels=text, files=[paths[t].name if t in paths else elsewhere[t]
                                                          for t in tables if t in paths or t in elsewhere])
                  for topic, tables, text in COVERAGE],
        extra_files=[Path(f).name for f in extra_files],
        scope="Solver output for component design, load-path review and time-history comparison; not design or code acceptance.",
        notes=[*plan.notes, *notes])
    index_path = out / f"{prefix}_{INDEX_SUFFIX}"
    index_path.write_text(json.dumps(index, indent=2, allow_nan=False), encoding="utf-8")
    return [*paths.values(), *map(Path, extra_files), index_path]


def record(output_dir, prefix, data, response, *, baseline=None, roles=None, **labels):
    """Tables and state archive of one captured response, minus ``baseline`` when given.

    ``labels`` are the keyword arguments of ``write_tables``. The archive ``<prefix>_Response_State.npz`` keeps every
    element end force, displacement, applied load and reaction for later use (``load_state``).

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    plan = build_plan(data, response, roles=roles)
    change = response if baseline is None else subtract_state(response, baseline)
    values = evaluate(plan, change["element_force"], change["displacement"], change["applied"])
    archive = save_state(Path(output_dir) / f"{prefix}_Response_State.npz", change)
    return write_tables(output_dir, prefix, plan, values, checks=balance_checks(plan, change, values),
                        extra_files=[archive], **labels)


def record_gravity(ops, output_dir, prefix, data, factors, *, roles=None, notes=(), **labels):
    """``record`` for a solved gravity case, plus the load path of every load source.

    Args:
        factors: {load pattern: factor} of the solved case, see ``load_sources``.

    The load path solves one increment per source on the open domain and then returns it to the gravity state. If that
    step fails, the tables of the gravity state are still written and the index says why.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    response = capture_state(ops)
    plan = build_plan(data, response, roles=roles)
    values = evaluate(plan, response["element_force"], response["displacement"], response["applied"])
    extra = [save_state(Path(output_dir) / f"{prefix}_Response_State.npz", response)]
    try:
        sources = load_sources(data, response, factors)
        paths = load_source_paths(ops, plan, response, sources)
        extra += write_source_paths(output_dir, prefix, plan, paths, sources, case=labels["case"], reference=values)
    except (KeyError, RuntimeError) as error:
        notes = [*notes, f"Load path by source not written: {error!r}"]
    return write_tables(output_dir, prefix, plan, values, checks=balance_checks(plan, response, values),
                        extra_files=extra, notes=notes, **labels)


def record_modal(output_dir, prefix, plan, modal_values, *, omega, rho, force_scale, **labels):
    """CQC envelope tables from the signed channel vectors of every mode (MRSM).

    Force channels are multiplied by ``force_scale`` (NBC 105:2025 7.5), displacements are not. The archive
    ``<prefix>_Modal_Component_Values.npz`` keeps the signed, unscaled modal values of every table but ``joint``, in the
    row and channel order of the CSV files, so that correlated actions can be combined later.

    [REF docs/source/components/shared/component_transfer.py.md]
    [REF Wilson, Der Kiureghian and Bayo (1981), doi:10.1002/eqe.4290090207]
    """
    modal, rho, omega = (np.asarray(v, float) for v in (modal_values, rho, omega))

    def cqc(values):
        return np.sqrt(np.clip(((rho @ values) * values).sum(axis=0), 0.0, None))
    closures = [closure(plan, row) for row in modal]
    checks = {f"largest_modal_{key}": max(row[key] for row in closures) for key in closures[0]}
    archive = Path(output_dir) / f"{prefix}_Modal_Component_Values.npz"
    np.savez_compressed(archive, omega_rad_s=omega, cqc_correlation=rho, force_scale=force_scale,
                        **{name: np.stack([table_values(plan, name, row) for row in modal])
                           for name in plan.tables if name != "joint"})
    return write_tables(output_dir, prefix, plan, cqc(modal) * np.where(channel_kinds(plan) == "force", force_scale, 1.0),
                        velocity=cqc(modal * omega[:, None]), checks=checks, extra_files=[archive], **labels)


def table_name(filename):
    """Table key of a file written by ``write_tables``, or '' (used by the result viewers).

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    stem = Path(str(filename)).stem
    return next((name for name, suffix in FILES.items() if stem.endswith("_" + suffix)), "")


# --------------------------------------------------------------------------- height diagrams (result viewers)

# One fixed colour per element family; the order keeps neighbours apart for colour-blind readers.
FAMILY_COLOURS = {
    "COLUMN": "#257DE0", "SHEAR WALL": "#F47230", "LINTEL": "#00B894", "BEAM": "#F2A600", "CONVENTIONAL OUTRIGGER": "#EE7FAC",
    "BELT TRUSS": "#008A17", "CAP TRUSS": "#6A4CE2", "BRACE": "#EC4647", "TOTAL": "#191919"}


def component_figure(path):
    """Draw one component-transfer table over the building height.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    from matplotlib.figure import Figure

    table = table_name(path)
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if table not in HEIGHT_TABLES or not rows:
        raise ValueError("Choose a storey, floor, pier, coupling-beam or brace table. The joint table has no height diagram.")
    if "cut" in rows[0]:
        rows = [row for row in rows if row["cut"] == "BOTTOM"]
    height, height_label, series, columns = "z_m", "Height above base (m)", "family", 3
    if table == "pier":
        series = "set"
        piers = [row["set"] for row in rows if row["kind"] == "PIER" and row["storey"] == rows[0]["storey"]]
        columns = len(piers)
        panels = [(f"{pier}: {label}", channel, 1.0, lambda row, pier=pier: row["set"].startswith(pier + "."))
                  for channel, label in (("V_inplane_kN", "shear (kN)"), ("M_inplane_kNm", "moment (kN·m)"), ("N_kN", "axial (kN)"))
                  for pier in piers]
    elif table == "coupling_beam":
        height, series = "z_top_m", "spandrel"
        panels = [("Shear at mid-span (kN)", "V_mid_kN", 1.0, None), ("Moment at the left face (kN·m)", "M_left_kNm", 1.0, None),
                  ("Design rotation (mrad)", "design_rotation_rad", 1e3, None)]
    elif table == "brace":
        height = "z_mid_m"
        panels = [("Axial force (kN)", "N_kN", 1.0, None), ("Design elongation (mm)", "design_elongation_m", 1e3, None),
                  ("Design pseudo-velocity (mm/s)", "design_pseudo_velocity_m_per_s", 1e3, None)]
        panels = [panel for panel in panels if panel[1] in rows[0]]
        columns = len(panels)
    elif table == "floor_path":
        height, height_label, series = "floor", "Storey", "joint"
        panels = [(title, "Fz_kN", 1.0, lambda row, ends=ends: row["source"].endswith(ends)) for title, ends in (
            ("Slab onto joints, Fz (kN)", "SLAB"), ("Beams onto joints, Fz (kN)", "BEAM"), ("Elements below onto joints, Fz (kN)", " BELOW"))]
    else:
        last = ("Axial (kN)", "Fz_kN") if table == "storey_family" else ("Torque (kN·m)", "Mz_kNm")
        panels = [(label, channel, 1.0, lambda row: not row["family"].startswith("APPLIED"))
                  for label, channel in (("Force X (kN)", "Fx_kN"), ("Force Y (kN)", "Fy_kN"), last)]

    figure = Figure(figsize=(10.4, 6.4 if len(panels) <= 3 else 9.6), layout="constrained")
    figure.suptitle(f"{Path(path).stem.replace('_', ' ')}\n{rows[0]['basis'].replace('_', ' ')}", fontsize=11, color="#191919")
    handles, largest = {}, max(abs(factor * float(row[channel])) for _, channel, factor, _ in panels for row in rows)
    axes = figure.subplots(-(-len(panels) // columns), columns, sharey=True, squeeze=False)
    for axis, (label, channel, factor, keep) in zip(axes.flat, panels, strict=True):
        lines = {}
        for row in rows:
            if keep is None or keep(row):
                name = row[series].split(" ")[0] if table == "pier" else row[series]
                lines.setdefault(name, []).append((float(row[height]), factor * float(row[channel])))
        names = [name for name in FAMILY_COLOURS if name in lines] or sorted(lines)
        axis.axvline(0., color="#9C9C9C", linewidth=.8)
        for index, name in enumerate(names):
            points = {}
            for z, value in lines[name]:  # joints of one family can have several rows on a floor
                points.setdefault(z, []).append(value)
            points = [(value, z) for z, values in sorted(points.items())
                      for value in (values if table == "brace" else [sum(values)])]
            colour = FAMILY_COLOURS.get(name) or list(FAMILY_COLOURS.values())[index]
            width = 0 if table == "brace" else 1.2 if name == "TOTAL" else max(1.2, 3.6 - 0.8 * index)  # equal lines stay visible
            line, = axis.plot(*zip(*points), color=colour, linewidth=width,
                              marker="o", markersize=5 if table == "brace" else 3, label=name.capitalize() if table != "pier" else name)
            handles.setdefault("." + name.split(".")[1] if table == "pier" else name, line)
        axis.set_xlabel(label)
        axis.grid(True, color="#E3E3E3", linewidth=.6)
        axis.set_axisbelow(True)
        axis.spines[["top", "right"]].set_visible(False)
        axis.ticklabel_format(style="plain", axis="x", useOffset=False)
        axis.locator_params(axis="x", nbins=4)
        if max(map(abs, axis.dataLim.intervalx)) < 1e-6 * largest:
            axis.set_xlim(-1., 1.)  # round-off only
    for axis in axes[:, 0]:
        axis.set_ylabel(height_label)
    names = [("Wall line " + name if table == "pier" else name if table == "coupling_beam" else name.capitalize()) for name in handles]
    figure.legend(list(handles.values()), names, loc="outside lower center", ncols=min(len(handles), 7), frameon=False)
    return figure


# --------------------------------------------------------------------------- load sources (gravity)

SOURCE_LABELS = {"self_weight_floor": "SLAB SELF-WEIGHT", "self_weight_beam": "BEAM SELF-WEIGHT",
                 "self_weight_column": "COLUMN SELF-WEIGHT", "self_weight_shear wall": "WALL SELF-WEIGHT",
                 "self_weight_brace": "BRACE SELF-WEIGHT"}
FLOOR_COMPONENTS = ("area_load", "self_weight_floor")


def load_sources(data, state, factors):
    """{load source: dict(applied=(nodes, 6) nodal load, floor=acts on the slab)} of a gravity case.

    Args:
        data: assembled model data with ``load_provenance`` and ``unfactored_patterns``.
        factors: {pattern: factor} of the solved gravity case.

    Sources are the five self-weight parts and every other load pattern. Vertical loads come from ``load_provenance``;
    the nodal moments of a pattern (fixed-end moments of line loads and frame weight) are not in it and are added to the
    pattern's frame part, so the sources add up to the assembled load.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    at = {str(n): i for i, n in enumerate(state["node_tags"].tolist())}
    out, parts = {}, defaultdict(set)
    for row in data["load_provenance"]:
        factor = float(factors.get(row["pattern"], 0.0))
        parts[row["pattern"]].add(row["component"])
        if factor:
            name = SOURCE_LABELS.get(row["component"], str(row["pattern"]).upper())
            entry = out.setdefault(name, dict(applied=np.zeros((len(at), 6)), floor=True))
            entry["applied"][at[str(row["node"])], 2] -= factor * float(row["downward_kN"])
            entry["floor"] &= row["component"] in FLOOR_COMPONENTS
    for pattern, loads in data["unfactored_patterns"].items():
        factor = float(factors.get(pattern, 0.0))
        name = "BEAM SELF-WEIGHT" if "self_weight_beam" in parts[pattern] else str(pattern).upper()
        for node, vector in loads.items() if factor else ():
            rest = np.array([float(v) for v in vector])
            rest[2] = 0.0
            if rest.any():
                out.setdefault(name, dict(applied=np.zeros((len(at), 6)), floor=False))["applied"][at[str(node)]] += factor * rest
    return out


def path_states(ops, state, loads, *, first_tag=990001, tolerance=1.0e-8, max_iterations=20):
    """Yield the number of each nodal load array (nodes, 6) in turn, with the domain at its present loads plus that array.

    Every array acts alone at its own load step (a triangular path series), so one factorisation of the present
    tangent serves all of them. The domain keeps its earlier loads; the added patterns are removed at the end and the
    committed state returns to the starting one, within the convergence tolerance.

    [REF docs/source/components/shared/component_transfer.py.md]
    [REF OpenSees 'timeSeries Path' and 'algorithm ModifiedNewton' commands]
    """
    count = len(loads)
    ops.loadConst("-time", 0.0)
    for k, load in enumerate(loads, 1):
        tag = first_tag + k
        ops.timeSeries("Path", tag, "-time", *map(float, range(count + 2)), "-values",
                       *(1.0 if step == k else 0.0 for step in range(count + 2)))
        ops.pattern("Plain", tag, tag)
        for i in np.flatnonzero(load.any(axis=1)):
            ops.load(int(state["node_tags"][i]), *map(float, load[i]))
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("SparseGeneral", "-piv")
    ops.test("NormDispIncr", tolerance, max_iterations, 0)
    ops.algorithm("ModifiedNewton", "-factoronce")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    try:
        for k in range(count):
            if ops.analyze(1) != 0:
                raise RuntimeError(f"Load increment {k + 1} of {count} did not converge")
            ops.reactions()
            yield k
        if ops.analyze(1) != 0:
            raise RuntimeError("The domain did not return to its starting state")
    finally:
        for k in range(1, count + 1):
            ops.remove("loadPattern", first_tag + k)
            ops.remove("timeSeries", first_tag + k)
        ops.loadConst("-time", 0.0)


def load_source_paths(ops, plan, state, sources, **options):
    """Solve one increment per load source on top of the present state; return {source: channel vector}. See ``path_states``.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    names, nodes, out = list(sources), state["node_tags"].tolist(), {}
    for k in path_states(ops, state, [sources[name]["applied"] for name in names], **options):
        out[names[k]] = evaluate(plan, _element_forces(ops, state) - state["element_force"],
                                 np.array([_six(ops.nodeDisp(n)) for n in nodes]) - state["displacement"],
                                 sources[names[k]]["applied"])
    return out


def write_source_paths(output_dir, prefix, plan, paths, sources, *, case, reference=None):
    """Write ``<prefix>_Load_Path_By_Source.csv`` (every floor) and ``..._Load_Path_Summary.csv`` (whole building).

    The summary gives, per source, the load applied, what the floor slab delivers to the beam, column, wall, lintel and
    brace joints (slab element forces plus, for floor loads, the part lumped straight on those joints), what the beams
    deliver to columns and walls, and the base force carried by columns and walls. ``reference`` is the channel vector
    of the whole gravity state, to compare with the sum of the sources.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    out = Path(output_dir)
    keys = plan.tables["floor_path"]["keys"]
    long_path, short_path = out / f"{prefix}_Load_Path_By_Source.csv", out / f"{prefix}_Load_Path_Summary.csv"
    with long_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["response_case", "load_source", *keys[0], "Fz_kN"])
        for name, values in paths.items():
            for key, fz in zip(keys, table_values(plan, "floor_path", values)[:, 2]):
                writer.writerow([case, name, *key.values(), _text(fz)])
    rows = [dict(load_source=name, applied_kN=-float(sources[name]["applied"][:, 2].sum()),
                 **_path_totals(plan, values, sources[name]["floor"])) for name, values in paths.items()]
    total = {k: sum(r[k] for r in rows) for k in rows[0] if k != "load_source"}
    rows.append(dict(load_source="SUM OF SOURCES", **total))
    if reference is not None:
        whole = _path_totals(plan, reference, False)
        rows.append(dict(load_source="SOLVED GRAVITY STATE", applied_kN=total["applied_kN"],
                         **{k: v for k, v in whole.items() if not k.startswith("floor_to")}))
    with short_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=["response_case", *rows[0]], restval="")
        writer.writeheader()
        writer.writerows(dict(response_case=case, **{k: _text(v) for k, v in row.items()}) for row in rows)
    return [long_path, short_path]


def _path_totals(plan, values, floor_load):
    """Whole-building vertical transfers (kN, downward positive) of one channel vector."""
    joints = ("BEAM", "COLUMN", "SHEAR WALL", "LINTEL", "BRACE")
    names = [f"floor_to_{j.lower().replace(' ', '_')}_joints_kN" for j in joints]
    names += [f"beam_to_{j.lower().replace(' ', '_')}_joints_kN" for j in joints[1:]]
    names += ["base_in_column_kN", "base_in_shear_wall_kN"]
    totals = dict.fromkeys(names, 0.0)
    for key, fz in zip(plan.tables["floor_path"]["keys"], table_values(plan, "floor_path", values)[:, 2]):
        joint = "BRACE" if key["joint"] in BRACE_FAMILIES else key["joint"]
        source = key["source"].removesuffix(" ABOVE").removesuffix(" BELOW")
        at = f"_{joint.lower().replace(' ', '_')}_joints_kN"
        if joint in joints and (source == "SLAB" or source == "APPLIED" and floor_load):
            totals["floor_to" + at] -= float(fz)
        if joint in joints[1:] and source == "BEAM":
            totals["beam_to" + at] -= float(fz)
        if joint == "SUPPORT" and source in ("COLUMN", "SHEAR WALL"):
            totals[f"base_in_{source.lower().replace(' ', '_')}_kN"] -= float(fz)
    return totals
