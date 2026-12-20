"""Exercise isolated direct-integration controls with a fake native driver."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.kobe_recovery import m6_direct_trial as direct
from tools.kobe_recovery.m6_pier_dynamic import trial_targets

BASE = {"tolerance": 1e-8, "max_iterations": 48, "linear_solver": "UmfPack"}
EXPECTED = {"tolerance": 1e-7, "max_iterations": 24, "linear_solver": "UmfPack"}


@pytest.fixture
def runtime():
    return SimpleNamespace(
        driver=SimpleNamespace(
            _configure_nonlinear_transient=Mock(),
            _rebuild_transient_after_rejection=Mock(),
            _advance_nonlinear_interval=Mock(),
            rec=SimpleNamespace(kobe_step_targets=Mock()),
            atomic_json=Mock(),
        ),
        shared_advance=Mock(return_value=2),
    )


def test_all_source_times_including_previous_refinement_windows(runtime):
    with direct.controls(runtime, direct.PROFILE):
        targets = runtime.driver.rec.kobe_step_targets
        times = [t for i in range(1, 4095) for t in targets(i, refine_at_s=None)]
        assert times == [i / 100 for i in range(1, 4095)]
        assert times[-1] == direct.TARGET == 40.94
        assert [times[i - 1] for i in (246, 330, 331, 500)] == [2.46, 3.3, 3.31, 5.0]
    assert direct.PROFILE["adaptive_halving"] is True
    assert direct.PROFILE["forced_microsteps"] is False


@pytest.mark.parametrize("step", [0, 4095, True, 1.0, "1"])
def test_invalid_source_target(step):
    with pytest.raises(ValueError):
        direct.targets(step)
    with pytest.raises(ValueError):
        direct.targets(331, refine_at_s=3.31)


def test_settings_initial_retry_advances_and_receipts_restored_after_failure(runtime):
    d = runtime.driver
    saved = vars(d).copy()
    old_targets = d.rec.kobe_step_targets
    ops, accept, reject = object(), Mock(), Mock()
    trial = {**direct.PROFILE, "trial_sha256": "trial", "baseline": "SharedPair"}
    tags = frozenset(range(40))
    state = {
        "maxwell_rollback_tags": tags,
        "convergence_tolerance": 1e-8,
        "convergence_max_iterations": 48,
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
    }
    with pytest.raises(RuntimeError, match="stop"), direct.controls(runtime, trial):
        d._configure_nonlinear_transient(ops, **BASE)
        d._rebuild_transient_after_rejection(ops, state, **BASE)
        saved["_configure_nonlinear_transient"].assert_called_once_with(ops, **EXPECTED)
        saved["_rebuild_transient_after_rejection"].assert_called_once_with(
            ops, state, **EXPECTED
        )
        for dt in (0.01, 40.94 - 40.93):
            assert (
                d._advance_nonlinear_interval(
                    ops,
                    dt,
                    diagnostics=state,
                    on_accept=accept,
                    on_reject=reject,
                    max_depth=5,
                )
                == 2
            )
            runtime.shared_advance.assert_called_with(
                ops,
                dt,
                diagnostics=state,
                on_accept=accept,
                on_reject=reject,
                max_depth=7,
            )
        assert runtime.shared_advance.call_args.kwargs["diagnostics"] is state
        assert state["convergence_tolerance"] == 1e-7
        assert state["convergence_max_iterations"] == 24
        assert state["maxwell_rollback_tags"] is tags
        assert state["recovery_strategy"] == "LINE_SEARCH_ON_SUBDIVISION"
        saved["_advance_nonlinear_interval"].assert_not_called()
        original = {"scope": {"header_attachment": "SHARED_NODES"}}
        for name in (
            "Progress.json",
            "Native_Assembly_And_Gravity.json",
            "Other.json",
        ):
            path = Path(name)
            d.atomic_json(path, original, durable=False)
            expected = (
                original
                if name == "Other.json"
                else {
                    **original,
                    "step_trial": trial,
                    "engineering_acceptance": "RESEARCH_ONLY",
                }
            )
            saved["atomic_json"].assert_called_with(path, expected, durable=False)
        assert "step_trial" not in original
        raise RuntimeError("stop")
    assert vars(d) == saved
    assert d.rec.kobe_step_targets is old_targets


@pytest.mark.parametrize(
    "change",
    [
        {"tolerance": 1e-7},
        {"max_iterations": 24},
        {"linear_solver": "SparseGeneral"},
        {"convergence_test": "EnergyIncr"},
    ],
)
def test_refuses_changed_caller_settings_before_configuration_and_retry(
    runtime, change
):
    d = runtime.driver
    configure, retry = (
        d._configure_nonlinear_transient,
        d._rebuild_transient_after_rejection,
    )
    with direct.controls(runtime, direct.PROFILE):
        with pytest.raises(ValueError):
            d._configure_nonlinear_transient(None, **(BASE | change))
        with pytest.raises(ValueError):
            d._rebuild_transient_after_rejection(None, {}, **(BASE | change))
    configure.assert_not_called()
    retry.assert_not_called()


@pytest.mark.parametrize(
    ("dt", "overrides"),
    [
        (0.02, {}),
        (0.005, {}),
        (float("nan"), {}),
        (0.01, {"final_relaxed_tolerance": 1e-5}),
        (0.01, {"convergence_test": "EnergyIncr"}),
        (0.01, {"newmark_reference_dt_s": 0.01}),
        (0.01, {"maxwell_rollback_tags": frozenset(range(39))}),
    ],
)
def test_advance_refuses_incompatible_controls(runtime, dt, overrides):
    state = {"maxwell_rollback_tags": frozenset(range(40))} | overrides
    with direct.controls(runtime, direct.PROFILE), pytest.raises(ValueError):
        runtime.driver._advance_nonlinear_interval(None, dt, diagnostics=state)
    runtime.shared_advance.assert_not_called()


@pytest.fixture
def scope():
    return {
        "layout": "M6",
        "orientation": "XY",
        "header_attachment": "SHARED_NODES",
        "slab_panels": 14800,
        "edge_members": 50,
        "shear_hinges": 100,
        "model_sha256": "model",
        "source_edb_sha256": None,
        "builder_sha256": "builder",
        "driver_sha256": "driver",
        "recovery_sha256": "recovery",
        "energy_sha256": "energy",
        "input_sha256": "input",
        "physical_supports": list(range(32)),
        "active_fvd_tags": list(range(40)),
        "formulation": "layered",
        "wall_panels": 4250,
        "boundary_panels": 3000,
        "wall_405_panel_tags": [405],
        "grid_m": [1.0, 1.0, 0.8],
        "motion": {"event": "Kobe", "runtime_duration_s": 40.94},
    }


def test_scope_allows_only_declared_orientation_and_matching_assembly(scope):
    direct.same_model(scope.copy(), scope, "XY")
    direct.same_model(scope | {"orientation": "YX"}, scope, "YX")
    for field in scope:
        changed = {
            "physical_supports": list(range(1, 33)),
            "active_fvd_tags": list(range(1, 41)),
        }.get(field, "changed")
        with pytest.raises(ValueError):
            direct.same_model(scope | {field: changed}, scope, "XY")
    for change in (
        {"wall_control": "COMPRESSION_PEAK_FIT"},
        {"physical_supports": [1] * 32},
        {"active_fvd_tags": [1] * 40},
        {"wall_405_panel_tags": []},
    ):
        invalid = scope | change
        with pytest.raises(ValueError):
            direct.same_model(invalid, invalid, "XY")


@pytest.mark.parametrize(
    ("step", "tol", "limit"),
    [
        (0.005, 1e-8, 48),
        (0.01, 1e-7, 24),
        (0.02, 1e-6, 12),
    ],
)
def test_local_pier_targets_preserve_endpoint_once(step, tol, limit):
    for end in (0.002, 0.06, 0.061, 2.8015625):
        times = trial_targets(end, step, tol, limit)
        assert times[-1] == end and times.count(end) == 1
        assert all(
            0 < b - a <= step + 1e-10
            for a, b in zip([0, *times[:-1]], times, strict=True)
        )
        assert times[:-1] == pytest.approx([i * step for i in range(1, len(times))])


@pytest.mark.parametrize(
    "inputs",
    [
        (0.0, 0.01, 1e-7, 24),
        (float("nan"), 0.01, 1e-7, 24),
        (0.5, 0.025, 1e-7, 24),
        (0.5, 0.01, 1e-5, 24),
        (0.5, 0.01, 1e-7, 25),
    ],
)
def test_invalid_local_pier_controls(inputs):
    with pytest.raises(ValueError):
        trial_targets(*inputs)


@pytest.mark.parametrize("reject_first", [False, True])
@pytest.mark.parametrize("limit", [8, 10])
def test_cutback_restores_budget_before_rebuild_and_on_exit(
    runtime, reject_first, limit
):
    state = {
        "maxwell_rollback_tags": frozenset(range(40)),
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
    }
    trial = dict(direct.PROFILE, full_step_max_iterations=limit)
    seen = []

    def rebuild():
        seen.append(state["convergence_max_iterations"])

    def advance(ops, dt, **kw):
        assert kw["diagnostics"] is state
        assert state["convergence_max_iterations"] == limit
        assert state["convergence_tolerance"] == 1e-7
        assert kw["max_depth"] == 7
        if reject_first:
            kw["on_reject"]()
            assert state["convergence_max_iterations"] == 24
            kw["on_reject"]()
            return 3
        return 1

    runtime.shared_advance.side_effect = advance
    with direct.controls(runtime, trial):
        run = runtime.driver._advance_nonlinear_interval
        result = run(None, 0.01, diagnostics=state, on_reject=rebuild)
        assert result == (3 if reject_first else 1)
        assert seen == ([24, 24] if reject_first else [])
        assert state["convergence_max_iterations"] == 24
        runtime.shared_advance.side_effect = RuntimeError("solver")
        with pytest.raises(RuntimeError, match="solver"):
            run(None, 0.01, diagnostics=state, on_reject=rebuild)
        assert state["convergence_max_iterations"] == 24
        with pytest.raises(ValueError, match="rebuild"):
            run(None, 0.01, diagnostics=state)
    assert "full_step_max_iterations" not in direct.PROFILE
    assert direct.DEST != direct.EARLY_DEST


@pytest.mark.parametrize("limit", [8, 10])
def test_scheduled_interval_retains_subdivision_budget_and_default_after(
    runtime, limit
):
    from tools.kobe_recovery import m6_substep_plan as plan

    grid = {284: (1, 2, 2)}
    trial = dict(direct.PROFILE, full_step_max_iterations=limit, planned_grid={})
    if limit == 10:
        with (
            pytest.raises(ValueError, match="guarded plan"),
            direct.controls(runtime, trial, grid=grid),
        ):
            pass
        trial.update(
            plan_policy=plan.PLAN_POLICY,
            planned_grid={
                "axis": "XY",
                "through_s": 2.84,
                "intervals": 1,
                "substeps": 3,
                "reference_sha256": "c" * 64,
                "grid_sha256": plan.grid_digest(grid),
                "journal_sha256": "a" * 64,
                "adapter_sha256": direct.digest(Path(plan.__file__)),
            },
        )
        with (
            pytest.raises(ValueError, match="sequence"),
            direct.controls(runtime, trial, grid={284: (2, 2, 1)}),
        ):
            pass
    ops = SimpleNamespace(t=2.83)
    ops.getTime = lambda: ops.t
    state = {
        "maxwell_rollback_tags": frozenset(range(40)),
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
    }
    seen = []

    def native(api, dt, **kw):
        seen.append((kw.get("depth", 0), state["convergence_max_iterations"]))
        assert kw["max_depth"] == 7
        api.t += dt
        return 1

    runtime.shared_advance.side_effect = native
    with direct.controls(runtime, trial, grid=grid):
        advance = runtime.driver._advance_nonlinear_interval
        assert advance(ops, 0.01, diagnostics=state, on_reject=Mock()) == 3
        assert advance(ops, 0.01, diagnostics=state, on_reject=Mock()) == 1
    assert ops.t == pytest.approx(2.85)
    assert seen == [(1, 24), (2, 24), (2, 24), (0, limit)]


def test_carry_halves_only_after_a_cut_and_reset_after_clean_pair(runtime):
    trial = dict(direct.PROFILE, full_step_max_iterations=10, carry_halves=True)
    ops = SimpleNamespace(t=0.0)
    ops.getTime = lambda: ops.t
    state = {
        "maxwell_rollback_tags": frozenset(range(40)),
        "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
    }
    seen = []
    counts = iter([2, 2, 1, 1, 1, 1])

    def native(api, dt, **kw):
        seen.append((dt, kw.get("depth", 0), state["convergence_max_iterations"]))
        assert state["convergence_tolerance"] == 1e-7
        assert kw["max_depth"] == 7
        api.t += dt
        return next(counts)

    runtime.shared_advance.side_effect = native
    with direct.controls(runtime, trial):
        advance = runtime.driver._advance_nonlinear_interval
        assert [
            advance(ops, 0.01, diagnostics=state, on_reject=Mock()) for _ in range(4)
        ] == [2, 3, 2, 1]
    assert seen == [(0.01, 0, 10)] + [(0.005, 1, 24)] * 4 + [(0.01, 0, 10)]
    assert ops.t == pytest.approx(0.04)
    assert state["carried_intervals"] == 2
    with (
        pytest.raises(ValueError, match="Carry requires"),
        direct.controls(runtime, dict(trial, full_step_max_iterations=8)),
    ):
        pass
