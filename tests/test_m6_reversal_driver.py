"""Exercise the M6-only control without importing a staged worker or a building."""

import csv
import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from components.nonlinear_time_history import failure_evidence, runner_and_gui

METHOD = "NewtonInitialThenCurrent"
NEWTON = ("Newton", "-initialThenCurrent")
SEARCH = ("NewtonLineSearch",)
FLAGS = ["--edge", "--shared"]
OPTION = "--initial-then-current"
FALLBACK = "--reversal-fallback"


@pytest.fixture
def history(tmp_path, monkeypatch):
    """Stub the private staged imports, keeping the repository stepper."""
    repo = Path(__file__).resolve().parents[1]
    advance = runner_and_gui._advance_nonlinear_interval
    driver = Mock(_advance_nonlinear_interval=advance, EnergyBalanceRecorder=advance)
    modules = {
        "paths": Mock(OUT=tmp_path / "Layouts", REPO=repo),
        "modal": Mock(driver=driver),
        "Build_Regular": Mock(
            read=lambda p: json.loads(p.read_bytes()), digest=lambda p: "hash"
        ),
        "Regular_M0_History": Mock(GridRecorder=object),
        "Run_M6_Graded_Kobe_Diagnostic": Mock(),
        "m6_newton_probe": Mock(),
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    spec = importlib.util.spec_from_file_location(
        "history", repo / "tools/kobe_recovery/history.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inputs(history, peak):
    source = "PeakPair" if peak else "SharedPair"
    home = history.OUT.parent / "M6_Edge_Kobe/Load_Path" / source
    modal = home / "Modal_96"
    modal.mkdir(parents=True)
    (modal / "Demand.json").write_text('{"header_attachment":"SHARED_NODES"}')
    (modal / "Verified.json").write_text('{"layout":"M6","demand":"hash"}')
    return home


@pytest.mark.parametrize("peak", [False, True])
@pytest.mark.parametrize("option", [OPTION, FALLBACK])
def test_separate_output_and_unchanged_inputs(history, tmp_path, peak, option):
    home = inputs(history, peak)
    out = tmp_path / "control" / "YX"
    flags = [*FLAGS, *(["--peak"] if peak else [])]
    fallback = option == FALLBACK
    sys.modules["m6_newton_probe"].verify_newton.return_value = {"flag": NEWTON[1]}
    history.main(["M6", "YX", out, "96", *flags, option])
    call = history.driver.run.call_args
    assert call.args == (out, "YX")
    assert call.kwargs["layout_demand"] == home / "Modal_96/Demand.json"
    assert call.kwargs["builder"].keywords == {
        "edge": True,
        "peak": peak,
        "initial_then_current": not fallback,
        "reversal_fallback": fallback,
        "verified_flag": NEWTON[1],
    }
    assert history.driver._advance_nonlinear_interval.func is history.reversal_advance
    assert history.driver._advance_nonlinear_interval.keywords["fallback"] == fallback
    scope = history.reversal_scope("M6", home, True, peak, fallback=fallback)
    assert scope["input_study"] == home.name and scope["diagnostic_only"]
    key = "fallback_algorithm" if fallback else "primary_algorithm"
    assert scope[key] == METHOD
    assert tuple(scope[key + "_args"]) == NEWTON
    if fallback:
        assert scope["primary_algorithm"] == "Newton"
        assert scope["primary_algorithm_args"] == ["Newton"]
        assert scope["recovery_policy"].startswith(f"Newton then {METHOD}")
    history.main(["M6", "XY", home / "XY", "96", *flags])
    sys.modules["m6_newton_probe"].verify_newton.assert_called_once_with(history.ops)
    assert history.driver._advance_nonlinear_interval is history.shared_advance
    assert not history.driver.run.call_args.kwargs["builder"].keywords[
        "initial_then_current"
    ]


@pytest.mark.parametrize("option", [OPTION, FALLBACK])
def test_missing_native_behavior_blocks_launch(history, tmp_path, option):
    inputs(history, False)
    probe = sys.modules["m6_newton_probe"].verify_newton
    probe.side_effect = ValueError("Probe failed")
    with pytest.raises(ValueError, match="Probe failed"):
        history.main(["M6", "XY", tmp_path / "trial", "96", *FLAGS, option])
    history.driver.run.assert_not_called()
    assert history.driver._advance_nonlinear_interval is history.native_advance


def test_no_unverified_study_or_in_place_launch(history, tmp_path):
    home = inputs(history, False)
    out = tmp_path / "trial"
    for layout, dest, modes, flags in (
        ("M5", out, "96", FLAGS),
        ("M6", out, "48", FLAGS),
        ("M6", out, "96", ["--edge"]),
        ("M6", out, "96", [*FLAGS, FALLBACK]),
        ("M6", home / "XY", "96", FLAGS),
        ("M6", home.parent / "PeakPair/YX", "96", FLAGS),
        ("M6", tmp_path, "96", FLAGS),
    ):
        with pytest.raises(ValueError):
            history.main([layout, "XY", dest, modes, *flags, OPTION])
    (home / "Modal_96/Verified.json").write_text("{}")
    with pytest.raises(ValueError, match="Unverified"):
        history.main(["M6", "XY", out, "96", *FLAGS, OPTION])
    history.driver.run.assert_not_called()
    sys.modules["m6_newton_probe"].verify_newton.assert_not_called()


@pytest.fixture
def profile():
    return {
        "convergence_tolerance": 1e-8,
        "convergence_max_iterations": 48,
        "efficient_recovery": True,
        "early_algorithm_fallback": True,
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
    }


class Clock:
    def __init__(self, *codes):
        self.codes = iter(codes)
        self.time = 0.0
        self.tests = []
        self.calls = []

    def test(self, *args):
        self.tests.append(args)

    def algorithm(self, *args):
        self.calls.append(args)

    def analyze(self, n, dt):
        assert n == 1
        code = next(self.codes, 0)
        if not code:
            self.time += dt
        return code

    def getTime(self):
        return self.time

    def getNodeTags(self):
        return []

    def testIter(self):
        return 48


@pytest.mark.parametrize("fallback", [False, True])
def test_cutback_and_receipts(history, profile, tmp_path, fallback):
    ops = Clock(-3, -3, -3, 0, 0) if fallback else Clock(-3, -3, 0, -3, 0)
    rejects = []
    accepts = []
    assert (
        history.reversal_advance(
            ops,
            0.01,
            out=tmp_path,
            fallback=fallback,
            diagnostics=profile,
            on_reject=lambda: rejects.append(profile["last_failed_algorithm"]),
            on_accept=lambda: accepts.append(ops.time),
        )
        == 2
    )
    if fallback:
        assert rejects == ["Newton", METHOD, "NewtonLineSearch"]
        assert ops.calls == [("Newton",), NEWTON, SEARCH, SEARCH, SEARCH]
    else:
        assert rejects == [METHOD, "NewtonLineSearch", METHOD]
        assert ops.calls == [NEWTON, SEARCH, NEWTON, NEWTON, SEARCH]
    assert ops.tests == [("NormDispIncr", 1e-8, 48, 0)] * len(ops.calls)
    assert profile["first_accepted_step"]["algorithm"] == (
        "NewtonLineSearch" if fallback else METHOD
    )
    assert profile["early_cutbacks"] == 1
    with (tmp_path / "Accepted_Algorithms.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert [float(r["time_s"]) for r in rows] == accepts == [0.005, 0.01]
    assert [r["algorithm"] for r in rows] == [
        ("NewtonLineSearch" if fallback else METHOD),
        "NewtonLineSearch",
    ]
    assert all(float(r["tolerance"]) == 1e-8 for r in rows)


@pytest.mark.parametrize(("dt", "limit"), [(0.01, 7), (0.005, 5)])
@pytest.mark.parametrize("fallback", [False, True])
def test_depth_limit_and_final_fallbacks(
    history, profile, tmp_path, dt, limit, fallback
):
    ops = Clock(*([-3] * 40))
    with pytest.raises(RuntimeError, match=f"after {limit} subdivision levels"):
        history.reversal_advance(
            ops,
            dt,
            out=tmp_path,
            fallback=fallback,
            diagnostics=profile,
            on_reject=lambda: None,
            on_accept=lambda: None,
        )
    reduced = ([("Newton",)] if fallback else []) + [NEWTON, SEARCH]
    order = reduced + ([] if dt == 0.01 else [("KrylovNewton",)])
    if fallback:
        reduced = [SEARCH]
    last = [("Newton",)] + [
        ("KrylovNewton",),
        ("ModifiedNewton",),
    ]
    assert ops.calls == order + reduced * limit + last
    assert not (tmp_path / "Accepted_Algorithms.csv").exists()


@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize(
    "owner", [None, (15.5, 11.5, 72.2), (12.0, 12.0, 5.333333), (15.5, 6.5, 1.0)]
)
def test_maxwell_rollback_beats_same_step_line_search(
    history, profile, monkeypatch, tmp_path, fallback, owner
):
    ops = Clock(-3)
    ops.nodeCoord = lambda tag: owner
    scans = []

    def snapshot(ops, path, *, algorithm, return_code, **kwargs):
        scans.append((algorithm, return_code))
        return {
            "scan_scope": "FULL_DOMAIN",
            "return_code": return_code,
            "query_errors": [],
            "nonfinite_nodes": [],
            "last_iterate_correction": {
                "status": "RETAINED_SOLVER_CORRECTION",
                "nonfinite_equations": 0,
                "largest": [{"node_dofs": [{"node": 24291, "dof": 5}]}]
                if owner
                else [],
            },
            "nonfinite_element_response_count": int(bool(return_code)),
            "nonfinite_elements": [
                {"tag": 5, "response": "globalForce", "values": ["nan"]}
            ]
            if return_code
            else [],
        }

    monkeypatch.setattr(failure_evidence, "snapshot_failed_step", snapshot)
    ops.eleResponse = lambda *args: [1.0]
    profile.update(
        evidence_output_path=tmp_path / "scan.json", maxwell_rollback_tags={5}
    )
    history.reversal_advance(
        ops,
        0.01,
        out=tmp_path,
        fallback=fallback,
        diagnostics=profile,
        on_reject=lambda: None,
        on_accept=lambda: None,
    )
    primary = "Newton" if fallback else METHOD
    selected = NEWTON if not fallback or owner == (15.5, 11.5, 72.2) else SEARCH
    assert scans == [(primary, -3), (METHOD if selected == NEWTON else SEARCH[0], 0)]
    assert ops.calls == ([("Newton",), selected, SEARCH] if fallback else [NEWTON] * 3)
    assert profile["maxwell_rollback_recoveries"] == 1
    assert ops.time == 0.01


@pytest.mark.parametrize(
    "override",
    [
        {"convergence_max_iterations": 100},
        {"convergence_tolerance": 1e-6},
        {"final_relaxed_tolerance": 1e-6},
        {"recovery_strategy": "SMART_ANALYZE"},
    ],
)
def test_incompatible_profile_stops_before_solve(history, profile, tmp_path, override):
    ops = Clock()
    with pytest.raises(ValueError, match="strict"):
        history.reversal_advance(
            ops,
            0.01,
            out=tmp_path,
            diagnostics=profile | override,
            on_reject=lambda: None,
            on_accept=lambda: None,
        )
    assert not ops.calls


def test_unmodified_shared_recovery(history, profile):
    ops = Clock(-3, -3)
    history.shared_advance(
        ops, 0.01, diagnostics=profile, on_accept=lambda: None, on_reject=lambda: None
    )
    assert ops.calls == [("Newton",), SEARCH, SEARCH, SEARCH]
    assert "accepted_algorithm" not in profile


def test_native_single_spring_smoke(history, profile, tmp_path, monkeypatch):
    """Check native preflight and the transient API on disposable spring models."""
    from tools.kobe_recovery import m6_newton_probe

    ops = pytest.importorskip("openseespy.opensees")
    ops.wipe()
    try:
        inputs(history, False)
        monkeypatch.setitem(sys.modules, "m6_newton_probe", m6_newton_probe)
        history.ops = ops
        history.main(["M6", "XY", tmp_path / "trial", "96", *FLAGS, FALLBACK])
        history.driver.run.assert_called_once()
        assert not ops.getNodeTags() and not ops.getEleTags()
        ops.model("basic", "-ndm", 1, "-ndf", 1)
        ops.node(1, 0.0)
        ops.node(2, 0.0)
        ops.fix(1, 1)
        ops.mass(2, 1.0)
        ops.uniaxialMaterial("Steel01", 1, 0.1, 20000.0, 0.02)
        ops.element("zeroLength", 1, 1, 2, "-mat", 1, "-dir", 1)
        ops.timeSeries("Path", 1, "-dt", 0.01, "-values", 0, 1, -1, -1, 0)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 1.0)
        runner_and_gui._configure_nonlinear_transient(
            ops, tolerance=1e-8, max_iterations=48, linear_solver="UmfPack"
        )
        for _ in range(3):
            history.reversal_advance(
                ops,
                0.01,
                out=tmp_path,
                diagnostics=profile,
                on_accept=lambda: None,
                verified_flag=history.driver._advance_nonlinear_interval.keywords[
                    "verified_flag"
                ],
                on_reject=lambda: pytest.fail("Unexpected rejection"),
            )
        assert profile["algorithm_" + METHOD] == profile["accepted_steps"] == 3
        assert ops.getTime() == pytest.approx(0.03)
    finally:
        ops.wipe()
