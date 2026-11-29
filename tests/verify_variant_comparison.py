"""Stage 06 matched research-suite smoke tests. Not a solved building."""
import unittest
from components.nonlinear_time_history.variant_comparison import (
    VARIANTS,INVARIANTS,METRICS,validate_variant_manifest,compare_completed_cases)
def manifest():
    return {"variants":[dict(variant=m,model_export_path=m,
            model_file_sha256=f"{int(m[1:])+10:064x}",outrigger_floors=[] if m=="M0" else [7],
            **{k:"b"*64 for k in INVARIANTS}) for m in VARIANTS]}
def suite():
    data={}
    for model in VARIANTS:
        cases=[]
        for limit in ("ULS","SLS"):
            for pair in ("P1","P2","P3"):
                for axis in ("XY","YX"):
                    cases.append(dict(variant_id=model,model_sha256=f"{int(model[1:])+10:064x}",
                        limit_state=limit,pair_id=pair,
                        orientation=axis,record_sha256=("%064x" % int(pair[1:])),
                        completion_gate=dict(status="FULL_DURATION_NUMERIC_SCREEN",
                            full_record_completed=True,accepted_channels_finite=True,
                            full_record_duration_s=45.29,requested_duration_s=45.29,
                            achieved_time_s=45.29,accepted_states=200),
                        **{k:.01 if "drift" in k else 1. for k in METRICS}))
        data[model]=cases
    return data
class CompareTests(unittest.TestCase):
    def test_complete_same_suite(self):
        result=compare_completed_cases(manifest(),suite())
        self.assertEqual(result["paired_case_keys"],12)
        self.assertEqual(result["status"],"RESEARCH_SCREEN_ONLY_NOT_THESIS_VALIDATION")
    def test_numeric_text_metrics_match_numeric_inputs(self):
        data=suite()
        data["M1"][0]["peak_roof_UX_m"]=10.0
        data["M1"][1]["peak_roof_UX_m"]=2.0
        expected=compare_completed_cases(manifest(),data)
        for cases in data.values():
            for case in cases:
                for name in METRICS:
                    case[name]=str(case[name])
        self.assertEqual(compare_completed_cases(manifest(),data),expected)
        self.assertEqual(data["M1"][0]["peak_roof_UX_m"],"10.0")

    def test_uls_sls_separated_and_seven_pairs_not_decided(self):
        data=suite()
        for c in data["M1"]:
            if c["limit_state"]=="SLS":
                c["peak_roof_UX_m"]=3.0
        result=compare_completed_cases(manifest(),data)
        self.assertEqual(result["by_limit_state"]["SLS"]["M1"]["peak_roof_UX_m"]["maximum"],3.0)
        self.assertEqual(result["by_limit_state"]["ULS"]["M1"]["peak_roof_UX_m"]["maximum"],1.0)
        self.assertEqual(result["nbc105_2025_response_aggregation_by_limit_state"]["ULS"],"MAXIMUM")
        for variant in data:
            for limit in ("ULS","SLS"):
                for orientation in ("XY","YX"):
                    data[variant].extend([
                        dict(data[variant][0],pair_id=pair,
                             record_sha256=("%064x" % int(pair[1:])),
                             limit_state=limit,orientation=orientation)
                        for pair in ("P4","P5","P6","P7")])
        # Seven-pair result remains research screening and requests clause interpretation.
        seven=compare_completed_cases(manifest(),data)
        self.assertTrue(seven["exactly_seven_rule_requires_interpretation"])
        self.assertIn("REVIEW_REQUIRED",
            seven["nbc105_2025_response_aggregation_by_limit_state"]["ULS"])

    def test_eight_pair_mean_differs_from_worst_case(self):
        data=suite()
        for variant in data:
            for limit in ("ULS","SLS"):
                for orientation in ("XY","YX"):
                    for pair in ("P4","P5","P6","P7","P8"):
                        template=next(x for x in data[variant]
                           if x["limit_state"]==limit and x["orientation"]==orientation)
                        fresh=dict(template,pair_id=pair,
                                   record_sha256=("%064x" % int(pair[1:])))
                        data[variant].append(fresh)
        # One huge pair P8 should influence the AVERAGE but not replace it
        # with an unlabelled pooled maximum.
        for case in data["M1"]:
            if case["limit_state"]=="ULS" and case["pair_id"]=="P8":
                case["peak_roof_UX_m"]=17.
        report=compare_completed_cases(manifest(),data)
        u=report["by_limit_state"]["ULS"]["M1"]["peak_roof_UX_m"]
        self.assertEqual(report["nbc105_2025_response_aggregation_by_limit_state"]["ULS"],"AVERAGE")
        self.assertAlmostEqual(u["maximum"],17.)
        self.assertAlmostEqual(u["nbc105_aggregate"],3.)
        self.assertAlmostEqual(u["M0_nbc105_aggregate"],1.)
        self.assertAlmostEqual(u["nbc105_aggregate_reduction_percent"],-200.)
        self.assertFalse(u["aggregate_is_code_approval"])

    def test_reject_different_record_hash_for_xy_yx_same_pair(self):
        data=suite()
        # Existing cross-variant SHA checks reject a mismatch affecting
        # only M2. The gap occurs when the same wrong YX record is used
        # throughout ALL seven variants while XY uses a different record.
        for cases in data.values():
            for case in cases:
                if (case["limit_state"],case["pair_id"],case["orientation"]) == ("ULS","P1","YX"):
                    case["record_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"orientation.*record|record.*orientation"):
            compare_completed_cases(manifest(),data)

    def test_reject_orientation_duration_mismatch_shared_by_all_variants(self):
        data=suite()
        for cases in data.values():
            for case in cases:
                if (case["limit_state"],case["pair_id"],case["orientation"]) == ("ULS","P1","YX"):
                    for field in ("full_record_duration_s","requested_duration_s","achieved_time_s"):
                        case["completion_gate"][field]=22.0
        with self.assertRaisesRegex(ValueError,"orientation.*duration"):
            compare_completed_cases(manifest(),data)

    def test_orientation_duration_check_keeps_limit_states_independent(self):
        data=suite()
        for cases in data.values():
            for case in cases:
                if case["limit_state"]=="SLS":
                    for field in ("full_record_duration_s","requested_duration_s","achieved_time_s"):
                        case["completion_gate"][field]=40.0
        result=compare_completed_cases(manifest(),data)
        self.assertEqual(result["paired_case_keys"],12)

    def test_duplicate_canonical_variant_export_path_is_rejected(self):
        p=manifest()
        p["variants"][2]["model_export_path"]=p["variants"][1]["model_export_path"]
        with self.assertRaisesRegex(ValueError,"distinct model export paths"):
            validate_variant_manifest(p)

        # A differently written path referring to the same directory
        # must not evade model-version identity checks.
        p=manifest()
        p["variants"][2]["model_export_path"]="M1/../M1"
        with self.assertRaisesRegex(ValueError,"distinct model export paths"):
            validate_variant_manifest(p)

    def test_copied_variant_export_under_a_different_path_is_rejected(self):
        p=manifest()
        p["variants"][2]["model_file_sha256"]=p["variants"][1]["model_file_sha256"].upper()
        with self.assertRaisesRegex(ValueError,"distinct model export SHA256"):
            validate_variant_manifest(p)

    def test_missing_or_malformed_variant_manifest_fails_clearly(self):
        for payload in (None, [], {}, {"variants":[None]}, {"variants":"M0"}):
            with self.subTest(payload=repr(payload)):
                with self.assertRaises(ValueError):
                    validate_variant_manifest(payload)

    def test_reject_two_pair_ids_with_identical_motion_source_hash(self):
        data=suite()
        # A full-looking study can use the same earthquake seven times
        # under different pair labels without violating cross-variant SHA.
        for cases in data.values():
            for case in cases:
                if case["pair_id"] == "P2":
                    case["record_sha256"]="%064x" % 1
        with self.assertRaisesRegex(ValueError,"distinct.*motion|duplicate.*motion"):
            compare_completed_cases(manifest(),data)

    def test_reject_changed_mass(self):
        p=manifest();p["variants"][3]["mass_basis_sha256"]="c"*64
        with self.assertRaisesRegex(ValueError,"mass_basis"):
            validate_variant_manifest(p)
    def test_reject_missing_motion(self):
        data=suite();data["M2"].pop()
        with self.assertRaisesRegex(ValueError,"missing/extra"):
            compare_completed_cases(manifest(),data)
    def test_reject_wrong_variant_source(self):
        data=suite()
        data["M2"][0]["variant_id"]="M1"
        with self.assertRaisesRegex(ValueError,"variant ID"):
            compare_completed_cases(manifest(),data)
    def test_reject_forged_duration_and_motion_hash_in_variant_aggregation(self):
        for field,value in (("achieved_time_s",.1),
                            ("requested_duration_s",.1),
                            ("full_record_duration_s",float("nan")),
                            ("accepted_states",1)):
            data=suite()
            data["M2"][0]["completion_gate"][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                compare_completed_cases(manifest(),data)
        data=suite()
        data["M2"][0]["record_sha256"]="not-a-valid-motion-source"
        with self.assertRaisesRegex(ValueError,"SHA256"):
            compare_completed_cases(manifest(),data)

    def test_reject_different_full_duration_for_same_motion(self):
        data=suite()
        gate=data["M2"][0]["completion_gate"]
        for field in ("full_record_duration_s", "requested_duration_s", "achieved_time_s"):
            gate[field]+=1.0
        with self.assertRaisesRegex(ValueError, "duration differs"):
            compare_completed_cases(manifest(),data)

    def test_reject_nonhex_model_fingerprint_and_non_numeric_metric(self):
        p=manifest()
        p["variants"][0]["model_file_sha256"]="Z"*64
        with self.assertRaisesRegex(ValueError,"model export SHA256"):
            validate_variant_manifest(p)
        data=suite()
        data["M1"][0]["max_story_drift_X"]="not-numeric"
        with self.assertRaisesRegex(ValueError,"invalid metric"):
            compare_completed_cases(manifest(),data)

    def test_completion_boolean_must_be_real_true(self):
        data=suite()
        data["M3"][0]["completion_gate"]["full_record_completed"]="true"
        with self.assertRaisesRegex(ValueError,"full-duration"):
            compare_completed_cases(manifest(),data)

    def test_reject_trial(self):
        data=suite();data["M3"][0]["completion_gate"]["full_record_completed"]=False
        with self.assertRaisesRegex(ValueError,"full-duration"):
            compare_completed_cases(manifest(),data)
if __name__=="__main__":unittest.main()
