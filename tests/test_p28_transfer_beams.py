"""Geometry-first selection for the movable P28 beam trial."""

import pytest

from components.model import p28_transfer_beams as transfer


def tower():
    nodes = {}
    frames = []
    for level in range(1, 26):
        z = level * 3.8
        for track, (x, y) in enumerate(
            [(6, 0), (12, 0), (18, 0), (12, 12), (18, 12), (6, 12)]
        ):
            joint = len(nodes) + 1
            for offset in (0, 3, 6):
                nodes[str(len(nodes) + 1)] = [x, y + offset, z]
            for i in (1, 0):
                frames.append(
                    {
                        "category": "BEAM",
                        "object": f"track{track}-floor{level}",
                        "nodes": [joint + i + 1, joint + i],
                        "physical_width_m": 0.48,
                        "physical_depth_m": 1.0,
                    }
                )
    return {
        "nodes": nodes,
        "frames": frames,
        "diaphragms": [{"master_xyz": [0, 0, i * 3.8]} for i in range(25, 0, -1)],
    }


def test_tracks_follow_requested_levels_and_renumbered_reversed_segments():
    p = tower()
    assert transfer.select(p, [25, 3]) == {
        f"track{i}-floor{n}" for n in (3, 25) for i in range(5)
    }
    assert len(transfer.select(p, transfer.SWEEP_LEVELS)) == 60
    assert len(transfer.select(p, range(1, 26))) == 125


@pytest.mark.parametrize(
    "levels", [(), (2, 2), (True,), (-1,), (26,), (0,), ("3",), (3.5,)]
)
def test_bad_levels_fail(levels):
    with pytest.raises(ValueError):
        transfer.select(tower(), levels)


def test_split_disconnected_or_wrong_section_rejected():
    p = tower()
    p["frames"][0]["physical_depth_m"] = 0.90
    with pytest.raises(ValueError):
        transfer.select(p, [1])
    p = tower()
    p["frames"][0]["nodes"][1] = 9999
    p["nodes"]["9999"] = p["nodes"]["2"]
    with pytest.raises(ValueError):
        transfer.select(p, [1])


def test_selected_layer_replaces_clear_beam_and_separate_extension(tmp_path):
    data = [
        {
            "beam": "601",
            "level": 9,
            "x_m": 6,
            "y_low_m": 0,
            "y_high_m": 6,
            "top_m": 34.2,
            "low_inset_mm": 625,
            "high_inset_mm": 300,
            "stub_mm": 300,
            "column_mm": 1250,
            "outward": "-Y",
        }
    ]
    layer = transfer._layer(tmp_path, "Selected", data)
    assert len(layer) == 2
    assert layer[0]["y_min_m"] == pytest.approx(0.625)
    assert layer[0]["y_max_m"] == pytest.approx(5.7)
    assert layer[1]["y_min_m"] == pytest.approx(-0.925)
    assert layer[1]["y_max_m"] == pytest.approx(-0.625)
    assert layer[0]["z_min_m"] == pytest.approx(33)
    text = (tmp_path / "Selected.ifc").read_text(encoding="ascii")
    assert text.count("=IFCBEAM(") == 1 and text.count("=IFCBUILDINGELEMENTPROXY(") == 1
    assert all(v["global_id"] in text for v in layer)
    assert "TRIAL_BEAM_EXTENSION" in text


def test_layer_uses_top_y_column_face(tmp_path):
    data = [
        {
            "beam": "602",
            "level": 9,
            "x_m": 12,
            "y_low_m": 12,
            "y_high_m": 18,
            "top_m": 34.2,
            "low_inset_mm": 300,
            "high_inset_mm": 625,
            "stub_mm": 250,
            "column_mm": 1250,
            "outward": "+Y",
        }
    ]
    layer = transfer._layer(tmp_path, "Selected", data)
    assert layer[1]["y_min_m"] == pytest.approx(18.625)
    assert layer[1]["y_max_m"] == pytest.approx(18.875)


def test_duplicate_physical_beam_rejected():
    p = tower()
    p["frames"].extend([dict(f, object="dup") for f in p["frames"][:2]])
    with pytest.raises(ValueError):
        transfer.select(p, (1,))


def test_duplicate_floor_rejected():
    p = tower()
    p["diaphragms"][0] = p["diaphragms"][1]
    with pytest.raises(ValueError):
        transfer.select(p, (25,))


def test_chs_one_hollow_profile_per_leg_and_no_damper(tmp_path):
    p = {
        "nodes": {"1": [0.0, 1.0, 3.8], "2": [3.0, 1.0, 7.6]},
        "frames": [
            {
                "category": "BRACE",
                "object": "a",
                "nodes": [1, 2],
                "length": (3**2 + 3.8**2) ** 0.5,
                "properties": {"ribs_m": [0.09, 0.014]},
            },
            {"category": "BRACE", "object": "fvd", "nodes": [1, 2], "properties": {}},
        ],
    }
    result = transfer._chs(tmp_path, "T", p, 1)
    assert len(result) == 1 and result[0]["level"] == 2 and result[0]["brace"] == "a"
    text = (tmp_path / "CHS35_T.ifc").read_text(encoding="ascii")
    assert text.count("=IFCCIRCLEHOLLOWPROFILEDEF(") == text.count("=IFCMEMBER(") == 1
    assert result[0]["global_id"] in text
    p["frames"][0]["nodes"].reverse()
    with pytest.raises(ValueError):
        transfer._chs(tmp_path, "T", p, 1)


def test_out_of_place_or_missing_span_rejected():
    p = tower()
    p["nodes"]["2"][0] += 0.2
    with pytest.raises(ValueError):
        transfer.select(p, [1])
    p = tower()
    p["frames"].pop(0)
    with pytest.raises(ValueError):
        transfer.select(p, [1])


def test_deepened_sections_still_return_the_same_selection_without_mutating():
    p = tower()
    members = transfer.select(p, [1])
    for f in p["frames"]:
        if f["object"] in members:
            f["physical_depth_m"] = 1.2
    assert transfer.select(p, [1]) == members
    assert p["frames"][0]["physical_depth_m"] == 1.2
