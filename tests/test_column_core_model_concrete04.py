"""Opt-in Concrete04 confined core keeps the cover's elastic stiffness; Concrete01 default is unchanged.

[REF Mander et al. (1988)] f'cc, eps_cc.  [REF OpenSees documentation: Concrete01, Concrete04]
Hand check: Concrete01 and Concrete04 both start at 2 f'c / eps_c0 unless Ec is given, so the
Concrete01 core tangent ratio to the cover is (fcc/fco) / (eps_cc/eps_co) = r / (1 + 5 (r - 1)).
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from components.sections import column_confinement_option as cco

try:
    import openseespy.opensees as ops
except Exception:  # pragma: no cover
    ops = None

COL = "RC_COLUMN_1100x1100_FIBER"


class ResolutionTests(unittest.TestCase):
    def test_default_and_case_insensitive(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(cco.ENV_CORE_MODEL, None)
            self.assertEqual(cco.resolve_core_model(), "Concrete01")
        self.assertEqual(cco.resolve_core_model("concrete04", mode=cco.MODE_LITERATURE), "Concrete04")

    def test_concrete04_without_confined_mode_is_refused(self):
        with self.assertRaises(ValueError):
            cco.resolve_core_model("Concrete04", mode=cco.MODE_UNCONFINED)

    def test_unknown_model_is_refused(self):
        with self.assertRaises(ValueError):
            cco.resolve_core_model("Concrete02")


class HandCalculationTests(unittest.TestCase):
    def test_concrete01_core_tangent_ratio_matches_closed_form(self):
        from Define_Section_V109 import RC_SECTION_CONFIG
        lit = cco.literature_core_values(RC_SECTION_CONFIG[COL], fco_mpa=24.0, fyh_mpa=500.0, ecu_coefficient=0.6)
        r = lit["mander"]["fcc_over_fco"]
        self.assertAlmostEqual(lit["initial_tangent_ratio_concrete01"], r / (1.0 + 5.0 * (r - 1.0)), places=12)
        self.assertLess(lit["initial_tangent_ratio_concrete01"], 0.5)   # the stiffness loss Concrete04 avoids
        self.assertAlmostEqual(lit["core_Ec_mpa"], 2.0 * 24.0 / 0.002, places=9)


@unittest.skipIf(ops is None, "openseespy not installed")
class EndToEndTests(unittest.TestCase):
    def _define(self, mode, core_model):
        from components.nonlinear_time_history.research_building_materials import define_building_materials
        env = {cco.ENV_MODE: mode, cco.ENV_CORE_MODEL: core_model, cco.ENV_ECU_COEFFICIENT: "0.6",
               "OPENSEES_RESEARCH_MATERIAL_BASIS": "PUBLISHED_REFERENCE"}
        with mock.patch.dict(os.environ, env), tempfile.TemporaryDirectory() as folder:
            Path(folder, "OpenSees_Complete_Model_Data_V118.json").write_text("{}", encoding="utf-8")
            ops.wipe()
            ops.model("basic", "-ndm", 3, "-ndf", 6)
            return define_building_materials(ops, {"shells": []}, folder)["report"]

    @staticmethod
    def _tangent(tag, strain):
        ops.testUniaxialMaterial(tag)
        ops.setStrain(strain)
        return ops.getTangent(), ops.getStress()

    def test_concrete04_core_keeps_cover_elastic_modulus_and_peaks_at_fcc(self):
        rep = self._define(cco.MODE_LITERATURE, "Concrete04")
        sec = rep["frame_sections"][COL]
        self.assertEqual(sec["core_model"], "Concrete04")
        tangent, _ = self._tangent(int(sec["core_tag"]), -1e-8)
        self.assertAlmostEqual(tangent / (2.0 * sec["cover_fc_mpa"] / 0.002 * 1000.0), 1.0, places=3)
        _, peak = self._tangent(int(sec["core_tag"]), sec["core_epsc0"])
        self.assertAlmostEqual(peak / (-sec["core_fcc_mpa"] * 1000.0), 1.0, places=3)
        _, beyond = self._tangent(int(sec["core_tag"]), sec["core_epsU"] * 1.2)
        self.assertEqual(beyond, 0.0)   # crushed beyond eps_cu, documented

    def test_consistent_concrete04_matches_actual_cover_tangent(self):
        rep=self._define(cco.MODE_CONSISTENT,"Concrete04")
        sec=rep["frame_sections"][COL]
        self.assertEqual(sec["core_patch_boundary"],"HOOP_CENTRELINE")
        self.assertEqual(sec["core_model"],"Concrete04")
        self.assertEqual(rep["column_core_confinement"]["core_model"],"Concrete04")
        tangent,_=self._tangent(int(sec["core_tag"]),-1e-8)
        cover_tangent=2.*sec["cover_fc_mpa"]/abs(sec["cover_epsc0"])*1000.
        self.assertAlmostEqual(tangent/cover_tangent,1.,places=3)
        self.assertEqual(rep["column_core_confinement"]["sections"][COL]["residual_strength_basis"],"NOT_USED_CONCRETE04")
        with self.assertRaises(ValueError):
            cco.resolve_core_model("Concrete04",mode=cco.MODE_UNCONFINED_CONSISTENT)

    def test_concrete01_default_core_is_softer_as_documented(self):
        rep = self._define(cco.MODE_LITERATURE, "Concrete01")
        sec = rep["frame_sections"][COL]
        self.assertNotIn("core_model", sec)
        tangent, _ = self._tangent(int(sec["core_tag"]), -1e-8)
        info = rep["column_core_confinement"]["sections"][COL]
        self.assertAlmostEqual(tangent / (2.0 * sec["cover_fc_mpa"] / 0.002 * 1000.0), info["initial_tangent_ratio_concrete01"], places=3)

    def test_unconfined_default_has_no_core_model(self):
        rep = self._define(cco.MODE_UNCONFINED, "Concrete01")
        self.assertIsNone(rep["column_core_confinement"]["core_model"])
        self.assertNotIn("core_model", rep["frame_sections"][COL])

    def test_concrete04_with_unconfined_mode_raises(self):
        with self.assertRaises(ValueError):
            self._define(cco.MODE_UNCONFINED, "Concrete04")


if __name__ == "__main__":
    unittest.main()
