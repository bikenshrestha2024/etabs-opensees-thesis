"""Check fresh, matched M6 trials reuse clocks only and never accept a failed leaf."""

from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_substep_plan as plan


def records():
    return [
        {
            "time_s": t,
            "dt_s": dt,
            "tolerance": 1e-7,
            "iterations": 4,
            "failed_attempts": n,
            "bisections": n,
        }
        for t, dt, n in [
            (0.01, 0.01, 0),
            (0.015, 0.005, 1),
            (0.0175, 0.0025, 2),
            (0.020, 0.0025, 2),
            (0.0225, 0.0025, 4),
            (0.025, 0.0025, 4),
            (0.030, 0.005, 4),
        ]
    ]


def test_only_closed_dyadic_intervals():
    assert plan.parse_grid(records(), 0.03) == {2: (1, 2, 2), 3: (2, 2, 1)}
    assert plan.parse_grid(records(), 0.02) == {2: (1, 2, 2)}
    assert not plan.parse_grid(records(), 0.01)


@pytest.mark.parametrize("end", [0, -0.01, 0.025, 0.04, 41, float("nan")])
def test_incomplete_clock(end):
    with pytest.raises(ValueError):
        plan.parse_grid(records(), end)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("dt_s", 0.003),
        ("time_s", 0.026),
        ("iterations", 25),
        ("tolerance", 1e-6),
        ("failed_attempts", 1),
        ("bisections", 3),
    ],
)
def test_refuse_changed_reference(field, bad):
    rows = records()
    rows[3][field] = bad
    with pytest.raises(ValueError):
        plan.parse_grid(rows, 0.02)


def test_every_leaf_uses_correct_depth_and_native_callbacks():
    ops = SimpleNamespace(t=2.76)
    ops.getTime = lambda: ops.t
    calls = []

    def native(api, dt, depth, on_accept, on_reject):
        assert api is ops
        calls.append((dt, depth))
        api.t += dt
        on_accept()
        return 1

    stamps = []
    kwargs = {"on_accept": lambda: stamps.append(ops.t), "on_reject": pytest.fail}
    assert plan.advance(native, ops, 0.01, kwargs, (1, 2, 2)) == 3
    assert stamps == pytest.approx([2.765, 2.7675, 2.77])
    assert calls == [(0.005, 1), (0.0025, 2), (0.0025, 2)]
    assert "depth" not in kwargs


def test_wrong_clock_or_native_failure_stops_immediately():
    ops = SimpleNamespace(getTime=lambda: 0)
    with pytest.raises(RuntimeError, match="Clock"):
        plan.advance(lambda *a, **kw: 1, ops, 0.01, {}, (1, 1))

    def fail(*a, **kw):
        raise RuntimeError("Nonfinite")

    with pytest.raises(RuntimeError, match="Nonfinite"):
        plan.advance(fail, ops, 0.01, {}, (1, 1))


def test_guarded_prefix_checks_nested_failure_markers_and_ignores_later_records(
    tmp_path,
):
    import csv

    rows = records()
    for row, count in zip(rows, [0, 1, 2, 2, 3, 3, 3], strict=True):
        row["rollback_recoveries"] = count
    with (tmp_path / "Committed_Iterations.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    journal = tmp_path / "Rejected_Iterations.csv"
    raw = (
        "failure_index,attempt,committed_s,dt_s,algorithm,code,iterations,active_links,flagged_links,nonfinite_elements,nonfinite_nodes\n"
        "1,2,0.01,0.01,Newton,-3,25,40,40,40,0\n"
        "2,4,0.015,0.005,NewtonLineSearch,-3,25,40,40,40,0\n"
        "3,7,0.02,0.01,Newton,-3,25,40,40,40,0\n"
        "4,8,0.02,0.005,NewtonLineSearch,-3,25,40,40,40,0\n"
    )
    journal.write_text(raw)
    grid = plan.parse_grid(rows, 0.03)
    before = plan.journal_digest(tmp_path, 0.03, grid)
    journal.write_text(raw + "5,12,0.03,0.01,Newton,-3,25,40,40,40,0\n")
    assert plan.journal_digest(tmp_path, 0.03, grid) == before
    for marker, edit in [
        ("2,4,", "2,5,"),
        ("4,8,0.02", "4,8,0.025"),
        ("0.005", "0.0025"),
        ("NewtonLineSearch", "Newton"),
        ("40,40,40", "40,39,40"),
        ("25,40", "11,40"),
    ]:
        journal.write_text(raw.replace(marker, edit))
        with pytest.raises(ValueError, match="rejected subdivision"):
            plan.journal_digest(tmp_path, 0.03, grid)
    journal.write_text(raw)
    path = tmp_path / "Committed_Iterations.csv"
    rows[1]["failed_attempts"] = 2  # premature rejection before this half-step
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="committed subdivision"):
        plan.journal_digest(tmp_path, 0.03, grid)
