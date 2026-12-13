"""Coupling-beam probe: element shear check and lintel-treatment ordering.

[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]
"""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    import openseespy.opensees  # noqa: F401
    HAVE = True
except Exception:
    HAVE = False
from components.nonlinear_time_history import coupling_beam_probe as P


@unittest.skipUnless(HAVE, "openseespy not installed")
class T(unittest.TestCase):
    def test_disp_beam_column_ignores_shear_and_timoshenko_does_not(self):
        r = P.dispbeam_ignores_shear()
        self.assertAlmostEqual(r["dispBeamColumn_GAs_x1"], r["dispBeamColumn_GAs_x0.01"], places=12)
        self.assertAlmostEqual(r["dispBeamColumn_GAs_x1"], r["euler_bernoulli_m"], delta=0.02 * r["euler_bernoulli_m"])
        self.assertAlmostEqual(r["ElasticTimoshenko_Av_x1"], r["timoshenko_m"], delta=0.01 * r["timoshenko_m"])
        self.assertGreater(r["ElasticTimoshenko_Av_x0.1"], 2 * r["ElasticTimoshenko_Av_x1"])

    def test_lintel_adds_stiffness_and_coupling_and_softer_beam_is_softer(self):
        none = P.run_case("NONE")
        a = P.run_case("A", lintel_factor=1.0)
        b_stiff = P.run_case("B", bending_factor=1.0, shear_factor=1.0)
        b_soft = P.run_case("B", bending_factor=0.15, shear_factor=0.1)
        self.assertGreater(a["stiffness_kN_per_m"], 1.5 * none["stiffness_kN_per_m"])
        self.assertGreater(b_stiff["stiffness_kN_per_m"], b_soft["stiffness_kN_per_m"])
        self.assertLess(abs(none["pier_a_axial_kN"]), 1.0)
        self.assertGreater(abs(a["pier_a_axial_kN"]), 50.0)
        self.assertAlmostEqual(a["pier_a_axial_kN"] + a["pier_b_axial_kN"], 0.0, delta=1e-3)


if __name__ == "__main__":
    unittest.main()
