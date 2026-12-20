"""Only the opt-in M45 web uses the assumed cylinder conversion."""

import copy

import pytest

from tools.kobe_recovery import m6_cube_wall as cube


@pytest.fixture
def source():
    return {
        "wall_concrete": {
            "fpcc": -45.0,
            "epcc": -0.002683,
            "Ec": 33541.01999999999,
            "ft": 2.3152457095,
            "et": 0.00008,
            "rc": 15.0,
        },
        "frame_sections": [{"id": 1}],
    }


def test_only_the_web_changes(source, monkeypatch):
    monkeypatch.setenv("OPENSEES_CYLINDER_FACTOR", "0.99")
    before = copy.deepcopy(source)
    changed = cube.cylinder(source)
    w = changed["wall_concrete"]
    assert w["fpcc"] == -36.0 and w["epcc"] == -0.002 and w["rc"] == 15.0
    assert w["Ec"] == source["wall_concrete"]["Ec"]
    assert w["ft"] == pytest.approx(0.3 * 36 ** (2 / 3))
    assert w["et"] == w["ft"] / w["Ec"]
    assert changed["frame_sections"] == source["frame_sections"]
    changed["frame_sections"][0]["id"] = 77
    assert source == before
    with pytest.raises(ValueError):
        cube.cylinder(changed)


def test_refuse_unrelated_material(source):
    source["wall_concrete"]["Ec"] = 30000
    with pytest.raises(ValueError):
        cube.cylinder(source)


@pytest.mark.parametrize("steps", [4000, 8000])
def test_native_cylinder_peak(source, steps):
    ops = pytest.importorskip("openseespy.opensees")
    rows = cube.coupons(ops, source, steps=steps)
    assert {r["axis"] for r in rows} == {0, 1}
    assert len(rows) == 2
    for r in rows:
        assert r["peak_mpa"] == pytest.approx(36.0, abs=1e-4)
        assert r["peak_strain"] == pytest.approx(0.002, abs=1e-6)
        assert r["force_error"] <= 1e-5
        assert r["args_kPa"][3] < 36000
