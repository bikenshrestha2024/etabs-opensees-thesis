"""L061 Karthik and Mander 2011, J. Struct. Eng. 137(2) 270-273: Table 1 defaults as a register-reading comparison set.
[REF docs/source/components/sections/mander_confinement.py.md]
[REF L061 doi:10.1061/(ASCE)ST.1943-541X.0000294 Table 1]
Expected numbers are hand arithmetic from the printed Table 1 formulas. The function is not applied to any section; no default changes."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import mander_confinement as mc  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class KarthikTable1(unittest.TestCase):
    def test_unconfined_hand_values(self):
        p = mc.karthik_mander_core_parameters(28.0)
        self.assertAlmostEqual(p["eps_co"], 0.0015 + 28.0 / 70000.0, places=15)  # 0.0019
        self.assertEqual(p["eps_cc"], p["eps_co"])
        self.assertEqual(p["eps_cu"], 0.0036)
        self.assertEqual(p["f_cu_mpa"], 12.0)
        self.assertAlmostEqual(p["f_t_mpa"], 0.625 * math.sqrt(28.0), places=12)  # 3.3072

    def test_confined_hand_values(self):
        p = mc.karthik_mander_core_parameters(28.0, 1.5)
        self.assertAlmostEqual(p["eps_cc"], 0.0019 * 3.5, places=12)      # 0.00665
        self.assertAlmostEqual(p["eps_cu"], 5.0 * 0.00665, places=12)     # 0.03325
        self.assertAlmostEqual(p["f_cu_mpa"], 12.0 + 28.0 * 0.5, places=12)  # 26
        self.assertAlmostEqual(p["f_cc_mpa"], 42.0, places=12)

    def test_matches_the_register_accessors(self):
        for fc in (20.0, 24.0, 40.0):
            p = mc.karthik_mander_core_parameters(fc)
            self.assertEqual(p["eps_co"], vsv.karthik2011_eps_co(fc))
            self.assertEqual(p["f_t_mpa"], vsv.karthik2011_ft_mpa(fc))

    def test_reads_the_register_and_validates_input(self):
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            mc.karthik_mander_core_parameters(30.0, 1.2)
        for key in ("karthik2011.eps_co_base", "karthik2011.eps_co_fc_divisor", "karthik2011.eps_cc_factor", "karthik2011.eps_cu_over_eps_cc",
                    "karthik2011.fc1", "karthik2011.ft_coeff"):
            self.assertIn(key, seen)
        with self.assertRaises(ValueError):
            mc.karthik_mander_core_parameters(30.0, 0.9)
        with self.assertRaises(ValueError):
            mc.karthik_mander_core_parameters(0.0)

    def test_default_path_does_not_use_it(self):
        src = (ROOT / "components" / "sections" / "column_confinement_option.py").read_text(encoding="utf-8")
        self.assertNotIn("karthik_mander_core_parameters", src)


if __name__ == "__main__":
    unittest.main()
