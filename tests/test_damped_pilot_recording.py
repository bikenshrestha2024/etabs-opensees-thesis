"""Regression checks for native accepted-state FVD and floor recording."""
from types import SimpleNamespace

import pytest


def test_checked_motion_preserves_final_component_and_substeps():
    from components.nonlinear_time_history.pilot_recording import checked_path_pair

    series = []
    factors = {81: 0.5, 82: -0.25}
    ops = SimpleNamespace(timeSeries=lambda *args: series.append(args),
                          pattern=lambda *args: None, getLoadFactor=factors.get)
    sample = checked_path_pair(ops, (81, 82), ([0., 0.1], [0., -0.05]), dt=.01, factor=10.)
    assert all(row[-1] == "-useLast" for row in series)
    assert sample(.005) == (.5, -.25)
    with pytest.raises(ValueError, match="acceleration"):
        sample(.01)
    factors.update({81: 1., 82: -.5})
    assert sample(.01) == (1., -.5)
    with pytest.raises(ValueError, match="outside"):
        sample(.01001)
    with pytest.raises(ValueError, match="samples"):
        checked_path_pair(ops, (81, 82), ([0.], [0., -.05]), dt=.01, factor=10.)


def test_full_kobe_clock_includes_windows_and_refinement():
    from components.nonlinear_time_history.pilot_recording import kobe_step_targets

    clock = [0.]
    for i in range(1, 4095):
        targets = kobe_step_targets(i)
        assert targets[-1] == i / 100
        finer = kobe_step_targets(i, refine_at_s=3.3005)
        assert set(targets) <= set(finer)
        clock.extend(finer)
    assert 3.300125 in clock and 3.3025 in clock and clock[-1] == 40.94
    assert all(a < b for a, b in zip(clock, clock[1:]))
    with pytest.raises(ValueError):
        kobe_step_targets(4095)


@pytest.mark.parametrize("count", [0, 20, 40])
def test_kobe_layout_counts_and_streaming(tmp_path, count):
    from components.nonlinear_time_history import pilot_recording as recording

    tags = list(range(100, 100 + count))
    inventory = dict(supports=list(range(1, 33)), devices=tags, dt_s=.01,
                     prescribed_steps=1, accepted_samples=2, floor_tags=[51], layout={0: "M1", 20: "M2", 40: "M6"}[count])
    with recording.LayoutHistory(tmp_path) as history:
        for t in [0., .01]:
            floor = dict.fromkeys(recording.STOREY_FIELDS, 0.)
            floor.update(time_s=t, master_tag=51, UX_m=t, drift_Y=-t)
            devices = [dict(time_s=t, element_tag=n,
                            **dict.fromkeys(recording.DEVICE_RESPONSE_FIELDS, 0.)) for n in tags]
            row = history.record(SimpleNamespace(reactions=lambda *args: None), t, ground=(0., 1.),
                                 floors=[floor], supports=inventory["supports"], devices=devices,
                                 reaction=lambda tag: [0., 0., 1., 0., 0., 0.])
            assert row["base_Fz_kN"] == 32 and row["max_drift_Y"] == row["roof_X_m"] == t
        with pytest.raises(ValueError, match="floor response"):
            history.record(None, 0., ground=(0., 1.), floors=[floor], supports=inventory["supports"],
                           devices=[], reaction=None)
    assert recording.verify_kobe_histories(tmp_path, **inventory) == 2
    with pytest.raises(ValueError, match="inventories"):
        recording.verify_kobe_histories(tmp_path, **dict(inventory, layout="M4" if count != 20 else "M6"))
    with pytest.raises(ValueError, match="tag inventory"):
        recording.verify_kobe_histories(tmp_path, **dict(inventory, floor_tags=[52]))
    with (tmp_path / recording.GROUND_FILE).open("a") as stream:
        stream.write("0.02,0.0,0.0\n")
    with pytest.raises(ValueError, match="extra"):
        recording.verify_kobe_histories(tmp_path, **inventory)
    with pytest.raises(FileExistsError), recording.LayoutHistory(tmp_path) as history:
        history.append("Building_History.csv", [{"time_s": 0.}])


@pytest.mark.parametrize("fault, message", [
    (None, None), ("skip_step", "prescribed sample"), ("clock", "clock"),
    ("duplicate_tag", "tag inventory"), ("nonfinite", "finite"), ("extra_sample", "extra sample"),
    ("no_baseline", "gravity baseline"),
])
def test_kobe_histories_require_the_same_committed_samples_and_tags(tmp_path, fault, message):
    import csv

    from components.nonlinear_time_history import pilot_recording as recording

    times = [0., .005, .01, .02] if fault != "skip_step" else [0., .005, .02]
    if fault == "no_baseline":
        times = times[1:]
    supports, devices = range(1, 33), range(41, 81)

    def write(name, headings, rows):
        with (tmp_path / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(headings)
            writer.writerows(rows)

    write("Building_History.csv", recording.BUILDING_FIELDS, [(t, *([0.] * 7)) for t in times])
    reactions = [(t, node, *([0.] * 6)) for t in times for node in supports]
    if fault == "duplicate_tag":
        reactions[1] = reactions[0]
    write("Physical_32_Reactions.csv", ("time_s", "support_tag", *recording.REACTION_FIELDS), reactions)

    device_times = times if fault != "clock" else [0., .004, .01, .02]
    if fault == "extra_sample":
        device_times = [*times, .03]
    rows = [(t, tag, 0., 0., 0.) for t in device_times for tag in devices]
    if fault == "nonfinite":
        rows[0] = (0., devices[0], 0., 0., float("nan"))
    write("Native_Device_History.csv", ("time_s", "element_tag", *recording.DEVICE_RESPONSE_FIELDS), rows)

    def verify():
        return recording.verify_kobe_histories(tmp_path, supports=supports, devices=devices,
                                               dt_s=.01, prescribed_steps=2, accepted_samples=len(times))

    if message:
        with pytest.raises(ValueError, match=message):
            verify()
    else:
        assert verify() == len(times)


def test_accepted_replay_uses_recorded_algorithms_and_checks_response(tmp_path):
    from hashlib import sha256

    from components.nonlinear_time_history.replay_prefix import AcceptedReplayPrefix

    history = tmp_path / "Building_History.csv"
    history.write_text(
        "time_s,roof_X_m,roof_Y_m,max_drift_X,max_drift_Y,base_Fx_kN,base_Fy_kN,base_Fz_kN\n"
        "0,0,0,0,0,0,0,1\n0.01,0.001,0,0,0,2,0,1\n0.01125,0.0011,0,0,0,3,0,1\n",
    )
    log = tmp_path / "Worker.log"
    log.write_text(
        "[NLTHA RECOVERY ACCEPTED] algorithm=KrylovNewton t_s=0.01 dt_s=0.01 "
        "test=NormDispIncr tol=1e-08 disp_norm=1e-09\n"
        "[NLTHA RECOVERY ACCEPTED] algorithm=Newton t_s=0.01125 dt_s=0.00125 "
        "test=NormDispIncr tol=1e-08 disp_norm=1e-09\n",
    )
    replay = AcceptedReplayPrefix(dict(
        history_path=str(history), history_sha256=sha256(history.read_bytes()).hexdigest(),
        log_path=str(log), log_sha256=sha256(log.read_bytes()).hexdigest(), first_continuation_dt_s=.0003125,
    ), .01)
    clock = 0.
    trace = []

    def analyze(n, step):
        nonlocal clock
        trace.append(step)
        clock += step
        return 0

    ops = SimpleNamespace(getTime=lambda: clock, test=lambda *_: None,
                          algorithm=trace.append, analyze=analyze)
    record = lambda time_s: replay.check(dict(replay.expected, time_s=time_s))
    assert replay.advance(ops, .01, record, tolerance=1e-8, max_iterations=16) == .01
    assert replay.advance(ops, .02, record, tolerance=1e-8, max_iterations=16) == .01125
    assert trace[::2] == ["KrylovNewton", "Newton"]
    assert trace[1::2] == pytest.approx([.01, .00125])
    with pytest.raises(RuntimeError, match="Replay diverged.*base_Fx_kN"):
        replay.check(dict(replay.expected, time_s=.01125, base_Fx_kN=30.))


def test_replay_can_use_guard_terminated_receipt_at_verified_clock(tmp_path):
    import json

    from components.nonlinear_time_history.replay_prefix import AcceptedReplayPrefix, read_replay_prefix

    identity = dict(model_sha256="a", config_sha256="b", source_edb_sha256="c", workbook_sha256="d",
                    source_files={}, motion={"runtime_dt_s": .01}, variant="FVD40", orientation="XY",
                    rc_coupling={"frame_detailing_trial": {}})
    slot = tmp_path / "FVD40_XY"
    attempt = slot / "Attempt_123"
    attempt.mkdir(parents=True)
    (slot / "Progress.json").write_text(json.dumps(dict(
        identity, status="FAILED", attempt=attempt.name,
        failure="Non-finite trial response after nonlinear solver failure; evidence saved."
    )), encoding="utf-8")
    (slot / "Worker.log").write_text("", encoding="utf-8")
    (attempt / "Building_History.csv").write_text(
        "time_s,roof_X_m,roof_Y_m,max_drift_X,max_drift_Y,base_Fx_kN,base_Fy_kN,base_Fz_kN\n"
        "0,0,0,0,0,0,0,1\n0.01,0.001,0,0,0,2,0,1\n",
        encoding="utf-8")
    rejection = attempt / "Last_Rejected_Step_Evidence.json"
    evidence = dict(status="FAILED_STEP_DIAGNOSTIC", analysis_time_status="FINITE",
                    analysis_time_s=.01, return_code=-3, attempt_dt_s=.01,
                    nonfinite_elements=[{"tag": 5, "response": "globalForce"}])
    rejection.write_text(json.dumps(evidence), encoding="utf-8")
    plan = read_replay_prefix(tmp_path, identity)
    replay = AcceptedReplayPrefix(plan, .01)
    assert replay.continuation_dt == pytest.approx(.005)
    evidence["analysis_time_s"] = .02
    rejection.write_text(json.dumps(evidence), encoding="utf-8")
    with pytest.raises(ValueError, match="does not match the last accepted clock"):
        read_replay_prefix(tmp_path, identity)
    with pytest.raises(ValueError, match="rejection changed"):
        AcceptedReplayPrefix(plan, .01)


def test_replay_can_carry_verified_line_search_substeps_after_a_second_failure(tmp_path):
    import json

    from components.nonlinear_time_history.replay_prefix import AcceptedReplayPrefix, read_replay_prefix

    identity = dict(model_sha256="a", config_sha256="b", source_edb_sha256="c", workbook_sha256="d",
                    source_files={}, motion={"runtime_dt_s": .01}, variant="FVD40", orientation="XY",
                    rc_coupling={})
    header = "time_s,roof_X_m,roof_Y_m,max_drift_X,max_drift_Y,base_Fx_kN,base_Fy_kN,base_Fz_kN\n"
    original_rows = "0,0,0,0,0,0,0,1\n0.01,0.001,0,0,0,2,0,1\n"

    def archive(name, rows, log, **fields):
        root = tmp_path / name
        slot = root / "FVD40_XY"
        attempt = slot / "Attempt_123"
        attempt.mkdir(parents=True)
        (attempt / "Building_History.csv").write_text(header + rows, encoding="utf-8")
        (slot / "Worker.log").write_text(log, encoding="utf-8")
        (slot / "Progress.json").write_text(json.dumps(dict(
            identity, status="FAILED", attempt=attempt.name,
            failure="Nonlinear step failed at t=0.01s, dt=0.005s after Newton", **fields,
        )), encoding="utf-8")
        return root

    first = read_replay_prefix(archive("first", original_rows, ""), identity)
    second = archive(
        "second", original_rows + "0.0125,0.0012,0,0,0,3,0,1\n",
        "[NLTHA RECOVERY ACCEPTED] algorithm=NewtonLineSearch t_s=0.0125 dt_s=0.0025 "
        "test=NormDispIncr tol=1e-08 disp_norm=1e-09\n",
        accepted_replay=first, rc_replay_line_search=True, replay_continuation_started_s=.01,
    )
    replay = AcceptedReplayPrefix(read_replay_prefix(second, identity), .01)
    clock = 0.
    commands = []

    def analyze(_steps, step):
        nonlocal clock
        clock += step
        return 0

    ops = SimpleNamespace(getTime=lambda: clock, test=lambda *args: commands.append(args),
                          algorithm=commands.append, analyze=analyze)
    replay.advance(ops, .02, lambda time_s: replay.check(dict(replay.expected, time_s=time_s)),
                   tolerance=1e-8, max_iterations=16)
    assert clock == pytest.approx(.0125)
    assert commands == [("NormDispIncr", 1e-8, 16, 0), "Newton",
                        ("NormDispIncr", 1e-8, 48, 0), "NewtonLineSearch"]

    (tmp_path / "first" / "FVD40_XY" / "Worker.log").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="log changed"):
        AcceptedReplayPrefix(read_replay_prefix(second, identity), .01)


def test_replay_continuation_selects_line_search_without_relaxing_test():
    from components.nonlinear_time_history.runner_and_gui import _advance_nonlinear_interval

    clock = 2.35125
    commands = []

    def analyze(_increments, dt):
        nonlocal clock
        clock += dt
        return 0

    ops = SimpleNamespace(getTime=lambda: clock, algorithm=lambda *args: commands.append(args),
                          test=lambda *args: commands.append(args), testIter=lambda: 1, analyze=analyze)
    diagnostics = dict(primary_algorithm="NewtonLineSearch", convergence_max_iterations=48,
                       convergence_tolerance=1e-8)
    assert _advance_nonlinear_interval(ops, .0003125, diagnostics=diagnostics)
    assert commands == [("NormDispIncr", 1e-8, 48, 0), ("NewtonLineSearch",)]
    assert diagnostics.get("relaxed_tolerance_steps", 0) == 0
    assert diagnostics["last_accepted_time_s"] == pytest.approx(2.3515625)


def test_selected_recovery_pins_attempt_and_uses_its_frozen_log(tmp_path):
    import json

    from components.nonlinear_time_history.replay_prefix import AcceptedReplayPrefix, read_replay_prefix

    identity = dict(model_sha256="a", config_sha256="b", source_edb_sha256="c", workbook_sha256="d",
                    source_files={}, motion={"runtime_dt_s": .01}, variant="FVD40", orientation="YX",
                    rc_coupling={}, prescribed_steps=4094, rc_full_record=True, solver_backend={"sha256": "e"})
    slot = tmp_path / "FVD40_YX"
    attempt = slot / "Attempt_123"
    attempt.mkdir(parents=True)
    (attempt / "Building_History.csv").write_text(
        "time_s,roof_X_m,roof_Y_m,max_drift_X,max_drift_Y,base_Fx_kN,base_Fy_kN,base_Fz_kN\n"
        "0,0,0,0,0,0,0,1\n0.005,0.001,0,0,0,2,0,1\n",
        encoding="utf-8")
    (attempt / "Worker.log").write_text(
        "[NLTHA RECOVERY ACCEPTED] algorithm=NewtonLineSearch t_s=0.005 dt_s=0.005 "
        "test=NormDispIncr tol=1e-08 disp_norm=1e-09\n", encoding="utf-8")
    (slot / "Progress.json").write_text(json.dumps(dict(
        identity, status="INTERRUPTED", attempt=attempt.name, reached_time_s=.005, native_mesh_sha256="f" * 64,
    )), encoding="utf-8")
    with pytest.raises(ValueError, match="selected attempt changed"):
        read_replay_prefix(tmp_path, identity, expected_attempt="Attempt_122")
    recovery = read_replay_prefix(tmp_path, identity, expected_attempt=attempt.name)
    (slot / "Worker.log").write_text("Another attempt started.", encoding="utf-8")
    assert recovery["parent_attempt"] == str(attempt)
    assert recovery["target_end_s"] == pytest.approx(40.94)
    assert recovery["native_mesh_sha256"] == "f" * 64
    assert AcceptedReplayPrefix(recovery, .01).rows[-1][2] == "NewtonLineSearch"
    with pytest.raises(ValueError, match="matching failed coupling pilot"):
        read_replay_prefix(tmp_path, dict(identity, solver_backend={"sha256": "changed"}))


def test_recovery_matches_clocks_across_log_precision(tmp_path):
    from hashlib import sha256

    from components.nonlinear_time_history.replay_prefix import AcceptedReplayPrefix

    history = tmp_path / "Building_History.csv"
    history.write_text(
        "time_s,roof_X_m,roof_Y_m,max_drift_X,max_drift_Y,base_Fx_kN,base_Fy_kN,base_Fz_kN\n"
        "0,0,0,0,0,0,0,1\n2.48,0,0,0,0,0,0,1\n2.4850976562500002,0,0,0,0,0,0,1\n", encoding="utf-8")
    log = tmp_path / "Worker.log"
    log.write_text(
        "[NLTHA RECOVERY ACCEPTED] algorithm=NewtonLineSearch t_s=2.48509765625 dt_s=0.00509765625 "
        "test=NormDispIncr tol=1e-08 disp_norm=1e-09\n", encoding="utf-8")
    plan = dict(first_continuation_dt_s=.002)
    for key, path in (("history", history), ("log", log)):
        plan[f"{key}_path"] = str(path)
        plan[f"{key}_sha256"] = sha256(path.read_bytes()).hexdigest()
    assert AcceptedReplayPrefix(plan, 2.48).rows[-1][2] == "NewtonLineSearch"


def test_worker_archives_attempt_log_and_terminal_receipt(tmp_path, monkeypatch):
    import json
    import sys

    from components.nonlinear_time_history import taylor_uls_pilot as pilot

    slot = tmp_path / "FVD40_XY"
    slot.mkdir()
    log = slot / "Worker.log"
    log.write_text("Older attempt\n", encoding="utf-8")

    def fail(_ops, _root, _slot, _attempt, _case, _plan, _pair, _values, _steps, progress):
        with log.open("a", encoding="utf-8") as stream:
            stream.write("NewtonLineSearch recovery rejected\n")
        progress["reached_time_s"] = .13
        raise RuntimeError("Expected test stop")

    ops = SimpleNamespace(wipe=lambda: None)
    monkeypatch.setitem(sys.modules, "openseespy", SimpleNamespace(opensees=ops))
    monkeypatch.setitem(sys.modules, "openseespy.opensees", ops)
    monkeypatch.setattr(pilot, "_solve", fail)
    with pytest.raises(RuntimeError, match="Expected test stop"):
        pilot._worker(tmp_path, slot, None, None, None, None, 1, {})
    progress = json.loads((slot / "Progress.json").read_bytes())
    attempt = slot / progress["attempt"]
    assert progress["status"] == "FAILED"
    assert json.loads((attempt / pilot.ATTEMPT_RECEIPT).read_bytes()) == progress
    assert (attempt / "Worker.log").read_text(encoding="utf-8") == "NewtonLineSearch recovery rejected\n"


@pytest.mark.parametrize("mesh_tags", [[], [9001, 9002]])
def test_kobe_support_gate_accepts_generated_mesh_with_32_foundations(tmp_path, monkeypatch, mesh_tags):
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.nonlinear_time_history import taylor_uls_pilot as pilot

    report = dict(gravity_base_support_tags=list(PROJECT_PRIMARY_32), support_case_evidence={
        "profile": "PHYSICAL_32", "excluded_mesh_point_tags": mesh_tags,
    })
    monkeypatch.setattr(pilot, "_build_trial_domain", lambda *_args, **_kwargs: (report, None))

    def reached_devices(_ops, _plan):
        raise RuntimeError("Physical support validation passed")

    monkeypatch.setattr(pilot, "_attach_devices", reached_devices)
    ops = SimpleNamespace(getFixedNodes=lambda: PROJECT_PRIMARY_32, getEleTags=lambda: [])
    with pytest.raises(RuntimeError, match="Physical support validation passed"):
        pilot._solve(ops, tmp_path, tmp_path, tmp_path, None, None, None, None, 1, {"variant": "FVD40"})


def test_recovery_mesh_fingerprint_uses_native_geometry_and_connectivity():
    from components.nonlinear_time_history.taylor_uls_pilot import _native_mesh_sha256

    nodes = {1: [0., 0.], 2: [1., 0.], 3: [2., 0.]}
    connectivity = {10: [1, 2], 20: [2, 3]}
    ops = SimpleNamespace(getNodeTags=lambda: tuple(nodes), nodeCoord=nodes.__getitem__,
                          eleNodes=connectivity.__getitem__)
    baseline = _native_mesh_sha256(ops, (10, 20))
    assert _native_mesh_sha256(ops, (20, 10)) == baseline
    connectivity[20] = [1, 3]
    assert _native_mesh_sha256(ops, (10, 20)) != baseline
    connectivity[20] = [2, 3]
    nodes[3][1] = 1.
    assert _native_mesh_sha256(ops, (10, 20)) != baseline


def test_native_viscous_damper_accepted_force_matches_after_rejected_step():
    """A forced rejection at nonzero velocity must preserve the next accepted path."""
    import math

    ops = pytest.importorskip("openseespy.opensees")

    def trajectory(reject):
        ops.wipe()
        ops.model("basic", "-ndm", 1, "-ndf", 1)
        ops.node(1, 0.)
        ops.node(2, 1.)
        ops.fix(1, 1)
        ops.mass(2, 10.)
        ops.uniaxialMaterial("ViscousDamper", 1, 362000., 5600., .4)
        ops.element("twoNodeLink", 1, 1, 2, "-mat", 1, "-dir", 1)
        ops.uniaxialMaterial("Elastic", 2, 5000.)
        ops.element("truss", 2, 1, 2, 1., 2)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 4000.)
        ops.constraints("Transformation")
        ops.numberer("Plain")
        ops.system("UmfPack")
        ops.test("NormDispIncr", 1e-10, 100, 0)
        ops.algorithm("Newton")
        ops.integrator("Newmark", .5, .25)
        ops.analysis("Transient")

        def state():
            return (ops.getTime(), ops.nodeDisp(2, 1), ops.nodeVel(2, 1),
                    ops.nodeAccel(2, 1), *ops.eleResponse(1, "globalForce"))

        assert ops.analyze(4, .005) == 0
        before = state()
        assert before[2] != 0.
        if reject:
            ops.test("NormDispIncr", 1e-15, 1, 0)
            assert ops.analyze(1, .005) == -3
            rejected = state()
            assert rejected[:4] == before[:4]
            print("Post-rejection damper response finite:", all(map(math.isfinite, rejected[4:])))
            ops.test("NormDispIncr", 1e-10, 100, 0)
        assert ops.analyze(2, .0025) == 0
        return state()

    try:
        expected = trajectory(False)
        assert trajectory(True) == pytest.approx(expected, rel=1e-10, abs=1e-10)
    finally:
        ops.wipe()


def test_five_second_motion_keeps_input_samples_and_explicitly_ends_excitation():
    from components.nonlinear_time_history.taylor_uls_pilot import _diagnostic_motion

    original = [list(range(501)), [-value for value in range(501)]]
    pair, values, n, details = _diagnostic_motion(
        {"runtime_dt_s": .01}, original, ("ModifiedNewton", .0025, .5))
    assert n == 2200 and pair["runtime_dt_s"] == .0025
    assert details["full_record"] is False
    for axis in (0, 1):
        assert values[axis][:2001:4] == pytest.approx(original[axis])
        assert values[axis][2001] == pytest.approx(original[axis][-1] * .75)
        assert values[axis][2004:] == [0.] * (2201 - 2004)


def test_edge_drift_uses_real_aligned_perimeter_nodes_and_gravity_reference():
    from components.nonlinear_time_history.pilot_recording import prepare_edge_sampler

    gravity = {1:[.01,.02], 2:[.03,.05], 3:[.02,.04], 4:[.04,.06]}
    model = dict(base_z_m=0., nodes={"1": [0., 0., 4.], "2": [0., 0., 8.],
                                    "3": [2., 0., 4.], "4": [2., 0., 8.]},
                 diaphragms=[dict(storey_number=1, master_tag=10, master_xyz=[1.,0.,4.], slave_node_tags=[1,3]),
                             dict(storey_number=2, master_tag=20, master_xyz=[1.,0.,8.], slave_node_tags=[2,4])])
    sample = prepare_edge_sampler(SimpleNamespace(nodeDisp=gravity.__getitem__), model)
    assert all(row["drift_X"] == 0 for row in sample(0.))
    gravity[1][0] += .04
    gravity[2][0] += .12
    row = next(row for row in sample(.1) if row["lower_tag"] == 1)
    assert row["upper_tag"] == 2 and row["drift_X"] == pytest.approx(.02)


def test_floor_records_use_applied_native_acceleration_and_gravity_reference():
    from components.nonlinear_time_history.pilot_recording import prepare_storey_sampler
    from components.shared.runtime_utilities import uniform_acceleration

    displacements = {1: [0.002, 0.003, 0, 0, 0, 0.01], 2: [0.01, 0, 0, 0, 0, 0.02]}
    ops = SimpleNamespace(nodeDisp=displacements.__getitem__,
                          nodeVel=lambda tag: [0.]*6,
                          nodeAccel=lambda tag: [4.0 + tag, -2., 0., 0., 0., 0.],
                          getLoadFactor={17: -1., 19: 3.}.__getitem__)
    groups = [dict(storey_number=1, master_tag=1, master_xyz=[0,0,6.0]),
              dict(storey_number=2, master_tag=2, master_xyz=[0,0,10.0])]
    sample = prepare_storey_sampler(ops, groups, base_z_m=2.)
    displacements[1] = [0.042, 0.003, 0, 0, 0, 0.013]
    displacements[2] = [0.09, 0.008, 0, 0, 0, 0.025]
    applied = uniform_acceleration(ops, (17,19))
    floors = list(sample(.12, applied))
    assert len(floors) == 2
    assert floors[0]["drift_X"] == pytest.approx(.01)
    assert floors[1]["drift_X"] == pytest.approx(.01)
    assert floors[1]["relative_accel_X_m_s2"] == 6.
    assert floors[1]["absolute_accel_X_m_s2"] == 5.
    assert floors[1]["absolute_accel_Y_m_s2"] == 1.
    assert floors[1]["interstorey_RZ_rad"] == pytest.approx(.002)
    assert uniform_acceleration(ops, (17,None), length_to_m=.001) == (-.001,0.)


def test_maxwell_recorder_excludes_spring_energy_and_accepts_uneven_steps():
    from components.nonlinear_time_history.pilot_recording import prepare_maxwell_sampler

    baseline = dict(time_s=0.,element_tag=50,relative_displacement_m=0.,
                    relative_velocity_m_s=0.,signed_force_kN=0.)
    sample = prepare_maxwell_sampler(dict(K=100.,Cd=10.,alpha=.5),baseline)
    start = sample(baseline)
    assert start["dashpot_energy_kJ"] == 0.
    second = sample(dict(baseline,time_s=.3,relative_displacement_m=.2,signed_force_kN=-10.))
    assert second["piston_displacement_m"] == pytest.approx(.3)
    assert second["implied_piston_velocity_m_s"] == pytest.approx(-1.)
    assert second["dashpot_power_kW"] == 10.
    assert second["dashpot_energy_kJ"] == pytest.approx(1.5)
    assert second["spring_energy_change_kJ"] == pytest.approx(.5)
    with pytest.raises(ValueError,match="increasing"):
        sample(dict(baseline,time_s=.2))


def test_energy_recorder_queries_uniform_ground_once_at_each_accepted_state():
    from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder

    calls = []
    ops = SimpleNamespace(getNodeTags=lambda: [1,2],nodeDisp=lambda tag: [0.],nodeMass=lambda tag,dof: 1.,
                          nodeVel=lambda tag: [1.])
    def ag(t):
        calls.append(t)
        return 2.
    recorder = EnergyBalanceRecorder(ops, structural_tags=[], ground_accel={1: ag})
    recorder.start()
    recorder.step(.5)
    assert calls == [0.,.5]
    assert recorder.rows[-1]["input_kJ"] == pytest.approx(-2.)


def test_reuse_skips_corrupt_and_missing_attempt_outputs(tmp_path):
    import json

    from components.nonlinear_time_history.taylor_uls_pilot import COMPLETE, PILOT_RESULT, _completed
    from components.shared.file_hashing import sha256_file

    identity = {"prescribed_steps": 6}
    valid = tmp_path / "Attempt_1"
    valid.mkdir()
    (valid / "Energy_Balance.json").write_text("sample", encoding="utf-8")
    result = {
        **identity,
        "status": COMPLETE,
        "accepted_steps": 6,
        "outputs": {"Energy_Balance.json": sha256_file(valid / "Energy_Balance.json")},
    }
    (valid / PILOT_RESULT).write_text(json.dumps(result), encoding="utf-8")
    missing = tmp_path / "Attempt_2"
    missing.mkdir()
    (missing / PILOT_RESULT).write_text(json.dumps(result), encoding="utf-8")
    broken = tmp_path / "Attempt_3"
    broken.mkdir()
    (broken / PILOT_RESULT).write_text("{", encoding="utf-8")
    assert _completed(tmp_path, identity) == (valid / PILOT_RESULT, result)



def test_coupling_research_pilot_uses_the_five_second_yx_registered_motion(tmp_path, monkeypatch):
    import json
    from components.model import lintel_beam_hinge
    from components.nonlinear_time_history import taylor_uls_pilot as pilot

    case = SimpleNamespace(root=tmp_path / "export", model_sha256="a"*64,
                           config_sha256="b"*64, source_edb_sha256="c"*64)
    manifest = dict(model_data_sha256=case.model_sha256,
                    model_config_sha256=case.config_sha256, source_edb_sha256=case.source_edb_sha256,
                    engineering_acceptance="RESEARCH_ONLY", wall_research_overrides={"wall.rho_y": .005})
    demand = tmp_path / "Demand.json"
    demand.write_text(json.dumps(manifest), encoding="utf8")
    monkeypatch.setattr(lintel_beam_hinge, "lintel_objects", lambda: dict.fromkeys(range(100)))
    monkeypatch.setattr(pilot, "load_case", lambda _: case)
    monkeypatch.setattr(pilot, "linked_gui_pairs", lambda _: [dict(pair_id="Kobe", x_path="A", y_path="B")])
    calls = []

    def verify_inputs(source, book, component_a, component_b, duration, orientation):
        assert source == case.root and (component_a.name, component_b.name) == ("A", "B")
        assert (duration, orientation) == (5., "YX")
        return case, dict(workbook_sha256="d"*64, source_sha256={}), {}, [[0.], [0.]], 500

    monkeypatch.setattr(pilot, "_trial_inputs", verify_inputs)
    monkeypatch.setattr(pilot, "native_solver_identity", lambda _: {"native_backend_sha256": "1"*64})
    monkeypatch.setattr(pilot, "_worker", lambda *args: calls.append(args))
    args = [str(case.root), str(tmp_path/"sized.xlsx"), str(tmp_path/"run"),
            "--rc-coupling-demand", str(demand), "--worker", "FVD40_YX"]
    pilot.main(args)
    entry = calls[0][-1]
    assert entry["rc_coupling"]["hinges"] == 100
    assert entry["rc_coupling"]["material_overrides"] == {"wall.rho_y": .005}
    assert entry["prescribed_steps"] == 500 and entry["orientation"] == "YX"
    assert entry["solver_backend"] == {"native_backend_sha256": "1"*64}
    manifest["source_edb_sha256"] = "e"*64
    demand.write_text(json.dumps(manifest), encoding="utf8")
    with pytest.raises(ValueError, match="different source revision"):
        pilot.main(args)


def test_completed_coupling_worker_saves_rollback_tags_in_all_receipts(tmp_path, monkeypatch):
    import json
    import sys
    from types import ModuleType

    from components.nonlinear_time_history import taylor_uls_pilot as pilot

    package = ModuleType("openseespy")
    package.opensees = ModuleType("openseespy.opensees")
    package.opensees.wipe = lambda: None
    monkeypatch.setitem(sys.modules, "openseespy", package)
    monkeypatch.setitem(sys.modules, "openseespy.opensees", package.opensees)

    def finish(ops, root, slot, attempt, case, plan, pair, values, steps, status):
        status.update(status=pilot.RC_COUPLING_COMPLETE, phase="RESULTS",
                      accepted_steps=steps, reached_time_s=5.0,
                      recovery={"maxwell_rollback_tags": frozenset({101, 82})})

    monkeypatch.setattr(pilot, "_solve", finish)
    slot = tmp_path / "FVD40_XY"
    pilot._worker(tmp_path, slot, None, None, None, None, 500, {"prescribed_steps": 500})
    live = json.loads((slot / "Progress.json").read_bytes())
    attempt = slot / live["attempt"]
    for name in (pilot.PILOT_RESULT, pilot.ATTEMPT_RECEIPT):
        assert json.loads((attempt / name).read_bytes()) == live
    assert live["recovery"]["maxwell_rollback_tags"] == [82, 101]
    assert live["reached_time_s"] == 5.0
    assert not (attempt / "Error.log").exists()


def test_coupling_retry_rebuilds_transformation_objects_before_retrying_committed_clock():
    from components.nonlinear_time_history import taylor_uls_pilot as pilot

    time = 0.0
    rebuilds = []
    attempts = []

    def analyze(steps, dt):
        nonlocal time
        attempts.append((steps, dt, time, len(rebuilds)))
        if len(attempts) == 1:
            return -3
        time += dt
        return 0

    ops = SimpleNamespace(
        analyze=analyze, getTime=lambda: time, getNodeTags=lambda: [], test=lambda *_: None,
        wipeAnalysis=lambda: rebuilds.append(("analysis", time)),
        constraints=lambda kind: rebuilds.append((kind, time)),
        numberer=lambda *_: None, system=lambda *_: None, algorithm=lambda *_: None,
        integrator=lambda *settings: rebuilds.append((settings, time)), analysis=lambda *_: None,
    )
    recovery = dict(convergence_tolerance=1e-8, convergence_max_iterations=16)
    rebuild = pilot._coupling_retry(ops, recovery, dict(tolerance=1e-8, max_iterations=16, linear_solver="UmfPack"))
    assert pilot._advance_nonlinear_interval(ops, .01, diagnostics=recovery, on_reject=rebuild) == 1
    assert attempts == [(1, .01, 0.0, 0), (1, .01, 0.0, 3)]
    assert rebuilds == [("analysis", 0.0), ("Transformation", 0.0), (("Newmark", .5, .25), 0.0)]
    assert recovery["retry_analysis_rebuilds"] == 1
    assert recovery["accepted_test_tolerance"] == 1e-8


def test_opening_formulation_preserves_cells_and_records_operator_choice():
    from components.nonlinear_time_history.taylor_native_research import replace_opening_cells

    active = {101: ("ShellMITC4", (1, 2, 3, 4)), 102: ("ShellMITC4", (4, 3, 5, 6))}
    calls = []
    def add(kind, tag, *args):
        calls.append((kind, tag, args))
        active[tag] = kind, args[:4]

    ops = SimpleNamespace(eleNodes=lambda tag: active[tag][1], eleType=lambda tag: active[tag][0],
                          remove=lambda kind, tag: active.pop(tag), element=add)
    rows = [dict(child_tags=[101, 102], child_nodes=[[1, 2, 3, 4], [4, 3, 5, 6]], section_tag=300)]
    with pytest.raises(ValueError, match="inventory"):
        replace_opening_cells(ops, rows + rows, enhanced_strains=False)
    with pytest.raises(ValueError, match="connectivity"):
        replace_opening_cells(ops, [dict(rows[0], child_nodes=[[1, 2, 3, 4], [4, 3, 6, 5]])],
                              enhanced_strains=False)
    assert not calls and len(active) == 2
    receipt = replace_opening_cells(ops, rows, enhanced_strains=False)
    assert calls == [("ASDShellQ4", 101, (1, 2, 3, 4, 300, "-noeas")),
                     ("ASDShellQ4", 102, (4, 3, 5, 6, 300, "-noeas"))]
    assert receipt == {"formulation": "ASDShellQ4 -noeas", "elements": 2}


def test_thin_floor_trial_requires_explicit_nonlinear_route(tmp_path):
    from components.model.assembly import build_complete_model

    with pytest.raises(ValueError, match="nonlinear research"):
        build_complete_model(tmp_path, thin_floor_audit=b"no source")


def test_thin_floor_trial_requires_complete_matching_source():
    import csv
    import hashlib
    import io
    import json
    from components.model.assembly import _thin_floor_trial

    props = dict(property="Test", material="RC", thickness=.15, E=30.e6, nu=.2)
    floor = dict(category="FLOOR", object="21", properties=props)
    panels = [floor, dict(floor), dict(category="SHEAR WALL", object="22")]
    def source(shell=1, h=.15, mat="RC", code=0, copies=1):
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["etabs_area_object", "geometry_category", "property_type", "assigned_property", "raw_property_api"])
        for _ in range(copies):
            writer.writerow(["21", "FLOOR", "slab", "Test",
                             json.dumps({"GetSlab": str([0, shell, mat, h, 0, "", "", code])})])
        return buf.getvalue().encode()

    cfg = dict(slab_bending_factor=.25, slab_bending_factor_sls=.35)
    for state, factor in (("ULS", .25), ("SLS", .35)):
        check = _thin_floor_trial(panels, source(), cfg, state)
        assert check["source_sha256"] == hashlib.sha256(source()).hexdigest()
        assert (check["objects"], check["panels"], check["element"]) == (1, 2, "ShellDKGQ")
        assert check["bending_factor"] == factor
    for bad in (source(shell=2), source(shell=3), source(h=.18), source(mat="Other"),
                source(code=1), source(copies=2), source(copies=0)):
        with pytest.raises(ValueError, match="floor"):
            _thin_floor_trial(panels, bad, cfg, "ULS")
    with pytest.raises(ValueError, match="floor"):
        _thin_floor_trial(panels, source(), dict(cfg, slab_bending_factor=.35), "ULS")
    with pytest.raises(ValueError, match="floor"):
        _thin_floor_trial([floor, dict(floor, properties=dict(props, E=28.e6))], source(), cfg, "ULS")


def test_thin_floor_native_panel_preserves_section_depth_mass_and_nodes():
    from components.model.assembly import _add_thin_floor_panel

    elements, sections = [], []
    ops = SimpleNamespace(element=lambda *args: elements.append(args),
                          section=lambda *args: sections.append(args),
                          eleType=lambda tag: "ShellDKGQ", eleNodes=lambda tag: [1, 2, 3, 4])
    trial = dict(element="ShellDKGQ", section="ElasticMembranePlateSection", bending_factor=.25)
    props = dict(property="Panel", material="RC", thickness=.15, E=30.e6, nu=.2)
    panel = dict(category="FLOOR", nodes=[1, 2, 3, 4], properties=props)
    used = {"Panel": 500000}
    _add_thin_floor_panel(ops, 11, panel, used, trial)
    assert sections == [("ElasticMembranePlateSection", 500001, 30.e6, .2, .15, 0., .25)]
    assert elements == [("ShellDKGQ", 11, 1, 2, 3, 4, 500001)]
    with pytest.raises(ValueError, match="connectivity"):
        _add_thin_floor_panel(ops, 12, dict(panel, nodes=[1, 3, 4, 6]), used, trial)
    assert len(sections) == 1


def test_thin_floor_trial_is_explicit_and_recorded(tmp_path, monkeypatch):
    import hashlib
    import json
    from components.nonlinear_time_history import taylor_native_research as trial

    model = tmp_path / "model"
    model.mkdir()
    demand = tmp_path / "demand.json"
    demand.write_bytes(b"{}")
    rc = dict(input_file=str(demand), sha256=hashlib.sha256(b"{}").hexdigest(),
              material_overrides={}, hinges=1)
    calls = []
    def build(_folder, **kwargs):
        calls.append(kwargs)
        report = dict(lintel_hinge_tags={"1": 91})
        if "thin_floor_audit" in kwargs:
            report["thin_floor_trial"] = dict(element="ShellDKGQ", panels=2)
        return report

    monkeypatch.setattr(trial, "build_complete_model", build)
    monkeypatch.setattr(trial, "require_unlinked_export_path", lambda x: x)
    monkeypatch.setattr(trial, "source_file_fingerprints", lambda x: {})
    monkeypatch.setattr(trial, "require_seismic_build_report", lambda x: None)
    monkeypatch.setattr(trial, "require_runtime_support_case", lambda *args: None)
    args = (None, dict(source_sha256={}), model)
    trial._build_trial_domain(*args, rc_coupling=rc)
    assert "thin_floor_audit" not in calls[0]
    with pytest.raises(ValueError, match="nonlinear"):
        trial._build_trial_domain(*args, thin_floor_audit=b"source")
    trial._build_trial_domain(*args, rc_coupling=rc, thin_floor_audit=b"source")
    assert calls[1]["thin_floor_audit"] == b"source"
    assert json.loads((tmp_path / "Thin_Floor_Trial.json").read_bytes()) == dict(element="ShellDKGQ", panels=2)
