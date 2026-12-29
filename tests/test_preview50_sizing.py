"""Repeatability checks for the isolated sizing calculations."""

import pytest

from tools.preview50_sizing import collect, replay


def test_duplicate_rows_cannot_fill_missing_layout():
    row = {"layout": "M5", "method": "ESM"}
    with pytest.raises(ValueError, match="Duplicate"):
        collect.unique([row, row], "layout method")


def test_tampered_results_do_not_enter_summaries(tmp_path):
    src = tmp_path / "Inputs.csv"
    replay.save(src, [{"combination": "G"}])
    replay.save(
        tmp_path / "Done.csv", [{"file": "Inputs.csv", "sha256": replay.sha(src)}]
    )
    assert collect.checked(tmp_path, "Inputs") == [{"combination": "G"}]
    src.write_bytes(b"\n")
    with pytest.raises(ValueError, match="Damaged"):
        collect.checked(tmp_path, "Inputs")


def test_trial_f_congestion_guard():
    from components.nbc105 import rc_section_design

    with pytest.raises(ValueError, match="Bar fit"):
        replay.change(
            rc_section_design,
            {"inward_mm": 65, "top_extra_mm": 0},
            14,
            14,
            40,
            1250,
            1250,
        )


def test_trial_f_faces_recalculate_capacity():
    from components.nbc105 import rc_section_design

    row = {"inward_mm": 65, "top_extra_mm": 0, "bottom_extra_mm": 0}
    replay.change(rc_section_design, row, 5, 13, 40, 1250, 1250)
    assert row["Mr_sagging_kNm"] > row["Mr_hogging_kNm"] > 0
    assert row["bottom"] == [13, 40, 1]


def test_release_requires_all_groups_and_same_inputs(tmp_path):
    folder = tmp_path / "M5"
    folder.mkdir()
    records = [
        {"layout": "M5", "model_sha256": "other", "combination": i} for i in range(49)
    ]
    replay.save(folder / "Inputs.csv", records)
    replay.save(
        folder / "Done.csv",
        [{"file": "Inputs.csv", "sha256": replay.sha(folder / "Inputs.csv")}],
    )
    with pytest.raises(ValueError, match="Mixed"):
        collect.consume([folder], "M5", "new")


def test_pair_label():
    assert replay.label("ULS_GRAVITY") == "Gravity"
    assert replay.label("MRSM_SLS_X") == "MRSM SLS"
    assert replay.label("ESM_ULS_X") == "ESM ULS"
