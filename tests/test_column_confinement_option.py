"""Switchable confined column core: default unchanged, values match the literature register."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]

from components.sections import column_confinement_option as cco

try:  # real OpenSees is needed only for the end-to-end class
    import openseespy.opensees as ops
except Exception:  # pragma: no cover
    ops = None

COL = "RC_COLUMN_1100x1100_FIBER"
WIDE_COL = "RC_COLUMN_1250x1250_FIBER"
BEAM = "RC_BEAM_600x800_FIBER"


class ModeResolutionTests(unittest.TestCase):
    def test_bad_trial_column_layout_cannot_drive_the_consistent_core(self):
        from components.nonlinear_time_history.research_building_materials import validate_frame_detailing_trial
        from components.sections.definitions import RC_SECTION_CONFIG

        trial = dict(source="Test detailing trial", column_core=dict(
            mode=cco.MODE_CONSISTENT, core_model="Concrete04", ecu_coefficient=.6),
            sections={key: dict(cover_mm=40, tie_diameter_mm=16, bar_diameter_mm=32,
                                bars_along_y=5, bars_along_z=5) for key in RC_SECTION_CONFIG})
        self.assertEqual(validate_frame_detailing_trial(trial)["sections"][COL]["bars_along_y"], 5)
        trial["sections"][COL]["bars_along_z"] = 6
        with self.assertRaisesRegex(ValueError, "symmetric"):
            validate_frame_detailing_trial(trial)

    def test_default_is_unconfined(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(cco.ENV_MODE, None)
            self.assertEqual(cco.resolve_mode(), cco.MODE_UNCONFINED)

    def test_accepts_known_modes_case_insensitively_and_rejects_unknown(self):
        self.assertEqual(cco.resolve_mode("literature_code_minimum"), cco.MODE_LITERATURE)
        with self.assertRaises(ValueError):
            cco.resolve_mode("CONFINED")

    def test_ecu_coefficient_default_is_conservative_and_validated(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(cco.ENV_ECU_COEFFICIENT, None)
            self.assertEqual(cco.resolve_ecu_coefficient(), 0.6)
        self.assertEqual(cco.resolve_ecu_coefficient("1.4"), 1.4)
        with self.assertRaises(ValueError):
            cco.resolve_ecu_coefficient(1.0)

    def test_columns_only(self):
        self.assertTrue(cco.is_column_key(COL))
        self.assertFalse(cco.is_column_key(BEAM))


@unittest.skipIf(ops is None, "openseespy not installed")
class EndToEndMaterialAssignmentTests(unittest.TestCase):
    def _run(self, mode, basis="PUBLISHED_REFERENCE", overrides=None, coefficient="0.6", trial=None,
             wall_thickness=None):
        from components.nonlinear_time_history.research_building_materials import define_building_materials
        env = {cco.ENV_MODE: mode, cco.ENV_ECU_COEFFICIENT: coefficient,
               "OPENSEES_RESEARCH_MATERIAL_BASIS": basis}
        if trial is not None:
            env.update(OPENSEES_RESEARCH_FRAME_DETAILING_TRIAL=json.dumps(trial),
                       OPENSEES_COLUMN_CORE_MODEL="Concrete04")
        with mock.patch.dict(os.environ, env), tempfile.TemporaryDirectory() as folder:
            Path(folder, "OpenSees_Complete_Model_Data_V118.json").write_text("{}", encoding="utf-8")
            ops.wipe()
            ops.model("basic", "-ndm", 3, "-ndf", 6)
            shells = [] if wall_thickness is None else [
                {"category": "SHEAR WALL", "properties": {"property": "Trial wall", "thickness": wall_thickness}}
            ]
            return define_building_materials(ops, {"shells": shells}, folder, material_overrides=overrides)["report"]

    def test_default_keeps_the_unconfined_core_exactly(self):
        rep = self._run("UNCONFINED")
        col = rep["frame_sections"][COL]
        self.assertEqual(col["core_fcc_mpa"], col["cover_fc_mpa"])
        self.assertEqual((col["core_epsc0"], col["core_fpcu_mpa"], col["core_epsU"]), (-0.002, 0.0, -0.006))
        self.assertEqual(rep["column_core_confinement"]["status"], "UNCONFINED_LOWER_BOUND")
        self.assertEqual(rep["column_core_confinement"]["sections"], {})

    def test_literature_mode_matches_hand_values_at_24_mpa(self):
        rep = self._run("LITERATURE_CODE_MINIMUM", basis="M30_FE500_SENSITIVITY")
        col = rep["frame_sections"][COL]
        self.assertAlmostEqual(col["cover_fc_mpa"], 24.0)
        self.assertAlmostEqual(col["core_fcc_mpa"], 36.917, places=2)
        self.assertAlmostEqual(col["core_epsc0"], -0.007382, places=6)
        self.assertAlmostEqual(col["core_epsU"], -0.009471, places=6)  # 0.004 + 0.6 x (0.013118-0.004)/0.10 x 0.06 at eps_su 0.06
        self.assertAlmostEqual(col["core_fpcu_mpa"], 0.2 * col["core_fcc_mpa"], places=9)
        info = rep["column_core_confinement"]
        self.assertEqual(info["status"], "CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED")
        self.assertFalse(info["project_verified"])
        self.assertIn("Mander", info["law"])
        self.assertIn("9.3.1.1", info["justification"])
        self.assertIn("Annex A Cl. 4.3", info["justification"])
        self.assertTrue(any(source.startswith("L074 ") for source in rep["source_purity"]["components"][1]["literature_sources"]))

    def test_consistent_concrete04_omits_scott_residual_from_assignment_sources(self):
        with mock.patch.dict(os.environ, {cco.ENV_CORE_MODEL: cco.CORE_MODEL_CONCRETE04}):
            rep = self._run(cco.MODE_CONSISTENT, basis="PEER_2015_12_SINGLE_SOURCE")
        self.assertEqual(rep["frame_sections"][COL]["core_model"], "Concrete04")
        self.assertFalse(any(source.startswith("L074 ") for source in rep["source_purity"]["components"][1]["literature_sources"]))

    def test_only_column_cores_change_and_cover_beam_stay_unconfined(self):
        base = self._run("UNCONFINED")["frame_sections"]
        conf = self._run("LITERATURE_CODE_MINIMUM")["frame_sections"]
        self.assertEqual(base[BEAM], conf[BEAM])
        for key in (COL, "RC_COLUMN_1250x1250_FIBER"):
            self.assertGreater(conf[key]["core_fcc_mpa"], base[key]["core_fcc_mpa"])
            for cover_key in ("cover_fc_mpa", "cover_epsc0", "cover_fcu_mpa", "cover_epsU"):
                self.assertEqual(conf[key][cover_key], base[key][cover_key])

    def test_explicit_beam_confinement_matches_the_native_top_and_bottom_layout(self):
        from components.sections.definitions import RC_SECTION_CONFIG

        trial = dict(
            source="Trial six bars per top and bottom face",
            column_core=dict(mode=cco.MODE_CONSISTENT, core_model="Concrete04", ecu_coefficient=.6),
            beam_core=dict(hoop_spacing_mm=100., vertical_legs=6, horizontal_legs=2),
            sections={key: dict(cover_mm=40, tie_diameter_mm=16, bar_diameter_mm=32,
                                bars_along_y=5, bars_along_z=5) for key in RC_SECTION_CONFIG},
        )
        trial["sections"][BEAM].update(tie_diameter_mm=12, bars_along_y=6, bars_along_z=2)
        report = self._run(cco.MODE_CONSISTENT, trial=trial)
        beam = report["frame_sections"][BEAM]
        review = report["beam_core_confinement"]["sections"][BEAM]
        self.assertEqual(beam["core_model"], "Concrete04")
        self.assertEqual((beam["bars_along_y"], beam["bars_along_z"]), (6, 2))
        self.assertEqual(review["mander"]["bar_count"], 12)
        self.assertAlmostEqual(review["mander"]["clear_bar_gap_x_mm"], 60.8)
        self.assertAlmostEqual(review["mander"]["clear_bar_gap_y_mm"], 632.0)
        self.assertGreater(beam["core_fcc_mpa"], beam["cover_fc_mpa"])
        self.assertAlmostEqual(beam["core_Ec_mpa"], -2 * beam["cover_fc_mpa"] / beam["cover_epsc0"])
        self.assertEqual(beam["core_patch_boundary"], "HOOP_CENTRELINE")

        trial["sections"][BEAM].update(bars_along_y=2, bars_along_z=6)
        with self.assertRaisesRegex(ValueError, "engage"):
            self._run(cco.MODE_CONSISTENT, trial=trial)

    def test_larger_ecu_coefficient_gives_larger_ultimate_strain(self):
        low = self._run("LITERATURE_CODE_MINIMUM", coefficient="0.6")["frame_sections"][COL]["core_epsU"]
        high = self._run("LITERATURE_CODE_MINIMUM", coefficient="1.4")["frame_sections"][COL]["core_epsU"]
        self.assertLess(high, low)  # more negative = larger ultimate strain

    def test_explicit_crossties_follow_wide_column_perimeter_grid(self):
        from components.sections.definitions import RC_SECTION_CONFIG

        trial = dict(
            source="Proposed perimeter crossties",
            column_core=dict(mode=cco.MODE_CONSISTENT, core_model="Concrete04", ecu_coefficient=.6),
            sections={key: dict(cover_mm=40, tie_diameter_mm=16, bar_diameter_mm=32,
                                bars_along_y=5, bars_along_z=5) for key in RC_SECTION_CONFIG},
        )
        trial["sections"][WIDE_COL].update(bars_along_y=6, bars_along_z=6)
        prior = self._run(cco.MODE_CONSISTENT, trial=trial)
        trial["column_core"]["engage_perimeter_bars"] = True
        report = self._run(cco.MODE_CONSISTENT, trial=trial)
        prior_core = prior["column_core_confinement"]["sections"][WIDE_COL]
        core = report["column_core_confinement"]["sections"][WIDE_COL]
        self.assertEqual(prior_core["detailing"]["legs_x"], 5)
        self.assertEqual((core["detailing"]["legs_x"], core["detailing"]["legs_y"]), (6, 6))
        self.assertAlmostEqual(core["detailing"]["max_leg_spacing_mm"], 245.2)
        self.assertAlmostEqual(core["mander"]["rho_x"] / prior_core["mander"]["rho_x"], 6 / 5)
        cover_keys = ("cover_fc_mpa", "cover_epsc0", "cover_epsU")
        for key in cover_keys:
            self.assertEqual(report["frame_sections"][WIDE_COL][key], prior["frame_sections"][WIDE_COL][key])
        self.assertEqual(report["frame_sections"][BEAM], prior["frame_sections"][BEAM])
        self.assertFalse(report["column_core_confinement"]["project_verified"])

        trial["sections"][WIDE_COL].update(bars_along_y=4, bars_along_z=4)
        with self.assertRaisesRegex(ValueError, "300 mm"):
            self._run(cco.MODE_CONSISTENT, trial=trial)

    def test_wall_report_distinguishes_applied_overrides_from_layout_reference(self):
        report = self._run("UNCONFINED", wall_thickness=.6, overrides={
            "wall.rho_x": .0084, "wall.fyp_mpa": 415., "wall.fyn_mpa": 415.,
        })
        row, = report["wall_regions"]
        applied = row["reinforcement"]
        self.assertEqual(applied["fsam_rouX_horizontal"], .0084)
        self.assertEqual(applied["rho_x_source"], "EXPLICIT_RESEARCH_OVERRIDE")
        self.assertEqual(applied["rho_y_source"], "HISTORICAL_PROJECT_WEB_LAYOUT_TEMPLATE")
        self.assertEqual(applied["steel_yield_positive_mpa"], 415.)
        self.assertEqual(applied["steel_yield_negative_mpa"], 415.)
        self.assertAlmostEqual(row["reference_web_layout"]["rho_horizontal"], .005235987755982989)
        self.assertNotIn("steel_grade", applied)

    def test_explicit_user_override_wins_over_the_literature_core(self):
        rep = self._run("LITERATURE_CODE_MINIMUM", overrides={"frame.core_fcc_mpa": 40.0})
        self.assertEqual(rep["frame_sections"][COL]["core_fcc_mpa"], 40.0)

    def test_consistent_core_uses_final_cover_and_preserves_legacy_mode(self):
        rep = self._run("LITERATURE_CONSISTENT", basis="PEER_2015_12_SINGLE_SOURCE",
                        overrides={"frame.cover_fc_mpa": 40., "frame.cover_epsc0": -.0025})
        col=rep["frame_sections"][COL]
        info=rep["column_core_confinement"]["sections"][COL]
        self.assertEqual(col["core_patch_boundary"], "HOOP_CENTRELINE")
        self.assertEqual(info["unconfined_peak_strain_magnitude"], .0025)
        self.assertAlmostEqual(col["core_epsc0"], -.0025*(1+5*(col["core_fcc_mpa"]/40.-1)))
        self.assertEqual(info["final_core_inputs"]["core_fcc_mpa"], col["core_fcc_mpa"])
        legacy=self._run("LITERATURE_CODE_MINIMUM")["frame_sections"][COL]
        self.assertNotIn("core_patch_boundary",legacy)
        self.assertFalse(rep["column_core_confinement"]["project_verified"])

    def test_consistent_core_explicit_override_is_reported(self):
        rep=self._run("LITERATURE_CONSISTENT",overrides={"frame.core_fcc_mpa":40.})
        info=rep["column_core_confinement"]["sections"][COL]
        self.assertEqual(info["final_core_inputs"]["core_fcc_mpa"],40.)
        self.assertEqual(info["explicit_core_overrides"],{"frame.core_fcc_mpa":40.})

    def test_matched_unconfined_uses_same_geometry_and_cover_as_confined(self):
        overrides={"frame.cover_fc_mpa":40., "frame.cover_epsc0":-.0025}
        a=self._run("UNCONFINED_CONSISTENT",overrides=overrides)
        b=self._run("LITERATURE_CONSISTENT",overrides=overrides)
        col=a["frame_sections"][COL]
        for core,cover in (("core_fcc_mpa","cover_fc_mpa"),("core_epsc0","cover_epsc0"),
                           ("core_fpcu_mpa","cover_fcu_mpa"),("core_epsU","cover_epsU")):
            self.assertEqual(col[core],col[cover])
            self.assertEqual(col[cover],b["frame_sections"][COL][cover])
        self.assertEqual(col["core_patch_boundary"],b["frame_sections"][COL]["core_patch_boundary"])
        self.assertEqual(a["frame_sections"][BEAM],b["frame_sections"][BEAM])
        self.assertEqual(a["column_core_confinement"]["status"],"UNCONFINED_MATCHED_REFERENCE")
        with self.assertRaisesRegex(ValueError,"disallows independent core overrides"):
            self._run("UNCONFINED_CONSISTENT",overrides={"frame.core_fcc_mpa":40.})

    def test_section_templates_are_restored_after_the_call(self):
        import Define_Section_V109 as sections
        before = json.dumps(sections.RC_SECTION_CONFIG, sort_keys=True, default=str)
        self._run("LITERATURE_CODE_MINIMUM")
        self.assertEqual(json.dumps(sections.RC_SECTION_CONFIG, sort_keys=True, default=str), before)

    def test_role_overrides_emit_distinct_native_reinforcement_layouts(self):
        from collections import Counter
        from math import pi

        values = {
            "frame.rebar_fy_mpa": 400,
            "beam.rebar_fy_mpa": 301,
            "beam.bars_along_y": 4,
            "beam.bars_along_z": 2,
            "beam.bar_diameter_mm": 20,
            "beam.reference_section_area_mm2": 230400,
            "column.bars_along_z": 5,
            "column.bars_along_y": 4,
            "column.bar_diameter_mm": 12,
            "column.reference_section_area_mm2": 150000,
        }
        with mock.patch.object(ops, "fiber", wraps=ops.fiber) as command:
            sections = self._run("UNCONFINED", overrides=values)["frame_sections"]
        counts = Counter(call.args[-1] for call in command.call_args_list)
        self.assertEqual(sections[BEAM]["fy_rebar_mpa"], 301)
        self.assertEqual(sections[COL]["fy_rebar_mpa"], 400)
        self.assertEqual([counts[tag] for tag in (614, 624, 634)], [8, 14, 14])
        beam_fibers = [call.args for call in command.call_args_list if call.args[-1] == 614]
        self.assertEqual(len({fiber[0] for fiber in beam_fibers}), 4)
        self.assertEqual(len({fiber[1] for fiber in beam_fibers}), 2)
        beam_bar_area = beam_fibers[0][2]
        self.assertAlmostEqual(8 * beam_bar_area / (0.6 * 0.8), 8 * pi * 20**2 / (4 * 230400))
        with self.assertRaisesRegex(ValueError, "whole number"):
            self._run("UNCONFINED", overrides={"beam.bars_along_z": 4.5})
        with self.assertRaisesRegex(ValueError, "requires the reference bar diameter"):
            self._run("UNCONFINED", overrides={"beam.reference_section_area_mm2": 230400})


class RegisterConsistencyTests(unittest.TestCase):
    def test_register_values_equal_module_values(self):
        reg = json.loads((ROOT / "docs" / "validation" / "20261201_LITERATURE_CONFINEMENT_REGISTER.json").read_text(encoding="utf-8"))
        from components.sections.definitions import RC_SECTION_CONFIG
        for row in reg["columns"]:
            vals = cco.literature_core_values(RC_SECTION_CONFIG[row["section_key"]],
                                              fco_mpa=cco.ASSUMPTIONS["fco_cylinder_mpa"], fyh_mpa=500.0, ecu_coefficient=0.6)
            self.assertAlmostEqual(vals["core_fcc_mpa"], row["mander"]["fcc_mpa"], places=9)
            self.assertAlmostEqual(-vals["core_epsU"], row["mander"]["eps_cu_by_coefficient"]["0.6"], places=9)


class CasePairReportTests(unittest.TestCase):
    def test_committed_case_pair_report_is_current(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("case_pair", ROOT / "tools" / "build_column_confinement_case_pair.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        committed = json.loads((ROOT / "docs" / "validation" / "20261202_COLUMN_CONFINEMENT_CASE_PAIR.json").read_text(encoding="utf-8"))
        self.assertEqual(committed, json.loads(json.dumps(mod.build())))


if __name__ == "__main__":
    unittest.main()


def test_assumed_beam_hoops_follow_annex_a_minimum():
    import pytest
    from components.nonlinear_time_history.research_building_materials import code_minimum_beam_hoops
    from components.sections.definitions import RC_SECTION_CONFIG

    q = dict(RC_SECTION_CONFIG["RC_BEAM_600x800_FIBER"])
    q.update(bars_along_y=q["bars_per_side"], bars_along_z=q["bars_per_side"])
    hoops = code_minimum_beam_hoops(q)
    assert hoops == dict(hoop_spacing_mm=100., vertical_legs=q["bars_per_side"], horizontal_legs=q["bars_per_side"])
    with pytest.raises(ValueError, match="8 mm"):
        code_minimum_beam_hoops(dict(q, tie_diameter_mm=6))
