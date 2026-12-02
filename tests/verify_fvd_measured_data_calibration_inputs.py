"""Readiness checks for actual measured FVD data; no synthetic calibration claim."""
import csv
import tempfile
import unittest
from pathlib import Path
from importlib.machinery import SourceFileLoader
from unittest.mock import patch
from types import SimpleNamespace
SRC=Path(__file__).resolve().parents[1]/"30_CALIBRATE_FVD_FROM_TEST.py"
m=SourceFileLoader("fvd_calibration_cli",str(SRC)).load_module()
class Tests(unittest.TestCase):
    def test_reject_missing_measured_data(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            p.write_text("time_s,displacement_m,force_kN\n")
            with self.assertRaisesRegex(ValueError,"40"):
                m.read_experiment(p)
    def test_nonfinite_data_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            with p.open("w",newline="") as f:
                w=csv.writer(f);w.writerow(["time_s","displacement_m","force_kN"])
                for i in range(40):
                    w.writerow([i*.01,i*.001,float("nan") if i==10 else i])
            with self.assertRaisesRegex(ValueError,"Nonfinite"):
                m.read_experiment(p)
    def test_valid_csv_data_reads(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            with p.open("w",newline="") as f:
                w=csv.writer(f);w.writerow(["time_s","displacement_m","force_kN"])
                for i in range(40):
                    w.writerow([i*.01,i*.001,i*.1])
            self.assertEqual(len(m.read_experiment(p)["time_s"]),40)
    def test_outputs_cannot_replace_measured_data(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            measured="time_s,displacement_m,force_kN\n"+"".join(f"{i},{i},{i}\n" for i in range(40))
            fitted=dict(status="MEASURED_DATA_FITTED_NOT_INDEPENDENTLY_VALIDATED",
                        fitted_series=[0.0]*40)
            for name in ("FVD_Measured_vs_Maxwell.csv","FVD_Calibration_Report.json"):
                with self.subTest(name=name),patch.object(m,"fit_measured_fvd",return_value=fitted):
                    source=root/name
                    source.write_text(measured,encoding="utf-8")
                    with self.assertRaisesRegex(ValueError,"overwrite input"):
                        m.main([str(source),"--output",str(root)])
                    self.assertEqual(source.read_text(encoding="utf-8"),measured)

    def test_load_cell_sign_is_selected_without_optimizing_against_holdout_error(self):
        import numpy as np

        time = np.arange(40) * .01
        data = {"time_s": time, "displacement_m": time, "force_kN": 10.0 + time}

        def response(times, velocity, initial_force, *parameters):
            if len(times) == 30:
                np.testing.assert_allclose(velocity, 1.0)
            if initial_force > 0:
                return 10.0 + times - np.where(times < .30, 0., 8.)
            return -(10.0 + times) + np.where(times < .30, 1., 0.)

        def optimize(function, start, **kwargs):
            return SimpleNamespace(x=start, nfev=1, success=True)

        data["displacement_m"] = time.copy()
        data["displacement_m"][30:] += 10
        with patch.object(m, "maxwell_force", side_effect=response), \
             patch("scipy.optimize.least_squares", side_effect=optimize):
            result = m.fit_measured_fvd(data)
        self.assertEqual(result["load_cell_sign_to_internal"], 1)
        self.assertEqual(result["train_rmse_kN"], 0.0)
        self.assertEqual(result["holdout_rmse_kN"], 8.0)

    def test_holdout_excitation_cannot_qualify_a_flat_training_interval(self):
        import numpy as np

        time = np.arange(40) * .01
        data = {"time_s": time, "displacement_m": np.maximum(time - .30, 0.0),
                "force_kN": 10.0 * np.maximum(time - .30, 0.0)}
        with self.assertRaisesRegex(ValueError, "Training interval"):
            m.fit_measured_fvd(data)


    def test_independent_prediction_uses_declared_initial_force_and_no_refit(self):
        data={"time_s":[0.,1.,2.],"displacement_m":[0.,.1,0.],
              "force_kN":[0.,-10.,0.],"velocity_m_s":[.1,0.,-.1]}
        fitted=dict(K_kN_m=1000.,Cd_kN_s_per_m_power_alpha=100.,alpha=1.)
        with patch.object(m,"maxwell_force",return_value=[0.,10.,0.]) as solver, \
             patch.object(m,"fit_measured_fvd",side_effect=AssertionError("refitting prohibited")):
            result,pred=m.validate_independent_fvd(data,fitted,force_sign=-1,
                initial_force_kN=0.,maximum_nrmse=.01,maximum_peak_error=.01,maximum_work_error=.01)
        self.assertEqual(solver.call_args.args[2:],(0.,1000.,100.,1.))
        self.assertTrue(result["comparison_within_declared_bounds"])
        self.assertEqual(result["normalized_force_rmse"],0.)
        self.assertFalse(result["experiment_validated"])
        self.assertFalse(result["valid_for_building"])

    def test_independent_force_sign_cannot_be_selected_to_minimize_error(self):
        data={"displacement_m":[0.,.1,0.],"force_kN":[0.,-10.,0.]}
        result=m.compare_independent_history(data,[0.,10.,0.],force_sign=1,
            initial_force=0.,maximum_nrmse=.01,maximum_peak_error=.01,maximum_work_error=.01)
        self.assertFalse(result["comparison_within_declared_bounds"])
        self.assertGreater(result["normalized_force_rmse"],1.)
        self.assertEqual(result["relative_peak_force_error"],0.)

    def test_independent_work_comparison_does_not_divide_by_zero_net_work(self):
        data={"displacement_m":[0.,.1,0.],"force_kN":[0.,10.,0.]}
        result=m.compare_independent_history(data,[0.,10.,0.],force_sign=1,
            initial_force=0.,maximum_nrmse=0.,maximum_peak_error=0.,maximum_work_error=0.)
        self.assertEqual(result["measured_signed_work_kNm"],0.)
        self.assertEqual(result["measured_absolute_incremental_work_kNm"],1.)
        self.assertTrue(result["comparison_within_declared_bounds"])

    def test_independent_identical_file_rejected_before_fit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"measured.csv";q=Path(d)/"duplicate.csv"
            p.write_text("time_s,displacement_m,force_kN\n")
            q.write_bytes(p.read_bytes())
            with patch.object(m,"fit_measured_fvd",side_effect=AssertionError("must not fit")):
                with self.assertRaises(SystemExit):
                    m.main([str(p),"--output",d,"--validation-csv",str(q),
                        "--training-test-id","A","--validation-test-id","B","--validation-citation","test",
                        "--validation-sign","1","--validation-initial-force-kn","0",
                        "--maximum-nrmse",".1","--maximum-peak-error",".1","--maximum-work-error",".1"])

    def test_independent_comparison_invalid_bounds_rejected(self):
        data={"displacement_m":[0.,.1,0.],"force_kN":[0.,10.,0.]}
        for bound in (float("nan"),-1.,True):
            with self.assertRaises(ValueError):
                m.compare_independent_history(data,[0.,10.,0.],force_sign=1,
                    initial_force=0.,maximum_nrmse=bound,maximum_peak_error=0.,maximum_work_error=0.)

if __name__=="__main__":
    unittest.main()
