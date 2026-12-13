"""Exercise the published Taylor template with synthetic project inputs only.

[REF excel/verification/damper_design/README.md]
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from components.sections.taylor_workbook import read_design


TEMPLATE = Path(__file__).resolve().parents[1] / "excel/verification/damper_design/Taylor_FVD_Design.xlsx"


def _design(tmp_path, changes=None):
    """Build a test copy with independent units and fictitious ID sequences."""
    book = load_workbook(TEMPLATE)
    for n, col in enumerate("CDEF", 1):
        for row, value in {
            6: 1200 * n, 7: .25, 8: .30, 9: 82, 10: 12, 11: 1.15, 12: n,
            13: "HSS", 15: 6500, 16: 1610 * n, 52: .85,
        }.items():
            book["Sizing"][f"{col}{row}"] = value
        if n == 1:
            for row, value in enumerate((200000, 9000, 5000), 48):
                book["Sizing"][f"C{row}"] = value
        else:
            book["Sizing"][f"{col}14"] = 360000
    for row in range(5, 45):
        book["Locations"][f"G{row}"] = 100 + row
        book["Locations"][f"H{row}"] = 500 + row
    for key, value in (changes or {}).items():
        sheet, cell = key.split("!")
        book[sheet][cell] = value
    path = tmp_path / "screen.xlsx"
    book.save(path)
    book.close()
    return path


def test_published_schedule_excludes_example_and_preserves_bytes():
    before = sha256(TEMPLATE.read_bytes()).hexdigest()
    result = read_design(TEMPLATE)
    assert before == result["workbook_sha256"] == sha256(TEMPLATE.read_bytes()).hexdigest()
    assert list(result["groups"]) == list("CDEF")
    for item in result["groups"].values():
        assert item["status"] == "Enter inputs"
        assert item.get("Cd") is None
    rows = result["placement"]
    assert Counter(row["group"] for row in rows) == dict(C=8, D=12, E=8, F=12)
    assert rows[0] == dict(level=13, axis="X", bay="4-GH", pair="A", group="C",
                           export_tag=None, solver_tag=None, cell="Locations!G5")
    assert all(row["export_tag"] is row["solver_tag"] is None for row in rows)
    with pytest.raises(ValueError):
        read_design(TEMPLATE, require_complete=True)


def test_etabs_bay_plan_matches_the_paired_member_rows():
    book = load_workbook(TEMPLATE, data_only=True)
    try:
        plan, locations = book["Bay plan"], book["Locations"]
        expected = {
            "C8": (11, "4-AB"), "C10": (9, "3-AB"),
            "M8": (5, "4-GH"), "M10": (7, "3-GH"),
            "F7": (23, "C-45"), "F11": (17, "C-23"),
            "H7": (21, "D-45"), "H11": (15, "D-23"),
            "J7": (19, "F-45"), "J11": (13, "F-23"),
        }
        for shift, offset in ((0, 0), (11, 20)):
            assert [plan[f"{col}{5 + shift}"].value for col in "BDFHJLN"] == list("ABCDFGH")
            assert plan[f"P{5 + shift}"].value is None
            for cell, (row, bay) in expected.items():
                assert plan[f"{cell[0]}{int(cell[1:]) + shift}"].value == bay
                assert [locations[f"C{row + offset + i}"].value for i in (0, 1)] == [bay, bay]
    finally:
        book.close()


def test_recompute_uncached_series_stiffness_parallel_bounds_and_full_stroke(tmp_path):
    result = read_design(_design(tmp_path), require_complete=True)
    json.dumps(result, allow_nan=False)
    kd = 3000 * 4.4482216152605 / .0254
    for count, group in enumerate(result["groups"].values(), 1):
        assert group["status"] == "Review"
        assert group["units"] == count
        assert group["model"] == 17170
        assert group["alpha"] == .4
        assert group["K"] == pytest.approx(count / (1 / kd + 1 / 360000))
        assert group["Cd"] == count * 2378
        assert group["Cd_lower"] == pytest.approx(count * 2378 * .85)
        assert group["Cd_upper"] == pytest.approx(count * 2378 * 1.15)
        assert group["governing_force_kN"] == pytest.approx(2378 * 1.15 * .30 ** .4)
        assert group["force_limit_kN"] == pytest.approx(440 * 4.4482216152605)
        assert group["stroke_limit_mm"] == 125
        assert group["required_stroke_mm"] == 94
        assert group["allowance_mm"] == 12
        assert group["pin_length_mm"] == 6500


def test_geometry_binding_defers_only_missing_cap_and_solver_ids_and_coupled_demand(tmp_path):
    changes = {f"Locations!H{i}": None for i in range(5, 45)}
    changes.update({f"Locations!G{i}": None for i in range(25, 45)})
    changes["Sizing!D16"] = None
    path = _design(tmp_path, changes)
    with pytest.raises(ValueError):
        read_design(path, require_complete=True)
    report = read_design(path, require_complete=True, resolve_ids=True)
    assert report["groups"]["D"]["status"] == "Trial only"
    assert report["groups"]["D"]["coupled_force_kN"] is None
    assert report["placement"][-1]["solver_tag"] is None
    assert report["placement"][-1]["export_tag"] is None
    with pytest.raises(ValueError, match="Locations!G24"):
        read_design(_design(tmp_path, {**changes, "Locations!G24": None}),
                    require_complete=True, resolve_ids=True)


@pytest.mark.parametrize("cell,value", [
    ("Sizing!D38", 1), ("Sizing!E22", "=2378"), ("Catalog!G11", 8000),
    ("Coefficients!B3", .5), ("Coefficients!C17", 2379), ("Locations!A25", 13),
    ("Locations!E5", "D"), ("Locations!G6", 105), ("Locations!H12", 506),
    ("Locations!H7", 2.5), ("Locations!G5", True), ("Locations!G25", "=G5"),
    ("Sizing!C6", "=G6"), ("Sizing!C7", False), ("Sizing!C8", "0.30"),
    ("Sizing!C9", -2), ("Sizing!C10", -1), ("Sizing!C11", .99),
    ("Sizing!C12", 1.1), ("Sizing!C13", "Other"), ("Sizing!C14", 0),
    ("Sizing!C15", -5), ("Sizing!C16", "#DIV/0!"), ("Sizing!C52", 1.01),
    ("Sizing!C48", 1e300), ("Sizing!C50", 1e-310),
])
def test_reject_unsafe_edits(tmp_path, cell, value):
    if cell == "Sizing!C48":
        changes = {cell: value, "Sizing!C49": 1e100}
    else:
        changes = {cell: value}
    with pytest.raises(ValueError):
        read_design(_design(tmp_path, changes), require_complete=True, resolve_ids=True)


@pytest.mark.parametrize("edits,status", [
    ({"C6": None}, "HOLD inputs"), ({"C17": 17120}, "REVISE"),
    ({"C9": 114}, "Custom"), ({"C6": 100000}, "Custom C"),
    ({"C17": 17210, "C13": "Integral"}, "Need K"), ({"C48": None}, "Need K"),
    ({"C15": 1000}, "HOLD fit"), ({"C15": None}, "Need length"),
    ({"C13": "Integral", "C15": 9500}, "Factory"), ({"C52": None}, "Trial only"),
    ({"C17": 12345}, "Invalid ID"),
])
def test_block_incomplete_or_overloaded_groups(tmp_path, edits, status):
    path = _design(tmp_path, {f"Sizing!{cell}": value for cell, value in edits.items()})
    assert read_design(path)["groups"]["C"]["status"] == status
    with pytest.raises(ValueError, match=status):
        read_design(path, require_complete=True, resolve_ids=True)


def test_override_and_coupled_demand_govern(tmp_path):
    path = _design(tmp_path, {"Sizing!C16": 2200, "Sizing!D17": "20870", "Sizing!C14": 120000})
    result = read_design(path, require_complete=True)
    first = result["groups"]["C"]
    assert first["model"] == 20860
    assert first["governing_force_kN"] == 2200
    assert first["K"] == pytest.approx(1 / (1 / 120000 + .0254 / (3700 * 4.4482216152605)))
    assert result["groups"]["D"]["model"] == 20870


@pytest.mark.parametrize("sheet,index,cell", [("Sizing", 2, "C38"), ("Review", 1, "B10")])
def test_stale_cache_cannot_masquerade_as_recomputed_result(tmp_path, sheet, index, cell):
    stale = tmp_path / "stale.xlsx"
    with ZipFile(_design(tmp_path)) as source, ZipFile(stale, "w") as target:
        for member in source.namelist():
            data = source.read(member)
            if member == f"xl/worksheets/sheet{index}.xml":
                xml = ElementTree.fromstring(data)
                xml.find(f".//{{*}}c[@r='{cell}']/{{*}}v").text = "999"
                data = ElementTree.tostring(xml)
            target.writestr(member, data)
    with pytest.raises(ValueError, match=f"{sheet}!{cell}"):
        read_design(stale)


@pytest.mark.parametrize("coordinate", ["Locations!G44", "Locations!H5"])
def test_fully_bound_input_requires_both_complete_id_columns(tmp_path, coordinate):
    path = _design(tmp_path, {coordinate: None})
    with pytest.raises(ValueError, match=coordinate):
        read_design(path, require_complete=True)


def test_exact_coefficient_boundary_and_ignored_example(tmp_path):
    path = _design(tmp_path, {
        "Sizing!G6": 1e9, "Sizing!G38": 0, "Sizing!C6": 439, "Sizing!C7": 1,
        "Sizing!C8": 1, "Sizing!C11": 1, "Sizing!C16": 439, "Sizing!C9": 75,
        "Sizing!C10": 0, "Sizing!C52": 1,
    })
    group = read_design(path, require_complete=True)["groups"]["C"]
    assert group["Cd"] == group["Cd_lower"] == group["Cd_upper"] == 439
    assert group["model"] == 17130
    assert group["required_stroke_mm"] == 75
