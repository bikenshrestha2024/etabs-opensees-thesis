"""Elastic buckling stress of a square tube with flat ribs under even compression, by finite strips.

A width limit of a code table looks at one plate at a time and takes its edges as held. A rib along the middle of a face holds the
wall only when it is stiff enough. The strips let wall and ribs move together, so a rib that is too weak shows up as a long wave.
[REF docs/source/components/sections/strip_buckling.py.md]
"""
from __future__ import annotations

import functools
import math

import numpy as np
from scipy.linalg import eigh

E_MODULUS, POISSON = 2e5, .3            # N/mm2, -
_X, _W = np.polynomial.legendre.leggauss(6)
_POINTS, _WEIGHTS = (_X + 1) / 2, _W / 2
FACE_STRIPS, RIB_STRIPS = 8, 4
SHORTEST, LONGEST, WAVES = 60., 1700., 40          # half waves in mm. A longer wave is buckling of the whole brace, which has its own check


def _strip(width, thick, wave, e, nu):
    """Stiffness and geometric stiffness for 1 N/mm2 of one strip and one half wave. Order u1 v1 u2 v2 w1 r1 w2 r2, u across and v along."""
    k, shear = math.pi / wave, e / 2 / (1 + nu)
    plane, bend = e / (1 - nu ** 2), e * thick ** 3 / 12 / (1 - nu ** 2)
    stiff, geometric = np.zeros((8, 8)), np.zeros((8, 8))
    elastic = np.array([[plane, nu * plane, 0], [nu * plane, plane, 0], [0, 0, shear]])
    curved = bend * np.array([[1, nu], [nu, 1]])
    for s, weight in zip(_POINTS, _WEIGHTS * width * wave / 2):
        n1, n2, d = 1 - s, s, 1 / width
        strain = np.array([[-d, 0, d, 0], [0, -k * n1, 0, -k * n2], [k * n1, -d, k * n2, d]])
        stiff[:4, :4] += strain.T @ elastic @ strain * thick * weight
        shape = np.array([1 - 3 * s ** 2 + 2 * s ** 3, width * (s - 2 * s ** 2 + s ** 3), 3 * s ** 2 - 2 * s ** 3, width * (s ** 3 - s ** 2)])
        slope = np.array([(6 * s ** 2 - 6 * s) / width, 1 - 4 * s + 3 * s ** 2, (6 * s - 6 * s ** 2) / width, 3 * s ** 2 - 2 * s])
        curve = np.array([(12 * s - 6) / width ** 2, (6 * s - 4) / width, (6 - 12 * s) / width ** 2, (6 * s - 2) / width])
        bent = np.array([-curve, k ** 2 * shape])
        stiff[4:, 4:] += (bent.T @ curved @ bent + 2 * bend * (1 - nu) * k ** 2 * np.outer(slope, slope)) * weight
        geometric[4:, 4:] += thick * k ** 2 * np.outer(shape, shape) * weight
        along = np.array([[n1, 0, n2, 0], [0, n1, 0, n2]])
        geometric[:4, :4] += thick * k ** 2 * along.T @ along * weight
    return stiff, geometric


def critical_stress(nodes, strips, wave, fixed=(), *, e=E_MODULUS, nu=POISSON):
    """Lowest buckling stress in N/mm2 for one half wave of length ``wave``. ``nodes`` are (x, z) in mm and ``strips`` (node, node, thickness).

    Each node moves in x, along the member and in z, and turns. ``fixed`` lists held movements as 4 x node + 0 to 3.
    [REF docs/source/components/sections/strip_buckling.py.md]
    """
    size = 4 * len(nodes)
    stiff, geometric = np.zeros((size, size)), np.zeros((size, size))
    for i, j, thick in strips:
        across, up = nodes[j][0] - nodes[i][0], nodes[j][1] - nodes[i][1]
        width = math.hypot(across, up)
        c, s = across / width, up / width
        turn = np.zeros((8, 8))
        for end, (u, w) in enumerate(((0, 4), (2, 6))):
            at = 4 * end
            turn[u, at], turn[u, at + 2], turn[u + 1, at + 1] = c, s, 1
            turn[w, at], turn[w, at + 2], turn[w + 1, at + 3] = -s, c, 1
        place = np.ix_(*[[4 * i + q for q in range(4)] + [4 * j + q for q in range(4)]] * 2)
        own, moved = _strip(width, thick, wave, e, nu)
        stiff[place] += turn.T @ own @ turn
        geometric[place] += turn.T @ moved @ turn
    free = np.ix_(*[[q for q in range(size) if q not in fixed]] * 2)
    return float(1 / eigh(geometric[free], stiff[free], eigvals_only=True)[-1])


def _tube(width, wall, ribs):
    """Middle lines of the tube walls, and ribs from the outside of the wall to their tips."""
    side = (width - wall) / 2
    corners = [np.array(p, float) for p in ((-side, -side), (side, -side), (side, side), (-side, side))]
    nodes = [tuple(corners[f] + (corners[(f + 1) % 4] - corners[f]) * i / FACE_STRIPS) for f in range(4) for i in range(FACE_STRIPS)]
    around = len(nodes)
    strips = [(i, (i + 1) % around, wall) for i in range(around)]
    if ribs:
        depth, thick = ribs
        for f, out in enumerate(np.array(((0, -1), (1, 0), (0, 1), (-1, 0)), float)):
            last = f * FACE_STRIPS + FACE_STRIPS // 2
            root = np.array(nodes[last])
            for reach in (wall / 2 + depth * j / RIB_STRIPS for j in range(RIB_STRIPS + 1)):
                nodes.append(tuple(root + out * reach))
                strips.append((last, len(nodes) - 1, thick))
                last = len(nodes) - 1
    return nodes, strips


@functools.lru_cache(maxsize=64)
def square_tube(width_m, wall_m, ribs_m=()):
    """(lowest buckling stress in N/mm2, its half wave in m) of a square tube with one flat rib (depth, thickness) along the middle of each face.

    [REF docs/source/components/sections/strip_buckling.py.md]
    """
    nodes, strips = _tube(1e3 * width_m, 1e3 * wall_m, tuple(1e3 * v for v in ribs_m))
    found = [(critical_stress(nodes, strips, wave), wave / 1e3) for wave in np.geomspace(SHORTEST, LONGEST, WAVES)]
    return min(found)
