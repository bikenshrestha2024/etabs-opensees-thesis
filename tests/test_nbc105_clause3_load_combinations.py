"""Printed NBC 105:2025 Clause 3 seismic load-combination coefficient cases."""
import unittest
from components.nbc105.clause_03_scope_of_analysis import (
    load_combination_coefficients,vertical_seismic_combination)

class Clause3Combinations(unittest.TestCase):
    def test_parallel_uls_uses_occupancy_live_fraction_and_both_signs(self):
        rows=load_combination_coefficients(system="parallel",method="LSM",occupancy="other")
        self.assertEqual(next(r for r in rows if r["name"]=="ULS_GRAVITY")["DL"],1.2)
        self.assertEqual(next(r for r in rows if r["name"]=="ULS_E_X_POS")["Ex"],1.0)
        self.assertEqual(next(r for r in rows if r["name"]=="ULS_E_X_POS")["LL"],.3)
        self.assertEqual(next(r for r in rows if r["name"]=="ULS_STABILITY_X_NEG")["DL"],.9)
        self.assertEqual(len([r for r in rows if "ULS_E_" in r["name"]]),4)
    def test_nonparallel_has_exact_thirty_percent_orthogonal(self):
        rows=load_combination_coefficients(system="nonparallel",method="LSM",occupancy="storage")
        case=next(r for r in rows if r["name"]=="ULS_E_XPOS_YPOS")
        self.assertEqual((case["DL"],case["LL"],case["Ex"],case["Ey"]),(1.,.6,1.,.3))
        case=next(r for r in rows if r["name"]=="ULS_E_YPOS_XNEG")
        self.assertEqual((case["Ex"],case["Ey"]),(-.3,1.))
    def test_wsm_and_vertical(self):
        rows=load_combination_coefficients(system="parallel",method="WSM",occupancy="other")
        x=next(r for r in rows if r["name"]=="WSM_E_X_NEG")
        self.assertEqual((x["DL"],x["LL"],x["Ex"]),(1.,.3,-.7))
        v=vertical_seismic_combination(z=.35,occupancy="other",earthquake_sign=-1)
        self.assertAlmostEqual(v["DL"],1.1+(2./3.)*.35)
        self.assertEqual((v["LL"],v["E"]),(.3,-1.))


def test_schedule_binds_raw_patterns_by_purpose_and_keeps_code_branches_distinct(tmp_path):
    import csv
    import json

    from components.nbc105.linear_combination_schedule import build_schedule, write_schedule

    loads = {name: {"3": [0, 0, -10, 0, 0, 0]} for name in
             ("Self Weight", "Floor Finish", "Storage Live", "Live", "Roof Live", "Snow 1")}
    config = {"nbc105_linear_combinations": {
        "system": "nonparallel", "additional_load_patterns": {"Snow 1": "snow"},
        "vertical_applicable": True, "zoning_factor": .35,
    }}
    rows = build_schedule({"unfactored_patterns": loads}, config)
    assert len({row["case"] for row in rows}) == len(rows)
    gravity = next(row for row in rows if row["case"] == "ULS_GRAVITY")
    assert gravity["load_pattern_factors"] == {
        "Self Weight": 1.2, "Floor Finish": 1.2, "Storage Live": 1.5, "Live": 1.5, "Roof Live": 1.5}
    snow = next(row for row in rows if row["case"] == "ULS_GRAVITY_SNOW")
    assert snow["load_pattern_factors"]["Snow 1"] == 1.2
    assert snow["load_pattern_factors"]["Storage Live"] == .5
    assert snow["load_pattern_factors"]["Roof Live"] == .5  # gravity rows keep roof live
    assert snow["status"] == "STATIC_LOADS_BOUND"
    assert next(row for row in rows if row["case"] == "ULS_GRAVITY_EARTH")["status"] == "CONDITIONAL_SOURCE_LOAD"

    for method in ("ESM", "MRSM"):
        strength = [row for row in rows if row["method"] == method and row["state"] == "ULS"]
        signed = [row for row in strength if "_E_" in row["case"]]
        assert len(signed) == 32
        assert {(r["Ex_factor"], r["Ey_factor"]) for r in signed} == {
            (sx * x, sy * y) for x, y in ((1, .3), (.3, 1)) for sx in (-1, 1) for sy in (-1, 1)}
        assert all(r["load_pattern_factors"]["Storage Live"] == .6 for r in signed)
        assert all(r["load_pattern_factors"]["Live"] == .3 for r in signed)
        # Project decision 2026-12-19 (OPEN_N1 closed): roof live is not taken with E.
        assert all("Roof Live" not in r["load_pattern_factors"] for r in strength if r["case"] not in (
            "ULS_GRAVITY", "ULS_GRAVITY_SNOW", "ULS_GRAVITY_LIQUID", "ULS_GRAVITY_EARTH"))
        assert all(r["status"] == "REQUIRES_RESPONSE_BASIS" for r in signed)
        selected = next(r for r in signed if r["Ex_factor"] == -1 and r["Ey_factor"] == .3
                        and r["X_eccentricity"] == r["Y_eccentricity"] == "Eplus")
        assert selected["X_response_case"] == ("ULS_X-_E+" if method == "ESM" else "X_Eplus")
        assert next(r for r in strength if "STABILITY" in r["case"])["load_pattern_factors"] == {
            "Self Weight": .9, "Floor Finish": .9}
        vertical = next(r for r in strength if r["case"].endswith("VERTICAL_POS"))
        assert vertical["status"] == "REQUIRES_VERTICAL_RESPONSE"
        assert vertical["load_pattern_factors"]["Self Weight"] == 1.1 + 2 * .35 / 3
        assert "Roof Live" not in vertical["load_pattern_factors"]
        assert vertical["load_pattern_factors"]["Live"] == .3

    output = write_schedule(tmp_path, rows)
    with output.open(encoding="utf-8-sig", newline="") as stream:
        saved = next(csv.DictReader(stream))
    assert saved["case"] == "ULS_GRAVITY"
    assert json.loads(saved["load_pattern_factors"]) == gravity["load_pattern_factors"]


def test_schedule_leaves_unconfirmed_orientation_and_unknown_loads_for_review():
    from components.nbc105.linear_combination_schedule import build_schedule

    loads = {"Dead": {"1": [0, 0, -10, 0, 0, 0]}}
    rows = build_schedule({"unfactored_patterns": loads}, {}, method="MRSM", state="SLS")
    assert {r["system"] for r in rows} == {"parallel", "nonparallel"}
    assert {r["response_basis"] for r in rows} == {"Directional CQC peak"}
    assert all(r["status"] == "REVIEW_LATERAL_SYSTEM" for r in rows)
    assert all(r["state"] == "SLS" for r in rows)

    loads["Mystery load"] = {"1": [0, 0, -1, 0, 0, 0]}
    rows = build_schedule({"unfactored_patterns": loads}, {}, method="ESM", state="ULS")
    assert all(r["status"] == "REVIEW_SOURCE_PATTERNS" for r in rows)


def test_schedule_screens_orthogonal_geometry_without_overriding_reviewed_orientation():
    from components.nbc105.linear_combination_schedule import build_schedule

    model = {"nodes": {"1": [0, 0, 0], "2": [4, 0, 3], "3": [0, 4, 3]},
             "frames": [{"nodes": [1, 2], "category": "BRACE"}, {"nodes": [1, 3], "category": "BRACE"}],
             "unfactored_patterns": {"Dead": {"1": [0, 0, -10, 0, 0, 0]}}}
    rows = build_schedule(model, {}, method="ESM", state="SLS")
    assert {r["system"] for r in rows} == {"parallel"}
    assert all(r["system_basis"].startswith("X/Y") for r in rows)
    rows = build_schedule(model, {"nbc105_linear_combinations": {"system": "nonparallel"}},
                          method="ESM", state="SLS")
    assert {r["system"] for r in rows} == {"nonparallel"}
    model["nodes"]["2"][1] = 1
    rows = build_schedule(model, {}, method="ESM", state="SLS")
    assert {r["status"] for r in rows} == {"REVIEW_LATERAL_SYSTEM"}


def test_solved_combinations_use_signed_esm_and_separately_combined_mrsm_resultants():
    import numpy as np

    from components.nbc105.linear_foundation_combinations import _case_reactions

    locations = np.array([[0., 0., 0.], [0., 1., 0.]])
    gravity = np.zeros((2, 6))
    signed = gravity.copy()
    signed[:, 0] = 3., -5.
    row = {"method": "ESM", "Ex_factor": -1., "Ey_factor": 0.,
           "X_eccentricity": "Eplus", "Y_eccentricity": ""}
    reactions, total = _case_reactions(row, gravity, {("X", "Eplus"): (signed, {})}, {}, locations)
    np.testing.assert_array_equal(reactions[:, 0], [-3., 5.])
    np.testing.assert_array_equal(total, [2., 0., 0., 0., 0., -5.])

    row["method"] = "MRSM"
    modal_resultant = np.array([2., 0., 0., 0., 0., 5.])
    reactions, total = _case_reactions(
        row, gravity, {}, {("X", "Eplus"): (abs(signed), modal_resultant)}, locations,
    )
    np.testing.assert_array_equal(reactions[:, 0], [-3., -5.])
    np.testing.assert_array_equal(total, -modal_resultant)
def test_native_member_cut_signs_and_cqc_scope():
    import numpy as np

    from components.nbc105.linear_foundation_combinations import _member_rows

    frame = dict(object="F1", category="BEAM", start=1., end=2., properties={"section": "RC"})
    actions = np.array([[-30., -5., 7., 0., -11., 20., 30., 5., -7., 0., 11., -20.]])
    before, after = _member_rows("signed", [(1, frame)], actions)
    assert (before["P_kN"], after["P_kN"]) == (30., 30.)
    assert (before["Vy_kN"], before["Vz_kN"], before["My_kNm"], before["Mz_kNm"]) == (5., -7., 11., -20.)
    assert (before["station_m"], after["station_m"]) == (1., 2.)
    before, after = _member_rows("envelope", [(1, frame)], actions, np.ones_like(actions))
    assert (before["P_kN"], after["P_kN"]) == (31., 31.)
    assert before["scope"] == "CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT"
