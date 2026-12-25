"""Bending, shear, deflection and vibration of the floor panels that span between beams.

NBC 105:2025 gives the load combination. It has no rules for the design of a floor panel, so IS 456:2000 gives the moments,
the steel and the deflection, and IS 16700:2023 the lowest natural frequency.
[REF docs/source/components/nbc105/slab_design.py.md]
"""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import math

import numpy as np

from components.nbc105 import rc_section_design as rc
from components.nbc105.constants import GRAVITY_M_S2

FILE = "Slab_Design.csv"
COVER_MM = 20.
MIN_RATIO = .0012                       # IS 456:2000 §26.5.2.1, high-strength bars, share of the gross section
DEAD, LIVE = 1.2, 1.5                   # NBC 105:2025 §3.6.1, printed p. 19
SUSTAINED_LIVE = .30                    # share of the live load that stays, the factor of NBC 105:2025 Table 5-1, printed p. 30
CREEP, SHRINKAGE = 1.6, .0003           # IS 456:2000 §6.2.5.1 for loading at 28 days, §6.2.4.1
MIN_FREQUENCY_HZ = 3.                   # IS 16700:2023 §5.6.3
POISSON = .2
RATIOS = (1., 1.1, 1.2, 1.3, 1.4, 1.5, 1.75, 2.)
# IS 456:2000 Table 26, p. 91: case: (support moment, middle moment) of the short span at RATIOS, (support, middle) of the long span
TABLE_26 = {
    1: ((.032, .037, .043, .047, .051, .053, .060, .065), (.024, .028, .032, .036, .039, .041, .045, .049), .032, .024),
    2: ((.037, .043, .048, .051, .055, .057, .064, .068), (.028, .032, .036, .039, .041, .044, .048, .052), .037, .028),
    3: ((.037, .044, .052, .057, .063, .067, .077, .085), (.028, .033, .039, .044, .047, .051, .059, .065), .037, .028),
    4: ((.047, .053, .060, .065, .071, .075, .084, .091), (.035, .040, .045, .049, .053, .056, .063, .069), .047, .035),
    5: ((.045, .049, .052, .056, .059, .060, .065, .069), (.035, .037, .040, .043, .044, .045, .049, .052), 0., .035),
    6: ((0.,) * 8, (.035, .043, .051, .057, .063, .068, .080, .088), .045, .035),
    7: ((.057, .064, .071, .076, .080, .084, .091, .097), (.043, .048, .053, .057, .060, .064, .069, .073), 0., .043),
    8: ((0.,) * 8, (.043, .051, .059, .065, .071, .076, .087, .096), .057, .043),
    9: ((0.,) * 8, (.056, .064, .072, .079, .085, .089, .100, .107), 0., .056)}
CASES = {(2, 2): 1, (1, 2): 2, (2, 1): 3, (1, 1): 4, (0, 2): 5, (2, 0): 6, (0, 1): 7, (1, 0): 8, (0, 0): 9}
SHORT_SPAN_ENDS = {1: 2, 2: 2, 3: 1, 4: 1, 5: 2, 6: 0, 7: 1, 8: 0, 9: 0}      # continuous ends of the short span
LONG_SPAN_ENDS = {1: 2, 2: 1, 3: 2, 4: 1, 5: 0, 6: 2, 7: 0, 8: 1, 9: 0}       # continuous ends of the long span
SHRINKAGE_K3 = {0: .125, 1: .086, 2: .063}      # IS 456:2000 §C-3.1 by the number of continuous ends


def panel_case(short, long):
    """Case of Table 26 from the number of continuous short and long edges. [REF IS 456:2000 Table 26, p. 91]"""
    return CASES[short, long]


def coefficients(case, ratio):
    """(support, middle) of the short span, then of the long span. [REF IS 456:2000 Table 26, p. 91]"""
    if not 1 - 1e-6 <= ratio <= 2 + 1e-6:
        raise ValueError(f"Table 26 covers side ratios of 1 to 2, not {ratio:.2f}.")
    top, middle, long_top, long_middle = TABLE_26[case]
    return float(np.interp(ratio, RATIOS, top)), float(np.interp(ratio, RATIOS, middle)), long_top, long_middle


def _needed(moment, d, fck, fy):
    """Steel area in mm²/m for a moment in kN·m/m, infinite when the section is too thin. [REF IS 456:2000 Annex G §G-1.1]"""
    a, b = .87 * fy * fy / (1e3 * fck), .87 * fy * d
    root = b * b - 4 * a * moment * 1e6
    neutral = .0035 / (.0055 + .87 * fy / 2e5) * d
    area = (b - math.sqrt(root)) / (2 * a) if root >= 0 else math.inf
    return area if .87 * fy * area <= .36 * fck * 1e3 * neutral else math.inf


def _strip(moment, thickness, layer, fck, fy, cover):
    """Lightest bars that carry the moment and keep the least steel and the largest spacing.

    [REF IS 456:2000 §26.3.3(b), §26.5.2.1, §26.5.2.2]
    """
    best = None
    for bar in (8., 10., 12., 16.):
        if bar > thickness / 8:
            continue
        d = thickness - cover - bar * (.5 + layer)
        needed = max(_needed(moment, d, fck, fy), MIN_RATIO * thickness * 1e3)
        for spacing in range(300, 75, -25):
            area = rc.bar_area(bar) * 1e3 / spacing
            if spacing <= 3 * d and area >= needed and (best is None or area < best["provided_mm2_m"]):
                best = dict(M_kNm_m=moment, d_mm=d, needed_mm2_m=needed, bar_mm=bar, spacing_mm=float(spacing), provided_mm2_m=area)
    return best or dict(M_kNm_m=moment, d_mm=d, needed_mm2_m=needed, bar_mm=bar, spacing_mm=100., provided_mm2_m=rc.bar_area(bar) * 10)


def _inertia(moment, steel, d, thickness, fck, modulus):
    """Effective second moment of area in mm⁴/m. [REF IS 456:2000 §C-2.1, p. 88; §6.2.2 for the cracking strength]"""
    gross = 1e3 * thickness ** 3 / 12
    ratio = 2e5 / modulus
    x = (-ratio * steel + math.sqrt((ratio * steel) ** 2 + 2e3 * ratio * steel * d)) / 1e3
    cracked = 1e3 * x ** 3 / 3 + ratio * steel * (d - x) ** 2
    crack = .7 * math.sqrt(fck) * gross / (thickness / 2) / 1e6
    lever = d - x / 3
    part = 1.2 - crack / max(moment, 1e-9) * lever / d * (1 - x / d)
    return min(max(cracked / part, cracked), gross) if part > 0 else gross


def _solve_band(matrix, load, band):
    """Solve a symmetric positive definite band matrix by elimination.

    NumPy's own solver starts a second thread library beside the one of OpenSees, and Python then stops. Plain array steps do not.
    [REF docs/source/components/nbc105/slab_design.py.md]
    """
    a, b = matrix.copy(), load.copy()
    for i in range(len(b)):
        rows = slice(i + 1, i + band + 1)
        factor = a[rows, i] / a[i, i]
        a[rows, i:i + band + 1] -= factor[:, None] * a[i, i:i + band + 1]
        b[rows] -= factor * b[i]
    for i in reversed(range(len(b))):
        rows = slice(i + 1, i + band + 1)
        b[i] = (b[i] - (a[i, rows] * b[rows]).sum()) / a[i, i]
    return b


@lru_cache(None)
def plate(case, ratio):
    """Largest sag / (q l^4 / D) and the two middle moments / (q l^2) of an elastic plate, l the short span.

    A continuous edge is held against turning, any other edge is hinged. The plate equation is solved by finite differences.
    [REF docs/source/components/nbc105/slab_design.py.md]
    """
    size, held = 23, (SHORT_SPAN_ENDS[case], LONG_SPAN_ENDS[case])
    parts, steps = [], [length / (size + 1) for length in (1., ratio)]
    for step, ends in zip(steps, held):
        second = (np.eye(size, k=1) + np.eye(size, k=-1) - 2 * np.eye(size)) / step ** 2
        fourth = 6 * np.eye(size) - 4 * (np.eye(size, k=1) + np.eye(size, k=-1)) + np.eye(size, k=2) + np.eye(size, k=-2)
        fourth[0, 0] += 1 if ends > 0 else -1
        fourth[-1, -1] += 1 if ends > 1 else -1
        parts.append((second, fourth / step ** 4))
    (x2, x4), (y2, y4), one = *parts, np.eye(size)
    sag = _solve_band(np.kron(x4, one) + 2 * np.kron(x2, y2) + np.kron(one, y4), np.ones(size * size), 2 * size).reshape(size, size)
    edges = np.pad(sag, 1)
    across, along = (-np.diff(edges[cut], 2, axis=axis) / steps[axis] ** 2
                     for axis, cut in enumerate(((slice(None), slice(1, -1)), (slice(1, -1), slice(None)))))
    return float(sag.max()), float((across + POISSON * along).max()), float((along + POISSON * across).max())


def _deflection(span, case, ratio, dead, live, before, strips, thickness, fck):
    """Final deflection in mm and the part after the partitions stand.

    The elastic plate gives the sag of the uncracked panel. Cracking lowers the stiffness by the effective second moment of area
    at the middle of the short span. Creep acts on the dead load and the sustained part of the live load.
    [REF IS 456:2000 §23.2, p. 37; Annex C, pp. 88-89]
    """
    sag, middle, _ = plate(case, round(ratio, 3))
    modulus, bottom = 5000 * math.sqrt(fck), strips["short bottom"]
    moment = middle * (dead + live) * span ** 2

    def bend(load, stiffness):
        inertia = _inertia(moment, bottom["provided_mm2_m"], bottom["d_mm"], thickness, fck, stiffness)
        return sag * (1 - POISSON ** 2) * load * span ** 4 * 1e12 / (stiffness * inertia)

    stays = dead + SUSTAINED_LIVE * live
    pt = 100 * bottom["provided_mm2_m"] / (1e3 * bottom["d_mm"])
    k4 = min((.72 if pt < 1 else .65) * math.sqrt(pt), 1.)
    final = bend(dead + live, modulus) + bend(stays, modulus / (1 + CREEP)) - bend(stays, modulus)
    final += SHRINKAGE_K3[SHORT_SPAN_ENDS[case]] * k4 * SHRINKAGE / thickness * (span * 1e3) ** 2
    return final, final - bend(before, modulus)


def frequency(lx, ly, thickness, mass_kN_m2, fck):
    """First natural frequency in Hz of a plate on hinged edges. A continuous edge would raise it.

    [REF IS 16700:2023 §5.6.3 for the limit of 3 Hz]
    """
    rigidity = 5000 * math.sqrt(fck) * 1e6 * (thickness / 1e3) ** 3 / (12 * (1 - POISSON ** 2))
    return math.pi / 2 * (1 / lx ** 2 + 1 / ly ** 2) * math.sqrt(rigidity / (mass_kN_m2 * 1e3 / GRAVITY_M_S2))


def design_panel(lx, ly, *, case, thickness, dead, live, beam_width, fck, fy, cover=COVER_MM, self_weight=None):
    """Design one panel for 1.2 dead plus 1.5 live. Lengths in m, loads in kN/m², strengths in MPa.

    [REF NBC105-2025 §3.6.1, printed p. 19]
    [REF IS 456:2000 §22.2, §23.2, §24.4, §40.2, Annex C and Annex D; IS 16700:2023 §5.6.3]
    """
    lx, ly, t = min(lx, ly), max(lx, ly), 1e3 * thickness
    depth = t - cover - 5
    span, other = (min(v - beam_width + depth / 1e3, v) for v in (lx, ly))
    top, middle, long_top, long_middle = coefficients(case, other / span)
    load = DEAD * dead + LIVE * live
    strips = {name: _strip(k * load * span ** 2, t, layer, fck, fy, cover)
              for name, k, layer in (("short top", top, 0), ("short bottom", middle, 0), ("long top", long_top, 1), ("long bottom", long_middle, 1))}
    # At an edge without a neighbour half of the middle steel goes to the top (IS 456:2000 §D-1.6).
    for side in ("short", "long"):
        if strips[side + " top"]["M_kNm_m"] == 0:
            strips[side + " top"] = _strip(strips[side + " bottom"]["M_kNm_m"] / 2, t, side == "long", fck, fy, cover)
    weakest = min(strips.values(), key=lambda s: s["provided_mm2_m"] / s["d_mm"])
    shear = load * (lx - beam_width) / 2 / weakest["d_mm"]
    more = float(np.interp(t, (150, 175, 200, 225, 250, 275, 300), (1.3, 1.25, 1.2, 1.15, 1.1, 1.05, 1.)))      # §40.2.1.1
    strength = more * rc.table_19(100 * weakest["provided_mm2_m"] / (1e3 * weakest["d_mm"]), fck)
    before = self_weight if self_weight is not None else 25. * thickness
    final, later = _deflection(span, case, other / span, dead, live, before, strips, t, fck)
    hertz = frequency(lx, ly, t, dead + SUSTAINED_LIVE * live, fck)
    limits = 1e3 * span / 250, min(1e3 * span / 350, 20.)
    steel = max(s["needed_mm2_m"] / s["provided_mm2_m"] for s in strips.values())
    checks = dict(BENDING=steel, SHEAR=shear / strength, DEFLECTION=max(final / limits[0], later / limits[1]), FREQUENCY=MIN_FREQUENCY_HZ / hertz)
    return dict(lx_m=lx, ly_m=ly, span_m=span, case=case, thickness_mm=t, load_kN_m2=load, dead_kN_m2=dead, live_kN_m2=live, strips=strips, fck_MPa=fck,
                shear_kN_m=load * (lx - beam_width) / 2,
                shear_MPa=shear, shear_strength_MPa=strength, deflection_mm=final, deflection_limit_mm=limits[0], later_deflection_mm=later,
                later_deflection_limit_mm=limits[1], frequency_Hz=hertz, **{k.lower() + "_use": v for k, v in checks.items()},
                use=max(checks.values()), reason=";".join(k for k, v in checks.items() if v > 1))


def panels(payload, loads):
    """Every floor panel with its sides, loads per area and case of Table 26.

    An edge is continuous where another panel of the same floor lies on its other side along at least half of its length.
    [REF docs/source/components/nbc105/slab_design.py.md]
    """
    cells = defaultdict(list)
    for shell in payload["shells"]:
        if shell["category"] == "FLOOR":
            cells[str(shell["object"])].append(shell)
    carried = defaultdict(lambda: defaultdict(float))
    for row in loads:
        kind, _, name = str(row["source"]).partition(":")
        if kind == "AREA":
            carried[name][row["load_class"]] += float(row["unfactored_kN"])
            if row.get("component") == "self_weight_floor":
                carried[name]["SELF"] += float(row["unfactored_kN"])
    boxes = {}
    for name, shells in cells.items():
        points = np.array([payload["nodes"][str(n)] for s in shells for n in s["nodes"]], float)
        low, high = points.min(0), points.max(0)
        area = sum(s["area"] for s in shells)
        if high[2] - low[2] > 1e-6 or abs(area - np.prod(high[:2] - low[:2])) > 1e-3 * area:
            raise ValueError(f"Floor panel {name} is not a level rectangle.")
        boxes[name] = low, high, area
    found = []
    for name, (low, high, area) in boxes.items():
        joined = {0: 0, 1: 0}
        for axis in (0, 1):
            for own, at in ((high, 0), (low, 1)):
                along = 1 - axis
                shared = sum(max(0., min(high[along], b[1][along]) - max(low[along], b[0][along])) for other, b in boxes.items()
                             if other != name and abs(b[0][2] - low[2]) < 1e-6 and abs(b[at][axis] - own[axis]) < 1e-6)
                joined[axis] += shared >= .5 * (high[along] - low[along])
        sides, short = high[:2] - low[:2], 0 if high[0] - low[0] <= high[1] - low[1] else 1
        kinds = {(s["properties"]["thickness"], s["properties"]["material"]) for s in cells[name]}
        if len(kinds) != 1:
            raise ValueError(f"Floor panel {name} has more than one section.")
        thickness, material = kinds.pop()
        # An edge at the end of the short span is a long edge.
        found.append(dict(slab=name, x_m=float(low[0]), y_m=float(low[1]), z_m=float(low[2]), lx_m=float(sides[short]), ly_m=float(sides[1 - short]),
                          case=panel_case(short=joined[1 - short], long=joined[short]), thickness=thickness, material=material,
                          dead=carried[name]["DEAD"] / area, live=carried[name]["LIVE"] / area,
                          self_weight=carried[name]["SELF"] / area or None))
    return sorted(found, key=lambda p: (p["z_m"], p["y_m"], p["x_m"]))


def design(payload, loads, *, beam_width, fy=500.):
    """Design every floor panel of one layout. ``beam_width`` in m is the narrowest beam around the panels.

    [REF NBC105-2025 §3.6.1, printed p. 19]
    """
    rows = []
    for p in panels(payload, loads):
        found = design_panel(p["lx_m"], p["ly_m"], case=p["case"], thickness=p["thickness"], dead=p["dead"], live=p["live"],
                             beam_width=beam_width, fck=float(p["material"][1:]), fy=fy, self_weight=p["self_weight"])
        rows.append(dict(slab=p["slab"], x_m=p["x_m"], y_m=p["y_m"], z_m=p["z_m"], **found))
    return rows
