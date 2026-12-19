"""Murugesan Reddiar (2009) power-curve + bilinear stress-strain model for unconfined/confined concrete and timber, with stress-block parameters.

[REF L099 Murugesan Reddiar, Texas A&M MSc thesis 2009 (supervisor J. B. Mander), Eqs. 87-99 (concrete), 132-135 (timber), Sec. 3.4 example inputs]
[REF components/sections/verified_source_values.py (register keys murugesan2009.*)]
[REF docs/source/components/sections/concrete_murugesan2009.py.md]

Comparison-only module (a literature stress-strain model; the building model keeps its own card). Strains positive, MPa.

Model (x = eps/eps_peak, x_u = eps_u/eps_peak, x_f = eps_f/eps_peak, f_p = peak stress, f_u = stress at eps_u):
  0 <= x < 1     f = f_p (1 - |1 - x|^n)                       (Eq. 87 / 132),  n = E eps_peak / f_p   (Eq. 93, 94, 135)
  1 <= x < x_u   f = f_p - (f_p - f_u)(x - 1)/(x_u - 1)         (Eq. 88 / 133)
  x_u <= x < x_f f = f_u (x - x_f)/(x_u - x_f)                  (Eq. 89 / 134)
Concrete: f_p = K f'c, eps_peak = eps_cc = eps_co (1 + 5 (K - 1)) (Eq. 90), eps_co = 0.0015 + f'c/70000 (Eq. 91), Ec = 5000 sqrt(f'c) (Eq. 92),
  f_u = f_cu = 12 + f'c (K - 1) (Eq. 96), x_u = 5 for confined (K > 1), eps_f = eps_sp = 0.012 - 0.0001 f'c for unconfined (Eq. 95).
  Unconfined (K = 1): eps_cc = eps_co, eps_cu = eps_c1 = 0.0036, f_cu = 12 MPa (text after Eq. 99).

Limitations:
- The confined failure strain eps_f = eps_cu + 0.004 is taken from the MATLAB listing in the thesis appendix only; the text does not print it.
- ``area_and_moment`` / ``stress_block`` use integrals derived again analytically (piecewise, exact; checked against numerical quadrature).
  The printed Sec. 2.3 closed forms (Eqs. 105-118) are coded separately in ``stress_block_closed_form`` and compared with these integrals
  (agreement to 1e-10 on every branch) and with Tables 4-8 (tests/test_task5_l099_l100_l045_full_read.py).
- Eq. 91/92 are fits for normal-strength concrete in MPa; the worked example in Sec. 3.4 deliberately uses eps_sp = 0.007 and Ec = 27000 MPa instead.
- ``stress_block`` normalises by ``fc_ref`` (default: unconfined f'c). Eq. 100 and 103 print f'c, but the closed forms Eqs. 105-118, Eq. 128 and
  Tables 3-8 normalise confined concrete by f'cc = K f'c; pass ``fc_ref = K f'c`` to compare with the printed confined values
  (register key murugesan2009.discrepancy.eq100_vs_eq105_reference_strength).
- ``stress_block_closed_form`` codes the printed closed forms (Eqs. 105-118; Eqs. 140-153 for timber have the same form) and is checked against
  the exact integrals and against Tables 4-8. The appendix stress-block listing omits K in the confined post-peak terms; the printed tables follow
  the printed equations, not the listing (register key murugesan2009.discrepancy.listing_confined_poststress_terms).
- ``section_2_4_hand_row`` reproduces the Sec. 2.4 hand computation (Tables 3-8, Eqs. 128-131) for given neutral-axis depth and cover strain.
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as vsv


def eps_co(fc_mpa: float) -> float:
    """Eq. 91: eps_co = 0.0015 + f'c/70000. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return vsv.value("murugesan2009.eps_co.base") + float(fc_mpa) / vsv.value("murugesan2009.eps_co.divisor")


def modulus(fc_mpa: float) -> float:
    """Eq. 92: Ec = 5000 sqrt(f'c) (MPa). [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return vsv.value("murugesan2009.Ec.coeff") * math.sqrt(float(fc_mpa))


def eps_sp(fc_mpa: float) -> float:
    """Eq. 95: eps_sp = 0.012 - 0.0001 f'c. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return vsv.value("murugesan2009.eps_sp.base") - vsv.value("murugesan2009.eps_sp.slope") * float(fc_mpa)


def fcu(fc_mpa: float, k: float) -> float:
    """Eq. 96: f_cu = 12 + f'c (K - 1) (MPa). [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return vsv.value("murugesan2009.fcu.intercept") + float(fc_mpa) * (float(k) - 1.0)


def eps_cc(fc_mpa: float, k: float) -> float:
    """Eq. 90: eps_cc = eps_co (1 + 5 (K - 1)). [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return eps_co(fc_mpa) * (1.0 + vsv.value("murugesan2009.eps_cc.slope") * (float(k) - 1.0))


def unconfined_params(fc_mpa: float) -> dict:
    """Parameter set of the model for unconfined concrete (K = 1): eps_cc = eps_co, eps_cu = eps_c1 = 0.0036, f_cu = 12 MPa, eps_f = eps_sp. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    fc = float(fc_mpa)
    e_co = eps_co(fc)
    E = modulus(fc)
    return dict(f_peak=fc, eps_peak=e_co, E=E, n=E * e_co / fc, f_u=fcu(fc, 1.0),
                eps_u=vsv.value("murugesan2009.eps_c1"), eps_f=eps_sp(fc), fc=fc, K=1.0)


def confined_params(fc_mpa: float, k: float) -> dict:
    """Parameter set for confined concrete: f_p = K f'c, eps_cc by Eq. 90, eps_cu = x_u eps_cc with x_u = 5, n by Eq. 94, eps_f = eps_cu + 0.004 (code listing). [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    fc, K = float(fc_mpa), float(k)
    if K <= 1.0:
        raise ValueError("confined model needs K > 1; use unconfined_params for K = 1")
    e_cc = eps_cc(fc, K)
    E = modulus(fc)
    f_p = K * fc
    e_cu = vsv.value("murugesan2009.xu_confined") * e_cc
    return dict(f_peak=f_p, eps_peak=e_cc, E=E, n=E * e_cc / f_p, f_u=fcu(fc, K), eps_u=e_cu,
                eps_f=e_cu + vsv.value("murugesan2009.ef_offset"), fc=fc, K=K)


def _timber(prefix: str, f_peak: str, e_peak: str, f1: str, e1: str, e_f: str, E: str) -> dict:
    p = "murugesan2009.example.timber."
    fp, ep = vsv.value(p + f_peak), vsv.value(p + e_peak)
    Em = vsv.value(p + E)
    return dict(f_peak=fp, eps_peak=ep, E=Em, n=Em * ep / fp, f_u=vsv.value(p + f1), eps_u=vsv.value(p + e1), eps_f=vsv.value(p + e_f))


def timber_compression_params() -> dict:
    """Eq. 132-135 parameter set with the compression values printed after Eq. 135 (Shama and Mander 2004 data): 50, 0.005, 30, 0.012, 0.15, 10700. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return _timber("c", "fcw", "ecow", "fc1w", "ec1w", "espcw", "Ecw")


def timber_tension_params() -> dict:
    """Same relations for tension (symbols replaced as stated after Eq. 135): 40, 0.005, 20, 0.0075, 0.01, 9000. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return _timber("t", "ftw", "etow", "ft1w", "et1w", "esptw", "Etw")


def stress(eps: float, p: dict) -> float:
    """Stress (MPa, positive) at strain ``eps`` (positive) for a parameter set from ``unconfined_params``/``confined_params``/timber. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    e = abs(float(eps))
    x = e / p["eps_peak"]
    xu = p["eps_u"] / p["eps_peak"]
    xf = p["eps_f"] / p["eps_peak"]
    if x < 1.0:
        return p["f_peak"] * (1.0 - abs(1.0 - x) ** p["n"])
    if x < xu:
        return p["f_peak"] - (p["f_peak"] - p["f_u"]) * (x - 1.0) / (xu - 1.0)
    if x < xf:
        return p["f_u"] * (x - xf) / (xu - xf)
    return 0.0


def strain_from_stress(f: float, p: dict, branch: int) -> float:
    """Closed-form inversion, Eq. 97 (branch 1, ascending), 98 (branch 2) and 99 (branch 3, descending to zero); returns strain (positive). [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    f = float(f)
    xu = p["eps_u"] / p["eps_peak"]
    xf = p["eps_f"] / p["eps_peak"]
    if branch == 1:
        if not 0.0 <= f <= p["f_peak"]:
            raise ValueError("branch 1 needs 0 <= f <= f_peak")
        x = 1.0 - (1.0 - f / p["f_peak"]) ** (1.0 / p["n"])
    elif branch == 2:
        x = 1.0 + (p["f_peak"] - f) / (p["f_peak"] - p["f_u"]) * (xu - 1.0)
    elif branch == 3:
        x = xf + f / p["f_u"] * (xu - xf)
    else:
        raise ValueError("branch must be 1, 2 or 3")
    return x * p["eps_peak"]


def _pieces(p: dict):
    """(x1, x2, a, b, kind): normalized pieces; kind 'pow' uses f_p(1-(1-x)^n), 'lin' uses f = a + b x."""
    xu = p["eps_u"] / p["eps_peak"]
    xf = p["eps_f"] / p["eps_peak"]
    fp, fu = p["f_peak"], p["f_u"]
    b2 = -(fp - fu) / (xu - 1.0)
    a2 = fp - b2
    b3 = fu / (xu - xf)
    a3 = -b3 * xf
    return [(0.0, 1.0, 0.0, 0.0, "pow"), (1.0, xu, a2, b2, "lin"), (xu, xf, a3, b3, "lin")]


def area_and_moment(eps_top: float, p: dict) -> tuple:
    """Exact normalized integrals A = int_0^xc f dx and M = int_0^xc x f dx (x = eps/eps_peak; f in MPa), xc = eps_top/eps_peak. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    xc = abs(float(eps_top)) / p["eps_peak"]
    n, fp = p["n"], p["f_peak"]
    A = M = 0.0
    for x1, x2, a, b, kind in _pieces(p):
        hi = min(xc, x2)
        if hi <= x1:
            continue
        if kind == "pow":
            # int_0^h fp (1-(1-t)^n) dt and int_0^h t fp (1-(1-t)^n) dt, exact.
            A += fp * (hi - (1.0 - (1.0 - hi) ** (n + 1.0)) / (n + 1.0))
            u0 = 1.0 - hi
            tail = (1.0 / (n + 1.0) - 1.0 / (n + 2.0)) - (u0 ** (n + 1.0) / (n + 1.0) - u0 ** (n + 2.0) / (n + 2.0))
            M += fp * (hi * hi / 2.0 - tail)
        else:
            A += a * (hi - x1) + b * (hi * hi - x1 * x1) / 2.0
            M += a * (hi * hi - x1 * x1) / 2.0 + b * (hi ** 3 - x1 ** 3) / 3.0
    return A, M


def stress_block(eps_top: float, p: dict, fc_ref: float | None = None) -> dict:
    """Equivalent rectangular stress block for a linear strain profile with extreme-fibre strain ``eps_top``.

    C = alpha_beta f_ref b c with alpha_beta = (1/(xc f_ref)) int_0^xc f dx; centroid at depth x_bar_ratio c from the top with
    beta = 2 (1 - x_bar/xc), x_bar = M/A, alpha = alpha_beta / beta. ``fc_ref`` defaults to the unconfined f'c of the parameter set.
     [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    xc = abs(float(eps_top)) / p["eps_peak"]
    ref = float(fc_ref) if fc_ref is not None else p.get("fc", p["f_peak"])
    A, M = area_and_moment(eps_top, p)
    if A <= 0.0 or xc <= 0.0:
        raise ValueError("no compression force at this strain")
    ab = A / (xc * ref)
    beta = 2.0 * (1.0 - (M / A) / xc)
    return {"alpha_beta": ab, "beta": beta, "alpha": ab / beta, "xc": xc}


def section_3_4_inputs() -> dict:
    """Inputs of the worked analytical study (Sec. 3.4): column, concrete, timber and steel, as printed (SI, mm and MPa). [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    g = lambda k: vsv.value("murugesan2009.example." + k)
    gm = lambda k: vsv.value("murugesan2009.example." + k, "mm")
    return {
        "section": {"b": gm("b"), "cover": gm("cover")},
        "concrete": {"fc": g("fc"), "eps_co": g("eps_co"), "eps_c1": g("eps_c1"), "fc1": g("fc1"), "eps_sp": g("eps_sp"), "Ec": g("Ec")},
        "steel": {"fy": g("steel.fy"), "Es": g("steel.Es"), "fu": g("steel.fu"), "eu": g("steel.eu"), "esh": g("steel.esh"),
                  "Esh": g("steel.Esh"), "db": gm("steel.db"), "fyh": g("steel.fyh"), "ds": gm("steel.ds"), "s": gm("steel.s")},
        "timber": {"compression": timber_compression_params(), "tension": timber_tension_params()},
    }


def timber_stress_block_nominal() -> tuple:
    """Suggested nominal-strength stress-block factors for timber (alpha = 0.80, beta = 0.67), Sec. 3.3 and conclusion vii. [REF L099 Murugesan Reddiar 2009 (Eqs. 87-99, 132-135); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    return vsv.value("murugesan2009.timber.alpha"), vsv.value("murugesan2009.timber.beta")


def stress_block_closed_form(eps_top: float, p: dict) -> dict:
    """Printed closed-form stress-block relations, Eqs. 105-118 (concrete) / 140-153 (timber, same form), normalised by f_peak (= K f'c).

    Coefficients as printed: A1 = n/(n+1) (Eq. 113), A2 = (12 + f'c(2K-1))/(2Kf'c) (Eq. 114) = (1 + f_u/f_peak)/2,
    B1 = n(n+3)/((n+1)(n+2)) (Eq. 115), B2 = x_u^2 - 1 (Eq. 116), B3 = (12 - f'c)/(3Kf'c) (2x_u^3 - 3x_u^2 + 1)/(x_u - 1) (Eq. 117)
    = (f_u - f_peak)/(3 f_peak) (...), B4 = f_cu/(3Kf'c) (3x_f x_u^2 - 2x_u^3 - x_f^3)/(x_u - x_f) (Eq. 118). The identities
    f_peak - f_u = f'c - 12 and f_peak + f_u = 12 + f'c(2K - 1) follow from Eq. 96. Returns alpha_beta, beta, alpha (alpha relative to f_peak).
     [REF L099 Murugesan Reddiar 2009 (Eqs. 105-118, 128-131, 140-153, Tables 3-8); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    x = abs(float(eps_top)) / p["eps_peak"]
    if x <= 0.0:
        raise ValueError("no compression force at this strain")
    n, fp, fu = p["n"], p["f_peak"], p["f_u"]
    xu = p["eps_u"] / p["eps_peak"]
    xf = p["eps_f"] / p["eps_peak"]
    A1 = n / (n + 1.0)
    A2 = (1.0 + fu / fp) / 2.0
    B1 = n * (n + 3.0) / ((n + 1.0) * (n + 2.0))
    B2 = xu * xu - 1.0
    c3 = (fu - fp) / (3.0 * fp)
    B3 = c3 * (2.0 * xu ** 3 - 3.0 * xu ** 2 + 1.0) / (xu - 1.0)
    B4 = fu / (3.0 * fp) * (3.0 * xf * xu ** 2 - 2.0 * xu ** 3 - xf ** 3) / (xu - xf)
    if x < 1.0:                                                               # Eqs. 105, 106
        ab = 1.0 + ((1.0 - x) ** (n + 1.0) - 1.0) / (x * (n + 1.0))
        beta = 2.0 - 2.0 / (x * x * ab) * (x * x / 2.0 + x * (1.0 - x) ** (n + 1.0) / (n + 1.0)
                                           + ((1.0 - x) ** (n + 2.0) - 1.0) / ((n + 1.0) * (n + 2.0)))
    elif x < xu:                                                              # Eqs. 107, 108
        ab = A1 / x - (x - 1.0) / (x * (xu - 1.0)) * (A2 - xu + x * (fp - fu) / (2.0 * fp))
        beta = 2.0 - 1.0 / (x * x * ab) * (B1 + (x * x - 1.0) + c3 * (2.0 * x ** 3 - 3.0 * x ** 2 + 1.0) / (xu - 1.0))
    elif x < xf:                                                              # Eqs. 109, 110
        ab = A1 / x + A2 * (xu - 1.0) / x + fu / (2.0 * fp) * (x - xu) * (x + xu - 2.0 * xf) / (x * (xu - xf))
        beta = 2.0 - 1.0 / (x * x * ab) * (B1 + B2 + B3 + fu / (3.0 * fp) * (3.0 * xf * xu ** 2 - 2.0 * xu ** 3 + x * x * (2.0 * x - 3.0 * xf)) / (xu - xf))
    else:                                                                     # Eqs. 111, 112
        ab = A1 / x + A2 * (xu - 1.0) / x + fu / (2.0 * fp) * (xf - xu) / x
        beta = 2.0 - (B1 + B2 + B3 + B4) / (x * x * ab)
    return {"alpha_beta": ab, "beta": beta, "alpha": ab / beta, "xc": x}


def steel_stress_eq130(eps: float, fy: float, Es: float, fsu: float, esu: float, esh: float, Esh: float) -> float:
    """Eq. 130 single-equation steel model with P from Eq. 131 (MPa, sign of ``eps``); exponents 20 and 0.05 as printed.  [REF L099 Murugesan Reddiar 2009 (Eqs. 105-118, 128-131, 140-153, Tables 3-8); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    r = vsv.value("murugesan2009.steel.eq130.r")
    q = vsv.value("murugesan2009.steel.eq130.q")
    a = abs(float(eps))
    P = Esh * (esu - esh) / (fsu - fy)
    f = Es * a / (1.0 + abs(Es * a / fy) ** r) ** q + (fsu - fy) * (
        1.0 - abs(esu - a) ** P / (abs(esu - esh) ** (r * P) + abs(esu - a) ** (r * P)) ** q)
    return math.copysign(f, eps) if a > 0.0 else 0.0


def section_2_4_inputs() -> dict:
    """Inputs of the Sec. 2.4 numerical example (600 x 600 mm column, P = 2000 kN, f'c 30, f'cc 45 MPa), as printed.  [REF L099 Murugesan Reddiar 2009 (Eqs. 105-118, 128-131, 140-153, Tables 3-8); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    g = lambda k, u="1": vsv.value("murugesan2009.example24." + k, u)
    return {"b": g("b", "mm"), "h": g("h", "mm"), "cover": g("cover", "mm"), "length": g("length", "mm"), "P": g("P", "kN"),
            "fc": g("fc", "MPa"), "fcc": g("fcc", "MPa"), "eps_co": g("eps_co"), "eps_sp": g("eps_sp"), "eps_cc": g("eps_cc"),
            "Ec": g("Ec", "MPa"), "fy": g("steel.fy", "MPa"), "Es": g("steel.Es", "MPa"), "fu": g("steel.fu", "MPa"),
            "eu": g("steel.eu"), "esh": g("steel.esh"), "Esh": g("steel.Esh", "MPa"), "fyh": g("steel.fyh", "MPa"),
            "db": g("steel.db", "mm"), "ds": g("steel.ds", "mm"), "s": g("steel.s", "mm")}


def section_2_4_hand_row(c_mm: float, eps_top: float) -> dict:
    """One row of the Sec. 2.4 hand computation (Tables 3-8): neutral-axis depth ``c_mm`` from the extreme cover fibre and compressive strain
    ``eps_top`` there. Concrete parameters from Eqs. 90-96 at f'c and K = f'cc/f'c; four steel layers (4, 2, 2, 4 bars) at cover + ds + db/2 and
    equal spacing; Eq. 130 steel; cover block over b x c minus the core block over (b - 2a) x (c - a) with a = cover + ds/2, plus the confined core
    block (Eqs. 128-129). Compression negative; returns steel stresses (MPa), forces (kN), P (kN) and M (kN m, positive as printed).  [REF L099 Murugesan Reddiar 2009 (Eqs. 105-118, 128-131, 140-153, Tables 3-8); docs/source/components/sections/concrete_murugesan2009.py.md]"""
    d = section_2_4_inputs()
    fc, K = d["fc"], d["fcc"] / d["fc"]
    u, cp = unconfined_params(fc), confined_params(fc, K)
    b, h, c = d["b"], d["h"], float(c_mm)
    a = d["cover"] + d["ds"] / 2.0
    d1 = d["cover"] + d["ds"] + d["db"] / 2.0
    depths = [d1 + i * (h - 2.0 * d1) / 3.0 for i in range(4)]
    area1 = math.pi * d["db"] ** 2 / 4.0
    areas = [4 * area1, 2 * area1, 2 * area1, 4 * area1]
    phi = float(eps_top) / c
    strains = [phi * (y - c) for y in depths]                                # tension positive
    fs = [steel_stress_eq130(e, d["fy"], d["Es"], d["fu"], d["eu"], d["esh"], d["Esh"]) for e in strains]
    Fs = [f * A / 1000.0 for f, A in zip(fs, areas)]
    e_core = phi * (c - a)
    cov = stress_block_closed_form(eps_top, u)
    core = stress_block_closed_form(e_core, u)
    conf = stress_block_closed_form(e_core, cp)
    F_cov = -cov["alpha_beta"] * fc * b * c / 1000.0
    F_core = core["alpha_beta"] * fc * (b - 2 * a) * (c - a) / 1000.0
    F_conf = -conf["alpha_beta"] * d["fcc"] * (b - 2 * a) * (c - a) / 1000.0
    M = sum(F * (y - h / 2.0) for F, y in zip(Fs, depths)) / 1000.0
    M += (F_cov * (cov["beta"] * c / 2.0 - h / 2.0) + F_core * (a + core["beta"] * (c - a) / 2.0 - h / 2.0)
          + F_conf * (a + conf["beta"] * (c - a) / 2.0 - h / 2.0)) / 1000.0
    return {"phi": phi, "steel_strain": strains, "steel_stress": fs, "steel_force": Fs, "cover": cov, "core": core, "confined": conf,
            "F_cover": F_cov, "F_core": F_core, "F_confined": F_conf, "P": sum(Fs) + F_cov + F_core + F_conf, "M": M}
