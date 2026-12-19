import json
import pytest
from tools.kobe_recovery import m6_live as live
from tools.kobe_recovery.m6_results import checked_algorithms
from tools.kobe_recovery.m6_algorithm_controls import Strategy


def test_reversal_control_is_separate_from_other_diagnostics(tmp_path):
    root = live.report_root(tmp_path, fallback=True)
    assert root.name == "FallbackPair"
    with pytest.raises(ValueError):
        live.report_root(tmp_path, shared=True, fallback=True)
    identity = live.report_metadata(root)
    live.check_wall(root, identity)
    assert not identity["engineering_acceptance"]
    for other in [tmp_path, root.parent / "SharedPair", root.parent / "PeakPair"]:
        with pytest.raises(ValueError):
            live.check_wall(other, identity)
    with pytest.raises(ValueError):
        live.check_wall(root, {**identity, "primary_algorithm": "KrylovNewton"})
    with pytest.raises(ValueError):
        live.check_wall(root, {**identity, "wall_control": live.PEAK_LAW})


@pytest.mark.parametrize(
    ("stage", "text"),
    [
        ("Skipped", "SKIPPED"),
        ("Blocked", "BLOCKED"),
        ("Startup failed", "STARTUP FAILED"),
        ("Waiting", "CONDITIONAL WAIT"),
    ],
)
def test_conditional_wait_has_no_speculative_finish(tmp_path, stage, text):
    d = live.report_root(tmp_path, fallback=True)
    d.mkdir(parents=True)
    (d / "Dispatch.json").write_text(json.dumps({"cases": {"XY": {"status": stage}}}))
    record = live.inspect_run(d, "XY", "XY", {}, [])
    assert record["stage"].startswith(text)
    assert record["accepted"] == 0 and record["finish"] == "—"


@pytest.mark.parametrize(
    "value",
    [
        "0.02,Newton,1e-8",
        "0.01,Unknown,1e-8",
        "0.01,Newton,1e-7",
        "0.01,Newton,1e-8\n0.01,Newton,1e-8",
    ],
)
def test_detect_bad_algorithm_receipts(tmp_path, value):
    p = tmp_path / "methods.csv"
    heading = "time_s,algorithm,tolerance\n"
    p.write_text(heading + value)
    with pytest.raises(ValueError):
        checked_algorithms(p, [0.0, 0.01])
    p.write_text(heading + "0.01,NewtonInitialThenCurrent,1e-8")
    assert checked_algorithms(p, [0.0, 0.01]) == {"NewtonInitialThenCurrent": 1}


def test_wall_tangent_experiments():
    class Fake:
        def algorithm(self, *args):
            return args

    fallback = Strategy(Fake(), "fallback")
    assert fallback.algorithm("Newton") == ("Newton",)
    assert fallback.algorithm("NewtonLineSearch") == ("NewtonLineSearch",)
    assert fallback.algorithm("NewtonInitialThenCurrent") == (
        "Newton",
        "-initialThenCurrent",
    )
    assert Strategy(Fake(), "initial_current").algorithm("Newton") == (
        "Newton",
        "-initialThenCurrent",
    )
