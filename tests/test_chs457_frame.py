"""Cross-layout receipts for the common bar proposal. [REF docs/validation/CHS457_DETAIL.md]"""

from collections import Counter
from pathlib import Path

import pytest

from components.nbc105 import chs457_frame as frame
from components.nbc105 import chs457_report as report

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "REPORTS/STUDIES/CHS457"


def read(table):
    return frame.rows(STUDY / "Frame" / (table + ".csv"))


def test_sway_pairs_opposite_faces_and_subtracts_supports():
    ends = {
        "START": {"Mr_hogging_kNm": 500, "Mr_sagging_kNm": 350},
        "END": {"Mr_hogging_kNm": 440, "Mr_sagging_kNm": 200},
    }
    span = {"start_m": 2, "end_m": 8, "half_width_m": [0.55, 0.625]}
    assert frame._sway(ends, span) == pytest.approx(1.4 * 790 / 4.825)
    with pytest.raises(ValueError, match="clear span"):
        frame._sway(ends, dict(span, end_m=3))


def test_common_zones_retain_baseline_exceedances():
    summary = read("Summary")
    assert len(summary) == 42
    assert {(r["layout"], r["action"]) for r in summary} == {
        (n, case)
        for n in frame.NAMES
        for case in (
            "gravity",
            "ULS_gravity",
            "ESM_ULS",
            "ESM_SLS",
            "MRSM_ULS",
            "MRSM_SLS",
        )
    }
    assert all(
        r["checked"] == "1786"
        and int(r["trial_over"]) == 0
        and 0 < float(r["trial_peak"]) <= 1
        for r in summary
    )
    schedule = read("Schedule")
    keys = {(r["beam"], r["zone"]) for r in schedule}
    assert len(keys) == len(schedule) == 1786
    assert sum(r["face_change"] == "True" for r in schedule) == 234
    assert sum(r["link_change"] == "True" for r in schedule) == 36
    flags = read("Flags")
    assert Counter(r["action"] for r in flags) == {"ESM_ULS": 286, "ESM_SLS": 156}
    for r in flags:
        assert (r["beam"], r["zone"]) in keys and float(r["after"]) <= 1 < float(
            r["before"]
        )


def test_columns_joint_directions_and_projection_only():
    cols = read("Columns")
    assert len(cols) == len({r["column"] for r in cols}) == 450
    assert max(float(r["use"]) for r in cols) < 0.615
    joints = read("Joints")
    assert len(joints) == len({(r["node"], r["direction"]) for r in joints}) == 900
    assert sum(r["roof"] == "True" for r in joints) == 36
    for r in joints:
        assert r["joint_shear"] == "PASS"
        if r["roof"] == "True":
            assert r["strong_column"] == "WAIVED_AT_ROOF"
        else:
            assert float(r["ratio"]) > float(r["needed"]) == 1.2
    ends = read("Ends")
    assert len(ends) == len({(r["beam"], r["node"]) for r in ends}) == 550
    assert all(
        r["projection_ok"] == "True" and 200 <= float(r["extension_mm"]) <= 325
        for r in ends
    )
    assert sum(float(r["extra_D_kN"]) for r in ends) == pytest.approx(1705.2)


def test_bond_assumption_does_not_erase_wall_flags():
    walls = read("Walls")
    assert Counter(r["layout"] for r in walls) == {"M3": 3, "M5": 3}
    for r in walls:
        assert (
            float(r["net_all_V_index"])
            > float(r["gross_index"])
            > 1
            > float(r["bonded_RC_index"])
        )
        assert float(r["gross_MPa"]) == pytest.approx(float(r["V_kN"]) / 2880)
    assert "Wall ULS" in report._details(STUDY)


def test_incomplete_detail_is_rejected(tmp_path):
    assert report._details(tmp_path) == ""
    (tmp_path / "Frame").mkdir()
    with pytest.raises(ValueError, match="incomplete detail"):
        report._details(tmp_path)


def test_uploads_are_counted_once_per_work():
    data = frame.rows(ROOT / "LITERATURE/CHS457_DETAIL_EVIDENCE.csv")
    assert len(data) == 13 and sum(int(r["Pages"]) for r in data) == 192
    assert len({r["ID"] for r in data}) == len({r["SHA256"] for r in data}) == 11
    assert all((ROOT / r["Chapter"]).is_file() for r in data)
