"""P25 fixed openings, embedded steel trial. Absolute mm in the R90 coordinate frame.
[REF docs/validation/P25_BOUNDARY_CLAUSES.md] An interpretation of C-H6.2.
Every physical steel solid occurs once. Exclude the full-height P25 plates.
"""

import itertools
from dataclasses import dataclass
from math import prod


@dataclass(frozen=True)
class Section:
    """One embedded H section: depth, width, web and flange in mm. [REF docs/source/components/model/p25_boundary.py.md]"""
    depth: int
    width: int
    web: int
    flange: int
    box: bool = False

    @property
    def strips(self):
        """Local (along wall, transverse) rectangles relative to centroid."""
        d, b, t, f = self.depth / 2, self.width / 2, self.web, self.flange
        flanges = [(-d, -b, -d + f, b), (d - f, -b, d, b)]
        webs = (
            [(-d + f, -b, d - f, -b + t), (-d + f, b - t, d - f, b)]
            if self.box
            else [(-d + f, -t / 2, d - f, t / 2)]
        )
        return flanges + webs

    @property
    def area(self):
        return sum((b - a) * (d - c) for a, c, b, d in self.strips)

    def inertia(self, strong=True):
        return sum(
            (d - c) * (b**3 - a**3) / 3 if strong else (b - a) * (d**3 - c**3) / 3
            for a, c, b, d in self.strips
        )

    @property
    def plastic_modulus(self):
        return sum(
            (d - c) * (b * abs(b) - a * abs(a)) / 2 for a, c, b, d in self.strips
        )


SECTIONS = {
    "JAMB": Section(450, 340, 25, 40),
    "BOX": Section(450, 450, 40, 40, True),
    "RAIL": Section(420, 240, 100, 22),
}
# No boundary member traverses a clear door opening.
X_LINES = (6000, 12000)
Y_LINES = (6000, 12000, 18000)
X_RUNS = ((6000, 7700), (10300, 12000), (12000, 13700), (16300, 18000))
Y_RUNS = ((6000, 8000), (8000, 10000), (10000, 12000))
LEVELS = (300, 1900) + tuple(range(3500, 94701, 1900))


def stations():
    """Junctions share a single concrete-filled built-up box in both directions. [REF docs/source/components/model/p25_boundary.py.md]"""
    for x in Y_LINES:
        for y in X_LINES:
            yield x, y, "X", "BOX"
        for y in (8000, 10000):
            yield x, y, "Y", "JAMB"
    for y in X_LINES:
        for x in (7700, 10300, 13700, 16300):
            yield x, y, "X", "JAMB"


def runs():
    """Yield each straight wall run with its axis, line, ends and openings. [REF docs/source/components/model/p25_boundary.py.md]"""
    for axis, lines, spans in (("X", X_LINES, X_RUNS), ("Y", Y_LINES, Y_RUNS)):
        for at in lines:
            for lo, hi in spans:
                yield axis, at, lo, hi


def point(axis, u, v, z):
    """Model coordinates of a point given along and across a wall line. [REF docs/source/components/model/p25_boundary.py.md]"""
    return (u, v, z) if axis == "X" else (v, u, z)


def panels():
    """Net 25 mm plates between flange faces. The origin is on the midplane. [REF docs/source/components/model/p25_boundary.py.md]"""
    rows = []
    for axis, at, lo, hi in runs():
        for i, (a, b) in enumerate(itertools.pairwise(LEVELS)):
            rows.append(
                {
                    "tag": f"WEB-{axis}{at}-{lo}-{i:02d}",
                    "level": i // 2 + 1,
                    "axis": axis,
                    "width": hi - lo - 450,
                    "height": b - a - 420,
                    "origin": point(axis, lo + 225, at, a + 210),
                }
            )
    return rows


def members():
    """Interoperable flange/web solids clipped at member faces, with no steel overlap. [REF docs/source/components/model/p25_boundary.py.md]"""
    rows = []
    for x, y, axis, kind in stations():
        u, v = point(axis, x, y, 0)[:2]
        for level in range(1, 26):
            low, high = (level - 1) * 3800, min(94910, level * 3800)
            boxes = [
                point(axis, u + a, v + b, low) + point(axis, u + c, v + d, high)
                for a, b, c, d in SECTIONS[kind].strips
            ]
            rows.append(
                {
                    "tag": f"VBE-{x}-{y}-{level:02d}",
                    "level": level,
                    "kind": "VBE",
                    "boxes": boxes,
                    "section": kind,
                }
            )
    for axis, at, lo, hi in runs():
        for i, z in enumerate(LEVELS):
            boxes = [
                point(axis, lo + 225, at + b, z + a)
                + point(axis, hi - 225, at + d, z + c)
                for a, b, c, d in SECTIONS["RAIL"].strips
            ]
            rows.append(
                {
                    "tag": f"HBE-{axis}{at}-{lo}-{i:02d}",
                    "level": z // 3800 + 1,
                    "kind": "HBE",
                    "boxes": boxes,
                    "section": "RAIL",
                }
            )
    for panel in panels():
        axis = panel["axis"]
        u, v, z = point(axis, *panel["origin"])
        box = point(axis, u, v - 12.5, z) + point(
            axis, u + panel["width"], v + 12.5, z + panel["height"]
        )
        rows.append(
            {
                "tag": panel["tag"],
                "level": panel["level"],
                "kind": "WEB",
                "boxes": [box],
                "section": "P25",
            }
        )
    return rows


def volume(row):
    """Steel volume in m³ with no steel counted in the filled core of a box. [REF docs/source/components/model/p25_boundary.py.md]"""
    return sum(prod(b[i + 3] - b[i] for i in range(3)) for b in row["boxes"]) / 1e9
