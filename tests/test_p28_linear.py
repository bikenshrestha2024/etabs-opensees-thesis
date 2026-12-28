"""Whole-system P28 rerun contract."""

import csv
from types import SimpleNamespace

import pytest

from components.nbc105 import p28_pipeline as pipe
from components.nbc105 import p28_review as review
from components.nbc105.p25_ribs import section
from components.nbc105.p28_forces import movement
from components.nbc105.p28_linear import FOUNDATION_RECEIPT, cases_trial, revised_cages


def test_equal_area_is_not_equal_flexural_stiffness():
    a, i = section(90, 14)
    b, j = section(70, 18)
    assert a == b == 26416
    assert i > j
    assert pipe.TRIALS["R70"] == (1.0, 1.0, 70, 18)


def test_interaction_term_keeps_residual_redistribution():
    change = movement(
        {"P28": 100, "R70": 100, "Plate50": 110, "Brace50": 90, "Both50": 104}
    )
    assert change["cross_term_pct"] == pytest.approx(4)
    with pytest.raises(ValueError):
        movement({"P28": 0})


def test_limited_roof_revision():
    design = {"coupling_beams": [{"z_m": 93.5} for i in range(4)] + [{"z_m": 89.7}]}
    cages = revised_cages(design)
    assert all(r["diagonal_bars"] == [24, 20.0] for r in cages[:4])
    assert cages[4] == design["coupling_beams"][4]
    assert "diagonal_bars" not in design["coupling_beams"][0]
    with pytest.raises(ValueError):
        revised_cages({"coupling_beams": cages[:3]})


def test_queue_only_linear_and_two_sentinels(tmp_path, monkeypatch):
    monkeypatch.setattr(pipe, "schedule", lambda *_: None)
    jobs = [(str(i), []) for i in range(28)] + [("Member-review", [])]
    monkeypatch.setattr(pipe, "plan", lambda _: (tmp_path, jobs))
    items = list(pipe.queue(tmp_path))
    assert len(items) == 44
    assert {(job[-2], job[-1]) for _, _, job in items[28:]} == {
        (n, s) for n in ("M1", "M6") for s in ("ULS", "SLS")
    }
    assert all(
        job[1] == "components.nbc105.p28_interaction" for _, _, job in items[28:]
    )


def test_trial_uses_selected_baseline_and_rejects_stale_sources(tmp_path):
    case = SimpleNamespace(
        root=tmp_path / "M1", model_sha256="new", config_sha256="config"
    )
    for parent in ("matched", "interaction/R70"):
        file = tmp_path / parent / "M1_ULS/ESM" / FOUNDATION_RECEIPT
        file.parent.mkdir(parents=True)
        file.write_text('{"model_sha256":"old"}')
    with pytest.raises(ValueError, match="unmatched trial"):
        cases_trial(case, tmp_path, "R70", {}, "matched")


def test_reject_partial_member_inventory(tmp_path):
    file = tmp_path / "review/Both50/M1/Checks.csv"
    file.parent.mkdir(parents=True)
    with file.open("w") as f:
        csv.writer(f).writerow(["layout", "family"])
    with pytest.raises(ValueError, match="incomplete"):
        review.aggregate(tmp_path, tmp_path)


def test_report_rejects_changed_cage_layer(tmp_path, monkeypatch):
    import components.nbc105.p28_linear as linear

    folder = tmp_path / "P28_linear"
    for filename in (
        "Connectors/Studs.ifc",
        "Anchorage/P28_Cages.ifc",
        "Recorders/Coverage.csv",
        "Checks.csv",
        "index.html",
    ):
        p = folder / filename
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("specimen")
    (folder / "Identity.csv").write_text("layout,design\nM1,current\n")
    review.seal(folder)
    monkeypatch.setattr(review, "_matches", lambda _: True)
    monkeypatch.setattr(review, "reports_root", lambda _: tmp_path)
    monkeypatch.setattr(review, "TOGETHER", "")
    monkeypatch.setattr(
        linear, "schedule", lambda *_: (None, None, {"design": "current"})
    )
    case = SimpleNamespace(root=tmp_path / "M1")
    assert review.page(case) == folder / "index.html"
    (folder / "Anchorage/P28_Cages.ifc").write_text("altered")
    assert review.page(case) is None
