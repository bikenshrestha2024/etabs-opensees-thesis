"""Exact differential regression for energy history tracking, without a solver."""
import math
from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder


class EmptyDomain:
    def getNodeTags(self):
        return []


def make_recorder(fast):
    recorder = EnergyBalanceRecorder(
        EmptyDomain(), structural_tags=[], ground_accel={},
        append_only_history=fast,
    )
    recorder.start(0.)
    return recorder


def canonical(row):
    return {k: ("NaN" if isinstance(v, float) and math.isnan(v) else v)
            for k, v in row.items()}


def test_running_peak_matches_original_every_step_and_summary():
    original, fast = make_recorder(False), make_recorder(True)
    for i in range(1, 601):
        for recorder in (original, fast):
            recorder.energy["input"] = math.sin(i / 13) * math.sqrt(i)
            recorder.energy["rayleigh"] = i * 0.17
            recorder._append(i * 0.005)
        assert fast.rows[-1] == original.rows[-1]
    assert fast.rows == original.rows
    assert fast.summary() == original.summary()


def test_nonfinite_peak_behavior_is_preserved():
    original, fast = make_recorder(False), make_recorder(True)
    for i, value in enumerate((0., -1., math.nan, -2., math.inf, 0., math.nan, -3.), 1):
        for recorder in (original, fast):
            recorder.energy["input"] = value
            recorder._append(i)
        assert canonical(fast.rows[-1]) == canonical(original.rows[-1])
    assert fast.summary() == original.summary()
    assert fast.summary()["status"] == "FAIL_NONFINITE"


def test_default_mode_preserves_mutable_history_compatibility():
    recorder = EnergyBalanceRecorder(EmptyDomain(), structural_tags=[], ground_accel={})
    recorder.start(0.)
    recorder.rows[0]["input_kJ"] = 100.
    recorder.energy["input"] = 1.
    recorder._append(1.)
    assert recorder.rows[-1]["relative_error"] == 0.01
