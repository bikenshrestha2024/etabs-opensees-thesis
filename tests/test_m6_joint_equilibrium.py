"""Check the local six-component balance without loading a private tower."""

import csv
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_joint_equilibrium as eq


def test_moments_use_same_origin_and_nodal_couples():
    # Position relative to the pole, then a global end vector.
    assert eq.resultant((3, 4, 5), (7, 11, 13, 17, 19, 23)) == (
        7,
        11,
        13,
        14,
        15,
        28,
    )


def test_geometric_moments_distinguish_transverse_shear():
    # Column bends in X. PDelta uses axial force only, corotational uses full force.
    args = ((0, 0, 3), (0.1, 0, 0.01), (5, 0, -20))
    assert eq.geometric(*args, "ForceBeamColumn3d") == pytest.approx((0, 2, 0))
    assert eq.geometric(*args, "CorotTruss") == pytest.approx((0, 2.05, 0))
    with pytest.raises(ValueError):
        eq.geometric(*args, "ShellMITC4")


def test_all_components_must_be_finite_and_balanced():
    peaks = dict.fromkeys(eq.CHECKS, 0)
    assert eq.balanced(peaks)
    for name in peaks:
        assert not eq.balanced({**peaks, name: float("nan")})
        assert not eq.balanced({**peaks, name: 1e-3 if name.endswith("kNm") else 1e-4})


def test_retry_policy_rebuilds_from_zero_and_checks_prefix():
    calls = []

    def advance(schedule):
        calls.append(dict(schedule))
        rows = [{"t": 0}, {"t": 1}]
        if not schedule:
            return {"step": 2, "code": -3}, rows
        if schedule[2] == 4:
            return {"step": 2, "code": -3}, rows
        return None, [*rows, {"t": 2}]

    attempts, rows = eq.replay(advance)
    assert calls == [{}, {2: 4}, {2: 2}]
    assert len(attempts) == 3 and rows[-1]["t"] == 2

    def altered(schedule):
        return {"step": 2, "code": -3}, [{"t": 0}, {"t": 2 if schedule else 1}]

    with pytest.raises(ValueError, match="prefix"):
        eq.replay(altered)


def test_retry_stops_after_fixed_budget():
    attempts, rows = eq.replay(lambda schedule: ({"step": 1, "code": -3}, [{"t": 0}]))
    assert len(attempts) == 3 and rows == [{"t": 0}]


def test_extended_replays_preserve_initial_stops_and_only_revisit_new_stations():
    def advance(schedule):
        for step in (65, 221):
            if schedule.get(step) != 2:
                return {"step": step}, list(range(step))
        return None, list(range(321))

    attempts, rows = eq.replay(advance, extended=True)
    assert len(rows) == 321
    assert [a["alternatives"] for a in attempts] == [
        {},
        {65: 4},
        {65: 2},
        {65: 2, 221: 4},
        {65: 2, 221: 2},
    ]
    assert attempts[2]["failure"]["step"] == 221
    attempts, _ = eq.replay(lambda _: ({"step": 2}, [0, 1]), extended=True)
    assert len(attempts) == 3


def test_mixed_and_displacement_norms_are_independent():
    count = 4
    norms = [0.0] * (2 * eq.speed.CAP)
    norms[count - 1], norms[count - 1 + eq.speed.CAP] = 1e-9, 9e-6
    assert eq.accepted_norms(norms, count, True) == (1e-9, 9e-6)
    norms[count - 1 + eq.speed.CAP] = 1.1e-5
    with pytest.raises(ValueError):
        eq.accepted_norms(norms, count, True)
    with pytest.raises(ValueError):
        eq.accepted_norms(norms[: eq.speed.CAP], count, False)


def test_retained_correction_separates_translations_and_rotations():
    class Solver:
        def nodeDOFs(self, node):
            return {10: [-1, -1, 0, 2, -1, -1], 12: [1, -1, -1, -1, 3, -1]}[node]

        def printX(self, flag):
            assert flag == "-ret"
            return [-2e-4, 1e-4, 6e-4, -8e-4]

    walls = {
        7: {"object": "13", "nodes": [10, 11]},
        8: {"object": "496", "nodes": [10, 12]},
    }
    xyz = {10: (1, 2, 3), 12: (4, 5, 6)}
    x = eq.retained(Solver(), xyz, walls)
    assert x["translation_m"]["value"] == -2e-4
    assert x["translation_m"]["node"] == 10
    assert x["translation_m"]["dof"] == 3
    assert x["translation_m"]["wall_cells"] == {7: "13", 8: "496"}
    assert x["rotation_rad"]["node"] == 12
    assert x["rotation_rad"]["value"] == -8e-4
    assert x["rotation_rad"]["wall_cells"] == {8: "496"}
    with pytest.raises(ValueError):
        eq.retained(Solver(), {10: xyz[10]}, walls)


def test_cube_web_and_confined_tension_share_one_card_without_changing_direct():
    card = {"fpcc": -45.0, "epcc": -0.002683, "Ec": 33541.02, "ft": 2.315}
    data = {
        "assignment": {"wall_concrete": card},
        "peer": {"wall_concrete": {"fpcc": -55.78}},
        "panels": {"1": {"confined_peak_mpa": 63.19}},
    }
    cube = eq.cube_inputs(data)
    web = cube["assignment"]["wall_concrete"]
    assert cube["peer"]["wall_concrete"] == web
    assert (web["fpcc"], web["epcc"]) == (-36.0, -0.002)
    assert web["ft"] == pytest.approx(3.270817)
    assert cube["panels"] == data["panels"]
    assert data["peer"]["wall_concrete"]["fpcc"] == -55.78
    assert data["assignment"]["wall_concrete"]["fpcc"] == -45.0


@pytest.mark.skipif(not os.getenv("M6_EQUILIBRIUM"), reason="Needs private histories")
def test_prescribed_cycle():
    p = Path(os.environ["M6_EQUILIBRIUM"])
    record = json.loads((p / "Report.json").read_bytes())
    cube = record.get("cube", False)
    extended = record.get("extended", False)
    if cube:
        if extended:
            assert eq.digest(Path(eq.__file__)) == record["driver_sha256"]
        assert record["fitted_web"]["fpcc"] == -36.0
    assert eq.digest(p / "History.csv") == record["history_sha256"]
    assert record["test"] in (eq.DUAL, "NormDispIncr")
    dual = record["test"] == eq.DUAL
    assert record["tol"] == (eq.DX if dual else eq.speed.TOL)
    assert record["mixed_rhs"] == (eq.MIXED if dual else None)
    assert record["cap"] == eq.speed.CAP
    assert set(record["comparison"]) == {
        key
        for key in ("fit5", "fit2p5")
        if all(
            record["results"][k]["complete"] and record["results"][k]["balanced"]
            for k in ("fit10", key)
        )
    }
    with (p / "History.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    for key, entry in record["results"].items():
        hist = [r for r in rows if r["case"] == key]
        assert float(hist[-1]["t"]) == entry["accepted_s"]
        for row in hist[1:]:
            assert 1 <= int(row["iterations"]) <= eq.speed.CAP
            assert 0 <= float(row["norm"]) <= record["tol"]
            if dual:
                assert 0 <= float(row["mixed_rhs"]) <= eq.MIXED
            else:
                assert not row["mixed_rhs"]
        peaks = {k: max(abs(float(x[k])) for x in hist) for k in eq.CHECKS}
        assert eq.balanced(peaks) == entry["balanced"]
        if key == "fit10" or (not cube and key in ("fit5", "fit2p5")):
            assert entry["complete"] and entry["balanced"]
        if cube and dual and key in ("higher10", "higher5"):
            assert entry["complete"] and entry["balanced"]
        if cube and dual and key in ("fit5", "fit2p5"):
            assert entry["balanced"] and entry["complete"] == extended
            assert entry["accepted_s"] == pytest.approx(1.6 if extended else 1.1)
            assert entry["attempts"][2]["failure"]["target_s"] == pytest.approx(
                1.1 + entry["dt"]
            )
        if key == "direct10":
            assert not entry["balanced"]
            worst = max(hist, key=lambda x: float(x["node_force_kN"]))
            assert (int(worst["force_node"]), int(worst["force_dof"])) == (18544, 3)
            assert float(worst["node_force_kN"]) == pytest.approx(42.88, abs=0.01)
        if (
            dual
            and not cube
            and key in ("higher10", "higher5", "higher2p5", "stress10")
        ):
            assert not entry["complete"]
            failure = entry["attempts"][-1]["failure"]
            assert failure["target_s"] > entry["accepted_s"]
            peak = failure["retained"]["translation_m"]
            assert (peak["node"], peak["dof"]) == (3971, 3)
            assert peak["wall_cells"] == {
                "106048": "13",
                "106049": "13",
                "119118": "496",
                "119119": "496",
            }
        if dual and not cube and key == "stress2p5":
            peak = entry["attempts"][-1]["failure"]["retained"]["translation_m"]
            assert (peak["node"], peak["dof"]) == (3957, 3)
            assert set(peak["wall_cells"].values()) == {"13"}
