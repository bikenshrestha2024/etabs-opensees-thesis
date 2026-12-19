"""Shared-joint diagnostics must distinguish displacement, residual and assembly identity."""

import json
import pytest
import numpy as np
from tools.kobe_recovery import m6_dispatch, m6_live, m6_locations, m6_pier
from tools.kobe_recovery.m6_joint_checks import JointActions, locate_rhs
from tools.kobe_recovery.m6_results import joint_extrema


def test_signed_peaks_and_units():
    owners = {0: (123, 5), 1: (4080, 2), 2: (47, 6)}
    expected = dict(max_force_kN=2.0, max_moment_kNm=2.0)
    actual = locate_rhs([-2.0, 2.0, 1.5], owners, expected)
    assert actual == dict(
        force_kN_owner=4080,
        force_kN_signed=2.0,
        force_kN_dof=2,
        moment_kNm_owner=123,
        moment_kNm_dof=5,
        moment_kNm_signed=-2.0,
    )
    for bad in ([], [np.nan, 2.0, 1.0], [1.0, -1.0, 2.0], [1.0, 2.0, 1.0]):
        with pytest.raises(ValueError):
            locate_rhs(bad, owners, expected)


class Local:
    def getEleTags(self):
        return [40, 50]

    def eleNodes(self, t):
        return [3, 6, 7, 8] if t == 40 else [6, 5]

    def eleForce(self, t):
        return [self.scale * (i + 1) for i in range(len(self.eleNodes(t)) * 6)]


def test_joint_action_extrema_and_exact_clocks(tmp_path):
    api = Local()
    m = {"AREA:405": [40], "FRAME:1320": [50]}
    with pytest.raises(ValueError):
        JointActions(api, tmp_path, m, {90})
    recorder = JointActions(api, tmp_path, m, {6, 8})
    api.scale = 1.0
    recorder.record(0.01)
    api.scale = -2.0
    recorder.record(0.02)
    api.scale = float("inf")
    with pytest.raises(ValueError):
        recorder.record(0.03)
    x = joint_extrema(recorder.file, [0, 0.01, 0.02], {6, 8})
    assert [r[:3] for r in x] == [
        [6, 40, "AREA:405"],
        [6, 50, "FRAME:1320"],
        [8, 40, "AREA:405"],
    ]
    assert x[0][3] == [-14.0, 0.02] and x[2][-1] == [-48.0, 0.02]
    for times in ([0, 0.01, 0.015, 0.02], [0, 0.01, 0.02, 0.03]):
        with pytest.raises(ValueError):
            joint_extrema(recorder.file, times, {6, 8})
    lines = recorder.file.read_text().splitlines(True)
    for rows in (
        lines[:-1],
        lines + [lines[-1]],
        lines[:-1] + [lines[-1].replace("1320", "1321")],
    ):
        recorder.file.write_text("".join(rows))
        with pytest.raises(ValueError):
            joint_extrema(recorder.file, [0, 0.01, 0.02], {6, 8})


def test_target_recovery_uses_accepted_step():
    c = [dict(time_s=t, dt_s=0.005) for t in (0.01, 0.015)]
    assert m6_locations.recovery(c, 0.01, 0.01) == dict(
        next_s=0.015, next_dt_s=0.005, reached_target=False
    )
    assert m6_locations.recovery(c, 0.01, 0.005)["reached_target"]
    assert m6_locations.recovery(c, 0.015, 0.005)["next_s"] is None


def test_dont_diagnose_a_slave_or_ambiguous_equation():
    index = (
        "sha",
        {10: [1, 2, 3]},
        {10: {"WALL 557", "WALL 16"}},
        {10: {1, 2, 6}},
        9,
        set(),
    )
    record = dict(node_dofs=[dict(node=10, dof=3)], correction=-0.04, equation=5)
    row = m6_locations.point(record, index)
    assert row["attached"] == "WALL 16 | WALL 557" and row["dof"] == "UZ"
    for owners in ([dict(node=10, dof=2)], [], record["node_dofs"] * 2):
        with pytest.raises(ValueError):
            m6_locations.point(dict(record, node_dofs=owners), index)


def test_queued_and_memory_gate(tmp_path, monkeypatch):
    home = tmp_path / "Load_Path" / "SharedPair"
    home.mkdir(parents=True)
    for d in (tmp_path, home):
        (d / "Pair.json").write_text(json.dumps(dict(XY="XY", YX="YX")))
    assert m6_live.inspect_run(home, "YX", "YX", {}, [])["stage"] == "NOT STARTED"
    (home / "Queued.json").write_text('{"YX":"YX"}')
    assert m6_live.inspect_run(home, "YX", "YX", {}, [])["stage"] == "WAITING FOR SLOT"
    old = tmp_path / "YX"
    old.mkdir()

    def status(stage):
        (old / "Progress.json").write_text(
            json.dumps(dict(orientation="YX", layout="M6", status=stage, worker_pid=4))
        )

    status("DYNAMIC")
    assert m6_dispatch.available(home, "YX", 14) != "READY"
    status("FAILED")
    for flag in (None, True, False):
        monkeypatch.setattr(m6_dispatch, "worker_matches", lambda *args: flag)
        assert m6_dispatch.available(home, "YX", 9) != "READY"
        assert (m6_dispatch.available(home, "YX", 12) == "READY") == (flag is False)
    (home / "YX").mkdir()
    with pytest.raises(FileExistsError):
        m6_dispatch.available(home, "YX", 15)


def test_wall_cut_drift_and_rigid_body_motion(tmp_path):
    p = tmp_path / "motion.csv"
    header = "time_s,storey,drift_X,drift_Y,interstorey_RZ_rad\n"
    data = "0,25,0,0,0\n.01,25,.01,-.02,.001\n"
    p.write_text(header + data)
    m = m6_pier.kinematics(p, 25, 0.01)
    u, v, r = m6_pier.displacement(m, 18, 12, 3.8)
    assert [u[-1], v[-1], r[-1]] == pytest.approx([0.035, -0.07, 0.001])
    for body in (
        data + data,
        data.replace("-.02", "nan"),
        data.replace(".01,25", ".02,25"),
    ):
        p.write_text(header + body)
        with pytest.raises(ValueError):
            m6_pier.kinematics(p, 25, 0.01)


def test_cut_line_load_conserved():
    xyz = {n: np.array([0, n * 0.6, 8]) for n in range(11)}
    panels = [{"nodes": [99, 98, i, i + 1]} for i in range(10)]
    q = m6_pier.section_load(panels, xyz, 8, dict(wall_Y_kN=180))
    assert sum(q.values()) == pytest.approx(60.0)
    assert q[0] == pytest.approx(3.0)
    with pytest.raises(ValueError):
        m6_pier.section_load(panels[:-1], xyz, 8, dict(wall_Y_kN=180))


def test_owner_matches_peak_time():
    from tools.kobe_recovery.m6_results import peak_owners

    prefix = "ASSEMBLED_EQUILIBRIUM/0/"
    history = {
        0.01: dict(force_kN_owner=4080, force_kN_dof=2, force_kN_signed=-3),
        0.02: dict(moment_kNm_owner=45, moment_kNm_dof=5, moment_kNm_signed=5),
    }
    peaks = {prefix + "max_force_kN": [3, 0.01], prefix + "max_moment_kNm": [5, 0.02]}
    peak_owners(history, peaks)
    assert peaks[prefix + "force_kN_owner"] == [4080, 0.01]
    assert peaks[prefix + "moment_kNm_owner"] == [45, 0.02]
    history[0.01]["force_kN_signed"] = -2
    with pytest.raises(ValueError):
        peak_owners(history, peaks)


def test_wall_stress_channels():
    from tools.kobe_recovery.m6_corner_balance import captures

    class Probe:
        def eleResponse(self, tag, kind, gp, layer, k, query):
            assert (tag, kind, layer, query) == (106138, "material", "fiber", "stress")
            return [10 * gp + k] * 5

    assert captures(Probe())[::5] == [11, 14, 17, 21, 24, 27, 31, 34, 37, 41, 44, 47]
    probe = Probe()
    probe.eleResponse = lambda *a: []
    with pytest.raises(ValueError):
        captures(probe)


def test_action_check_rejects_unreached_window(tmp_path):
    from tools.kobe_recovery.m6_end_transfer import audit

    (tmp_path / "Committed_Iterations.csv").write_text("time_s,dt_s\n0.01,0.01\n")
    with pytest.raises(ValueError, match="committed state"):
        audit(tmp_path, 0.02)
