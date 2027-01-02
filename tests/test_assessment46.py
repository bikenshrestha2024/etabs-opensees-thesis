"""Assessment and evidence boundaries. [REF docs/source/tests/test_assessment46.py.md]"""
from collections import Counter
import pytest

from components.ui import acceptance46, assessment46


@pytest.fixture(scope="module")
def tables():
    return acceptance46.tables()


def test_one_project_row_per_action(tables):
    evidence = tables["Member assessment"]
    actual = {(r["Run"], r["Evidence"].split(" / ")[-1]): r["D/C"]
              for r in evidence if r["D/C"] is not None}
    assert actual == {(r["Run"], r["Key"]): r["D/C"] for r in tables["Action checks"]}
    assert sum(r["D/C"] is not None for r in evidence) == len(actual) == 990
    assert len({(r["Run"], r["Member"], r["Consideration"]) for r in evidence}) == len(evidence)
    assert all(r["D/C"] is None or r["Ratio"] is None for r in evidence)
    assert [r["Member"] for r in tables["Assessment overview"]] == list(assessment46.ACTIONS)
    for d in tables["Decision"]:
        window = [r for r in evidence if r["Run"] == d["Run"]]
        assert {r["Member"] for r in window} == set(assessment46.ACTIONS)
        assert all(r["Schedule"] == d["Schedule"] for r in window)
        if d["Decision"] == "Open":
            assert max(r["D/C"] for r in window if r["D/C"] is not None) == pytest.approx(d["Project D/C"],abs=.00001)


def test_screens_proxies_and_references(tables):
    data = tables["Member assessment"]
    assert Counter(r["Member"] for r in data if r["Status"] == "Proxy only") == {"Beam":41,"Column":41}
    assert sum(r["Status"] == "Verify mapping" for r in data) == 41
    assert Counter(r["Member"] for r in data if r["Status"] == "Above reference") == {
        "Beam":3,"Shear wall":40,"Coupling beam":40,"Steel plate":15,"Steel brace":27}
    assert all(r["D/C"] is None and r["Limit"] is None for r in data if r["Status"] in ("Open","Demand only"))
    mm = {(r["Run"],r["Family"]):r for r in tables["Material states"]}
    for row in data:
        if row["Consideration"] == "Plastic rotation":
            assert row["Unit"] == "mrad"
            assert row["Value"] == pytest.approx(1000*mm[row["Run"],row["Member"].upper()]["Recorder rotation (rad)"])
        if row["Consideration"] in ("Residual drift", "Stability", "P–Δ", "Qualification tests", "Cyclic fracture"):
            assert row["Status"] == "Open" and row["Value"] is None
    assert max(r["Value"] for r in data if r["Consideration"] == "Dissipated energy") == pytest.approx(217.870562)


def test_additions_stay_distinct(tables):
    pending = {r["Run"]: r for r in tables["Decision"] if r["Decision"] == "Awaiting saved review"}
    later = tables.get("Later screens", [])
    assert set(pending) == {r["Run"] for r in later}
    assert not set(pending).intersection(r["Run"] for r in tables["Action checks"])
    for run, d in pending.items():
        items = [r for r in later if r["Run"] == run]
        assert len(items)==len({r["Key"] for r in items})
        assert max(r["D/C"] for r in items)==d["Project D/C"]
        assert all(r["Status"]=="Awaiting review" for r in items)
    assert all(r["Peak run"] not in pending for r in tables["Assessment overview"])


def test_hardware_and_gaps(tables):
    data = tables["Member assessment"]
    assert {r["Layout"] for r in data if r["Member"]=="FVD" and r["Status"]=="Absent"} == {"M0","M1","M3","M5"}
    assert {r["Layout"] for r in data if r["Member"]=="Steel brace" and r["Status"]=="Absent"} == {"M0","M2"}
    for key in ("FVD demands", "Brace demands", "Wall and plate", "Coupling actions", "Action checks"):
        with pytest.raises(ValueError):
            assessment46.rows({**tables,key:tables[key]+tables[key][:1]})
    missing = assessment46.rows({**tables,"Action checks":tables["Action checks"][1:]})
    assert sum(r["Status"]=="Missing" for r in missing)==1
    pending = dict(tables["Decision"][0], Run="new part", Decision="Awaiting saved review", Schedule="Pending")
    rows = assessment46.rows({**tables, "Decision":[pending]})
    assert len(rows)==8 and all(r["Status"]=="Awaiting review" and r["Value"] is None for r in rows)


def test_rounded_or_invalid_ratio(tables):
    a = tables["Action checks"]
    revised = {**tables, "Action checks":[dict(a[0], **{"D/C":1., "Division":1.000001}),*a[1:]]}
    assert any(r["Status"]=="Inspect" for r in assessment46.rows(revised))
    revised["Action checks"][0]["D/C"]=float("nan")
    with pytest.raises(ValueError, match="Invalid project comparison"):
        assessment46.rows(revised)
