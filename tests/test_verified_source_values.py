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
    def test_every_value_has_canonical_unit_and_resolving_source(self):
        ids = {r["ID"] for r in csv.DictReader(open(ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv", encoding="utf-8"))}
        self.assertGreater(len(vsv.keys()), 100)
        for k in vsv.keys():
            v = vsv.get(k)
            self.assertIn(v.unit, ("MPa", "kN/m", "1", "kN/(mm/s)^a"), k)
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
        self.assertEqual(diff, {"kolozvari2019.fsam.eta_slender", "kolozvari2019.steel.a2_default"})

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


if __name__ == "__main__":
    unittest.main()
