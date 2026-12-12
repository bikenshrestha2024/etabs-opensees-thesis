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


class ParallelDampers(unittest.TestCase):
    def test_capacity_scales_with_parallel_dampers(self):
        import json, math
        from components.sections import fvd_screening_from_model as s
        d = json.load(open(Path(__file__).resolve().parents[1] / "Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json", encoding="utf-8-sig"))
        scr = s.screen_linear_fvd(d, period_s=2.0, matched_periods_s={"X": 1.43, "Y": 2.0})
        sd = {"X": 0.33, "Y": 0.40}
        w = {"X": 2 * math.pi / 1.43, "Y": 2 * math.pi / 2.0}
        a = r.resize(d, scr, sd, w, alphas=(0.5,), n_parallel=1)
        b = r.resize(d, scr, sd, w, alphas=(0.5,), n_parallel=4)
        for x, y in zip(a, b):
            self.assertAlmostEqual(y["capacity_per_diagonal_kN"], 4 * x["capacity_per_diagonal_kN"])
            self.assertAlmostEqual(y["peak_force_per_damper_kN"] * 4, y["peak_force_kN"])
            self.assertGreaterEqual(y["share_of_target_damping"], x["share_of_target_damping"])
        with self.assertRaises(ValueError):
            r.resize(d, scr, sd, w, n_parallel=0)


class NonlinearLot(unittest.TestCase):
    def test_lot_is_inactive_and_sums_parallel_dampers(self):
        import json, math
        from components.sections import fvd_lot2_setup as L
        d = json.load(open(Path(__file__).resolve().parents[1] / "Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json", encoding="utf-8-sig"))
        T = {"X": 1.43, "Y": 2.0}
        w = {k: 2 * math.pi / v for k, v in T.items()}
        lot = L.candidate_lot2_nonlinear(d, 2.0, T, {"X": 0.33, "Y": 0.40}, w, alpha=0.5, n_parallel=12)
        self.assertFalse(lot["active"])
        for a in lot["assignments"].values():
            p = a["parameters"]
            self.assertFalse(p["weight_reviewed"])
            self.assertEqual(p["alpha"], 0.5)
            self.assertAlmostEqual(p["Cd"], 12 * a["nonlinear_sizing"]["Cd_per_damper"], places=6)
            self.assertAlmostEqual(p["K"], 12 * a["nonlinear_sizing"]["K_per_damper"], places=6)
