"""Research controller tests on a fake clock plus optional live ledger checks."""

import csv
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import layout_native as n
from tools.kobe_recovery import layout_steps as s


def test_signed_midpoint_action():
    op = SimpleNamespace(
        getTime=lambda: 0.1,
        nodeDisp=lambda n, k: 0.0,
        nodeVel=lambda n, k: 0.0,
        nodeReaction=lambda n, k: 0.0,
        nodeCoord=lambda n: {1204: (0, 0, 0), 1208: (6, 0, 0), 4860: (3, 0, 4)}[n],
        eleNodes=lambda t: [1204 if t == 105009 else 1208, 4860],
        eleResponse=lambda t, *_: [10 if t == 105009 else -6],
        eleForce=lambda t: [0] * 8 + [8 if t == 105009 else -4.8],
    )
    assert n.apex_record(op, 0.1)["apex_Fz_kN"] == pytest.approx(-3.2)
    op.eleNodes = lambda t: [4860, 1204]
    with pytest.raises(ValueError):
        n.apex_record(op, 0.1)


def control():
    calls = []
    clock = SimpleNamespace(t=0.0)
    clock.getTime = lambda: clock.t

    def solve(op, dt, *, diagnostics, depth=0, max_depth, on_reject, on_accept):
        assert max_depth == 7 and diagnostics["convergence_tolerance"] == 1e-8
        assert diagnostics["convergence_max_iterations"] == 12
        assert op.ops is clock and op.rhs == 0.01
        calls.append((depth, dt))
        if len(calls) < 3:
            on_reject()
            diagnostics["failed_attempts"] = diagnostics.get("failed_attempts", 0) + 1
            clock.t += dt / 2
            on_accept()
            clock.t += dt / 2
            on_accept()
            return 2
        clock.t += dt
        on_accept()
        return 1

    accepted = []
    rejected = []
    config = {
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
        "maxwell_rollback_tags": frozenset(),
    }
    kwargs = {
        "diagnostics": config,
        "on_reject": lambda: rejected.append(clock.t),
        "on_accept": lambda: accepted.append(clock.t),
    }
    h = SimpleNamespace(ops=clock, shared_advance=solve)
    controller = s.Controller(h, io.StringIO(), io.StringIO(), [], io.StringIO())
    return controller, clock, calls, accepted, rejected, kwargs


def test_history_is_bounded_and_keeps_callbacks():
    advance, op, calls, accepted, rejected, kwargs = control()
    for k in range(5):
        assert advance(op, 0.01, **kwargs) == (2 if k < 4 else 1)
    assert calls == [(0, 0.01)] * 2 + [(1, 0.005)] * 4 + [(0, 0.01)]
    assert accepted == pytest.approx(
        [0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.04, 0.05]
    )
    assert rejected == [0, 0.01]
    assert advance.step == 5


@pytest.mark.parametrize(
    "key,value",
    [
        ("convergence_test", "EnergyIncr"),
        ("recovery_strategy", "SMART_ANALYZE"),
        ("maxwell_rollback_tags", {1}),
        ("newmark_reference_dt_s", 0.01),
        ("final_relaxed_tolerance", 0.001),
    ],
)
def test_reject_modified_controls(key, value):
    advance, op, calls, _, _, kwargs = control()
    kwargs["diagnostics"][key] = value
    with pytest.raises(ValueError):
        advance(op, 0.01, **kwargs)
    assert not calls


def test_no_claim_when_wrong_time():
    advance, op, _, _, _, kwargs = control()
    op.t = 0.1
    with pytest.raises(ValueError):
        advance(op, 0.01, **kwargs)
    op.t = 0
    advance.h.shared_advance = lambda *a, **k: 1
    with pytest.raises(RuntimeError):
        advance(op, 0.01, **kwargs)
    assert advance.step == 0


def test_same_dt_recovery_does_not_trigger():
    history = s.History()
    for _ in range(3):
        history.update(3, 1)
    assert history.remaining == 0


def test_compare_only_equal_grids(tmp_path):
    output = tmp_path / "attempts.csv"
    buf = io.StringIO()
    n.base.DualTest(None, buf, 0.01)
    w = csv.writer(buf)
    for t in (0, 0.01, 0.02):
        w.writerow([t, 0.01, "ModifiedNewton", -3, 13, 16, "", "", 12, 0.01])
        for i in range(2):
            w.writerow(
                [
                    t + i * 0.005,
                    0.005,
                    "NewtonLineSearch",
                    0,
                    4,
                    12,
                    1e-9,
                    0.001,
                    12,
                    0.01,
                ]
            )
    w.writerow([0.03, 0.01, "ModifiedNewton", 0, 9, 11, 1e-9, 0.001, 12, 0.01])
    output.write_text(buf.getvalue() + "0.04,.01", newline="")
    r = s.replay(output, 0.045)
    assert r["matched_intervals"] == r["unpriced_intervals"] == 1
    assert r["observed_rejected_coarse_s_in_matches"] == 16
    assert r["accepted"] == 7 and r["observed_native_s"] == 131
    with pytest.raises(ValueError):
        s.replay(output, 0.05)
    output.write_text(buf.getvalue().replace("0.001", "0.02"), newline="")
    with pytest.raises(ValueError):
        s.replay(output, 0.04)


def test_distinct_paths_and_counts(tmp_path):
    assert tuple(n.LAYOUTS) == tuple("M" + str(i) for i in range(7))
    assert list(n.LINKS.values()) == [0, 0, 20, 0, 20, 0, 40]
    assert len({n.location(tmp_path, m, a) for m in n.LAYOUTS for a in n.AXES}) == 14
    assert n.location(tmp_path, "M6", "XY") == tmp_path / "Cube" / "XY"
    with pytest.raises(ValueError):
        n.location(tmp_path, "M7", "XY")


@pytest.mark.parametrize("axis", n.AXES)
def test_real_dual_attempts(axis):
    if "KOBE_NATIVE_BATCH" not in os.environ:
        pytest.skip("Private dual test ledgers")
    root = Path(os.environ["KOBE_NATIVE_BATCH"])
    p = root / "Cube" / axis
    data = json.loads((p / "Progress.json").read_bytes())
    r = s.replay(p.parent / (axis + "_attempts.csv"), data["accepted_s"])
    assert r["accepted"] >= round(100 * r["through_s"])
    assert r["rejections"] <= data["failed_attempts"]
    assert r["observed_rejected_coarse_s_in_matches"] <= r["observed_native_s"]


@pytest.mark.parametrize(
    "size,expected", [(24, ["12", "0.5", "9.25"]), (22, ["", "", ""])]
)
def test_raw_failure_count_is_preserved(size, expected):
    values = [0.0] * 24
    values[11] = 0.5
    values[23] = 9.25
    ops = SimpleNamespace(
        test=lambda *a: None,
        algorithm=lambda *a: None,
        analyze=lambda *a: -3,
        getTime=lambda: 1.0,
        testIter=lambda: 13,
        testNorm=lambda: values[:size],
    )
    rejected = io.StringIO()
    test = s.TrialTest(ops, io.StringIO(), rejected)
    test.test("NormDispIncr", 1e-8, 12, 0)
    test.algorithm("ModifiedNewton")
    assert test.analyze(1, 0.01) == -3
    _, row = list(csv.reader(rejected.getvalue().splitlines()))
    assert row[3:6] == ["NormDispAndUnbalance", "-3", "13"]
    assert row[6:] == expected


def test_native_controller_smoke_in_isolated_process():
    if "KOBE_NATIVE_BATCH" not in os.environ:
        pytest.skip("Private native runtime")
    import subprocess
    import sys

    # A nonlinear one-DOF specimen measures the actual native limit+1 convention.
    # Force two predicted intervals so the timing test is independent of problem size.
    script = """from pathlib import Path
from tools.kobe_recovery import layout_native as n
import io
h,proof,demand=n.direct.load_runtime(Path.cwd())
o=h.ops
o.wipe()
o.model("basic","-ndm",1,"-ndf",1)
o.node(1,0.);o.node(2,0.);o.fix(1,1);o.mass(2,1.)
o.uniaxialMaterial("Steel01",1,1.,200000.,.01)
o.element("zeroLength",1,1,2,"-mat",1,"-dir",1)
o.timeSeries("Constant",1);o.pattern("Plain",1,1);o.load(2,100.)
o.constraints("Plain");o.numberer("Plain");o.system("UmfPack")
o.test("NormDispAndUnbalance",1e-8,.01,12,0)
o.algorithm("ModifiedNewton");o.integrator("Newmark",.5,.25);o.analysis("Transient")

s=n.steps
a,b,c=io.StringIO(),io.StringIO(),io.StringIO()
controller=s.Controller(h,a,b,frozenset(),c)
op=controller.dual
op.test("NormDispIncr",s.DISP,12,0)
op.algorithm("ModifiedNewton")
assert op.analyze(1,.01)==-3 and o.getTime()==0.
assert c.getvalue().splitlines()[1].split(",")[5:7]==["13","12"]
controller.history.update(1,2)
controller.history.update(1,2)
conf=dict(recovery_strategy="LINE_SEARCH_ON_SUBDIVISION",maxwell_rollback_tags=frozenset(),efficient_recovery=True)
times=[]
for i in range(3):
 controller(o,.01, diagnostics=conf, on_reject=lambda:None,on_accept=lambda:times.append(o.getTime()))
assert len(times)==5 and max(abs(t-e) for t,e in zip(times,[.005,.01,.015,.02,.03]))<1e-10
assert controller.step==3
controller.history.update(2,3,{1})
controller.history.update(2,3,{1})
controller(o,.01, diagnostics=conf, on_reject=lambda:None,on_accept=lambda:times.append(o.getTime()))
assert len(times)==8 and max(abs(t-e) for t,e in zip(times[5:],[.035,.0375,.04]))<1e-10
o.wipe()
o.model("basic","-ndm",3,"-ndf",6)
for tag in (1,2):o.node(tag,0.,0.,0.)
o.fix(1,*([1]*6))
o.mass(2,1.,1.,1.,0.,0.,0.)
o.uniaxialMaterial("Elastic",1,1000.)
o.element("zeroLength",9,1,2,"-mat",*([1]*6),"-dir",1,2,3,4,5,6,"-doRayleigh",1)
o.timeSeries("Path",1,"-dt",.01,"-values",0.,1.,-1.,-1.,2.,-1.,.5,0.)
o.pattern("UniformExcitation",1,1,"-accel",1)
o.constraints("Transformation");o.numberer("RCM");o.system("UmfPack")
o.test("NormDispAndUnbalance",1e-8,.01,12,0)
o.algorithm("ModifiedNewton");o.integrator("Newmark",.5,.25);o.analysis("Transient")
o.region(777,"-ele",9,"-rayleigh",.2,0.,.001,0.)
tags=n.free_wall_nodes(o)
assert tags==(2,)
for i in range(6):
 assert o.analyze(1,.01)==0
 o.reactions("-dynamic")
 assert abs(n.reaction_peaks(o,tags)[2])<1e-10 and abs(o.nodeReaction(1,1))>1e-4
o.wipe()
o.wipe()"""
    subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=Path(os.environ["KOBE_NATIVE_BATCH"]).parent,
        check=True,
    )


@pytest.mark.parametrize(
    "also,expected", [({0}, (2, 2, 1)), ({1}, (1, 2, 2)), ({0, 1}, (2, 2, 2, 2))]
)
def test_only_halve_positions_with_repeat_failures(also, expected):
    history = s.History()
    history.update(3, 4, {0, 1})
    assert not history.levels()
    history.update(2, 3, also)
    assert history.levels() == expected
    history.update(0, len(expected))
    assert history.levels() == (1, 1)
    history.update(0, 2)
    assert not history.levels()


def test_moving_half_retry_stays_at_depth_one():
    history = s.History()
    history.update(2, 3, {1})
    history.update(2, 3, {0})
    assert history.levels() == (1, 1)


def test_postcommit_checks_free_dofs_only(tmp_path):
    class Recorded:
        def record(self, ops, time_s, **kwargs):
            ops.ready = time_s
            return time_s

    def peak(node):
        assert ops.ready == ops.getTime()
        assert node == 4
        return [0, 0, -0.003, 0, 0, 0.009 if ops.ready < 0.02 else -0.014]

    ops = SimpleNamespace(
        getEleTags=lambda: [9],
        eleType=lambda e: "ShellMITC4",
        eleNodes=lambda e: [1, 2, 3, 4],
        getFixedNodes=lambda: [1],
        getConstrainedNodes=lambda: [2],
        getRetainedNodes=lambda: [3],
        getTime=lambda: ops.now,
        nodeReaction=peak,
    )
    rec = n.audit_history(Recorded, tmp_path)()
    assert rec.record(ops, 0) == 0
    ops.now = 0.01
    assert rec.record(ops, 0.01) == 0.01
    ops.now = 0.02
    with pytest.raises(ValueError, match="balance needs review"):
        rec.record(ops, 0.02)
    with (tmp_path / "Wall_Balance.csv").open() as file:
        a, b = csv.DictReader(file)
    assert a["free_nodes"] == "1" and a["dof_F"] == "3" and a["dof_M"] == "6"
    assert b["node_M"] == "4" and b["signed_moment_kNm"] == "-0.014"


@pytest.mark.parametrize("value", [[0] * 5, [0] * 5 + [float("nan")]])
def test_postcommit_rejects_missing_or_nonfinite(value):
    with pytest.raises(ValueError):
        n.reaction_peaks(SimpleNamespace(nodeReaction=lambda n: value), [2])


def test_wall_balance_matches_every_committed_subdivision(tmp_path):
    p = {"accepted_states": 3, "accepted_s": 0.01}
    trial = tmp_path / "Trial.json"
    trial.write_text("{}")
    with pytest.raises(ValueError, match="guard"):
        n.verify_wall_balance(tmp_path, p)
    trial.write_text(json.dumps({"free_wall_reaction_component_limit": n.base.RHS}))
    (tmp_path / "Committed_Iterations.csv").write_text("time_s\n0.005\n0.01\n")
    log = tmp_path / "Wall_Balance.csv"
    head = "time_s,free_nodes,node_F,dof_F,signed_force_kN,node_M,dof_M,signed_moment_kNm\n"
    first = "0.005,12,3967,2,-0.01,3971,4,0.003\n"
    last = "0.01,12,3967,1,0.004,3971,5,-0.002\n"
    log.write_text(head + first + last)
    n.verify_wall_balance(tmp_path, p)
    for record in (
        first,
        first + first + last,
        first.replace("0.005", "0.0025") + last,
        first.replace("-0.01", "-55.6331") + last,
        first + last.replace("-0.002", "nan"),
        first + last.replace("-0.002", "0.011"),
        first + last.replace(",12,", ",11,"),
    ):
        log.write_text(head + record)
        with pytest.raises(ValueError):
            n.verify_wall_balance(tmp_path, p)


def test_strict_pilot_prefix_and_force_halves():
    pair = {"runtime_duration_s": 40.94}
    source = (
        None,
        pair,
        (list(range(4095)), list(reversed(range(4095)))),
        4094,
        "model",
    )
    _, motion, series, n_steps, model = n.pilot_motion(source, 2)
    assert (
        motion is pair
        and series == ([0, 1, 2], [4094, 4093, 4092])
        and (n_steps, model) == (2, "model")
    )
    assert len(source[2][0]) == 4095
    for wrong in (0, 4094, 2.5, True):
        with pytest.raises(ValueError):
            n.pilot_motion(source, wrong)
    advance, op, calls, accepted, _rejected, kwargs = control()
    advance.force_halves = True
    for _ in range(2):
        advance(op, 0.01, **kwargs)
    assert calls == [(1, 0.005)] * 4
    assert accepted[-1] == pytest.approx(0.02)
    assert advance.step == 2


def test_pilot_isolation():
    stamp = {"pyd_sha256": "b" * 64}
    outputs = [
        n.run_plan("M6", False, steps, half, runtime)[0]
        for runtime in (None, stamp)
        for steps, half in ((None, False), (12, False), (12, True))
    ]
    assert len(set(outputs)) == 6
    assert outputs[0] == n.base.ROOT
    for args in (
        ("M0", False, 12, False),
        ("M6", True, 12, False),
        ("M6", False, None, True),
    ):
        with pytest.raises(ValueError):
            n.run_plan(*args, stamp)


def test_inverted_uses_isolated_roots_and_keeps_steel_controls_unchanged():
    runtime = {"pyd_sha256": "b" * 64}
    for layout in ("M2", "M4", "M6"):
        pilot, count = n.run_plan(layout, False, 3, False, runtime, inverted=True)
        full, steps = n.run_plan(layout, False, None, False, runtime, inverted=True)
        assert count == 3 and steps == 4094 and full != pilot
        assert all(p.is_relative_to(n.base.ROOT / "Inverted") for p in (full, pilot))
        with pytest.raises(ValueError):
            n.run_plan(layout, False, None, False, None, inverted=True)
    for layout in ("M0", "M1", "M3", "M5"):
        with pytest.raises(ValueError):
            n.run_plan(layout, False, None, False, runtime, inverted=True)


def test_m6_trace_rejects_changed_stresses_and_unsynchronized_observations():
    trace = n.JunctionTrace()
    ops = SimpleNamespace(
        getTime=lambda: 0.8325,
        eleResponse=lambda *args: [1.0] * 3,
        nodeReaction=lambda tag: [0.0] * 6,
    )
    with pytest.raises(ValueError, match="Unverified junction"):
        trace.verify(ops, [3967])
    trace.capture(ops)
    with pytest.raises(ValueError, match="Incomplete prior"):
        trace.capture(ops)
    row = dict(zip(n.TRACE_FIELDS, trace.verify(ops, [3967]), strict=True))
    n.check_trace(row)
    for key, v in (
        ("n3967_Fy_kN", -55.63),
        ("max_stress_change_kPa", 1791.8),
        ("max_strain_change", 1e-5),
        ("n3967_Fz_kN", float("nan")),
    ):
        with pytest.raises(ValueError, match="M6 junction"):
            n.check_trace({**row, key: v})
    trace.capture(ops)
    ops.getTime = lambda: 0.833
    with pytest.raises(ValueError, match="clock"):
        trace.verify(ops, [3967])
