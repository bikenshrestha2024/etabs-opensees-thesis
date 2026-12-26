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


def test_base_diagnostic_separates_mesh_inertia_without_creating_supports():
    import pytest
    from components.nonlinear_time_history.energy_balance import BaseMotionAudit
    class Base:
        def getNodeTags(self): return [9, 1, 12]
        def nodeCoord(self, n): return [1, 1, 3.8 if n == 12 else 0.]
        def nodeMass(self, n, d): return 2. if n == 9 else 0.
        def nodeAccel(self, n): return [-1., 0.]
        def nodeReaction(self, n): return [n * self.factor, 0.]
    base = Base()
    base.factor = 1.
    observer = BaseMotionAudit(base, 0., [1])
    row = observer.before(.01, (3., 1.))
    base.factor = .1
    observer.after(row, True)
    assert row["Mesh_9_X_ordinary_kN"] == 9.
    assert row["Mesh_9_X_absolute_inertia_kN"] == 4.
    assert row["Support_1_X_rayleigh_kN"] == .1
    assert not any("Support_9_" in k or "_12_" in k for k in row)
    with pytest.raises(ValueError, match="outside"):
        BaseMotionAudit(base, 0., [12])


def test_base_free_body_uses_excitation_load_once_and_checks_clocks(tmp_path):
    import pytest
    from components.nonlinear_time_history.energy_balance import base_motion_check
    (tmp_path / "Base_Motion_Audit.csv").write_text(
        "time_s,ground_X_m_s2,ground_Y_m_s2,Support_1_X_mass_t,Support_1_Y_mass_t,"
        "Mesh_2_X_mass_t,Mesh_2_Y_mass_t,Support_1_X_ordinary_kN,Support_1_Y_ordinary_kN,"
        "Mesh_2_X_ordinary_kN,Mesh_2_Y_ordinary_kN\n"
        "0,0,0,0,0,2,2,100,200,5,4\n.1,.5,1,0,0,2,2,110,220,7,4\n")
    path = tmp_path / "Storey_Forces_History.csv"
    template = "time_s,S1_total_VX_kN,S1_total_VY_kN\n0,0,0\n{},11,18\n"
    path.write_text(template.format(.1))
    got = base_motion_check(tmp_path)
    assert all(r["residual_kN"] == 0. for r in got)
    assert got[-1]["unadjusted_gap_kN"] == 2.
    path.write_text(template.format(.12))
    with pytest.raises(ValueError, match="clocks"):
        base_motion_check(tmp_path)
