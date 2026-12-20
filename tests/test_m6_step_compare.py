"""Small direct-history fixtures exercise cutbacks and matched response comparisons."""

import csv
import json
import sys

import pytest

from tools.kobe_recovery import m6_step_compare as m


def build(path, trial):
    path.mkdir()
    times = [0, 0.005, 0.01, 0.02] if trial else [0, 0.01, 0.02]
    settings = {"dt_s": 0.01, "max_iterations": 24, "tolerance": 1e-7}
    progress = {
        "orientation": "XY",
        "layout": "M6",
        "target_s": 40.94,
        "accepted_s": 0.02,
    }
    if trial:
        progress["step_trial"] = settings

    def save(name, item):
        (path / (name + ".json")).write_text(json.dumps(item))

    save("Progress", progress)
    for name in (
        "M6_Coupling_Research_Demand",
        "Confined_Wall_Panels",
        "Layered_Core_Transfer",
    ):
        save(name, {"data": name})
    scope = {
        "model_sha256": "same",
        "input_sha256": m.digest(path / "M6_Coupling_Research_Demand.json"),
        "motion": {
            "event": "Kobe",
            "runtime_dt_s": 0.01,
            "additional_spectral_scale": 1,
            "opensees_path_unit_factor": 9.81,
        },
        "physical_supports": list(range(32)),
        "header_attachment": "SHARED_NODES",
        "layout": "M6",
        "orientation": "XY",
        "active_fvd_tags": list(range(40)),
        "boundary_panels": 3000,
        "grid_m": [1, 1, 0.8],
        "slab_audit": {},
        "formulation": "shared",
        "wall_405_panel_tags": [405],
    }
    save(
        "Native_Assembly_And_Gravity",
        {"scope": scope, "gravity": {"gravity_frozen": True}},
    )
    save(
        "Native_Device_Assignment",
        {
            "model_sha256": "same",
            "layout": "M6",
            "links": [{"tag": i, "group": "C"} for i in range(40)],
            "selected": {"C": {"K": 1000}},
        },
    )

    def table(name, columns, rows):
        with (path / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["time_s", *columns.split()])
            writer.writerows(rows)

    table(
        "Committed_Iterations",
        "dt_s iterations failed_attempts tolerance",
        [
            (t, t - old, 4, 0, 1e-7 if trial else 1e-8)
            for t, old in zip(times[1:], times[:-1], strict=True)
        ],
    )
    table("Ground_Acceleration", "ag_X_m_s2 ag_Y_m_s2", [(t, t, -t) for t in times])
    table("Building_History", "roof_X_m roof_Y_m", [(t, t, 0) for t in times])
    table(
        "Accepted_Energy",
        "input_kJ device_kJ error_kJ gravity_work_kJ sum_kJ",
        [(t, 10 * t, 2 * t, t, 0, 9 * t) for t in times],
    )
    table(
        "Native_Device_History",
        "device_kind element_tag signed_force_kN relative_displacement_m",
        [
            (t, "FVD", i, 100 * t if i == 2 else 0, t if i == 2 else 0)
            for t in times
            for i in range(40)
        ],
    )
    rows = []
    for t in times[1:]:
        rows.extend(
            (t, "STORY_CENTRE", i, f"drift_{axis}", t * 0.01)
            for i in range(1, 26)
            for axis in "XY"
        )
        rows.extend(
            (t, "WALL_405_BOTTOM_CUT", 405, key, 42)
            for key in ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
        )
        rows.extend(
            (t, "WALL_405_STRAIN_GAUGE", tag, "vertical_strain", 0.001)
            for tag in (
                "upper_jamb",
                "lower_jamb",
                "row_1",
                "row_2",
                "row_3",
                "row_4",
                "row_5",
            )
        )
        rows.extend(
            (t, "ASSEMBLED_EQUILIBRIUM", 0, key, 99 if t == 0.005 else 2)
            for key in ("max_force_kN", "max_moment_kNm")
        )
        rows.append((t, "SOLVER_TEST", 0, "displacement_increment_norm", 1e-9))
    table("Failure_Window_405_474", "group tag response value", rows)
    return path


def test_substeps_excluded_from_matching_retained_in_residual(tmp_path):
    ref, trial = build(tmp_path / "ref", False), build(tmp_path / "trial", True)
    report = m.compare(ref, trial, 0.02)
    assert report["samples"] == 3 and not report["engineering_acceptance"]
    assert report["trial"]["accepted_increments"] == 3
    assert report["trial"]["residual_max_force_kN"] == 99
    assert report["aligned"]["residual_max_force_kN"]["trial"]["peak_abs"] == 2
    assert report["aligned"]["piston_mm"]["reference"]["peak_abs"] == pytest.approx(18)
    assert report["trial"]["end_energy"]["device_kJ"] == 0.04
    assert all(r["difference"]["peak_abs"] == 0 for r in report["aligned"].values())
    assert m.compare(ref, None, 0.01)["self_check"]


def test_time_shift_distinct_from_peak_difference():
    def seq(x, y):
        return [(t, (1.0, 2.0), {("drift_X", 4): v}) for t, v in ((0.01, x), (0.02, y))]

    r = m.summarize(seq(-4, 1), seq(1, -5))["drift_X"]
    assert r["peak_change_pct"] == 25
    assert r["peak_time_shift_s"] == 0.01
    assert r["difference"] == {
        "peak_abs": 6,
        "signed": -6,
        "time_s": 0.02,
        "location": 4,
    }
    assert r["max_difference_pct_of_reference_peak"] == 150


@pytest.mark.parametrize(
    "filename,old,new",
    [
        ("Progress.json", '"XY"', '"YX"'),
        ("Progress.json", '"accepted_s": 0.02', '"accepted_s": 0.01'),
        ("Native_Assembly_And_Gravity.json", '"SHARED_NODES"', '"ORIGINAL"'),
        ("Confined_Wall_Panels.json", "data", "different"),
        ("Ground_Acceleration.csv", "0.02,0.02", "0.02,0.03"),
        ("Native_Device_History.csv", "FVD,12,", "FVD,11,"),
        ("Failure_Window_405_474.csv", "upper_jamb", "lower_jamb"),
        ("Accepted_Energy.csv", "0.02,0.2", "0.02,nan"),
        ("Committed_Iterations.csv", "0.01,0.005", "0.011,0.005"),
    ],
)
def test_mismatched_or_incomplete_prefix_refused(tmp_path, filename, old, new):
    ref, trial = build(tmp_path / "ref", False), build(tmp_path / "trial", True)
    file = trial / filename
    assert old in file.read_text()
    file.write_text(file.read_text().replace(old, new))
    with pytest.raises(ValueError):
        m.compare(ref, trial, 0.02)


def direct(path, axis, *, early=False):
    # The original Direct run has no Opening_Shears.csv or recorder metadata.
    build(path, early)
    progress = json.loads((path / "Progress.json").read_bytes())
    assembly = json.loads((path / "Native_Assembly_And_Gravity.json").read_bytes())
    profile = {
        "dt_s": 0.01,
        "tolerance": 1e-7,
        "max_iterations": 24,
        "algorithm": "Newton",
        "test": "NormDispIncr",
        "max_depth": 7,
        "adaptive_halving": True,
        "forced_microsteps": False,
    }
    if early:
        profile.update(
            full_step_max_iterations=8,
            opening_history_file="Opening_Shears.csv",
            opening_recorder_sha256="b" * 64,
        )
    progress.update(orientation=axis, step_trial=profile)
    assembly["scope"].update(orientation=axis, shear_hinges=100)
    assembly.update(
        step_trial=profile, damping={"method": "INITIAL_STIFFNESS_STRUCTURAL_REGIONS"}
    )
    (path / "Progress.json").write_text(json.dumps(progress))
    (path / "Native_Assembly_And_Gravity.json").write_text(json.dumps(assembly))
    clocks = path / "Committed_Iterations.csv"
    with clocks.open() as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    with clocks.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in rows:
            row["tolerance"] = 1e-7
            row["iterations"] = 8 if early and float(row["dt_s"]) == 0.01 else 24
            writer.writerow(row)
    return path


@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_early_cutback_both_orientations_common_clock_and_actual_caps(tmp_path, axis):
    ref = direct(tmp_path / "Direct", axis)
    trial = direct(tmp_path / "EarlyCutback", axis, early=True)
    result = m.compare(ref, trial, 0.02, early_cutback=True)
    assert result["orientation"] == axis and result["early_cutback"]
    assert result["samples"] == 3 and not result["engineering_acceptance"]
    assert result["reference"]["total_iterations"] == 48
    assert result["trial"]["total_iterations"] == 56
    assert result["trial"]["residual_max_force_kN"] == 99
    assert all(ch["difference"]["peak_abs"] == 0 for ch in result["aligned"].values())
    with pytest.raises(ValueError):
        m.compare(ref, trial, 0.02)
    with pytest.raises(ValueError):
        m.compare(ref, None, 0.02, early_cutback=True)
    with pytest.raises(ValueError):
        m.compare(trial, ref, 0.02, early_cutback=True)


@pytest.mark.parametrize(
    "key,bad",
    [
        ("full_step_max_iterations", None),
        ("full_step_max_iterations", 9),
        ("opening_history_file", "wrong.csv"),
        ("opening_recorder_sha256", None),
        ("opening_recorder_sha256", "x" * 64),
        ("max_iterations", 48),
        ("dt_s", 0.005),
        ("tolerance", 1e-6),
        ("algorithm", "ModifiedNewton"),
        ("test", "EnergyIncr"),
        ("adaptive_halving", False),
        ("forced_microsteps", True),
        ("max_depth", 6),
    ],
)
def test_candidate_metadata_is_narrowly_bound(tmp_path, key, bad):
    ref = direct(tmp_path / "direct", "XY")
    trial = direct(tmp_path / "early", "XY", early=True)
    for name in ("Progress.json", "Native_Assembly_And_Gravity.json"):
        file = trial / name
        receipt = json.loads(file.read_bytes())
        if bad is None:
            del receipt["step_trial"][key]
        else:
            receipt["step_trial"][key] = bad
        file.write_text(json.dumps(receipt))
    with pytest.raises(ValueError):
        m.compare(ref, trial, 0.02, early_cutback=True)


@pytest.mark.parametrize(
    "file,old,new",
    [
        (
            "Progress.json",
            '"full_step_max_iterations": 8',
            '"full_step_max_iterations": 9',
        ),
        (
            "Native_Assembly_And_Gravity.json",
            '"shear_hinges": 100',
            '"shear_hinges": 99',
        ),
        (
            "Native_Assembly_And_Gravity.json",
            "INITIAL_STIFFNESS_STRUCTURAL_REGIONS",
            "CHANGED",
        ),
        ("Committed_Iterations.csv", "0.01,8,0", "0.01,9,0"),
        ("Committed_Iterations.csv", "0.005,24,0", "0.005,25,0"),
        ("Ground_Acceleration.csv", "0.02,0.02", "0.02,0.03"),
    ],
)
def test_early_cutback_rejects_changed_receipts_or_steps(tmp_path, file, old, new):
    ref = direct(tmp_path / "direct", "YX")
    trial = direct(tmp_path / "early", "YX", early=True)
    trace = trial / file
    text = trace.read_text()
    assert old in text
    trace.write_text(text.replace(old, new))
    with pytest.raises(ValueError):
        m.compare(ref, trial, 0.02, early_cutback=True)


def test_mixed_axes_are_refused_even_with_identical_motion_columns(tmp_path):
    ref = direct(tmp_path / "direct", "XY")
    trial = direct(tmp_path / "early", "YX", early=True)
    with pytest.raises(ValueError, match="orientation"):
        m.compare(ref, trial, 0.02, early_cutback=True)


def test_strict_reference_cannot_enter_early_mode_and_default_excludes_yx(tmp_path):
    strict = build(tmp_path / "strict", False)
    candidate = direct(tmp_path / "early", "XY", early=True)
    with pytest.raises(ValueError):
        m.compare(strict, candidate, 0.02, early_cutback=True)
    for name in ("Progress.json", "Native_Assembly_And_Gravity.json"):
        file = strict / name
        file.write_text(file.read_text().replace('"XY"', '"YX"'))
    with pytest.raises(ValueError):
        m.compare(strict, None, 0.02)


def test_early_cutback_cli_and_self_check_conflict(tmp_path, monkeypatch, capsys):
    ref = direct(tmp_path / "direct", "YX")
    trial = direct(tmp_path / "early", "YX", early=True)
    args = ["compare", "--reference", str(ref), "--early-cutback", "--end", "0.02"]
    monkeypatch.setattr(sys, "argv", args + ["--trial", str(trial)])
    m.main()
    assert json.loads(capsys.readouterr().out)["orientation"] == "YX"
    monkeypatch.setattr(sys, "argv", args + ["--self-check"])
    with pytest.raises(SystemExit):
        m.main()


def test_planned_grid_must_be_bound_and_reached(tmp_path, monkeypatch):
    from tools.kobe_recovery import m6_substep_plan

    ref = direct(tmp_path / "Direct", "XY")
    trial = direct(tmp_path / "EarlyCutback", "XY", early=True)
    saved = {"through_s": 0.02, "reference_sha256": "b" * 64}
    for name in ("Progress.json", "Native_Assembly_And_Gravity.json"):
        path = trial / name
        data = json.loads(path.read_bytes())
        data["step_trial"]["planned_grid"] = saved.copy()
        path.write_text(json.dumps(data))
    grid = {1: (1, 1), 2: (1, 1)}
    monkeypatch.setattr(m6_substep_plan, "schedule", lambda *args: (grid, saved))
    with pytest.raises(ValueError, match="Skipped"):
        m.compare(ref, trial, 0.02, early_cutback=True)
    saved["through_s"] = 0.03
    with pytest.raises(ValueError, match="Changed M6"):
        m.compare(ref, trial, 0.02, early_cutback=True)


def guarded_pair(tmp_path, axis):
    from tools.kobe_recovery import m6_substep_plan as plan

    ref_parent, trial_parent = tmp_path / "Direct", tmp_path / "GuardedPlan"
    ref_parent.mkdir()
    trial_parent.mkdir()
    ref = direct(ref_parent / axis, axis, early=True)
    trial = direct(trial_parent / axis, axis, early=True)
    receipts = ["Progress.json", "Native_Assembly_And_Gravity.json"]
    for file in receipts:
        obj = json.loads((ref / file).read_bytes())
        for key in (
            "full_step_max_iterations",
            "opening_history_file",
            "opening_recorder_sha256",
        ):
            del obj["step_trial"][key]
        (ref / file).write_text(json.dumps(obj))
    (ref / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,iterations,failed_attempts,bisections,rollback_recoveries,tolerance\n"
        "0.005,0.005,5,1,1,1,1e-7\n0.01,0.005,6,1,1,1,1e-7\n0.02,0.01,5,1,1,1,1e-7\n"
    )
    rejected = ref / "Rejected_Iterations.csv"
    rejected.write_text(
        "failure_index,attempt,committed_s,dt_s,algorithm,code,iterations,active_links,flagged_links,nonfinite_elements,nonfinite_nodes,correction\n"
        "1,1,0,0.01,Newton,-3,25,40,40,40,0,0.0002\n"
    )
    grid, proof = plan.guarded_schedule(ref, axis, 0.02)
    assert grid == {1: (1, 1)}
    for file in receipts:
        obj = json.loads((trial / file).read_bytes())
        obj["step_trial"].update(
            full_step_max_iterations=10,
            plan_policy=plan.PLAN_POLICY,
            planned_grid=proof,
        )
        (trial / file).write_text(json.dumps(obj))
    (trial / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,iterations,failed_attempts,bisections,rollback_recoveries,tolerance\n"
        "0.005,0.005,24,0,0,0,1e-7\n0.01,0.005,13,0,0,0,1e-7\n0.02,0.01,10,0,0,0,1e-7\n"
    )
    return ref, trial, proof


@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_guarded_plan_checks_actual_reference_and_rejects_edited_journal(
    tmp_path, axis
):
    from tools.kobe_recovery import m6_substep_plan as plan

    ref, trial, proof = guarded_pair(tmp_path, axis)
    rejected = ref / "Rejected_Iterations.csv"
    roof = trial / "Building_History.csv"
    roof.write_text(roof.read_text().replace("0.005,0.005,0", "0.005,-1,0"))
    result = m.compare(ref, trial, 0.02, early_cutback=True)
    assert result["independent_timing"] is False
    assert "NewtonLineSearch" in result["effective_policy"]["substeps"]
    assert "10 ms" in result["aligned_clock"]
    assert "All accepted" in result["accepted_peaks_clock"]
    assert result["trial"]["planned_splits"] == result["reference"]["bisections"] == 1
    assert result["trial"]["bisections"] == result["reference"]["planned_splits"] == 0
    assert (
        result["trial"]["failed_attempts"]
        == result["trial"]["rollback_recoveries"]
        == 0
    )
    peaks = result["trial"]["accepted_peaks"]
    assert peaks["roof_X_m"] == {
        "peak_abs": 1,
        "signed": -1,
        "time_s": 0.005,
        "location": 25,
    }
    assert peaks["displacement_increment_norm"]["peak_abs"] == 1e-9
    assert result["aligned"]["roof_X_m"]["difference"]["peak_abs"] == 0
    assert result["plan_policy"] == plan.PLAN_POLICY and result["planned_grid"] == proof
    assert result["trial"]["accepted_increments"] == 3
    # A whole uncut first interval would reach the same source clock but skip the planned half step.
    commits = trial / "Committed_Iterations.csv"
    old = commits.read_bytes()
    commits.write_text(
        "time_s,dt_s,iterations,failed_attempts,tolerance\n0.01,0.01,8,0,1e-7\n"
    )
    with pytest.raises(ValueError, match="Skipped"):
        m.compare(ref, trial, 0.02, early_cutback=True)
    commits.write_bytes(old)
    rejected.write_text(rejected.read_text().replace("0.0002", "0.0003"))
    with pytest.raises(ValueError, match="Changed M6 subdivision reference"):
        m.compare(ref, trial, 0.02, early_cutback=True)
    with pytest.raises(ValueError, match="same-axis Direct"):
        plan.guarded_schedule(trial, axis, 0.02)


@pytest.mark.parametrize("run", ["reference", "trial"])
@pytest.mark.parametrize(
    "replacement",
    [
        "0,displacement_increment_norm_unavailable,1",
        "1,displacement_increment_norm,1e-9",
        "0,displacement_increment_norm,nan",
        "0,displacement_increment_norm,-1e-8",
        "0,displacement_increment_norm,1.01e-7",
    ],
)
def test_guarded_plan_rejects_bad_accepted_norm_even_between_source_clocks(
    tmp_path, run, replacement
):
    ref, trial, _ = guarded_pair(tmp_path, "YX")
    trace = (ref if run == "reference" else trial) / "Failure_Window_405_474.csv"
    old = "0.005,SOLVER_TEST,0,displacement_increment_norm,1e-09"
    assert old in trace.read_text()
    trace.write_text(trace.read_text().replace(old, "0.005,SOLVER_TEST," + replacement))
    with pytest.raises(ValueError, match="solver norm|Nonfinite"):
        m.compare(ref, trial, 0.02, early_cutback=True)


@pytest.mark.parametrize(
    "first,error",
    [
        ("0.003,0.003,24,1,1,1", "binary subdivision"),
        ("0.005,0.005,25,0,0,0", "test mismatch"),
        ("0.005,0.005,24,1,1,1", "counters"),
        ("0.005,0.005,24,1,0,0", "counters"),
        ("0.005,0.005,24,0,0,1", "counters"),
        ("0.0025,0.0025,24,0,1,0", "counters"),
    ],
)
def test_guarded_plan_rejects_impossible_extra_splits(tmp_path, first, error):
    ref, trial, _ = guarded_pair(tmp_path, "XY")
    trace = trial / "Committed_Iterations.csv"
    trace.write_text(trace.read_text().replace("0.005,0.005,24,0,0,0", first))
    with pytest.raises(ValueError, match=error):
        m.compare(ref, trial, 0.02, early_cutback=True)


def test_guarded_native_cut_inside_planned_half_and_remaining_branches():
    stats = {}
    step = {"bisections": 1, "failed_attempts": 1, "rollback_recoveries": 1}
    for prior, t, target in [
        (0, 0.0025, 0.005),
        (0.0025, 0.005, 0.005),
        (0.005, 0.01, 0.01),
        (0.01, 0.02, None),
    ]:
        m.guarded_leaf(step, prior, t, t - prior, target, stats)
    assert stats["failed_attempts"] == 1
    assert stats["planned_splits"] == stats["bisections"] == 1
    assert stats["rollback_recoveries"] == 1
    for prior, dt in [(0, 0.01 / 256), (0.0025, 0.005)]:
        with pytest.raises(ValueError, match="binary subdivision"):
            m.guarded_leaf(step, prior, prior + dt, dt, None, {})


def test_guarded_depth_seven_allows_same_dt_retries():
    step = {"bisections": 6, "failed_attempts": 9, "rollback_recoveries": 1}
    stats = {}
    m.guarded_leaf(step, 0, 0.01 / 128, 0.01 / 128, 0.005, stats)
    assert stats["planned_splits"] == 1 and stats["bisections"] == 6
    with pytest.raises(ValueError, match="counters"):
        m.guarded_leaf(
            dict(step, failed_attempts=10), 0, 0.01 / 128, 0.01 / 128, 0.005, {}
        )


@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_seven_compares_fresh_cuts_with_both_clocks(tmp_path, axis):
    import shutil

    ref, planned, _ = guarded_pair(tmp_path, axis)
    trial = tmp_path / "SevenCutback" / axis
    shutil.copytree(planned, trial)

    def receipts(**updates):
        for name in ("Progress.json", "Native_Assembly_And_Gravity.json"):
            obj = json.loads((planned / name).read_bytes())
            params = obj["step_trial"]
            del params["plan_policy"], params["planned_grid"]
            params.update(full_step_max_iterations=7)
            params.update(updates)
            (trial / name).write_text(json.dumps(obj))

    receipts()
    steps = trial / "Committed_Iterations.csv"
    body = (
        steps.read_text()
        .replace(",0,0,0,1e-7", ",1,1,1,1e-7")
        .replace(",10,1,1,1", ",7,1,1,1")
    )
    steps.write_text(body)
    report = m.compare(ref, trial, 0.02, early_cutback=True)
    assert report["trial"]["total_iterations"] == 44
    assert report["trial"]["planned_splits"] == 0
    assert report["trial"]["bisections"] == 1
    assert "SevenCutback" in report["effective_policy"]["trial"]
    assert "24" in report["effective_policy"]["substeps"]
    assert (
        report["trial"]["accepted_peaks"]["displacement_increment_norm"]["peak_abs"]
        == 1e-9
    )
    assert report["engineering_acceptance"] is False
    steps.write_text(body.replace(",7,1,1,1", ",8,1,1,1"))
    with pytest.raises(ValueError, match="Clock or test"):
        m.compare(ref, trial, 0.02, early_cutback=True)
    steps.write_text(body)
    for changed in (
        {"planned_grid": {}},
        {"full_step_max_iterations": 8},
        {"carry_halves": True},
    ):
        receipts(**changed)
        with pytest.raises(ValueError, match="cutback"):
            m.compare(ref, trial, 0.02, early_cutback=True)
