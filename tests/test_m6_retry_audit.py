"""Small native-format retry streams, including a repeated target and torn tails."""

import csv
import gzip
import json
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_retry_audit as retry


def warning(method, norm):
    return (
        "WARNING: CTestNormDispIncr::test() - failed to converge \n"
        f"after: 24 iterations  current Norm: {norm} (max: 1e-07, Norm deltaR: 6.22)\n"
        f"{method}::solveCurrentStep() -the ConvergenceTest object failed in test()\n"
        "DirectIntegrationAnalysis::analyze() - the Algorithm failed at time 0.02\n"
        "OpenSees > analyze failed, returned: -3 error flag\n"
    )


@pytest.fixture
def study(tmp_path):
    folder = tmp_path / "XY"
    folder.mkdir()
    tags = list(range(101, 141))
    progress = {
        "layout": "M6",
        "orientation": "XY",
        "accepted_s": 0.02,
        "accepted_states": 5,
        "failed_attempts": 2,
        "step_trial": {"test": "NormDispIncr", "tolerance": 1e-7, "max_iterations": 24},
        "scope": {
            "model_sha256": "test",
            "orientation": "XY",
            "layout": "M6",
            "active_fvd_tags": tags,
        },
    }
    (folder / "Progress.json").write_text(json.dumps(progress))
    commits = folder / "Committed_Iterations.csv"
    commits.write_text(
        "time_s,dt_s,failed_attempts,tolerance\n0.01,0.01,0,1e-7\n"
        "0.015,0.005,1,1e-7\n0.0175,0.0025,2,1e-7\n0.02,0.0025,2,1e-7\n"
    )
    index = (
        "test",
        {7: [1, 2, 3], 8: [0, 0, 0], 9: [0, 0, 0]},
        {7: {"FLOOR 8", "FLOOR 1"}},
        {},
        18,
        set(tags),
    )
    header = {
        "object": "102",
        "adjacent": {7: [81, 82]},
        "sy_m": 0.00001,
        "i": 8,
        "j": 9,
        "top": 10,
        "bottom": 11,
    }
    entries = []
    journal = folder / "Rejected_Iterations.csv"
    with journal.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "failure_index",
                "attempt",
                "committed_s",
                "dt_s",
                "algorithm",
                "code",
                "iterations",
                "active_links",
                "flagged_links",
                "nonfinite_nodes",
                "nonfinite_elements",
                "leading_equation",
                "correction",
                "node_dofs",
            ]
        )
        for i, (start, method) in enumerate(
            [(0.01, "Newton"), (0.015, "NewtonLineSearch")], 1
        ):
            lead = [{"node": 7, "dof": 5}]
            writer.writerow(
                [
                    i,
                    2 * i,
                    start,
                    0.02 - start,
                    method,
                    -3,
                    25,
                    40,
                    40,
                    0,
                    40,
                    1,
                    -3e-6,
                    json.dumps(lead),
                ]
            )
            trace = {
                "status": "RETAINED_SOLVER_CORRECTION",
                "number_of_equations": 18,
                "test_iterations": 25,
                "nonfinite_equations": 0,
                "largest": [
                    {"equation": 1, "correction": -3e-6, "node_dofs": lead},
                    {
                        "equation": 2,
                        "correction": 2e-6,
                        "node_dofs": [{"node": 8, "dof": 3}],
                    },
                    {
                        "equation": 3,
                        "correction": -1e-6,
                        "node_dofs": [{"node": 9, "dof": 3}],
                    },
                ],
            }
            entries.append(
                {
                    "attempt": 2 * i,
                    "scan": {
                        "algorithm": method,
                        "return_code": -3,
                        "analysis_time_s": start,
                        "attempt_dt_s": 0.02 - start,
                        "scan_scope": "FULL_DOMAIN",
                        "nodes_scanned": 3,
                        "last_iterate_correction": trace,
                        "nonfinite_nodes": [],
                        "query_errors": [],
                        "nonfinite_element_response_count": 40,
                        "nonfinite_elements": [
                            {"tag": t, "response": "globalForce", "values": ["nan"]}
                            for t in tags
                        ],
                    },
                }
            )

    def save():
        (folder / "Rejected_Scans.jsonl.gz").write_bytes(
            b"".join(gzip.compress((json.dumps(e) + "\n").encode()) for e in entries)
        )

    save()
    err = tmp_path / "XY.err"
    err.write_text(
        "ViscousDamper model\n"
        + warning("NewtonRaphson", 5e-5)
        + warning("NewtonLineSearch", 2e-5)
    )
    return SimpleNamespace(
        path=folder,
        index=index,
        entries=entries,
        header=header,
        save=save,
        err=err,
        progress=progress,
        journal=journal,
        commits=commits,
    )


def test_native_counters_owner_and_repeated_target(study, monkeypatch):
    monkeypatch.setattr(
        retry.locations, "source_index", lambda folder, axis: study.index
    )
    report = retry.audit(study.path, "XY", headers={"102": study.header})
    json.dumps(report, allow_nan=False)
    first, second = report["events"]
    assert not report["pending"]
    assert first["failure_index"] == 1 and first["attempt"] == 2
    assert first["iterations"] == 24 and first["scan_iterations"] == 25
    assert first["node"] == 7 and first["dof"] == "RY" and first["unit"] == "rad"
    assert first["xyz"] == [1.0, 2.0, 3.0] and first["members"] == [
        "FLOOR 1",
        "FLOOR 8",
    ]
    assert first["norm"] == 5e-5 and second["norm"] == 2e-5
    assert first["test_norms"] is None and second["test_norms"] is None
    assert first["target_s"] == second["target_s"] == 0.02
    assert first["next_s"] == 0.015 and second["next_s"] == 0.0175
    assert first["header"]["correction_over_sy"] == pytest.approx(-0.3)
    assert all(
        row["exhausted"] and row["recovered"] and row["rollback40"]
        for row in (first, second)
    )


def test_optional_norms_trim_counter_padding_without_filling_missing_values(study):
    raw = [1e-3, 1e-4] + [5e-5] * 22
    study.entries[0]["scan"]["last_iterate_correction"]["test_norms"] = raw + [0.0]
    study.entries[1]["scan"]["last_iterate_correction"]["test_norms"] = [0.01, 0.001]
    study.save()
    first, second = retry.audit(study.path, "XY", study.index)["events"]
    assert first["test_norms"] == raw
    assert first["iterations"] == len(raw) and first["scan_iterations"] == len(raw) + 1
    assert second["test_norms"] == [0.01, 0.001]
    assert second["norm"] == 2e-5 and second["exhausted"] and second["rollback40"]


@pytest.mark.parametrize("raw", [None, []])
def test_unavailable_history_is_null(study, raw):
    study.entries[0]["scan"]["last_iterate_correction"]["test_norms"] = raw
    study.save()
    assert retry.audit(study.path, "XY", study.index)["events"][0]["test_norms"] is None


@pytest.mark.parametrize("raw", [[True], [float("nan")], [-1], "0.01"])
def test_invalid_stored_norms_refused(study, raw):
    study.entries[0]["scan"]["last_iterate_correction"]["test_norms"] = raw
    study.save()
    with pytest.raises(ValueError, match="Invalid retained test norms"):
        retry.audit(study.path, "XY", study.index)


def test_progress_horizon_and_recovery_are_distinct(study):
    study.progress.update(accepted_states=3, accepted_s=0.015, failed_attempts=1)
    (study.path / "Progress.json").write_text(json.dumps(study.progress))
    result = retry.audit(study.path, "XY", study.index)
    first, second = result["events"]
    assert result["pending"] and first["next_s"] == 0.015 and not first["recovered"]
    assert second["next_s"] is None and not second["recovered"]


def test_native_target_rounding_preserves_journal_precision(study):
    dt = 0.00999998
    study.entries[0]["scan"]["attempt_dt_s"] = dt
    study.save()
    text = study.journal.read_text()
    study.journal.write_text(text.replace("0.01,0.01,Newton,", f"0.01,{dt},Newton,"))
    first = retry.audit(study.path, "XY", study.index)["events"][0]
    assert first["target_s"] == 0.01 + dt and first["native_target_s"] == 0.02


def test_receipt_ahead_of_last_complete_commit_is_pending(study):
    study.commits.write_bytes(study.commits.read_bytes()[:-2])
    report = retry.audit(study.path, "XY", study.index)
    assert report["pending"]
    assert not any(item["recovered"] for item in report["events"])


def test_no_retries_needs_no_geometry(tmp_path):
    folder = tmp_path / "YX"
    folder.mkdir()
    scope = {"orientation": "YX", "layout": "M6", "active_fvd_tags": list(range(40))}
    p = {
        "orientation": "YX",
        "layout": "M6",
        "accepted_s": 0.01,
        "accepted_states": 2,
        "failed_attempts": 0,
        "scope": scope,
    }
    (folder / "Progress.json").write_text(json.dumps(p))
    (folder / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,failed_attempts,tolerance\n0.01,0.01,0,1e-8\n"
    )
    assert retry.audit(folder, "YX") == {"events": [], "pending": False}


def test_ambiguous_header_and_nonmatching_rollback_are_not_claimed(study):
    study.entries[1]["scan"]["nonfinite_elements"][2]["values"] = ["0"]
    study.save()
    report = retry.audit(
        study.path, "XY", study.index, headers={"a": study.header, "b": study.header}
    )
    assert "header" not in report["events"][0]
    assert not report["events"][1]["rollback40"]


@pytest.mark.parametrize(
    "name", ["Rejected_Iterations.csv", "Rejected_Scans.jsonl.gz", "../XY.err"]
)
def test_torn_tail_hides_last_event(study, name):
    file = study.path / name
    file.write_bytes(file.read_bytes()[:-3])
    result = retry.audit(study.path, "XY", study.index)
    assert result["pending"] and len(result["events"]) == 1


@pytest.mark.parametrize(
    "old,new",
    [
        ("24 iterations", "25 iterations"),
        ("1e-07", "1e-08"),
        ("time 0.02", "time 0.021"),
        ("NewtonRaphson", "NewtonLineSearch"),
        ("returned: -3", "returned: -2"),
        ("Norm: 5e-05", "Norm: nan"),
        ("CTestNormDispIncr", "CTestEnergyIncr"),
    ],
)
def test_wrong_native_warning_refused(study, old, new):
    text = study.err.read_text()
    assert old in text
    study.err.write_text(text.replace(old, new, 1))
    with pytest.raises(ValueError):
        retry.audit(study.path, "XY", study.index)


@pytest.mark.parametrize(
    "case", ["axis", "model", "owner", "tied", "attempt", "clock", "norm", "commit"]
)
def test_inconsistent_journals_and_owner_refused(study, case):
    e = study.entries[0]
    if case == "model":
        study.index = ("different", *study.index[1:])
    elif case == "owner":
        e["scan"]["last_iterate_correction"]["largest"][0]["node_dofs"] = []
    elif case == "tied":
        study.index[3][7] = {5}
    elif case == "attempt":
        e["attempt"] += 1
    elif case == "clock":
        e["scan"]["analysis_time_s"] += 0.001
    elif case == "norm":
        e["scan"]["last_iterate_correction"]["test_iterations"] = 24
    elif case == "commit":
        study.commits.write_text(
            study.commits.read_text().replace("0.015,0.005,1", "0.015,0.005,0")
        )
    study.save()
    with pytest.raises(ValueError):
        retry.audit(study.path, "YX" if case == "axis" else "XY", study.index)


@pytest.mark.parametrize(
    "length,closed", [(0, False), (1, False), (2, False), (3, False), (4, True)]
)
def test_nested_yx_line_search_reaches_parent_only_on_final_increment(length, closed):
    times = [2.53125, 2.5325, 2.535, 2.54]
    rows = [
        {"time_s": t, "dt_s": t - prior, "iterations": n}
        for prior, t, n in zip([2.53] + times[:-1], times, [3, 4, 3, 24])
    ][:length]
    events = [
        {
            "start_s": 2.53,
            "target_s": t,
            "failure_index": i,
            "recovered": bool(rows) and t <= rows[-1]["time_s"],
        }
        for i, t in enumerate([2.54, 2.535, 2.5325], 23)
    ]
    (group,) = retry.intervals(events, rows)
    assert group["recovered"] is closed
    assert group["failures"] == [23, 24, 25] and group["steps"] == rows
    if length == 2:
        assert events[-1]["recovered"] and not closed


def test_same_target_includes_accepted_half_before_second_attempt(study):
    result = retry.audit(study.path, "XY", study.index)
    (group,) = result["intervals"]
    assert group["failures"] == [1, 2] and group["recovered"]
    assert [s["dt_s"] for s in group["steps"]] == [0.005, 0.0025, 0.0025]


def test_region_needs_all_top_corrections_to_share_wall(study):
    trace = study.entries[0]["scan"]["last_iterate_correction"]
    for n in [7, 8, 9]:
        study.index[2].setdefault(n, set()).add("SHEAR WALL 477")
    r = retry.region(trace, study.index, {"102": study.header})
    assert r["common_walls"] == ["SHEAR WALL 477"]
    assert r["wall_ranks"] == {"SHEAR WALL 477": [1, 2, 3]}
    assert r["paired_headers"] == ["102"]
    study.index[2][9].clear()
    assert not retry.region(trace, study.index, {"102": study.header})["common_walls"]
    trace["largest"].pop()
    r = retry.region(trace, study.index, {"102": study.header})
    assert r["partial_lead_headers"] == ["102"] and not r["paired_headers"]


def test_cost_uses_attempt_start_and_printed_test_limit():
    settings = {"max_iterations": 24, "full_step_max_iterations": 8}
    rows = [
        {"time_s": 2.45, "dt_s": 0.01, "iterations": 4},
        {"time_s": 2.455, "dt_s": 0.005, "iterations": 24},
        {"time_s": 3.45, "dt_s": 0.01, "iterations": 8},
    ]
    events = [
        {"start_s": 2.45, "dt_s": 0.01, "iterations": 8, "scan_iterations": 9},
        {"start_s": 3.45, "dt_s": 0.005, "iterations": 24, "scan_iterations": 25},
    ]
    cost = retry.iteration_cost(rows, events, settings)
    assert cost["window"] == {
        "accepted_steps": 2,
        "accepted_full_steps": 1,
        "max_full_iterations": 8,
        "max_substep_iterations": 24,
        "rejected_full_steps": 1,
        "rejected_iterations": 8,
        "total_iterations": 40,
        "rejected_pct": 20,
    }
    assert cost["all"]["total_iterations"] == 68
    rows[-1]["iterations"] = 9
    with pytest.raises(ValueError, match="committed iterations"):
        retry.iteration_cost(rows, events, settings)


def test_shorter_limit_requires_matching_native_warning(study):
    study.progress["step_trial"].update(full_step_max_iterations=8, dt_s=0.01)
    (study.path / "Progress.json").write_text(json.dumps(study.progress))
    with pytest.raises(ValueError, match="mismatch"):
        retry.audit(study.path, "XY", study.index)


@pytest.mark.parametrize(
    "line",
    [
        "WARNING: numeric analysis returns 1 -- Umfpackgenlinsolver::solve",
        "WARNING NewtonLineSearch::solveCurrentStep() -the LinearSysOfEqn failed in solve()",
    ],
)
def test_linear_solve_failure_is_not_charged_as_exhaustion(tmp_path, line):
    log = tmp_path / "XY.err"
    log.write_text(line + "\n")
    with pytest.raises(retry.LinearSolveError):
        list(retry.warnings(log, {}))


@pytest.mark.parametrize(
    "policy",
    ["SevenCutback", "EarlyCutback", "GuardedCutback", "CarryHalves", "GuardedPlan"],
)
def test_cutback_folder_refuses_unmarked_direct_receipt(tmp_path, policy):
    folder = tmp_path / policy / "XY"
    folder.mkdir(parents=True)
    settings = {
        "test": "NormDispIncr",
        "tolerance": 1e-7,
        "max_iterations": 24,
        "dt_s": 0.01,
    }
    receipt = {
        "orientation": "XY",
        "layout": "M6",
        "step_trial": settings,
        "scope": {
            "orientation": "XY",
            "layout": "M6",
            "active_fvd_tags": list(range(40)),
        },
    }
    (folder / "Progress.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="Missing cutback policy"):
        retry.audit(folder, "XY")
    settings.update(full_step_max_iterations=10, carry_halves=(policy != "CarryHalves"))
    (folder / "Progress.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="Unexpected early cutback settings"):
        retry.audit(folder, "XY")


def test_guarded_plan_audit_is_separate_from_unplanned_guard(tmp_path):
    from pathlib import Path

    from tools.kobe_recovery import m6_substep_plan as plan
    from tools.kobe_recovery.m6_direct_trial import digest

    axis = "XY"
    folder = tmp_path / "GuardedPlan" / axis
    folder.mkdir(parents=True)
    settings = {
        "test": "NormDispIncr",
        "tolerance": 1e-7,
        "dt_s": 0.01,
        "max_iterations": 24,
        "full_step_max_iterations": 10,
        "plan_policy": plan.PLAN_POLICY,
        "planned_grid": {
            "axis": axis,
            "through_s": 0.01,
            "intervals": 1,
            "substeps": 2,
            "adapter_sha256": digest(Path(plan.__file__)),
            "journal_sha256": "a" * 64,
            "reference_sha256": "a" * 64,
            "grid_sha256": plan.grid_digest({1: (1, 1)}),
        },
    }
    state = {
        "layout": "M6",
        "orientation": axis,
        "scope": {
            "layout": "M6",
            "orientation": axis,
            "active_fvd_tags": list(range(40)),
        },
        "step_trial": settings,
        "accepted_s": 0.01,
        "accepted_states": 3,
        "failed_attempts": 0,
    }
    (folder / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,failed_attempts,tolerance\n0.005,0.005,0,1e-7\n0.01,0.005,0,1e-7\n"
    )
    progress = folder / "Progress.json"
    progress.write_text(json.dumps(state))
    assert retry.audit(folder, axis) == {"events": [], "pending": False}
    settings["planned_grid"]["axis"] = "YX"
    progress.write_text(json.dumps(state))
    with pytest.raises(ValueError, match="GuardedPlan"):
        retry.audit(folder, axis)


def test_seven_accounting_reconciles_full_and_reduced_warnings(study, tmp_path):
    import shutil

    from tools.kobe_recovery import m6_direct_trial as direct

    folder = tmp_path / "SevenCutback" / "XY"
    study.progress["step_trial"].update(direct.PROFILE, full_step_max_iterations=7)
    study.entries[0]["scan"]["last_iterate_correction"]["test_iterations"] = 8
    study.save()
    study.journal.write_text(study.journal.read_text().replace(",-3,25,", ",-3,8,", 1))
    study.commits.write_text(
        "time_s,dt_s,failed_attempts,tolerance,iterations\n0.01,0.01,0,1e-7,7\n"
        "0.015,0.005,1,1e-7,24\n0.0175,0.0025,2,1e-7,3\n0.02,0.0025,2,1e-7,2\n"
    )
    (study.path / "Progress.json").write_text(json.dumps(study.progress))
    with pytest.raises(ValueError, match="cutback"):
        retry.audit(study.path, "XY", study.index)
    shutil.copytree(study.path, folder)
    err = folder.parent / "XY.err"
    err.write_text(study.err.read_text().replace("after: 24", "after: 7", 1))
    report = retry.audit(folder, "XY", study.index)
    assert [e["iterations"] for e in report["events"]] == [7, 24]
    assert report["cost"]["all"]["rejected_iterations"] == 31
    assert report["cost"]["all"]["total_iterations"] == 67
    err.write_text(study.err.read_text())
    with pytest.raises(ValueError, match="mismatch"):
        retry.audit(folder, "XY", study.index)
    study.progress["step_trial"]["planned_grid"] = {}
    (folder / "Progress.json").write_text(json.dumps(study.progress))
    with pytest.raises(ValueError, match="cutback"):
        retry.audit(folder, "XY", study.index)
