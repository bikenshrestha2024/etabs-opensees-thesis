"""Numerical and evidence-boundary checks for the M6 material register."""

import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_register_walls as w


def test_distribution_preserves_numeric_limits_and_rejects_missing():
    assert w.limits([5.0, 5.0]) == [("", 5.0)]
    assert w.limits([1.0, 3.0, 2.0]) == [(" minimum", 1.0), (" maximum", 3.0)]
    for xs in ([], [1.0, float("nan")], [float("inf")]):
        with pytest.raises(ValueError):
            w.limits(xs)


def test_bibliography_and_blank_case(tmp_path):
    sources = w.bibliography()
    assert len(sources) == len({r["id"] for r in sources})
    for r in sources:
        assert set(r) == {
            "id",
            "authors",
            "year",
            "title",
            "venue",
            "doi",
            "url",
            "locator",
            "use",
        }
        assert all(isinstance(v, str) for v in r.values())
        assert r["locator"] and r["use"]
        assert not r["url"] or r["url"].startswith("https://")
    with pytest.raises(FileNotFoundError):
        w.catalog(tmp_path)


def test_optional_core_fits_absent_or_changed(tmp_path):
    case = tmp_path / "Step_Trials" / "Direct"
    assert w.core_fits(case, {}, []) == []
    folder = tmp_path / "Law"
    folder.mkdir()
    (folder / "Calibrated.json").write_text("{}")
    with pytest.raises(ValueError, match="identity"):
        w.core_fits(case, {}, [])


def test_checked_input_identity(tmp_path):
    p = tmp_path / "summary.json"
    p.write_text("{}")
    digest = w.wa.digest(p)
    w.verify(p, digest)
    p.write_text("[]")
    with pytest.raises(ValueError, match="identity"):
        w.verify(p, digest)


@pytest.mark.skipif(not os.getenv("M6_OPENING_ROOT"), reason="Private M6 archive")
def test_both_archives_and_native_receipts():
    direct = Path(os.environ["M6_OPENING_ROOT"]) / "Load_Path/Step_Trials/Direct"
    rows, refs = w.catalog(direct)
    ids = {ref["id"] for ref in refs}
    assert len(rows) == len({r["id"] for r in rows})
    assert len(rows) > 100
    for r in rows:
        assert set(r) == {
            "id",
            "group",
            "model",
            "parameter",
            "value",
            "unit",
            "status",
            "sensitivity",
            "basis",
            "impact",
            "source",
            "refs",
        }
        assert all(
            isinstance(x, str) and x for k, x in r.items() if k not in ("refs", "value")
        )
        assert isinstance(r["refs"], list) and r["refs"] and set(r["refs"]) <= ids
        assert r["value"] != ""
    by_name = {(r["group"], r["parameter"]): r for r in rows}
    assert len(by_name) == len(rows)

    def get(g, p):
        return by_name[g, p]["value"]

    assert get("Web and covers", "Compression input") == pytest.approx(55.7785865)
    assert get("Web coupon", "Direct peak") == pytest.approx(99.27768)
    assert get("Web coupon", "Fitted peak") == pytest.approx(45.0)
    assert get("Wall steel", "Total equivalent thickness") == pytest.approx(8.88)
    assert get("Slab", "Bending multiplier") == pytest.approx(0.25)
    assert get("Core geometry", "X lines at first storey") == 2
    assert get("Core geometry", "Y lines at first storey") == 3
    tables = w.assignments(direct)
    local = [r for r in rows if 240 <= int(r["id"][1:]) <= 245]
    assert len(local) == 6
    assert all("local cuts" in r["group"] and r["status"] == w.TEST for r in local)
    if (direct.parents[1] / "Law/Calibrated.json").exists():
        fits = tables.pop("Core fits")
        assert len(fits) == 7
        assert sum(row["panels"] for row in fits) == 3000
        assert [
            row["local_cut_rows"] for row in fits if row["local_cut_rows"] != w.UN
        ] == ["W240–W242", "W243–W245"]
        assert all(
            row["runs"] == 4
            and row["status"] == "Diagnostic only"
            and row.keys() == fits[0].keys()
            for row in fits
        )
        for row in fits:
            tags = [
                p["section_tag"]
                for p in tables["Panels"]
                if p["confined_peak_mpa"] == row["target_mpa"]
            ]
            assert (min(tags), max(tags), len(tags)) == (
                row["section_tag_min"],
                row["section_tag_max"],
                row["panels"],
            )
            assert 0 < row["fc_input_kPa"] < 1000 * row["target_mpa"]
            assert row["max_abs_peak_error_pct"] < 0.001
    assert {k: len(v) for k, v in tables.items()} == {
        "Openings": 100,
        "Cages": 275,
        "Panels": 3000,
    }
    for table in tables.values():
        assert all(r.keys() == table[0].keys() for r in table)
        assert all(isinstance(x, (str, float, int)) for r in table for x in r.values())
    for opening in tables["Openings"]:
        assert opening["vn_kN"] == pytest.approx(opening["isolated_peak_kN"])
        assert opening["vn_kN"] == pytest.approx(-opening["isolated_min_kN"])
    assert sum(r["boundary_panels"] for r in tables["Cages"]) == len(tables["Panels"])
    assert {r["source_wall"] for r in tables["Cages"]} == {
        r["source_wall"] for r in tables["Panels"]
    }
    assert get(
        "Core geometry", "X first-storey solid length per line"
    ) == pytest.approx(8.0)
    assert all(
        x["sensitivity"] == "Assignment spread only"
        for x in rows
        if x["parameter"].startswith("Yield slip")
    )
    assert get("Coupling beam", "Hinges above modal stress trigger") == 80
    assert get("Boundary panels", "Confined panels") == 3000
    assert get("Coupling beam", "Yield slip minimum") > 0.0
    assert get("Coupling beam", "Yield slip maximum") < 0.03
    assert get("Boundary panels", "Ultimate compression strain") == "Unverified"
    json.dumps(rows, allow_nan=False)
