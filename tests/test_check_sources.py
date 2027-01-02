"""Clause, page, title, authors and DOI of every member check. [REF docs/source/components/validation/check_sources.py.md]"""
import re

import pytest

from components.nonlinear_time_history import record_demands
from components.ui import size_results, trial_t3_reports
from components.validation import check_sources as sources

KEYS = {*record_demands.CHECKS, *trial_t3_reports._MEASURED, *size_results.PLAIN}


def test_every_check_names_its_source_and_nothing_else_is_listed():
    assert set(sources.SOURCES) == KEYS


@pytest.mark.parametrize("key", sorted(KEYS))
def test_a_source_has_a_place_to_look_it_up(key):
    short, text = sources.short(key), sources.text(key)
    assert re.search(r"§|Eqs?\.|Table", short), short
    assert re.search(r"\bpp?\. |Table", short), short
    named = [sources.document(d) for d in sources.SOURCES[key].documents]
    assert named and all(title in text for title, *_ in named)                # the full title stands below the table
    if "NBC 105:2025" in short:                                               # the main code and Annex A have different clauses 5.2
        assert "main code" in short or "Annex A" in short


def test_pages_of_the_nepal_code_come_from_the_register():
    assert "main code §5.5.3, p. 37" in sources.short("drift")
    assert "Annex A §5.2, pp. 76–77" in sources.short("wall_shear")
    assert "Annex A §4.4.1, pp. 70–72" in sources.short("joint_shear")


def test_papers_keep_the_doi_of_the_paper_list():
    assert "https://doi.org/10.14359/51686161" in sources.text("coupling_turn")
    assert "https://doi.org/10.1193/080118EQS193M" in sources.text("wall_core")
    assert "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)" in sources.text("wall_core")


def test_an_assumption_is_called_one():
    assert "project" in sources.text("damper_force").lower() and "maker" in sources.text("damper_stroke")


def test_the_table_for_excel_and_word_has_one_line_per_check():
    rows = sources.rows()
    assert len(rows) == len(KEYS) and {r["role"] for r in rows} == {"Decides", "Comparison"}
    assert all(r["member"] and r["check"] and r["source"] and r["limit"] and r["documents"] for r in rows)


def test_every_check_of_the_results_has_one_plain_sentence():
    """[REF docs/source/components/validation/check_sources.py.md]"""
    for key in size_results.PLAIN:
        words = sources.meaning(key)
        assert words.endswith(".") and 40 < len(words) < 260, key
        assert sources.text(key).startswith(words), key                       # Member checks and Member review show it above the clause
    assert "3,000 kN" in sources.meaning("damper_force") and "30 %" in sources.meaning("damper_force")
    assert sources.meaning("unknown") == ""


def test_every_review_value_names_its_rule_and_the_check_that_decides():
    """Five comparisons of the member review stand above 1. Each one needs its clause with the page, and a deciding check that exists. [REF docs/validation/20270102_PAIR_BARS/README.md]"""
    assert [r.name for r in sources.READINGS] == ["Shear in the net concrete of a wall", "Steel plate alone, N, M and V", "Whole wall section at 345 MPa", "Coupling beam, shear with pull", "Concrete cover of a beam"]
    for r in sources.READINGS:
        assert r.decides and set(r.decides) <= KEYS, r.name
        assert "p. " in r.clause or "pp. " in r.clause, r.name
        assert r.compares.endswith(".") and r.why.endswith("."), r.name
        for clause in re.findall(r"NBC 105:2025 \S+ \S+", r.clause + r.why):    # the main code and Annex A both have a clause 5.2
            assert "main code" in clause or "Annex A" in clause, r.name
