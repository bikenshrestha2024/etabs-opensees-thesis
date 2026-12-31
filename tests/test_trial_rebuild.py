"""Isolated tests for generation, frame geometry guards and wall graph connectivity."""

import json
import runpy

import pytest

from tools.preview50_sizing import audit_trial as audit
from tools.preview50_sizing import rebuild as b


def test_trial_scope():
    zones, keys = b._schedule()
    assert len(keys) == 56 and len(zones) == 66
    assert "259" in keys and set(zones["259"]) == {"START", "MIDDLE", "END"}
    assert all(set(zones[i].values()) == {(1250, 1250)} for i in keys)


def test_no_silent_source_patch():
    with pytest.raises(ValueError):
        b._engine_text("other revision", ["1"])


def test_trial_exact_section_whitelist(tmp_path):
    # Exercise the actual section validator in the dedicated namespace.
    path = b.ROOT / "components/model/common_sections.py"
    text = b._engine_text(
        path.read_text("utf8").replace(
            'CURRENT_STUDY = "OutriggerBeamsT3"', 'CURRENT_STUDY = "Preview50"'
        ),
        ["6"],
    )
    local = tmp_path / "trial_sections.py"
    local.write_text(text, encoding="utf8")
    ns = runpy.run_path(str(local))
    cfg = {
        "beam_widths_mm": {str(i): 650 for i in range(750)},
        "beam_depths_mm": {str(i): 1050 for i in range(750)},
        "member_scope": {"study": "TrialF"},
        "frame_property_overrides": {},
    }

    def resize(i):
        cfg["beam_widths_mm"][i] = 1250
        cfg["beam_depths_mm"][i] = 1250
        cfg["frame_property_overrides"][i] = {
            "assigned_section": "Beam 1250*1250",
            "width_m": 1.25,
            "depth_m": 1.25,
        }

    with pytest.raises(ValueError):
        ns["_widths"](cfg)
    resize("6")
    assert ns["_widths"](cfg)["6"] == 1250
    cfg["beam_depths_mm"]["6"] = 1150
    with pytest.raises(ValueError):
        ns["_widths"](cfg)
    resize("6")
    resize("5")
    with pytest.raises(ValueError):
        ns["_widths"](cfg)


def test_actual_wall_connectivity():
    nodes = {str(i): [i, 0, 0] for i in range(1, 36)}
    data = {
        "nodes": nodes,
        "supports": dict.fromkeys(map(str, range(1, 33))),
        "base_z_m": 0,
        "shells": [{"category": "SHEAR WALL", "nodes": [1, 33, 2]}],
    }
    physical = set(range(1, 33))
    assert audit._wall_graph(data, physical) == (3, 2, 3)
    data["shells"].append({"category": "SHEAR WALL", "nodes": [34, 35]})
    with pytest.raises(ValueError):
        audit._wall_graph(data, physical)


def test_damper_apex():
    frames = [
        {
            "category": "BEAM",
            "object": "1",
            "nodes": [n, 3],
            "physical_width_m": 1.25,
            "physical_depth_m": 1.25,
        }
        for n in [4, 5]
    ]
    model = {
        "nodes": {"1": [0, 0, 0], "2": [6, 0, 0], "3": [3, 0, 3.8]},
        "frames": frames,
    }
    pairs = [{"node_i": n, "node_j": 3} for n in [1, 2]]
    assert next(b._pairs(model, pairs))["leg_m"] == pytest.approx((9 + 3.8**2) ** 0.5)
    model["nodes"]["3"][0] = 6
    with pytest.raises(AssertionError):
        list(b._pairs(model, pairs))


def test_stale_preview_rejected(tmp_path):
    m = "M2"
    folder = tmp_path / "Cases" / m
    folder.mkdir(parents=True)
    (tmp_path / "Build").mkdir()
    (tmp_path / "Build/BuiltM2.json").write_text(json.dumps({"model_sha256": "stale"}))
    (folder / "OpenSees_Complete_Model_Data_V118.json").write_text("{}")
    with pytest.raises(AssertionError):
        audit._preview(tmp_path, m)


def test_m2_has_dampers_but_no_active_chs():
    from tools.preview50_sizing import collect

    data = b._rows(b.REP / "Checks.csv")
    rc = [r for r in data if r["layout"] == "M0" and r["trial"] == "F"]
    steel = [r for r in data if r["layout"] == "M5" and r["trial"] == "F"]
    collect._check_names(rc, 0)
    collect._check_names(steel, 112)
    with pytest.raises(ValueError):
        collect._check_names(steel, 0)
    with pytest.raises(ValueError):
        collect._check_names(rc, 20)
