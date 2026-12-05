"""Pair spectrum audit inputs and scaling; native record spectrum is separate."""
import os
import tempfile
import unittest
from pathlib import Path
from components.response_spectrum.nbc_pair_spectrum_audit import pair_spectrum_audit, write_pair_audit

class PairScalingTests(unittest.TestCase):
 def factory(self,fx,fy):
    def eval(path,**kw):
        return {"candidate_factor":fx if path.endswith("x.at2") else fy,
                "target_basis":"TEST_INJECTED_NOT_SPECTRAL_EVIDENCE"}
    return eval
 def paths(self,d):
    x=Path(d)/"x.at2";y=Path(d)/"y.at2"
    x.write_text("x original");y.write_text("y original")
    return x,y
 def evaluate_pair(self,x,y,evaluator):
    return pair_spectrum_audit(x,y,soil_type="C",Z=.35,I=1.,omega_u=1.4,
     R_mu=3.5,t1_x_s=3.0,t1_y_s=3.0,tn90_x_s=.15,tn90_y_s=.12,
     evaluator=evaluator)
 def test_select_lower_component_factor(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        result=self.evaluate_pair(x,y,self.factory(1.8,1.4))
        self.assertEqual(result["shared_scale_both_components"],1.4)
        self.assertFalse(result["final_nbc_design_approval"])
        self.assertEqual(len(result["components"][0]["source_sha256"]),64)
        self.assertEqual(x.read_text(),"x original")
 def test_reject_out_of_range_and_dont_clip(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        result=self.evaluate_pair(x,y,self.factory(3.1,1.1))
        self.assertEqual(result["status"],"REJECT_PAIR_OUTSIDE_0.33_TO_3")
        self.assertIsNone(result["shared_scale_both_components"])
 def test_same_record_not_a_pair(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        with self.assertRaisesRegex(ValueError,"different"):
            self.evaluate_pair(x,x,self.factory(1.3,1.1))

 def test_differently_named_copy_is_rejected_before_spectral_evaluation(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        y.write_bytes(x.read_bytes())

        def unexpected_evaluation(*args, **kwargs):
            self.fail("Duplicate pair reached spectral evaluation")

        with self.assertRaisesRegex(ValueError,"identical contents"):
            self.evaluate_pair(x,y,unexpected_evaluation)

 def test_source_change_during_spectrum_evaluation_invalidates_report(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)

        def change_first_source(path, **kwargs):
            if Path(path) == y:
                x.write_bytes(y.read_bytes())
            return {"candidate_factor": 1.0}

        with self.assertRaisesRegex(ValueError,"changed during spectral evaluation"):
            self.evaluate_pair(x,y,change_first_source)

 def test_report_cannot_replace_either_source(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        for destination in (x,y):
            with self.subTest(destination=destination), self.assertRaisesRegex(ValueError,"overwrite input"):
                write_pair_audit(destination,x,y,soil_type="C",Z=.35,I=1.,
                    omega_u=1.4,R_mu=3.5,t1_x_s=3.0,t1_y_s=3.0,
                    tn90_x_s=.15,tn90_y_s=.12,evaluator=self.factory(1.3,1.1))
        self.assertEqual(x.read_text(),"x original")
        self.assertEqual(y.read_text(),"y original")

 def test_report_cannot_replace_a_hard_link_to_a_source(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        alias=Path(d)/"alias.at2"
        try:
            os.link(y,alias)
        except OSError as exc:
            self.skipTest(f"Filesystem disallows hard links: {exc}")
        with self.assertRaisesRegex(ValueError,"overwrite input"):
            write_pair_audit(alias,x,y,soil_type="C",Z=.35,I=1.,
                omega_u=1.4,R_mu=3.5,t1_x_s=3.0,t1_y_s=3.0,
                tn90_x_s=.15,tn90_y_s=.12,evaluator=self.factory(1.3,1.1))
        self.assertEqual(y.read_text(),"y original")

 def test_invalid_window_rejected_before_evaluator(self):
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        base=dict(soil_type="C",Z=.35,I=1.,omega_u=1.4,R_mu=3.5,
                  t1_x_s=3.,t1_y_s=3.,tn90_x_s=.15,tn90_y_s=.12)
        for change in ({"Z":.45},{"t1_x_s":3.6},{"I":float("nan")},
                       {"omega_u":True},{"R_mu":0.},{"soil_type":"E"}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                pair_spectrum_audit(x,y,**dict(base,**change),
                    evaluator=lambda *a,**k:self.fail("invalid input reached evaluator"))

 def test_real_at2_spectral_replay(self):
    import numpy as np
    from components.response_spectrum import site_spectrum_and_scaling as site
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        samples=np.sin(np.arange(201)*.10)*.25
        for path,values in ((x,samples),(y,samples*2)):
            path.write_text("PEER synthetic fixture\nNPTS=201, DT=0.01 SEC\n"+
                            " ".join(format(v,".17g") for v in values)+"\n")
        original=(x.read_bytes(),y.read_bytes())
        r=self.evaluate_pair(x,y,None)
        self.assertFalse(r["spectral_evaluator_injected"])
        for item,values in zip(r["components"],(samples,samples*2)):
            diag=item["spectral_diagnostic"]
            periods=np.asarray(diag["periods_s"])
            tail=int(np.ceil(5*max(periods)/.01))
            ref=site._response_spectrum_scalar(np.concatenate(
                (values*site.GRAVITY_M_S2,np.zeros(tail))),periods,.01,.05)
            np.testing.assert_array_equal(np.asarray(diag["record_Sa_g"]),ref)
            self.assertTrue(diag["period_grid_spans_declared_interval"])
        self.assertEqual((x.read_bytes(),y.read_bytes()),original)

 def test_gui_uses_pair_rejection_not_lower_factor_only(self):
    from unittest.mock import Mock, patch
    from components.response_spectrum.site_spectrum_and_scaling import SpectrumScalingGUI
    app=Mock()
    for key,value in dict(z=".35",imp="1",omega="1.4",rmu="3.5",
                          xfile="x.at2",yfile="y.at2",soil="C",
                          t1x="3",t1y="3",tnx=".15",tny=".12").items():
        getattr(app,key).get.return_value=value
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        result=self.evaluate_pair(x,y,self.factory(3.1,1.1))
        for item in result["components"]:
            diag=item["spectral_diagnostic"]
            diag.update(mean_record_Sa_g=.1,mean_target_Sa_g=.2,
                        **{"within_NBC_0.33_3_limit":diag["candidate_factor"]<=3.})
        with patch("components.response_spectrum.nbc_pair_spectrum_audit.pair_spectrum_audit",
                   return_value=result) as audit:
            SpectrumScalingGUI._scale(app)
            audit.assert_called_once()
            self.assertIn("REJECT PAIR",str(app.output.insert.call_args_list))
            self.assertIn("Pair rejected",str(app.status.set.call_args))

 def test_gui_csv_export_refuses_selected_motion_and_hardlink(self):
    from unittest.mock import Mock, patch
    from components.response_spectrum.site_spectrum_and_scaling import SpectrumScalingGUI
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        alias=Path(d)/"motion_alias.csv"
        targets=[x,y]
        try:
            os.link(y,alias)
        except OSError:
            pass  # Direct source protection is still exercised on this filesystem.
        else:
            targets.append(alias)
        app=Mock()
        app.xfile.get.return_value=str(x)
        app.yfile.get.return_value=str(y)
        for destination in targets:
            with self.subTest(destination=destination):
                before=(x.read_bytes(),y.read_bytes())
                with patch("components.response_spectrum.site_spectrum_and_scaling.filedialog.asksaveasfilename",
                           return_value=str(destination)), patch(
                     "components.response_spectrum.site_spectrum_and_scaling.messagebox.showerror") as error, patch(
                     "OpenSees_Timing_V130.StageTimer"):
                    SpectrumScalingGUI._save(app)
                self.assertEqual((x.read_bytes(),y.read_bytes()),before)
                error.assert_called_once()

 def test_gui_csv_export_preserves_schema_and_source(self):
    import csv
    from unittest.mock import Mock, patch
    from components.response_spectrum.site_spectrum_and_scaling import SpectrumScalingGUI
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        destination=Path(d)/"spectrum.csv"
        before=(x.read_bytes(),y.read_bytes())
        app=Mock()
        app.xfile.get.return_value=str(x)
        app.yfile.get.return_value=str(y)
        with patch("components.response_spectrum.site_spectrum_and_scaling.filedialog.asksaveasfilename",
                   return_value=str(destination)), patch("OpenSees_Timing_V130.StageTimer"):
            SpectrumScalingGUI._save(app)
        self.assertEqual((x.read_bytes(),y.read_bytes()),before)
        with destination.open(encoding="utf-8-sig",newline="") as stream:
            reader=csv.reader(stream)
            self.assertEqual(next(reader),["soil_type","curve","period_s","Ch_T"])
            self.assertEqual(sum(1 for _ in reader),9608)

 def test_registered_matched_pair_never_rescaled(self):
    import hashlib
    from unittest.mock import patch
    from components.response_spectrum.nbc_pair_spectrum_audit import pair_spectrum_audit
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        rows={}
        for path,comp,amp in ((x,"A",.1),(y,"B",.2)):
            path=path.rename(path.with_suffix(".txt"))
            if comp=="A": x=path
            else: y=path
            path.write_text("Time Series Matched Accelerogram\nTime Step: 0.01 s\nTime(sec) Acc(g)\n0 0\n0.01 "+str(amp)+"\n0.02 0\n")
            rows["Kobe",comp]=dict(event="Kobe",component=comp,
                matched_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                matched_dt_s=".01",matched_end_time_s=".02",matched_pga_g=str(amp))
        before=(x.read_bytes(),y.read_bytes())
        with patch("components.nonlinear_time_history.soil_c_nltha_suite.register_rows",return_value=rows):
            with patch("components.inputs.records._read_peer_text_record",
                       side_effect=AssertionError("must use checked snapshot, not a second parser")):
                result=self.evaluate_pair(x,y,None)
            self.assertEqual(result["input_snapshot_binding"],
                "EXACT_PARSED_MATCHED_BYTES_WITH_PRE_POST_DIGESTS")
            self.assertEqual(result["input_kind"],"matched-soil-c")
            self.assertEqual(result["research_field_type"],"Near-field")
            self.assertEqual(result["research_suite_pair_counts"],{"Near-field":6,"Far-field":2})
            self.assertFalse(result["field_classification_independently_verified"])
            self.assertEqual(result["shared_scale_both_components"],1.)
            self.assertIsNone(result["both_component_factors_in_code_range"])
            self.assertFalse(result["original_SeismoMatch_0_33_to_3_scale_logs_verified"])
            self.assertFalse(result["final_nbc_design_approval"])
            self.assertTrue(result["declared_windows_within_registered_interval"])
            self.assertTrue(all(i["independent_candidate_scale"] is None for i in result["components"]))
            self.assertEqual((x.read_bytes(),y.read_bytes()),before)
            with self.assertRaisesRegex(ValueError,"A/B pair"):
                self.evaluate_pair(y,x,None)
            base=dict(soil_type="C",Z=.35,I=1.,omega_u=1.4,R_mu=3.5,
                      t1_x_s=3.6,t1_y_s=3.,tn90_x_s=.15,tn90_y_s=.12)
            r=pair_spectrum_audit(x,y,**base,input_kind="matched-soil-c")
            self.assertFalse(r["declared_windows_within_registered_interval"])
            self.assertEqual(r["additional_spectral_scale"],1.)
            with self.assertRaisesRegex(ValueError,"cannot be treated"):
                pair_spectrum_audit(x,y,**base,input_kind="original")
            with self.assertRaisesRegex(ValueError,"Soil C only"):
                pair_spectrum_audit(x,y,**dict(base,soil_type="D"))
        with self.assertRaisesRegex(ValueError,"Matched SeismoMatch"):
            self.evaluate_pair(x,y,None)

 def test_matched_snapshot_preserves_zero_start_guard(self):
    import hashlib
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        rows={}
        for path,comp,amp in ((x,"A",.1),(y,"B",.2)):
            path.write_text("Time Series Matched Accelerogram\nTime Step: 0.01 s\n"
                            "Time(sec) Acc(g)\n0 .01\n0.01 "+str(amp)+"\n0.02 0\n")
            rows["Kobe",comp]=dict(event="Kobe",component=comp,
                matched_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                matched_dt_s=".01",matched_end_time_s=".02",matched_pga_g=str(amp))
        with patch("components.nonlinear_time_history.soil_c_nltha_suite.register_rows",return_value=rows):
            with self.assertRaisesRegex(ValueError,"zero acceleration"):
                self.evaluate_pair(x,y,None)

 def test_matched_filename_substring_never_enters_original_fit(self):
    from components.response_spectrum.nbc_pair_spectrum_audit import refuse_matched_as_original
    from components.nonlinear_time_history.soil_c_nltha_suite import FIELD_TYPE
    self.assertEqual(sum(v=="Near-field" for v in FIELD_TYPE.values()),6)
    self.assertEqual(sum(v=="Far-field" for v in FIELD_TYPE.values()),2)
    with tempfile.TemporaryDirectory() as d:
        x,y=self.paths(d)
        for name in ("Matched_Kobe.txt","Kobe_MATCHED_A.txt","kobe-matched.txt"):
            with self.subTest(name=name):
                candidate=Path(d)/name
                candidate.write_bytes(x.read_bytes())
                with self.assertRaisesRegex(ValueError,"Matched SeismoMatch"):
                    refuse_matched_as_original(candidate)
                with self.assertRaisesRegex(ValueError,"Matched SeismoMatch"):
                    self.evaluate_pair(candidate,y,lambda *a,**k:self.fail("Matched declaration reached scaling"))
        refuse_matched_as_original(x)

 def test_matched_header_after_prefix_never_enters_original_fit(self):
    from tools.verify_matched_waveforms import parse_matched
    with tempfile.TemporaryDirectory() as folder:
        _, y = self.paths(folder)
        candidate = Path(folder) / "record.txt"
        candidate.write_text(
            "Comment: " + "x" * 4100 + "\n"
            "Time Series Matched Accelerogram\nTime Step: .01 s\n"
            "Time(sec) Acc(g)\n0 0\n.01 .1\n.02 0\n", encoding="utf-8")
        self.assertTrue(parse_matched(candidate)["header_verified"])
        with self.assertRaisesRegex(ValueError, "Matched SeismoMatch"):
            self.evaluate_pair(candidate, y,
                               lambda *args, **kwargs: self.fail("Matched header reached scaling"))

if __name__=="__main__":unittest.main()
