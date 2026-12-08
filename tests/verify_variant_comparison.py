"""Stage 06 matched research-suite smoke tests. Not a solved building."""
import unittest
import json
import random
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
                        status="COMPLETED_EXPLORATORY_RECORD",diagnostic_excitation="XY",
                        completion_gate=dict(status="FULL_DURATION_NUMERIC_SCREEN",
                            full_record_completed=True,accepted_channels_finite=True,time_monotonic=True,
                            full_record_duration_s=45.29,requested_duration_s=45.29,
                            achieved_time_s=45.29,accepted_states=200),
                        **{k:.01 if "drift" in k else 1. for k in METRICS}))
        data[model]=cases
    return data
class CompareTests(unittest.TestCase):
    def test_comparison_output_cannot_alias_manifest_relative_model(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from components.nonlinear_time_history.variant_comparison import load_case_manifest
        with TemporaryDirectory() as directory:
            root=Path(directory)
            model=root/"M0"
            model.write_text("original model",encoding="utf-8")
            source=root/"manifest.json"
            source.write_text(json.dumps(manifest()),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"overwrite input"):
                load_case_manifest(source,output=model)
            self.assertEqual(model.read_text(encoding="utf-8"),"original model")


    def test_launcher_failed_serialization_preserves_previous_report(self):
        import runpy
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        launcher=Path(__file__).resolve().parents[1]/"33_COMPARE_OUTRIGGERS.py"
        with TemporaryDirectory() as directory:
            root=Path(directory)
            target=root/"comparison.json"
            target.write_text("previous report",encoding="utf-8")
            fresh = root / "new_comparison.json"
            with patch("components.nonlinear_time_history.variant_comparison.load_case_manifest",
                       return_value={"invalid":float("nan")}):
                main=runpy.run_path(str(launcher))["main"]
                with self.assertRaises(ValueError):
                    main([str(root/"manifest.json"),"--output",str(fresh)])
            self.assertEqual(target.read_text(encoding="utf-8"),"previous report")
            self.assertEqual(list(root.iterdir()),[target])

    def test_launcher_refuses_to_replace_existing_valid_comparison(self):
        import runpy
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        launcher = Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"
        original = compare_completed_cases(manifest(), suite())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "M0_M6_Research_Comparison.json"
            path.write_bytes(b'{"status": "earlier comparison"}\n')
            with patch("components.nonlinear_time_history.variant_comparison.load_case_manifest",
                       return_value=original):
                main = runpy.run_path(str(launcher))["main"]
                with self.assertRaises(FileExistsError):
                    main([str(path.with_name("manifest.json"))])
            self.assertEqual(path.read_bytes(), b'{"status": "earlier comparison"}\n')
    def test_reused_baseline_aggregation_exact(self):
        rng = random.Random(8317)
        for n in (3, 6, 7, 8, 16):
            data = suite()
            for model, cases in data.items():
                cases[:] = [
                    dict(c, pair_id=f"P{i}", record_sha256=f"{i:064x}")
                    for c in cases if c["pair_id"] == "P1"
                    for i in range(1, n+1)]
                rng.shuffle(cases)
                for c in cases:
                    for metric in METRICS:
                        c[metric] = rng.choice([0., -0., 1., rng.random()*100])
            report = compare_completed_cases(manifest(), data)
            # Independent original reference reductions, preserving case order,
            # sorted pair order, signed zero and Python sum semantics.
            for limit in ("ULS", "SLS"):
                rule = "AVERAGE" if n > 7 else "MAXIMUM" if n < 7 else None
                pairs = sorted({c["pair_id"] for c in data["M0"]})
                base_subset = [c for c in data["M0"] if c["limit_state"] == limit]
                for model, cases in data.items():
                    subset = [c for c in cases if c["limit_state"] == limit]
                    keyed = {(c["pair_id"], c["orientation"]): c for c in subset}
                    base_keyed = {(c["pair_id"], c["orientation"]): c for c in base_subset}
                    for metric in METRICS:
                        maximum = max(c[metric] for c in subset)
                        base = max(c[metric] for c in base_subset)
                        pair_governing = {p: max(keyed[(p,o)][metric] for o in ("XY","YX")) for p in pairs}
                        m0_pair = {p: max(base_keyed[(p,o)][metric] for o in ("XY","YX")) for p in pairs}
                        def aggregate(values):
                            return sum(values)/len(pairs) if rule == "AVERAGE" else max(values) if rule == "MAXIMUM" else None
                        actual_aggregate = aggregate(pair_governing.values())
                        m0_aggregate = aggregate(m0_pair.values())
                        expected = dict(
                            maximum=maximum, M0_maximum=base,
                            reduction_percent=100*(base-maximum)/base if base>0 else None,
                            conservative_pair_orientation_rule="MAX_OF_XY_AND_YX",
                            nbc105_aggregation_rule=report["nbc105_2025_response_aggregation_by_limit_state"][limit],
                            response_per_pair_governing=pair_governing,
                            nbc105_aggregate=actual_aggregate,
                            M0_nbc105_aggregate=m0_aggregate,
                            nbc105_aggregate_reduction_percent=100*(m0_aggregate-actual_aggregate)/m0_aggregate if m0_aggregate and actual_aggregate is not None else None,
                            aggregate_is_code_approval=False)
                        self.assertEqual(json.dumps(report["by_limit_state"][limit][model][metric]), json.dumps(expected))
                        pooled = max(c[metric] for c in cases)
                        m0_pooled = max(c[metric] for c in data["M0"])
                        self.assertEqual(json.dumps(report["results"][model][metric]), json.dumps(dict(
                            maximum=pooled, M0_maximum=m0_pooled,
                            reduction_percent=100*(m0_pooled-pooled)/m0_pooled if m0_pooled>0 else None)))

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

    def test_reject_contradictory_or_missing_case_completion_evidence(self):
        fixtures = (
            ("status", "FAILED"),
            ("status", "COMPLETED_TRUNCATED_TRIAL"),
            ("status", None),
            ("diagnostic_excitation", "ZERO"),
            ("diagnostic_excitation", "X"),
            ("diagnostic_excitation", "Y"),
            ("diagnostic_excitation", None),
            ("time_monotonic", False),
            ("time_monotonic", "true"),
            ("time_monotonic", None),
        )
        for field, value in fixtures:
            with self.subTest(field=field, value=value):
                data = suite()
                case = data["M3"][0]
                evidence = case["completion_gate"] if field == "time_monotonic" else case
                if value is None:
                    evidence.pop(field)
                else:
                    evidence[field] = value
                with self.assertRaisesRegex(ValueError, "completed exploratory|simultaneous XY|chronological"):
                    compare_completed_cases(manifest(), data)

    def test_reject_trial(self):
        data=suite();data["M3"][0]["completion_gate"]["full_record_completed"]=False
        with self.assertRaisesRegex(ValueError,"full-duration"):
            compare_completed_cases(manifest(),data)

    def test_literature_context_is_opt_in_and_not_approval(self):
        import runpy
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from components.sections import literature_parameter_sets as p
        launcher = Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"
        original = compare_completed_cases(manifest(), suite())
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            with patch("components.nonlinear_time_history.variant_comparison.load_case_manifest",
                       return_value=original):
                main = runpy.run_path(str(launcher))["main"]
                args = [str(Path(tmp) / "manifest.json"), "--output", str(path)]
                self.assertEqual(main(args), original)
                contextual = path.with_name("report_with_literature.json")
                result = main([*args[:-1], str(contextual), "--literature-context"])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)
            stored = json.loads(contextual.read_text(encoding="utf-8"))
            self.assertEqual(stored, result)
            self.assertNotIn("literature_context", original)
            context = result.pop("literature_context")
            self.assertEqual(result, original)
            self.assertFalse(context["project_transfer_approved"])
            self.assertEqual(context["status"], "REFERENCE_ONLY_NOT_PROJECT_ACCEPTANCE")
            a, b, c = context["studies"]
            self.assertEqual(a["cases"][-1], p.ozkaya2026_reference_comparison("ESS7"))
            self.assertIsNone(b["cases"][0]["extra_damping"])
            self.assertEqual(b["cases"][-1], p.zhou2013_reference_comparison("p400"))
            self.assertEqual(c["cases"][1], p.rezapour2026_frequency_comparison("ASW"))

if __name__=="__main__":unittest.main()
