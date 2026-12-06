"""Readiness checks for actual measured FVD data; no synthetic calibration claim."""
import csv
import tempfile
import unittest
from pathlib import Path
from importlib.machinery import SourceFileLoader
from unittest.mock import patch
from types import SimpleNamespace
SRC=Path(__file__).resolve().parents[1]/"09_CALIBRATE_FVD_FROM_TEST.py"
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
        def prepared_response(prepared, initial_force, *parameters):
            _, blocks = prepared
            self.assertEqual(len(blocks), 1)
            _, _, _, times, velocity = blocks[0]
            return response(times, velocity, initial_force, *parameters)
        with patch.object(m, "_solve_prepared_maxwell", side_effect=prepared_response), \
             patch.object(m, "maxwell_force", side_effect=response), \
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


    def test_duplicate_and_malformed_headers_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            for header, row in (
                ("time_s,displacement_m,force_kN,force_kN", "0,0,0,0"),
                ("time_s,displacement_m,force_kN", "0,0,0,0"),
                ("time_s,displacement_m,force_kN", "0,0"),
            ):
                with self.subTest(header=header,row=row):
                    p.write_text(header+"\n"+row+"\n")
                    with self.assertRaises(ValueError):
                        m.read_experiment(p)

    def test_linear_maxwell_constant_velocity_analytical_solution(self):
        import numpy as np
        t=np.linspace(0.,2.,101)
        K,Cd,v,f0=1000.,200.,.04,-3.
        expected=Cd*v+(f0-Cd*v)*np.exp(-K*t/Cd)
        actual=m.maxwell_force(t,np.full_like(t,v),f0,K,Cd,1.)
        np.testing.assert_allclose(actual,expected,rtol=3e-5,atol=3e-5)
        for ts,vs in (([0.,0.],[1.,1.]),([0.,1.],[1.]),([0.,1.],[1.,float("nan")])):
            with self.assertRaises(ValueError):
                m.maxwell_force(ts,vs,0.,K,Cd,1.)

    def test_linear_maxwell_resolves_a_short_sampled_velocity_pulse(self):
        import numpy as np

        stiffness, coefficient, peak_velocity = 1000., 200., .1
        decay = stiffness / coefficient
        for half_width, extra_sample in ((.01, None), (.013, 1e-6)):
            with self.subTest(half_width=half_width, extra_sample=extra_sample):
                time = np.linspace(0., 2., 201)
                time[19:22] = .20 + half_width * np.array([-1., 0., 1.])
                velocity = np.zeros_like(time)
                velocity[20] = peak_velocity
                pulse_end = time[21]
                if extra_sample is not None:
                    # A very short interval in the force-decay tail forces the
                    # solver to carry a nonzero state across block boundaries.
                    time = np.insert(time, 101, time[100] + extra_sample)
                    velocity = np.insert(velocity, 101, 0.)

                # Integrate K*v(s)*exp(-decay*(pulse_end-s)) over the two ramps.
                force_at_pulse_end = (
                    stiffness * peak_velocity / (half_width * decay**2)
                    * np.expm1(-decay * half_width)**2
                )
                after_pulse = time >= pulse_end
                expected = force_at_pulse_end * np.exp(-decay * (time[after_pulse] - pulse_end))
                actual = m.maxwell_force(time, velocity, 0., stiffness, coefficient, 1.)
                np.testing.assert_allclose(actual[after_pulse], expected, rtol=3e-5, atol=3e-5)

    def test_source_digest_binds_parsed_snapshot_and_curve_sign(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"measured.csv"
            raw=("time_s,displacement_m,force_kN\n"+
                 "".join(f"{i*.01},{i*.001},{-i}\n" for i in range(40))).encode()
            p.write_bytes(raw)
            def fit(data):
                # Simulate source mutation after parsing, not actual test data.
                p.write_bytes(b"changed after read")
                return dict(status="MEASURED_DATA_FITTED_NOT_INDEPENDENTLY_VALIDATED",
                    load_cell_sign_to_internal=-1,fitted_series=[float(i) for i in range(40)])
            out=root/"output"
            with patch.object(m,"fit_measured_fvd",side_effect=fit):
                self.assertEqual(m.main([str(p),"--output",str(out)]),0)
            report=json.loads((out/"FVD_Calibration_Report.json").read_text())
            self.assertEqual(report["source_sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(report["source_hash_basis"],"EXACT_PARSED_CSV_BYTES")
            self.assertFalse(report["valid_for_building"])
            with (out/"FVD_Measured_vs_Maxwell.csv").open(newline="") as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(float(rows[-1]["measured_force_kN"]),-39.)
            self.assertEqual(float(rows[-1]["measured_internal_force_kN"]),39.)
            self.assertEqual(float(rows[-1]["simulated_internal_force_kN"]),39.)

    def test_direct_fit_rejects_bad_shapes_before_optimization(self):
        import numpy as np
        t=np.arange(40)*.01
        for update in ({"force_kN":t[:-1]}, {"velocity_m_s":np.full(40,np.nan)},
                       {"time_s":t[::-1]}, {"displacement_m":t.reshape(40,1)}):
            with self.subTest(update=list(update)),self.assertRaises(ValueError):
                m.fit_measured_fvd(dict(dict(time_s=t,displacement_m=t,force_kN=t),**update))

    def test_prepared_history_is_immutable_and_reusable(self):
        import numpy as np
        t=np.linspace(0.,.5,51)
        t=np.insert(t,25,t[24]+.00001)
        v=.04*np.sin(10*t)
        expected=m.maxwell_force(t,v,0.,1000.,200.,.3)
        prepared=m._prepare_maxwell_history(t,v)
        t[:]=0.;v[:]=0.
        self.assertGreater(len(prepared[1]),1)
        for initial in (0.,-2.):
            actual=m._solve_prepared_maxwell(prepared,initial,1000.,200.,.3)
            if initial==0.:
                np.testing.assert_array_equal(actual,expected)
            self.assertEqual(actual[0],initial)
        np.testing.assert_array_equal(m._solve_prepared_maxwell(prepared,0.,1000.,200.,.3),expected)

    def test_previous_output_bundle_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"source.csv";out=root/"output";out.mkdir()
            p.write_text("time_s,displacement_m,force_kN\n"+"".join(f"{i},{i},{i}\n" for i in range(40)))
            report=out/"FVD_Calibration_Report.json";report.write_text("old evidence")
            with patch.object(m,"fit_measured_fvd",side_effect=AssertionError("must not fit")):
                with self.assertRaisesRegex(FileExistsError,"fresh empty"):
                    m.main([str(p),"--output",str(out)])
            self.assertEqual(report.read_text(),"old evidence")

    def test_invalid_independent_bounds_fail_before_input_read(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(m,"fit_measured_fvd",side_effect=AssertionError("must not fit")):
                with self.assertRaises(SystemExit):
                    m.main([str(root/"absent.csv"),"--output",str(root/"output"),
                        "--validation-csv",str(root/"other.csv"),"--training-test-id","A",
                        "--validation-test-id","B","--validation-citation","test",
                        "--validation-sign","1","--validation-initial-force-kn","0",
                        "--maximum-nrmse","nan","--maximum-peak-error",".1","--maximum-work-error",".1"])
            self.assertFalse((root/"output").exists())


def test_prepared_maxwell_benchmark():
    """Git-pinned direct ODE comparison; synthetic loading, not device tests."""
    import os,json,platform,statistics,subprocess,time
    import numpy as np
    import pytest
    if os.environ.get("RUN_FVD_CALIBRATION_BENCHMARK")!="1":
        pytest.skip("Opt-in Maxwell preparation benchmark")
    baseline="fdd3820739f9be48dd6a50abd88c58bebaf3576c"
    raw=subprocess.check_output(["git","show",baseline+":09_CALIBRATE_FVD_FROM_TEST.py"],cwd=SRC.parent)
    ns={"__name__":"_fvd_baseline","__file__":str(SRC)}
    exec(compile(raw,"baseline/fvd.py","exec"),ns)
    t=np.linspace(0.,.5,101)
    t=np.insert(t,50,t[49]+.00001)
    v=.04*np.sin(10*t)
    params=[(1000.,200.,.3),(1200.,210.,.5),(900.,180.,1.)]
    prepared=m._prepare_maxwell_history(t,v)
    times={"legacy":[],"prepared":[]}
    for i in range(7):
        result={}
        for name in (("legacy","prepared") if i%2==0 else ("prepared","legacy")):
            start=time.perf_counter()
            result[name]=[ns["maxwell_force"](t,v,0.,*p) if name=="legacy"
                          else m._solve_prepared_maxwell(prepared,0.,*p) for p in params]
            times[name].append(time.perf_counter()-start)
        for a,b in zip(result["legacy"],result["prepared"]):
            np.testing.assert_array_equal(a,b)
    print("FVD_CALIBRATION_BENCHMARK="+json.dumps(dict(
        baseline=baseline,samples=len(t),repetitions=7,parameter_sets=len(params),
        median_seconds={k:statistics.median(v) for k,v in times.items()},
        exact_force_equivalence=True,python=platform.python_version(),
        platform=platform.platform(),experimental_validation="NOT_VERIFIED"),sort_keys=True))


if __name__=="__main__":
    unittest.main()
