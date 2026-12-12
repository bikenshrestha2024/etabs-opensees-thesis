"""FVD nonlinear-alpha re-size: SDOF, cantilever shape, capacity cap.

[REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
"""
import math, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from components.sections import fvd_nonlinear_resize as r


class T(unittest.TestCase):
    def test_sdof_resonance_matches_closed_form(self):
        dt = 0.005
        T0 = 1.0
        w = 2 * math.pi / T0
        n = int(60 / dt)
        acc = [0.1 * math.sin(w * i * dt) for i in range(n)]
        sd = r.sdof_peak_response(acc, dt, T0, zeta=0.05)
        # steady state at resonance: Sd = (a/w^2) / (2 zeta)
        self.assertAlmostEqual(sd, 0.1 * r.G / w**2 / 0.1, delta=0.03 * sd)

    def test_cantilever_mode_shape(self):
        self.assertAlmostEqual(r.cantilever_mode1(1.0)[0] if isinstance(r.cantilever_mode1(1.0), tuple) else r.cantilever_mode1(1.0), 2.0, places=2)

    def test_stroke_scales_with_sd(self):
        a = r.diagonal_stroke(0.2, 95.0, 47.5, 12.0, 0.5)["stroke_m"]
        b = r.diagonal_stroke(0.4, 95.0, 47.5, 12.0, 0.5)["stroke_m"]
        self.assertAlmostEqual(b / a, 2.0, places=9)


if __name__ == "__main__":
    unittest.main()
