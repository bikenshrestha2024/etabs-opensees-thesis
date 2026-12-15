"""The existing NBC settings UI must expose the ten canonical rule modules."""
import inspect
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from components.nbc105.dispatch import available_operations
from components.ui import nbc105_settings_panel
from components.nbc105 import clause_01_scope_definitions as part1


class NBCClauseGUIRouting(unittest.TestCase):
    def test_reference_viewer_exposes_canonical_calculator(self):
        source=inspect.getsource(nbc105_settings_panel.launch)
        self.assertIn("open_clause_calculator",source)
        self.assertIn("available_operations",source)
        self.assertIn("run_operation",source)
        self.assertIn("available_annex_operations",source)
        self.assertIn("run_annex_operation",source)
        self.assertIn("NBC clauses 1–10",source)
        self.assertEqual(set(available_operations()),set(range(1,11)))

    def test_part1_entries_use_printed_pages_and_preserve_legacy_scope_review(self):
        entries = part1.DEFINITIONS
        self.assertEqual(len(entries), 42)
        self.assertEqual(len({entry.term for entry in entries}), len(entries))
        self.assertEqual({entry.page for entry in entries}, {1, 2, 3, 4, 5})
        self.assertEqual(part1.pdf_page_for_printed(1), 22)
        self.assertEqual(part1.pdf_page_for_printed(9), 30)
        self.assertEqual(part1.scope_check('RC')['status'], 'IN_SCOPE')
        self.assertEqual(part1.scope_check('RC', in_nepal=False)['status'], 'OUTSIDE_GEOGRAPHIC_SCOPE')
        self.assertEqual(part1.scope_check('RC', in_nepal=True, structural_control=True)['status'],
                         'SPECIALIST_LITERATURE')
        self.assertEqual(part1.notation('Aw').printed_symbol, 'A_w')
        self.assertEqual(part1.notation('Ig').printed_symbol, 'I_g')

    def test_both_studios_open_same_model_independent_part1_module(self):
        from components.ui import nbc105_part1, opensees_studio_native as native

        self.assertEqual(native._ANALYSIS_ACTIONS[nbc105_part1.ACTION], nbc105_part1.TITLE)
        for edition in ('openseespy', 'tcl'):
            notice = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {'PySide6.QtWidgets': notice}), patch.object(native.subprocess, 'Popen') as run:
                native._open_gui_stage(Mock(), None, None, nbc105_part1.ACTION, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ['-m', nbc105_part1.__name__])

    def test_both_studios_open_same_model_independent_general_principles_module(self):
        from components.ui import nbc105_part2, opensees_studio_native as native

        action = nbc105_part2.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_part2.TITLE)
        self.assertEqual(native._REFERENCE_ACTIONS[action], nbc105_part2.TITLE)
        self.assertEqual(native._stage_action(f"stage:{action}"), "Open NBC reference")
        for edition in ("openseespy", "tcl"):
            notice = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": notice}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_part2.__name__])

    def test_general_principles_uses_matched_point_labels_and_reports_exceedances(self):
        from components.ui.nbc105_part2 import compare_diaphragm_points

        rows = compare_diaphragm_points("S13-1,0.055,-0.05\nS25-2\t0.002\t0\n")
        self.assertEqual([(row["point"], row["exceeds"]) for row in rows], [
            ("S13-1", False), ("S25-2", True),
        ])
        for invalid in ("", "A,0.02", "A,inf,0", "A,0,0\nA,0,1"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                compare_diaphragm_points(invalid)

    def test_general_principles_clauses_and_official_pdf_links(self):
        from components.nbc105.clause_02_general_principles import GENERAL_PRINCIPLES
        from components.ui.nbc105_reference import source_url

        self.assertEqual({entry.clause[:3] for entry in GENERAL_PRINCIPLES}, {"2.1", "2.2", "2.3", "2.4", "2.5"})
        self.assertEqual({entry.page for entry in GENERAL_PRINCIPLES}, set(range(10, 17)))
        self.assertTrue(source_url(10).endswith("#page=31"))
        self.assertTrue(source_url(16).endswith("#page=37"))

    def test_both_studios_open_scope_of_analysis(self):
        from components.ui import nbc105_section3, opensees_studio_native as native
        from components.ui.nbc105_reference import source_url

        action = nbc105_section3.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section3.TITLE)
        self.assertEqual(native._REFERENCE_ACTIONS[action], nbc105_section3.TITLE)
        self.assertEqual(native._stage_action(f"stage:{action}"), "Open NBC reference")
        for edition in ("openseespy", "tcl"):
            notice = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": notice}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section3.__name__])
        self.assertTrue(source_url(17).endswith("#page=38"))
        self.assertTrue(source_url(21).endswith("#page=42"))

    def test_both_studios_open_seismic_hazard(self):
        from components.ui import nbc105_section4, opensees_studio_native as native

        action = nbc105_section4.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section4.TITLE)
        self.assertEqual(native._REFERENCE_ACTIONS[action], nbc105_section4.TITLE)
        for edition in ("openseespy", "tcl"):
            notice = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": notice}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section4.__name__])

    def test_section_4_anchors_distinguish_duplicated_pages(self):
        from components.ui.nbc105_reference import source_url

        for printed_page, occurrence, pdf_page in ((21, 1, 42), (25, 1, 46), (25, 2, 48), (26, 1, 47),
                                                   (26, 2, 49), (27, 1, 50), (106, 1, 129)):
            with self.subTest(printed_page=printed_page, occurrence=occurrence):
                self.assertTrue(source_url(printed_page, occurrence=occurrence).endswith(f"#page={pdf_page}"))
        with self.assertRaises(ValueError):
            source_url(27, occurrence=2)

    def test_hazard_desktop_spectrum_uses_distinct_esm_and_dynamic_branches(self):
        from components.ui.nbc105_section4 import spectral_point_review

        report = spectral_point_review(period_s=0, soil="C", zoning_z=0.35, importance_class=2, shelter=True)
        esm, dynamic = report["rows"]
        self.assertEqual(report["importance"], 1.5)
        self.assertEqual(esm[:2], ("ESM", 2.5))
        self.assertEqual(dynamic[:2], ("MRSM / NLTHA", 1.0))
        self.assertAlmostEqual(esm[2], 1.3125)
        self.assertAlmostEqual(dynamic[3], 0.105)
        with self.assertRaises(ValueError):
            spectral_point_review(period_s=6.001, soil="C", zoning_z=0.35, importance_class=2)

    def test_both_studios_open_dynamic_characteristics(self):
        from components.ui import nbc105_section5, opensees_studio_native as native

        action = nbc105_section5.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section5.TITLE)
        for edition in ("openseespy", "tcl"):
            widgets = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section5.__name__])

    def test_dynamic_characteristics_anchors(self):
        from components.ui.nbc105_reference import source_url

        for page in range(28, 38):
            self.assertTrue(source_url(page).endswith(f"#page={page + 23}"))

    def test_dynamic_period_review_requires_rayleigh_and_keeps_lesser_value(self):
        from components.ui.nbc105_section5 import period_review

        options = {"height_m": 16, "system": "concrete moment-resisting frame"}
        incomplete = period_review(**options)
        self.assertIsNone(incomplete["adopted_s"])
        self.assertAlmostEqual(incomplete["empirical_s"], 0.6)
        self.assertAlmostEqual(incomplete["amplified_s"], 0.75)
        self.assertAlmostEqual(period_review(**options, rayleigh_s=0.5)["adopted_s"], 0.5)
        self.assertAlmostEqual(period_review(**options, rayleigh_rows=[(100, 0.1, 50)])["rayleigh_s"],
                               0.8971402930932747)
        with self.assertRaises(ValueError):
            period_review(**options, rayleigh_s=0.5, rayleigh_rows=[(100, 0.1, 50)])

    def test_vertical_geometry_compares_the_larger_extent_to_the_smaller(self):
        from components.nbc105.clause_05_dynamic_characteristics import vertical_geometric_irregularity

        self.assertFalse(vertical_geometric_irregularity(13, 10)["irregular"])
        self.assertTrue(vertical_geometric_irregularity(10, 13.01)["irregular"])

    def test_section_6_opened_by_both_studio_analysis_selectors(self):
        from components.ui import nbc105_section6, opensees_studio_native as native
        from components.ui.nbc105_reference import source_url

        action = nbc105_section6.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section6.TITLE)
        for edition in ("openseespy", "tcl"):
            widgets = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section6.__name__])
        self.assertTrue(source_url(38).endswith("#page=61"))
        self.assertTrue(source_url(39).endswith("#page=62"))

    def test_esm_review_keeps_eligibility_period_and_eccentricity_separate(self):
        from components.ui.nbc105_section6 import esm_review

        options = {"period_s": 1.5, "soil": "C", "zoning": .35, "importance": 1.0, "system_row": 19,
                   "levels": ((3, 120, 20), (6, 240, None)), "height_m": 95, "natural_period_s": 2.0}
        sls = esm_review(**options, direction="X", limit_state="SLS")
        uls = esm_review(**options, direction="Y", limit_state="ULS")
        self.assertAlmostEqual(sls["base_shear_kN"], 35.0)
        self.assertAlmostEqual(sum(row["force_kN"] for row in uls["rows"]), uls["base_shear_kN"])
        self.assertEqual(sls["eligibility"]["status"], "PERMITTED")
        self.assertEqual(uls["eligibility"]["status"], "COMPARISON_ONLY")
        self.assertEqual(uls["k"], 1.5)
        self.assertEqual(uls["kd"], 0.97)
        self.assertEqual(sls["rows"][0]["offsets_m"], (-1.0, 1.0))
        self.assertGreater(sls["rows"][0]["moments_kNm"][0], 0)
        self.assertLess(uls["rows"][0]["moments_kNm"][0], 0)
        self.assertIsNone(uls["rows"][1]["moments_kNm"])
        with self.assertRaises(ValueError):
            esm_review(**{**options, "levels": ((3, 120, None), (3, 240, None))}, direction="X", limit_state="SLS")

    def test_section_7_opened_by_both_studio_analysis_selectors(self):
        from components.ui import nbc105_section7, opensees_studio_native as native
        from components.ui.nbc105_reference import source_url

        action = nbc105_section7.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section7.TITLE)
        for edition in ("openseespy", "tcl"):
            widgets = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section7.__name__])
        self.assertTrue(source_url(40).endswith("#page=63"))
        self.assertTrue(source_url(41).endswith("#page=64"))

    def test_mrsm_review_calculates_signed_floor_forces(self):
        from components.ui.nbc105_section7 import modal_force_review

        result = modal_force_review(elastic_ordinate=.8, ductility=4, overstrength=2,
                                    levels=[(100, -1), (100, 2)])
        self.assertAlmostEqual(result["coefficient"], .1)
        self.assertAlmostEqual(result["effective_weight_kN"], 20)
        self.assertAlmostEqual(result["base_shear_kN"], 2)
        self.assertEqual(result["story_forces_kN"], [-2, 4])

    def test_mrsm_review_uses_only_eligible_modes_and_reports_the_cutoff(self):
        from components.ui.nbc105_section7 import combination_review

        rows = [(10, 75, 10, True), (11.5, 14, -6, True), (15, 1, 100, False),
                (22, 0, 12, True), (33, 10, 1000, True)]
        result = combination_review(rows, method="SRSS")
        self.assertAlmostEqual(result["combined_response"], 20)
        self.assertEqual(result["included_indices"], (0, 1, 3))
        self.assertEqual(result["mass"]["total_percent"], 89)
        self.assertFalse(result["mass"]["compliant_90"])
        self.assertEqual(result["missing_mass"]["status"], "BLOCKED_CORRECTION_INPUTS_MISSING")
        self.assertEqual(result["srss_groups"], ((1, 2), (4,)))

    def test_mrsm_review_cqc_matches_the_production_combiner(self):
        import math
        from components.response_spectrum.model_analysis import combine, cqc_matrix
        from components.ui.nbc105_section7 import combination_review

        rows = [(1, 65, 10, True), (3, 28, -2, True)]
        review = combination_review(rows, method="CQC", damping_ratio=.04)
        expected = combine([10, -2], cqc_matrix([math.tau, 3 * math.tau], .04))
        self.assertAlmostEqual(review["combined_response"], expected)
        self.assertEqual(review["mass"]["reached_90_at_mode"], 2)

    def test_mrsm_srss_groups_overlapping_close_modes_once(self):
        from components.nbc105.clause_07_modal_response_spectrum import srss_close_mode_groups

        self.assertEqual(srss_close_mode_groups([18, 10, 13.225, 11.5]), ((1, 3, 2), (0,)))
        self.assertEqual(srss_close_mode_groups([10, 11.5001]), ((0,), (1,)))
        with self.assertRaises(ValueError):
            srss_close_mode_groups([0, 10])


    def test_section_8_opened_by_both_studio_analysis_selectors(self):
        from components.ui import nbc105_section8, opensees_studio_native as native
        from components.ui.nbc105_reference import source_url

        action = nbc105_section8.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section8.TITLE)
        for edition in ("openseespy", "tcl"):
            widgets = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section8.__name__])
        self.assertTrue(source_url(42).endswith("#page=65"))
        self.assertTrue(source_url(43).endswith("#page=66"))

    def test_elastic_history_checks_basis_and_time_step(self):
        from components.ui.nbc105_section8 import model_review, motion_review

        values = dict(is_3d=True, linear=True, compatible=True, gravity=True, p_delta=True,
                      torsion=True, damping_ratio=.05)
        self.assertEqual(model_review(**values, below_grade=None)["missing"], ["below-grade condition"])
        self.assertEqual(model_review(**values, below_grade=False)["status"], "PASS")
        self.assertEqual(model_review(**values, below_grade=True)["missing"],
                         ["model reaches the foundation", "motion applied at the foundation"])
        with self.assertRaises(ValueError):
            model_review(**{**values, "damping_ratio": .05001}, below_grade=False)
        review = motion_review(pair_count=8, record_dt_s=.01, analysis_dt_s=.007, t1_x_s=.8,
                               t1_y_s=.6, tn90_x_s=.1, tn90_y_s=.08, r_mu=4,
                               factor_x=1.3, factor_y=.8)
        self.assertEqual(review["runs"], 16)
        self.assertAlmostEqual(review["dt_limit_s"], .006)
        self.assertFalse(review["dt_ok"])
        self.assertEqual(review["pair_factor"], .8)
        self.assertEqual(review["x_window_s"], [.1, 1.6])

    def test_elastic_history_aggregates_accepted_pairs_and_checks_drift(self):
        from components.ui.nbc105_section8 import response_review
        from components.nbc105.clause_08_elastic_time_history import elastic_member_action_for_design

        self.assertEqual(response_review([.007] * 7, declared_count=8)["rule"], "EXACTLY_SEVEN_NOT_DEFINED")
        self.assertEqual(response_review([.004] * 2, declared_count=8)["status"], "BLOCKED")
        self.assertIsNone(response_review([.004] * 6, declared_count=8, drift_state="SLS")["drift"])
        review = response_review([.005] * 4 + [.009] * 4, declared_count=8, drift_state="SLS")
        self.assertAlmostEqual(review["value"], .007)
        self.assertEqual(review["drift"]["limit"], .006)
        self.assertEqual(elastic_member_action_for_design(-24, 3), -8)


    def test_section_9_opened_by_both_studio_analysis_selectors(self):
        from components.ui import nbc105_section9, opensees_studio_native as native
        from components.ui.nbc105_reference import source_url

        action = nbc105_section9.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section9.TITLE)
        for edition in ("tcl", "openseespy"):
            widgets = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section9.__name__])
        for page in range(44, 49):
            self.assertTrue(source_url(page).endswith(f"#page={page + 23}"))

    def test_section_9_pushover_requires_both_signs_through_150_percent(self):
        from components.ui.nbc105_section9 import pushover_review

        declared = dict(gravity=True, bilinear=True, first_mode=True, roof_com=True,
                        from_zero=True, reviewed_target=True)
        result = pushover_review(target_m=.20, positive_m=.31, negative_m=-.29, **declared)
        self.assertAlmostEqual(result["required_m"], .30)
        self.assertEqual(result["missing"], ["negative capacity curve"])
        self.assertEqual(pushover_review(target_m=.20, positive_m=.3, negative_m=-.3, **declared)["status"],
                         "PASS")
        with self.assertRaises(ValueError):
            pushover_review(target_m=.20, positive_m=.3, negative_m=.3, **declared)

    def test_section_9_fvd_only_scope_cannot_pass_structural_model_review(self):
        from components.ui.nbc105_section9 import model_review, member_review
        from components.ui.nbc105_section8 import response_review

        options = dict(is_3d=True, gravity=True, p_delta=True, torsion=True, bilinear=True,
                       hysteretic=True, direct=True, degrading=True, below_grade=False)
        result = model_review(scope="Elastic structure with nonlinear FVDs", **options)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("post-elastic structural member behavior", result["missing"])
        self.assertEqual(model_review(scope="Structural post-elastic model", **options)["status"], "PASS")
        self.assertEqual(response_review([.005] * 8, declared_count=8, drift_state="SLS",
                         drift_clause="9.3.3.1")["drift"]["clause"], "9.3.3.1")
        self.assertAlmostEqual(member_review(-.021, .02, "Reviewed rotation limit")["ratio"], 1.05)
        with self.assertRaises(ValueError):
            member_review(.021, .02, " ")


    def test_section_10_opened_by_both_studio_analysis_selectors(self):
        from components.ui import nbc105_section10, opensees_studio_native as native
        from components.ui.nbc105_reference import source_url

        action = nbc105_section10.ACTION
        self.assertEqual(native._ANALYSIS_ACTIONS[action], nbc105_section10.TITLE)
        for edition in ("tcl", "openseespy"):
            widgets = SimpleNamespace(QMessageBox=Mock())
            with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(native.subprocess, "Popen") as run:
                native._open_gui_stage(Mock(), None, None, action, edition=edition)
            self.assertEqual(run.call_args.args[0][1:], ["-m", nbc105_section10.__name__])
        for page in range(49, 53):
            self.assertTrue(source_url(page).endswith(f"#page={page + 23}"))

    def test_section_10_demand_gates_and_container_weight(self):
        from components.ui.nbc105_section10 import component_review

        kwargs = dict(building_weight=1000., component_weight=200., contents_weight=50., significant=False,
                      z=.4, hp=10., height=20., building_period=1.5, component_period=1.,
                      deformability="Low", importance="life safety")
        value = component_review(**kwargs)
        self.assertEqual(value["weight_ratio"], .25)
        self.assertTrue(value["continuous_endpoint"])
        self.assertAlmostEqual(value["force_kN"], 150.)
        self.assertEqual(component_review(**dict(kwargs, contents_weight=50.1))["status"],
                         "ABOVE_WEIGHT_LIMIT")
        for flag, status in ((True, "STRUCTURAL_TREATMENT_REQUIRED"), (None, "STRUCTURAL_INFLUENCE_UNREVIEWED")):
            result = component_review(**dict(kwargs, significant=flag))
            self.assertEqual(result["status"], status)
            self.assertIsNone(result["force_kN"])

    def test_section_10_high_ductility_and_service_cutoffs_need_evidence(self):
        from components.ui.nbc105_section10 import _HIGH, component_review, cutoff_review

        kwargs = dict(building_weight=1000., component_weight=50., significant=False,
                      z=.4, hp=10., height=20., building_period=1.5, component_period=1.,
                      deformability=_HIGH, importance="other", research_mu=3.5)
        with self.assertRaisesRegex(ValueError, "supporting research"):
            component_review(**kwargs)
        result = component_review(**kwargs, research_reference="Component and attachment tests")
        self.assertEqual(result["mu"], 3.5)
        self.assertEqual(cutoff_review(True, .2, .18, automatic=True)["status"], "REVIEW_REQUIRED")
        self.assertEqual(cutoff_review(True, .2, .2, automatic=True)["status"], "DECLARED_REQUIREMENTS_MET")
        with self.assertRaisesRegex(ValueError, "0.2g"):
            cutoff_review(True, .201, .25, automatic=True)


class NBCAnnexADesktopTests(unittest.TestCase):
    def test_annex_a_printed_page_bounds_and_known_wall_results(self):
        from components.ui.nbc105_reference import source_url
        from components.ui.nbc105_annex_a import calculate

        self.assertTrue(source_url(53).endswith("#page=76"))
        self.assertTrue(source_url(80).endswith("#page=103"))
        with self.assertRaisesRegex(ValueError, "no reviewed PDF anchor"):
            source_url(115)
        out = calculate("rc_wall_detailing_screen", {
            "thickness_mm":"300", "wall_length_mm":"6000", "coupled":"Yes",
            "reinforcement_curtains":"1",
        })
        self.assertEqual(out["inputs"]["reinforcement_curtains"], 1)
        self.assertEqual(out["result"]["min_thickness_mm"], 300)
        self.assertIn("TWO_REINFORCEMENT_CURTAINS_REQUIRED", out["result"]["violations"])
        self.assertTrue(out["source_url"].endswith("#page=99"))
        with self.assertRaisesRegex(ValueError, "Reinforcement curtains"):
            calculate("rc_wall_detailing_screen", {"thickness_mm":"300","wall_length_mm":"6000",
                                                   "reinforcement_curtains":"1.5"})

    def test_annex_a_material_thresholds_and_coupling_diagonal_design(self):
        from components.ui.nbc105_annex_a import calculate

        data = dict(building_height_m="12", concrete_grade_mpa="20", rebar_grade_mpa="500",
                    deformed_tmt="Yes", elongation_percent="14.5", actual_yield_or_proof_mpa="500",
                    actual_ultimate_mpa="575")
        current = calculate("rc_material_review", data)["result"]
        self.assertEqual(current["minimum_concrete_grade_mpa"], 20)
        self.assertFalse(current["reinforcement_grade_pass"])
        self.assertTrue(current["actual_strength_ratio_pass"])
        taller = calculate("rc_material_review", {**data, "building_height_m":"12.01",
                                                    "elongation_percent":"14.51"})["result"]
        self.assertFalse(taller["concrete_grade_pass"])
        self.assertTrue(taller["reinforcement_grade_pass"])

        coupler = calculate("coupling_beam_diagonal_area", {
            "factored_shear_kn":"400", "fy_mpa":"500", "diagonal_angle_deg":"30",
            "tension_development_mm":"400",
        })
        self.assertAlmostEqual(coupler["result"]["design_area_each_diagonal_mm2"], 400000 / 435)
        self.assertEqual(coupler["result"]["minimum_anchorage_mm"], 600)
        self.assertTrue(coupler["source_url"].endswith("#page=102"))

class NBCDesktopCatalogTests(unittest.TestCase):
    def test_all_sections_and_annexes_dispatch_in_both_studio_editions(self):
        from components.ui import opensees_studio_native as native
        from components.ui.nbc105_reference import desktop_references

        modules = tuple(module for _, module in desktop_references())
        expected = (
            "nbc105_part1", "nbc105_part2", *(f"nbc105_section{i}" for i in range(3, 11)),
            "nbc105_annex_a", "nbc105_annex_b", "nbc105_annex_c",
        )
        self.assertEqual(tuple(module.__name__.split(".")[-1] for module in modules), expected)
        self.assertEqual(len({module.ACTION for module in modules}), len(expected))
        widgets = SimpleNamespace(QMessageBox=Mock())
        for module in modules:
            for edition in ("tcl", "openseespy"):
                with self.subTest(action=module.ACTION, edition=edition):
                    self.assertEqual(native._ANALYSIS_ACTIONS[module.ACTION], module.TITLE)
                    with patch.dict(sys.modules, {"PySide6.QtWidgets": widgets}), patch.object(
                        native.subprocess, "Popen"
                    ) as run:
                        native._open_gui_stage(None, None, None, module.ACTION, edition=edition)
                    self.assertEqual(run.call_args.args[0][1:], ["-m", module.__name__])

    def test_steel_link_review_report_keeps_signed_input_and_code_page(self):
        from components.ui.nbc105_annex_b import calculate

        fields = {
            "link_length_m": "1", "mp_kNm": "100", "vp_kN": "100", "orientation": "Horizontal",
            "section_type": "Verified eccentric-brace I-link", "rotation_rad": "-0.09",
        }
        report = calculate("seismic_link_rotation_review", fields, "Recorded I-link demand")
        self.assertEqual(report["inputs"]["rotation_rad"], -.09)
        self.assertEqual(report["result"]["rotation_demand_rad"], .09)
        self.assertEqual(report["result"]["rotation_limit_rad"], .08)
        self.assertFalse(report["result"]["rotation_pass"])
        self.assertTrue(report["source_url"].endswith("#page=120"))
        with self.assertRaisesRegex(ValueError, "I section only"):
            calculate("seismic_link_rotation_review", {**fields, "section_type": "Other or unverified"})


if __name__=="__main__":
    unittest.main()
