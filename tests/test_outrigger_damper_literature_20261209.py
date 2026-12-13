"""L122-L129 (2026-12-09): damper, outrigger-location and MR-damper literature helpers. Reference only; no model default is touched."""
import math
import unittest

from components.sections import outrigger_damper_literature as od
from components.nbc105.constants import GRAVITY_M_S2
from components.sections import verified_source_values as v

NEW_PREFIXES = ("lak2023.", "kim2017.", "kavyashree2022.", "xue2023.", "kamgar2017.", "shayanfar2020.", "kamgar2019.")


def _energy_optimum(kind, mu, eta):
    """Independent check: maximise the energy stored in the outrigger spring, k(x) from Eq. 4, core rotations by moment-area (L = 1, EI = 1)."""
    th = {"uniform": lambda x: x / 2 - x ** 2 / 2 + x ** 3 / 6, "triangular": lambda x: x / 3 - x ** 2 / 4 + x ** 4 / 24, "top": lambda x: x - x ** 2 / 2}[kind]

    def stored(x):
        k = (eta / 2) / x / (1 + mu / (24 * x))
        return 0.5 * k * th(x) ** 2 / (1 + k * x) ** 2

    lo, hi = 1e-3, 0.999
    g = (math.sqrt(5) - 1) / 2
    for _ in range(200):
        a, b = hi - g * (hi - lo), lo + g * (hi - lo)
        if stored(a) > stored(b):
            hi = b
        else:
            lo = a
    return 0.5 * (lo + hi)


class Lak2023(unittest.TestCase):
    def test_table2_pairs_and_test_over_cfd(self):
        self.assertEqual(od.lak2023_table2("test_linear"), (1.56, 1.0))
        self.assertEqual(od.lak2023_table2("cfd_nonlinear"), (22.0, 0.41))
        self.assertEqual(od.lak2023_table2("test_nonlinear"), (30.0, 0.35))
        self.assertAlmostEqual(v.value("lak2023.test_over_cfd.linear"), 1.56 / 1.85, places=12)
        self.assertAlmostEqual(v.value("lak2023.test_over_cfd.nonlinear.force_at_100_mm_s"),
                               (30.0 * 100.0 ** 0.35) / (22.0 * 100.0 ** 0.41), places=12)
        self.assertEqual(v.value("lak2023.test.harmonic_protocols"), 21)

    def test_closed_form_c_is_affine_in_velocity(self):
        self.assertAlmostEqual(od.lak2023_closed_form_c_kN_s_per_mm(0.0), 1.42)
        self.assertAlmostEqual(od.lak2023_closed_form_c_kN_s_per_mm(100.0), 1.42 + 0.4)

    def test_damper_force_and_unit_change(self):
        c, a = od.lak2023_table2("test_nonlinear")
        self.assertAlmostEqual(od.damper_force_kN(c, a, 10.0), 30.0 * 10.0 ** 0.35, places=9)
        self.assertAlmostEqual(od.damper_force_kN(c, a, -10.0), -od.damper_force_kN(c, a, 10.0), places=9)
        c_si = v.damping_coefficient(c, "kN/(mm/s)^a", "kN/(m/s)^a", a)
        self.assertAlmostEqual(c_si * 0.01 ** a, c * 10.0 ** a, places=9)  # 10 mm/s = 0.01 m/s gives the same force

    def test_geometry_unit_conversion(self):
        self.assertAlmostEqual(v.value("lak2023.linear.Dc"), 0.125)
        self.assertAlmostEqual(v.value("lak2023.linear.mu"), 0.35)


class Xue2023(unittest.TestCase):
    def test_equivalent_c_scales_with_f_to_alpha_plus_one(self):
        f, a = v.value("xue2023.avdo.lever_ratio"), v.value("xue2023.avdo.alpha")
        self.assertAlmostEqual(f ** a, 1.231, places=3)
        self.assertAlmostEqual(f ** (1 + a), 2.462, places=3)
        self.assertAlmostEqual(od.xue2023_equivalent_c(4000.0, f, a), 4000.0 * 2 ** 1.3, places=6)

    def test_table5_Ae_coefficient_reproduces(self):
        self.assertAlmostEqual(4000.0 / 2 ** 1.3, v.value("xue2023.table5.Ae.C"), places=1)

    def test_similitude_scale_of_c(self):
        self.assertAlmostEqual(od.xue2023_similitude_c_scale(0.25, 0.3), 1 / 13.0, delta=0.002)

    def test_working_efficiency_and_kmin(self):
        self.assertAlmostEqual(od.xue2023_working_efficiency(3.0, 1.0), 0.9, places=12)  # linear damper: ke = 3 gives 90 %
        self.assertAlmostEqual(od.xue2023_ke_min(0.9, 1.0), 3.0, places=12)
        self.assertAlmostEqual(od.xue2023_ke_min(0.9, 0.3), 9 ** (1 / 1.3), places=12)
        for a in (0.2, 0.3, 0.5, 1.0):
            self.assertAlmostEqual(od.xue2023_working_efficiency(od.xue2023_ke_min(0.9, a), a), 0.9, places=12)
        self.assertEqual(v.value("xue2023.beta.ke_linear_min"), 3.0)

    def test_jgj297_ko_and_ke(self):
        self.assertAlmostEqual(od.xue2023_jgj297_ko_min(100.0, 5.0), 6 * math.pi * 100.0 / 5.0)
        self.assertAlmostEqual(od.xue2023_ke(1000.0, 50.0, 2.0), 1000.0 / (4 * 50.0))

    def test_prototype_counts(self):
        self.assertEqual(v.value("xue2023.bldg.vds"), 48.0)
        self.assertEqual(2 * v.value("xue2023.bldg.C_each"), 4000.0)


class Kamgar2017(unittest.TestCase):
    def test_rigid_limits_match_printed(self):
        self.assertAlmostEqual(od.kamgar2017_rigid_limit("uniform"), 0.4417, places=4)
        self.assertAlmostEqual(od.kamgar2017_rigid_limit("triangular"), 0.4903, places=4)
        self.assertAlmostEqual(od.kamgar2017_rigid_limit("top"), 2 / 3, places=6)
        self.assertAlmostEqual(od.kamgar2017_rigid_limit("uniform"), v.value("kamgar2017.limit.uniform"), delta=1e-3)
        self.assertAlmostEqual(od.kamgar2017_rigid_limit("triangular"), v.value("kamgar2017.limit.triangular"), delta=1e-3)
        self.assertAlmostEqual(od.kamgar2017_rigid_limit("top"), v.value("kamgar2017.limit.top_load"), delta=1e-3)

    def test_documented_typo_is_not_the_limit(self):
        self.assertGreater(abs(od.kamgar2017_rigid_limit("top") - v.value("kamgar2017.limit.top_load_sect43")), 0.009)

    def test_table1_rows_reproduce(self):
        for r in ("r1", "r2", "r3"):
            mu, eta, a = (v.value(f"kamgar2017.table1.{r}.{k}") for k in ("mu", "eta", "alpha"))
            self.assertAlmostEqual(od.kamgar2017_optimum_alpha("uniform", mu, eta), a, places=4)

    def test_all_three_polynomials_match_independent_energy_optimum(self):
        for kind in ("uniform", "triangular", "top"):
            for mu, eta in ((2.5, 0.1), (10.0, 1.4), (15.0, 5.0), (1.0, 3.0), (5.0, 8.0)):
                self.assertAlmostEqual(od.kamgar2017_optimum_alpha(kind, mu, eta), _energy_optimum(kind, mu, eta), places=4, msg=(kind, mu, eta))

    def test_rigid_limit_of_spring_stiffness(self):
        e, io, a, d = 30e9, 20.0, 4.0, 15.0
        self.assertAlmostEqual(od.kamgar2017_spring_k(e, io, a, d, 20.0, rigid=True), e * a * d ** 2 / (2 * 20.0), places=3)
        self.assertLess(od.kamgar2017_spring_k(e, io, a, d, 20.0), od.kamgar2017_spring_k(e, io, a, d, 20.0, rigid=True))

    def test_dimensionless_groups(self):
        self.assertAlmostEqual(od.kamgar2017_eta(4.0, 15.0, 20.0), 4.0 * 225.0 / 20.0)
        self.assertAlmostEqual(od.kamgar2017_mu(4.0, 15.0, 20.0, 100.0), 4.0 * 3375.0 / (20.0 * 100.0))

    def test_bad_load_name(self):
        with self.assertRaises(ValueError):
            od.kamgar2017_optimum_alpha("point", 1.0, 1.0)


class Kamgar2019(unittest.TestCase):
    def test_printed_reduction_percentages(self):
        self.assertAlmostEqual(100 * od.kamgar2019_roof_reduction("one"), 1.6, delta=0.06)
        self.assertAlmostEqual(100 * od.kamgar2019_roof_reduction("two"), 2.3, delta=0.06)
        self.assertAlmostEqual(100 * od.kamgar2019_roof_reduction("three"), 1.3, delta=0.06)
        self.assertAlmostEqual(100 * od.kamgar2019_axial_reduction("two"), 4.04, delta=0.01)
        self.assertAlmostEqual(100 * od.kamgar2019_axial_reduction("three"), 3.37, delta=0.01)
        self.assertAlmostEqual(100 * od.kamgar2019_axial_reduction("one"), 1.42, delta=0.03)  # 1.405 from the printed forces

    def test_added_belt_trusses_lower_roof_displacement(self):
        r = [v.value(f"kamgar2019.roof.{n}.proposed") for n in ("one", "two", "three")]
        self.assertTrue(v.value("kamgar2019.roof.none") > r[0] > r[1] > r[2])

    def test_rigid_one_truss_uniform_location_matches_2017_limit(self):
        self.assertAlmostEqual(v.value("kamgar2019.table1.one.uniform"), od.kamgar2017_rigid_limit("uniform"), delta=0.005)
        self.assertAlmostEqual(v.value("kamgar2019.table1.one.top"), od.kamgar2017_rigid_limit("top"), delta=0.005)

    def test_printed_E_is_low_for_concrete(self):
        self.assertLess(v.value("kamgar2019.model.E"), 5e3)  # 2.04 GPa, recorded as printed, not used


class KimKang2017(unittest.TestCase):
    def test_total_mass_and_period_ratio(self):
        self.assertEqual(od.kim2017_total_mass_kg(), v.value("kim2017.model.total_mass"))
        self.assertAlmostEqual(v.value("kim2017.model.T1_conventional_outrigger") / v.value("kim2017.model.T1_no_outrigger"), 0.5228, places=3)

    def test_table4_average_is_mean_of_wind_and_eq(self):
        for j in ("J1", "J2"):
            m = 0.5 * (v.value(f"kim2017.table4.eq.{j}") + v.value(f"kim2017.table4.wind.{j}"))
            self.assertAlmostEqual(m, v.value(f"kim2017.table4.avg.{j}"), delta=6e-5)

    def test_fuzzy_controller_beats_both_passive_averages(self):
        avg = od.kim2017_passive_average_j()
        self.assertGreater(avg["damper1"], v.value("kim2017.table4.avg.J1"))
        self.assertGreater(avg["damper2"], v.value("kim2017.table4.avg.J1"))

    def test_designed_for_one_hazard_degrades_in_the_other(self):
        self.assertGreater(v.value("kim2017.table3.wind.J1"), v.value("kim2017.table2.wind.J1"))
        self.assertGreater(v.value("kim2017.table2.eq.J1"), v.value("kim2017.table3.eq.J1"))

    def test_text_typo_recorded(self):
        self.assertAlmostEqual(v.value("kim2017.table3.wind.J1_text") - v.value("kim2017.table3.wind.J1"), 1e-4, places=9)


class Kavyashree2022(unittest.TestCase):
    def test_cpdamp_eq13(self):
        self.assertAlmostEqual(od.kavyashree2022_cpdamp_kNms(v.value("kavyashree2022.model.Cvis"), v.value("kavyashree2022.model.e")), 8 * 90000.0 * 144.0)

    def test_derived_core_geometry_reproduces(self):
        self.assertAlmostEqual(od.kavyashree2022_core_area_m2(), v.value("kavyashree2022.model.core_area"), places=9)
        self.assertAlmostEqual(od.kavyashree2022_core_inertia_m4(), v.value("kavyashree2022.model.core_I"), delta=0.01)
        self.assertAlmostEqual(v.value("kavyashree2022.model.height") / v.value("kavyashree2022.model.storey_height"), 60.0)

    def test_printed_mass_per_metre_does_not_reproduce(self):
        printed = v.value("kavyashree2022.model.mass_per_m")
        for alt in od.kavyashree2022_mass_per_m_readings():
            self.assertGreater(abs(alt - printed) / printed, 0.03)

    def test_peak_reductions_vs_text_claim(self):
        self.assertAlmostEqual(100 * od.kavyashree2022_peak_reduction("elcentro", "viscous"), 30.7, delta=0.1)
        self.assertAlmostEqual(100 * od.kavyashree2022_peak_reduction("kobe", "viscous"), 41.2, delta=0.1)
        self.assertLess(100 * od.kavyashree2022_peak_reduction("elcentro", "viscous"), v.value("kavyashree2022.text.viscous_disp_reduction") * 100)

    def test_unit_canonical(self):
        self.assertEqual(v.get("kavyashree2022.model.Cvis").unit, "kN*s/m")
        self.assertAlmostEqual(v.value("kavyashree2022.table1.elcentro.uncontrolled.acc"), 7.807 / GRAVITY_M_S2, places=6)


class Shayanfar2020(unittest.TestCase):
    def test_equation_vs_fe_difference(self):
        self.assertAlmostEqual(od.shayanfar2020_verification_difference(), 0.0045, delta=0.0001)
        self.assertAlmostEqual(od.shayanfar2020_verification_difference(), v.value("shayanfar2020.verify.difference"), places=9)


class RegisterHygiene(unittest.TestCase):
    def test_new_keys_have_known_provenance_class(self):
        known = {"DIRECT_PUBLISHED", "SECONDARY_CITED", "DERIVED_FROM_PUBLISHED", "DOCUMENTED_DISCREPANCY", "NBC2020_AS_QUOTED"}
        keys = [k for k in v._TABLE if k.startswith(NEW_PREFIXES)]
        self.assertGreaterEqual(len(keys), 190)
        for k in keys:
            self.assertIn(v.get(k).meaning.split(":")[0], known, k)

    def test_sources_are_the_expected_ids(self):
        want = {"lak2023": "L122", "kim2017": "L123", "kavyashree2022": "L124", "xue2023": "L125", "kamgar2017": "L126", "shayanfar2020": "L127", "kamgar2019": "L128"}
        for k in v._TABLE:
            p = k.split(".")[0]
            if p in want:
                self.assertEqual(v.get(k).source, want[p], k)


if __name__ == "__main__":
    unittest.main()
