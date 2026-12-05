"""Rule-by-rule cyclic concrete model of Chang and Mander (1994), Sec. 3.9 (Rules 1 to 15), for comparison only.

Stateless pieces: the non-dimensional Tsai functions, compression and tension envelopes with spalling and cracking (Rules 1, 2, 5, 6), the tension-origin
shift, the start, end and slope of every connecting curve (Rules 3, 4, 7 to 15, including the modified Rules 7* and 8*), the A-B relation of Rules 11 and
12 and the post-cracking targets of Rules 13 to 15. The unloading regression is in concrete_chang_mander_1994 (Eqs. 3-150 to 3-169). Strains and stresses may
be used signed (compression negative) or as magnitudes throughout. The rule-switching driver is not provided. Nothing is applied to the building model.
[REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 3.9]
"""
from __future__ import annotations

import math
from typing import NamedTuple

from . import concrete_chang_mander_1994 as _c


class Segment(NamedTuple):
    """Start (eI, fI, EI) and end (eF, fF, EF) of a connecting curve. [REF L060 Eq. 3-145 to 3-149]"""
    e_i: float
    f_i: float
    E_i: float
    e_f: float
    f_f: float
    E_f: float

    def stress(self, e: float) -> float:
        return _c.transition_curve_stress(e, self.e_i, self.f_i, self.e_f, self.f_f, self.E_i, self.E_f)


def tsai_D(x: float, n: float, r: float) -> float:
    """D(x) = 1 + (n - r/(r-1)) x + x^r/(r-1), or 1 + (n - 1 + ln x) x for r = 1. [REF L060 Eq. 3-126]"""
    if abs(r - 1.0) < 1e-12:
        return 1.0 + (n - 1.0 + math.log(x)) * x
    return 1.0 + (n - r / (r - 1.0)) * x + x ** r / (r - 1.0)


def tsai_y(x: float, n: float, r: float) -> float:
    """y(x) = n x / D(x). [REF L060 Eq. 3-124]"""
    return n * x / tsai_D(x, n, r)


def tsai_z(x: float, n: float, r: float) -> float:
    """z(x) = (1 - x^r)/D(x)^2, tangent modulus over Ec. [REF L060 Eq. 3-125]"""
    return (1.0 - x ** r) / tsai_D(x, n, r) ** 2


def spalling_strain_ratio(x_cr: float, n: float, r: float) -> float:
    """x_sp = x_cr - y(x_cr)/(n z(x_cr)), end of the tangent line from the critical strain. [REF L060 Eq. 3-129, 3-138]"""
    return x_cr - tsai_y(x_cr, n, r) / (n * tsai_z(x_cr, n, r))


def critical_strain_roots_from_spalling(x_sp: float, n: float, r: float) -> list[float]:
    """All critical strains x_cr > 1 whose tangent line of Eq. 3-129 (or 3-138) ends at the given x_sp, sorted.

    For r > 1, x_sp(x_cr) falls from +inf just past the peak to a minimum and rises again (about x_cr r/(r-1) for large x_cr), so a spalling or cracking
    strain gives no, one or two critical strains. L060 prints e_spall (Table 4-2) but no x_cr, so every root is returned and none is chosen
    (Concrete07-type inputs x_n, x_p). Bisection on each monotonic side. [REF L060 Eq. 3-129, 3-138, Table 4-2]
    [REF docs/source/components/sections/concrete_cyclic_rules_chang_mander_1994.py.md]"""
    if r <= 1.0:
        raise ValueError("r must exceed 1")
    g = lambda x: spalling_strain_ratio(x, n, r)
    lo, hi = 1.0 + 1e-9, max(10.0, 2.0 * x_sp)
    while g(hi) < x_sp:  # the right branch grows without bound
        hi *= 2.0
    a, b = lo, hi  # golden-section search for the minimum of the unimodal x_sp(x_cr)
    k = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(200):
        c, d = b - k * (b - a), a + k * (b - a)
        if g(c) < g(d):
            b = d
        else:
            a = c
    x_min = 0.5 * (a + b)
    if g(x_min) > x_sp:
        return []

    def bisect(u: float, v: float) -> float:
        fu = g(u) - x_sp
        for _ in range(200):
            m = 0.5 * (u + v)
            fm = g(m) - x_sp
            if fu * fm <= 0.0:
                v = m
            else:
                u, fu = m, fm
        return 0.5 * (u + v)

    return [bisect(lo, x_min), bisect(x_min, hi)]


def _envelope(x: float, ec: float, e_peak: float, f_peak: float, r: float, x_cr: float) -> tuple[float, float]:
    n = ec * e_peak / f_peak
    if x < x_cr:
        return f_peak * tsai_y(x, n, r), ec * tsai_z(x, n, r)
    if x <= spalling_strain_ratio(x_cr, n, r):
        z = tsai_z(x_cr, n, r)
        return f_peak * (tsai_y(x_cr, n, r) + n * z * (x - x_cr)), ec * z
    return 0.0, 0.0


def compression_envelope(eps: float, ec: float, e_cc: float, f_cc: float, r: float, x_cr: float) -> tuple[float, float]:
    """Rule 1: (stress, tangent) on the compression envelope for |eps|; Tsai curve, then the tangent line to x_sp, then zero (spalled, Rule 5). [REF L060 Eq. 3-127 to 3-135]"""
    return _envelope(abs(eps / e_cc), ec, abs(e_cc), abs(f_cc), r, x_cr)


def tension_envelope(eps: float, eps_o: float, ec: float, e_t: float, f_t: float, r: float, x_cr: float) -> tuple[float, float]:
    """Rule 2: (stress, tangent) on the tension envelope shifted to origin eps_o; zero once cracked (Rule 6). [REF L060 Eq. 3-136 to 3-144]"""
    return _envelope(abs((eps - eps_o) / e_t), ec, abs(e_t), abs(f_t), r, x_cr)


def tension_ductility(eps_un_tens: float, eps_o: float, e_t: float) -> float:
    """x+u = |(e+un - e_o)/e_t|. [REF L060 Eq. 3-171]"""
    return abs((eps_un_tens - eps_o) / e_t)


def tension_origin_shift(eps_pl_comp: float, e_sec_tens: float, e_pl_comp: float, f_un_tens: float, x_u_tens: float, e_t: float) -> tuple[float, float, float]:
    """Shifted tension origin after unloading from the compression envelope: de_o = 2 f+un/(E+sec + E-pl) (3-172), e_o = e-pl + de_o - x+u e_t (3-173),
    e+un = x+u e_t + e_o (3-174). Returns (e_o, e+un, de_o). The reset for x+u < x-u (e_o = 0, e+un = x-u e_t) is applied by the caller (3-171 step 3). [REF L060 Eq. 3-172 to 3-174]"""
    d = 2.0 * f_un_tens / (e_sec_tens + e_pl_comp)
    e_o = eps_pl_comp + d - x_u_tens * e_t
    return e_o, x_u_tens * e_t + e_o, d


# -- connecting-curve segments ----------------------------------------------------------------------------------
def rule_3(un: tuple, pl: tuple, ec: float) -> Segment:
    """Rule 3: unloading from the compression envelope; un = (e-un, f-un), pl = (e-pl, E-pl). [REF L060 Eq. 3-175]"""
    return Segment(un[0], un[1], ec, pl[0], 0.0, pl[1])


def rule_9(pl: tuple, new_tension: tuple) -> Segment:
    """Rule 9: from (e-pl, 0, E-pl) to (e+un, f+new, E+new). [REF L060 Eq. 3-176]"""
    return Segment(pl[0], 0.0, pl[1], new_tension[0], new_tension[1], new_tension[2])


def rule_8(new_tension: tuple, re_tension: tuple) -> Segment:
    """Rule 8: from (e+un, f+new, E+new) to (e+re, f+re, E+re). [REF L060 Eq. 3-177]"""
    return Segment(*new_tension, *re_tension)


def rule_4(un: tuple, pl: tuple, ec: float) -> Segment:
    """Rule 4: unloading from the tension envelope; un = (e+un, f+un), pl = (e+pl, E+pl). [REF L060 Eq. 3-178]"""
    return Segment(un[0], un[1], ec, pl[0], 0.0, pl[1])


def rule_10(pl: tuple, new_comp: tuple) -> Segment:
    """Rule 10: from (e+pl, 0, E+pl) to (e-un, f-new, E-new). [REF L060 Eq. 3-179]"""
    return Segment(pl[0], 0.0, pl[1], new_comp[0], new_comp[1], new_comp[2])


def rule_7(new_comp: tuple, re_comp: tuple) -> Segment:
    """Rule 7: from (e-un, f-new, E-new) to (e-re, f-re, E-re). [REF L060 Eq. 3-180]"""
    return Segment(*new_comp, *re_comp)


def rule_13(eps_r: float, new_comp: tuple) -> Segment:
    """Rule 13 (after cracking): from (e_r, 0, 0) to (e-un, f-new, E-new). [REF L060 Eq. 3-181]"""
    return Segment(eps_r, 0.0, 0.0, new_comp[0], new_comp[1], new_comp[2])


def modified_rule_new_point(e_un: float, f_un: float, df: float, e_ro: float, e_pl: float, d_eps: float, f_ro: float) -> dict:
    """Partial reversal on Rule 3 (or 4): f_new* = f_un - df (e_un - e_ro)/(e_un - e_pl), E_new* = (f_new* - f_ro)/(e_un - e_ro),
    e_re* = e_un + de (e_un - e_ro)/(e_un - e_pl). [REF L060 Eq. 3-182 to 3-184, 3-191 to 3-193]"""
    ratio = (e_un - e_ro) / (e_un - e_pl)
    f_new = f_un - df * ratio
    return {"f_new": f_new, "E_new": (f_new - f_ro) / (e_un - e_ro), "e_re": e_un + d_eps * ratio}


def rule_7_star(ro: tuple, new_star: tuple, re_star: tuple, ec: float) -> tuple[Segment, Segment]:
    """Modified Rule 7* (or 8*) after a partial reversal: ro = (e_ro, f_ro), new_star = (e_un, f_new*, E_new*), re_star = (e_re*, f_re*, E_re*).
    First piece (e_ro, f_ro, Ec) to the new point, valid for |e_ro| <= |e| <= |e_un|; second piece from the new point to the returning point. [REF L060 Eq. 3-187 to 3-190]"""
    return Segment(ro[0], ro[1], ec, *new_star), Segment(*new_star, *re_star)


def rule_11_target(e_a: float, e_pl_comp: float, e_un_tens: float, e_un_comp: float, e_pl_tens: float) -> float:
    """Point B of Rules 11 and 12 on Rule 10 for a point A on Rule 9: (e_a - e-pl)/(e+un - e-pl) = (e-un - e_b)/(e-un - e+pl). [REF L060 Eq. 3-196]"""
    t = (e_a - e_pl_comp) / (e_un_tens - e_pl_comp)
    return e_un_comp - t * (e_un_comp - e_pl_tens)


def rule_14_target(e_a: float, f_a: float, e_sec_comp: float) -> float:
    """Horizontal-axis strain targeted by a reversal from Rule 13: e_b = e_a - f_a/E-sec. [REF L060 Eq. 3-199]"""
    return e_a - f_a / e_sec_comp


def rule_14(eps_r: float, f_r: float, ec: float, e_b: float) -> Segment:
    """Rule 14: from the last reversal (e_r, f_r, Ec) to (e_b, 0, 0). [REF L060 Eq. 3-200]"""
    return Segment(eps_r, f_r, ec, e_b, 0.0, 0.0)


def rule_15(eps_r: float, f_r: float, ec: float, e_a: float, f_a: float, e_t_at_a: float) -> Segment:
    """Rule 15: from (e_r, f_r, Ec) to (e_a, f_a, Et(e_a)). [REF L060 Eq. 3-201]"""
    return Segment(eps_r, f_r, ec, e_a, f_a, e_t_at_a)
