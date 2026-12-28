"""CHS trial identity, mass ledger and display tests.

[REF docs/source/tests/test_chs457_export.py.md]
"""

import json
import math
from copy import deepcopy
from types import SimpleNamespace

import pytest

from components.ui import chs457_export as trial
from components.ui import r90_revit as rev
from components.ui import studio_member_groups as groups


def _input():
    return {
        "outrigger_layout": {"variant": "M4"},
        "core_trial": {
            "inverted_v_steel": True,
            "steel_rib_mm": [84, 15],
            "steel_width_mm": 350,
            "steel_wall_mm": 16,
            "wall_plate_mm": 28,
            "widths_m": [0.6] * 4,
        },
    }


def test_substitution_does_not_touch_other_sizes():
    original = _input()
    result = deepcopy(original)
    trial._configure(result, "M4")
    new = result["core_trial"]
    assert new["steel_round_mm"] == [457.2, 19.05]
    assert not {"steel_rib_mm", "steel_width_mm", "steel_wall_mm"} & new.keys()
    assert (
        new["widths_m"] == original["core_trial"]["widths_m"]
        and new["wall_plate_mm"] == 28
    )
    assert "steel_round_mm" not in original["core_trial"]
    for key, value in (
        ("steel_rib_mm", [90, 14]),
        ("wall_plate_mm", 25),
        ("inverted_v_steel", False),
    ):
        wrong = _input()
        wrong["core_trial"][key] = value
        with pytest.raises(ValueError):
            trial._configure(wrong, "M4")
    with pytest.raises(ValueError):
        trial._configure(original, "M5")


def _models():
    frame = {
        "object": "1",
        "category": "BRACE",
        "nodes": [1, 2],
        "length": math.hypot(3, 3.8),
        "release_i": True,
        "release_j": True,
        "brace_layout": "Inverted V",
        "physical_width_m": 0.35,
        "physical_depth_m": 0.35,
        "properties": {"A": 0.026416, "weight": 76.972865, "ribs_m": [0.084, 0.015]},
    }
    before = {
        "frames": [
            frame,
            {"category": "BRACE", "object": "2"},
            {"category": "COLUMN", "object": "3"},
        ],
        "nodal_mass": {"1": 25.0, "2": 25.0},
        "total_downward_load_kN": 50 * 9.81,
    }
    for group in ("gravity", "unfactored_patterns"):
        before[group] = {
            "Live": {},
            "Self Weight": {k: [0, 0, -25 * 9.81, 0, 0, 0] for k in ("1", "2")},
        }
    after = deepcopy(before)
    area, inertia = 0.026222112043295515, 0.0006304396385462236
    after["frames"][0].update(
        physical_width_m=0.4572,
        physical_depth_m=0.4572,
        properties={
            "section": trial.SECTION,
            "A": area,
            "Iy": inertia,
            "Iz": inertia,
            "J": 2 * inertia,
            "round_m": [0.4572, 0.01905],
            "weight": 76.972865,
        },
    )
    change = (area - frame["properties"]["A"]) * 76.972865 * frame["length"]
    after["total_downward_load_kN"] += change
    for node in ("1", "2"):
        after["nodal_mass"][node] += change / 2 / 9.81
        for group in ("gravity", "unfactored_patterns"):
            after[group]["Self Weight"][node][2] -= change / 2
    return before, after


def test_mass_and_pins_include_no_host_stiffness_or_double_weight():
    a, b = _models()
    assert trial._weight_delta(a, b, {"2"}, (1, 1)) == pytest.approx(-0.07225489749)
    with pytest.raises(ValueError):
        trial._weight_delta(a, b, {"2", "5"}, (1, 1))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["frames"][0].update(release_j=False),
        lambda d: d["frames"][0]["properties"].update(ribs_m=[0.084, 0.015]),
        lambda d: d["frames"][0]["properties"].update(J=1.0),
        lambda d: d["frames"][1].update(length=3.0),
        lambda d: d["frames"][2].update(section="other"),
        lambda d: d["gravity"]["Self Weight"]["1"].__setitem__(5, 3.0),
        lambda d: d["unfactored_patterns"]["Live"].update(x=0.0),
        lambda d: d["nodal_mass"].update({"1": 25.0}),
        lambda d: d.update(total_downward_load_kN=500.0),
    ],
)
def test_bad_geometry_mass_or_ledger_is_rejected(mutate):
    a, b = _models()
    mutate(b)
    with pytest.raises(ValueError):
        trial._weight_delta(a, b, {"2"}, (1, 1))


def test_receipt_is_trial_only_and_fails_closed_after_change(tmp_path):
    m = tmp_path / "M1"
    m.mkdir()
    case = SimpleNamespace(root=m, model_sha256="a", config_sha256="b")
    assert trial.studio_trial(case) is None
    row = {
        "layout": "M1",
        "model": "a",
        "config": "b",
        "section": trial.SECTION,
        "braces": 20,
        "legs": 0,
    }
    (m / trial.TRIAL).write_text(json.dumps(row))
    assert trial.studio_trial(case) == row
    case.config_sha256 = "stale"
    with pytest.raises(ValueError):
        trial.studio_trial(case)


def test_round_brace_is_a_single_hollow_extrusion(monkeypatch):
    monkeypatch.setattr(rev, "lintel_beam_hinge_plan", lambda *a, **k: {})
    model = _models()[1]
    frame = model["frames"][0]
    frame.update(start=0.0, end=frame["length"])
    case = SimpleNamespace(
        payload={
            "nodes": {"1": [0, 0, 0], "2": [3, 0, 3.8]},
            "frames": [frame],
            "shells": [],
        }
    )
    (brace,) = rev.members(case, layout={"legs": 0}, plate=0.028)
    assert brace.section == "CHS 457.2x19.05 mm"
    (solid,) = brace.bodies
    assert solid.tube_wall == 0.01905 and solid.centre == (1.5, 0.0, 1.9)
    model = rev.Ifc("test")
    model.add(brace)
    text = model.finish()
    assert text.count("IFCCIRCLEHOLLOWPROFILEDEF(") == 1
    assert ",0.2286,0.01905);" in text and "IFCRECTANGLEPROFILEDEF" not in text


def test_studio_group_requires_the_matching_diameter_and_section():
    section = {"name": trial.SECTION, "b": 457.2, "h": 457.2}
    assert groups.brace_group(trial.SECTION) == "04 Braces · CHS 457.2 × 19.05 mm"
    groups._size_group("BRACE", section, trial.SECTION)
    for broken in (dict(section, name="350*350*16 SHS"), dict(section, h=350)):
        with pytest.raises(ValueError):
            groups._size_group("BRACE", broken, trial.SECTION)
