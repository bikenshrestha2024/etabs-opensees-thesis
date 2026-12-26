"""Independent hand checks on the fixed-opening steel-core sensitivity only."""
import csv

import pytest

from components.model import p25_boundary as model
from components.nbc105 import p25_joints as joints


def test_sections_centreline_stiffness_and_clear_shear_spans():
    rows = joints.stiffness()
    assert max(r["Ic_min_mm4"] for r in rows) == pytest.approx(0.0031*25*1900**4/1700)
    assert max(r["Ib_end_min_mm4"] for r in rows) == 775_000_000
    assert all(r["Ic_use"] < 1 and r["Ib_end_use"] < 1 for r in rows)
    assert {r["Lcf_mm"] for r in rows} == {1250, 1550}
    assert all(r["Ic_unrestrained_3800_use"] > 1 for r in rows)


def test_web_shear_separates_single_and_additive_panel_cases():
    rows = joints.shear()
    assert len(rows) == 12
    index = {(r["trial"], r["axis"], r["panels_added"]): r for r in rows}
    assert index["initial", "X", 0]["E1_1_kN"] == pytest.approx(3150.0777)
    assert index["initial", "Y", 0]["use"] > 1
    one = index["revised", "X", 1]
    assert one["total_kN"] == pytest.approx(3764.2902528 + 2964.84375)
    assert one["web_kN"] == pytest.approx(7824.6)
    assert one["use"] < 1
    for axis in ("X", "Y"):
        assert index["revised", axis, 2]["use"] > 1
        assert index["revised", axis, 2]["total_kN"] == pytest.approx(
            2*index["revised", axis, 1]["total_kN"] - index["revised", axis, 0]["total_kN"]
        )


def test_slenderness_and_joint_projection():
    sections = {r["section"]: r for r in joints.slenderness()}
    assert sections["RAIL"]["flange_ratio"] == pytest.approx(120/22)
    assert sections["BOX"]["web_ratio"] == 370/40
    assert sections["JAMB"]["web_ratio"] == 370/25
    rows = [r for r in joints.moment_ratios()
            if r["axis"] == "Y" and r["section"] == "JAMB"
            and r["zone"] == "interior" and r["panels_added"] == 1]
    a, b = [next(r for r in rows if r["P_over_Py"] == f) for f in (0, 0.3)]
    assert a["HBE_count"] == 2 and a["VBE_count"] == 2
    assert a["joint_count"] == 6*(len(model.LEVELS)-2)
    assert a["sum_Mpc_kNm"] == pytest.approx(2*2218.910625)
    assert a["sum_Mbe_kNm"] == pytest.approx(2*(2352.681408+0.225*(3035.7179458064516+3676.40625)))
    assert a["ratio"] < 1
    assert b["ratio"] == pytest.approx(0.7*a["ratio"])
    assert a["basis"] == "ADDITIVE_SENSITIVITY"
    base = next(r for r in joints.moment_ratios() if r["axis"] == "Y"
                and r["section"] == "JAMB" and r["zone"] == "interior"
                and r["basis"] == "WEB_EXCLUDED_PROXY" and r["P_over_Py"] == 0)
    assert base["ratio"] == pytest.approx(0.73093438)
    assert base["panels_added"] == 0


def test_data_coverage_and_repeat(tmp_path):
    joints.write(tmp_path)
    first = {f.name: f.read_bytes() for f in tmp_path.glob("*.csv")}
    assert set(first) == {"Slenderness.csv", "Stiffness.csv", "Shear.csv", "MomentRatio.csv",
                          "VBE_Sensitivity.csv", "PanelZone.csv"}
    with (tmp_path / "MomentRatio.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert {r["design_status"] for r in rows} == {"OPEN"}
    selected = [r for r in rows if float(r["P_over_Py"]) == 0 and int(r["panels_added"]) == 1]
    assert sum(int(r["joint_count"])*int(r["HBE_count"]) for r in selected) == (
        2*len(list(model.runs()))*len(model.LEVELS)
    )
    joints.write(tmp_path)
    assert first == {f.name: f.read_bytes() for f in tmp_path.glob("*.csv")}


def test_alternatives_are_isolated_and_cannot_close_all_joint_checks():
    retained = dict(model.SECTIONS)
    schedules = joints.vbe_sensitivity()
    minimum = {r["section"]: r for r in schedules if r["variant"] == "least_area"}
    assert minimum["BOX"]["web_mm"] == minimum["BOX"]["flange_mm"] == 60
    assert (minimum["JAMB"]["web_mm"], minimum["JAMB"]["flange_mm"]) == (45, 100)
    assert all(1 < r["interior_ratio_30pct"] < 1.05 for r in minimum.values())
    assert all(r["end_ratio_30pct"] < 1 and r["design_status"] == "OPEN"
               for r in schedules)
    assert retained == model.SECTIONS


def test_j10_bounds_and_g2_coefficient():
    assert all(r["Cv1"] == 1 for r in joints.shear())
    assert joints.shear()[0]["kv"] == 5.34
    rows = joints.panel_zones()
    assert {r["section"] for r in rows} == {"JAMB"}
    top = next(r for r in rows if r["variant"] == "least_area" and r["axis"] == "Y"
               and r["P_over_Py"] == 0 and r["zone"] == "top")
    assert top["strength_kN"] == pytest.approx(0.6*345*450*45/1e3)
    assert top["proxy_kN"] == pytest.approx(2*2352.681408/0.398)
    assert top["use"] > 1
    half = next(r for r in rows if r["variant"] == "least_area" and r["axis"] == "Y"
                and r["P_over_Py"] == 0.5 and r["zone"] == "top")
    assert half["strength_kN"] == pytest.approx(0.9*top["strength_kN"])
    assert top["per_doubler_mm"] == 45
    assert top["extension_possible"] is False
