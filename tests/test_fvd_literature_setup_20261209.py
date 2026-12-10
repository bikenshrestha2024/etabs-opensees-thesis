"""FVD setup chain for the damped-outrigger model, assembled from published procedures (no new source values).

Tan 2014 optimum linear Cd -> energy-equivalent Cd at the chosen exponent -> K = rho*Cd from the L158 series rule.
The thesis inputs (core EI, mass, column EA, outrigger arm, frequency, device amplitude, brace stiffness) come from the native run;
these tests use arbitrary consistent numbers and check the relations, not a building.
"""
import math
import unittest

from components.sections import damped_outrigger_analysis as d
from components.sections import devices

KW = dict(L=95.0, m=1500.0, EI=5.0e9, Ec=3.0e7, Ac=2.0, r=12.0, alpha_pos=0.51,
          omega=2 * math.pi / 3.0, device_amplitude=0.02, brace_stiffness=6.0e5)


class Chain(unittest.TestCase):
    def test_linear_cd_is_tan_optimum(self):
        s = d.fvd_setup_from_literature(alpha=0.3, **KW)
        t = d.tan2014_tune_cd(L=95.0, m=1500.0, EI=5.0e9, Ec=3.0e7, Ac=2.0, r=12.0, alpha_pos=0.51)
        self.assertAlmostEqual(s["Cd_linear_kN_s_m"], t["Cd_opt"], places=6)

    def test_nonlinear_cd_is_energy_equivalent(self):
        s = d.fvd_setup_from_literature(alpha=0.3, **KW)
        ceq = d.equivalent_linear_cd(s["Cd"], 0.3, KW["omega"], KW["device_amplitude"])
        self.assertAlmostEqual(ceq, s["Cd_linear_kN_s_m"], places=6)

    def test_alpha_one_keeps_linear_cd(self):
        s = d.fvd_setup_from_literature(alpha=1.0, **KW)
        self.assertAlmostEqual(s["Cd"], s["Cd_linear_kN_s_m"], places=6)

    def test_k_is_rho_times_cd_below_brace_stiffness(self):
        from components.sections import modelling_validation_literature as ml
        s = d.fvd_setup_from_literature(alpha=0.3, **KW)
        rho = ml.l158_rho(cd=s["Cd"], alpha=0.3, kb=KW["brace_stiffness"], omega=KW["omega"],
                          delta_d0=KW["device_amplitude"], u_tot=KW["device_amplitude"])
        self.assertAlmostEqual(s["K"], rho * s["Cd"], places=6)
        self.assertLess(s["K"], KW["brace_stiffness"])

    def test_material_kwargs_feed_define_fvd_material(self):
        class Ops:
            def __init__(self): self.calls = []
            def uniaxialMaterial(self, *a): self.calls.append(a)
        ops = Ops()
        s = d.fvd_setup_from_literature(alpha=0.3, **KW)
        devices.define_fvd_material(ops, material_tag=901, **s["material_kwargs"])
        self.assertEqual(ops.calls[0][:2], ("ViscousDamper", 901))
        self.assertAlmostEqual(ops.calls[0][3], s["Cd"])

    def test_alpha_outside_bracket_rejected(self):
        with self.assertRaises(ValueError):
            d.fvd_setup_from_literature(alpha=0.2, **KW)
        with self.assertRaises(ValueError):
            d.fvd_setup_from_literature(alpha=1.2, **KW)

    def test_provenance_and_status(self):
        s = d.fvd_setup_from_literature(alpha=0.3, **KW)
        for ref in ("L116", "L158", "L115"):
            self.assertIn(ref, s["sources"])
        self.assertTrue(s["status"].startswith("LITERATURE_PROCEDURE"))
        self.assertIn("native", s["status"].lower())

    def test_force_and_stroke_reported(self):
        s = d.fvd_setup_from_literature(alpha=0.3, **KW)
        v = KW["omega"] * KW["device_amplitude"]
        self.assertAlmostEqual(s["peak_force_kN"], s["Cd"] * v ** 0.3, places=6)
        self.assertEqual(s["stroke_peak_m"], KW["device_amplitude"])

    def test_yang_comparison_only_at_alpha_03(self):
        self.assertTrue(d.fvd_setup_from_literature(alpha=0.3, **KW)["yang2021_comparison"]["comparable"])
        self.assertFalse(d.fvd_setup_from_literature(alpha=0.5, **KW)["yang2021_comparison"]["comparable"])

    def test_bad_inputs(self):
        bad = dict(KW, omega=0.0)
        with self.assertRaises(ValueError):
            d.fvd_setup_from_literature(alpha=0.3, **bad)


if __name__ == "__main__":
    unittest.main()
