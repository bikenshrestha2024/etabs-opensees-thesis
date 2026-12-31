"""Steel plates in the middle of the concrete walls, for the elastic and the nonlinear model.

Each plate is one shell element on the four nodes of its wall element, so concrete and steel move together. The steel is that of the
braces and their ribs. No size and no concrete grade changes. The thickness is saved once, with the wall shells of the exported model.

[REF ANSI/AISC 341-22 §H6.5b, Eq. H6-1, printed p. 9.1-126, §H6.4a, printed p. 9.1-125, §H6.5c, printed p. 9.1-126]
[REF Wang et al. 2024, doi:10.3390/buildings14071972; Li et al. 2025, doi:10.3390/buildings15020291]
[REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.reinforcement_design import BRACE_FY as FY   # MPa, one steel for braces, ribs and plates

E, POISSON = 2e8, .3                    # kN/m2, structural steel
WEIGHT = 7.85 * GRAVITY_M_S2            # kN/m3, 7,850 kg/m3
PROPERTY = "steel_plate_m"              # field of the wall shells in the exported model
GROUP = "WALL STEEL PLATE"              # name of the plates in tables and in both Studios
CONCRETE = "BESIDE_PLATE"               # saved with results: the concrete of a plated wall loses the space of the plate
PART = 100_000                          # tag step between the parts of a wall shell that the wall-edge plan splits
TAG_BASE, TAG_END = 8_000_000, 8_900_000        # element tag = base + position of the wall shell in the export
MATERIAL, FIBRE = 8_000_001, 8_000_002
SECTION_BASE = 8_001_000                # plus the plate thickness in tenths of a millimetre
LEAST_MM = 10.                          # 3/8 inch in the code, given there as 10 mm
STRENGTH_FACTOR, SHEAR_YIELD = .9, .6   # Eq. H6-1
EXPECTED_YIELD = 1.1                    # Ry of a Grade 50 plate, ANSI/AISC 341-22 Table A3.2


def _least(plate_mm, where):
    if plate_mm < LEAST_MM:
        raise ValueError(f"The plate of {where} must be at least {LEAST_MM:g} mm thick.")


def of_wall(trial, category, name):
    """Return the per-object trial thickness in metres, or the uniform value for legacy studies.

    The coupling beams above the doors are beam elements and have none.
    [REF ANSI/AISC 341-22 §H6.4a, printed p. 9.1-125, least thickness]
    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    plate = float((trial or {}).get("wall_plate_mm") or 0.)
    if category != "SHEAR WALL":
        return 0.
    if trial and "plate_by_object_mm" in trial:
        schedule = trial["plate_by_object_mm"]
        if not isinstance(schedule, dict) or not schedule:
            raise ValueError("Expected a nonempty plate schedule by object.")
        if str(name) not in map(str, trial.get("beam_shell_objects", ())):
            if str(name) not in schedule:
                raise ValueError(f"Missing plate thickness for wall object {name}.")
            plate = float(schedule[str(name)])
            if not math.isfinite(plate) or plate <= 0:
                raise ValueError(f"Invalid plate thickness for wall object {name}.")
        elif str(name) in schedule:
            raise ValueError(f"Plate overlaps coupling beam {name}.")
    if not plate:
        return 0.
    _least(plate, "the walls")
    if not trial.get("beam_shell_objects"):
        raise ValueError("Wall plates need the list of coupling beams of the section trial.")
    return 0. if str(name) in map(str, trial["beam_shell_objects"]) else plate / 1e3


def validate_schedule(cfg, nodes, shells):
    """Verify the object map against the declared floors before any mass is assembled.

    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    trial = cfg.get("core_trial") or {}
    if not {"plate_by_object_mm", "plate_schedule_mm"}.intersection(trial):
        return
    heights = np.asarray(cfg.get("storey_heights_mm", []), dtype=float)
    stack = np.asarray(trial.get("plate_schedule_mm", []), dtype=float)
    if (heights.ndim != 1 or not heights.size or heights.shape != stack.shape
            or not np.isfinite(heights).all() or not np.isfinite(stack).all()
            or min(heights) <= 0 or min(stack) < LEAST_MM):
        raise ValueError("Plate schedule needs one valid thickness per storey.")
    levels = np.r_[0., np.cumsum(heights) / 1000]
    used = set()
    for shell in shells:
        p = shell["properties"]
        if not p.get(PROPERTY):
            continue
        z = [float(nodes[k][2]) for k in shell["nodes"]]
        i = int(np.searchsorted(levels, min(z) + 1e-7) - 1)
        if (not 0 <= i < len(stack) or max(z) > levels[i+1] + 1e-7
                or not math.isclose(p[PROPERTY] * 1000, stack[i])
                or not 0 < p[PROPERTY] < p["thickness"]):
            raise ValueError(f"Plate thickness disagrees with storey or wall at {shell['object']}.")
        used.add(str(shell["object"]))
    if not used or used != set(trial.get("plate_by_object_mm", {})):
        raise ValueError("Plate schedule and plated wall objects differ.")


def wall_weight(properties):
    """Weight of a wall or slab in kN/m2. The plate takes the place of concrete. [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]"""
    return properties["thickness"] * properties["weight"] + properties.get(PROPERTY, 0.) * (WEIGHT - properties["weight"])


def concrete_basis(root):
    """What saved elastic results of this case must say about the concrete of its walls. None without a plate, then every result counts.

    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    path = Path(root) / "OpenSees_Complete_Model_Config_V118.json"
    trial = (json.loads(path.read_bytes()).get("core_trial") or {}) if path.is_file() else {}
    return CONCRETE if trial.get("wall_plate_mm") else None


def _beside(thickness, plate):
    if plate >= thickness:
        raise ValueError("The wall must be thicker than its plate.")
    return thickness - plate


def net_concrete(E, thickness, plate):
    """(E, thickness) of one shell that is as stiff as the two concrete leaves beside the plate, in its plane and out of it.

    Two conditions give both values: E t of the leaves and E t^3 of the leaves. [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    if not plate:
        return E, thickness
    net = _beside(thickness, plate)
    height = math.sqrt((thickness ** 3 - plate ** 3) / net)
    return E * net / height, height


def nonlinear_concrete(thickness, plate):
    """(thickness of the strips, further element options) of an E-SFI-MVLEM-3D wall. The strips lose the space of the plate.

    The element also takes its out-of-plane stiffness from the strips. ``-ThickMod`` keeps that at the value of the two leaves.
    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    if not plate:
        return thickness, []
    from components.sections import verified_source_values

    net = _beside(thickness, plate)
    return net, ["-ThickMod", verified_source_values.value("element3d.ThickMod_default") * (thickness ** 3 - plate ** 3) ** (1 / 3) / net]


def concrete_only(thickness_mm, plate_mm, *ratios):
    """(thickness of the concrete beside the plate, bar ratios on it). The bars keep their area. [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]"""
    net = _beside(thickness_mm, plate_mm or 0.)
    return (net, *(None if r is None else r * thickness_mm / net for r in ratios))


def require_no_plate(payload):
    """Stop a study that adds its own plate when the walls of the model already have one, so that nothing counts twice.

    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    if any(s["properties"].get(PROPERTY) for s in payload["shells"]):
        raise ValueError("The model already has a steel plate in its walls. Run it without the separate plate option.")


def of_piers(payload, model_sha256):
    """{pier: (plate thickness in mm, its elastic share)} of the exported model. Empty for walls without plates.

    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    from components.model.wall_effective_stiffness import DEFAULT_NEW_EXPORT_BASIS, wall_stiffness_factor
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

    shells = payload["shells"]
    if not any(s["properties"].get(PROPERTY) for s in shells):
        return {}
    factor = wall_stiffness_factor(payload.get("wall_flexural_stiffness_basis", DEFAULT_NEW_EXPORT_BASIS), "ULS")
    found = {}
    for pier in node_derived_pier_layout(payload, model_sha256)["piers"]:
        properties = [shells[i]["properties"] for i in pier["source_shell_indices"]]
        if len({p.get(PROPERTY) for p in properties}) != 1 or not properties[0].get(PROPERTY):
            raise ValueError(f"The plate of pier {pier['id']} is missing or changes within the pier.")
        found[pier["id"]] = 1e3 * properties[0][PROPERTY], elastic_share(properties[0], factor)
    return found


def thicknesses(walls, shells_of):
    """{position of the wall shell: plate thickness in m} from the rows of the design. A row without ``plate_mm`` has no plate.

    [REF ANSI/AISC 341-22 §H6.4a, printed p. 9.1-125, least thickness]
    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    found = {}
    for row in walls:
        plate = float(row.get("plate_mm") or 0.)
        if not plate:
            continue
        _least(plate, f"pier {row['pier']}")
        found.update(dict.fromkeys(shells_of[row["pier"]], plate / 1e3))
    return found


def place(ops, nodes, thickness):
    """Add the plates to the assembled walls. ``nodes`` holds the four nodes of each wall shell. Returns {position: element tag}.

    The element follows the nonlinear in-plane rotation. With an elastic tie between rotation and shear, a yielded plate would keep
    gaining force: 1.8 times its strength at a shear strain of 0.8%. The steel does not harden. That is on the safe side, and with
    hardening this element keeps the tie.
    [REF OpenSees ASDShellQ4, -drillingNL, https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html]
    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    if not thickness:
        return {}
    ops.nDMaterial("J2Plasticity", MATERIAL, E / 3 / (1 - 2 * POISSON), E / 2 / (1 + POISSON), FY * 1e3, FY * 1e3, 0., 0.)
    ops.nDMaterial("PlateFiber", FIBRE, MATERIAL)
    sections, tags = {}, {}
    for index, size in sorted(thickness.items()):
        if size not in sections:
            sections[size] = SECTION_BASE + round(1e4 * size)
            ops.section("LayeredShell", sections[size], 3, FIBRE, size)
        tags[index] = TAG_BASE + index
        ops.element("ASDShellQ4", tags[index], *map(int, nodes[index]), sections[size], "-noeas", "-drillingNL")
    return tags


def wall_parts(payload, plan=None):
    """{position: element tags} of every wall shell with a plate. A shell that the wall-edge plan splits has two parts.

    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    first = FRAME_SOLVER_TAG_BASE + len(payload["frames"])
    split = {row["parent"]: [tag for tag, _ in row["children"]] for row in (plan or {}).get("splits", ())}
    return {i: split.get(first + i, [first + i]) for i, shell in enumerate(payload["shells"]) if shell["properties"].get(PROPERTY)}


def elastic_members(shells, parts):
    """{plate tag: (position of the wall shell, tag of the wall element on the same nodes)}. The builder, the mesh check and both Studios use it.

    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    return {TAG_BASE + PART * k + index: (index, wall) for index, tags in sorted(parts.items())
            if shells[index]["properties"].get(PROPERTY) for k, wall in enumerate(tags)}


def place_elastic(ops, shells, parts):
    """Add the plates to the elastic model. ``parts`` holds the element tags of each wall shell. Returns {position: plate tags}.

    The wall keeps the cracked stiffness of the code. The steel keeps its full stiffness.
    [REF NBC105-2025 §3.4 Table 3-1, printed pp. 18–19, cracked wall; docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    sections, placed_tags = {}, {}
    for own, (index, wall) in elastic_members(shells, parts).items():
        size = shells[index]["properties"][PROPERTY]
        if size not in sections:
            sections[size] = SECTION_BASE + round(1e4 * size)
            ops.section("ElasticMembranePlateSection", sections[size], E, POISSON, size, 0.)
        ops.element("ShellMITC4", own, *map(int, ops.eleNodes(wall)), sections[size])
        placed_tags.setdefault(index, []).append(own)
    return placed_tags


def elastic_share(properties, factor):
    """Force of the plate over the force of the concrete wall in the elastic model: V for shear, N for axial force and bending.

    Both elements have the same nodes and so the same strains. The value for N uses the stiffness without side movement, a little too much.
    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    steel, concrete = E * properties[PROPERTY], properties["E"] * factor * _beside(properties["thickness"], properties[PROPERTY])
    return dict(V=steel / (1 + POISSON) / (concrete / (1 + properties["nu"])),
                N=steel / (1 - POISSON ** 2) / (concrete / (1 - properties["nu"] ** 2)))


def elastic_use(row, n, m, v, *, expected=False):
    """Use of the plate under its own part of the elastic forces, in kN and m. 1 is the limit.

    Shear follows Eq. H6-1. Axial force and bending follow the plastic strength of a rectangle, M / Mp + (N / Np)² <= 1, with 0.9 Fy lowered
    by the shear stress of the same pier (von Mises). ``v`` is the largest shear, or one value for each axial force and moment.
    ``expected`` takes the real yield strength 1.1 Fy without a safety factor, for the forces of nonlinear runs.
    [REF ANSI/AISC 341-22 Eq. H6-1, printed p. 9.1-126, and Table A3.2, p. 9.1-6; docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    length, plate = row["length_mm"], row["plate_mm"]
    area, strength = length * plate, (EXPECTED_YIELD if expected else STRENGTH_FACTOR) * FY
    capacity = SHEAR_YIELD * strength * area / 1e3
    v = np.asarray(v, dtype=float)
    left = 1 - 3 * (v * 1e3 / area / strength) ** 2
    stress = strength * np.maximum(left, 1e-9) ** .5
    use = np.abs(m) * 1e6 / (stress * plate * length ** 2 / 4) + (np.asarray(n) * 1e3 / (stress * area)) ** 2
    return dict(plate_shear_kN=capacity, plate_shear_use=float(v.max()) / capacity, plate_use=float(np.max(use))), np.maximum(use, v / capacity)


def placed(ops):
    """{position of the wall shell: element tag} of the plates in the model. [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]"""
    return {int(tag) - TAG_BASE: int(tag) for tag in ops.getEleTags() if TAG_BASE <= tag < TAG_END}


def strength_stress(plate_mm, wall_mm):
    """Design shear strength of the plate over the area of the wall, MPa. The concrete is not counted.

    [REF ANSI/AISC 341-22 Eq. H6-1, printed p. 9.1-126; docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    return STRENGTH_FACTOR * SHEAR_YIELD * FY * plate_mm / wall_mm
