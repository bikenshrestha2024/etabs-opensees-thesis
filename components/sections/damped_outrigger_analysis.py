"""Solvers from the damped-outrigger papers: Chen exact and Taylor first-mode damping, Lin uniform-mass modal model and spectral analysis, Smith damper laws.

[REF L033 Chen et al. 2010 doi:10.1061/(ASCE)ST.1943-541X.0000247 Eqs. 18-19, 43-51]
[REF L056 Lin, Takeuchi and Matsui 2018 doi:10.1002/eqe.3072 Eqs. 4-13 (UM model), 16-21 (spectral analysis), Tables 4 and 6]
[REF L001 Smith and Willford 2007 doi:10.1002/tal.413 Section 4.3 (SRSS of dynamic and gust), Section 6 two-regime damper]
[REF docs/source/components/sections/damped_outrigger_analysis.py.md]

numpy only. Every constant comes from verified_source_values through damped_outrigger_literature. Nothing here edits a building model.
"""
from __future__ import annotations

import cmath
import math
from typing import Callable, Sequence

import numpy as np

from . import damped_outrigger_literature as lit
from . import verified_source_values as _v

value = _v.value


# ------------------------------------------------------------------ L033 Chen: exact characteristic equation (Eq. 18)
def chen2010_f(lam: complex, alpha: float, c: float) -> complex:
    """Left side of Eq. 18 for a cantilever with a damper of non-dimensional coefficient c at position alpha. Series about lambda = 0 reproduces Eq. 43
    (-8 - 16 i c alpha l^2 + 2/3 l^4 + 4/15 i a1 alpha c l^6) and c = 0 gives cosh(l) cos(l) + 1 = 0 (Table 1, c-f: 1.875, 4.694, 7.855, ...). [REF L033 Eq. 18]"""
    l, a = complex(lam), float(alpha)
    s, co, sh, ch = cmath.sin, cmath.cos, cmath.sinh, cmath.cosh
    br = (s(l) * ch(2 * l * a - l) + ch(l) * s(l) + 2 * co(l * a) * sh(l * a) + 2 * s(l * a) * ch(l * a) + co(l) * sh(l)
          + 2 * ch(-l + l * a) * s(-l + l * a) + 2 * sh(-l + l * a) * co(-l + l * a) + sh(l) * co(2 * l * a - l))
    return -2j * c * l * br - 4.0 * (ch(l) * co(l) + 1.0)


def _cantilever_roots(n: int) -> list:
    """First n roots of cosh(x) cos(x) + 1 = 0 by bisection."""
    g = lambda x: math.cosh(x) * math.cos(x) + 1.0
    out, x, dx = [], 0.5, 0.01
    while len(out) < n:
        if g(x) * g(x + dx) < 0.0:
            lo, hi = x, x + dx
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if g(lo) * g(mid) > 0.0 else (lo, mid)
            out.append(0.5 * (lo + hi))
        x += dx
    return out


def chen2010_mode(alpha: float, c: float, mode: int = 1, steps: int = 200) -> dict:
    """Complex wave number of one mode by Newton continuation in c from the clamped-free root, then Eq. 19:
    omega_bar/Omega = |lambda|^2 (pseudo-undamped frequency ratio) and xi = Im(lambda^2)/|lambda|^2. Returns lam, w_ratio, xi.
    Continuation can jump branches at large c for higher modes: check against the c-sweep before trusting a value. [REF L033 Eqs. 18-19]"""
    lam = complex(_cantilever_roots(int(mode))[-1])
    if c <= 0.0:
        return {"lam": lam, "w_ratio": abs(lam) ** 2, "xi": 0.0}
    for cc in np.linspace(0.0, float(c), int(steps) + 1)[1:]:
        for _ in range(40):
            h = 1e-6
            d = (chen2010_f(lam + h, alpha, cc) - chen2010_f(lam - h, alpha, cc)) / (2 * h)
            step = chen2010_f(lam, alpha, cc) / d
            lam -= step
            if abs(step) < 1e-13:
                break
    x = lam * lam
    return {"lam": lam, "w_ratio": abs(x), "xi": x.imag / abs(x)}


def chen2010_optimum_exact(alpha: float, mode: int = 1, c_max: float = 3.0, n_grid: int = 60) -> dict:
    """xi_max(alpha) and c_opt(alpha) from the exact Eq. 18 by sweeping c with continuation, then golden-section refinement. Compare with the fits Eqs. 50-51
    (chen2010_xi_max, chen2010_c_opt); the paper reports the fitted curves nearly coincide with the numerical ones (Figs. 11-12). [REF L033 Eqs. 18, 50, 51]"""
    cs = np.linspace(c_max / n_grid, c_max, n_grid)
    xs = [chen2010_mode(alpha, float(c), mode, steps=max(20, int(60 * c / c_max) + 20))["xi"] for c in cs]
    i = int(np.argmax(xs))
    lo, hi = float(cs[max(i - 1, 0)]), float(cs[min(i + 1, n_grid - 1)])
    g = (math.sqrt(5.0) - 1.0) / 2.0
    xi = lambda cc: chen2010_mode(alpha, cc, mode, steps=120)["xi"]
    a, b = lo, hi
    c1, c2 = b - g * (b - a), a + g * (b - a)
    f1, f2 = xi(c1), xi(c2)
    for _ in range(40):
        if f1 > f2:
            b, c2, f2 = c2, c1, f1
            c1 = b - g * (b - a)
            f1 = xi(c1)
        else:
            a, c1, f1 = c1, c2, f2
            c2 = a + g * (b - a)
            f2 = xi(c2)
    c_opt = 0.5 * (a + b)
    return {"c_opt": c_opt, "xi_max": xi(c_opt)}


def _chen_a(alpha: float) -> tuple:
    a = float(alpha)
    a1 = 5 - 20 * a + 30 * a ** 2 - 15 * a ** 3 + 2 * a ** 4                      # Eq. 47
    a2 = 30 - 180 * a + 270 * a ** 2 - 135 * a ** 3 + 18 * a ** 4                 # Eq. 48
    a3 = (200 - 3600 * a + 16200 * a ** 2 - 35100 * a ** 3 + 40860 * a ** 4
          - 26460 * a ** 5 + 9315 * a ** 6 - 1620 * a ** 7 + 108 * a ** 8)         # Eq. 49
    return a1, a2, a3


def chen2010_taylor_first_mode(alpha: float, c: float) -> dict:
    """Closed-form first-mode approximation, Eqs. 44-49: pseudo-undamped frequency ratio and damping ratio from the truncated series Eq. 43.
    Checked: equals the root of the truncated cubic and lies within a few percent of the exact Eq. 18 root. The paper warns it is not accurate at high damping (Fig. 10). [REF L033 Eqs. 43-49]"""
    a1, a2, a3 = _chen_a(alpha)
    a, c = float(alpha), float(c)
    a0 = 50 * c * a * (a2 + 160 * c * c * a * a) + 25 * math.sqrt(25 + 11520 * a1 * c ** 4 * a ** 4 + 12 * a3 * c * c * a * a)
    cb = a0 ** (1.0 / 3.0)
    S = cb + 25 * (16 * c * c * a * a - 1) / cb + 20 * c * a
    w = math.sqrt(S / (c * a1 * a))
    xi = 1.25 / math.sqrt(c * a1 * a) * (S - 12 * a1 * c * a) / S ** 1.5
    return {"w_ratio": w, "xi": xi}


# ------------------------------------------------------------------ L056 Lin: uniform-mass (UM) model, Eqs. 4-13
def _basis(l: float, s: float) -> np.ndarray:
    ch, sh, co, si = math.cosh(l * s), math.sinh(l * s), math.cos(l * s), math.sin(l * s)
    return np.array([[ch, sh, co, si],
                     [l * sh, l * ch, -l * si, l * co],
                     [l * l * ch, l * l * sh, -l * l * co, -l * l * si],
                     [l ** 3 * sh, l ** 3 * ch, l ** 3 * si, -l ** 3 * co]])


def _system(l: float, alpha: float, kgh: float) -> np.ndarray:
    """8x8 matrix of the two beam segments (Eq. 6 in s = x/h) with clamped base, continuity of y, y', y''' at alpha, moment jump [y''] = (kg h/EI) y'
    from the rotational spring kg at the outrigger (sign fixed so the spring only stiffens: monotone frequencies, c-s limit as kg grows), free top."""
    M = np.zeros((8, 8))
    b0, b1, be = _basis(l, 0.0), _basis(l, alpha), _basis(l, 1.0)
    M[0, :4], M[1, :4] = b0[0], b0[1]
    M[2, :4], M[2, 4:] = b1[0], -b1[0]
    M[3, :4], M[3, 4:] = b1[1], -b1[1]
    M[4, :4], M[4, 4:] = b1[3], -b1[3]
    M[5, :4], M[5, 4:] = -b1[2] - kgh * b1[1], b1[2]
    M[6, 4:], M[7, 4:] = be[2], be[3]
    return M


def lin2018_um_modes(EI: float, h: float, m: float, alpha: float, kg: float, n_modes: int = 4) -> dict:
    """Modes of the UM model: cantilever core of uniform EI and mass m per height, rotational spring kg at alpha h (Eq. 3 gives kg). Roots of det B = 0
    (here det of the equivalent 8x8 system), periods T = 2 pi / (lambda^2 sqrt(EI/(m h^4))) (Eq. 6), mode shapes normalised to unit roof displacement.
    Returns per mode: T, lam, effective_mass_ratio (of the total mass), theta_o (core rotation at the outrigger per unit roof displacement, 1/m), Gamma
    (participation factor), shape (callable of x/h), Mn (Eq. 13). Units: kN, m, t/m. [REF L056 Eqs. 4-13]"""
    kgh = float(kg) * float(h) / float(EI)
    W = math.sqrt(float(EI) / (float(m) * float(h) ** 4))
    det = lambda l: np.linalg.det(_system(l, alpha, kgh))
    grid = np.linspace(0.3, 12.0 + 3.2 * n_modes, 400 * (n_modes + 4))
    vals = [det(x) for x in grid]
    roots = []
    for i in range(len(grid) - 1):
        if vals[i] * vals[i + 1] < 0.0:
            lo, hi = float(grid[i]), float(grid[i + 1])
            flo = vals[i]
            for _ in range(70):
                mid = 0.5 * (lo + hi)
                fm = det(mid)
                if flo * fm > 0.0:
                    lo, flo = mid, fm
                else:
                    hi = mid
            roots.append(0.5 * (lo + hi))
            if len(roots) == n_modes:
                break
    if len(roots) < n_modes:
        raise RuntimeError("fewer modes found than requested")
    xs1 = np.linspace(0.0, alpha, 2001)
    xs2 = np.linspace(alpha, 1.0, 2001)
    modes, M_tot = [], float(m) * float(h)
    for l in roots:
        _, _, vt = np.linalg.svd(_system(l, alpha, kgh))
        v = vt[-1]
        A, B = v[:4], v[4:]
        top = _basis(l, 1.0)[0] @ B
        A, B = A / top, B / top
        shape = lambda s, A=A, B=B, l=l: float(_basis(l, s)[0] @ (A if s <= alpha else B))
        y1 = np.array([_basis(l, s)[0] @ A for s in xs1])
        y2 = np.array([_basis(l, s)[0] @ B for s in xs2])
        trapz = getattr(np, "trapezoid", None) or np.trapz
        Mn = float(m) * float(h) * (trapz(y1 * y1, xs1) + trapz(y2 * y2, xs2))
        I1 = float(m) * float(h) * (trapz(y1, xs1) + trapz(y2, xs2))
        theta_o = float(_basis(l, alpha)[1] @ A) / float(h)
        modes.append({"T": 2.0 * math.pi / (l * l * W), "lam": l, "effective_mass_ratio": I1 * I1 / (Mn * M_tot),
                      "Gamma": I1 / Mn, "Mn": Mn, "theta_o": theta_o, "shape": shape, "omega": l * l * W})
    return {"modes": modes, "kgh": kgh, "W": W}


def lin2018_yield_roof_displacements(modes: Sequence[dict], theta_r: float, h: float) -> list:
    """Yield roof displacement of every mode: the first mode reaches roof drift ratio theta_r -> core rotation theta_y = theta_o1 theta_r h (Section 3.2);
    mode n yields at ytop,n = theta_y / theta_o,n. Returns absolute values in m. [REF L056 Section 3.2, Table 6]"""
    thy = abs(modes[0]["theta_o"]) * float(theta_r) * float(h)
    return [thy / max(abs(md["theta_o"]), 1e-12) for md in modes]


def lin2018_spectral_analysis(modes: Sequence[dict], post_yield_T: Sequence[float], ytop: Sequence[float], h: float, Spv: Callable[[float, float], float],
                              p_post: float | None = None, h0: float | None = None, tol: float = 1e-6, max_iter: int = 200) -> dict:
    """Spectral analysis of Section 3.2. For each mode: start from Sd(Tn,h0) = Tn/(2 pi) Spv(Tn,h0) (times the participation factor, roof-normalised shape: this is the
    repo's reading of 'maximum roof displacement'), mu = ymax/ytop, heq from Eq. 18, then iterate Eq. 20 with Teq and Dh (Eq. 19) until the displacement converges;
    modes that stay elastic (mu <= 1) keep h0. Responses are combined by SRSS. pn = (Tn/T'n)^2 from post_yield_T (periods with kd replaced by p kd).
    Spv(T, h) is the pseudo-velocity spectrum callable, m/s. Returns per-mode dict list and theta_max (roof drift ratio). [REF L056 Eqs. 17-20, Section 3.2]"""
    h0 = value("lin2018.h0") if h0 is None else float(h0)
    out = []
    for md, Tp, yt in zip(modes, post_yield_T, ytop):
        Tn, G = md["T"], md["Gamma"]
        pn = (Tn / float(Tp)) ** 2
        y = G * Tn / (2.0 * math.pi) * Spv(Tn, h0)
        mu = max(y / yt, 0.0)
        heq, Teq = h0, Tn
        for _ in range(max_iter):
            if mu <= 1.0:
                heq, Teq = h0, Tn
                y_new = G * Tn / (2.0 * math.pi) * Spv(Tn, h0)
            else:
                eq = lit.lin2018_equivalent(1.0, pn, mu, Tn, h0)
                heq, Teq = eq["heq"], eq["Teq"]
                y_new = G * Teq / (2.0 * math.pi) * lit.lin2018_Dh(heq, h0) * Spv(Teq, h0)
            mu_new = max(y_new / yt, 0.0)
            done = abs(y_new - y) <= tol * max(abs(y), 1e-12)
            y, mu = y_new, mu_new
            if done:
                break
        out.append({"y_max": y, "mu": mu, "heq": heq, "Teq": Teq, "pn": pn, "drift": y / float(h)})
    theta = math.sqrt(sum(o["drift"] ** 2 for o in out))
    return {"modes": out, "theta_max": theta}


def lin2018_post_yield_periods(EI: float, h: float, m: float, alpha: float, kt: float, kc: float, kd: float, lt: float, p_post: float | None = None, n_modes: int = 4) -> list:
    """Periods after the BRB yields: kd replaced by p kd in Eq. 3 (p = 0.01 of Table 3 unless given). [REF L056 Eq. 17]"""
    p = value("lin2018.brb_post_yield_ratio") if p_post is None else float(p_post)
    kg = lit.lin2018_kg(alpha, kt, kc, p * kd, lt)
    return [md["T"] for md in lin2018_um_modes(EI, h, m, alpha, kg, n_modes)["modes"]]


def lin2018_reduction_factors(T1_eq: float, T0: float, heq: float, Spv: Callable[[float, float], float], h0: float | None = None) -> dict:
    """Rd = (Teq1/T0) Dh,1 Spv(Teq1,h0)/Spv(T0,h0) and Rpa = (T0/Teq1) Dh,1 Spv(Teq1,h0)/Spv(T0,h0) (Eq. 21, first mode only; T0 = core-only period). [REF L056 Eq. 21]"""
    h0 = value("lin2018.h0") if h0 is None else float(h0)
    r = lit.lin2018_Dh(heq, h0) * Spv(T1_eq, h0) / Spv(T0, h0)
    return {"Rd": T1_eq / T0 * r, "Rpa": T0 / T1_eq * r}


# ------------------------------------------------------------------ L001 Smith and Willford
def smith2007_two_regime_force(v: float, C1: float, F1: float, C2: float, v_threshold: float) -> float:
    """Damper with a pressure-release valve (Section 6): F = C1 v^2 below the threshold velocity, F = F1 + C2 v^0.1 above (exponents 2 and 0.1 as printed).
    The paper prints no C1, C2 or threshold velocity; continuity at the threshold is NOT stated either: use smith2007_continuity_C2 if you want it. Odd in v. [REF L001 Section 6]"""
    s, a = math.copysign(1.0, v), abs(float(v))
    lo, hi = value("smith2007.two_regime.exp_low"), value("smith2007.two_regime.exp_high")
    return s * (C1 * a ** lo if a <= v_threshold else F1 + C2 * a ** hi)


def smith2007_continuity_C2(C1: float, F1: float, v_threshold: float) -> float:
    """C2 that makes the two regimes meet at the threshold velocity (a modelling choice of this repo, not printed): C1 vt^2 = F1 + C2 vt^0.1. [REF L001 Section 6]"""
    return (C1 * v_threshold ** value("smith2007.two_regime.exp_low") - F1) / v_threshold ** value("smith2007.two_regime.exp_high")


def smith2007_total_response(mean: float, gust: float, dynamic: float) -> tuple:
    """Total response = mean +/- sqrt(gust^2 + dynamic^2) because the damper's resonant force is 90 degrees out of phase with elastic forces;
    quasi-static = mean +/- gust (Section 4.3). Returns (upper, lower) for the total response. [REF L001 Section 4.3]"""
    r = math.sqrt(gust * gust + dynamic * dynamic)
    return mean + r, mean - r


# ------------------------------------------------------------------ L116 Tan et al. 2014: damper in series with perimeter columns
def tan2014_f(lam: complex, c: float, p: float, alpha_pos: float) -> complex:
    """Left side of Eq. 29: cantilever core with a damper in series with the perimeter columns at height ratio alpha_pos.
    c = Cd r^2/(L sqrt(m EI)), p = EI/(2 Ec Ac r^2). c = 0 gives cosh(l) cos(l) + 1 = 0. [REF L116 Eq. 29, Eqs. 11-12]"""
    l, a = complex(lam), float(alpha_pos)
    b = l - a * l
    s, co, sh, ch = cmath.sin, cmath.cos, cmath.sinh, cmath.cosh
    g = co(l) * ch(l) + 1
    t1 = (co(a * l) * sh(a * l) + s(a * l) * ch(a * l)) * (1 + co(b) * ch(b))
    t2 = (co(b) * sh(b) + s(b) * ch(b)) * (1 - co(a * l) * ch(a * l))
    return 1j * c * l * (t1 - t2 + 2 * p * a * l * g) + g


def _newton(f, z: complex, iters: int = 80) -> complex:
    for _ in range(iters):
        h = 1e-7 * (1 + abs(z))
        dz = f(z) / ((f(z + h) - f(z - h)) / (2 * h))
        z -= dz
        if abs(dz) < 1e-13:
            return z
    raise RuntimeError("Eq. 29 root did not converge")


def tan2014_mode(c: float, p: float, alpha_pos: float, mode: int = 1, guess: complex | None = None) -> dict:
    """Complex frequency of one mode: lam (root of Eq. 29), zeta = -Re(i w)/|i w| (Eqs. 32-34) with w = lam^2. [REF L116 Eqs. 32-34]"""
    if not 0.0 < alpha_pos < 1.0:
        raise ValueError("alpha_pos must lie between 0 and 1")
    z0 = guess if guess is not None else complex((1.8751, 4.6941, 7.8548)[mode - 1], 0.0)
    lam = _newton(lambda z: tan2014_f(z, c, p, alpha_pos), z0)
    iw = 1j * lam ** 2
    return {"lam": lam, "zeta": -iw.real / abs(iw), "omega_n_scaled": abs(iw)}


def tan2014_optimum(p: float, alpha_pos: float, mode: int = 1, c_max: float = 1.0, step: float = 0.01) -> dict:
    """Damping coefficient c that maximises the modal damping ratio: grid scan with continuation, then golden-section refinement.
    Reproduces the printed first-mode optima of Table 2 (position 0.51). [REF L116 Sect. 5.3, Table 2]"""
    if not 0.0 < alpha_pos < 1.0:
        raise ValueError("alpha_pos must lie between 0 and 1")
    z, rows = None, []
    for k in range(1, int(round(c_max / step)) + 1):
        c = k * step
        try:
            r = tan2014_mode(c, p, alpha_pos, mode, z)
        except RuntimeError:
            continue
        z = r["lam"]
        rows.append((c, r["zeta"], r["lam"]))
    if not rows:
        raise RuntimeError("no converged damping values")
    i = max(range(len(rows)), key=lambda j: rows[j][1])
    lo, hi = rows[max(i - 1, 0)][0], rows[min(i + 1, len(rows) - 1)][0]
    guess = rows[i][2]  # continuation: refine on the same root branch
    f = lambda c: tan2014_mode(c, p, alpha_pos, mode, guess)["zeta"]
    g = (math.sqrt(5) - 1) / 2
    a, b = lo, hi
    for _ in range(60):
        x1, x2 = b - g * (b - a), a + g * (b - a)
        if f(x1) > f(x2):
            b = x2
        else:
            a = x1
    c_opt = 0.5 * (a + b)
    return {"c_opt": c_opt, "zeta_max": f(c_opt), "mode": mode, "p": p, "alpha_pos": alpha_pos}


def tan2014_p(EI: float, Ec: float, Ac: float, r: float) -> float:
    """Core-to-column stiffness ratio p = EI/(2 Ec Ac r^2). [REF L116 Eq. 12]"""
    return EI / (2.0 * Ec * Ac * r ** 2)


def tan2014_cd_from_c(c: float, L: float, m: float, EI: float, r: float) -> float:
    """Physical damper coefficient from the non-dimensional one: Cd = c L sqrt(m EI)/r^2 (consistent units; m per unit height). [REF L116 Eq. 11]"""
    return c * L * math.sqrt(m * EI) / r ** 2


def tan2014_c_from_cd(Cd: float, L: float, m: float, EI: float, r: float) -> float:
    """Inverse of tan2014_cd_from_c. [REF L116 Eq. 11]"""
    return Cd * r ** 2 / (L * math.sqrt(m * EI))


def tan2014_tune_cd(*, L: float, m: float, EI: float, Ec: float, Ac: float, r: float, alpha_pos: float, mode: int = 1, c_max: float = 1.0) -> dict:
    """Linear-damper Cd that maximises first-mode damping for the given core, columns and outrigger position (Tan et al. 2014).
    Inputs must come from the exported model (core EI, mass per height, column EA, outrigger arm). c_max bounds the search; a result equal to c_max means the optimum lies beyond it. [REF L116 Eqs. 11-12, 29]"""
    for name, val in (("L", L), ("m", m), ("EI", EI), ("Ec", Ec), ("Ac", Ac), ("r", r)):
        if not (math.isfinite(val) and val > 0):
            raise ValueError(f"{name} must be a positive finite number")
    p = tan2014_p(EI, Ec, Ac, r)
    opt = tan2014_optimum(p, alpha_pos, mode, c_max=c_max)
    return {"p": p, "c_opt": opt["c_opt"], "zeta_max": opt["zeta_max"], "Cd_opt": tan2014_cd_from_c(opt["c_opt"], L, m, EI, r), "mode": mode, "alpha_pos": alpha_pos}


def equivalent_linear_cd(Cd: float, alpha: float, omega: float, u0: float) -> float:
    """Energy-equivalent linear coefficient of F = Cd |v|^alpha sgn(v) under harmonic motion of amplitude u0 at omega:
    Ceq = 2^(2+alpha) Gamma(1+alpha/2)^2 / (pi Gamma(2+alpha)) * Cd (omega u0)^(alpha-1). Mathematical identity, equals Cd for alpha = 1. [REF derivation: harmonic cycle energy, no source value; docs/source/components/sections/damped_outrigger_analysis.py.md]"""
    if not 0 < alpha <= 1 or omega <= 0 or u0 <= 0:
        raise ValueError("need 0 < alpha <= 1, omega > 0, u0 > 0")
    lam = 2.0 ** (2 + alpha) * math.gamma(1 + alpha / 2) ** 2 / math.gamma(2 + alpha)
    return lam / math.pi * Cd * (omega * u0) ** (alpha - 1)


def fvd_setup_from_literature(*, alpha: float, L: float, m: float, EI: float, Ec: float, Ac: float, r: float,
                              alpha_pos: float, omega: float, device_amplitude: float, brace_stiffness: float,
                              mode: int = 1) -> dict:
    """Assemble the FVD parameters of a damped outrigger from published procedures, in consistent kN, m, s units.

    Chain (no new source values; every input comes from the exported or native model):
      1. exponent alpha must lie in the thesis bracket 0.3 to 1.0 [REF L115];
      2. linear Cd that maximises first-mode damping for the core, columns and outrigger position [REF L116 Tan et al. 2014, Eq. 11, 12, 29];
      3. nonlinear Cd of exponent alpha that dissipates the same energy per harmonic cycle at device amplitude u0 and frequency omega
         (equivalent_linear_cd, a mathematical identity);
      4. ViscousDamper K = rho * Cd, with rho from the series damper-brace rule of [REF L158 Eq. 12-15] and the brace axial stiffness kb = Es Ab / Lb.
    L158 sets the total elongation u_tot of Eq. 15 from an assumption of Pollini et al. that is not reproduced here; this function takes
    u_tot equal to the damper-brace amplitude u0 (ruling: keq = force / total deformation at the design amplitude).
    Returns the ``material_kwargs`` for devices.define_fvd_material, the peak force and stroke implied by the harmonic amplitude, and a
    comparison with the Yang et al. 2021 limit (alpha 0.3 only). Status stays a procedure result: the amplitude, frequency and brace
    stiffness must come from the native modal and nonlinear runs, and capacity, stroke and temperature limits are not checked here.
    """
    from components.sections import devices as _dev
    from components.sections import modelling_validation_literature as _ml
    if not _ml.alpha_in_fvd_bracket(alpha):
        raise ValueError("alpha must lie in the thesis FVD bracket 0.3 to 1.0")
    for name, val in (("omega", omega), ("device_amplitude", device_amplitude), ("brace_stiffness", brace_stiffness)):
        if not (isinstance(val, (int, float)) and math.isfinite(val) and val > 0):
            raise ValueError(f"{name} must be a positive finite number")
    tan = tan2014_tune_cd(L=L, m=m, EI=EI, Ec=Ec, Ac=Ac, r=r, alpha_pos=alpha_pos, mode=mode)
    cd_lin = tan["Cd_opt"]
    cd = cd_lin / equivalent_linear_cd(1.0, alpha, omega, device_amplitude)
    rho = _ml.l158_rho(cd=cd, alpha=alpha, kb=brace_stiffness, omega=omega, delta_d0=device_amplitude, u_tot=device_amplitude)
    k = rho * cd
    v_peak = omega * device_amplitude
    return {
        "alpha": alpha, "Cd": cd, "K": k, "Cd_linear_kN_s_m": cd_lin, "rho": rho,
        "tan2014": tan,
        "peak_force_kN": cd * v_peak ** alpha, "stroke_peak_m": device_amplitude,
        "material_kwargs": {"K": k, "Cd": cd, "alpha": alpha},
        "yang2021_comparison": _dev.fvd_coefficient_vs_yang2021(cd / 1000.0 ** alpha, alpha),
        "sources": ["L115", "L116", "L158"],
        "status": "LITERATURE_PROCEDURE_RESULT; needs native modal and nonlinear inputs, capacity and stroke check pending",
    }
