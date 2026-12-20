import pytest
from tools.kobe_recovery import m6_pier_dynamic as dyn
from tools.kobe_recovery.m6_residual_map import owners
from tools.kobe_recovery.m6_pier import cross_section
import os
from pathlib import Path
import json


def test_roof_monitors_need_correct_clock_and_explicit_selection():
    from tools.kobe_recovery import m6_jambs as j

    assert j.select_cuts(False, None) == tuple(reversed(j.CASES))
    assert j.select_cuts(False, [19520, 19133, 18985]) == j.ROOF
    assert j.select_cuts(True, [215, 4008]) == j.TRANSFER
    assert j.select_cuts(False, [19133]) == ((25, "centre", 19133),)
    for shared, nodes in (
        (True, [19520]),
        (False, [19133, 19133]),
        (False, [18660]),
        (False, []),
    ):
        with pytest.raises(ValueError):
            j.select_cuts(shared, nodes)


def test_quarantine_gross_imbalance_on_first_affected_step(monkeypatch):
    from types import SimpleNamespace
    import numpy as np

    class Api:
        t = 1.0

        def getTime(self):
            return self.t

        def algorithm(self, *args):
            pass

        def analyze(self, n, interval):
            self.t += interval
            return 0

        def testIter(self):
            return 3

        def printB(self, *args):
            return [1e6]

        def nodeDisp(self, n):
            return [0.0] * 6

        def reactions(self, *args):
            pass

        def nodeReaction(self, n):
            return [0.0, 0.0, 1e6 if n == 2 else 2e6, 0.0, 0.0, 0.0]

    monkeypatch.setattr(dyn, "assemble", lambda *args: np.zeros((1, 3, 3)))
    cut = SimpleNamespace(
        base=[1],
        top=[2],
        xyz={1: None, 2: None},
        motion=np.array([[0.0], [0.01], [0.02]]),
    )
    for limit, expected in ((1e5, 1), (None, 2), (1.1e6, 2)):
        rows, retries = dyn.replay(
            SimpleNamespace(ops=Api()), None, cut, 0.01, False, gross_force_kN=limit
        )
        assert len(rows) == expected and not retries
        assert rows[0][5] == 1e6


def test_keeps_every_recovery_knot():
    grid = [0.0, 0.01, 0.0125, 0.01375, 0.015, 0.020]
    assert dyn.targets_at_commits(grid, 1) == grid[1:]
    assert dyn.targets_at_commits(grid, 2)[1::2] == grid[1:]
    for times in ([0.0, 0.01, 0.01], [0.0, 0.02], [0.01, 0.02]):
        with pytest.raises(ValueError):
            dyn.targets_at_commits(times, 1)


def test_residual_location_and_sign():
    index = (
        "source",
        {4: (1, 2, 3)},
        {4: {"WALL 1", "BEAM 2"}},
        {4: {1, 2, 6}},
        3,
        set(),
    )
    v = dict(
        force_kN_owner=4.0,
        force_kN_signed=-1.2,
        force_kN_dof=3.0,
        l2_force_kN=2.0,
        max_force_kN=1.2,
        moment_kNm_owner=4.0,
        moment_kNm_signed=1.0,
        moment_kNm_dof=4.0,
        l2_moment_kNm=1.0,
        max_moment_kNm=1.0,
    )
    f, m = owners(index, v)
    assert (f["axis"], f["signed"], f["attached"]) == ("Z", -1.2, "BEAM 2 | WALL 1")
    assert m["axis"] == "X"
    for invalid in (
        {"force_kN_dof": 2},
        {"force_kN_owner": 31},
        {"l2_force_kN": 0.01},
        {"moment_kNm_signed": float("nan")},
    ):
        with pytest.raises(ValueError):
            list(owners(index, {**v, **invalid}))


def test_private_cuts_if_present():
    if not os.environ.get("M6_OPENING_ROOT"):
        pytest.skip("No private building in this checkout")
    root = Path(os.environ["M6_OPENING_ROOT"])
    f = root / "YX/model/OpenSees_Complete_Model_Data_V118.json"
    if not f.is_file():
        pytest.skip("No YX assembly")
    m = json.loads(f.read_bytes())
    for storey, node, side in [
        (3, 19352, "centre"),
        (1, 19364, "centre"),
        (15, 19579, True),
        (1, 14749, True),
        (25, 19520, True),
        (25, 19133, "centre"),
        (25, 18985, False),
        (2, 215, "centre"),
        (15, 4008, True),
    ]:
        _, _, selected = cross_section(m, storey, side)
        assert len(selected) == (70 if side == "centre" else 50)
        assert sum(node in r["nodes"] for r in selected) == (
            4 if node in (14749, 18985, 4008) else 2
        )


def test_compare_cuts_requires_more_than_two_equal_endpoints(tmp_path):
    from hashlib import sha256
    from tools.kobe_recovery.m6_jambs import compare_runs

    paths = [tmp_path / "a.json", tmp_path / "b.json"]

    def create(rep, final=1, motion="same", retries=5, stopped=False):
        history = f"time_s,dt_s,force\n0.01,0.01,2\n0.02,0.01,{final}\n".encode()
        data = dict(
            case="YX",
            integrator="Newmark",
            watch="X",
            node=19520,
            level=25,
            incident=[1, 2],
            motion=motion,
            model="M6",
            fit="original",
            inputs={},
            changes=0,
            split=1,
            end=0.02,
            accepted=0.02,
            retries=retries,
            unreliable=stopped,
            gross_force_guard=stopped,
            repeat=rep,
            csv_sha256=sha256(history).hexdigest(),
        )
        paths[rep - 1].write_text(json.dumps(data))
        paths[rep - 1].with_suffix(".csv").write_bytes(history)

    create(1)
    create(2)
    assert compare_runs(*paths)["repeatable"]
    create(2, 2)
    diff = compare_runs(*paths)
    assert (
        diff["complete"] and not diff["repeatable"] and diff["last_identical_s"] == 0.01
    )
    create(2, retries=6)
    assert not compare_runs(*paths)["repeatable"]
    create(2, stopped=True)
    assert not compare_runs(*paths)["complete"]
    create(2, motion="other")
    with pytest.raises(ValueError, match="inputs differ"):
        compare_runs(*paths)
    paths[1].with_suffix(".csv").write_bytes(b"bad")
    with pytest.raises(ValueError, match="changed"):
        compare_runs(*paths)
