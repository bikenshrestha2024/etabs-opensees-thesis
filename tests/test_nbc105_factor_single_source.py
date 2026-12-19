"""Phase 2: every printed NBC 105:2025 factor has one definition.

[REF engineering/registry/CODE_VALUE_LOCATORS.csv; NBC 105:2025 §3.4 Table 3-1
 and §3.6.1 Eq. 3.6(1) (printed p. 19), §3.6 lambda, S multipliers and §3.6.2
 (printed p. 20), §5.2 Table 5-1
 (printed p. 30); IS 16700:2023 §7.2(d) (printed p. 7)]

The values below come from the locator registry (the printed page), never
retyped here, so a wrong constant and a wrong registry row cannot agree by
accident: both are compared with each other and every derived copy is compared
with the constant by identity of value.
"""
from __future__ import annotations

import csv
import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def printed():
    with open(ROOT / "engineering/registry/CODE_VALUE_LOCATORS.csv", newline="", encoding="utf-8") as fh:
        return {r["value_id"]: float(r["encoded_value"]) for r in csv.DictReader(fh)
                if r["encoded_value"].replace(".", "", 1).lstrip("-").isdigit()}


def test_single_source_equals_the_printed_registry(printed):
    from components.nbc105 import constants as c
    assert c.NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS == {
        "dead": printed["NBC-5.2-DEAD"], "storage_live": printed["NBC-5.2-T5.1-STORAGE"],
        "other_live": printed["NBC-5.2-T5.1-OTHER"], "roof_live": printed["NBC-5.2-T5.1-ROOF"]}
    assert c.NBC105_3_6_LAMBDA == {"storage": printed["NBC-3.6-LAMBDA-STORAGE"],
                                   "other": printed["NBC-3.6-LAMBDA-OTHER"]}
    assert c.NBC105_3_6_2_ORTHOGONAL_FRACTION == printed["NBC-3.6.2-ORTHO-FRACTION"]
    ids = {"beam": "BEAM", "column": "COLUMNS", "wall_cracked": "WALL-CRACKED",
           "wall_uncracked": "WALL-UNCRACKED", "masonry_wall": "MASONRY-WALL", "flat_slab": "FLAT-SLAB"}
    assert c.NBC105_TABLE_3_1_FLEXURAL == {
        k: (printed[f"NBC-T3.1-{v}-ULT"], printed[f"NBC-T3.1-{v}-SERV"]) for k, v in ids.items()}


def test_constants_module_stays_a_leaf():
    import ast
    tree = ast.parse((ROOT / "components/nbc105/constants.py").read_text(encoding="utf-8"))
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert all(isinstance(n, ast.ImportFrom) and n.module == "__future__" for n in imports)


def test_seismic_weight_copies_equal_the_single_source():
    from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as t
    from components.model import load_accounting, load_case_purpose
    from components.nbc105 import clause_05_dynamic_characteristics as c5
    assert load_case_purpose.SEISMIC_FACTORS == {k.upper(): v for k, v in t.items()}
    assert load_accounting.SEISMIC_MASS_FACTOR == t
    assert c5.LIVE_LOAD_FACTORS == {"storage": t["storage_live"], "other": t["other_live"], "roof": t["roof_live"]}
    for name in ("code_basis", "legacy_code_basis"):
        mod = importlib.import_module(f"components.equivalent_static.{name}")
        assert mod.NBC105_ESM_TABLE5_1_FACTORS == t
        src = mod.EARTHQUAKE_MASS_SOURCE
        assert (src["dead_load_factor"], src["storage_live_factor"], src["other_live_factor"],
                src["roof_live_factor"]) == (t["dead"], t["storage_live"], t["other_live"], t["roof_live"])
        assert src["include_roof_live"] is False


def test_full_gravity_is_not_derived_from_seismic_weight():
    """Contract B1: 1.0D + 1.0L stays separate; seismic fractions never reach it."""
    from components.model.load_case_purpose import GRAVITY_ONLY_FACTORS, SEISMIC_FACTORS
    assert set(GRAVITY_ONLY_FACTORS.values()) == {1.0}
    assert GRAVITY_ONLY_FACTORS is not SEISMIC_FACTORS and GRAVITY_ONLY_FACTORS != SEISMIC_FACTORS


def test_lambda_and_table_3_1_copies_equal_the_single_source():
    from components.nbc105.constants import (NBC105_3_6_2_ORTHOGONAL_FRACTION, NBC105_3_6_LAMBDA,
                                             NBC105_TABLE_3_1_FLEXURAL)
    from components.model import analysis_basis, load_accounting
    from components.nbc105 import clause_03_scope_of_analysis as c3
    assert load_accounting.LIVE_LOAD_COMBINATION_FACTOR == NBC105_3_6_LAMBDA
    assert c3.LIVE_COMBINATION_FACTORS == NBC105_3_6_LAMBDA
    assert sorted(c3.CRACKED_FLEXURAL_FACTORS.values()) == sorted(NBC105_TABLE_3_1_FLEXURAL.values())
    for key, (uls, sls) in NBC105_TABLE_3_1_FLEXURAL.items():
        assert analysis_basis.NBC105_FLEXURAL_MODIFIERS[key] == {"ULS": uls, "SLS": sls}
    assert analysis_basis.NBC105_FLEXURAL_MODIFIERS["steel"] == {"ULS": 1.0, "SLS": 1.0}
    for name in ("code_basis", "legacy_code_basis"):
        mod = importlib.import_module(f"components.equivalent_static.{name}")
        assert mod.LIVE_LOAD_FACTORS == {"storage_facilities": NBC105_3_6_LAMBDA["storage"],
                                         "other_occupancy": NBC105_3_6_LAMBDA["other"]}
        assert mod.NBC105_LOAD_FACTORS["lambda_storage"] == NBC105_3_6_LAMBDA["storage"]
        assert mod.NBC105_LOAD_FACTORS["lambda_other"] == NBC105_3_6_LAMBDA["other"]
        assert mod.NBC105_LOAD_FACTORS["nonparallel_orthogonal_factor"] == NBC105_3_6_2_ORTHOGONAL_FRACTION
        for key, (uls, sls) in NBC105_TABLE_3_1_FLEXURAL.items():
            assert mod.CRACKED_STIFFNESS_MODIFIERS[key] == {"ultimate": uls, "serviceability": sls}
        assert mod.CRACKED_STIFFNESS_MODIFIERS["beam_compatibility_torsion"] == 0.10


def test_is16700_initial_pdelta_cases_use_the_one_definition(printed):
    from components.model.analysis_basis import IS16700_INITIAL_PDELTA_FACTORS as f, initial_pdelta_combinations
    assert f == {"DL": printed["IS-7.2d-DL"], "IL": printed["IS-7.2d-IL"], "EL_or_WL": printed["IS-7.2d-EL"]}
    cases = initial_pdelta_combinations("WL", ("X",))
    assert cases["PD_INIT_WL_X_PLUS"] == {"DL": 1.2, "IL": 0.5, "WL": 1.5, "direction": "X"}
    assert cases["PD_INIT_WL_X_MINUS"]["WL"] == -1.5


def test_esm_seismic_weight_uses_table_5_1():
    from components.equivalent_static import code_basis
    rows = [{"height_m": 3.0, "dead_load_kN": 1000.0, "storage_live_load_kN": 200.0, "other_live_load_kN": 300.0},
            {"height_m": 6.0, "dead_load_kN": 900.0, "storage_live_load_kN": 100.0, "other_live_load_kN": 250.0}]
    r = code_basis.calculate_esm(rows, period_s=0.5, soil_type="C", zoning_factor_z=0.35,
                                 importance_factor_i=1.0, diagnostic_reference=True)
    # 1000 + 0.6*200 + 0.3*300 = 1210; 900 + 0.6*100 + 0.3*250 = 1035 (Table 5-1, printed p. 30)
    assert [s["seismic_weight_kN"] for s in r["stories"]] == pytest.approx([1210.0, 1035.0], abs=1e-9)


def test_repository_has_no_independent_factor_literal_left():
    """Regression gate: a re-typed 0.6/0.3 map or ``0.6*storage`` in active code fails here."""
    from tools.audit_load_purpose_firewall import run_audit
    s = run_audit(ROOT)["summary"]
    assert s["active_independent_literals"] == 0
    assert s["duplicate_families"] == 0
    assert s["mismatches_active"] == 0


def test_inline_arithmetic_copy_is_detected(printed):
    from tools.audit_load_purpose_firewall import evaluate_factor, scan_source
    found = scan_source("components/x.py", "w = dl + 0.60*storage + 0.30*float(r['other_live_load_kN'])\n")["factors"]
    assert sorted(next(iter(f["values"])) for f in found) == ["OTHER", "STORAGE"]
    bad = scan_source("components/x.py", "w = dl + 0.3*storage_live\n")["factors"][0]
    assert evaluate_factor({**bad, "scope": "ACTIVE"}, printed, False)["status"] == "REVIEW_INLINE_VALUE"
    assert scan_source("components/x.py", "a = 0.6 * fc * length  # concrete, not live load\n")["factors"] == []


def test_parity_tool_passes_every_copy_and_catches_a_wrong_one(monkeypatch):
    from tools import factor_single_source_parity as tool
    rows = tool.parity_rows(ROOT)
    assert len(rows) > 100 and {r["status"] for r in rows} == {"PASS"}
    from components.model import load_accounting
    monkeypatch.setitem(load_accounting.SEISMIC_MASS_FACTOR, "other_live", 0.25)
    bad = [r for r in tool.parity_rows(ROOT) if r["status"] == "FAIL"]
    assert [(r["attribute"], r["locator_id"]) for r in bad] == [("SEISMIC_MASS_FACTOR.other_live", "NBC-5.2-T5.1-OTHER")]


# ---- §3.6.1 combination coefficients and S multipliers (consolidated 2026-12-19) ----

def test_combination_constants_equal_the_printed_registry(printed):
    from components.nbc105.constants import NBC105_3_6_1_COMBINATIONS as c, NBC105_3_6_1_S_MULTIPLIERS as s
    assert c == {"gravity": {"DL": printed["NBC-3.6.1-C1-DL"], "LL": printed["NBC-3.6.1-C1-LL"]},
                 "gravity_with_S": {"DL": printed["NBC-3.6.1-C2-DL"], "LL": printed["NBC-3.6.1-C2-LL"],
                                    "S": printed["NBC-3.6.1-C2-S"]},
                 "seismic": {"DL": printed["NBC-3.6.1-C3-DL"], "E": printed["NBC-3.6.1-C3-E"]},
                 "overturning": {"DL": printed["NBC-3.6.1-C4-DL"], "E": printed["NBC-3.6.1-C4-E"]}}
    assert s == {"snow": printed["NBC-3.6.1-S-SNOW"], "static_liquid": printed["NBC-3.6.1-S-LIQUID"],
                 "earth_pressure": printed["NBC-3.6.1-S-EARTH"]}


def test_combination_copies_equal_the_single_source():
    from components.nbc105.constants import NBC105_3_6_1_COMBINATIONS as c, NBC105_3_6_1_S_MULTIPLIERS as s
    from components.model import load_accounting as la
    combos = la.NBC105_COMBINATIONS
    assert {k: combos["gravity_strength"][k] for k in ("DL", "LL")} == c["gravity"]
    assert {k: combos["gravity_plus_snow_liquid_earth"][k] for k in ("DL", "LL", "S")} == c["gravity_with_S"]
    assert (combos["seismic_plus"]["DL"], combos["seismic_plus"]["E"], combos["seismic_minus"]["E"]) == (
        c["seismic"]["DL"], c["seismic"]["E"], -c["seismic"]["E"])
    assert (combos["seismic_overturning_plus"]["DL"], combos["seismic_overturning_minus"]["E"]) == (
        c["overturning"]["DL"], -c["overturning"]["E"])
    r = la.factored_component_loads(100.0, 10.0, occupancy="storage", earthquake=5.0)
    assert r["NBC105_strength_gravity"] == pytest.approx(1.2 * 100 + 1.5 * 10)  # printed p. 19
    assert r["NBC105_seismic_overturning_minus"] == pytest.approx(0.9 * 100 - 5)
    for name in ("code_basis", "legacy_code_basis"):
        f = importlib.import_module(f"components.equivalent_static.{name}").NBC105_LOAD_FACTORS
        assert f["strength_gravity"] == c["gravity"] and f["seismic_overturning"] == c["overturning"]
        assert f["strength_with_S"] == {"DL": c["gravity_with_S"]["DL"], "LL": c["gravity_with_S"]["LL"]}
        assert f["seismic"] == {"DL": c["seismic"]["DL"], "LL": "lambda", "E": c["seismic"]["E"]}
        assert (f["S_snow_or_static_liquid"], f["S_earth_pressure"]) == (s["snow"], s["earth_pressure"])
    assert s["snow"] == s["static_liquid"]  # one ESM key carries both


def test_combination_expression_labels_match_their_numbers():
    """The label strings in load_accounting stay readable text; their numbers must agree."""
    import re
    from components.model.load_accounting import NBC105_COMBINATIONS
    for name, row in NBC105_COMBINATIONS.items():
        if not isinstance(row, dict):
            continue
        for coef, sym in re.findall(r"(\d+\.\d+)\s*(DL|LL)", row["expression"]):
            assert row[sym] == float(coef), (name, sym)
        if re.match(r"^DL\b", row["expression"]):
            assert row["DL"] == 1.0, name


def test_clause3_and_design_check_combinations_carry_the_printed_coefficients():
    from components.nbc105 import clause_03_scope_of_analysis as c3
    from components.validation import design_checks as dc
    rows = {r["name"]: r for r in c3.load_combination_coefficients(system="parallel", method="LSM",
                                                                    occupancy="other", additional_kind="earth pressure")}
    assert (rows["ULS_GRAVITY"]["DL"], rows["ULS_GRAVITY"]["LL"]) == (1.2, 1.5)
    assert (rows["ULS_GRAVITY_ADDITIONAL"]["DL"], rows["ULS_GRAVITY_ADDITIONAL"]["LL"],
            rows["ULS_GRAVITY_ADDITIONAL"]["S"]) == (1.2, 0.5, 1.5)
    assert (rows["ULS_E_X_POS"]["DL"], rows["ULS_E_X_POS"]["LL"], rows["ULS_STABILITY_Y_NEG"]["DL"]) == (1.0, 0.3, 0.9)
    wsm = {r["name"]: r for r in c3.load_combination_coefficients(system="parallel", method="WSM",
                                                                   occupancy="other", additional_kind="snow")}
    assert wsm["WSM_GRAVITY_ADDITIONAL"]["S"] == 1.0  # §3.7 WSM keeps S at 1.0
    cases = {c["case"]: c["factors"] for c in dc.combinations(storage=True)}
    assert cases["ULS_GRAVITY"] == {"DL": 1.2, "LL": 1.5}
    assert cases["ULS_EARTH"] == {"DL": 1.2, "LL": 0.5, "EARTH": 1.5}
    assert cases["SLS_SNOW"]["SNOW"] == 1.2
    uplift = [f for k, f in cases.items() if k.startswith("ULS_UPLIFT")]
    assert uplift and all(f["DL"] == 0.9 for f in uplift)


def test_is16700_pdelta_pattern_maps_use_the_one_definition():
    from components.model.analysis_basis import IS16700_INITIAL_PDELTA_FACTORS as f
    from components.validation import eq_pdelta_case_contract as ec
    assert set(ec.INITIAL_POSITIVE.values()) == {f["DL"], f["IL"]} and ec.INITIAL_POSITIVE["Live"] == f["IL"]
    assert ec.POSITIVE_EARTHQUAKE == f["EL_or_WL"]
    assert ec.initial_pattern_factors("Y", -1)["EQY"] == -1.5
    from components.model import eq_pdelta_initial_tangent as et
    assert {k: v for k, v in et.IS_INITIAL.items() if k != "Roof Live"} == {
        **{p: f["DL"] for p in ("Self Weight", "Floor Finish", "Partition", "Wall")}, "Live": f["IL"]}
    assert et.IS_INITIAL["Roof Live"] == 0.0 and et._EL == f["EL_or_WL"]


def test_combination_coefficients_are_detected_in_every_form(printed):
    from tools.audit_load_purpose_firewall import evaluate_factor, scan_source
    src = ("a = {'DL': 1.2, 'LL': 1.5}\n"
           "row(name, DL=0.9, LL=0.5)\n"
           "pairs = [('SNOW', 1.2), ('EARTH', 1.5)]\n"
           "v = 1.2*d + 1.5*l\n"
           "p = {'DL': 1.2, 'IL': 0.5}\n")
    found = [f for f in scan_source("components/x.py", src)["factors"] if f["kind"] == "COMBINATION_COEFFICIENT"]
    forms = sorted((f["expression"], next(iter(f["values"]))) for f in found)
    assert forms == [("dict", "DL"), ("dict", "LL"), ("keyword", "DL"), ("keyword", "LL"),
                     ("pair", "S_EARTH"), ("pair", "S_SNOW"), ("product", "DL"), ("product", "LL")]
    # Known limit: the scan looks for the printed numbers, so a value swapped between two printed
    # entries (earth pressure typed as 1.2, the snow value) is found but still reads as printed.
    # Wrong numbers are caught at the single definition instead (test_combination_constants_...).
    lookalike = scan_source("components/x.py", "r = {'DL': 1.2, 'S_earth': 1.2}\n")["factors"]
    statuses = {next(iter(f["values"])): evaluate_factor({**f, "scope": "ACTIVE"}, printed, False)["status"]
                for f in lookalike if f["kind"] == "COMBINATION_COEFFICIENT"}
    assert statuses == {"DL": "INLINE_VALUE_EQUALS_PRINTED", "S_earth": "INLINE_VALUE_EQUALS_PRINTED"}
