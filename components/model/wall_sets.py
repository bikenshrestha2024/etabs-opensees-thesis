"""Wall pier, spandrel and pier-coupling-beam sets with a per-set modelling mode.

[REF docs/source/components/model/wall_sets.py.md]

Sets come from the assembled OpenSees model geometry, not from ETABS labels:

* ``S1``..``S4`` spandrel sets: the 1.5 m lintel wall objects of the reviewed
  register (`lintel_beam_hinge.lintel_objects`) grouped by the user-confirmed
  spandrel-to-bay map (S1..S4 = W21, W22, W37, W42).
* ``P1``, ``P2``.. pier sets: the other SHEAR WALL objects joined by shared mesh
  nodes, ordered left to right, matching the ETABS pier labels (P1 left, P2 central,
  P3 right, user-confirmed 2026-12-13). ``P1.1``.. are the pieces of a pier on one
  axis-aligned wall line, for selecting part of an H or C section.
* ``CB1``..``CB4`` pier-coupling-beam sets: spandrel set Sk plus every pier set
  that shares at least one mesh node with it (whole ETABS piers only).

A set mode is ``NONLINEAR`` (the default, nothing stored) or ``ELASTIC`` with an
effective-stiffness factor in (0, 1]. The elastic panel is the existing lintel
candidate (ElasticMembranePlateSection, E scaled by the factor). It is a
model-hypothesis choice: it removes nonlinear wall capacity from those objects,
is not ETABS equivalence and is not engineering acceptance. A per-set
beam-plus-hinge mode is not offered: that option still applies to all lintels
through OPENSEES_LINTEL_BEAM_HINGE.

Selections are stored beside the export (``Wall_Set_Modes.json``) and bound to the
SHA-256 of the assembled model data, so a changed model invalidates them.
"""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

FILENAME = "Wall_Set_Modes.json"
DATA_FILENAME = "OpenSees_Complete_Model_Data_V118.json"
MODES = ("NONLINEAR", "ELASTIC")
_TOL = 1e-3


def _footprints(data):
    """Map each wall source object to its mesh nodes and plan/vertical extent."""
    nodes = data["nodes"]
    found = defaultdict(lambda: dict(nodes=set(), points=[]))
    for cell in data["shells"]:
        if cell["category"] != "SHEAR WALL":
            continue
        row = found[str(cell["object"])]
        for tag in cell["nodes"]:
            row["nodes"].add(int(tag))
            row["points"].append(nodes[str(tag)])
    result = {}
    for obj, row in found.items():
        xs, ys, zs = zip(*row["points"])
        result[obj] = dict(nodes=row["nodes"], x=(min(xs), max(xs)), y=(min(ys), max(ys)), z=(min(zs), max(zs)))
    return result


def spandrel_sets(lintels, mapping):
    """Group registered lintel objects by spandrel name using the bay map.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    bay_to_spandrel = {bay: name for name, bay in mapping.items()}
    sets = defaultdict(list)
    for obj, row in lintels.items():
        name = bay_to_spandrel.get(row["bay"])
        if name is None:
            raise ValueError(f"Lintel {obj} is in bay {row['bay']}, which has no spandrel mapping.")
        sets[name].append(obj)
    return {name: sorted(members, key=int) for name, members in sorted(sets.items())}


def _line_groups(footprints, lintel_ids):
    """Wall objects on one axis-aligned wall line whose plan intervals touch or overlap."""
    lines = defaultdict(list)
    for obj, fp in footprints.items():
        if obj in lintel_ids:
            continue
        dx, dy = fp["x"][1] - fp["x"][0], fp["y"][1] - fp["y"][0]
        if min(dx, dy) > _TOL:
            raise ValueError(f"Wall object {obj} is not on an axis-aligned wall line; it needs a manual set.")
        axis = "Y" if dx >= dy else "X"  # a wall running along X sits at constant Y
        along, across = (fp["x"], fp["y"]) if axis == "Y" else (fp["y"], fp["x"])
        lines[axis, round((across[0] + across[1]) / 2, 3)].append((along[0], along[1], obj))
    groups = []
    for key, spans in sorted(lines.items()):
        spans.sort()
        group, reach = [spans[0]], spans[0][1]
        for span in spans[1:]:
            if span[0] <= reach + _TOL:
                group.append(span)
                reach = max(reach, span[1])
            else:
                groups.append([o for *_, o in group])
                group, reach = [span], span[1]
        groups.append([o for *_, o in group])
    return groups


def etabs_piers(footprints, lintel_ids):
    """Connected wall sections once the lintel objects are removed, ordered like the ETABS pier labels.

    Objects that share a mesh node belong to one section, so a Y wall and the
    X wall piers meeting it form one pier (an H or C section), as in the ETABS
    pier table. Sections are ordered left to right by plan-extent centre
    (then by y), matching the user-confirmed P1 left, P2 central, P3 right.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    owner = {}
    for obj, fp in footprints.items():
        if obj in lintel_ids:
            continue
        find(("o", obj))
        for tag in fp["nodes"]:
            parent[find(("o", obj))] = find(("n", tag)) if ("n", tag) not in owner else find(("o", owner[("n", tag)]))
            owner.setdefault(("n", tag), obj)
    sections = defaultdict(list)
    for obj in footprints:
        if obj not in lintel_ids:
            sections[find(("o", obj))].append(obj)

    def centre(members):
        xs = [footprints[o]["x"] for o in members]
        ys = [footprints[o]["y"] for o in members]
        return ((min(a for a, _ in xs) + max(b for _, b in xs)) / 2, (min(a for a, _ in ys) + max(b for _, b in ys)) / 2)

    ordered = sorted(sections.values(), key=lambda members: tuple(round(v, 3) for v in centre(members)))
    return [sorted(members, key=int) for members in ordered]


def pier_sets(footprints, lintel_ids):
    """ETABS-labelled pier sections P1, P2, ... and their wall-line pieces P1.1, P1.2, ...

    Each wall-line piece lies inside exactly one section; otherwise the mesh is
    not conforming and the grouping stops.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    sections = etabs_piers(footprints, lintel_ids)
    member_of = {obj: index for index, members in enumerate(sections, 1) for obj in members}
    result = {f"P{index}": members for index, members in enumerate(sections, 1)}
    counts = defaultdict(int)
    for group in _line_groups(footprints, lintel_ids):
        homes = {member_of[o] for o in group}
        if len(homes) != 1:
            raise ValueError(f"Wall objects {group[:3]} lie on one wall line but in different connected sections.")
        home = homes.pop()
        counts[home] += 1
        result[f"P{home}.{counts[home]}"] = sorted(group, key=int)
    return result


def coupling_sets(spandrels, piers, footprints):
    """Pair each spandrel set with the pier sets sharing mesh nodes with it.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    result = {}
    for name, lintel_members in spandrels.items():
        edge = set().union(*(footprints[o]["nodes"] for o in lintel_members if o in footprints))
        flanking = [pier for pier, members in piers.items() if "." not in pier
                    and any(footprints[o]["nodes"] & edge for o in members)]
        result[f"CB{name.removeprefix('S')}"] = dict(spandrel=name, piers=flanking)
    return result


def wall_sets(data, lintels=None, mapping=None):
    """Return {set name: dict(kind, objects, ...)} for an assembled model's data.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    from components.model.lintel_beam_hinge import lintel_objects, spandrel_bay_map

    lintels = lintel_objects() if lintels is None else lintels
    mapping = spandrel_bay_map() if mapping is None else mapping
    footprints = _footprints(data)
    ids = set(footprints)
    missing = set(lintels) - ids
    if missing:
        raise ValueError(f"{len(missing)} registered lintel objects are missing from the model, e.g. {sorted(missing, key=int)[0]}.")
    spandrels = spandrel_sets(lintels, mapping)
    piers = pier_sets(footprints, set(lintels))
    sets = {}
    for name, members in piers.items():
        sets[name] = dict(kind="PIER" if "." not in name else "PIER_WALL_LINE", objects=members,
                          storeys=_levels(footprints, members), plan=_plan(footprints, members))
    for name, members in spandrels.items():
        sets[name] = dict(kind="SPANDREL", objects=members, bay=mapping[name], storeys=_levels(footprints, members),
                          plan=_plan(footprints, members))
    for name, row in coupling_sets(spandrels, piers, footprints).items():
        members = sorted(set(spandrels[row["spandrel"]]).union(*(piers[p] for p in row["piers"])), key=int)
        sets[name] = dict(kind="PIER_COUPLING_BEAM", objects=members, spandrel=row["spandrel"], piers=row["piers"],
                          storeys=_levels(footprints, members), plan=_plan(footprints, members))
    return sets


def _plan(footprints, members):
    xs = [footprints[o]["x"] for o in members]
    ys = [footprints[o]["y"] for o in members]
    return [round(min(a for a, _ in xs), 3), round(max(b for _, b in xs), 3),
            round(min(a for a, _ in ys), 3), round(max(b for _, b in ys), 3)]


def _levels(footprints, members):
    return [round(min(footprints[o]["z"][0] for o in members), 3), round(max(footprints[o]["z"][1] for o in members), 3)]


LABELS = Path(__file__).resolve().parents[2] / "engineering/model_candidates/wall_pier_spandrel_labels_etabs.json"


def compare_with_etabs_labels(sets, labels=None):
    """Return mismatches between the pier/spandrel sets and the ETABS label assignments.

    ``labels`` is the committed label register (object -> pier or spandrel label,
    story and wall bay). An empty list means every ETABS label is the same object
    set as the model set of that name and no wall object is unlabelled.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    register = json.loads(LABELS.read_text(encoding="utf-8")) if labels is None else labels
    etabs = defaultdict(set)
    for row in register["objects"]:
        etabs[row["label"]].add(str(row["id"]))
    problems = []
    for label, members in sorted(etabs.items()):
        mine = set(sets.get(label, {}).get("objects", ()))
        if mine != members:
            problems.append(f"{label}: ETABS {len(members)} objects, model {len(mine)}; "
                            f"only ETABS {sorted(members - mine, key=int)[:3]}, only model {sorted(mine - members, key=int)[:3]}")
    labelled = {o for members in etabs.values() for o in members}
    for name, row in sets.items():
        if row["kind"] in ("PIER", "SPANDREL") and not set(row["objects"]) <= labelled:
            problems.append(f"{name}: has wall objects without an ETABS label")
    return problems


def validate_selection(selection, sets):
    """Return the validated {set: {mode, factor}} selection without NONLINEAR rows.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    clean = {}
    for name, row in selection.items():
        if name not in sets:
            raise ValueError(f"Unknown wall set {name}.")
        mode = row.get("mode", "NONLINEAR")
        if mode not in MODES:
            raise ValueError(f"Set {name}: mode must be one of {MODES}.")
        if mode == "NONLINEAR":
            continue
        factor = row.get("factor")
        if type(factor) not in (int, float) or not 0 < factor <= 1:
            raise ValueError(f"Set {name}: the elastic stiffness factor must be in (0, 1].")
        clean[name] = dict(mode="ELASTIC", factor=float(factor))
    return clean


def object_factors(selection, sets):
    """Resolve a selection to {wall object: factor}. Overlapping sets must agree.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    factors = {}
    for name, row in validate_selection(selection, sets).items():
        for obj in sets[name]["objects"]:
            if factors.setdefault(obj, row["factor"]) != row["factor"]:
                raise ValueError(f"Wall object {obj} is in set {name} and another set with a different factor.")
    return factors


def model_sha256(folder):
    """Hash the exact exported model for the saved selection.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    return sha256((Path(folder) / DATA_FILENAME).read_bytes()).hexdigest()


def save_selection(folder, selection, sets):
    """Write the validated selection beside the export, bound to the model data hash.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    from components.inputs.output_contract import atomic_json

    clean = validate_selection(selection, sets)
    object_factors(clean, sets)
    record = dict(model_data_sha256=model_sha256(folder), sets=clean,
                  member_counts={name: len(sets[name]["objects"]) for name in clean},
                  status="MODEL_HYPOTHESIS_NOT_ETABS_EQUIVALENCE_NOT_ACCEPTANCE")
    atomic_json(Path(folder) / FILENAME, record)
    return record


def load_factors(folder, data):
    """Return {object: factor} for the saved selection, or {} when none exists.

    [REF docs/source/components/model/wall_sets.py.md]
    """
    path = Path(folder) / FILENAME
    if not path.is_file():
        return {}
    record = json.loads(path.read_bytes())
    if record.get("model_data_sha256") != model_sha256(folder):
        raise ValueError("Wall_Set_Modes.json belongs to a different model. Select the sets again.")
    return object_factors(record.get("sets", {}), wall_sets(data))
