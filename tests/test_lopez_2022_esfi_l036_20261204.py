"""Lopez, Massone and Kolozvari 2022, Eng. Struct. 252, 113590 (L036): hand-derivable checks of the printed equation, tables and counts.
[REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]
[REF L036 doi:10.1016/j.engstruct.2021.113590 Secs. 2-5, Tables 1-4, Figs. 1, 3]
Registry values and definitions only; the E-SFI calibration is reference material, no model behaviour is changed and no NLTHA or native acceptance is implied."""
import math
import re
import statistics as st
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import lopez_2022_esfi_validation as L  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

P = "lopez2022."
CLASSES = ("DIRECT_PUBLISHED: ", "CODE_SPECIFIED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")


def v(key, unit=None):
    return vsv.value(P + key, unit)


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(P)
        self.assertEqual(len(ks), 311)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L036", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)

    def test_discrepancy_keys_and_aci_keys_carry_their_class(self):
        self.assertEqual(len(vsv.keys(P + "discrepancy.")), 5)
        for k in vsv.keys(P + "discrepancy."):
            self.assertTrue(vsv.get(k).meaning.startswith("DOCUMENTED_DISCREPANCY: "), k)
        for k in vsv.keys(P + "aci318."):
            self.assertTrue(vsv.get(k).meaning.startswith("CODE_SPECIFIED: "), k)

    def test_unit_conversion_and_no_collision_with_other_wall_sources(self):
        self.assertAlmostEqual(v("table2.rw2.hw"), 3.66)            # 3660 mm in m
        self.assertAlmostEqual(v("table2.rw2.hw", "mm"), 3660.0)
        self.assertAlmostEqual(v("steel.E0"), 200000.0)
        self.assertTrue(all(vsv.get(k).source == "L094" for k in vsv.keys("kolozvari2019.")))
        self.assertTrue(all(vsv.get(k).source == "L007" for k in vsv.keys("kolozvari2023.")))

    def test_table_key_counts(self):
        # Table 2: 10 specimens x 10 columns; Table 3: 10 x 10 less 5 dashes in the confined columns x 2 (fc_conf, ec_conf) of 5 walls = 90; Table 4: 40 + 8
        self.assertEqual(len(vsv.keys(P + "table2.")), 100)
        self.assertEqual(len(vsv.keys(P + "table3.")), 90)
        self.assertEqual(len(vsv.keys(P + "table4.")), 48)
        for s in L.SPECIMENS[5:]:
            self.assertNotIn("fc_confined", L.specimen(s))
        for s in L.SPECIMENS[:5]:
            self.assertIn("fc_confined", L.specimen(s))


class ModelParametersAsPrinted(unittest.TestCase):
    def test_wall_model_parameters(self):
        self.assertEqual((v("fsam.eta"), v("fsam.alpha_flexure_medium"), v("fsam.alpha_shear_controlled")), (0.35, 0.005, 0.0001))
        self.assertEqual((v("steel.R0"), v("steel.a1"), v("steel.a2"), v("steel.a2_RW2"), v("steel.E0")), (20.0, 18.5, 0.15, 0.0015, 200000.0))
        self.assertEqual((v("esfi.c"), v("fsam.Gc_over_Ec"), v("concrete.et"), v("concrete.rt")), (0.4, 0.4, 0.00008, 1.2))

    def test_dof_count_is_derived_from_nodes_times_dof(self):
        self.assertEqual(v("esfi.nodes") * v("esfi.dof_per_node"), v("esfi.dof_per_element"))
        self.assertEqual(v("derived.esfi_dof_per_element"), 6.0)

    def test_mesh_counts(self):
        self.assertEqual(L.discretisation("rw2"), (8, 8))
        for s in L.SPECIMENS[1:]:
            self.assertEqual(L.discretisation(s), (6, 6), s)
        self.assertEqual((v("mesh.database_elements"), v("mesh.database_fibres")), (8.0, 8.0))
        with self.assertRaises(KeyError):
            L.discretisation("RW2")

    def test_steel_card_rw2_has_the_other_a2(self):
        self.assertEqual(L.steel_card("rw2")["a2"], 0.0015)
        self.assertEqual(L.steel_card("sw_t2_s3_4")["a2"], 0.15)
        c = L.steel_card("rw_a15_p10_s78")
        self.assertEqual((c["fy_boundary"], c["b_boundary"], c["fyh_web"], c["b_web"], c["R0"], c["a1"]), (476.0, 0.010, 443.0, 0.020, 20.0, 18.5))

    def test_dowel_alpha_follows_wall_class(self):
        # classes of Sec. 1: M/(V lw) < 1.5 shear, > 2.5 flexure, between medium; the paper's alpha rule needs only shear against the rest
        self.assertEqual([L.wall_class(x) for x in (0.44, 1.49, 1.5, 2.0, 2.5, 3.0)], ["shear", "shear", "medium", "medium", "medium", "flexure"])
        self.assertEqual([L.dowel_alpha(x) for x in (0.44, 0.63, 1.15)], [0.0001] * 3)
        self.assertEqual([L.dowel_alpha(x) for x in (1.5, 2.0, 3.0)], [0.005] * 3)
        for s in L.SPECIMENS:   # every ten-specimen M/(V lw) of Table 2 gets the alpha implied by its printed class
            m = v(f"table2.{s}.m_over_vlw")
            self.assertEqual(L.dowel_alpha(m), 0.0001 if m < 1.5 else 0.005, s)

    def test_hinge_length_rules(self):
        # RW2: lw 1.22 m, M/(V lw) 3.0 -> 0.5 lw = 0.61 m; SW-T2-S3-4: tw 0.12 m, M/(V lw) 0.63 -> 2 tw = 0.24 m; boundary M/(V lw) = 1.0 -> 2 tw
        self.assertAlmostEqual(L.plastic_hinge_length_m(1.22, 0.102, 3.0), 0.61)
        self.assertAlmostEqual(L.plastic_hinge_length_m(1.5, 0.12, 0.63), 0.24)
        self.assertAlmostEqual(L.plastic_hinge_length_m(1.5, 0.12, 1.0), 0.24)
        self.assertAlmostEqual(L.plastic_hinge_length_m(1.22, 0.152, 1.5), 0.61)

    def test_horizontal_strain_equation_by_hand(self):
        rho, g = 0.0033, 0.01
        expected = 0.55 * 1.0033 ** -60 * (1.0 - 3.0 ** -8.0) * 0.01
        self.assertAlmostEqual(L.horizontal_normal_strain(rho, g), expected, places=12)
        self.assertAlmostEqual(L.horizontal_normal_strain(rho, g), 0.0045, delta=0.0001)   # 0.55 x 0.8208 x 0.99985 x 0.01 = 4.51e-3
        # limits: zero at zero shear strain; the saturating term goes to 1 (eps_x -> 0.55 (1+rho)^-60 |gamma|); even in gamma
        self.assertEqual(L.horizontal_normal_strain(rho, 0.0), 0.0)
        big = L.horizontal_normal_strain(rho, 0.05)
        self.assertAlmostEqual(big, 0.55 * 1.0033 ** -60 * 0.05, places=12)
        self.assertEqual(L.horizontal_normal_strain(rho, -g), L.horizontal_normal_strain(rho, g))
        # no horizontal steel: eps_x = 0.55 |gamma| once saturated
        self.assertAlmostEqual(L.horizontal_normal_strain(0.0, 0.05), 0.55 * 0.05)
        with self.assertRaises(ValueError):
            L.horizontal_normal_strain(0.33, g)   # percent, not a ratio

    def test_tension_strength_matches_table3_within_rounding(self):
        for s in L.SPECIMENS:
            d = L.specimen(s)
            self.assertAlmostEqual(L.concrete_tension_strength_mpa(d["fc_unconfined"]), d["ft"], delta=0.0101, msg=s)   # printed ft to two decimals, f'c printed to one


class TablesAgainstThemselves(unittest.TestCase):
    def test_table4_average_and_cov_reproduce_the_printed_rows(self):
        for m in L.TABLE4_METRICS:
            col = L.table4_column(m)
            mean = st.mean(col)
            self.assertAlmostEqual(mean, v(f"table4.average.{m}"), delta=0.005 + 1e-9, msg=m)
            self.assertAlmostEqual(st.stdev(col) / mean, v(f"table4.cov.{m}"), delta=0.005 + 1e-9, msg=m)   # sample standard deviation

    def test_table2_m_over_vlw_is_height_over_length_for_the_cantilevers(self):
        # single curvature: M/(V lw) = hw/lw (hw measured to the load point): RW2 3660/1220 = 3.0; SW-T2 950/1500 = 0.633
        for s in L.SPECIMENS[:8]:
            hw, lw, m = v(f"table2.{s}.hw"), v(f"table2.{s}.lw"), v(f"table2.{s}.m_over_vlw")
            self.assertAlmostEqual(hw / lw, m, delta=0.011, msg=s)
        # the two double-curvature walls: clear span 1220 / lw 1370 = 0.89, printed 0.44 = half of it
        for s in L.SPECIMENS[8:]:
            self.assertAlmostEqual(0.5 * v(f"table2.{s}.hw") / v(f"table2.{s}.lw"), v(f"table2.{s}.m_over_vlw"), delta=0.006, msg=s)

    def test_vmax_over_vn_column_reproduced_from_the_aci_expression(self):
        # Vmax/Vn = [Vmax/(Acw sqrt(f'c))] / [Vn/(Acw sqrt(f'c))]; Vn from Eq. 18.10.4.1 with rho_t = rho_h,web, fyt = fyh,web, f'c unconfined (Acv = Acw assumed)
        for s in L.SPECIMENS:
            d = L.specimen(s)
            q = L.aci318_19_shear_stress_ratio(d["hw"] / d["lw"], d["rho_h_web_pct"] / 100.0, d["fyh_web"], d["fc_unconfined"])
            self.assertAlmostEqual(d["vmax_over_acw_sqrt_fc"] / q, d["vmax_over_vn"], delta=0.02, msg=s)

    def test_squat_walls_hit_the_083_cap(self):
        for s in ("sw_t2_s3_4", "sw_t4_s1_6", "sw_t6_s1_8"):
            d = L.specimen(s)
            self.assertEqual(L.aci318_19_shear_stress_ratio(d["hw"] / d["lw"], d["rho_h_web_pct"] / 100, d["fyh_web"], d["fc_unconfined"]), 0.83, s)

    def test_alpha_c_interpolation(self):
        self.assertEqual(L.aci318_19_alpha_c(1.0), 0.25)
        self.assertEqual(L.aci318_19_alpha_c(2.5), 0.17)
        self.assertAlmostEqual(L.aci318_19_alpha_c(1.75), 0.21)    # midpoint of 0.25 and 0.17

    def test_database_statistics_are_internally_ordered(self):
        self.assertLess(v("database.vratio_min"), v("database.vratio_mean") - 2 * 0.0)  # trivial ordering
        self.assertLess(v("database.vratio_mean"), v("database.vratio_max"))
        self.assertLess(v("database.vratio_cov"), v("database.aci318_cov"))             # the E-SFI scatter is smaller, as the paper states
        self.assertAlmostEqual(v("database.cantilever_pct") + v("database.double_curvature_pct"), 100.0)
        self.assertAlmostEqual(v("database.rectangular_pct") + v("database.enlarged_pct"), 100.0)
        self.assertLess(v("sensitivity.var_boundary_fc_shape_bc_pct"), v("sensitivity.var_web_shear_aspect_pct"))
        self.assertLess(v("sensitivity.var_web_shear_aspect_pct"), v("sensitivity.var_axial_pct"))


class CrossChecksAgainstOtherRegisteredPapers(unittest.TestCase):
    def test_rw_a15_p10_s78_agrees_with_peer_and_kolozvari2018_up_to_rounding(self):
        s = "rw_a15_p10_s78"
        self.assertAlmostEqual(v(f"table2.{s}.hw", "m"), vsv.value("kolozvari2018.RW_A15_P10_S78.H"), delta=0.0011)
        self.assertAlmostEqual(v(f"table2.{s}.lw", "m"), vsv.value("kolozvari2018.RW_A15_P10_S78.L"), delta=0.0011)
        self.assertAlmostEqual(v(f"table2.{s}.tw", "m"), vsv.value("kolozvari2018.RW_A15_P10_S78.t"), delta=0.0011)
        self.assertAlmostEqual(v(f"table2.{s}.rho_h_web_pct") / 100.0, vsv.value("kolozvari2018.RW_A15_P10_S78.rho_h"), delta=0.0001)
        self.assertAlmostEqual(v(f"table3.{s}.fc_unconfined"), vsv.value("peer_b3.concrete.fpc"), delta=0.05)
        self.assertAlmostEqual(v(f"table3.{s}.fc_confined"), -vsv.value("peer_b3.concrete.fpcc") if vsv.value("peer_b3.concrete.fpcc") < 0 else vsv.value("peer_b3.concrete.fpcc"), delta=0.1)
        self.assertAlmostEqual(abs(vsv.value("peer_b3.concrete.ec0")), v(f"table3.{s}.ec_unconfined"), delta=0.0001)
        self.assertAlmostEqual(v("concrete.et"), vsv.value("peer_b3.concrete.et"))
        self.assertAlmostEqual(v("concrete.rt"), 1.2)

    def test_e_sfi_values_that_differ_from_the_fsam_cards_are_flagged_not_merged(self):
        self.assertNotEqual(v("fsam.eta"), vsv.value("kolozvari2019.fsam.eta_slender"))
        self.assertNotEqual(v("fsam.eta"), vsv.value("peer_b3.fsam.nu"))
        self.assertEqual(v("fsam.eta"), vsv.value("kolozvari2019.fsam.eta_squat"))        # same number, different use (all walls here, squat only there)
        self.assertNotEqual(v("fsam.alpha_flexure_medium"), vsv.value("kolozvari2019.fsam.alpha_slender"))
        self.assertNotEqual(v("fsam.alpha_shear_controlled"), vsv.value("kolozvari2019.fsam.alpha_squat"))
        self.assertEqual(v("steel.a2"), vsv.value("kolozvari2019.steel.a2_default"))
        self.assertEqual(v("steel.a2_RW2"), vsv.value("kolozvari2019.steel.a2_RW2_TW2"))
        self.assertEqual(v("concrete.ft_coeff"), vsv.value("kolozvari2019.concrete.ft_coeff"))
        self.assertEqual(v("discrepancy.fsam_eta_vs_kolozvari2019_slender"), v("fsam.eta"))
        self.assertEqual(v("discrepancy.fsam_alpha_vs_kolozvari2019_squat"), v("fsam.alpha_shear_controlled"))
        self.assertEqual(v("discrepancy.fsam_alpha_vs_slender_cards"), v("fsam.alpha_flexure_medium"))

    def test_table1_axial_unit_discrepancy_is_a_fraction(self):
        self.assertEqual(v("discrepancy.table1_axial_unit"), v("database.axial_max_ratio"))
        self.assertTrue(all(v(f"table2.{s}.axial_ratio") <= v("database.axial_max_ratio") for s in L.SPECIMENS))


class NotAppliedToTheBuildingModel(unittest.TestCase):
    def test_no_production_module_imports_the_reference_module(self):
        pat = re.compile(r"lopez_2022_esfi_validation")
        offenders = []
        for p in (ROOT / "components").rglob("*.py"):
            if p.name == "lopez_2022_esfi_validation.py":
                continue
            if pat.search(p.read_text(encoding="utf-8", errors="ignore")):
                offenders.append(str(p.relative_to(ROOT)))
        self.assertEqual(offenders, [])
        self.assertTrue(L.APPLICABILITY.startswith("REFERENCE_ONLY"))


if __name__ == "__main__":
    unittest.main()
