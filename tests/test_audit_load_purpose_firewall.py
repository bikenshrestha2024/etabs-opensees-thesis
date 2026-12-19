"""Deterministic tests for tools/audit_load_purpose_firewall.py and the code-value locator registry.

[REF engineering/registry/CODE_VALUE_LOCATORS.csv; NBC 105:2025 Table 5-1 (printed p. 30); IS 16700:2023 7.2(d) (printed p. 7)]
Static only: no ETABS, OpenSees or PDF is needed.
"""
import csv
import re
from pathlib import Path

import pytest

from tools import audit_load_purpose_firewall as fw

ROOT = Path(__file__).resolve().parents[1]
NBC_SHA = "9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e"
IS_SHA = "caf8f0d6b1b415cce9c1fef013cae94ddbba7a879cb120df9dbb6fddcdd4d67c"


@pytest.fixture(scope="module")
def locators():
    return fw.load_locators(ROOT)


@pytest.fixture(scope="module")
def audit():
    return fw.run_audit(ROOT)


def test_locator_rows_are_complete_and_unique(locators):
    with open(ROOT / fw.LOCATORS, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len({r["value_id"] for r in rows}) == len(locators)
    for r in rows:
        assert r["printed_page"].isdigit() and r["pdf_page"].isdigit(), r["value_id"]
        assert r["clause"] and r["table_or_figure"] and r["verification_method"], r["value_id"]
        assert r["source_sha256"] == (NBC_SHA if r["code"] == "NBC 105:2025" else IS_SHA), r["value_id"]


def test_printed_page_is_not_the_pdf_page(locators):
    row = locators["NBC-5.2-T5.1-STORAGE"]
    assert (row["printed_page"], row["pdf_page"]) == ("30", "53")
    assert (locators["IS-7.2d-DL"]["printed_page"], locators["IS-7.2d-DL"]["pdf_page"]) == ("7", "9")


def test_table_5_1_and_is_7_2d_values_are_the_printed_ones(locators):
    assert [float(locators[f"NBC-5.2-T5.1-{k}"]["encoded_value"]) for k in ("STORAGE", "OTHER", "ROOF")] == [0.6, 0.3, 0.0]
    assert [float(locators[f"IS-7.2d-{k}"]["encoded_value"]) for k in ("DL", "IL", "EL")] == [1.2, 0.5, 1.5]
    assert (locators["IS-T5-SLAB-I-SERV"]["encoded_value"], locators["IS-T5-SLAB-I-STR"]["encoded_value"]) == ("0.35", "0.25")


def test_canonical_owner_equals_registry(locators):
    from components.model.load_case_purpose import GRAVITY_ONLY_FACTORS, SEISMIC_FACTORS
    assert SEISMIC_FACTORS["STORAGE_LIVE"] == float(locators["NBC-5.2-T5.1-STORAGE"]["encoded_value"])
    assert SEISMIC_FACTORS["OTHER_LIVE"] == float(locators["NBC-5.2-T5.1-OTHER"]["encoded_value"])
    assert SEISMIC_FACTORS["ROOF_LIVE"] == float(locators["NBC-5.2-T5.1-ROOF"]["encoded_value"])
    assert set(GRAVITY_ONLY_FACTORS.values()) == {1.0}, "full gravity 1.0D+1.0L must never use seismic fractions"


def test_scanner_flags_wrong_and_duplicated_literals(locators):
    truth = {k: float(v["encoded_value"]) for k, v in locators.items() if re.fullmatch(r"-?\d+(\.\d+)?", v["encoded_value"])}
    bad = fw.scan_source("components/x.py", "F = {'storage_live': 0.5, 'other_live': 0.3, 'roof_live': 0.0}\n")
    item = bad["factors"][0] | {"scope": "ACTIVE"}
    assert fw.evaluate_factor(item, truth, False)["status"] == "MISMATCH_NBC_TABLE_5_1"
    ok = fw.scan_source("components/y.py", "F = {'storage': 0.6, 'other': 0.3}\n")["factors"][0] | {"scope": "ACTIVE"}
    assert fw.evaluate_factor(ok, truth, False)["status"] == "MATCH_NBC_3.6_LAMBDA_NO_ROOF_CATEGORY"
    assert bad["factors"][0]["kind"] == "LIVE_FACTOR_MAP"


def test_scanner_ignores_fixtures_and_importance_tables(locators):
    truth = {k: float(v["encoded_value"]) for k, v in locators.items() if re.fullmatch(r"-?\d+(\.\d+)?", v["encoded_value"])}
    fx = fw.scan_source("tests/t.py", "rows = {'storage': 0.0, 'other': 0.0}\n")["factors"][0] | {"scope": "TEST"}
    assert fw.evaluate_factor(fx, truth, False)["status"] == "TEST_FIXTURE_NOT_EVALUATED"
    imp = fw.scan_source("components/z.py", "_TABLE_IMPORTANCE = {'storage': 1.5, 'other': 1.0}\n")["factors"][0] | {"scope": "ACTIVE"}
    assert fw.evaluate_factor(imp, truth, False)["status"] == "NOT_A_LIVE_LOAD_MAP"


def test_duplicate_families_need_two_active_files():
    base = {"kind": "LIVE_FACTOR_MAP", "values": {"STORAGE": 0.6}, "scope": "ACTIVE"}
    assert fw.duplicate_families([base | {"file": "a.py"}]) == []
    assert len(fw.duplicate_families([base | {"file": "a.py"}, base | {"file": "b.py"}])) == 1
    assert fw.duplicate_families([base | {"file": "a.py"}, base | {"file": "b.py", "scope": "TEST"}]) == []


def test_support_tags_come_from_the_contract_and_are_32_plus_44(audit):
    tags = audit["contract_support_tags"]
    assert len(tags) == len(set(tags)) == 32 and min(tags) == 1 and max(tags) == 76
    assert audit["summary"]["mapped_ids_1_to_76_minus_supports"] == 44


def test_repository_has_no_active_value_that_differs_from_the_printed_code(audit):
    assert audit["summary"]["mismatches_active"] == 0, [f for f in audit["findings"] if f["status"].startswith(("MISMATCH", "REVIEW"))]
    assert audit["summary"]["support_tag_literals_differing"] == 0
    assert audit["scope"] == "STATIC_AUDIT_ONLY_NOT_ENGINEERING_ACCEPTANCE"


def test_launcher_reach_follows_owner_line_and_does_not_expand_the_registry(tmp_path):
    (tmp_path / "components" / "shared").mkdir(parents=True)
    (tmp_path / "components" / "a.py").write_text("X = 1\n")
    (tmp_path / "components" / "b.py").write_text("Y = 1\n")
    (tmp_path / "components" / "shared" / "workflow_registry.py").write_text("from components import b\n")
    (tmp_path / "01_OWNER.py").write_text('"""Launcher.\n\nOwner: components/a.py\n"""\n')
    (tmp_path / "02_HUB.py").write_text("from components.shared import workflow_registry\n")
    reach = {r["launcher"]: r for r in fw.launcher_reach(tmp_path, {"components/a.py", "components/b.py"})}
    assert reach["01_OWNER.py"]["factor_defining_modules_reached"] == ["components/a.py"]
    assert reach["02_HUB.py"]["factor_defining_modules_reached"] == []
    assert reach["02_HUB.py"]["note"].startswith("NO_STATIC_PATH_FOUND")


def _truth(locators):
    return {k: float(v["encoded_value"]) for k, v in locators.items() if re.fullmatch(r"-?\d+(\.\d+)?", v["encoded_value"])}


def test_correct_but_incomplete_table_5_1_map_is_partial_not_mismatch(locators):
    item = fw.scan_source("components/p.py", "F = {'storage': 0.6, 'roof': 0.0}\n")["factors"][0] | {"scope": "ACTIVE"}
    res = fw.evaluate_factor(item, _truth(locators), False)
    assert res["status"] == "MATCH_NBC_TABLE_5_1_PARTIAL" and "OTHER" in res["note"]


def test_pdelta_el_key_is_not_matched_inside_other_words(locators):
    good = fw.scan_source("components/q.py", "F = {'DL': 1.2, 'IL': 0.5, 'EL_or_WL': 1.5}\n")["factors"][0]
    assert good["values"]["EL"] == 1.5
    other = fw.scan_source("components/r.py", "F = {'DL': 1.2, 'IL': 0.5, 'LEVEL': 7, 'MODEL': 3}\n")["factors"][0]
    assert other["values"]["EL"] is None
    assert fw.evaluate_factor(other | {"scope": "ACTIVE"}, _truth(locators), False)["note"].startswith("EL/WL")


def test_unrelated_importance_table_is_not_counted_as_a_factor_authority(audit):
    files = {f["file"] for f in audit["findings"] if f["status"] == "NOT_A_LIVE_LOAD_MAP" and f["scope"] == "ACTIVE"}
    for r in audit["launcher_reach"]:
        assert not files & set(r["factor_defining_modules_reached"]), r["launcher"]
