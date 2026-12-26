"""Reference regression for M45 wall reinforcement. [REF docs/validation/CHS457_WALL_BARS.md]"""

from collections import Counter
from math import pi
from pathlib import Path

import numpy as np
import pytest

from components.nbc105 import chs457_net
from components.nbc105 import chs457_wall_bars as w
from components.nbc105.p28_linear import rows

OUT = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/WallBars"


def test_mixed_boundary_steel_is_counted_once():
    r = rows(OUT / "Bands.csv")[0]
    end = pi * (16 * 32**2 + 4 * 16**2) / 4
    assert float(r["each_end_mm2"]) == pytest.approx(end)
    assert float(r["provided_mm2"]) == pytest.approx(2 * end + 24 * pi * 20**2 / 4)
    assert 0.04 < float(r["end_ratio"]) < 0.06
    assert end / (400 * 572) < 0.06
    data = np.array([[0.0, 0.0, 0.0, 10.0, 0.0]])
    choice = w._low_end(data, (0, 0, 0.008))
    assert choice[5][0] == pytest.approx(end)
    assert 0 < w.v._resistance(2000, choice, data, 45)[0] < 1


def test_web_bands_and_joint_transition():
    bands = rows(OUT / "Bands.csv")
    assert len(bands) == 9
    for L in w.h.LENGTHS:
        t = [r for r in bands if int(r["length_mm"]) == L]
        assert [(int(r["from_storey"]), int(r["to_storey"])) for r in t] == list(
            w.BANDS
        )
        for key in ("web_ratio", "each_end_mm2", "both_faces_mm2_m"):
            x = [float(r[key]) for r in t]
            assert x == sorted(x, reverse=True)
        for r in t:
            assert float(r["interface_mm2"]) <= float(r["provided_mm2"])
            assert float(r["Ash_mm2"]) >= float(r["Ash_required_mm2"])
            assert 0.0025 <= float(r["web_ratio"])
            assert 0.008 <= float(r["end_ratio"]) <= 0.06
            assert float(r["both_faces_mm2_m"]) >= 1500
    openings = rows(OUT / "Openings.csv")
    assert Counter(int(r["head_sill_25_each_face"]) for r in openings) == {
        6: 20,
        5: 32,
        4: 48,
    }
    for r in openings:
        assert int(r["jamb_full_height_25_each_face"]) == 7
        assert 7 * pi * 25**2 / 4 >= float(r["vertical_required_per_edge_face_mm2"])
        assert int(r["head_sill_25_each_face"]) * pi * 25**2 / 4 >= float(
            r["horizontal_required_per_edge_face_mm2"]
        )


def test_m45_forces_do_not_erase_section_flags():
    checks = rows(OUT / "Checks.csv")
    assert (
        len(checks)
        == len({(r["pier"], r["layout"], r["action"]) for r in checks})
        == 11025
    )
    design = [r for r in checks if r["action"] != "IS_INITIAL"]
    assert max(float(r["peak"]) for r in design) == pytest.approx(0.99589, abs=1e-5)
    assert max(float(r["web_provision_index"]) for r in design) <= 1
    flags = [r for r in design if float(r["net_index"]) > 1]
    assert Counter((r["action"], r["layout"], r["storey"]) for r in flags) == {
        ("ESM_ULS", "M3", "13"): 3,
        ("ESM_ULS", "M5", "13"): 3,
    }
    assert all(
        r["gross_mm2_m"] == r["net_mm2_m"] == "" and r["section"] == "GROSS LIMIT"
        for r in flags
    )
    assert any(r["peak"] == "OUTSIDE_CURVE" for r in checks)
    assert max(
        float(r["net_index"]) for r in design if r["action"] == "MRSM_ULS"
    ) == pytest.approx(0.95621, abs=0.00001)
    assert sum(r["short_pier"] == "True" for r in rows(OUT / "Schedule.csv")) == 100


def test_no_mixed_grade():
    with pytest.raises(ValueError):
        chs457_net.check_grade({"wall_trial": chs457_net.wall_card()}, 45)
    with pytest.raises(ValueError):
        chs457_net.check_grade({}, 60)
    assert w.h._required(6000, 12300, 600, 45) is None
    assert w.h._required(6000, 12300, 600, 60) > 1500
