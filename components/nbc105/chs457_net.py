"""CHS457 with net-concrete wall properties and fixed geometry. Linear study only.
[REF docs/validation/CHS457_RECHECK.md]
"""

import ast
from collections import Counter
from math import isclose, sqrt
from pathlib import Path

from components.nbc105 import chs457 as trial
from components.nbc105.p28_linear import NAMES, require


def wall_card(grade=60):
    """Equivalent membrane and plate rigidities for two equal concrete leaves.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    require(grade in (45,60),"wall study grade")
    gross, plate = 0.6, 0.028
    net = gross - plate
    # Centre plate occupies -14 to +14 mm. Preserve both integrals of E and E*z².
    h = sqrt((gross**3 - plate**3) / net)
    return {
        "grade_MPa": grade,
        "gross_m": gross,
        "plate_m": plate,
        "h_equiv_m": h,
        "E_equiv_kPa": 5e6 * sqrt(grade) * net / h,
        "rc_panels": 3400,
        "material": f"M{grade}_P28_net",
    }


def check_grade(spec, grade, *, net45=False, study=None):
    """Keep the pinned original RC and the plated M60 alternative distinct.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    if net45:
        from components.nbc105 import chs406
        require(grade==45 and spec.get("section_mm")==chs406.section(study or ".") and spec.get("wall_trial")==wall_card(45), "wrong net study")
        return
    require(
        (grade == 45 and "wall_trial" not in spec)
        or (grade == 60 and spec.get("wall_trial") == wall_card()),
        "wrong wall grade",
    )


def convert(text, spec):
    """Apply only to RC shell tags paired with P28, retaining unplated RC.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    card = wall_card(45 if spec.get("section_mm") in ([406.4,19.05], [406.4,20.0]) else 60)
    require(spec["wall_trial"] == card, "unknown wall trial")
    lines = text.splitlines()
    walls_at = {}
    plate_nodes = Counter()
    definitions = []
    for i, line in enumerate(lines):
        if line.startswith("    ops.section('ElasticMembranePlateSection', 500000,"):
            definitions.append(i)
        if line.startswith("    ops.element('ShellMITC4', "):
            args = (
                line.strip().removeprefix("ops.element(").removesuffix(")").split(", ")
            )
            if args[-1] not in ("500000", "8001280"):
                continue
            nodes = tuple(map(int, args[2:6]))
            if args[-1] == "8001280":
                plate_nodes[nodes] += 1
            else:
                walls_at[i] = nodes
    require(
        len(definitions) == 2
        and len(plate_nodes) == 3400
        and set(plate_nodes.values()) == {2}
        and len(walls_at) == 7200,
        "shell counts",
    )
    for i, factor in zip(definitions, (0.5, 0.7), strict=True):
        _, _, E, nu, h, rho = ast.literal_eval(lines[i].strip()[len("ops.section") :])
        require(
            isclose(E, 33541020 * factor) and (nu, h, rho) == (0.2, 0.6, 0.0),
            "reference wall",
        )
        args = (
            "ElasticMembranePlateSection",
            500060,
            card["E_equiv_kPa"] * factor,
            nu,
            card["h_equiv_m"],
            rho,
        )
        lines[i] += "\n    ops.section" + repr(args)
    for lo, hi in zip(definitions, [definitions[1], len(lines)], strict=True):
        seen = Counter()
        for i, nodes in walls_at.items():
            if lo < i < hi and nodes in plate_nodes:
                lines[i] = lines[i].replace(", 500000)", ", 500060)")
                seen[nodes] += 1
        require(seen == Counter(plate_nodes.keys()), "unmatched plate pair")
    return "\n".join(lines) + "\n"


def solve(root, study, name):
    """Rerun a whole layout in a clean directory on pinned R84 sources.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    require(
        name in NAMES and not (study / "Run" / name).exists(), "fresh layout required"
    )
    spec = trial.plan(root, name)
    spec["wall_trial"] = wall_card()
    trial.mv._solve(
        root / "OpenSees_Python" / trial.EXPORT / "Run",
        study / "Run" / name,
        name,
        spec,
        trial.SOURCE[name],
    )


if __name__ == "__main__":
    import sys

    solve(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])
