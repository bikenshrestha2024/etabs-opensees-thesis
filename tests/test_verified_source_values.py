"""verified_source_values: units, source resolution, consumers and EN 1992-1-1:2023 formulas. [REF docs/source/components/sections/verified_source_values.py.md]"""
import csv
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history import steel02_carreno_reference as car  # noqa: E402
from components.sections import concrete_grade as cg  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class VerifiedValuesTests(unittest.TestCase):
    def test_report_and_journal_parameter_sources_are_distinct(self):
        # Assert source metadata, not numerical calibration of the project.
        for prefix, expected in (("peer2015_12.", "L006"),
                                 ("peer_b3.", "L006"),
                                 ("kolozvari2018.", "L043")):
            keys = vsv.keys(prefix)
            self.assertTrue(keys)
            for key in keys:
                self.assertEqual(vsv.get(key).source, expected, key)

    def test_indexed_keys_match_original_prefix_scan(self):
        import random

        rng = random.Random(1203)
        prefixes = ["", ".", "unknown.prefix", "\uffff", ("cao2024.", "ji2018."),
                    ("missing", ""), type("Prefix", (str,), {})("peer_b3.")]
        for key in vsv._TABLE:
            prefixes.extend((key, key[:rng.randrange(len(key) + 1)]))
        for prefix in prefixes:
            expected = sorted(k for k in vsv._TABLE if k.startswith(prefix))
            self.assertEqual(vsv.keys(prefix), expected)
        result = vsv.keys()
        result.clear()
        self.assertEqual(vsv.keys(), sorted(vsv._TABLE))
        for bad in (None, 42, ["x"]):
            with self.assertRaises(TypeError):
                vsv.keys(bad)

    def test_index_invalidation_after_registration(self):
        from unittest.mock import patch

        with patch.object(vsv, "_TABLE", dict(vsv._TABLE)), patch.object(vsv, "_SORTED_KEYS", ()):
            before = vsv.keys()
            key = "zz_fixture.register.value"
            vsv._add(key, 1.0, "1", "fixture", "fixture", "test only")
            self.assertEqual(vsv.keys(), sorted(before + [key]))
            self.assertEqual(vsv.keys("zz_fixture."), [key])
            self.assertEqual(vsv.value(key), 1.0)

    def test_every_value_has_canonical_unit_and_resolving_source(self):
        ids = {r["ID"] for r in csv.DictReader(open(ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv", encoding="utf-8"))}
        self.assertGreater(len(vsv.keys()), 100)
        for k in vsv.keys():
            v = vsv.get(k)
            self.assertIn(v.unit, set(vsv.CANONICAL.values()), k)
            self.assertIn(v.source, ids, k)
            self.assertTrue(v.locator and v.meaning, k)
            back = v.printed_value * (1000.0 if v.printed_unit == "GPa" else 1.0)
            if v.printed_unit not in ("GPa", "kN/(mm/s)^a"):
                self.assertTrue(math.isclose(vsv.convert(v.printed_value, v.printed_unit, v.unit), v.value, rel_tol=1e-12), k)
            else:
                self.assertTrue(math.isclose(back, v.value, rel_tol=1e-12), k)

    def test_unit_conversions(self):
        self.assertAlmostEqual(vsv.value("tbi.rebar.fye.A615_Gr60"), 482.633, places=2)
        self.assertAlmostEqual(vsv.value("tbi.rebar.fye.A706_Gr60"), 475.743, places=2)
        self.assertAlmostEqual(vsv.value("carreno.E", "kN/m2"), 202e6)
        self.assertAlmostEqual(vsv.value("akcelyan.tested.Kd_max", "kN/mm"), 438.0)
        self.assertAlmostEqual(vsv.value("peer_b3.steel.fyX"), 402.7248, places=3)
        self.assertAlmostEqual(vsv.damping_coefficient(700.0, "kN/(mm/s)^a", "kN/(m/s)^a", 0.3), 5560.3, places=1)
        self.assertAlmostEqual(vsv.damping_coefficient(5560.2976, "kN/(m/s)^a", "kN/(mm/s)^a", 0.3), 700.0, places=3)
        with self.assertRaises(ValueError):
            vsv.convert(1.0, "MPa", "kN/m")
        with self.assertRaises(KeyError):
            vsv.get("nope")

    def test_carreno_set_is_the_repo_module(self):
        for k, x in car.COMMON.items():
            self.assertEqual(x, vsv.carreno_steel02("A615")[k], k)
        self.assertEqual((vsv.value("carreno.fy_A615"), vsv.value("carreno.fy_A706")), (480.0, 476.0))
        self.assertEqual((vsv.value("carreno.b_A615"), vsv.value("carreno.b_A706")), (0.02, 0.012))

    def test_peer_b3_equals_catalog_cards(self):
        import json
        card = json.loads((ROOT / "Material_Catalog" / "PEER_Web_ESFI_Patch.json").read_text(encoding="utf-8"))
        w = vsv.peer_b3_wall_cards()
        for part, src in (("web_concrete", "wall_concrete"), ("steel_web", "wall_steel")):
            for k, x in w[part].items():
                self.assertTrue(math.isclose(x, card[src][k], rel_tol=1e-9), (part, k))
        self.assertEqual(w["fsam"], card["fsam"])
        self.assertEqual(w["rho"]["rouXw"], card["parameters"]["rho_x"])
        self.assertEqual(w["CoR"], card["parameters"]["CoR"])
        self.assertAlmostEqual(w["confined_concrete"]["fpcc"] / w["web_concrete"]["fpcc"], 1.295, places=3)
        self.assertAlmostEqual(w["confined_concrete"]["epcc"] / w["web_concrete"]["epcc"], 2.477, places=2)

    def test_en2023_formulas_and_grade_module(self):
        for grade in ("M30", "M35", "M40", "M45"):
            p = cg.grade_properties(grade)
            fck = p["fc_cylinder_mpa"]
            fcm = fck + 8.0
            self.assertTrue(math.isclose(p["eps_c1_en1992_2023_not_applied"], min(0.7 * fcm ** (1 / 3), 2.8) / 1000, rel_tol=1e-12))
            self.assertTrue(math.isclose(p["eps_cu1_en1992_2023_not_applied"], min(2.8 + 14 * (1 - fcm / 108) ** 4, 3.5) / 1000, rel_tol=1e-12))
            self.assertTrue(math.isclose(p["Ecm_en1992_2023_kE9500_not_applied"], 9500 * fcm ** (1 / 3), rel_tol=1e-12))
            self.assertTrue(math.isclose(p["fctm_en1992_2023_mpa_not_applied"], 0.3 * fck ** (2 / 3), rel_tol=1e-12))
            self.assertEqual(p["fctm_mpa"], p["fctm_en1992_2023_mpa_not_applied"])
        self.assertAlmostEqual(vsv.en2023_fctm(60.0), 1.1 * 60.0 ** (1 / 3))
        self.assertAlmostEqual(vsv.en2023_fctm(50.0) / (1.1 * 50.0 ** (1 / 3)), 1.0, delta=0.01)
        with self.assertRaises(ValueError):
            vsv.en2023_ecm(24.0, kE=4000.0)

    def test_tbi_values(self):
        self.assertEqual(vsv.tbi_effective_stiffness("wall", "flexural"), 0.35)
        self.assertEqual(vsv.tbi_effective_stiffness("wall", "shear"), 0.2)
        self.assertEqual(vsv.tbi_effective_stiffness("beam", "flexural"), 0.3)
        self.assertEqual(vsv.tbi_effective_stiffness("column", "flexural", "service"), 0.7)
        self.assertAlmostEqual(vsv.tbi_expected_concrete_mpa(24.0), 31.2)
        self.assertEqual(vsv.value("tbi.limit.drift.transient"), 0.045)
        self.assertNotIn("tbi.rebar.fye.Fe500", vsv.keys())

    def test_element_defaults_and_consumers(self):
        self.assertEqual((vsv.value("element3d.CoR_default"), vsv.value("element3d.ThickMod_default"), vsv.value("element3d.Poisson_default")), (0.4, 0.63, 0.25))
        self.assertAlmostEqual(vsv.value("element3d.ThickMod_default") ** 3, vsv.value("tbi.stiff.wall_out_of_plane.nonlinear.flexural"), places=3)
        self.assertNotEqual(vsv.value("element3d.Poisson_default"), vsv.value("peer_b3.fsam.nu"))
        src = (ROOT / "components" / "sections" / "wall_adapters.py").read_text(encoding="utf-8")
        self.assertIn("element3d.ThickMod_default", src)
        self.assertNotIn("'-ThickMod',.63", src)

    def test_kolozvari2019_wall_values(self):
        self.assertEqual((vsv.value("kolozvari2019.fsam.eta_slender"), vsv.value("kolozvari2019.fsam.alpha_slender")), (1.0, 0.01))
        self.assertEqual((vsv.value("kolozvari2019.fsam.eta_squat"), vsv.value("kolozvari2019.fsam.alpha_squat")), (0.35, 0.001))
        w = vsv.peer_b3_wall_cards()
        self.assertAlmostEqual(vsv.kolozvari2019_ft_mpa(-w["web_concrete"]["fpcc"]), w["web_concrete"]["ft"], places=4)
        self.assertNotEqual(vsv.value("kolozvari2019.fsam.eta_slender"), w["fsam"]["nu"])  # documented source difference, see register W05
        self.assertNotEqual(vsv.value("kolozvari2019.steel.a2_default"), w["steel_web"]["cR2"])  # documented, see register W04
        rows = list(csv.DictReader(open(ROOT / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv", encoding="utf-8")))
        diff = {r["Key"] for r in rows if r["Check"] == "DIFFERS_DOCUMENTED"}
        self.assertTrue({"kolozvari2019.fsam.eta_slender", "kolozvari2019.steel.a2_default"} <= diff)

    def test_journal_wall_calibration_stays_separate_from_peer_appendix(self):
        keys = {
            "kolozvari2015ii.fsam.eta": 1.0,
            "kolozvari2015ii.fsam.RW_A15_P10_S78.alpha": 0.005,
            "kolozvari2015ii.steel.a2": 0.15,
        }
        for key, number in keys.items():
            self.assertEqual(vsv.get(key).source, "L107")
            self.assertEqual(vsv.value(key), number)
        with (ROOT / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv").open(encoding="utf-8") as stream:
            flags = {r["Key"]: r["Check"] for r in csv.DictReader(stream)}
        self.assertEqual({flags[key] for key in keys}, {"DIFFERS_DOCUMENTED"})
        self.assertEqual(vsv.peer_b3_wall_cards()["fsam"], {"nu": 0.8, "alpha": 0.01})

    def test_yang_limit_is_not_a_baseline(self):
        self.assertEqual(vsv.value("yang.damping_coeff_limit"), 700.0)
        self.assertLess(vsv.value("yang.damping_coeff_optimised_a"), vsv.value("yang.damping_coeff_limit"))
        self.assertEqual(vsv.value("akcelyan.tested.alpha"), 0.38)

    def test_register_is_current_and_has_no_mismatch(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_verified_values_register.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "UP_TO_DATE", r.stdout + r.stderr)
        rows = list(csv.DictReader(open(ROOT / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv", encoding="utf-8")))
        self.assertFalse([x["Key"] for x in rows if x["Check"] == "MISMATCH"])
        self.assertGreater(sum(x["Check"] == "MATCH" for x in rows), 25)

    def test_register_cites_exact_printed_and_pdf_pages(self):
        path = ROOT / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv"
        with path.open(newline="", encoding="utf-8") as stream:
            rows = {row["Key"]: row for row in csv.DictReader(stream)}
        lak = rows["lak2023.table2.test_nonlinear.C"]
        self.assertEqual((lak["Printed_value"], lak["Printed_unit"]), ("30.0", "kN/(mm/s)^a"))
        self.assertEqual((lak["Cited_pages"], lak["PDF_pages"]), ("1078", "14"))
        self.assertEqual(lak["DOI"], "10.1007/s11803-023-2209-5")
        self.assertIn("Lak", lak["Source_authors"])
        self.assertIn("full-scale dynamic testing", lak["Source_title"])
        self.assertIn("Table 2", lak["Locator"])

        peer = rows["peer_b3.fsam.nu"]
        self.assertEqual(peer["DOI"], "")
        self.assertEqual(peer["Source_URL"], "https://peer.berkeley.edu/publications/2015-12")
        self.assertEqual((peer["Cited_pages"], peer["PDF_pages"]), ("91", "104"))
        self.assertIn("material_source_sets.py", peer["Runtime_module_paths"])
        self.assertIn("FSAM material tags", peer["Rechecked_locator"])

        increment = rows["kolozvari2023.conv.increment_in"]
        self.assertEqual((increment["Cited_pages"], increment["PDF_pages"]), ("5", "5"))
        self.assertEqual(increment["Rechecked_source_unit"], "in")
        self.assertIn("0.254 mm", increment["Recheck_note"])
        self.assertEqual(increment["Printed_unit"], "in")
        self.assertAlmostEqual(vsv.value("kolozvari2023.conv.increment_in", "mm"), 0.254)
        self.assertEqual(vsv.value("rezapour2026.table7.Kobe1995.distance_km", "km"), 25.4)
        self.assertEqual(vsv.value("rezapour2026.table7.Kobe1995.distance_km", "m"), 25400)
        self.assertEqual(vsv.value("naseri2024.records.distance_min_km", "m"), 15000)
        self.assertEqual(vsv.value("naseri2024.records.distance_max_km", "m"), 40000)


if __name__ == "__main__":
    unittest.main()


class PrimaryConcreteModelTests(unittest.TestCase):
    def test_scott_modified_kent_park(self):
        K = vsv.scott1982_K(30.0, 0.01, 400.0)
        self.assertAlmostEqual(K, 1.1333333, places=6)
        Z = vsv.scott1982_Z(30.0, 0.01, 300.0, 100.0, K)
        self.assertAlmostEqual(Z, 0.5 / ((3 + 0.29 * 30) / (145 * 30 - 1000) + 0.75 * 0.01 * 3 ** 0.5 - 0.002 * K), places=9)
        self.assertGreater(Z, 0)

    def test_saatcioglu_matches_mander_peak_strain_form(self):
        from components.sections import mander_confinement as mc
        fco, fle = 24.0, 2.0
        fcc = vsv.saatcioglu1992_fcc(fco, fle)
        k1 = 6.7 * fle ** -0.17
        self.assertAlmostEqual(fcc, fco + k1 * fle, places=9)
        K = k1 * fle / fco
        self.assertAlmostEqual(mc.confined_peak_strain(0.002, fco, fcc), 0.002 * (1 + 5 * K), places=12)

    def test_popovics_and_karthik(self):
        self.assertAlmostEqual(vsv.popovics1973_n(27.58), 0.4e-3 * 4000.0 + 1.0, delta=2e-3)  # 4000 psi
        self.assertAlmostEqual(vsv.popovics1973_eps0(27.58), 2.7e-4 * 4000.0 ** 0.25, delta=1e-6)
        self.assertAlmostEqual(vsv.karthik2011_eps_co(24.0), 0.0015 + 24.0 / 70000.0)
        self.assertAlmostEqual(vsv.karthik2011_ft_mpa(24.0), 0.625 * 24.0 ** 0.5)

    def test_residual_read_from_module_and_agrees_between_papers(self):
        self.assertEqual(vsv.value("scott1982.residual_over_Kfc"), vsv.value("saatcioglu1992.residual_over_fcc"))
        from components.sections import column_confinement_option as cco
        self.assertEqual(cco.ASSUMPTIONS["eps_co"], vsv.value("scott1982.peak_strain_coeff"))

    def test_chen_moehle_effective_width(self):
        self.assertAlmostEqual(vsv.chen_moehle2024_effective_width(0.61, 8.84), 2 * 0.61 + 8.84 / 3.0)
        self.assertEqual(vsv.value("chen_moehle2024.beta_min_posttensioned"), 0.5)

    def test_new_documented_differences_in_register(self):
        rows = list(csv.DictReader(open(ROOT / "LITERATURE" / "Components" / "VERIFIED_SOURCE_VALUES.csv", encoding="utf-8")))
        diff = {r["Key"] for r in rows if r["Check"] == "DIFFERS_DOCUMENTED"}
        self.assertTrue({"karthik2011.eps_co_base", "karthik2011.ft_coeff"} <= diff)


class Mander1988PrimaryTests(unittest.TestCase):
    def test_closed_form_uses_paper_coefficients(self):
        from components.sections import mander_confinement as mc
        c1, c2, c3 = (vsv.value("mander1988.fcc_c%d" % i) for i in (1, 2, 3))
        for r in (0.0, 0.05, 0.2):
            self.assertAlmostEqual(mc.confined_peak_strength(1.0, r), c2 * (1 + c3 * r) ** 0.5 - 2 * r - c1, places=12)
        self.assertEqual(vsv.value("mander1988.peak_strain_factor"), 5.0)

    def test_energy_balance_constants(self):
        self.assertEqual(vsv.value("mander1988.Usf_MJ_per_m3"), 110.0)
        self.assertEqual(vsv.value("mander1988.Uco_coeff_MJ_per_m3"), 0.017)

    def test_paper_example_rectangular_chart_vs_closed_form(self):
        from components.sections import mander_confinement as mc
        fcc_small = mc.confined_peak_strength(30.0, 2.7)
        self.assertLess(fcc_small, 49.5)  # paper chart value 49.5 MPa; closed form at the smaller pressure is conservative
        self.assertGreater(fcc_small, 0.9 * 45.0)
