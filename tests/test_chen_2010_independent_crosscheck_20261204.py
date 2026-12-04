"""Independent cross-check of the repository's Chen (2010) Eq. 18 transcription (L033). [REF L033]

The solver below is derived from Eqs. 10-13 (clamped base, free tip, Y'' jump i*2*c*lambda^2*Y'(0) at the
damper) and shares no code with ``damped_outrigger_analysis.chen2010_f``. Agreement shows that the printed
Eq. 18 was transcribed correctly. Test helper only: it is not production code.
"""
import cmath
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from components.sections import damped_outrigger_analysis as prod  # noqa: E402


def _det(lam, alpha, c):
    """Determinant of the 4x4 boundary system (independent derivation)."""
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
    """Complex frequency omega*sqrt(m l^4/EI) = lambda^2 of the mode (adaptive continuation in c).
    Independent re-derivation (see module docstring). Newton/secant in the
    complex lambda plane started from the clamped-free root of the mode.
    """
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




class Chen2010IndependentCrossCheck(unittest.TestCase):
    def test_undamped_roots_equal_table_1(self):
        for mode, lam in enumerate((1.875, 4.694, 7.855), start=1):
            w = exact_complex_frequency(0.5, 1e-9, mode)
            self.assertAlmostEqual(math.sqrt(abs(w.real)), lam, delta=0.002)

    def test_stiff_damper_gives_clamped_sliding_root(self):
        self.assertAlmostEqual(math.sqrt(abs(exact_complex_frequency(1.0, 1e4))), 2.365, delta=0.01)

    def test_independent_solution_matches_repository_eq_18_solver(self):
        for a, c in ((0.51, 0.47), (1.0, 0.2), (0.3, 0.1), (0.8, 0.5)):
            w = exact_complex_frequency(a, c)
            ref = prod.chen2010_mode(a, c, steps=200)
            self.assertAlmostEqual(w.imag/abs(w), ref["xi"], delta=1e-4, msg=(a, c))
            self.assertAlmostEqual(abs(w), ref["w_ratio"], delta=1e-3*abs(w), msg=(a, c))

    def test_paper_quoted_peak_damping_at_alpha_051(self):
        self.assertAlmostEqual(exact_complex_frequency(0.51, 0.47).imag/abs(exact_complex_frequency(0.51, 0.47)), 0.93, delta=0.01)


if __name__ == "__main__":
    unittest.main()
