"""Numerical evidence gate tests independent of OpenSeesPy."""
import unittest
from components.nonlinear_time_history.full_record_gate import (
verify_accepted_history,compare_time_step_results,verify_numeric_accepted_row)
class GateTests(unittest.TestCase):
    def test_empty_inputs_keep_legacy_validation_error(self):
        for rows in (None, [], (), {}, "", b"", 0, 0.0, False, iter(())):
            with self.subTest(rows=rows):
                with self.assertRaisesRegex(ValueError, "^No accepted response samples$"):
                    verify_accepted_history(rows, 1.0, 1.0)
        # Empty input historically takes precedence over invalid durations.
        for rows in (None, [], (), 0, False, iter(())):
            with self.subTest(rows=rows):
                with self.assertRaisesRegex(ValueError, "^No accepted response samples$"):
                    verify_accepted_history(rows, False, "invalid")

    def test_streamed_and_materialized_history_exact_parity(self):
        import random

        rng = random.Random(1203)
        for _ in range(100):
            ticks = [0]
            for _ in range(rng.randint(1, 40)):
                ticks.append(ticks[-1] + rng.randint(1, 8))
            rows = [{"time_s": tick / 1024, "X": rng.uniform(-1, 1),
                     "Y": rng.uniform(-1, 1)} for tick in ticks]
            end = rows[-1]["time_s"]
            expected = verify_accepted_history(rows, end, end)
            self.assertEqual(expected, verify_accepted_history(iter(rows), end, end))
            times = [row["time_s"] for row in rows]
            steps = [b - a for a, b in zip(times, times[1:])]
            self.assertEqual(expected["accepted_states"], len(rows))
            self.assertEqual(expected["first_time_s"], times[0])
            self.assertEqual(expected["achieved_time_s"], times[-1])
            self.assertEqual(expected["min_accepted_step_s"], min(steps))
            self.assertEqual(expected["max_accepted_step_s"], max(steps))
            self.assertFalse(expected["model_verification_complete"])

    def test_streamed_rows_preserve_exact_interval_extrema(self):
        def rows():
            row = {"time_s": "0", "drift": "0.01"}
            for time_s in ("0", "0.125", "0.375", "0.5"):
                row["time_s"] = time_s
                yield row

        result = verify_accepted_history(rows(), 0.5, 0.5)
        self.assertEqual(result["status"], "FULL_DURATION_NUMERIC_SCREEN")
        self.assertEqual(result["accepted_states"], 4)
        self.assertEqual(result["min_accepted_step_s"], 0.125)
        self.assertEqual(result["max_accepted_step_s"], 0.25)

    def test_streamed_invalid_response_precedes_earlier_clock_reversal(self):
        rows = [{"time_s": 0, "drift": 0}, {"time_s": 0, "drift": 1},
                {"time_s": 1, "drift": "nan"}]
        with self.assertRaisesRegex(ValueError, "Nonfinite accepted response drift at row 2"):
            verify_accepted_history(iter(rows), 1.0, 1.0)

    def test_full_record(self):
        r=verify_accepted_history([dict(time_s=0.,drift=0.),
                                   dict(time_s=.005,drift=.01)],.005,.005)
        self.assertTrue(r["full_record_completed"])
        self.assertFalse(r["model_verification_complete"])
    def test_time_tolerance_cannot_bypass_full_duration(self):
        rows=[dict(time_s=0.,drift=0.),dict(time_s=.1,drift=.02)]
        for invalid in (float("nan"),float("inf"),-0.01,True,1.0):
            with self.subTest(tolerance=invalid):
                with self.assertRaisesRegex(ValueError,"time tolerance"):
                    verify_accepted_history(rows,1.,1.,time_tolerance_s=invalid)

    def test_full_record_rejects_boolean_or_malformed_durations(self):
        rows=[dict(time_s=0.,drift=0.),
              dict(time_s=1.,drift=.01)]
        for field in ("record_end_s","requested_end_s"):
            for bad in (True,False,None,"not-a-duration",float("inf")):
                kwargs=dict(record_end_s=1.,requested_end_s=1.)
                kwargs[field]=bad
                with self.subTest(field=field,value=bad):
                    with self.assertRaisesRegex(ValueError,"record duration"):
                        verify_accepted_history(rows,**kwargs)

    def test_timestep_rejects_inverted_step_bounds(self):
        base=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,
                  model_sha256="a"*64,record_sha256="b"*64,
                  limit_state="ULS",orientation="XY",diagnostic_excitation="XY",
                  min_accepted_step_s=.02,max_accepted_step_s=.01,
                  peak_roof_UX_m=.01,peak_roof_UY_m=.02,
                  max_story_drift_X=.003,max_story_drift_Y=.004)
        fine=dict(base,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        with self.assertRaisesRegex(ValueError,"step bounds"):
            compare_time_step_results(base,fine)
        coarse=dict(base,min_accepted_step_s=.005)
        with self.assertRaisesRegex(ValueError,"step bounds"):
            compare_time_step_results(coarse,dict(fine,min_accepted_step_s=.01))

    def test_truncated(self):
        r=verify_accepted_history([dict(time_s=0.,drift=0.),dict(time_s=.005,drift=.01)],10.,.005)
        self.assertEqual(r["status"],"TRUNCATED_DIAGNOSTIC")
    def test_bad_time(self):
        with self.assertRaisesRegex(ValueError,"increase strictly"):
            verify_accepted_history([dict(time_s=0.,drift=0.),dict(time_s=0.,drift=.01)],1.,1.)
    def test_nonfinite_channel(self):
        with self.assertRaisesRegex(ValueError,"Nonfinite"):
            verify_accepted_history([dict(time_s=0.,drift=0.),
                                     dict(time_s=1.,drift=float("nan"))],1.,1.)
    def test_first_invalid_accepted_state_is_not_logged(self):
        row=dict(time_s=.005,wall_panel_stress_kN_m2_1=float("nan"))
        with self.assertRaisesRegex(ValueError,"Nonfinite accepted response"):
            verify_numeric_accepted_row(row,row_index=1)
        valid=dict(time_s=.005,roof_UX_m=".012")
        self.assertIs(verify_numeric_accepted_row(valid),valid)

    def test_builtin_float_shortcut_matches_original_value_and_error_contract(self):
        import math

        # Retain the pre-change validator as a focused differential reference.
        def legacy(row, *, row_index=None):
            where=f" at row {row_index}" if row_index is not None else ""
            if not isinstance(row, dict) or "time_s" not in row or len(row)<2:
                raise ValueError("Accepted history requires time_s and response channels" + where)
            for name, value in row.items():
                if isinstance(value, bool) or value is None:
                    raise ValueError(f"Invalid accepted response {name}{where}")
                try:
                    number=float(value)
                except (ValueError, TypeError, OverflowError) as exc:
                    raise ValueError(f"Invalid accepted response {name}{where}") from exc
                if not math.isfinite(number):
                    raise ValueError(f"Nonfinite accepted response {name}{where}")
            return row

        class FloatSubclass(float):
            def __float__(self):
                return float("inf")

        class Numeric:
            def __float__(self):
                return 2.5

        class Overflowing:
            def __float__(self):
                raise OverflowError("fixture")

        values = [0., -0., 1e-300, 1e300, float("nan"), float("inf"),
                  float("-inf"), 1, True, False, None, "2.5", "nan", "bad",
                  10**1000, FloatSubclass(1.), Numeric(), Overflowing(), [], {}]
        fixtures = [{"time_s": .005, "X": value} for value in values]
        fixtures += [{}, {"time_s": .005}, [], None, {"time_s": "bad", "X": 1.}]

        def outcome(function, row):
            try:
                return ("ok", function(row, row_index=42) is row)
            except ValueError as exc:
                return (type(exc).__name__, str(exc),
                        type(exc.__cause__).__name__, str(exc.__cause__))

        for index, row in enumerate(fixtures):
            with self.subTest(fixture=index):
                self.assertEqual(outcome(verify_numeric_accepted_row, row),
                                 outcome(legacy, row))
        row = {"time_s": .005, "X": -0., "Y": 1.23456789012345}
        self.assertIs(verify_numeric_accepted_row(row), row)
        self.assertEqual(math.copysign(1., row["X"]), -1.)

    def test_reject_string_nan_and_inf_from_csv(self):
        for bad in ("NaN", "inf", "-Infinity"):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError,"Nonfinite accepted response"):
                    verify_accepted_history([dict(time_s="0",drift="0"),
                                             dict(time_s="1",drift=bad)],1,1)

    def test_reject_missing_channels_and_text(self):
        with self.assertRaisesRegex(ValueError,"channels"):
            verify_accepted_history([dict(time_s=0,drift=0),
                                     dict(time_s=1)],1,1)
        with self.assertRaisesRegex(ValueError,"Invalid accepted response"):
            verify_accepted_history([dict(time_s=0,drift=0),
                                     dict(time_s=1,drift="FAILED")],1,1)

    def test_timestep_compare_requires_evidence(self):
        fields=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,
            orientation="XY", limit_state="ULS", diagnostic_excitation="XY",
            peak_roof_UX_m=.1,peak_roof_UY_m=.1,
            max_story_drift_X=.01,max_story_drift_Y=.01,
            min_accepted_step_s=.005,max_accepted_step_s=.01)
        with self.assertRaisesRegex(ValueError,"64-digit"):
            compare_time_step_results(dict(fields),dict(fields))
        coarse=dict(fields,model_sha256="a"*64,record_sha256="b"*64)
        fine=dict(coarse,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        result=compare_time_step_results(coarse,fine,max_relative_difference=.05)
        self.assertTrue(result["within_user_supplied_tolerance"])
        with self.assertRaisesRegex(ValueError,"smaller maximum"):
            compare_time_step_results(fine,coarse)
        with self.assertRaisesRegex(ValueError,"nonnegative"):
            compare_time_step_results(coarse,fine,max_relative_difference=-.1)

    def test_reject_different_source(self):
        a=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,model_sha256="a",record_sha256="r")
        b=dict(a,model_sha256="b")
        with self.assertRaisesRegex(ValueError,"differ"):
            compare_time_step_results(a,b)

    def test_timestep_comparison_uses_numeric_not_string_order(self):
        coarse=dict(status='FULL_DURATION_NUMERIC_SCREEN',full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40., model_sha256='a'*64,
                    orientation='XY', limit_state='ULS', diagnostic_excitation='XY',
                    record_sha256='b'*64, min_accepted_step_s='0.02',
                    max_accepted_step_s='0.1', peak_roof_UX_m=1, peak_roof_UY_m=1,
                    max_story_drift_X=.01, max_story_drift_Y=.01)
        fine=dict(coarse, min_accepted_step_s='0.001', max_accepted_step_s='1e-2')
        self.assertIsNone(compare_time_step_results(coarse, fine)['within_user_supplied_tolerance'])

    def test_timestep_comparison_rejects_different_case_identity(self):
        coarse=dict(status='FULL_DURATION_NUMERIC_SCREEN',full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,model_sha256='a'*64,
                    record_sha256='b'*64,orientation='XY',limit_state='ULS',
                    diagnostic_excitation='XY',min_accepted_step_s=.01,max_accepted_step_s=.02,
                    peak_roof_UX_m=1,peak_roof_UY_m=1,max_story_drift_X=.01,max_story_drift_Y=.01)
        fine=dict(coarse,orientation='YX',max_accepted_step_s=.01)
        with self.assertRaisesRegex(ValueError,'case identity'):
            compare_time_step_results(coarse,fine)
    def test_timestep_rejects_different_variant_and_pair_identifiers(self):
        base=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,
                  model_sha256="a"*64, record_sha256="b"*64,
                  limit_state="ULS",orientation="XY",diagnostic_excitation="XY",
                  variant_id="M2",pair_id="Kobe",
                  min_accepted_step_s=.005,max_accepted_step_s=.01,
                  peak_roof_UX_m=.01,peak_roof_UY_m=.02,
                  max_story_drift_X=.003,max_story_drift_Y=.004)
        fine=dict(base,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        self.assertEqual(compare_time_step_results(base,fine)["status"],
                         "COMPARISON_COMPLETE_NOT_PHYSICAL_VALIDATION")
        for field,changed in (("variant_id","M4"),("pair_id","Chi-Chi"),
                              ("variant_id",None),("pair_id",None)):
            with self.subTest(field=field,changed=changed):
                other=dict(fine)
                if changed is None:
                    other.pop(field)
                else:
                    other[field]=changed
                with self.assertRaisesRegex(ValueError,"case identity"):
                    compare_time_step_results(base,other)

    def test_timestep_rejects_boolean_and_negative_peak_demands(self):
        base=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,
                  model_sha256="a"*64,record_sha256="b"*64,
                  limit_state="ULS",orientation="XY",diagnostic_excitation="XY",
                  variant_id="M2",pair_id="Kobe",
                  min_accepted_step_s=.005,max_accepted_step_s=.01,
                  peak_roof_UX_m=.01,peak_roof_UY_m=.02,
                  max_story_drift_X=.003,max_story_drift_Y=.004)
        fine=dict(base,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        self.assertEqual(compare_time_step_results(base,fine)["status"],
                         "COMPARISON_COMPLETE_NOT_PHYSICAL_VALIDATION")
        for invalid in (True,False,-0.1,None,"FAILED"):
            with self.subTest(invalid=invalid):
                modified=dict(fine,peak_roof_UX_m=invalid)
                with self.assertRaisesRegex(ValueError,"metric"):
                    compare_time_step_results(base,modified)

    def test_timestep_rejects_contradictory_completion_flags_in_either_report(self):
        base=dict(status="FULL_DURATION_NUMERIC_SCREEN", model_sha256="a"*64,
                  record_sha256="b"*64, limit_state="ULS", orientation="XY",
                  diagnostic_excitation="XY", full_record_duration_s=40.,
                  requested_duration_s=40., achieved_time_s=40.,
                  min_accepted_step_s=.005, max_accepted_step_s=.01,
                  peak_roof_UX_m=.01, peak_roof_UY_m=.02,
                  max_story_drift_X=.003, max_story_drift_Y=.004)
        fine=dict(base,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        expected=compare_time_step_results(base,fine)
        flags=("full_record_completed","time_monotonic","accepted_channels_finite")
        confirmed=dict.fromkeys(flags,True)
        self.assertEqual(compare_time_step_results(dict(base,**confirmed),
                                                  dict(fine,**confirmed)),expected)
        for key in flags:
            for bad in (False,0,1,"true",None,[],{}):
                for which in (0,1):
                    with self.subTest(key=key,bad=bad,which=which):
                        args=[dict(base),dict(fine)]
                        args[which][key]=bad
                        with self.assertRaisesRegex(ValueError,"completion evidence"):
                            compare_time_step_results(*args)

    def test_timestep_rejects_overflowing_relative_difference_in_every_metric(self):
        base=dict(status="FULL_DURATION_NUMERIC_SCREEN", model_sha256="a"*64,
                  record_sha256="b"*64, limit_state="ULS", orientation="XY",
                  diagnostic_excitation="XY", full_record_duration_s=40.,
                  requested_duration_s=40., achieved_time_s=40.,
                  min_accepted_step_s=.005, max_accepted_step_s=.01,
                  peak_roof_UX_m=.01, peak_roof_UY_m=.02,
                  max_story_drift_X=.003, max_story_drift_Y=.004)
        fine=dict(base,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        for key in ("peak_roof_UX_m","peak_roof_UY_m","max_story_drift_X","max_story_drift_Y"):
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError,"Nonfinite relative difference"):
                    compare_time_step_results(dict(base,**{key:1e308}),
                                              dict(fine,**{key:0.}))
        result=compare_time_step_results(dict(base,peak_roof_UX_m=0.),
                                        dict(fine,peak_roof_UX_m=0.))
        self.assertEqual(result["metrics"]["peak_roof_UX_m"]["relative_difference"],0.)
        result=compare_time_step_results(dict(base,peak_roof_UX_m=1e200),
                                        dict(fine,peak_roof_UX_m=0.))
        self.assertEqual(result["metrics"]["peak_roof_UX_m"]["relative_difference"],1e200/1e-12)

    def test_timestep_rejects_boolean_step_size_and_tolerance(self):
        base=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,
                  model_sha256="a"*64,record_sha256="b"*64,
                  limit_state="ULS",orientation="XY",diagnostic_excitation="XY",
                  min_accepted_step_s=.005,max_accepted_step_s=.01,
                  peak_roof_UX_m=.01,peak_roof_UY_m=.02,
                  max_story_drift_X=.003,max_story_drift_Y=.004)
        fine=dict(base,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        with self.assertRaisesRegex(ValueError,"tolerance"):
            compare_time_step_results(base,fine,max_relative_difference=True)
        with self.assertRaisesRegex(ValueError,"step evidence"):
            compare_time_step_results(base,dict(fine,min_accepted_step_s=True))

    def test_timestep_requires_same_complete_physical_duration(self):
        coarse=dict(status="FULL_DURATION_NUMERIC_SCREEN",model_sha256="a"*64,
                    record_sha256="b"*64,limit_state="ULS",orientation="XY",
                    diagnostic_excitation="XY",min_accepted_step_s=.005,max_accepted_step_s=.01,
                    full_record_duration_s=40.,requested_duration_s=40.,achieved_time_s=40.,
                    peak_roof_UX_m=.01,peak_roof_UY_m=.02,max_story_drift_X=.003,max_story_drift_Y=.004)
        fine=dict(coarse,min_accepted_step_s=.0025,max_accepted_step_s=.005)
        self.assertEqual(compare_time_step_results(coarse,fine)["status"],
                         "COMPARISON_COMPLETE_NOT_PHYSICAL_VALIDATION")
        for key,bad in (("achieved_time_s",20.),("requested_duration_s",20.),
                        ("full_record_duration_s",True),("full_record_duration_s",float("nan")),
                        ("achieved_time_s",None)):
            with self.subTest(key=key,bad=bad),self.assertRaisesRegex(ValueError,"duration"):
                compare_time_step_results(coarse,dict(fine,**{key:bad}))
        missing=dict(coarse)
        del missing["full_record_duration_s"]
        with self.assertRaisesRegex(ValueError,"duration"):
            compare_time_step_results(missing,fine)
        different=dict(fine,full_record_duration_s=20.,requested_duration_s=20.,achieved_time_s=20.)
        with self.assertRaisesRegex(ValueError,"duration"):
            compare_time_step_results(coarse,different)

if __name__=="__main__":unittest.main()

