"""No worker, building model or native domain is started by these tests."""

import csv
import json
import os
from pathlib import Path
from unittest.mock import Mock

import pytest

from tools.kobe_recovery import m6_cutback_control as control


@pytest.mark.parametrize("early", [False, True])
def test_benchmark_matches_direct_adapter_at_rejection_and_on_both_halves(early):
    # These are adapter inputs only. No fictitious device enters a native domain.
    runtime = Mock()
    trial = dict(control.P)
    if early:
        trial["full_step_max_iterations"] = control.direct.FULL_STEP_LIMIT
    state = {
        "maxwell_rollback_tags": range(40),
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
    }
    budgets = []

    def snapshot():
        budgets.append(state["convergence_max_iterations"])

    def advance(ops, dt, **kwargs):
        assert dt == 0.01
        assert kwargs["diagnostics"]["convergence_tolerance"] == 1e-7
        snapshot()
        kwargs["on_reject"]()
        snapshot()
        snapshot()

    runtime.shared_advance.side_effect = advance
    with control.direct.controls(runtime, trial):
        runtime.driver._advance_nonlinear_interval(
            None, 0.01, diagnostics=state, on_reject=snapshot
        )
    assert budgets == [control.budget(early, d) for d in (0, 1, 1, 1)]
    assert budgets == [8 if early else 24, 24, 24, 24]
    assert all(control.budget(early, d) == 24 for d in range(2, 8))


def solver():
    ops = Mock()
    ops.getTime.return_value = 0.3
    ops.analyze.return_value = -3
    ops.testIter.return_value = 9
    ops.testNorm.return_value = [1e-4] * 8
    ops.getNodeTags.return_value = [1]
    ops.nodeDisp.return_value = ops.nodeVel.return_value = (
        ops.nodeAccel.return_value
    ) = [0.0]
    return ops


def test_exhaustion_counts_actual_norms_and_rebuilds_at_24():
    ops = solver()
    row = control.attempt(ops, True, 0, "Newton")
    assert row["iterations"] == 8 and row["counter"] == 9
    assert [c.args for c in ops.test.call_args_list] == [
        ("NormDispIncr", 1e-7, 8, 0),
        ("NormDispIncr", 1e-7, 24, 0),
    ]
    ops.analyze.assert_called_once_with(1, 0.01)
    ops.wipeAnalysis.assert_called_once()


def test_guarded_probe_rebuilds_with_full_line_search_budget():
    ops = solver()
    ops.testIter.return_value = 11
    ops.testNorm.return_value = [1e-5] * 10
    row = control.attempt(ops, True, 0, "Newton", guarded=True)
    assert row["limit"] == row["iterations"] == control.direct.GUARDED_LIMIT == 10
    assert [call.args[2] for call in ops.test.call_args_list] == [10, 24]
    assert control.budget(True, 1, guarded=True) == 24
    assert control.budget(False, 0, guarded=True) == 24


def test_long_line_search_is_valid_at_five_ms():
    ops = solver()
    ops.getTime.side_effect = [0.3, 0.305]
    ops.testIter.return_value = 14
    ops.testNorm.return_value = [1e-4] * 13 + [1e-9]
    ops.analyze.return_value = 0
    row = control.attempt(ops, True, 1, "NewtonLineSearch")
    assert row["limit"] == 24 and row["iterations"] == 14
    ops.analyze.assert_called_once_with(1, 0.005)
    ops.wipeAnalysis.assert_not_called()


@pytest.mark.parametrize("issue", ["kinematics", "time", "code", "nan", "short"])
def test_unsafe_rejection_cannot_rebuild(issue):
    ops = solver()
    if issue == "kinematics":
        ops.nodeVel.side_effect = [[0.0], [0.001]]
    elif issue == "time":
        ops.getTime.side_effect = [0.3, 0.31]
    elif issue == "code":
        ops.analyze.return_value = -2
    elif issue == "nan":
        ops.testNorm.return_value[-1] = float("nan")
    else:
        ops.testIter.return_value = 5
    with pytest.raises(ValueError):
        control.attempt(ops, True, 0, "Newton")
    ops.wipeAnalysis.assert_not_called()


def test_unequal_signed_history_fails_without_success_receipt(tmp_path, monkeypatch):
    source, output = tmp_path / "Direct", tmp_path / "Results"
    monkeypatch.setattr(control.header, "inputs", lambda *args: ({},))
    record = {
        "shear_kN": 0.1,
        "slip_m": 0,
        "work_kJ": 0,
        "free_kN": 0,
        "free_kNm": 0,
        "balance_kN": 0,
    }
    attempt = {
        "start_s": 0,
        "dt_s": 0.01,
        "depth": 0,
        "algorithm": "Newton",
        "code": 0,
        "iterations": 2,
        "compute_s": 1,
        "norms": "[1e-4, 0.0]",
    }

    def changed(ops, data, smooth, early, **kwargs):
        return [dict(record, shear_kN=-0.1 if early else 0.1)], [attempt], 2, {}

    monkeypatch.setattr(control, "probe", changed)
    with pytest.raises(ValueError, match="Changed history"):
        control.benchmark(None, source, output, 1)
    assert not (output / "Results.json").exists()
    with pytest.raises(FileExistsError):
        control.benchmark(None, source, output, 1)
    with pytest.raises(ValueError, match="outside"):
        control.benchmark(None, source, source / "XY/output", 1)


def test_optional_native_receipt():
    root = os.environ.get("M6_CUTBACK_RESULTS")
    if not root:
        pytest.skip("Set M6_CUTBACK_RESULTS for the six native histories")
    root = Path(root)
    result = json.loads((root / "Results.json").read_bytes())
    assert result["identical_recorded_histories"] is True
    assert set(result["files"]) == {"Summary.csv", "Accepted.csv", "Attempts.csv"}
    for filename, expected in result["files"].items():
        assert control.digest(root / filename) == expected
    for policy, expected in (("direct", 2657), ("early", 2305)):
        totals = result["totals"][policy]
        assert totals["accepted"] == 983 and totals["rejected"] == 23
        assert totals["iterations"] == expected
    with (root / "Attempts.csv").open(newline="", encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            assert int(r["limit"]) == control.budget(
                r["policy"] == "early", int(r["depth"])
            )


def leaf(start, depth, code=0):
    return {
        "start_s": start,
        "depth": depth,
        "dt_s": 0.01 / 2**depth,
        "algorithm": "NewtonLineSearch" if depth else "Newton",
        "code": code,
    }


def test_grid_skips_only_rejected_trials_and_preserves_nested_halves():
    grid = control.accepted_grid(
        [
            leaf(0, 0, -3),
            leaf(0, 1),
            leaf(0.005, 1, -3),
            leaf(0.005, 2),
            leaf(0.0075, 2),
            leaf(0.01, 0),
        ],
        count=2,
    )
    assert grid == [[1, 2, 2], [0]]


@pytest.mark.parametrize(
    "entries",
    [
        [leaf(0, 1)],
        [leaf(0, 1), leaf(0.0051, 1)],
        [leaf(0, 2), leaf(0.0025, 1), leaf(0.0075, 2)],
        [dict(leaf(0, 1), algorithm="Newton"), leaf(0.005, 1)],
        [leaf(0, 0), leaf(0.01, 0)],
        [leaf(0, 8)],
    ],
)
def test_invalid_replay_grid_fails(entries):
    with pytest.raises(ValueError):
        control.accepted_grid(entries, count=1)


def test_targeted_leaders_are_verified_at_the_observed_attempts(tmp_path):
    path = tmp_path / "Rejected_Iterations.csv"
    nodes = {idx: n for idx, _, _, _, n in control.TARGETS.values()}
    assert set(nodes) == {32, 33, 34, 35, 38, 39, 41, 42}

    def write():
        with path.open("w", newline="") as stream:
            wr = csv.writer(stream)
            wr.writerow(("failure_index", "code", "algorithm", "dt_s", "node_dofs"))
            for i in range(1, 72):
                half = i in (33, 35, 42, 68, 70)
                wr.writerow(
                    (
                        i,
                        -3,
                        "NewtonLineSearch" if half else "Newton",
                        0.005 if half else 0.01,
                        json.dumps([{"dof": 5, "node": nodes.get(i, 0)}]),
                    )
                )

    write()
    assert len(control.validate_leaders(path)) == 11
    nodes.update(
        {65: 24508, 66: 24390, 67: 24409, 68: 24409, 69: 24291, 70: 24291, 71: 24154}
    )
    write()
    assert len(control.validate_leaders(path, guarded=True)) == 40
    nodes[69] += 1
    write()
    with pytest.raises(ValueError, match="rejection 69"):
        control.validate_leaders(path, guarded=True)
    nodes[42] += 1
    write()
    with pytest.raises(ValueError, match="rejection 42"):
        control.validate_leaders(path)


def test_optional_xy_receipt():
    root = os.environ.get("M6_CUTBACK_XY_RESULTS")
    if not root:
        pytest.skip(
            "Set M6_CUTBACK_XY_RESULTS for the eight gravity-preloaded XY headers"
        )
    root = Path(root)
    result = json.loads((root / "Results.json").read_bytes())
    assert result["identical_recorded_histories"] is True
    assert set(result["preloads"]) == set(result["targets"]) == set(control.TARGETS)
    assert all(
        p["gravity_kN"] < 0 and len(p["state"]) == 64
        for p in result["preloads"].values()
    )
    assert set(result["files"]) == {"Accepted.csv", "Attempts.csv", "Summary.csv"}
    for file, sha in result["files"].items():
        assert control.digest(root / file) == sha
    for method, rejected, iterations in (
        ("direct", 63, 7079),
        ("early", 63, 6151),
        ("replay", 0, 5567),
    ):
        t = result["totals"][method]
        assert (t["accepted"], t["rejected"], t["iterations"]) == (
            2623,
            rejected,
            iterations,
        )
    reference = {}
    with (root / "Accepted.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            key = row["object"], row["smooth"], row["time_s"]
            row.pop("run")
            row.pop("policy")
            assert len(row["state"]) == 64 and abs(float(row["balance_kN"])) < 1e-8
            assert reference.setdefault(key, row) == row
    assert len(reference) == 2623


def test_guarded_grid_comparison_leaves_prior_suites_separate():
    assert control.policies_for(False, False, False) == ("direct", "early")
    assert control.policies_for(True, False, False) == ("direct", "early", "replay")
    assert control.policies_for(True, True, False) == ("direct", "guarded")
    assert control.policies_for(True, True, True) == ("guarded", "replay")


def test_optional_guarded_reuse_receipt():
    root = os.environ.get("M6_GUARDED_REUSE_RESULTS")
    if not root:
        pytest.skip(
            "Set M6_GUARDED_REUSE_RESULTS for the guarded 13-opening grid comparison"
        )
    root = Path(root)
    result = json.loads((root / "Results.json").read_bytes())
    assert result["identical_recorded_histories"] and result["identical_accepted_grids"]
    assert (
        result["identical_accepted_norms"] and result["full_step_max_iterations"] == 10
    )
    assert (
        set(result["preloads"])
        == set(result["targets"])
        == set(control.GUARDED_TARGETS)
    )
    assert all(g["gravity_kN"] < 0 for g in result["preloads"].values())
    assert set(result["files"]) == {"Summary.csv", "Accepted.csv", "Attempts.csv"}
    for file, sha in result["files"].items():
        assert control.digest(root / file) == sha
    n = result["repeats"]
    ordinary, replay = result["totals"]["guarded"], result["totals"]["replay"]
    assert ordinary["rejected"] > 0 and not replay["rejected"]
    assert (
        ordinary["iterations"] - ordinary["rejected_iterations"] == replay["iterations"]
    )
    assert ordinary["accepted"] == replay["accepted"]
    with (root / "Summary.csv").open(newline="", encoding="utf-8") as f:
        summary = list(csv.DictReader(f))
    assert len(summary) == len(control.GUARDED_TARGETS) * 2 * n * 2
    for i in range(0, len(summary), 2):
        a, b = summary[i : i + 2]
        assert (a["object"], a["smooth"], a["run"]) == (
            b["object"],
            b["smooth"],
            b["run"],
        )
        assert [a["policy"], b["policy"]] == (
            ["replay", "guarded"] if int(a["run"]) % 2 else ["guarded", "replay"]
        )
    for name in ("Accepted", "Attempts"):
        traces = {}
        with (root / (name + ".csv")).open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                key = row.pop("object"), row.pop("smooth")
                run, policy = int(row.pop("run")), row.pop("policy")
                if name == "Attempts":
                    depth = int(row["depth"])
                    assert int(row["limit"]) == (24 if depth else 10)
                    if int(row["code"]):
                        assert policy == "guarded"
                        continue
                    row.pop("compute_s")
                traces.setdefault((key, run, policy), []).append(row)
        assert len(traces) == 26 * n * 2
        for (key, _, _), trace in traces.items():
            assert trace == traces[key, 0, "guarded"]
