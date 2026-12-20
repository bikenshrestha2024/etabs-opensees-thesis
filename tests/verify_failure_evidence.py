import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history.runner_and_gui import (
    _advance_nonlinear_interval,
)


class FakeOps:
    def __init__(self, return_codes, nonfinite=False):
        self.return_codes = iter(return_codes)
        self.nonfinite = nonfinite
        self.time = 0.0
        self.algorithms = []

    def analyze(self, _steps, dt):
        code = next(self.return_codes)
        if code == 0:
            self.time += dt
        return code

    def algorithm(self, _name):
        self.algorithms.append(_name)

    def test(self, *_args):
        pass

    def testIter(self):
        return 1

    def getTime(self):
        return self.time

    def getNodeTags(self):
        return [1]

    def nodeDisp(self, _tag):
        return [0.0] * 6

    def getEleTags(self):
        return [110280]

    def eleResponse(self, _tag, *args):
        if self.nonfinite and args == ("localForce",):
            return [math.nan]
        return [0.0]


class FailureEvidenceTests(unittest.TestCase):
    def test_optional_failure_norms_do_not_change_rollback_eligibility(self):
        from unittest.mock import Mock

        from components.nonlinear_time_history.failure_evidence import (
            is_maxwell_rollback_response,
            snapshot_failed_step,
        )

        ops = FakeOps([])
        ops.testIter = lambda: 4
        ops.printX = lambda flag: [0.012]
        ops.getConstrainedNodes = list
        ops.nodeDOFs = lambda tag: [0]
        ops.eleResponse = lambda tag, key: [math.nan] if key == "globalForce" else [0.]

        def capture():
            report = snapshot_failed_step(
                ops, None, algorithm="Newton", dt=.005, return_code=-3,
                scan_all=True, include_equation_correction=True,
            )
            json.dumps(report, allow_nan=False)
            self.assertTrue(is_maxwell_rollback_response(report, {110280}))
            return report["last_iterate_correction"]

        before = capture()
        self.assertIsNone(before["test_norms"])
        self.assertEqual(before["largest"][0]["correction"], .012)
        for raw in (None, [], [math.nan], [1., math.inf], [-1.], [True], "4"):
            with self.subTest(raw=raw):
                ops.testNorm = Mock(return_value=raw)
                self.assertEqual(capture(), before)
        ops.testNorm = Mock(side_effect=RuntimeError("no native history"))
        self.assertEqual(capture(), before)
        ops.testNorm = Mock(return_value=[0.1, 0.03, 0.03, 0., 0., 0.])
        self.assertEqual(capture(), {**before, "test_norms": [0.1, 0.03, 0.03, 0.]})
        ops.testNorm.assert_called_once_with()
        ops.testNorm = Mock(return_value=[0.1, 0.03, 0.03])
        self.assertEqual(capture()["test_norms"], [0.1, 0.03, 0.03])
        ops.testIter = lambda: 10000
        ops.testNorm = Mock(return_value=iter(range(10000)))
        self.assertEqual(capture()["test_norms"], list(range(256)))

    def test_norm_query_is_confined_to_failed_correction_capture(self):
        from unittest.mock import Mock

        from components.nonlinear_time_history.failure_evidence import (
            snapshot_failed_step,
        )

        ops = FakeOps([])
        ops.testNorm = Mock(return_value=[0.1])
        for code, capture in ((-3, False), (-2, True), (0, True)):
            report = snapshot_failed_step(
                ops, None, algorithm="Newton", dt=.005, return_code=code,
                include_equation_correction=capture,
            )
            self.assertNotIn("last_iterate_correction", report)
        ops.testNorm.assert_not_called()

    def test_rigid_floor_reduced_order_has_unique_physical_owners(self):
        from components.nonlinear_time_history.failure_evidence import transformed_equation_owners
        try:
            import openseespy.opensees as ops
        except ImportError:
            self.skipTest("OpenSeesPy is not installed")
        ops.wipe()
        self.addCleanup(ops.wipe)
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        ops.node(10, 0., 0., 1.)
        ops.fix(10, 0, 0, 1, 1, 1, 0)
        ops.uniaxialMaterial("Elastic", 1, 1000.)
        for n, x in enumerate((-1., 1.), 1):
            ops.node(n, x, 0., 1.)
            ops.node(n + 2, x, 0., 1.)
            ops.fix(n + 2, 1, 1, 1, 1, 1, 1)
            ops.element("zeroLength", n, n + 2, n, "-mat", *([1] * 6), "-dir", *range(1, 7))
        ops.rigidDiaphragm(3, 10, 1, 2)
        ops.timeSeries("Constant", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(1, 0., 25., 5., 2., 3., 0.)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("UmfPack")
        ops.integrator("LoadControl", 1.)
        ops.algorithm("Linear")
        ops.analysis("Static")
        self.assertEqual(ops.analyze(1), 0)
        owners = list(transformed_equation_owners(ops))
        self.assertEqual(sorted(i for i, _, _ in owners), list(range(9)))
        self.assertEqual({(n, d) for _, n, d in owners},
                         {(n, d) for n in (1, 2) for d in (3, 4, 5)} | {(10, d) for d in (1, 2, 6)})
        values = ops.printX("-ret")
        for i, n, d in owners:
            self.assertAlmostEqual(values[i], ops.nodeDisp(n, d))
        wanted = {i for i, _, _ in owners if values[i]}
        self.assertEqual(list(transformed_equation_owners(ops, wanted)),
                         [item for item in owners if item[0] in wanted])

    def test_accepted_substep_is_readable_before_the_next_attempt(self):
        import csv
        from components.nonlinear_time_history.building_exploratory import _capture_history_writer

        rows = []
        timing = {"csv_s": 0.0}
        ops = FakeOps([-3, 0, 0])

        def capture():
            rows.append({"time_s": ops.getTime()})

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.csv"
            with path.open("w", newline="", encoding="utf-8-sig") as stream:
                accept = _capture_history_writer(stream, capture, rows, timing)
                original_analyze = ops.analyze

                def analyze(steps, dt):
                    if ops.getTime() == 0.0025:
                        with path.open(newline="", encoding="utf-8-sig") as reader:
                            self.assertEqual([float(row["time_s"]) for row in csv.DictReader(reader)],
                                             [0.0, 0.0025])
                    return original_analyze(steps, dt)

                ops.analyze = analyze
                _advance_nonlinear_interval(ops, 0.005, max_depth=1, on_accept=accept,
                                            diagnostics={"efficient_recovery": True})
            self.assertEqual([row["time_s"] for row in rows], [0.0, 0.0025, 0.005])

    def test_nonfinite_failure_writes_source_mapped_evidence_before_stopping(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            map_path = root / "element_map.json"
            map_path.write_text(
                json.dumps({"AREA:354": [110280]}), encoding="utf-8"
            )
            evidence_path = root / "First_Step_Failure_Evidence.json"
            with self.assertRaisesRegex(RuntimeError, "evidence saved to"):
                _advance_nonlinear_interval(
                    FakeOps([-3], nonfinite=True),
                    0.005,
                    diagnostics={
                        "evidence_output_path": str(evidence_path),
                        "element_map_path": str(map_path),
                    },
                )
            report = json.loads(evidence_path.read_text(encoding="utf-8"))
            self.assertEqual(report["algorithm"], "Newton")
            self.assertEqual(report["nonfinite_elements"][0]["source"], "AREA:354")
            self.assertEqual(report["nonfinite_elements"][0]["tag"], 110280)
            self.assertTrue(report["warning"].startswith("Post-failure responses"))

    def test_native_failed_step_records_the_correction_in_node_coordinates(self):
        from components.nonlinear_time_history.failure_evidence import snapshot_failed_step

        try:
            import openseespy.opensees as ops
        except ImportError:
            self.skipTest("OpenSeesPy is not installed")
        ops.wipe()
        try:
            ops.model("basic", "-ndm", 1, "-ndf", 1)
            ops.node(1, 0.)
            ops.node(2, 1.)
            ops.fix(1, 1)
            ops.mass(2, 1.)
            ops.uniaxialMaterial("Steel01", 1, 2., 1000., .02)
            ops.element("corotTruss", 1, 1, 2, 1., 1)
            ops.timeSeries("Linear", 1)
            ops.pattern("Plain", 1, 1)
            ops.load(2, 100.)
            ops.constraints("Transformation")
            ops.numberer("RCM")
            ops.system("UmfPack")
            ops.test("NormDispIncr", 1e-30, 1, 0)
            ops.algorithm("Newton")
            ops.integrator("Newmark", .5, .25)
            ops.analysis("Transient")
            result = ops.analyze(1, .1)
            self.assertEqual(result, -3)
            with tempfile.TemporaryDirectory() as folder:
                evidence = snapshot_failed_step(ops, Path(folder) / "evidence.json",
                                                algorithm="Newton", dt=.1, return_code=result,
                                                include_equation_correction=True)
            self.assertEqual(evidence["analysis_time_s"], 0.)
            correction = evidence["last_iterate_correction"]["largest"]
            self.assertEqual(len(correction), 1)
            self.assertEqual(correction[0]["node_dofs"], [{"node": 2, "dof": 1}])
            self.assertAlmostEqual(correction[0]["correction"], 10. / 1400.)
        finally:
            ops.wipe()

    def test_native_maxwell_cutback_matches_clean_control(self):
        for exponent in (0.4, 1.0):
            for reversal in (False, True):
                with self.subTest(exponent=exponent, reversal=reversal):
                    self._check_native_maxwell_cutback(exponent, reversal)

    def _check_native_maxwell_cutback(self, exponent, reversal):
        from unittest.mock import patch

        from components.nonlinear_time_history.failure_evidence import (
            is_maxwell_rollback_response,
        )
        from components.nonlinear_time_history.runner_and_gui import (
            _configure_nonlinear_transient,
        )

        try:
            import openseespy.opensees as ops
        except ImportError:
            self.skipTest("OpenSeesPy is not installed")

        def configure():
            _configure_nonlinear_transient(
                ops, tolerance=1e-11, max_iterations=25, linear_solver="UmfPack"
            )

        def state():
            return [
                ops.getTime(),
                *ops.nodeDisp(2),
                *ops.nodeVel(2),
                *ops.nodeAccel(2),
                *ops.eleResponse(2, "globalForce"),
            ]

        def build():
            ops.wipe()
            ops.model("basic", "-ndm", 1, "-ndf", 1)
            ops.node(1, 0.0)
            ops.node(2, 1.0)
            ops.fix(1, 1)
            ops.mass(2, 30.0)
            ops.uniaxialMaterial("Steel01", 1, 45.0, 5000.0, 0.015)
            ops.uniaxialMaterial("ViscousDamper", 2, 362478.46, 6283.0, exponent)
            ops.element("truss", 1, 1, 2, 1.0, 1)
            ops.element("twoNodeLink", 2, 1, 2, "-mat", 2, "-dir", 1)
            values = [
                800.0
                * math.sin(10.0 * i * 0.01)
                * (math.cos(19.0 * i * 0.01) if reversal else 1.0)
                for i in range(120)
            ]
            ops.timeSeries("Path", 1, "-dt", 0.01, "-values", *values)
            ops.pattern("Plain", 1, 1)
            ops.load(2, 1.0)
            configure()
            self.assertEqual(ops.analyze(19, 0.01), 0)

        try:
            build()
            expected = []
            for _ in range(24):
                self.assertEqual(ops.analyze(1, 0.005), 0)
                expected.append(state())
            build()
            before = state()
            self.assertEqual(len(before), 6)
            self.assertTrue(all(map(math.isfinite, before)))
            self.assertAlmostEqual(before[0], 0.19)
            native = ops.analyze
            rollback = []

            def reject_once(*args):
                if rollback:
                    return native(*args)
                ops.test("NormDispIncr", 1e-22, 1, 0)
                code = native(*args)
                rollback.append((code, state()))
                return code

            with tempfile.TemporaryDirectory() as folder:
                evidence = Path(folder) / "Last.json"
                archive = Path(folder) / "First.json"
                diagnostics = {
                    "evidence_output_path": str(evidence),
                    "first_rejection_output_path": str(archive),
                    "capture_equation_correction": True,
                    "maxwell_rollback_tags": frozenset({2}),
                    "convergence_tolerance": 1e-11,
                    "convergence_max_iterations": 25,
                }
                actual = []
                with patch.object(ops, "analyze", side_effect=reject_once):
                    count = _advance_nonlinear_interval(
                        ops,
                        0.01,
                        max_depth=1,
                        diagnostics=diagnostics,
                        on_reject=configure,
                        on_accept=lambda: actual.append(state()),
                    )
                self.assertEqual(count, 2)
                self.assertEqual(len(rollback), 1)
                code, after = rollback[0]
                self.assertEqual(code, -3)
                self.assertEqual(after[:4], before[:4])
                self.assertEqual(len(after), 6)
                self.assertTrue(all(map(math.isnan, after[4:])))
                for _ in range(22):
                    self.assertEqual(ops.analyze(1, 0.005), 0)
                    actual.append(state())
                self.assertEqual(len(actual), 24)
                for i, (clean, recovered) in enumerate(
                    zip(expected, actual, strict=True), 1
                ):
                    self.assertAlmostEqual(recovered[0], 0.19 + i * 0.005)
                    self.assertEqual(len(recovered), 6)
                    self.assertTrue(all(map(math.isfinite, clean + recovered)))
                    for a, b in zip(clean, recovered, strict=True):
                        self.assertAlmostEqual(a, b, places=9)
                self.assertEqual(diagnostics["maxwell_rollback_recoveries"], 1)
                first = json.loads(archive.read_text(encoding="utf8"))
                self.assertTrue(is_maxwell_rollback_response(first, {2}))
                self.assertFalse(is_maxwell_rollback_response(first, {3}))
                self.assertFalse(
                    is_maxwell_rollback_response(
                        {
                            **first,
                            "nonfinite_element_response_count": first[
                                "nonfinite_element_response_count"
                            ]
                            + 1,
                        },
                        {2},
                    )
                )
                (global_response,) = (
                    row
                    for row in first["nonfinite_elements"]
                    if row["response"] == "globalForce"
                )
                local_response = {**global_response, "response": "localForce"}
                both = {
                    **first,
                    "nonfinite_element_response_count": 2,
                    "nonfinite_elements": [local_response, global_response],
                }
                self.assertTrue(is_maxwell_rollback_response(both, {2}))
                self.assertFalse(
                    is_maxwell_rollback_response(
                        {
                            **both,
                            "nonfinite_elements": [
                                {**local_response, "tag": 3},
                                global_response,
                            ],
                        },
                        {2, 3},
                    )
                )
        finally:
            ops.wipe()

    def test_recovery_guard_detects_nonfinite_node_outside_focus(self):
        class ContaminatedNode(FakeOps):
            def nodeDisp(self, tag):
                return [math.nan] if tag == 1 else [0.0] * 6
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Failure.json"
            ops = ContaminatedNode([-3, 0])
            with self.assertRaisesRegex(RuntimeError, "evidence saved to"):
                _advance_nonlinear_interval(ops, 0.005, diagnostics={
                    "evidence_output_path": str(path),
                    "suspect_tags": [110280]})
            report = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(report["focused_element_tags"], [110280])
            self.assertEqual(report["nodes_scanned"], 1)
            self.assertEqual(report["nonfinite_nodes"][0]["tag"], 1)
            self.assertEqual(ops.getTime(), 0.0)
            self.assertEqual(ops.algorithms, ["Newton"])

    def test_recovery_guard_detects_nonfinite_element_outside_focus(self):
        class ContaminatedElement(FakeOps):
            def getEleTags(self):
                return [110280, 110281]
            def eleResponse(self, tag, *args):
                return [math.nan] if tag == 110281 and args == ("localForce",) else [0.0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Failure.json"
            ops = ContaminatedElement([-3, 0])
            with self.assertRaisesRegex(RuntimeError, "evidence saved to"):
                _advance_nonlinear_interval(ops, 0.005, diagnostics={
                    "evidence_output_path": str(path),
                    "suspect_tags": [110280]})
            report = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(report["elements_scanned"], 2)
            self.assertEqual(report["nonfinite_elements"][0]["tag"], 110281)
            self.assertEqual(ops.algorithms, ["Newton"])

    def test_nonfinite_failure_clock_preserves_evidence(self):
        from components.nonlinear_time_history.failure_evidence import (
            snapshot_failed_step, snapshot_selected_state)
        with tempfile.TemporaryDirectory() as td:
            ops=FakeOps([],nonfinite=True)
            ops.time=float("nan")
            path=Path(td)/"failure.json"
            report=snapshot_failed_step(
                ops,path,algorithm="Newton",dt=.005,return_code=-3,
                suspect_tags=[110280])
            self.assertIsNone(report["analysis_time_s"])
            self.assertEqual(report["analysis_time_status"],"NONFINITE_NAN")
            self.assertEqual(json.loads(path.read_text())["nonfinite_elements"][0]["tag"],110280)
            committed=Path(td)/"last_committed.json"
            selected=snapshot_selected_state(
                ops,committed,suspect_tags=[110280])
            self.assertIsNone(selected["time_s"])
            self.assertEqual(selected["time_status"],"NONFINITE_NAN")
            self.assertTrue(committed.is_file())

    def test_focus_tags_cannot_be_empty_or_fractionally_coerced(self):
        from components.nonlinear_time_history.failure_evidence import (
            snapshot_failed_step, snapshot_selected_state)
        with tempfile.TemporaryDirectory() as td:
            target=Path(td)/"focus.json"
            for bad in ([],[110280.9],[True],[0],["110280.0"]):
                with self.subTest(tags=bad):
                    with self.assertRaises(ValueError):
                        snapshot_failed_step(
                            FakeOps([]),target,algorithm="Newton",
                            dt=.005,return_code=-3,suspect_tags=bad)
                    with self.assertRaises(ValueError):
                        snapshot_selected_state(
                            FakeOps([]),target,suspect_tags=bad)
            self.assertFalse(target.exists())
            valid=snapshot_failed_step(
                FakeOps([],nonfinite=True),target,algorithm="Newton",
                dt=.005,return_code=-3,suspect_tags=["110280"])
            self.assertEqual(valid["focused_element_tags"],[110280])

    def test_failed_step_evidence_survives_corrupt_mapping(self):
        from components.nonlinear_time_history.failure_evidence import (
            snapshot_failed_step)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            mapping=root/"mapping.json"
            output=root/"failure.json"
            for content in ("{invalid-json", '{"AREA:1":[110280],"AREA:2":[110280]}',
                            '["not a source map"]'):
                with self.subTest(content=content):
                    mapping.write_text(content,encoding="utf-8")
                    report=snapshot_failed_step(
                        FakeOps([],nonfinite=True),output,
                        algorithm="Newton",dt=.005,return_code=-3,
                        element_map_path=mapping,suspect_tags=[110280])
                    self.assertEqual(report["element_map_status"],
                                     "INVALID_SOURCE_MAPPING")
                    self.assertTrue(report["element_map_error"])
                    self.assertEqual(
                        json.loads(output.read_text())["nonfinite_elements"][0]["tag"],
                        110280)
            # Physical cause is NOT inferred from unsupported source mapping.
            self.assertIsNone(report["nonfinite_elements"][0]["source"])

    def test_failed_step_source_mapping_requires_exact_element_identity(self):
        from components.nonlinear_time_history.failure_evidence import snapshot_failed_step
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            mapping=root/"mapping.json"
            output=root/"failure.json"
            for raw in (110280.9, True, 110280.0):
                with self.subTest(raw=raw):
                    mapping.write_text(json.dumps({"AREA:354":[raw]}),encoding="utf-8")
                    report=snapshot_failed_step(
                        FakeOps([],nonfinite=True),output,algorithm="Newton",
                        dt=.005,return_code=-3,element_map_path=mapping,
                        suspect_tags=[110280])
                    self.assertEqual(report["element_map_status"],"INVALID_SOURCE_MAPPING")
                    self.assertTrue(report["element_map_error"])
                    self.assertEqual(report["nonfinite_elements"][0]["tag"],110280)
                    self.assertIsNone(report["nonfinite_elements"][0]["source"])
                    self.assertEqual(json.loads(output.read_text()),report)
            for raw in (110280,"110280"):
                with self.subTest(raw=raw):
                    mapping.write_text(json.dumps({"AREA:354":[raw]+list(range(1,21))}),
                                       encoding="utf-8")
                    report=snapshot_failed_step(
                        FakeOps([],nonfinite=True),output,algorithm="Newton",
                        dt=.005,return_code=-3,element_map_path=mapping,
                        suspect_tags=[110280])
                    self.assertEqual(report["element_map_status"],
                                     "SOURCE_MAPPING_PARSED_NOT_PHYSICALLY_VERIFIED")
                    self.assertEqual(report["nonfinite_elements"][0]["source"],"AREA:354")

    def test_invalid_capture_bounds_are_rejected_before_writing(self):
        from components.nonlinear_time_history.failure_evidence import (
            snapshot_failed_step, snapshot_selected_state)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"evidence.json"
            for count in (0,-1,1.5,True):
                with self.subTest(count=count),self.assertRaises(ValueError):
                    snapshot_failed_step(FakeOps([]),path,algorithm="Newton",
                        dt=.005,return_code=-3,maximum_findings=count)
            with self.assertRaises(ValueError):
                snapshot_selected_state(FakeOps([]),path,
                                        suspect_tags=[110280],max_values=0)
            self.assertFalse(path.exists())

    def test_recovered_fallback_removes_stale_failure_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            evidence_path = Path(folder) / "First_Step_Failure_Evidence.json"
            result = _advance_nonlinear_interval(
                FakeOps([-3, 0]),
                0.005,
                diagnostics={"evidence_output_path": str(evidence_path)},
            )
            self.assertEqual(result, 1)
            self.assertFalse(evidence_path.exists())

    def test_first_rejection_survives_recovery_and_later_rejections(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            latest = root / "First_Step_Failure_Evidence.json"
            first = root / "First_Rejected_Interval.json"
            diagnostics = {
                "evidence_output_path": str(latest),
                "first_rejection_output_path": str(first),
            }
            ops = FakeOps([0, -3, -2, 0, -4, 0])
            _advance_nonlinear_interval(ops, 0.005, diagnostics=diagnostics)
            self.assertFalse(first.exists())
            _advance_nonlinear_interval(ops, 0.005, diagnostics=diagnostics)
            report = json.loads(first.read_text(encoding="utf-8"))
            self.assertEqual(report["algorithm"], "Newton")
            self.assertEqual(report["return_code"], -3)
            self.assertEqual(report["attempt_index"], 2)
            self.assertEqual(report["attempt_start_s"], 0.005)
            self.assertEqual(report["attempt_dt_s"], 0.005)
            self.assertEqual(report["analysis_time_s"], 0.005)
            self.assertEqual(report["elements_scanned"], 1)
            self.assertFalse(latest.exists())
            original = first.read_bytes()
            _advance_nonlinear_interval(ops, 0.005, diagnostics=diagnostics)
            self.assertEqual(first.read_bytes(), original)
            self.assertEqual(diagnostics["first_rejected_step"]["evidence_file"], str(first))
            self.assertFalse(latest.exists())

    def test_first_rejection_preserves_existing_run_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            latest = root / "Failure.json"
            first = root / "First_Rejected_Interval.json"
            first.write_bytes(b'{"record": "previous run"}')
            diagnostics = {
                "evidence_output_path": str(latest),
                "first_rejection_output_path": str(first),
            }
            with self.assertRaisesRegex(RuntimeError, "evidence saved to"):
                _advance_nonlinear_interval(
                    FakeOps([-3], nonfinite=True), 0.005, diagnostics=diagnostics)
            self.assertEqual(first.read_bytes(), b'{"record": "previous run"}')
            archived = Path(diagnostics["first_rejected_step"]["evidence_file"])
            self.assertNotEqual(archived, first)
            self.assertTrue(latest.is_file())
            report = json.loads(archived.read_text(encoding="utf-8"))
            self.assertEqual(report["nonfinite_elements"][0]["tag"], 110280)

    def test_efficient_recovery_subdivides_before_algorithm_fallbacks(self):
        ops = FakeOps([-3, 0, 0])
        diagnostics = {"efficient_recovery": True}
        accepted = _advance_nonlinear_interval(
            ops, 0.01, max_depth=1, diagnostics=diagnostics)
        self.assertEqual(accepted, 2)
        self.assertEqual(ops.algorithms, ["Newton", "Newton", "Newton"])
        self.assertEqual(diagnostics["bisections"], 1)
        self.assertEqual(diagnostics["failed_attempts"], 1)

    def test_early_alternatives_recover_without_unnecessary_subdivision(self):
        ops = FakeOps([-3, 0])
        diagnostics = {"efficient_recovery": True, "early_algorithm_fallback": True}
        accepted = _advance_nonlinear_interval(
            ops, 0.005, max_depth=5, diagnostics=diagnostics)
        self.assertEqual(accepted, 1)
        self.assertEqual(ops.algorithms, ["Newton", "NewtonLineSearch"])
        self.assertAlmostEqual(ops.getTime(), 0.005)
        self.assertEqual(diagnostics.get("bisections", 0), 0)
        self.assertEqual(diagnostics["failed_attempts"], 1)

    def test_early_alternatives_still_abort_nonfinite_failure(self):
        ops = FakeOps([-3], nonfinite=True)
        with self.assertRaisesRegex(RuntimeError, "Non-finite element"):
            _advance_nonlinear_interval(ops, 0.005, diagnostics={
                "efficient_recovery": True, "early_algorithm_fallback": True})
        self.assertEqual(ops.algorithms, ["Newton"])
        self.assertEqual(ops.getTime(), 0.0)

    def test_efficient_recovery_keeps_algorithm_fallbacks_at_depth_limit(self):
        ops = FakeOps([-3, 0])
        accepted = _advance_nonlinear_interval(
            ops, 0.01, max_depth=0,
            diagnostics={"efficient_recovery": True})
        self.assertEqual(accepted, 1)
        self.assertEqual(ops.algorithms, ["Newton", "NewtonLineSearch"])


if __name__ == "__main__":
    unittest.main()
