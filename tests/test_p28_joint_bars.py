"""P28 common cage sensitivity. [REF docs/source/components/nbc105/p28_joint_bars.py.md]"""

import numpy as np
import pytest

from components.nbc105 import p28_joint_bars as bars


@pytest.mark.parametrize("at", [0.0, 0.357, 1.0])
def test_interpolation_and_signed_expansion_equal_scalar_runner(at):
    a = bars.BeamActions(1, 2)
    rng = np.random.default_rng(42)
    a.frame_g[:] = rng.standard_normal(a.frame_g.shape)
    a.frame_e[:] = rng.standard_normal(a.frame_e.shape)
    a.signed = [True] * 13 + [False] * 12
    for index in (1, 0):
        fast, cases = a.bending_sets(index, [0, 4, 3], at=at)
        slow, ref = bars.rd.Actions.bending_sets(a, index, [0, 4, 3], at=at)
        np.testing.assert_array_equal(fast, slow)
        np.testing.assert_array_equal(cases, ref)
        np.testing.assert_array_equal(np.bincount(cases), [2] * 13 + [8] * 12)
    with pytest.raises(ValueError):
        a.bending_sets(0, [0, 4, 3], at=at, factor=2.75)


def test_retain_each_hoop_dimension_and_flag_concrete_limit():
    row = {
        "width_mm": 480.0,
        "depth_mm": 1000.0,
        "fck_MPa": 45.0,
        "zone": "START",
        "top": [8, 25.0, 1],
        "bottom": [10, 20.0, 2],
        "hoops": {"hoop_mm": 12.0, "spacing_mm": 75.0, "legs": 6},
    }
    demand = {"V_analysis_kN": 260.0, "T_kNm": 10.0}
    h = bars._hoops(row, 440.0, demand, row["hoops"])
    for key, value in row["hoops"].items():
        assert h[key] == value
    assert h["use"] < 1
    high = bars._hoops(row, 2000.0, demand, row["hoops"])
    assert high["stress_MPa"] > high["stress_limit_MPa"]
    assert high["use"] > 1


def test_stronger_beam_ends_raise_shear_with_same_gravity(monkeypatch):
    monkeypatch.setattr(
        bars.rd,
        "beam_zones",
        lambda _: [
            {"beam": "A", "start_m": 0.0, "end_m": 6.0, "half_width_m": [0.5, 0.5]}
        ],
    )
    rows = [
        {"beam": "A", "zone": zone, "Mr_hogging_kNm": 1000.0, "Mr_sagging_kNm": 500.0}
        for zone in ("START", "END")
    ]
    base = bars._sways(None, rows)["A"]
    rows[1]["Mr_sagging_kNm"] += 300.0
    assert bars._sways(None, rows)["A"] - base == pytest.approx(
        bars.rc.OVERSTRENGTH * 300 / 5
    )


def test_incomplete_sources_do_not_publish(tmp_path):
    with pytest.raises(ValueError, match="Incomplete"):
        bars.build(tmp_path, tmp_path / "Bars")
    assert not (tmp_path / "Bars").exists()
