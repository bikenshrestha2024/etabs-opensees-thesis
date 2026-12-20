"""Regression checks for the research catalogue. No worker or native solver required."""

import json
import math
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_material_register as register


def fixture_pair(index="1"):
    item = {field: "value" for field in register.FIELDS}
    item.update(id="R" + index, refs=["P" + index], value=0.0)
    ref = {field: "source" for field in register.CITE}
    ref.update(
        id="P" + index,
        locator="p. " + index,
        doi="10.1234/paper",
        url="https://doi.org/10.1234/paper",
    )
    return [item], [ref]


def test_deduplicate_doi_without_losing_locations_or_zero():
    a, b = fixture_pair(), fixture_pair("2")
    b[1][0]["doi"] = "https://doi.org/10.1234/Paper"
    records, refs = register.normalize([a, b])
    assert len(refs) == 1
    assert all("p. " + str(i) in refs[0]["locator"] for i in (1, 2))
    assert records[1]["refs"] == ["P1"] and records[1]["value"] == 0.0


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("refs", []),
        ("refs", ["BAD"]),
        ("id", "??"),
        ("value", math.nan),
        ("value", math.inf),
        ("source", "  "),
        ("basis", None),
    ],
)
def test_reject_unsupported_claim(key, value):
    batch = fixture_pair()
    batch[0][0][key] = value
    with pytest.raises(ValueError):
        register.normalize([batch])


def test_no_ambiguous_records_or_unsafe_links():
    first, second = fixture_pair(), fixture_pair("2")
    second[0][0]["id"] = "R1"
    with pytest.raises(ValueError, match="parameter"):
        register.normalize([first, second])
    second[1][0]["url"] = "javascript:alert(1)"
    with pytest.raises(ValueError, match="URL"):
        register.normalize([second])
    with pytest.raises(ValueError, match="reference"):
        register.normalize([first, first])


def test_cli_offline_data_is_json_even_with_markup(tmp_path, monkeypatch):
    data = {"rows": [{"id": "</script>"}], "references": [], "id": "offline"}
    monkeypatch.setattr(register, "build", lambda _: data)
    monkeypatch.setattr("sys.argv", ["build", str(tmp_path)])
    register.main()
    raw = (tmp_path / "Materials.json").read_text()
    page = (tmp_path / "Materials.html").read_text(encoding="utf-8")
    assert json.loads(raw) == data and raw in page
    assert "__M6_DATA__" not in page and "</script>" not in raw
    assert "M6_Material_Register.xlsx" in page and "M6_Material_Report.docx" in page


@pytest.mark.skipif(
    "M6_REGISTER_DIRECT" not in os.environ, reason="requires local paired input archive"
)
def test_paired_archive_register():
    data = register.build(Path(os.environ["M6_REGISTER_DIRECT"]))
    t = data["tables"]
    assert len(data["rows"]) == 606
    assert len(data["references"]) == 37
    assert (
        len(t["Openings"]) == 100
        and len(t["Panels"]) == 3000
        and len(t["Cages"]) == 275
    )
    assert sum(r["Window retries"] for r in t["Kobe"]) == 216
    assert len(t["Joint tests"]) == 31 and len(t["Wall tests"]) == 30
    assert len(t["Links"]) == 40
    for row in t["Kobe"]:
        assert row["Recovered"] == row["Window retries"]
        assert max(
            abs(x[row["Input"] + " peak kN"]) for x in t["Links"]
        ) == pytest.approx(abs(row["FVD kN"]))
    assert "4650.35, 5471, 6291.65" in t["Sensitivity"][6]["Values or alternatives"]
    assert "99.2777" in t["Sensitivity"][0]["Values or alternatives"]
    assert sorted({rid for r in data["rows"] for rid in r["refs"]}) == sorted(
        x["id"] for x in data["references"]
    )
    assert {r["id"] for r in data["rows"] if r["status"] == "Missing"} == {
        "W023",
        "W082",
        "W183",
        "F005",
        "F077",
        "F263",
    }
    assert data["coupons"]["fitted"][0]["peak_mpa"] == pytest.approx(45)
    assert len(data["id"]) == 64
    t["Openings"][0]["asd_mm2"] += 1.0
    with pytest.raises(ValueError, match="asd_mm2"):
        register.check_openings(data["rows"], t["Openings"])
