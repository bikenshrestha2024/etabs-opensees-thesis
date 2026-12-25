"""Steel plates in the middle of the concrete walls of the nonlinear model.

Each plate is one shell element on the four nodes of its wall element, so concrete and steel move together. The steel is that of the
braces and their ribs. No size and no concrete grade changes.

[REF ANSI/AISC 341-10 §H6.5b, Eq. H6-1, printed p. 9.1-100, §H6.4a, printed p. 9.1-100, §H6.5c, printed p. 9.1-101]
[REF Wang et al. 2024, doi:10.3390/buildings14071972; Li et al. 2025, doi:10.3390/buildings15020291]
[REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
"""
from __future__ import annotations

from components.nbc105.reinforcement_design import BRACE_FY as FY   # MPa, one steel for braces, ribs and plates

E, POISSON = 2e8, .3                    # kN/m2, structural steel
TAG_BASE, TAG_END = 8_000_000, 8_900_000        # element tag = base + position of the wall shell in the export
MATERIAL, FIBRE = 8_000_001, 8_000_002
SECTION_BASE = 8_001_000                # plus the plate thickness in tenths of a millimetre
LEAST_MM = 10.                          # the code asks for 3/8 inch, 9.5 mm
STRENGTH_FACTOR, SHEAR_YIELD = .9, .6   # Eq. H6-1


def thicknesses(walls, shells_of):
    """{position of the wall shell: plate thickness in m} from the rows of the design. A row without ``plate_mm`` has no plate.

    [REF ANSI/AISC 341-10 §H6.4a, printed p. 9.1-100, least thickness]
    [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    found = {}
    for row in walls:
        plate = float(row.get("plate_mm") or 0.)
        if not plate:
            continue
        if plate < LEAST_MM:
            raise ValueError(f"The plate of pier {row['pier']} must be at least {LEAST_MM:g} mm thick.")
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


def placed(ops):
    """{position of the wall shell: element tag} of the plates in the model. [REF docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]"""
    return {int(tag) - TAG_BASE: int(tag) for tag in ops.getEleTags() if TAG_BASE <= tag < TAG_END}


def strength_stress(plate_mm, wall_mm):
    """Design shear strength of the plate over the area of the wall, MPa. The concrete is not counted.

    [REF ANSI/AISC 341-10 Eq. H6-1, printed p. 9.1-100; docs/source/components/nonlinear_time_history/wall_steel_plates.py.md]
    """
    return STRENGTH_FACTOR * SHEAR_YIELD * FY * plate_mm / wall_mm
