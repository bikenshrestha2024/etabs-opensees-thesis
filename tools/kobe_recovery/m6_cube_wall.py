"""Opt-in M45 cube-grade research variant. [REF m6_cube_wall.py.md]"""

from copy import deepcopy
from math import isclose

from components.sections.concrete_grade import grade_properties

from .m6_wall_law_calibration import fit, verify_curve
from .m6_wall_law_trial import compress


def cylinder(materials):
    """Convert an original M6 web once. Preserve source metadata and reinforcement."""
    grade = grade_properties("M45", 0.8)
    result = deepcopy(materials)
    web = result["wall_concrete"]
    if (
        web["fpcc"] != -grade["fck_cube_mpa"]
        or web["epcc"] != -0.002683
        or not isclose(web["Ec"], grade["Ec_mpa"], abs_tol=0.001)
    ):
        raise ValueError("Expected the original M45 wall override and exported modulus")
    # The panel factory and web must have the same modulus at export precision.
    ec = web["Ec"]
    web.update(grade["wall_concrete_updates"])
    web.update(Ec=ec, et=web["ft"] / ec)
    return result


def coupons(ops, materials, *, steps=4000):
    """Native plane stress with transverse release. Use a dedicated test process."""
    web = cylinder(materials)["wall_concrete"]
    fc, eps = -web["fpcc"], -web["epcc"]
    args = fit(
        (1000 * web["Ec"], 0.2, 1000 * web["ft"]), fc, eps, bn_bounds=(0.5, 1.49)
    )
    rows = []
    if not isinstance(steps, int) or steps <= 0 or steps % 2:
        raise ValueError(
            "Use a positive even step count to sample 2.5 times peak strain"
        )
    for axis in (0, 1):
        curve, error = compress(ops, args, axis, eps, steps)
        checked = verify_curve(curve, steps, fc, eps, args[0])
        rows.append(
            {
                "axis": axis,
                "target_mpa": fc,
                "target_strain": eps,
                "steps_to_peak": steps,
                "args_kPa": args,
                "force_error": error,
                **checked,
            }
        )
    return rows
