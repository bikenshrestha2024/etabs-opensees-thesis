"""[REF AGENTS.md "Soil C primary NLTHA data invariants"; NBC105-2025 §7.5 (repo citation)]"""
import unittest
from tools import build_module_consistency_matrix as b

SHA = "a" * 64
MODAL = {"model_sha256": SHA, "seismic_mass_policy": "SOURCE_DISTRIBUTED", "gravity_profile": "SEISMIC_SOURCE", "limit_state": "ULS",
         "cumulative_UX_percent": 91.7, "selected_support_case_verification": {"selected_profile": "PHYSICAL_32"}}
MRSM = {"X_E0": {"model_sha256": SHA, "support_case": "PHYSICAL_32", "seismic_mass_policy": "SOURCE_DISTRIBUTED", "gravity_profile": "SEISMIC_SOURCE",
                 "limit_state": "ULS", "mass_participation_percent": 91.7, "reference_ESM_base_shear_kN": 100.0, "scaled_modal_base_shear_kN": 100.0}}
ESM = {"base_shear_kN": 100.0, "support_case": "PHYSICAL_32", "total_seismic_weight_kN": 1000.0}
GRAV = {"applied_vertical_load_kN": 1006.0, "equilibrium_error_percent": 0.0, "equilibrium_tolerance_percent": 0.5}


class Matrix(unittest.TestCase):
    def test_consistent(self):
        m = b.build_matrix(MODAL, MRSM, ESM, GRAV)
        self.assertEqual(m["flags"], [])
        self.assertTrue(any(r["status"] == "DIFFERENT_BY_DESIGN" for r in m["rows"]))

    def test_flags_hash_and_shear(self):
        bad = {"X_E0": dict(MRSM["X_E0"], model_sha256="b" * 64, scaled_modal_base_shear_kN=90.0)}
        m = b.build_matrix(MODAL, bad, ESM, GRAV)
        self.assertIn("model SHA-256", m["flags"])
        self.assertIn("MRSM scaled base shear = ESM", m["flags"])

    def test_missing_inputs_not_flagged(self):
        m = b.build_matrix(None, None, None, None)
        self.assertEqual(m["flags"], [])
        self.assertIn("# Cross-module", b.to_markdown(m))


if __name__ == "__main__":
    unittest.main()
