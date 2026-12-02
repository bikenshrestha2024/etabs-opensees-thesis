"""Tests for tools/compute_concrete_parameter_sensitivities.py (C03, C08, C12 of the parameter register)."""
import json
import unittest
from pathlib import Path

from components.sections.column_confinement_option import ASSUMPTIONS, literature_core_values
from components.sections import definitions as defs
from tools import compute_concrete_parameter_sensitivities as tool

ROOT = Path(__file__).resolve().parents[1]
KEY = "RC_COLUMN_1100x1100_FIBER"


class SensitivityTests(unittest.TestCase):
    def test_default_hoop_strain_is_the_documented_design_value(self):
        self.assertEqual(ASSUMPTIONS["hoop_ultimate_strain"], 0.06)
        self.assertEqual(ASSUMPTIONS["hoop_ultimate_strain_sensitivity"], [0.05, 0.06, 0.10])
        self.assertEqual(ASSUMPTIONS["expected_strength_factor_peer_tbi"], 1.3)

    def test_eps_cu_term_is_linear_in_hoop_strain(self):
        cfg = defs.RC_SECTION_CONFIG[KEY]
        lo = abs(literature_core_values(cfg, fco_mpa=24.0, fyh_mpa=500.0, ecu_coefficient=0.6, hoop_ultimate_strain=0.05)["core_epsU"]) - 0.004
        hi = abs(literature_core_values(cfg, fco_mpa=24.0, fyh_mpa=500.0, ecu_coefficient=0.6, hoop_ultimate_strain=0.10)["core_epsU"]) - 0.004
        self.assertAlmostEqual(hi / lo, 2.0, places=9)
        default = abs(literature_core_values(cfg, fco_mpa=24.0, fyh_mpa=500.0, ecu_coefficient=0.6)["core_epsU"]) - 0.004
        self.assertAlmostEqual(default / lo, 1.2, places=9)

    def test_expected_strength_raises_confined_strength_not_the_ratio_trend(self):
        rows = [r for r in tool.expected_strength_table() if r["section"] == KEY and r["basis"] == "M30_BASELINE_24MPa"]
        nominal, expected = sorted(rows, key=lambda r: r["factor"])
        self.assertGreater(expected["fcc_mpa"], nominal["fcc_mpa"])
        self.assertAlmostEqual(expected["fco_mpa"] / nominal["fco_mpa"], 1.3, places=9)

    def test_wall_cases_are_assumptions_and_tighter_hoops_confine_more(self):
        w = tool.wall_boundary_table()
        by = {c["id"]: c for c in w["cases"]}
        self.assertGreater(by["W2"]["fcc_over_fco"], by["W1"]["fcc_over_fco"])
        self.assertAlmostEqual(w["building_wall_fco_mpa"], 36.0)
        self.assertAlmostEqual(w["peer_card"]["fcc_over_fco"], 10.479723 / 8.09)
        self.assertIn("ASSUMED", tool.markdown(tool.build()).upper())

    def test_stored_report_equals_fresh_run(self):
        stored = json.loads((ROOT / "docs" / "validation" / "20261202_CONCRETE_PARAMETER_SENSITIVITIES.json").read_text(encoding="utf-8"))
        fresh = json.loads(json.dumps(tool.build()))
        self.assertEqual(stored["hoop_strain"], fresh["hoop_strain"])
        self.assertEqual(stored["wall_boundary"], fresh["wall_boundary"])
        self.assertEqual([r["grade"] for r in stored["grade_table"]], ["M30", "M35", "M40", "M45"])
        for a, b in zip(stored["expected_strength_stiffness"], fresh["expected_strength_stiffness"]):
            self.assertAlmostEqual(a["ratio_first_yield"], b["ratio_first_yield"], places=6)


if __name__ == "__main__":
    unittest.main()
