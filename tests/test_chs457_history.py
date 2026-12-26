"""Hinge ratios, evidence scope and archive identity.
[REF docs/source/components/nbc105/chs457_history.py.md]
"""

import pytest

from components.nbc105 import chs457_history as report


def test_actual_m1_beam_841_kocaeli():
    row = report._turn(0.005113733, 2, 0.035, 0.055)
    assert row["rotation_rad"] == pytest.approx(0.0025568665)
    assert row["rotation_mrad"] == pytest.approx(2.5568665)
    assert row["plateau_use"] == pytest.approx(0.07305333)
    assert row["plateau_use"] == pytest.approx(0.07, abs=0.005)
    assert row["loss_use"] < row["plateau_use"]
    assert row["slip_at_plateau_reference_mm"] == pytest.approx(70.0)


def test_no_cap_and_not_every_hinge_has_same_limit():
    assert report._turn(0.160, 2, 0.035, 0.055)["rotation_rad"] == pytest.approx(0.08)
    assert report._turn(-0.08, 2, 0.035, 0.055)["plateau_use"] > 1
    assert report._turn(-0.08, 2, 0.045, 0.065)["plateau_use"] < 1


@pytest.mark.parametrize(
    "args",
    [
        (float("inf"), 2, 0.035, 0.055),
        (0.0, 0, 0.035, 0.055),
        (0.0, 2, 0.035, 0.035),
        (0.0, 2, -0.035, 0.055),
    ],
)
def test_invalid_reference(args):
    with pytest.raises(ValueError):
        report._turn(*args)


def test_distinct_absolute_and_normalized_peaks():
    rows = [
        {"beam": "A", **report._turn(0.08, 2, 0.045, 0.065)},
        {"beam": "B", **report._turn(0.074, 2, 0.035, 0.055)},
    ]
    summary = report._summary(rows)
    assert summary["peak_beam"] == "A"
    assert summary["use_beam"] == "B"
    assert summary["past_plateau"] == 1
    assert summary["past_loss"] == 0


def test_never_overwrite_study(tmp_path):
    path = tmp_path / "Common480_SHS350x16_R84x15_P28"
    with pytest.raises(ValueError):
        report.build(path, path / "M1")


def test_plateau_offset_and_pinching_model():
    table, m = report._backbone(
        4679.89337412621,
        {"ln_m": 2, "tw_m": 0.6, "depth_m": 1.5, "fck_mpa": 45},
        {"E": 33541020, "nu": 0.2},
        {"basis": "TBI"},
        {"hinge_stiffness": 20, "hinge_pinching": "TESTED"},
    )
    assert table["a"] == 0.035
    assert m["material"] == "Pinching4" and m["pinching4_gK_gD_gF_all_zero"]
    assert m["backbone_plateau_mm"] == pytest.approx(70.0 + m["yield_mm"])


def test_archive_counts_do_not_manufacture_event_channels():
    row = {
        "category": "BEAM",
        "storey": "1",
        "members": "8",
        "ELASTIC": "3",
        "YIELDED": "4",
        "CORE_STRAIN_LIMIT": "1",
    }
    item = report._member_counts([row])[0]
    assert item["member_YIELDED"] == 4 and "STEEL_YIELDED" not in item
    with pytest.raises(ValueError):
        report._member_counts([row, row])
    with pytest.raises(ValueError):
        report._member_counts([dict(row, members="10")])


def test_archived_rotation_must_reproduce_envelope(tmp_path, monkeypatch):
    import numpy as np

    tags = [str(i) for i in range(100)]
    table = tmp_path / "Coupling_Beam_Checks.csv"
    table.write_text(
        "beam,storey,bay,screen,hinge_rotation_rad,plateau_rad,strength_loss_rad\n"
        + "".join(f"{tag},Story1,W21,YIELDED,.002,.035,.055\n" for tag in tags)
    )
    (tmp_path / "Member_History_Index.json").touch()
    monkeypatch.setattr(
        report,
        "read",
        lambda p: {
            "hinges": tags,
            "groups": [
                {"category": "COUPLING BEAM", "members": tags, "length_m": [2.0] * 100}
            ],
        },
    )
    data = np.full((100, 6), 0.004)
    monkeypatch.setattr(report.wc, "_peaks", lambda *args: data)
    assert len(report._archive(tmp_path)) == 100
    data[5, 0] = 0.0038
    with pytest.raises(ValueError, match="hinge slip"):
        report._archive(tmp_path)
