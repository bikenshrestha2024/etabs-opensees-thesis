"""Local shear-compliance redistribution experiments. [REF shear_partition.py.md]"""

import math
from contextlib import contextmanager
from unittest.mock import patch

from components.model import lintel_beam_hinge as lh
from components.sections import coupling_beam_hinge as law

from .m6_wall_audit import require


def partition(r, fraction):
    """Preserve the complete signed series backbone at the three positive knots."""
    require(
        0 <= fraction < 1 and r["basis"] == "TBI" and r["axis"] == 0,
        "Expected shared horizontal TBI lintel",
    )
    length, depth, width, e = r["ln_m"], r["depth_m"], r["tw_m"], r["e_kpa"]
    require(
        all(math.isfinite(x) and x > 0 for x in (length, depth, width, e))
        and -1 < r["nu"] < 0.5,
        "Invalid TBI properties",
    )
    _, factor = law.stiffness_factors(length / depth, "TBI")
    ga = factor * e * width * depth
    compliance = length / ga
    shift = fraction * compliance
    points = r["backbone"]["points"]
    moved = [(x + f * shift, f) for x, f in points]
    require(
        len(points) == 3
        and all(
            math.isfinite(x) and math.isfinite(f) and x > 0 and f > 0
            for x, f in (*points, *moved)
        )
        and points[0][0] < points[1][0] < points[2][0]
        and moved[0][0] < moved[1][0] < moved[2][0],
        "Invalid force-slip envelope",
    )
    g = e / (2 * (1 + r["nu"]))
    return (
        dict(r, backbone=dict(r["backbone"], points=moved)),
        ga / g,
        ga / g / (1 - fraction),
    )


class _Assembly:
    def __init__(self, op, areas):
        self.op = op
        self.areas = iter(areas)

    def __getattr__(self, name):
        return getattr(self.op, name)

    def element(self, *args):
        if args[0] == "ElasticTimoshenkoBeam":
            old, new = next(self.areas)
            require(
                len(args) == 13 and math.isclose(args[11], old, rel_tol=1e-12),
                "Unexpected shear area",
            )
            args = (*args[:11], new, args[12])
        return self.op.element(*args)


@contextmanager
def transfer(fraction):
    """Process-local adapter for the two-opening diagnostic only."""
    if fraction == 0:
        yield
        return
    original = lh.build_lintel_beam_hinges

    def build(op, data, plans):
        require(
            set(plans) == {"462", "710"}
            and all(
                len(p["header_stations"]) == 3 and not p.get("top_edge")
                for p in plans.values()
            ),
            "Unexpected cut",
        )
        moved = {}
        areas = []
        for key, r in plans.items():
            moved[key], old, new = partition(r, fraction)
            areas.extend([(old, new)] * 2)
        proxy = _Assembly(op, areas)
        labels = original(proxy, data, moved)
        require(next(proxy.areas, None) is None, "Missing beam halves")
        return labels

    with patch.object(lh, "build_lintel_beam_hinges", build):
        yield
