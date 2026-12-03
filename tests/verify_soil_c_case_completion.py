"""Matrix completeness is deliberately stricter than an optimum claim."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from tools.audit_soil_c_case_completion import audit_matrix, inspect_case


class MatrixAuditTests(unittest.TestCase):
    def test_empty_112_matrix_never_claims_optimum(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            manifest=root/"matrix.csv"
            with manifest.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=[
                    "variant","limit_state","earthquake","output_directory"])
                w.writeheader()
                for i in range(7):
                    for state in ("ULS","SLS"):
                        for event in ("Gorkha","Landers","Northridge","Kobe",
                                      "Kocaeli","Chi-Chi","Hector Mine","Loma Prieta"):
                            w.writerow(dict(variant=f"M{i}",limit_state=state,
                                            earthquake=event,
                                            output_directory=str(root/f"M{i}"/state/event)))
            report=audit_matrix(manifest)
            self.assertEqual(report["expected_analyses"],224)
            self.assertEqual(report["state_counts"]["NOT_RUN"],224)
            self.assertFalse(report["optimum_selected"])
    def test_exploratory_full_record_not_design_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)/"XY";d.mkdir()
            source=dict(variant_id="M0",limit_state="ULS",pair_id="Kobe",orientation="XY",
                        record_sha256="a"*64,model_sha256="b"*64,
                        diagnostic_excitation="XY",
                        peak_roof_UX_m=1,peak_roof_UY_m=1,
                        max_story_drift_X=.01,max_story_drift_Y=.01,
                        peak_base_shear_X_kN=1,peak_base_shear_Y_kN=1,
                        peak_roof_torsion_rad=0.01)
            (d/"Case_Summary.json").write_text(json.dumps(source))
            (d/"Accepted_History_Completion_Gate.json").write_text(json.dumps({
                "status":"FULL_DURATION_NUMERIC_SCREEN",
                "full_record_completed":True,"accepted_channels_finite":True,
                "full_record_duration_s":1.0,"requested_duration_s":1.0,
                "achieved_time_s":1.0,"accepted_states":3}))
            result=inspect_case(d.parent,"M0","ULS","Kobe","XY")
            self.assertEqual(result["status"],"INCOMPLETE")
            self.assertIn("history",result["reason"])
            history=d/"Building_Nonlinear_history.csv"
            history.write_text('time_s,roof_ux_m\n0,nan\n1,"unclosed\n', encoding="utf-8")
            malformed = inspect_case(d.parent, "M0", "ULS", "Kobe", "XY")
            self.assertEqual(malformed["status"], "INCOMPLETE")
            self.assertIn("unexpected end of data", malformed["reason"])
            for invalid_trace in (
                "time_s,roof_ux_m\n0,0\n.25,.2\n.5,1\n",
                "time_s,roof_ux_m\n0,0\n.5,nan\n1,1\n",
                "time_s,roof_ux_m\n0,0\n1,1\n",
                "time_s,roof_ux_m,roof_ux_m\n0,0,0\n.5,.2,.2\n1,1,1\n",
            ):
                with self.subTest(trace=invalid_trace):
                    history.write_text(invalid_trace,encoding="utf-8")
                    result=inspect_case(d.parent,"M0","ULS","Kobe","XY")
                    self.assertEqual(result["status"],"INCOMPLETE")
            history.write_text("time_s,roof_ux_m\n0,0\n.5,.2\n1,1\n",encoding="utf-8")
            result=inspect_case(d.parent,"M0","ULS","Kobe","XY")
            self.assertEqual(result["status"],"RESEARCH_ONLY_FULL_RECORD")
            source["orientation"]="YX"
            (d/"Case_Summary.json").write_text(json.dumps(source))
            result=inspect_case(d.parent,"M0","ULS","Kobe","XY")
            self.assertEqual(result["status"],"INCOMPLETE")

    def test_unverified_digest_and_fabricated_duration_are_not_completed(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)/"XY"
            d.mkdir()
            summary=dict(variant_id="M0",limit_state="ULS",pair_id="Kobe",
                         orientation="XY",record_sha256="a"*64,
                         model_sha256="b"*64,diagnostic_excitation="XY",
                         peak_roof_UX_m=1,peak_roof_UY_m=1,
                         max_story_drift_X=.01,max_story_drift_Y=.01,
                         peak_base_shear_X_kN=1,peak_base_shear_Y_kN=1,
                         peak_roof_torsion_rad=.01)
            gate=dict(status="FULL_DURATION_NUMERIC_SCREEN",
                      full_record_completed=True,accepted_channels_finite=True,
                      full_record_duration_s=45.29,requested_duration_s=45.29,
                      achieved_time_s=45.29,accepted_states=2)
            summary_path=d/"Case_Summary.json"
            gate_path=d/"Accepted_History_Completion_Gate.json"
            (d/"Building_Nonlinear_history.csv").write_text(
                "time_s,roof_ux_m\n0,0\n45.29,1\n",encoding="utf-8")
            def audit():
                summary_path.write_text(json.dumps(summary))
                gate_path.write_text(json.dumps(gate))
                return inspect_case(d.parent,"M0","ULS","Kobe","XY")
            self.assertEqual(audit()["status"],"RESEARCH_ONLY_FULL_RECORD")
            summary["record_sha256"]="Z"*64
            self.assertEqual(audit()["status"],"INCOMPLETE")
            summary["record_sha256"]="a"*64
            gate["achieved_time_s"]=.1
            invalid=audit()
            self.assertEqual(invalid["status"],"INCOMPLETE")
            self.assertIn("duration",invalid["reason"])
            gate["achieved_time_s"]=45.29
            gate["accepted_states"]=1
            self.assertEqual(audit()["status"],"INCOMPLETE")
            for invalid_count in (True, 2.9, "200", None):
                gate["accepted_states"]=invalid_count
                self.assertEqual(audit()["status"],"INCOMPLETE")

class MatrixIdentityTests(unittest.TestCase):
    def setUp(self):
        from hashlib import sha256
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.manifest=self.root/"matrix.csv"
        self.events=("Gorkha","Landers","Northridge","Kobe","Kocaeli",
                     "Chi-Chi","Hector Mine","Loma Prieta")
        with self.manifest.open("w",newline="") as stream:
            writer=csv.writer(stream)
            writer.writerow(["variant","limit_state","earthquake","output_directory"])
            for i in range(7):
                for state in ("ULS","SLS"):
                    for event in self.events:
                        root=self.root/f"M{i}"/state/event
                        writer.writerow([f"M{i}",state,event,str(root)])
                        for orientation in ("XY","YX"):
                            d=root/orientation
                            d.mkdir(parents=True)
                            summary=dict(variant_id=f"M{i}",limit_state=state,
                                pair_id=event,orientation=orientation,diagnostic_excitation="XY",
                                model_sha256=sha256(f"M{i}/{state}".encode()).hexdigest(),
                                record_sha256=sha256(f"{state}/{event}".encode()).hexdigest(),
                                peak_roof_UX_m=1,peak_roof_UY_m=1,
                                max_story_drift_X=.01,max_story_drift_Y=.01,
                                peak_base_shear_X_kN=1,peak_base_shear_Y_kN=1,
                                peak_roof_torsion_rad=.01)
                            (d/"Case_Summary.json").write_text(json.dumps(summary))
                            self.write_duration(d,1.)

    def write_duration(self,d,duration):
        gate=dict(status="FULL_DURATION_NUMERIC_SCREEN",full_record_completed=True,
                  accepted_channels_finite=True,full_record_duration_s=duration,
                  requested_duration_s=duration,achieved_time_s=duration,accepted_states=2)
        (d/"Accepted_History_Completion_Gate.json").write_text(json.dumps(gate))
        (d/"Building_Nonlinear_history.csv").write_text(f"time_s,roof_ux_m\n0,0\n{duration},1\n")

    def change_summary(self,d,**changes):
        path=d/"Case_Summary.json"
        data=json.loads(path.read_text())
        data.update(changes)
        path.write_text(json.dumps(data))

    def test_consistent_matrix_is_counted_but_not_approved(self):
        report=audit_matrix(self.manifest)
        self.assertEqual(report["completed_research_only"],224)
        self.assertFalse(report["optimum_selected"])
        self.assertFalse(report["nbc_compliance_verified"])

    def test_pair_fingerprint_conflict_blocks_entire_state_event_group(self):
        self.change_summary(self.root/"M1"/"ULS"/"Kobe"/"YX",record_sha256="a"*64)
        report=audit_matrix(self.manifest)
        self.assertEqual(report["completed_research_only"],210)
        self.assertEqual(report["state_counts"]["INCOMPLETE"],14)
        self.assertTrue(all("record" in r.get("reason","") for r in report["results"]
                            if r["status"]=="INCOMPLETE"))

    def test_pair_duration_conflict_blocks_entire_state_event_group(self):
        self.write_duration(self.root/"M1"/"ULS"/"Kobe"/"YX",2.)
        report=audit_matrix(self.manifest)
        self.assertEqual(report["completed_research_only"],210)
        self.assertEqual(report["state_counts"]["INCOMPLETE"],14)

    def test_model_fingerprint_conflict_blocks_entire_variant_state_group(self):
        self.change_summary(self.root/"M1"/"ULS"/"Kobe"/"YX",model_sha256="b"*64)
        report=audit_matrix(self.manifest)
        self.assertEqual(report["completed_research_only"],208)
        self.assertEqual(report["state_counts"]["INCOMPLETE"],16)

    def test_duplicate_source_under_distinct_event_labels_blocks_both(self):
        for i in range(7):
            for orientation in ("XY","YX"):
                a=self.root/f"M{i}"/"ULS"/"Kobe"/orientation
                b=self.root/f"M{i}"/"ULS"/"Landers"/orientation
                self.change_summary(b,record_sha256=json.loads((a/"Case_Summary.json").read_text())["record_sha256"])
        report=audit_matrix(self.manifest)
        self.assertEqual(report["completed_research_only"],196)
        self.assertEqual(report["state_counts"]["INCOMPLETE"],28)

    def test_duplicate_model_under_distinct_variant_labels_blocks_both(self):
        for event in self.events:
            for orientation in ("XY","YX"):
                a=self.root/"M0"/"ULS"/event/orientation
                b=self.root/"M1"/"ULS"/event/orientation
                self.change_summary(b,model_sha256=json.loads((a/"Case_Summary.json").read_text())["model_sha256"])
        report=audit_matrix(self.manifest)
        self.assertEqual(report["completed_research_only"],192)
        self.assertEqual(report["state_counts"]["INCOMPLETE"],32)

    def test_boolean_and_negative_peak_metrics_are_incomplete(self):
        d=self.root/"M0"/"ULS"/"Kobe"/"XY"
        for value in (True,-.1):
            with self.subTest(value=value):
                self.change_summary(d,peak_roof_UX_m=value)
                self.assertEqual(inspect_case(d.parent,"M0","ULS","Kobe","XY")["status"],"INCOMPLETE")


if __name__=="__main__":
    unittest.main()
