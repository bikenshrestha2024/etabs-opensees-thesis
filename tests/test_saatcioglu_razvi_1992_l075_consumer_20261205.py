"""L075 Saatcioglu and Razvi 1992, J. Struct. Eng. 118(6) 1590-1607: confined-concrete envelope points reading the register.
[REF docs/source/components/sections/mander_confinement.py.md]
[REF L075 doi:10.1061/(ASCE)0733-9445(1992)118:6(1590) Eqs. 4, 5, 12-14, Fig. 7]
Expected numbers are hand arithmetic from the printed equations. The function is not applied to any section; the column core residual is unchanged."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import column_confinement_option as cco  # noqa: E402
from components.sections import mander_confinement as mc  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class SaatciogluRazvi(unittest.TestCase):
    def test_hand_values(self):
        fco, fle = 30.0, 3.0
        k1 = 6.7 * fle ** -0.17                      # 5.5589
        fcc = fco + k1 * fle                         # 46.677
        env = mc.saatcioglu_razvi_envelope(fco, fle, 0.002)
        self.assertAlmostEqual(env["fcc"], fcc, places=9)
        self.assertAlmostEqual(env["fcc"], 46.677, places=2)
        self.assertAlmostEqual(env["K"], k1 * fle / fco, places=12)
        self.assertAlmostEqual(env["eps1"], 0.002 * (1.0 + 5.0 * k1 * fle / fco), places=12)   # 0.007559
        self.assertAlmostEqual(env["residual_stress"], 0.2 * fcc, places=9)
        self.assertIsNone(env["eps85"])

    def test_eps85_with_a_stated_ratio(self):
        env = mc.saatcioglu_razvi_envelope(30.0, 3.0, 0.002, volumetric_ratio=0.01)
        self.assertAlmostEqual(env["eps85"], 260.0 * 0.01 * env["eps1"] + 0.0038, places=12)

    def test_zero_confinement_limit_is_rejected_not_silently_unconfined(self):
        with self.assertRaises(ValueError):
            mc.saatcioglu_razvi_envelope(30.0, 0.0)

    def test_matches_register_accessor_and_reads_keys(self):
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            env = mc.saatcioglu_razvi_envelope(25.0, 2.0, 0.002, 0.02)
        self.assertEqual(env["fcc"], vsv.saatcioglu1992_fcc(25.0, 2.0))
        for key in ("saatcioglu1992.k1_coeff", "saatcioglu1992.k1_exponent", "saatcioglu1992.peak_strain_factor",
                    "saatcioglu1992.residual_over_fcc", "saatcioglu1992.eps85_rho_coeff", "saatcioglu1992.eps085_slow"):
            self.assertIn(key, seen)

    def test_column_core_residual_default_is_unchanged(self):
        # the project column core still uses the Scott 1982 residual, not this paper's 0.2 f'cc
        src = (ROOT / "components" / "sections" / "column_confinement_option.py").read_text(encoding="utf-8")
        self.assertIn('scott1982.residual_over_Kfc', src)
        self.assertNotIn("saatcioglu_razvi_envelope", src)
        self.assertTrue(hasattr(cco, "ASSUMPTIONS"))


if __name__ == "__main__":
    unittest.main()
