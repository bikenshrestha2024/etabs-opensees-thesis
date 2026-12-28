"""Fixed section design sensitivities. [REF docs/source/components/nbc105/r90_fixed_detail.py.md]"""

from types import SimpleNamespace

import numpy as np
import pytest

from components.nbc105 import r90_fixed_detail as detail


def test_fixed_shear_does_not_clear_overstress_by_changing_reinforcement():
    item = {
        "V_kN": 3774,
        "d_mm": 1243,
        "any_combination_limit_MPa": 2,
        "kind": "COUPLING_BEAM",
        "member": "B",
        "method": "MRSM",
        "state": "ULS",
    }
    row = detail.shear_bound(item, 600, 1500, 1100)
    assert row["gross_lower_bound"] == pytest.approx(3774 / 1800)
    assert row["trial_use"] > row["original_use"] > 1
    assert row["min_drop_pct"] == pytest.approx(100 * (1 - 1800 / 3774))
    assert row["depth_needed_mm"] == pytest.approx(3145)
    assert row["classification"] == "ABOVE GROSS BOUND"
    with pytest.raises(ValueError):
        detail.shear_bound(item, 600, 1500, 1501)


def test_opening_schedule_separates_face_and_diagonal_steel():
    b = {
        "beam": "B",
        "opening_m": [8, 10],
        "depth_m": 1.5,
        "span_m": 2,
        "thickness_m": 0.6,
        "fck_MPa": 45,
        "design_shear_kN": 2933,
        "N_kN": 2324,
        "wall_bar_face_mm": 92,
        "seat_lengths_mm": [2000, 2000],
        "z_m": 2.3,
    }
    trim = {"vertical_each_jamb_mm2": 9818, "horizontal_each_edge_mm2": 5969}
    item = detail.schedule(b, trim, 10800)
    revised = detail.schedule(b, dict(trim, horizontal_each_edge_mm2=7226), 10800)
    assert (revised["face_layers"], revised["bars_per_layer"], revised["bar_mm"]) == (2, 5, 32)
    assert revised["face_provided_mm2"] >= 7226
    assert revised["diagonal_d_mm"] < item["diagonal_d_mm"]
    assert revised["diagonal_clear_mm"] >= 32 and revised["diagonal_use"] <= 1
    assert item["jamb_provided_mm2"] >= 9818
    assert 5969 <= item["face_provided_mm2"] <= 10800
    assert item["diagonal_use"] <= 1
    assert item["face_clear_mm"] >= 36
    assert item["diagonal_clear_mm"] >= 36
    assert item["sill"] == "BASE"
    assert item["status"] == "PROPOSAL"
    assert detail.schedule(b, trim, 5000)["status"] == "REVIEW"
    assert (
        detail.schedule(dict(b, seat_lengths_mm=[900, 2000]), trim, 10800)["status"]
        == "REVIEW"
    )


def test_short_pier_cannot_be_passed_by_whole_line():
    w = {"length_mm": 2000, "thickness_mm": 600, "wall_length_mm": 12000, "pier": "P"}
    row = detail.pier_geometry(w)
    assert row["line_ratio"] == 20
    assert row["local_ratio"] == pytest.approx(10 / 3)
    assert row["length_deficit_mm"] == 400
    assert row["local_screen"] == "SHORT"
    assert detail.pier_geometry(dict(w, length_mm=2400))["local_screen"] == "WITHIN"


@pytest.mark.parametrize("db, margin", [(32, 283), (36, 75), (40, -132)])
def test_straight_bar_seat(db, margin):
    available = 2000 - 40 - 16 - db / 2
    assert available - np.ceil(detail.yielding_length_mm(45, 500, db)) == margin


def test_one_cage_for_both_layouts_and_methods(monkeypatch):
    bank = {
        ("COLUMN", "10"): {
            ("M3", "ESM"): [np.ones((2, 3))],
            ("M5", "MRSM"): [np.ones((1, 3))],
        }
    }
    saved = [
        {
            "layout": n,
            "method": m,
            "family": "COLUMN",
            "member": "10",
            "result": "FLAG",
            "interaction": 1.3,
        }
        for n, m in bank["COLUMN", "10"]
    ]
    design = {"beams": [], "columns": [{"column": "10"}]}
    menu = [
        (90, "ESM only", 40, np.array([0.9, 0.9, 1.2])),
        (95, "MRSM only", 40, np.array([0.9, 1.1, 0.9])),
        (99, "both", 40, np.array([1.0, 0.9, 0.9])),
    ]
    monkeypatch.setattr(detail, "candidates", lambda *args: menu)
    trial = list(detail.common_trial(bank, design, saved, None))
    assert [r["trial"] for r in trial] == ["both", "both"]
    menu.pop()
    trial = list(detail.common_trial(bank, design, saved, None))
    assert [r["trial_screen"] for r in trial] == ["FLAG", "WITHIN"]
    with pytest.raises(ValueError, match="Unmatched"):
        list(detail.common_trial(bank, design, saved[:1], None))


def test_summary_rejects_missing_shear_evidence():
    with pytest.raises(ValueError, match="Incomplete IS"):
        list(detail.outcome_rows({"Trial": [], "Annex_B": [], "IS_bounds": []}))


def test_studio_snapshot_rejects_edits(tmp_path, monkeypatch):
    from components.model.outrigger_layout import LOADS
    from components.shared.file_hashing import sha256_file
    from components.validation import report_folder

    monkeypatch.setattr(report_folder, "reports_root", lambda root: tmp_path)
    bars = tmp_path / "bars.json"
    bars.write_text("{}")
    monkeypatch.setattr(detail.rd, "latest_design", lambda *args: bars)
    case = SimpleNamespace(root=tmp_path / "M2", model_sha256="m", config_sha256="c")
    loads = case.root / LOADS
    loads.parent.mkdir(parents=True)
    loads.write_text("example")
    out = tmp_path / report_folder.TOGETHER / "Member_review" / "1"
    out.mkdir(parents=True)
    assert detail.snapshot(case) is None
    for name in (
        "Members.html",
        "Outcome.csv",
        "Schedule.csv",
        "Piers.csv",
        "Short_piers.csv",
        "Trial.csv",
        "IS_bounds.csv",
        "Bar_options.csv",
        "Followup.csv",
        "Equilibrium.csv",
        "Beam_detail.csv",
        "Column_detail.csv",
        "Beam_ends.csv",
        "Opening_paths.csv",
        "Joint_detail.csv",
    ):
        (out / name).write_text("example")
    detail.seal(
        out,
        {
            f"M{i}": {
                "model": "m",
                "config": "c",
                "loads": sha256_file(loads),
                "bars": sha256_file(bars),
            }
            for i in range(7)
        },
    )
    assert detail.snapshot(case)["page"] == str(out / "Members.html")
    loads.write_text("changed")
    assert detail.snapshot(case) is None
    loads.write_text("example")
    (out / "Schedule.csv").write_text("changed")
    assert detail.snapshot(case) is None
