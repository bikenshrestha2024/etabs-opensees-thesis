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


def test_rayleigh_and_mass_share_one_velocity_read_per_node_and_state():
    class Domain:
        reads = []
        def getNodeTags(self): return [8, 3, 7]
        def nodeDisp(self, n): return [0.] * (2 if n == 3 else 1)
        def nodeMass(self, n, d): return 0. if n == 8 else d
        def nodeVel(self, n):
            self.reads.append(n)
            return [3., -2.] if n == 3 else [float(n)]
        def reactions(self, flag): assert flag == "-rayleigh"
        def nodeReaction(self, n): return [1.] * len(self.nodeDisp(n))

    domain = Domain()
    recorder = EnergyBalanceRecorder(domain, structural_tags=[], ground_accel={1: lambda t: 1.},
                                     alpha_m=0.01, mass_nodes=[7, 3])
    recorder.start()
    recorder.step(.005)
    assert domain.reads == [8, 3, 7] * 2
    assert recorder._prev["kin"] == 33.
    assert recorder._prev["p_in"] == -10.
    assert recorder._prev["p_d"] == 16.


def test_device_work_excludes_undamped_structure():
    import pytest
    from components.nonlinear_time_history.energy_balance import work_groups
    groups = {"structural": [1], "excluded": [2, 3, 4]}
    assert work_groups(groups, [{"tag": 3}]) == dict(
        structural_tags=[1, 2, 4], device_tags=[3], rayleigh_tags=[1])
    assert work_groups(groups, [])["structural_tags"] == [1, 2, 3, 4]
    for bad in ([1], [3, 3], [5]):
        with pytest.raises(ValueError):
            work_groups(groups, [{"tag": tag} for tag in bad])


def test_endpoint_audit_keeps_original_input_and_gate(tmp_path):
    import csv
    class SingleMass:
        def getNodeTags(self): return [1]
        def nodeDisp(self, node): return [0.]
        def nodeVel(self, node): return [self.v]
        def nodeMass(self, node, dof): return 1.
    m = SingleMass()
    m.v = 0.
    ledger = EnergyBalanceRecorder(m, structural_tags=[], ground_accel={1: lambda t: -2*t})
    ledger.start()
    m.v = 1.
    ledger.step(1.)
    assert ledger.write(tmp_path)["status"] == "FAIL"
    assert ledger.rows[-1]["input_kJ"] == 1.
    with (tmp_path / "Energy_Balance_InputAudit.csv").open() as stream:
        row = list(csv.DictReader(stream))[-1]
    assert float(row["mean_accel_momentum_kJ"]) == .5
    assert float(row["difference_kJ"]) == .5
