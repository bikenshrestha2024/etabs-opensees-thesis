"""Regression checks for the M6 roof and the independent lower-jamb evidence."""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_level_layout as layout
from tools.kobe_recovery import m6_response_watch as view
from tools.kobe_recovery import m6_retry_audit as retry


def test_jamb_is_a_separate_observation():
    h = {
        "object": "823",
        "story": "Story25",
        "spandrel": "S4",
        "bay": "W42",
        "ends": [[2526, 17083, 2527], [2530, 17080, 2531]],
        "depth_m": 1.5,
    }
    event = {"node": 2530, "dof": "UX", "members": ["HEADER 823", "SHEAR WALL 557"]}
    values = {(2530, 1): (1, -3e-6), (2530, 5): (2, 2e-6)}
    j = retry.jamb(event, values, {"823": h})
    assert j["rotation_fraction"] == pytest.approx(1)
    assert j["upper"] == 2531 and j["side"] == "right"
    assert j["spandrel"] == "S4"
    assert view.header_label(dict(event, jamb=j)) == "823 jamb"
    assert view.header_label({"header": h}) == "823"
    assert "header" not in event
    for missing in [None, 0.0]:
        v = {(2530, 1): (1, missing or 0.0)}
        if missing is not None:
            v[2530, 5] = (2, 2e-6)
        assert retry.jamb(event, v, {"823": h})["rotation_fraction"] is None
    for other in (
        {"node": 2531},
        {"members": ["FRAME 823"]},
        {"members": ["HEADER 823"]},
    ):
        assert retry.jamb(dict(event, **other), values, {"823": h}) is None


def test_chord_alignment_and_workbook_remap():
    assert layout.bay((0, 6, 45.6), (6, 6, 49.4)) == ("X", "3-BC")
    assert layout.bay((18, 12, 91.2), (18, 18, 95)) == ("Y", "F-45")
    with pytest.raises(ValueError):
        layout.bay((6, 0, 45.6), (12, 6, 49.4))
    with pytest.raises(ValueError):
        layout.bay((0, 6, 45.6), (12, 6, 49.4))


def test_outer_option_only_switches_the_two_x_pairs_on_each_line():
    for grid in "34":
        for span, active, option in (
            ("AB", "BRACE", "FVD"),
            ("BC", "FVD", "BRACE"),
            ("FG", "FVD", "BRACE"),
            ("GH", "BRACE", "FVD"),
        ):
            assert layout.outer_kind(f"{grid}-{span}", active) == option
    assert layout.outer_kind("F-23", "FVD") == "FVD"
    assert layout.outer_kind("2-BC", "BRACE") == "BRACE"


def test_native_header_pairing_ignores_display_names():
    rows = [
        {"storey": k, "span": ((8, 6), (10, 6)), "spandrel": s, "object": k}
        for k, s in ((25, "S?"), (13, None))
    ]
    assert layout.paired_headers(rows) == [(rows[1], rows[0])]
    rows[0]["span"] = ((8, 12), (10, 12))
    with pytest.raises(ValueError, match="opening"):
        layout.paired_headers(rows)


@pytest.mark.skipif(not os.getenv("M6_OPENING_ROOT"), reason="Private Direct records")
def test_two_native_orientations_and_registered_headers():
    d = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/Step_Trials/Direct"
    model = layout.compare(d)
    assert model["counts"]["FVD"] == 20
    assert len(model["diagonals"]) == 56
    assert len(model["register"]) == 100
    assert model["counts"]["SHEAR WALL"] == 170
    cases = {h["object"]: h for h in model["register"]}
    assert cases["823"]["right"] == [2530, 17080, 2531]
    assert cases["823"]["span"] == cases["835"]["span"] == ((14, 12), (16, 12))
    assert cases["573"]["span"] == cases["585"]["span"] == ((14, 6), (16, 6))
    assert cases["823"]["vy_kN"] / cases["835"]["vy_kN"] == pytest.approx(
        2.65868, rel=1e-4
    )
    assert len(model["columns"]) == 18
    assert len(model["core"]) == 11
    assert {p for p, _, _ in model["columns"] if p[1] == 6} == {
        (-6, 6),
        (0, 6),
        (24, 6),
        (30, 6),
    }
    assert ((6, 6), (6, 12), 0.6) in model["core"]
    active = layout.plan(model)
    assert active.count('class="column"') == 18
    assert active.count('class="wall"') == 11
    assert "3-BC · FVD" in active and "4-GH · BRACE" in active
    option = layout.outer_plan(model)
    assert "3-BC · BRACE" in option and "4-GH · FVD" in option
    assert option.count(" · FVD × 2") == 4
    text = layout.page(model, {})
    assert "9000012" in text and "X_Bay_Comparison.html" not in text
    assert 'href="X_Bay_Comparison.html"' in layout.page(model, {}, comparison=True)
    headers, _ = layout.hinge.inventory(d / "YX")
    for row in headers.values():
        row.pop("spandrel", None)
    relabelled = layout.compare(d, headers)
    assert len(layout.paired_headers(relabelled["register"])) == 4
    assert "W42" in layout.plan(relabelled)


def test_revision_cache_responds_to_rollback_and_incomplete_input(tmp_path):
    worker = view.RetryMonitor()
    folder = tmp_path / "XY"
    folder.mkdir()
    calls = []

    def audit(*args, **kwargs):
        calls.append(1)
        return {"events": [], "pending": len(calls) == 3}

    def read():
        return worker.audit_if_changed(folder, "XY", None, {}, audit)

    read()["pending"] = True
    assert not read()["pending"] and len(calls) == 1
    (tmp_path / "XY.err").write_text("new rejection")
    assert not read()["pending"] and len(calls) == 2
    (folder / "Rejected_Scans.jsonl.gz").write_bytes(b"partial")
    assert read()["pending"]
    assert not read()["pending"] and len(calls) == 4


def test_bad_axis_data_fail_before_render(tmp_path):
    for axis in ("XY", "YX"):
        p = tmp_path / axis / layout.MODEL
        p.parent.mkdir(parents=True)
        p.write_text(axis)
    with pytest.raises(ValueError, match="XY/YX differ"):
        layout.compare(tmp_path)
