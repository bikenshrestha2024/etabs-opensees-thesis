"""Fixed-demand and host geometry tests without solver startup."""

from math import pi
from types import SimpleNamespace

import pytest

from components.nbc105 import p28_brace_path as bp


def test_closed_section_and_whole_flat():
    assert bp.section("R90")["flat_use"] > 1
    box = bp.section("Box350")
    assert box["area_mm2"] == 26400
    assert box["flat_use"] > 1  # 310 mm clear between built-up plates
    tube = bp.section("CHS35")
    assert tube["area_mm2"] == pytest.approx(pi * 35 * (323.9 - 35))
    assert tube["design_area_mm2"] < tube["area_mm2"]
    assert tube["flat_use"] < 1
    assert tube["IS_compression_kN"] > 7024


def test_shortening_free_body_sensitive_to_length():
    sec = bp.section("CHS35")
    assert bp.motion(sec, 3567, 35, 12) < bp.motion(sec, 1347, 35, 12)
    assert bp.motion(sec, 1847, 0, 0) == 0
    with pytest.raises(ValueError):
        bp.motion(sec, 0, 30, 0)


def test_upset_transfer_only_and_stiffness():
    sec = bp.section("CHS35")
    assert sec["plain_CJP_F2_use"] > 1
    assert sec["end_CJP_F2_use"] < 1
    assert sec["end_CJP_annex_use"] < 1
    assert sec["release"].startswith("OPEN")
    d = bp.geometry(sec, 1847)
    assert d["straight_mm"] == 1347
    assert d["body_kN_mm"] > sec["area_mm2"] * bp.leg.MODEL_E / (1847 * 1000)
    assert d["body_kg"] > sec["area_mm2"] * 1847 * 7.85e-6
    with pytest.raises(ValueError):
        bp.geometry(sec, 500)


def test_reject_mixed_or_incomplete_leg_keys():
    with pytest.raises(ValueError):
        bp.unique([{"layout": "M1", "brace": "42"}] * 2, "brace")


def test_open_anchor_separate_components():
    row = {
        "I_150_families": "COLUMN",
        "J_150_families": "BEAM",
        "face_i_mm": 1300,
        "face_j_mm": 1582,
    }
    a = bp.anchor(bp.section("CHS35"), "M1", "42", row)
    assert a["horizontal_kN"] ** 2 + a["vertical_kN"] ** 2 == pytest.approx(
        a["target_kN"] ** 2
    )
    assert a["apex_two_leg_vertical_bound_kN"] == 2 * a["vertical_kN"]
    assert a["release"].startswith("OPEN")


def test_revit_end_cuts_and_device_exclusion(tmp_path, monkeypatch):
    monkeypatch.setitem(bp.NLEGS, "M1", 1)
    frame = {
        "category": "BRACE",
        "object": 42,
        "nodes": [1, 2],
        "properties": {"ribs_m": [0.09, 0.014]},
    }
    device = {**frame, "object": 43, "properties": {}}
    case = SimpleNamespace(
        root=tmp_path / "M1",
        model_sha256="test",
        payload={
            "frames": [frame, device],
            "nodes": {"1": [0, 0, 0], "2": [3, 0, 3.8]},
        },
    )
    row = {
        "face_i_mm": 1000,
        "face_j_mm": 1500,
        "face_shs_mm": 2341.487,
        "storey": 1,
        "face_contacts": 0,
    }
    result = bp.exchange(case, {("M1", "42"): row}, tmp_path)
    text = (tmp_path / result["file"]).read_text()
    assert text.count("=IFCCIRCLEHOLLOWPROFILEDEF(") == 11
    assert "F42 Trial" in text and "F43 Trial" not in text
    row["face_contacts"] = 1
    with pytest.raises(ValueError, match="invalid cut"):
        bp.exchange(case, {("M1", "42"): row}, tmp_path)
