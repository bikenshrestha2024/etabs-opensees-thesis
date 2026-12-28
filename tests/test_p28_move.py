import math

import pytest

from components.nbc105 import p28_move as move


def test_pinned_and_deep():
    brace = move.geometry("BRACE")
    assert brace[0] == pytest.approx(math.pi * 0.035 * (0.3239 - 0.035))
    assert brace[1] == brace[2]
    assert move.geometry("BEAM")[:3] == pytest.approx((0.576, 0.06912, 0.0110592))


def test_weight_phase_and_marks():
    extra = move.stub_vector(
        {"direction": "-Y", "gross_kN": "3.6", "stub_mm": "300", "column_mm": "1250"},
        True,
    )
    assert extra == pytest.approx([0, 0, -4.32, 4.32 * 0.775, 0, 0])
    with pytest.raises(ValueError):
        move.geometry("COLUMN")


def test_level_selector():
    assert move.parse_levels("19, 25") == (19, 25)
    assert move.parse_levels("sweep") == (*range(3, 24, 2), 25)
    for bad in ("12,12", "3.5", "0,25", "26", "2,,4", ""):
        with pytest.raises(ValueError):
            move.parse_levels(bad)


def test_tampered_seal(tmp_path):
    import json

    (tmp_path / "Verified.json").write_text(json.dumps({"../bad": "a" * 64}))
    with pytest.raises(ValueError):
        move.receipt(tmp_path)
    (tmp_path / "Verified.json").write_text("{}")
    with pytest.raises(ValueError):
        move.receipt(tmp_path)


def test_signed_support_totals_and_duplicate_tags(tmp_path):
    import numpy as np

    from components.nbc105.p28_move_report import reaction

    v = np.zeros((32, 7))
    v[:, 0] = np.arange(1, 33)
    v[:, 1:4] = [-3, 2, 100]
    file = tmp_path / "s.csv"
    np.savetxt(file, v, delimiter=",")
    assert reaction(file, [-96, 64, 3200]) == 0
    with pytest.raises(ValueError):
        reaction(file, [96, 64, 3200])
    v[0, 0] = 2
    np.savetxt(file, v, delimiter=",")
    with pytest.raises(ValueError):
        reaction(file, [-96, 64, 3200])


def test_beam_extension_option_separates_added_reactions_and_end_moments(tmp_path):
    from components.nbc105.p28_linear import rows, save
    from components.nbc105.p28_move_report import anchor_option

    beams = tmp_path / "Beams"
    save(
        beams / "Mapping.csv",
        [
            {
                "beam": str(i),
                "level": 13,
                "outward": side,
                "stub_mm": 300,
                "node_i": 1,
                "node_j": 2,
                "column_mm": 1250,
                "x_m": 6 * i,
                "top_m": 49.4,
                "y_low_m": 0,
                "y_high_m": 6,
                "low_inset_mm": 625,
                "high_inset_mm": 300,
            }
            for i, side in [(1, "-Y"), (2, "+Y")]
        ],
    )
    for name in move.NAMES:
        a = [
            {
                "beam": b,
                "run_stub_mm": 300 if k == 0 else "",
                "trial_stub_mm": 450 if k == 0 else "",
                "unmodelled_stub_kN": 2.16 if k == 0 else 0,
            }
            for b in (1, 2)
            for k in range(3)
        ]
        save(tmp_path / "Members" / name / "Transfer.csv", a)
    anchor_option(tmp_path)
    result = rows(beams / "Hook_loads.csv")
    assert [float(r["additional_Mx_kNm"]) for r in result] == pytest.approx(
        [2.16, -2.16]
    )
    assert (beams / "Hook_option.ifc").is_file()
    a[0]["trial_stub_mm"] = 275
    save(tmp_path / "Members" / "M6" / "Transfer.csv", a)
    with pytest.raises(ValueError):
        anchor_option(tmp_path)


def test_script_rewriter_refuses_an_unmatched_profile():
    with pytest.raises(ValueError, match="ULS or SLS"):
        move.rewrite("ops.wipe()", {"changes": {10: {}}})
