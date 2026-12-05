"""Checks for the L070 full read (Attard and Setunge 1996, ACI Mater. J. 93(5) 432-441) of 2026-12-05. [REF L070]

Expected values are numbers printed in the paper (Table 3) or hand-worked from its printed equations; each test names the plausible
wrong implementation it catches. Reference only: nothing here is applied to the building model; a passing test is not acceptance.
"""
import math
import unittest

from components.sections import concrete_attard_setunge_1996 as A
from components.sections import verified_source_values as V
from components.sections.verified_source_values import ATTARD1996_TABLE3 as T3


class RegisteredValues(unittest.TestCase):
    def test_printed_constants(self):
        # REGISTRY GUARD (regression pin, not paper verification by itself): literals transcribed from the eq. images of pp. 436-439
        # (checked against the images on 2026-12-05 and by the reviewer). Catches a later edit of a registered constant.
        exp = {"eps_c_coeff_crushed": 4.26, "eps_c_coeff_gravel": 3.78, "uniaxial.eic_over_ec_const": 2.5, "uniaxial.fic_over_fc_const": 1.41,
               "fo.k_coeff": 1.25, "fo.k_fr_coeff": 0.062, "fo.k_fc_exponent": -0.21, "fsp.no_sf_coeff": 0.32, "fsp.sf_coeff": 0.62,
               "eo.const": 17.0, "eo.fc_coeff": 0.06, "fi.a": 5.06, "fi.b": 0.57, "ei.a": 1.12, "ei.b": 0.26, "f2i.a": 6.35, "f2i.b": 0.62,
               "f2ic.const": 1.45, "f2ic.slope": 0.25, "extrapolated.fi_const": 0.9772, "extrapolated.ei_const": 1.923,
               "extrapolated.ei_fr_coeff": 0.1964, "ascending.Eti_over_Ec_at_fc_lo": 1.17, "ascending.fpl_over_fc": 0.45, "ft.over_fsp": 0.9}
        for k, v in exp.items():
            self.assertEqual(V.value("attard1996." + k), v, k)
            self.assertEqual(V.get("attard1996." + k).source, "L070")

    def test_table3_size_and_discrepancy(self):
        # Table 3: 11 mixes, 38 confined tests. Wrong: a mix or the fr = 0.5 row dropped in transcription.
        self.assertEqual(len(T3), 11)
        self.assertEqual(sum(len(r[4]) for r in T3.values()), 38)
        self.assertEqual(V.value("attard1996.table3.aR.fr0p5.fo"), 125.0)
        self.assertTrue(V.get("attard1996.discrepancy.table3_fr_0p5_and_1_rows").meaning.startswith("DOCUMENTED_DISCREPANCY"))


class PeakValues(unittest.TestCase):
    def test_eq9_hand_value_mix_aR(self):
        # Eq. 9 with Table 3 aR (fc 120, Ec 55,700): 120/55700 x 4.26 / 120^0.25 = 0.002773 (hand). Wrong: sqrt instead of 4th root (0.000838).
        self.assertAlmostEqual(A.uniaxial_peak_strain(120.0, 55700.0), 0.0027729, places=6)
        self.assertAlmostEqual(A.uniaxial_peak_strain(120.0, 55700.0, "gravel") / A.uniaxial_peak_strain(120.0, 55700.0), 3.78 / 4.26, places=12)

    def test_eq9_against_table3(self):
        # Eq. 9 against the 11 printed eps_c: ratios 0.84-1.05 (mean 0.94). Wrong: Ec/fc inverted (ratios near 1e7).
        for mix, (fc, ec, Ec, _sf, _r) in T3.items():
            self.assertTrue(0.8 < A.uniaxial_peak_strain(fc, Ec) / ec < 1.1, mix)

    def test_eqs17_19_hand_value(self):
        # aR, fr = 10, silica fume: ft = 0.9 x 0.62 sqrt(120) = 6.113; k = 1.25 (1 + 0.062/12) 120^-0.21 = 0.4600; fo = 120 (10/6.113 + 1)^k
        # = 187.4 MPa (Table 3 prints 192). Wrong: ft taken as fsp (no 0.9) gives 181.9; fr/fc in place of fr/ft gives 124.5.
        ft = A.tensile_strength(120.0, True)
        self.assertAlmostEqual(ft, 6.1126, places=3)
        self.assertAlmostEqual(A.confined_peak_stress(120.0, 10.0, ft), 187.37, delta=0.05)
        self.assertAlmostEqual(A.split_tensile_strength(60.0, False), 0.32 * 60.0 ** 0.67, places=12)

    def test_eqs17_20_against_table3(self):
        # All 38 printed fo within -9 to +12 percent of eqs. 17-19 (mean 1.015), eps_o (eq. 20 with printed eps_c) within -19 to +46 percent.
        # Wrong: k exponent sign flipped (+0.21) makes fo several times the test values; eq. 20 with (17 + 0.06 fc) fails the strain band.
        for mix, (fc, ec, _Ec, sf, rows) in T3.items():
            ft = A.tensile_strength(fc, sf)
            for fr, fo, eo in rows:
                self.assertTrue(0.88 < A.confined_peak_stress(fc, fr, ft) / fo < 1.13, (mix, fr))
                self.assertTrue(0.8 < A.confined_peak_strain(fc, fr, ec) / eo < 1.5, (mix, fr))
        self.assertAlmostEqual(A.confined_peak_strain(120.0, 10.0, 0.0030), 0.0030 * (1.0 + 9.8 * 10.0 / 120.0), places=12)  # 0.00545


class CurveShape(unittest.TestCase):
    def test_ascending_boundary_conditions(self):
        # Eqs. 2-3: Y(1) = 1, dY/dX(1) = 0, dY/dX(0) = Eti eps_o/fo, and the curve passes through (fpl/Ec, fpl).
        # Wrong: D = B (not B + 1) breaks Y(1) = 1; alpha = Ec/Eti breaks the f_pl offset identity below.
        fc, Ec = 80.0, 40000.0
        eo = A.uniaxial_peak_strain(fc, Ec)
        eti = A.initial_tangent_ratio(fc) * Ec
        c = A.ascending_constants(fc, eo, Ec, eti, 0.45 * fc)
        self.assertAlmostEqual(A.sargin_ratio(1.0, c), 1.0, places=12)
        h = 1e-6
        self.assertAlmostEqual((A.sargin_ratio(1 + h, c) - A.sargin_ratio(1 - h, c)) / (2 * h), 0.0, places=5)
        self.assertAlmostEqual(A.sargin_ratio(h, c) / h, eti * eo / fc, places=4)
        # Condition d holds only with the exactly solved B; the printed B misses it by about 1 percent here (documented discrepancy).
        self.assertAlmostEqual(A.sargin_ratio(0.45 * fc / Ec / eo, c), 0.4452, places=4)
        exact = A.ascending_constants(fc, eo, Ec, eti, 0.45 * fc, exact_fpl=True)
        self.assertAlmostEqual(A.sargin_ratio(0.45 * fc / Ec / eo, exact), 0.45, places=10)
        self.assertAlmostEqual(A.sargin_ratio(1.0, exact), 1.0, places=12)
        # alpha = 1: printed and exact B coincide (the paper's 'simpler expression'). Wrong: an exact-B formula with a sign slip fails this.
        one = A.ascending_constants(fc, eo, Ec, Ec, 0.45 * fc)
        self.assertAlmostEqual(one[1], A.ascending_constants(fc, eo, Ec, Ec, 0.45 * fc, exact_fpl=True)[1], places=10)
        r = 0.45 * fc / fc
        a, b = c[0], c[1]
        alpha = eti / Ec
        self.assertAlmostEqual(b - exact[1], (1 - alpha) / (alpha * (1 - r)), places=10)

    def test_initial_tangent_ratio_linear(self):
        # 1.17 at 20 MPa, 1.0 at 100 MPa, 1.085 at 60 MPa (linear). Wrong: inverted ends (1.0 at 20 MPa).
        self.assertAlmostEqual(A.initial_tangent_ratio(20.0), 1.17)
        self.assertAlmostEqual(A.initial_tangent_ratio(60.0), 1.085)
        self.assertAlmostEqual(A.initial_tangent_ratio(130.0), 1.0)

    def test_uniaxial_descending_passes_inflection_and_falls_to_zero(self):
        # Eqs. 5-6 with eqs. 11-12, fc 60: the curve passes (eps_ic, f_ic) and Y -> 0 (B = 0). Wrong: C = A - 1 misses the point.
        fc, ec = 60.0, 0.0028
        eic, fic = A.uniaxial_inflection(fc, ec)
        self.assertAlmostEqual(eic / ec, 2.5 - 0.3 * math.log(60.0), places=12)
        c = A.uniaxial_descending_constants(fc, ec, eic, fic)
        self.assertAlmostEqual(fc * A.sargin_ratio(eic / ec, c), fic, places=9)
        self.assertLess(A.sargin_ratio(200.0, c), 0.02)

    def test_confined_descending_points_and_residual(self):
        # Eqs. 13-16 through (eps_i, f_i) and (2 eps_i - eps_o, f_2i), zero slope at the peak, residual fo B/(B + 1) (eq. 4).
        # Wrong: eps_2i = 2 eps_i (not minus eps_o) or D = B misses f_2i and the residual.
        fc, fr, ec = 60.0, 10.0, 0.0028
        fo = A.confined_peak_stress(fc, fr, A.tensile_strength(fc, False))
        eo = A.confined_peak_strain(fc, fr, ec)
        p = A.confined_descending_points(fc, fr, fo, eo, ec)
        c = A.confined_descending_constants(fo, eo, p["eps_i"], p["f_i"], p["f_2i"])
        self.assertAlmostEqual(fo * A.sargin_ratio(p["eps_i"] / eo, c), p["f_i"], places=8)
        self.assertAlmostEqual(fo * A.sargin_ratio(p["eps_2i"] / eo, c), p["f_2i"], places=8)
        self.assertAlmostEqual(A.sargin_ratio(1.0, c), 1.0, places=12)
        self.assertAlmostEqual(fo * A.sargin_ratio(1e7, c), A.residual_stress(fo, c[1]), delta=1e-3)
        self.assertGreater(A.residual_stress(fo, c[1]), 0.0)

    def test_eqs22_25_hand_values_fc60_fr10(self):
        # Hand-worked from printed eqs. 11-12, 22-25 at fc 60 MPa, fr 10 MPa (fr/fc = 1/6), normalised fo = eps_o = 1, eps_c 0.0028:
        #   ln 60 = 4.094345; eps_ic/eps_c = 2.5 - 0.3 ln 60 = 1.271697; f_ic/fc = 1.41 - 0.17 ln 60 = 0.713961; f_2ic/fc = 1.45 - 0.25 ln 60 = 0.426414
        #   eq. 22: (1/6)^0.57 = 0.360129 -> fi/fo = (0.713961 - 1)/(5.06 x 0.360129 + 1) + 1 = 0.898648
        #   eq. 23: (1/6)^0.26 = 0.627604 -> eps_i/eps_o = (1.271697 - 2)/(1.12 x 0.627604 + 1) + 2 = 1.572318
        #   eq. 24: (1/6)^0.62 = 0.329269 -> f2i/fo = (0.426414 - 1)/(6.35 x 0.329269 + 1) + 1 = 0.814425; eps_2i = 2 x 1.572318 - 1 = 2.144636
        # Wrong implementations caught (mutants run 2026-12-05, each fails this test): eq. 24 with the eq. 22 constant 5.06 (f2i 0.7849),
        # eq. 25 with log10 (f2i 1.0018), eq. 23 with the eq. 22 exponent 0.57 (eps_i 1.481).
        p = A.confined_descending_points(60.0, 10.0, 1.0, 1.0, 0.0028)
        self.assertAlmostEqual(p["f_i"], 0.898648, delta=2e-6)
        self.assertAlmostEqual(p["eps_i"], 1.572318, delta=2e-6)
        self.assertAlmostEqual(p["f_2i"], 0.814425, delta=2e-6)
        self.assertAlmostEqual(p["eps_2i"], 2.144636, delta=4e-6)
        self.assertAlmostEqual(p["f_2ic"] / 60.0, 0.426414, delta=2e-6)
        self.assertAlmostEqual(p["eps_ic"] / 0.0028, 1.271697, delta=2e-6)

    def test_eq22_23_limits(self):
        # Eq. 22: fr -> 0 gives fi/fo = fic/fc, fr -> infinity gives 1; eq. 23 tends to 2. Wrong: '+ 1' and '+ 2' swapped.
        fc, ec = 100.0, 0.0027
        eic, fic = A.uniaxial_inflection(fc, ec)
        small = A.confined_descending_points(fc, 1e-12, 1.0, 1.0, ec)
        self.assertAlmostEqual(small["f_i"], fic / fc, places=6)
        big = A.confined_descending_points(fc, 1e12, 1.0, 1.0, ec)
        self.assertAlmostEqual(big["f_i"], 1.0, places=6)
        self.assertAlmostEqual(A.confined_descending_points(fc, 1e40, 1.0, 1.0, ec)["eps_i"], 2.0, places=6)

    def test_stress_continuity_and_peak(self):
        # The full curve reaches fo at eps_o and is continuous there (ascending and descending constants share Y(1) = 1).
        fc, Ec = 100.0, 52900.0
        for fr in (0.0, 5.0):
            eo = A.uniaxial_peak_strain(fc, Ec) if fr == 0 else A.confined_peak_strain(fc, fr, A.uniaxial_peak_strain(fc, Ec))
            fo = fc if fr == 0 else A.confined_peak_stress(fc, fr, A.tensile_strength(fc, False))
            self.assertAlmostEqual(A.stress(eo, fc, Ec, fr), fo, places=8)
            self.assertAlmostEqual(A.stress(eo * (1 + 1e-9), fc, Ec, fr), A.stress(eo * (1 - 1e-9), fc, Ec, fr), places=4)

    def test_extrapolated_inflection_at_zero_confinement(self):
        # Eqs. 26-27 at fr = 0, fc 60: fi/fo = 0.9772 - 0.084 = 0.8932; eps_i/eps_o = 1.923 - 0.276 = 1.647 (hand).
        ei, fi = A.extrapolated_inflection(60.0, 0.0, 1.0, 1.0)
        self.assertAlmostEqual(fi, 0.8932, places=10)
        self.assertAlmostEqual(ei, 1.647, places=10)

    def test_ec_formulas(self):
        # Eq. 7: 0.043 x 2400^1.5 x sqrt(60) = 39,162 MPa; eq. 8 at rho 2320: 3320 sqrt(60) + 6900 = 32,617 MPa (hand).
        self.assertAlmostEqual(A.elastic_modulus_aci318(60.0, 2400.0), 0.043 * 2400.0 ** 1.5 * math.sqrt(60.0), places=6)
        self.assertAlmostEqual(A.elastic_modulus_aci318(60.0, 2400.0), 39161.6, delta=0.5)
        self.assertAlmostEqual(A.elastic_modulus_aci363(60.0, 2320.0), 32616.6, delta=0.5)


if __name__ == "__main__":
    unittest.main()
