import pytest
from tools.kobe_recovery import m6_pier_dynamic as dyn
from tools.kobe_recovery.m6_residual_map import owners
from tools.kobe_recovery.m6_pier import cross_section
import os
from pathlib import Path
import json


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
    ]:
        _, _, selected = cross_section(m, storey, side)
        assert len(selected) == (70 if side == "centre" else 50)
        assert sum(node in r["nodes"] for r in selected) == (4 if node == 14749 else 2)
