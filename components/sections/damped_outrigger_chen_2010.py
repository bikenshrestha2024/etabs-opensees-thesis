"""Cantilever beam with one intermediate viscous rotational damper (Chen et al. 2010, L033).

[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md]
[REF L033]

Idealisation: uniform Bernoulli-Euler cantilever (core), damper at distance
``alpha*l`` from the fixed end acting on the rotation with coefficient
``2 C_d r^2`` (two dampers). Nondimensional damping ``c = C_d r^2 / (l sqrt(m EI))``
(Eq. 11) and position ``alpha = a/l``. Linear viscous damper only: a nonlinear
exponent needs an equivalent-linear step that this module does not provide.

Published pieces: Eq. 11, Eq. 27 (peak positions), Eqs. 44-49 (first-mode
Taylor approximation), Eqs. 50-51 (empirical xi_max and c_opt). The registered
coefficients come from ``verified_source_values`` (``chen2010.*``).

``exact_complex_frequency`` is NOT a transcription of Eq. 15-18: it is an
independent re-derivation from Eqs. 10-13 (clamp at the base, free tip,
Y'' jump i*2*c*lambda^2*Y'(0) at the damper) used to check the published
fits. Scope: first-order design insight for a single damped outrigger in a
uniform core. It does not model outrigger-column flexibility, the asymmetric
plan or the thesis ETABS model, and is not engineering acceptance.
"""
import cmath
import math

from components.sections import verified_source_values as vsv

_P = "chen2010."


def nondimensional_damping(Cd, r, length, m, EI):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Eq. 11: c = Cd r^2 / (l sqrt(m EI))."""
    if Cd < 0 or r < 0:
        raise ValueError("Cd and r must be non-negative")
    if length <= 0 or m <= 0 or EI <= 0:
        raise ValueError("length, m and EI must be positive")
    return Cd*r*r/(length*math.sqrt(m*EI))


def damper_coefficient_from_nondimensional(c, r, length, m, EI):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Inverse of Eq. 11: Cd for a target c."""
    if c < 0:
        raise ValueError("c must be non-negative")
    if r <= 0 or length <= 0 or m <= 0 or EI <= 0:
        raise ValueError("r, length, m and EI must be positive")
    return c*length*math.sqrt(m*EI)/(r*r)


def peak_positions(mode):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Eq. 27: alpha_pk(p, j) = (2p - 1)/(2j), p = 1..j."""
    if int(mode) != mode or mode < 1:
        raise ValueError("mode must be a positive integer")
    j = int(mode)
    return [(2*p - 1)/(2*j) for p in range(1, j + 1)]


def _check_alpha(alpha):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Domain guard alpha in (0, 1]."""
    if not 0.0 < alpha <= 1.0:
        raise ValueError("alpha must lie in (0, 1]")


def xi_max_fit(alpha):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Eq. 50: maximum first-mode damping ratio at damper position alpha."""
    _check_alpha(alpha)
    a0, a1, a2, a3 = (vsv.value(f"{_P}xi_max.a{i}") for i in range(4))
    return a0 + a1*alpha/(1.0 - a2*alpha**2 + a3*alpha**3)


def c_opt_fit(alpha):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Eq. 51: optimal nondimensional damping c_opt for the first mode."""
    _check_alpha(alpha)
    a0, a1, a2 = (vsv.value(f"{_P}c_opt.a{i}") for i in range(3))
    return a0/alpha - a1*alpha + a2


def first_mode_approximation(alpha, c):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Eqs. 44-49: (pseudo-undamped frequency, damping ratio) of mode 1.

    Frequency is nondimensional: omega * sqrt(m l^4 / EI). The paper states
    the result is accurate for small damping and underestimates xi
    (about 17 percent worst case near alpha 0.51, c 0.47).
    """
    _check_alpha(alpha)
    if c <= 0:
        raise ValueError("c must be positive")
    a = alpha
    a1 = 5 - 20*a + 30*a**2 - 15*a**3 + 2*a**4                                           # Eq. 47
    a2 = 30 - 180*a + 270*a**2 - 135*a**3 + 18*a**4                                      # Eq. 48
    a3 = (200 - 3600*a + 16200*a**2 - 35100*a**3 + 40860*a**4 - 26460*a**5
          + 9315*a**6 - 1620*a**7 + 108*a**8)                                            # Eq. 49
    a0 = 50*c*a*(a2 + 160*c*c*a*a) + 25*math.sqrt(25 + 11520*a1*c**4*a**4 + 12*a3*c*c*a*a)  # Eq. 46
    cube = math.copysign(abs(a0)**(1.0/3.0), a0)
    S = cube + 25*(16*c*c*a*a - 1)/cube + 20*c*a
    w = math.sqrt(S/(c*a1*a))                                                            # Eq. 44
    xi = 1.25/math.sqrt(c*a1*a)*(S - 12*a1*c*a)/S**1.5                                   # Eq. 45
    return w, xi


def _det(lam, alpha, c):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Determinant of the 4x4 boundary system (independent derivation)."""
    import numpy as np
    x0, x1 = -alpha, 1.0 - alpha
    cl, sl, chl, shl = cmath.cos, cmath.sin, cmath.cosh, cmath.sinh
    # Y_L = A1 cos + A2 sin + A3 cosh + A4 sinh (lambda x); Y_R adds i c lam (A2 + A4)(cosh - cos)
    def row_left(x, d):
        return [ [cl(lam*x), sl(lam*x), chl(lam*x), shl(lam*x)],
                 [-lam*sl(lam*x), lam*cl(lam*x), lam*shl(lam*x), lam*chl(lam*x)] ][d]
    def d2(x):
        return [-lam**2*cl(lam*x), -lam**2*sl(lam*x), lam**2*chl(lam*x), lam**2*shl(lam*x)]
    def d3(x):
        return [lam**3*sl(lam*x), -lam**3*cl(lam*x), lam**3*shl(lam*x), lam**3*chl(lam*x)]
    k = 1j*c*lam
    def extra(order, x):
        f = {2: lam**2*(chl(lam*x) + cl(lam*x)), 3: lam**3*(shl(lam*x) - sl(lam*x))}[order]
        return [0.0, k*f, 0.0, k*f]
    def add(r, e):
        return [a + b for a, b in zip(r, e)]
    M = [row_left(x0, 0), row_left(x0, 1), add(d2(x1), extra(2, x1)), add(d3(x1), extra(3, x1))]
    return np.linalg.det(np.array(M, dtype=complex))


def exact_complex_frequency(alpha, c, mode=1):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Nondimensional complex frequency omega*sqrt(m l^4/EI) = lambda^2 of ``mode``.

    Independent re-derivation (see module docstring). Newton/secant in the
    complex lambda plane started from the clamped-free root of the mode.
    """
    _check_alpha(alpha)
    if c < 0 or int(mode) != mode or mode < 1:
        raise ValueError("c must be non-negative and mode a positive integer")
    lam0 = (1.8751040687, 4.6940911330, 7.8547574382, 10.9955407349, 14.1371683910)[mode - 1] if mode <= 5 \
        else (mode - 0.5)*math.pi
    lam = complex(lam0, 0.0)

    def solve(lam_start, cc):
        x0, x1 = lam_start, lam_start*(1 + 1e-4) + 1e-6
        f0, f1 = _det(x0, alpha, cc), _det(x1, alpha, cc)
        for _ in range(60):
            if f1 == f0:
                break
            x2 = x1 - f1*(x1 - x0)/(f1 - f0)
            x0, f0 = x1, f1
            x1, f1 = x2, _det(x2, alpha, cc)
            if abs(x1 - x0) < 1e-13*max(1.0, abs(x1)):
                return x1, True
        return x1, abs(x1 - x0) < 1e-9*max(1.0, abs(x1))

    # adaptive continuation in c from the undamped root: a step is accepted only when the root stays close
    # to the previous one (the trivial root lambda = 0 and neighbouring branches are thereby avoided)
    c_cur, h = 0.0, min(max(c, 1e-12), 0.01)
    while c_cur < c:
        c_try = min(c, c_cur + h)
        cand, ok = solve(lam, c_try)
        if ok and abs(cand - lam) <= 0.15 and abs(cand) > 0.5:
            lam, c_cur = cand, c_try
            h = min(h*1.5, max(0.05, 0.1*c_cur))
        else:
            h *= 0.5
            if h < 1e-14:
                raise ArithmeticError("eigenvalue continuation failed")
    return lam*lam


def damping_ratio(alpha, c, mode=1):
    """[REF docs/source/components/sections/damped_outrigger_chen_2010.py.md] Damping ratio from the exact solution, Eq. 19: xi = Im(w)/|w|."""
    w = exact_complex_frequency(alpha, c, mode)
    return w.imag/abs(w)
