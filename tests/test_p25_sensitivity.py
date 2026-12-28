"""Sensitivity stays isolated from the 25 mm reference."""

import math

import pytest

from components.nbc105 import p25


@pytest.mark.parametrize("t", [0.02, 0.025, 0.03])
def test_rc_skin_matches_membrane_and_bending(t):
    te, ef = p25.skins(t)
    assert math.isclose(te * ef + t, 0.6)
    assert math.isclose(te**3 * ef + t**3, 0.6**3)
    assert p25.T == 0.025
    if t == p25.T:
        assert (te, ef) == (p25.TE, p25.EF)


def test_do_not_emit_unaudited_plate():
    for t in (0.0, 0.6, 0.0251, math.nan):
        with pytest.raises(ValueError):
            p25.skins(t)


def test_reject_relabelled_sensitivity():
    from components.nbc105.p25_sensitivity import identity

    plan = {"model": "base", "sensitivity_m": 0.025, "stiffness_factor": 0.5}
    stub = {
        "layout": "M1",
        "stage": "all",
        "model_sha256": "base",
        "inputs": {"plate_variant": [0.025, 0.5]},
    }
    identity("M1", "25soft", plan, stub)
    for variant in ("20", "25", "30"):
        with pytest.raises(ValueError):
            identity("M1", variant, plan, stub)
    with pytest.raises(ValueError):
        identity("M5", "25soft", plan, stub)


def test_gross_web_floor_retains_net_strength_flags():
    from components.nbc105.p25_schedule import gross_web_floor

    row = {
        "spacing_mm": 100,
        "required_mm2": 143.75,
        "provided_mm2": 149.0,
        "result": "CHECKED",
    }
    assert gross_web_floor(row)["result"] == "MESH REVIEW"
    assert gross_web_floor(row)["required_mm2"] == 150
    fail = dict(row, required_mm2=None, result="SECTION REVIEW")
    assert gross_web_floor(fail) == fail
    enough = dict(row, provided_mm2=628.0, required_mm2=200)
    assert gross_web_floor(enough) == enough


def test_public_bundle_covers_every_layout_and_keeps_methods_separate():
    from pathlib import Path

    from components.nbc105.p25_detail_report import html
    from components.nbc105.p25_h6 import _read

    review = (
        Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/R90/Standalone/Plate25"
    )
    report = html(review)
    assert report == (review / "Details/index.html").read_text(encoding="utf-8")
    assert "Proposed_Annex_B.csv" in report and "Proposed_IS.csv" in report
    assert report.count('data-model="') == 7
    assert report.count('class="focus"') == 7
    rows = _read(review / "Details/H6/Panel_actions.csv")
    assert len({(r["layout"], r["member"]) for r in rows}) == 1575
    assert all(r["release"] == "OPEN" for r in rows)
    assert all(
        r["strength"] == "Not assessed"
        for r in _read(review / "Details/Sensitivity.csv")
        if r["variant"] != "25"
    )


def test_block_changed_local_results(tmp_path):
    import json

    from components.nbc105.p25 import sha256_file
    from components.nbc105.p25_detail_report import current

    root = tmp_path / "Details"
    manifest = {}
    for name in (
        "index.html",
        "Sensitivity.csv",
        "Identity.csv",
        "H6/Buckling.csv",
        "H6/Panel_actions.csv",
        "H6/Studs.csv",
        "H6/Interaction.csv",
        "Piers/index.html",
        "Roof/index.html",
        "Roof/Link_windows.csv",
        "Roof/Hoop_sweep.csv",
    ):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
        manifest[name] = sha256_file(path)
    snapshot = tmp_path / "Snapshot.json"
    snapshot.write_text("{}")
    evidence = root / "Evidence.json"
    evidence.write_text(
        json.dumps({"files": manifest, "snapshot": sha256_file(snapshot)})
    )
    assert current(tmp_path) == root / "index.html"
    (root / "H6/Studs.csv").write_text("stale")
    assert current(tmp_path) is None
    (root / "H6/Studs.csv").write_text("H6/Studs.csv")
    snapshot.write_text("changed")
    assert current(tmp_path) is None
