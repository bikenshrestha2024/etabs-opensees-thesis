"""Strength and bar selection for beams, columns, walls and coupling beams (kN, m for actions; mm, MPa for sections).

[REF NBC105-2025 Annex A §§4.1-4.4, 5.1-5.7, printed pp.60-80 (equations read from the page images)]
[REF IS 456:2000 §§26.5.1.6, 38.1, 39.3, 39.6, 40.1-40.4, 41.3-41.4, Tables 19-20]
[REF docs/source/components/nbc105/rc_section_design.py.md]
NBC 105 Annex A asks for limit state strength (§5.4) and gives the seismic rules. It prints no section strength
model, so the IS 456 model is used: its 0.87 fy steel stress is the one that the Annex A equations contain.
Compression is positive for N in this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math

import numpy as np

STEEL_FACTOR = .87                       # 1/1.15, IS 456 §38.1(f)
CONCRETE_FACTOR = .67 / 1.5              # IS 456 §38.1(c)
E_STEEL = 200000.
# HYSD design curve: share of 0.87 fy, inelastic strain [REF IS 456:2000 Fig. 23A]
HYSD = ((0., 0.), (.8, 0.), (.85, .0001), (.9, .0003), (.95, .0007), (.975, .001), (1., .002))
STIRRUP_FY_LIMIT = 415.                  # IS 456 §§26.5.1.6 and 40.4
# Table 19, M40 and above: 100 As/(bd), design shear strength in MPa
TABLE_19_M40 = ((.15, .30), (.25, .38), (.5, .51), (.75, .60), (1., .68), (1.25, .74), (1.5, .79), (1.75, .84),
                (2., .88), (2.25, .92), (2.5, .95), (2.75, .98), (3., 1.01))
TABLE_20_M40 = 4.                        # MPa
BEAM_MAX_RATIO, COLUMN_RATIOS = .025, (.01, .04)
OVERSTRENGTH = 1.4                       # Eqs. 4.1.3.1-4 and 4.2.3.1-2
COLUMN_BEAM_RATIO = 1.2                  # Eq. 4.4.4


def bar_area(diameter):
    """[REF docs/source/components/nbc105/rc_section_design.py.md]"""
    return math.pi * diameter ** 2 / 4


def steel_stress(strain, fy):
    """Design stress of Fe415 to Fe550 bars. [REF IS 456:2000 §38.1(e), Fig. 23A]"""
    share, inelastic = np.array(HYSD).T
    stress = share * STEEL_FACTOR * fy
    return np.sign(strain) * np.interp(np.abs(strain), stress / E_STEEL + inelastic, stress)


def interaction(width, depth, layers, fck, fy):
    """N-M design curve for compression at y = 0: arrays N (kN) rising and M about mid-depth (kN m).

    ``layers`` holds (distance from the compressed face, area). [REF IS 456:2000 §§38.1, 39.1]
    """
    y_bar, area = np.array(sorted(layers), dtype=float).T
    n = 160
    y = (np.arange(n) + .5) * depth / n
    axis = np.concatenate([depth * np.geomspace(.005, 1., 90), depth * np.geomspace(1.02, 60., 30)])[:, None]
    pivot = np.where(axis <= depth, .0035 / axis, .002 / np.maximum(axis - 3 * depth / 7, 1e-9))
    concrete = lambda e: CONCRETE_FACTOR * fck * np.where(e <= 0, 0., np.where(e < .002, 1 - (1 - e / .002) ** 2, 1.))
    fc = concrete(pivot * (axis - y)) * width * depth / n
    bar_strain = pivot * (axis - y_bar)
    fs = (steel_stress(bar_strain, fy) - concrete(bar_strain)) * area
    force = fc.sum(1) + fs.sum(1)
    moment = (fc * (depth / 2 - y)).sum(1) + (fs * (depth / 2 - y_bar)).sum(1)
    pull = -STEEL_FACTOR * fy * area
    force = np.concatenate([[pull.sum()], force]) / 1e3
    moment = np.concatenate([[(pull * (depth / 2 - y_bar)).sum()], moment]) / 1e6
    order = np.argsort(force, kind="stable")
    return force[order], moment[order]


def moment_capacity(curve, axial):
    """Moment strength at each axial force. NaN marks a force beyond the section.

    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    return np.interp(axial, *curve, left=np.nan, right=np.nan)


def use(demand, capacity):
    """Demand over capacity. No strength left gives infinity.

    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    demand, capacity = np.broadcast_arrays(np.asarray(demand, float), np.asarray(capacity, float))
    out = np.full(demand.shape, np.inf)
    good = np.isfinite(capacity) & (capacity > 0)
    out[good] = demand[good] / capacity[good]
    return out


# IS 456:2000 Tables 19 and 20, same reinforcement percentages as the M40 column above.
_LOWER_SHEAR = {
    30: (.29, .37, .50, .59, .66, .71, .76, .80, .84, .88, .91, .94, .96),
    35: (.29, .37, .50, .59, .67, .73, .78, .82, .86, .90, .93, .96, .99),
}


def table_20(fck):
    """IS 456 maximum shear stress in MPa for supported frame grades. [REF docs/source/components/nbc105/rc_section_design.py.md]"""
    if math.isfinite(fck) and fck >= 40:
        return TABLE_20_M40
    if fck not in _LOWER_SHEAR:
        raise ValueError("Use M30, M35 or M40 and above for the shear tables.")
    return {30: 3.5, 35: 3.7}[fck]


def table_19(percent, fck=40):
    """[REF IS 456:2000 Table 19] Interpolate only in percentage of tension reinforcement."""
    table_20(fck)
    grid, upper = np.array(TABLE_19_M40).T
    return float(np.interp(percent, grid, _LOWER_SHEAR.get(fck, upper)))



# --- beams -------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Face:
    """Bars on one face of a beam, at most two equal layers.

    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    count: int
    diameter: float
    layers: int

    @property
    def area(self):
        return self.count * bar_area(self.diameter)

    def positions(self, edge):
        """(distance from this face, area) of each layer. ``edge`` is the distance to the hoop's inner face."""
        gap = self.diameter + max(self.diameter, 25.)
        return [(edge + self.diameter / 2 + k * gap, self.area / self.layers) for k in range(self.layers)]


@lru_cache(None)
def beam_faces(width, edge):
    """Bar choices for one face, by rising area. Clear gaps are at least the bar size and 25 mm (IS 456 §26.3.2).

    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    found = []
    for db in (16., 20., 25., 32.):
        fit = int((width - 2 * edge + max(db, 25.)) // (db + max(db, 25.)))
        found += [Face(n, db, 1) for n in range(3, fit + 1)]
        found += [Face(2 * n, db, 2) for n in range(max(3, fit // 2 + 1), fit + 1)]
    found.sort(key=lambda f: (f.area, f.layers, f.count))
    return tuple(found)


def side_bars(width, depth):
    """(rows, bar size) of the side-face bars, two bars in each row. [REF IS 456:2000 §26.5.1.3]"""
    if depth <= 750:
        return 0, 16.
    rows = math.ceil((depth - 120) / 300) - 1
    size = next(d for d in (12., 16., 20., 25.) if 2 * rows * bar_area(d) >= .001 * width * depth)
    return rows, size


@lru_cache(None)
def beam_curve(width, depth, tension, compression, edge, fck, fy):
    """[REF IS 456:2000 §§38.1, 39.1 and docs/source/components/nbc105/rc_section_design.py.md]"""
    layers = [(depth - y, a) for y, a in tension.positions(edge)] + compression.positions(edge)
    rows, size = side_bars(width, depth)
    layers += [(depth * (k + 1) / (rows + 1), 2 * bar_area(size)) for k in range(rows)]
    return interaction(width, depth, layers, fck, fy)


def effective_depth(depth, face, edge):
    """[REF docs/source/components/nbc105/rc_section_design.py.md]"""
    return depth - sum(y for y, _ in face.positions(edge)) / face.layers


def beam_minimum_ratio(fck, fy):
    """[REF NBC105-2025 Annex A Eq. 4.1.2, printed p.60]"""
    return .24 * math.sqrt(fck) / fy


def torsion_moment(torque, width, depth):
    """[REF IS 456:2000 §41.4.2] equivalent bending moment of a torque."""
    return np.abs(torque) * (1 + depth / width) / 1.7


def select_beam_faces(axial, hogging, torque, *, width, depth, edge, fck, fy, column_face, floor_area=0., minimum_areas=(0., 0.)):
    """Smallest top and bottom bars for concurrent sets of N, hogging moment and torque.

    Returns (top, bottom, use, reason). [REF NBC105-2025 Annex A §4.1.2, printed pp.60-61; IS 456 §41.4.2]
    """
    menu = beam_faces(width, edge)
    extra = torsion_moment(torque, width, depth)
    needs = np.maximum(hogging + extra, 0.), np.maximum(extra - hogging, 0.)

    def allowed(face, other):
        d = effective_depth(depth, face, edge)
        return (face.area >= beam_minimum_ratio(fck, fy) * width * d and face.area >= floor_area
                and face.area <= BEAM_MAX_RATIO * width * d and (other is None or face.area >= .5 * other.area))

    def ratio(face, other, need):
        return float(use(need, moment_capacity(beam_curve(width, depth, face, other, edge, fck, fy), axial)).max())

    top = bottom = next(f for f in menu if allowed(f, None))
    reason = ""
    for _ in range(12):
        before = top, bottom
        for side in (0, 1):
            other = (bottom, top)[side]
            fits = [f for f in menu if allowed(f, other if side and column_face else None)]
            # A plated trial can retain a lower bound from a separately checked common cage.
            # Never silently drop that bound if the chosen practical menu cannot meet it.
            fits = [f for f in fits if f.area + 1.e-8 >= minimum_areas[side]]
            if not fits:
                raise ValueError("Retained beam steel exceeds the feasible face menu")
            fits = [f for f in fits if f.area >= (top, bottom)[side].area] or fits[-1:]
            pick = next((f for f in fits if ratio(f, other, needs[side]) <= 1), None)
            if pick is None:
                pick, reason = fits[-1], "SECTION_TOO_SMALL_FOR_BENDING"
            if side:
                bottom = pick
            else:
                top = pick
        if (top, bottom) == before:
            break
    worst = max(ratio(top, bottom, needs[0]), ratio(bottom, top, needs[1]))
    return top, bottom, worst, reason if worst > 1 else ""


def hoop_shear(row):
    """Shear in kN for which the hoops of a designed beam or column were chosen, the largest of three.

    These are the shear of the analysis, the shear of a yielding member and, above braces, the pull of a buckled brace.
    [REF NBC105-2025 Annex A §4.1.3(f), printed p. 63, and Annex B §6.1, printed p. 93]
    """
    return max(row["V_analysis_kN"], row["V_capacity_kN"], row.get("V_brace_pull_kN", 0.))


def _beam_hoop_limits(shear, torque, *, width, depth, edge, tension, fck, fy, hinge, smallest_bar, tie_centre):
    """Closed hoops for V (kN) and T (kN m). [REF IS 456 §§26.5.1.6, 40.4, 41.3-41.4; Annex A §4.1.3(d,f,g)]"""
    d = effective_depth(depth, tension, edge)
    fys = min(fy, STIRRUP_FY_LIMIT)
    stress = (shear + 1.6 * torque / (width / 1e3)) * 1e3 / (width * d)
    concrete = table_19(100 * tension.area / (width * d), fck)
    b1, d1 = width - 2 * (edge + tension.diameter / 2), depth - 2 * (edge + tension.diameter / 2)
    per_mm = max(torque * 1e6 / (b1 * d1 * STEEL_FACTOR * fys) + shear * 1e3 / (2.5 * d1 * STEEL_FACTOR * fys)
                 if stress > concrete else 0., (stress - concrete) * width / (STEEL_FACTOR * fys),
                 .4 * width / (STEEL_FACTOR * fys))
    # §41.4.3 puts the torsion part in the two outer legs.
    outer = torque * 1e6 / (b1 * d1 * STEEL_FACTOR * fys) if stress > concrete else 0.
    limit = max(75., min(d / 4, 8 * smallest_bar, 100.)) if hinge else min(d / 2, 300.)
    x1, y1 = width - 2 * tie_centre, depth - 2 * tie_centre
    if torque and stress > concrete:
        limit = min(limit, x1, (x1 + y1) / 4)        # IS 456 §26.5.1.7
    return stress, concrete, per_mm, outer, limit


def select_beam_hoops(shear, torque, *, width, depth, edge, tension, fck, fy, hinge, smallest_bar,
                      tie_centre, opposite=None):
    """Check each possible tension face before choosing a common transverse cage.

    A larger area in two layers can have less effective depth. The worst stress,
    total area, outer-leg demand and pitch limit can come from different faces.
    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    faces = (tension,) if opposite is None else (tension, opposite)
    limits = [_beam_hoop_limits(shear, torque, width=width, depth=depth, edge=edge, tension=f,
                                fck=fck, fy=fy, hinge=hinge, smallest_bar=smallest_bar,
                                tie_centre=tie_centre) for f in faces]
    shear_limit = table_20(fck)
    stress = max(v[0] for v in limits)
    # Report the concrete contribution paired with the controlling area.
    _, concrete, per_mm, _, _ = max(limits, key=lambda v: (v[2], v[0], v[1]))
    outer = max(v[3] for v in limits)
    limit = min(v[4] for v in limits)
    choices = []
    for dia in (10., 12., 16.):
        for legs in (4, 6):
            for pitch in (75., 100., 125., 150., 200., 250., 300.):
                if pitch <= limit + 1e-9 and legs * bar_area(dia) / pitch >= per_mm and 2 * bar_area(dia) / pitch >= outer:
                    choices.append((legs * bar_area(dia) / pitch, -pitch, dia, legs))
    safe = stress <= shear_limit
    if choices:
        _, pitch, dia, legs = min(choices)
    else:
        pitch, dia, legs = -75., 16., 6
    provided = legs * bar_area(dia) / -pitch
    return dict(hoop_mm=dia, legs=legs, spacing_mm=-pitch, stress_MPa=stress, stress_limit_MPa=shear_limit,
                **({"both_tension_faces": True} if opposite is not None else {}),
                concrete_MPa=concrete, needed_mm2_per_m=per_mm * 1e3, provided_mm2_per_m=provided * 1e3,
                use=max(stress / shear_limit, per_mm / provided),
                reason="" if choices and safe else "SECTION_TOO_SMALL_FOR_SHEAR")


# --- columns -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Cage:
    """Square column cage with the same bars on every side, single or in pairs in contact.

    ``corner`` is the number of extra bars in each corner, in contact with the pair there and on its inner side.
    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    per_side: int
    diameter: float
    bundle: int = 1
    corner: int = 0

    @property
    def count(self):
        return self.bundle * (4 * self.per_side - 4) + 4 * self.corner

    @property
    def area(self):
        return self.count * bar_area(self.diameter)


def saved_cage(row):
    """The cage of one column of a saved design. [REF docs/source/components/nbc105/rc_section_design.py.md]"""
    return Cage(row["bars_per_side"], row["bar_mm"], row.get("bundle", 1), row.get("corner_bars", 0))


def bar_text(row):
    """The main bars of one column of a saved design in words. [REF docs/source/components/nbc105/rc_section_design.py.md]"""
    corner = f", {row['bundle'] + row['corner_bars']} at each corner" if row.get("corner_bars") else ""
    return f"{row['bars']} T{row['bar_mm']:.0f}" + (" in pairs" if row.get("bundle") == 2 else "") + corner


def diagonal_text(row):
    """The bars of each diagonal of one coupling beam of a saved design in words. [REF docs/source/components/nbc105/rc_section_design.py.md]"""
    count, size = row["diagonal_bars"] or (0, 0.)
    layout = f", {row['diagonal_columns']} side by side, {row['diagonal_angle_deg']:g}° steep" if row.get("diagonal_columns") else ""
    return f"{count} T{size:.0f} in each diagonal{layout}"


@lru_cache(None)
def column_cages(size, edge):
    """Cages from 1% to 4% steel by rising area. Pairs in contact follow when one layer cannot give the area.

    A pair is spaced as one bar of equal area. A third bar in each corner comes last, for columns that no whole row of pairs suits below 4%.
    IS 456 allows up to four bars in contact. [REF NBC105-2025 Annex A §4.2.2, printed p.65; IS 456:2000 §26.1.1]
    """
    found = []
    for db in (25., 32., 36.):
        for k in range(4, 15):
            cage = Cage(k, db)
            pitch = (size - 2 * edge - db) / (k - 1)
            if pitch >= db + max(1.5 * db, 40.) and pitch <= 300 and COLUMN_RATIOS[0] <= cage.area / size ** 2 <= COLUMN_RATIOS[1]:
                found.append(cage)
    found.sort(key=lambda c: (c.area, c.count))
    single = found[-1].area if found else 0.
    pairs = []
    for db in (32., 36.):
        joined = db * math.sqrt(2)
        for k in range(4, 15):
            cage = Cage(k, db, 2)
            pitch = (size - 2 * edge - joined) / (k - 1)
            if pitch >= 2.5 * joined and pitch <= 300 and single < cage.area <= COLUMN_RATIOS[1] * size ** 2:
                pairs.append(cage)
    pairs.sort(key=lambda c: (c.area, c.count))
    most = pairs[-1].area if pairs else math.inf
    corners = [c for p in pairs if most < (c := Cage(p.per_side, p.diameter, 2, 1)).area <= COLUMN_RATIOS[1] * size ** 2]
    return tuple(found + pairs + sorted(corners, key=lambda c: (c.area, c.count)))


@lru_cache(None)
def column_curve(size, cage, edge, fck, fy):
    """[REF IS 456:2000 §§38.1, 39.1 and docs/source/components/nbc105/rc_section_design.py.md]"""
    ys = np.linspace(edge + cage.diameter / 2, size - edge - cage.diameter / 2, cage.per_side)
    a = cage.bundle * bar_area(cage.diameter)
    extra = 2 * cage.corner * bar_area(cage.diameter)
    return interaction(size, size, [(y, a * cage.per_side + extra if k in (0, cage.per_side - 1) else 2 * a)
                                    for k, y in enumerate(ys)], fck, fy)


def column_use(cage, axial, moment_y, moment_z, *, size, edge, fck, fy, height_mm, curve=None):
    """Biaxial use with the minimum eccentricity. [REF IS 456:2000 §§25.4, 39.3, 39.6]"""
    axial = np.asarray(axial, float)
    if curve is None:
        curve = column_curve(size, cage, edge, fck, fy)
    capacity = moment_capacity(curve, axial)
    least = np.maximum(axial, 0) * max(height_mm / 500 + size / 30, 20.) / 1e3
    puz = (.45 * fck * (size ** 2 - cage.area) + .75 * fy * cage.area) / 1e3
    power = np.clip(1 + (axial / puz - .2) / .6, 1., 2.)
    ry, rz = (use(np.abs(m), capacity) for m in (moment_y, moment_z))
    # The minimum eccentricity acts about one axis at a time.
    biaxial = np.where(np.isfinite(ry + rz), np.power(np.where(np.isfinite(ry), ry, 0), power)
                       + np.power(np.where(np.isfinite(rz), rz, 0), power), np.inf) ** (1 / power)
    limit = (.4 * fck * (size ** 2 - cage.area) + .67 * fy * cage.area) / 1e3
    return np.maximum.reduce([biaxial, use(least, capacity), axial / limit * (np.maximum(np.abs(moment_y), np.abs(moment_z)) <= least)])


def select_column_hoops(shear, axial, *, size, edge, cover, cage, fck, fy, clear_mm):
    """Hoops for the hinge zone and the middle. [REF NBC105-2025 Annex A §§4.2.3, 4.3, printed pp. 65–70; IS 456 §§40.2.2, 40.4]"""
    from components.nbc105.annex_a_rc_detailing import rc_column_confinement_requirement

    d = size - edge - cage.diameter / 2
    fys = min(fy, STIRRUP_FY_LIMIT)
    stress = shear * 1e3 / (size * d)
    shear_limit = table_20(fck)
    concrete = table_19(100 * cage.area / 2 / (size * d), fck) * min(1.5, 1 + 3 * max(axial, 0.) * 1e3 / (size ** 2 * fck))
    per_mm = max((stress - concrete) * size / (STEEL_FACTOR * fys), .4 * size / (STEEL_FACTOR * fys))
    pitch = 25 * math.floor(min(size / 4, 8 * cage.diameter, 100.) / 25)
    core = size - 2 * cover
    ash_term = max(.18 * (size ** 2 / core ** 2 - 1), .05) * pitch * fck / fy
    choices = []
    for dia in (10., 12., 16.):
        for legs in range(4, cage.per_side + 1):
            link = (core - dia) / (legs - 1) + dia
            if link <= 300 and bar_area(dia) >= ash_term * link and legs * bar_area(dia) / pitch >= per_mm:
                choices.append((legs * bar_area(dia), dia, legs, link))
    if not choices:
        return dict(reason="NO_HOOP_CHOICE", use=math.inf, stress_MPa=stress)
    area, dia, legs, link = min(choices)
    base = rc_column_confinement_requirement(
        width_mm=size, depth_mm=size, clear_length_mm=clear_mm, cover_mm=cover, longitudinal_bar_diameter_mm=cage.diameter,
        longitudinal_bar_count=cage.count, hoop_diameter_mm=dia, hoop_spacing_mm=pitch, leg_spacing_mm=link,
        fck_mpa=fck, fy_hoop_mpa=fy)
    middle = next(s for s in (200., 175., 150., 125., pitch) if s <= size / 2 and (s == pitch or area / s >= per_mm))
    return dict(hoop_mm=dia, legs=legs, link_mm=link, spacing_mm=float(pitch), middle_spacing_mm=float(middle),
                confined_length_mm=base["lo_mm"], ash_needed_mm2=ash_term * link, ash_provided_mm2=bar_area(dia),
                stress_MPa=stress, concrete_MPa=concrete, stress_limit_MPa=shear_limit,
                needed_mm2_per_m=per_mm * 1e3, provided_mm2_per_m=area / pitch * 1e3,
                use=max(stress / shear_limit, per_mm * pitch / area),
                reason="" if stress <= shear_limit else "SECTION_TOO_SMALL_FOR_SHEAR")


# --- walls -------------------------------------------------------------------------------------------------------

# (diameter, spacing) of two curtains
WEB_BARS = tuple(sorted(((d, s) for d in (12., 16., 20., 25.) for s in (100., 125., 150., 200.)), key=lambda v: bar_area(v[0]) / v[1]))
EDGE_RATIOS = (.008, .01, .0125, .015, .02, .025, .03, .035, .04, .05, .06)


# Clear cover of 40 mm, the largest horizontal bar (28 mm) and half of a 25 mm vertical bar.
WALL_BAR_CENTRE = 80.5


def web_ratio(bars, thickness):
    """[REF docs/source/components/nbc105/rc_section_design.py.md]"""
    return 2 * bar_area(bars[0]) / (bars[1] * thickness)


def edge_bars(ratio, thickness, length):
    """Bars of one wall end zone for at least this ratio: (count, diameter, provided ratio).

    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    choices = []
    for db in (16., 20., 25., 32., 36.):
        count = max(6, 2 * math.ceil(ratio * thickness * length / bar_area(db) / 2))
        perimeter = 2 * (thickness + length - 4 * WALL_BAR_CENTRE)
        if count * (db + 40.) <= 2 * perimeter:      # bars may also be bundled in pairs along the zone edge
            choices.append((count * bar_area(db), count, db))
    if not choices:
        return None
    area, count, db = min(choices)
    return count, db, area / (thickness * length)


@lru_cache(None)
def wall_curve(length, thickness, web, edge, zone, fck, fy):
    """In-plane curve with web steel between the end zones.

    [REF IS 456:2000 §§38.1, 39.1 and docs/source/components/nbc105/rc_section_design.py.md]
    """
    inner = np.linspace(zone, length - zone, 41)
    inner = (inner[1:] + inner[:-1]) / 2
    ends = (np.arange(8) + .5) * zone / 8
    layers = [(y, web * thickness * (length - 2 * zone) / 40) for y in inner]
    layers += [(y, edge * thickness * zone / 8) for y in (*ends, *(length - ends))]
    return interaction(thickness, length, layers, fck, fy)


@lru_cache(None)
def wall_weak_curve(length, thickness, steel, fck, fy):
    """Out-of-plane curve: the two curtains are the tension and compression steel.

    [REF IS 456:2000 §§38.1, 39.1 and docs/source/components/nbc105/rc_section_design.py.md]
    """
    return interaction(length, thickness, [(WALL_BAR_CENTRE, steel / 2), (thickness - WALL_BAR_CENTRE, steel / 2)], fck, fy)


@lru_cache(None)
def wall_choices(length, thickness, zone, *, practical=False):
    """(steel area, web bars, web ratio, end bars or None, end ratio) by rising area.

    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    from components.nbc105.annex_a_rc_detailing import WALL_WEB_MIN_RATIO

    found = []
    for bars in WEB_BARS:
        web = web_ratio(bars, thickness)
        if web < WALL_WEB_MIN_RATIO or bars[0] > thickness / 10 or bars[1] > min(length / 5, 3 * thickness, 450):
            continue
        # Annex A §5.3(4), p.78. In the constructability trial check actual bar area after rounding.
        ratios = (*EDGE_RATIOS, .039) if practical else EDGE_RATIOS
        for ratio in (None, *ratios):
            ends = None if ratio is None else edge_bars(ratio, thickness, zone)
            if ratio is not None and (ends is None or ends[2] < web or ends[2] > .06):
                continue
            edge = web if ends is None else ends[2]
            if practical and edge > .04:
                continue
            found.append((thickness * (web * (length - 2 * zone) + 2 * edge * zone), bars, web, ends, edge))
    found.sort(key=lambda v: v[0])
    return tuple(found)


def horizontal_bars(needed_per_mm, thickness, length):
    """Smallest two-curtain horizontal bars, 20 mm at most where these are enough.

    Thicker bars push the vertical bars inwards, where the diagonals of the coupling beams have to pass.
    [REF NBC105-2025 Annex A §§5.1(4,8,9), 5.2(4), printed pp. 76–77]
    """
    for bars in (*sorted(WEB_BARS, key=lambda v: v[0] > 20), (28., 100.)):       # the last one is for walls thicker than 1.1 m at the shear limit
        if (2 * bar_area(bars[0]) / bars[1] >= needed_per_mm and bars[0] <= thickness / 10
                and bars[1] <= min(length / 5, 3 * thickness, 450)):
            return bars
    return None


def link_area(spacing, h, gross, core, fck, fy):
    """Area of one confining link in mm². [REF NBC105-2025 Annex A Eq. 4.3.3, printed p.69]"""
    return max(.18 * (gross / core - 1), .05) * spacing * h * fck / fy


def diagonal_steel_mm2(shear, axial, *, fy, angle_deg):
    """Area of each diagonal for the shear (or 2M / span) and the axial force together, forces in kN.

    Annex A §5.5(2) wants the diagonals alone to carry shear, bending and axial compression, but Eq. 5.5.2(b) holds only the
    shear. Two straight diagonals in equilibrium add N / cos(angle) to V / sin(angle). Tension counts the same way,
    because only the steel can carry it.
    [REF NBC105-2025 Annex A §5.5(2) and Eq. 5.5.2(b), printed p.79]
    """
    from components.sections.lintel_diagonal_design import ASD_COEFF

    angle = math.radians(angle_deg)
    return (np.abs(shear) / math.sin(angle) + np.abs(axial) / math.cos(angle)) * 1e3 / (ASD_COEFF * fy)


@lru_cache(None)
def diagonal_groups(db, count, *, width_limit, depth, span, fck, fy, steepest=33., cover=40., hoop=16.):
    """Rectangular cages of ``count`` bars that fit in a coupling beam, in mm and degrees.

    One diagonal of each direction lies on each side of the mid-plane. A cage is ``width_limit`` wide at most, and at
    the wall face its projected depth stays inside the cover. The angle falls from ``steepest`` until it does. A cage
    deeper than 300 mm gets two overlapping hoops, so that no hoop is longer than 300 mm (§4.3).
    [REF NBC105-2025 Annex A §§4.3, 5.5(2)-(4), Fig. 5-1, printed pp.67-70, 78-80]
    [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    found = []
    for across in range(2, 5):
        deep = count // across
        if count % across or deep < 2:
            continue
        pitch = db + max(25, db)
        wide, high = (2 * hoop + db + (n - 1) * pitch for n in (across, deep))
        if wide > width_limit or high > 500:
            continue
        angle = math.radians(steepest)
        while angle > 0 and span * math.tan(angle) + high / math.cos(angle) > depth - 2 * cover:
            angle -= math.radians(.25)
        if angle <= 0:
            continue
        split = high > 300                           # both hoops enclose at least one shared row, in staggered planes
        leg = max(wide, (deep // 2) * pitch + 2 * hoop + db if split else high)
        spacing = min(50, (wide + 2 * cover) // 4, (high + 2 * cover) // 4)
        ash = link_area(spacing, leg, (wide + 2 * cover) * (high + 2 * cover), wide * high, fck, fy)
        if leg <= 300 and ash <= bar_area(hoop):
            found.append((angle, across, deep, wide, high, ash, spacing, leg, 2 if split else 1))
    return tuple(found)


def coupling_beam_bars(shear, axial, *, thickness, depth, span, fck, fy, wall_face, plate=0., bars=(16., 20., 25., 32.)):
    """Lightest bar group of each diagonal that carries shear and axial force and passes between the wall bars, or None.

    ``shear`` and ``axial`` are single values, or arrays with the two forces that act together in each combination.
    ``wall_face`` is the distance from the concrete face to the inner side of the vertical wall bars in mm.
    ``plate`` is the thickness of a steel plate in the middle of the walls beside the beam. The bars run on into these
    walls, so each cage keeps the clear distance of its bars, 25 mm at least, to the plate.
    [REF NBC105-2025 Annex A §5.5, printed pp.78-80] [REF docs/source/components/nbc105/rc_section_design.py.md]
    """
    choices = []
    for db in bars:
        gap = max(25., db)
        limit = (thickness - plate) / 2 - wall_face - (gap if plate else gap / 2)
        for count in range(4, 37):
            for angle, across, deep, wide, high, _, spacing, _, sets in diagonal_groups(
                    db, count, width_limit=limit, depth=depth, span=span, fck=fck, fy=fy):
                degrees, area = math.degrees(angle), count * bar_area(db)
                needed = float(np.max(diagonal_steel_mm2(shear, axial, fy=fy, angle_deg=degrees)))
                if needed <= area:
                    choices.append((area, count, -degrees, dict(
                        count=count, db=db, across=across, deep=deep, angle_deg=degrees, needed_mm2=needed,
                        cage_mm=[wide, high], hoops_mm=[16., spacing, sets])))
    return min(choices, key=lambda c: c[:3])[3] if choices else None
