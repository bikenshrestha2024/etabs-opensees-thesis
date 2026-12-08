"""Solver-free mock FVD and BRB response mapping tests."""
import json
import csv
import runpy
import sys
import tempfile
import unittest
from types import ModuleType
from pathlib import Path
from unittest.mock import patch
from components.nonlinear_time_history.device_recording import (
active_device_catalog,baseline_axial_projection,device_sample,prepare_device_sampler,
summarize_device_demands)
class Ops:
    def nodeDisp(self,n):return [0.1 if n==2 else 0.,0,0]
    def nodeVel(self,n):return [.02 if n==2 else 0.,0,0]
    def eleResponse(self,tag,response):return [25.]
    def getTime(self):return .005
class Tests(unittest.TestCase):
    def test_isolated_device_curve_distinguishes_crossings_and_touches(self):
        launcher = Path(__file__).resolve().parents[1] / '11_NATIVE_DEVICE_BENCHMARK.py'
        diagnostic = runpy.run_path(str(launcher))['_force_displacement_evidence']
        values = [(-1., -3.), (0., 0.), (-1., -3.), (1., 5.), (0., -1.), (-1., -3.)]
        rows = [dict(time_s=i, displacement_m=u, force=f) for i, (u, f) in enumerate(values)]
        result = diagnostic(rows, 'force')
        self.assertEqual(result['zero_stroke_crossings'], [
            dict(time_s=2.5, force_kN=1., direction='INCREASING'),
            dict(time_s=4, force_kN=-1., direction='DECREASING'),
        ])
        self.assertEqual(result['max_opposite_direction_force_gap_kN'], 2.)
        self.assertEqual(result['signed_force_displacement_work_kNm'], 2.)
        self.assertIsNone(diagnostic(rows[:3], 'force')['max_opposite_direction_force_gap_kN'])

    def test_isolated_brb_yield_requires_verified_material_order_and_geometry(self):
        launcher = Path(__file__).resolve().parents[1] / '11_NATIVE_DEVICE_BENCHMARK.py'
        diagnostic = runpy.run_path(str(launcher))['_brb_strain_evidence']
        params = dict(Fy=300., E0=200000., core_area_m2=0.01, yielding_length_m=2.)
        rows = [dict(time_s=t, displacement_m=2.*strain, axialForce_value=stress*.01,
                     material_raw_response_1=stress, material_raw_response_2=strain)
                for t, strain, stress in ((.01, .001, 200.), (.02, -.002, -301.))]
        result = diagnostic(rows, params)
        self.assertEqual(result['nominal_yield_strain'], .0015)
        self.assertEqual(result['first_nominal_yield_strain_sample_s'], .02)
        self.assertAlmostEqual(result['max_abs_strain_minus_stress_over_E'], .000495)
        self.assertIsNone(diagnostic(rows[:1], params)['first_nominal_yield_strain_sample_s'])
        rows[1]['material_raw_response_2'] = None
        self.assertEqual(diagnostic(rows, params), {'status': 'MATERIAL_RESPONSE_UNVERIFIED'})

    def test_mapping(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,"OpenSees_Element_Overrides_V125.json").write_text(json.dumps(
                dict(active=True,assignments={"FRAME:B1":{"target":"FVD_MAXWELL"}})))
            out=active_device_catalog(d,[dict(object="B1",nodes=[1,2])])
            self.assertEqual(out[0]["tag"],100001)

    def test_active_device_must_resolve_exactly_once(self):
        device = {"target": "FVD_MAXWELL"}
        brace = dict(object="B1", nodes=[1, 2], category="BRACE")
        for assignments, frames, error in (
            ({"FRAME:missing": device}, [brace], "Unresolved or shadowed"),
            ({"FRAME:B1": device}, [brace, dict(brace, nodes=[2, 3])], "Segmented brace"),
            ({"SOLVER:100001": device}, [brace], "source binding"),
            ({"FRAME:B1": device, "SOLVER:100001": {"target": "KEEP_SOURCE_ELASTIC"}},
             [brace], "Unresolved or shadowed"),
        ):
            with self.subTest(assignments=assignments):
                with self.assertRaisesRegex(ValueError, error):
                    active_device_catalog(".", frames, scenario=dict(active=True, assignments=assignments))
    def test_sampler(self):
        d=dict(tag=100001,node_i=1,node_j=2,source_frame="B1",kind="FVD")
        nodes={"1":[0,0,0],"2":[1,0,0]}
        self.assertAlmostEqual(baseline_axial_projection(Ops(),d,nodes),.1)
        r=device_sample(Ops(),d,nodes,0)
        self.assertAlmostEqual(r["relative_velocity_m_s"],.02)
        self.assertFalse(summarize_device_demands([r])[0]["energy_sign_approved"])
    def test_prepared_recorder_matches_live_samples_and_queries(self):
        class LiveOps(Ops):
            def __init__(self):
                self.t = 0.0
                self.calls = []
            def getTime(self):
                self.calls.append(("time",))
                return self.t
            def nodeDisp(self, n):
                self.calls.append(("disp", n))
                return [n*.01 + self.t*n*.02, -n*self.t*.03, n*.04]
            def nodeVel(self, n):
                self.calls.append(("vel", n))
                return [n*.02, -n*.03, 0.]
            def eleResponse(self, tag, response):
                self.calls.append(("force", tag, response))
                return [-25.0*self.t] if response == "basicForce" else 85.*self.t

        nodes = {"1": [0., 1., 2.], "2": [3., -2., 5.]}
        for kind in ("FVD", "BRB"):
            with self.subTest(kind=kind):
                d = dict(tag=100001, node_i=1, node_j=2, source_frame="B1", kind=kind)
                a, b = LiveOps(), LiveOps()
                baseline = baseline_axial_projection(a, d, nodes)
                sampler = prepare_device_sampler(b, d, nodes)
                self.assertEqual(a.calls, b.calls)
                old, new = [], []
                for time in (.005, .0125, .02, .035):
                    a.t = b.t = time
                    old.append(device_sample(a, d, nodes, baseline))
                    new.append(sampler())
                self.assertEqual(new, old)
                self.assertEqual(a.calls, b.calls)
                self.assertEqual(summarize_device_demands(new), summarize_device_demands(old))

    def test_prepared_axis_is_case_local_and_checks_each_live_sample(self):
        from unittest.mock import patch
        from components.nonlinear_time_history import device_recording as recording
        d = dict(tag=100001, node_i=1, node_j=2, source_frame="B1", kind="FVD")
        nodes = {"1": [0.,0.,0.], "2": [1.,0.,0.]}
        ops = Ops()
        with patch.object(recording, "_axis", wraps=recording._axis) as axis:
            old = prepare_device_sampler(ops, d, nodes)
            self.assertEqual(old()["relative_velocity_m_s"], .02)
            self.assertEqual(old()["relative_velocity_m_s"], .02)
            self.assertEqual(axis.call_count, 1)
            nodes["2"] = [0.,1.,0.]
            fresh = prepare_device_sampler(ops, d, nodes)
            self.assertEqual(fresh()["relative_velocity_m_s"], 0.)
            self.assertEqual(old()["relative_velocity_m_s"], .02)
            self.assertEqual(axis.call_count, 2)
        with patch.object(ops, "eleResponse", return_value=[]):
            with self.assertRaisesRegex(ValueError, "expected scalar"):
                old()
        with patch.object(ops, "nodeVel", return_value=[float("nan"),0.,0.]):
            with self.assertRaisesRegex(ValueError, "Nonfinite"):
                old()
        with self.assertRaisesRegex(ValueError, "invalid initial length"):
            prepare_device_sampler(ops, d, {"1": [0.,0.,0.], "2": [0.,0.,0.]})

    def test_missing_force_blocks(self):
        class Bad(Ops):
            def eleResponse(self,tag,response):return []
        with self.assertRaisesRegex(ValueError,"expected scalar"):
            device_sample(Bad(),dict(tag=1,node_i=1,node_j=2,source_frame="B1",kind="FVD"),
                          {"1":[0,0,0],"2":[1,0,0]},0)

    def test_failed_device_steps_return_nonzero_and_keep_report(self):
        launcher=Path(__file__).resolve().parents[1]/"11_NATIVE_DEVICE_BENCHMARK.py"
        openseespy=ModuleType("openseespy")
        ops=ModuleType("openseespy.opensees")
        ops.version=lambda: "synthetic"
        ops.analyze=lambda *_: -4
        ops.__getattr__=lambda name: (lambda *_: None)
        openseespy.opensees=ops
        modules={"openseespy":openseespy,"openseespy.opensees":ops}
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,modules):
            status=runpy.run_path(str(launcher))["main"](["--output",d])
            report=json.loads((Path(d)/"Native_Device_Benchmark_Report.json").read_text())
            self.assertNotEqual(status,0)
            self.assertEqual(report["status"],"FAILED_NATIVE_STEP")
            self.assertEqual([case["return_code"] for case in report["cases"]],[-4,-4])

    def test_missing_required_recorder_keeps_report_and_returns_nonzero(self):
        launcher = Path(__file__).resolve().parents[1] / "11_NATIVE_DEVICE_BENCHMARK.py"
        openseespy = ModuleType("openseespy")
        ops = ModuleType("openseespy.opensees")
        ops.version = lambda: "synthetic"
        time = 0.0
        def analyze(steps, dt):
            nonlocal time
            time += steps * dt
            return 0

        def wipe():
            nonlocal time
            time = 0.0

        ops.analyze = analyze
        ops.getTime = lambda: time
        ops.wipe = wipe
        ops.nodeDisp = ops.nodeVel = lambda *_: 0.0
        ops.eleResponse = lambda *_: []
        ops.__getattr__ = lambda name: lambda *_: None
        openseespy.opensees = ops
        modules = {"openseespy": openseespy, "openseespy.opensees": ops}
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules, modules):
            status = runpy.run_path(str(launcher))["main"](["--output", d])
            report = json.loads((Path(d) / "Native_Device_Benchmark_Report.json").read_text())
            self.assertEqual(report["status"], "RECORDER_UNSUPPORTED")
            self.assertNotEqual(status, 0)
            with Path(report["cases"][0]["history_csv"]).open(newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 1000)

    def test_material_query_reaches_element_with_all_arguments(self):
        launcher = Path(__file__).resolve().parents[1] / "11_NATIVE_DEVICE_BENCHMARK.py"
        class Recorder:
            def eleResponse(self, tag, *query):
                if (tag, query) == (20, ("material", "1", "stressStrain")):
                    return [12.0, 0.004]
                return []

        query = runpy.run_path(str(launcher))["_query"]
        self.assertEqual(query(Recorder(), 20, "material 1 stressStrain")["values"],
                         [12.0, 0.004])

    def test_nonfinite_nodal_response_is_not_an_accepted_sample(self):
        launcher = Path(__file__).resolve().parents[1] / "11_NATIVE_DEVICE_BENCHMARK.py"
        ops = ModuleType("openseespy.opensees")
        ops.analyze = lambda *_: 0
        ops.getTime = lambda: .002
        ops.nodeDisp = lambda *_: float("nan")
        ops.nodeVel = lambda *_: 0.0
        ops.eleResponse = lambda *_: [1.0]
        ops.__getattr__ = lambda name: lambda *_: None
        with tempfile.TemporaryDirectory() as d:
            result = runpy.run_path(str(launcher))["_case"](ops,"FVD",Path(d))
        self.assertEqual(result["status"],"FAILED_NATIVE_STEP")
        self.assertEqual(result["reason"],"Nonfinite required nodal response")
        self.assertEqual(result["last_accepted_time_s"],0.0)
        self.assertEqual(result["rows"],0)

    def test_existing_device_history_blocks_rerun_before_native_calls(self):
        launcher=Path(__file__).resolve().parents[1]/"11_NATIVE_DEVICE_BENCHMARK.py"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            history=root/"BRB"/"BRB_Accepted_History.csv"
            history.parent.mkdir()
            history.write_text("prior evidence",encoding="utf-8")
            main=runpy.run_path(str(launcher))["main"]
            with self.assertRaisesRegex(FileExistsError,"Existing benchmark evidence"):
                main(["--output",d])
            self.assertEqual(history.read_text(encoding="utf-8"),"prior evidence")
            self.assertFalse((root/"Native_Device_Benchmark_Report.json").exists())

    def test_measured_mode_retains_existing_report_before_reading_sources(self):
        launcher=Path(__file__).resolve().parents[1]/"11_NATIVE_DEVICE_BENCHMARK.py"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            report=root/"BRB_Independent_Comparison.json"
            report.write_text("prior evidence",encoding="utf-8")
            main=runpy.run_path(str(launcher))["main"]
            with self.assertRaisesRegex(FileExistsError,"Existing benchmark evidence"):
                main(["--output",d,"--brb-measured-csv",str(root/"data.csv"),
                      "--brb-measured-config",str(root/"config.json")])
            self.assertEqual(report.read_text(encoding="utf-8"),"prior evidence")

    def test_zero_return_with_stationary_solver_clock_is_failed_step(self):
        launcher = Path(__file__).resolve().parents[1] / "11_NATIVE_DEVICE_BENCHMARK.py"
        ops = ModuleType("openseespy.opensees")
        ops.analyze = lambda *_: 0
        ops.getTime = lambda: 0.0
        ops.nodeDisp = ops.nodeVel = lambda *_: 0.0
        ops.eleResponse = lambda *_: [1.0]
        ops.__getattr__ = lambda name: lambda *_: None
        with tempfile.TemporaryDirectory() as d:
            result = runpy.run_path(str(launcher))["_case"](ops, "FVD", Path(d))
        self.assertEqual(result["status"], "FAILED_NATIVE_STEP")
        self.assertEqual(result["reason"], "Native clock did not reach the prescribed step time")
        self.assertEqual(result["rows"], 0)

    def test_failed_increment_preserves_only_preceding_response(self):
        launcher = Path(__file__).resolve().parents[1] / '11_NATIVE_DEVICE_BENCHMARK.py'
        ops = ModuleType('openseespy.opensees')
        results = iter((0, -4))
        ops.analyze = lambda *_: next(results)
        ops.getTime = lambda: .002
        ops.nodeDisp = ops.nodeVel = lambda *_: 0.
        ops.eleResponse = lambda *_: [1.]
        ops.__getattr__ = lambda name: lambda *_: None
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = runpy.run_path(str(launcher))['_case'](ops, 'FVD', root)
            self.assertEqual(result['status'], 'FAILED_NATIVE_STEP')
            self.assertEqual(result['last_accepted_time_s'], .002)
            with Path(result['partial_history_csv']).open(newline='', encoding='utf-8') as stream:
                self.assertEqual([float(row['time_s']) for row in csv.DictReader(stream)], [.002])
            self.assertFalse((root / 'FVD_Accepted_History.csv').exists())

    def test_native_increment_exception_retains_history_and_traceback(self):
        launcher = Path(__file__).resolve().parents[1] / '11_NATIVE_DEVICE_BENCHMARK.py'
        ops = ModuleType('openseespy.opensees')

        def analyze(*args):
            if calls:
                raise RuntimeError('native increment unavailable')
            calls.append(args)
            return 0

        calls = []
        ops.analyze = analyze
        ops.getTime = lambda: .002
        ops.nodeDisp = ops.nodeVel = lambda *_: 0.
        ops.eleResponse = lambda *_: [1.]
        ops.__getattr__ = lambda name: lambda *_: None
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = runpy.run_path(str(launcher))['_case'](ops, 'FVD', root)
            self.assertEqual(result['status'], 'FAILED_NATIVE_STEP')
            self.assertEqual(result['step'], 2)
            self.assertEqual(result['last_accepted_time_s'], .002)
            self.assertIsNone(result['return_code'])
            self.assertIn('RuntimeError: native increment unavailable', result['traceback'])
            self.assertTrue(Path(result['partial_history_csv']).is_file())
            self.assertFalse((root / 'FVD_Accepted_History.csv').exists())

    def test_inexact_device_step_grid_rejected_before_native_calls(self):
        from unittest.mock import Mock

        launcher = Path(__file__).resolve().parents[1] / '11_NATIVE_DEVICE_BENCHMARK.py'
        ops = Mock()
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, 'whole number of time steps'):
                runpy.run_path(str(launcher))['_case'](ops, 'FVD', Path(d), dt=.003, duration=.032)
        self.assertEqual(ops.mock_calls, [])


class BRBReplayPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        launcher = Path(__file__).resolve().parents[1] / "11_NATIVE_DEVICE_BENCHMARK.py"
        cls.schedule = staticmethod(runpy.run_path(str(launcher))["_replay_increments"])

    def test_unrepresentable_core_displacement_increment(self):
        for length, step in ((1e-300, 1e-300), (1e300, 1e300)):
            with self.subTest(length=length, step=step):
                with self.assertRaisesRegex(ValueError, "finite positive"):
                    self.schedule([0., 1.], length, step)

    def test_overflowing_ratio(self):
        with self.assertRaisesRegex(ValueError, "one million"):
            self.schedule([0., 1e300], 1., 1e-300)

    def test_early_limit(self):
        class NoTail:
            def __iter__(self):
                yield 0.
                yield 1000001.
                raise AssertionError("read after known budget failure")

        with self.assertRaisesRegex(ValueError, "one million"):
            self.schedule(NoTail(), 1., 1.)

    def test_exact_limit_and_repeated_measured_point(self):
        self.assertEqual(self.schedule([0., 999999., 999999.], 1., 1.),
                         [999999, 1])
        with self.assertRaisesRegex(ValueError, "one million"):
            self.schedule([0., 1000000., 1000000.], 1., 1.)

    def test_exact_valid_cyclic_schedule(self):
        import math
        import random
        self.assertEqual(self.schedule([0., .0001, .0001, -.0001, 0.],
                                       1., .000025), [4, 1, 8, 4])
        rng = random.Random(11)
        u = tuple(rng.uniform(-.001, .001) for _ in range(40001))
        expected = [max(1, math.ceil(abs(b-a)/(1.*.0001)))
                    for a,b in zip(u,u[1:])]
        self.assertEqual(self.schedule(u, 1., .0001), expected)

    def test_rejected_replay_does_not_mutate_native_domain(self):
        from unittest.mock import Mock
        launcher = Path(__file__).resolve().parents[1] / "11_NATIVE_DEVICE_BENCHMARK.py"
        replay = runpy.run_path(str(launcher))["replay_measured_brb"]
        selection = dict(target="BRB_STEEL02", citation="Synthetic regression only",
            parameters=dict(core_area=.001, Fy=350000., E0=2e8, b=.01,
                            R0=20., cR1=.925, cR2=.15, a1=0., a2=1.,
                            a3=0., a4=1., weight_reviewed=True))
        ops = Mock()
        with self.assertRaisesRegex(ValueError, "finite positive"):
            replay(ops, [0., 1.], selection, yielding_length_m=1e-300,
                   max_core_strain_increment=1e-300)
        self.assertEqual(ops.mock_calls, [])

if __name__=="__main__":unittest.main()
