"""Rayleigh period check a user can run alone. [REF docs/source/tests/test_rayleigh_check.py.md]"""
import csv
import json
import math

import openpyxl
import pytest

from components.model import run_all_checks as runner
from components.nbc105 import rayleigh_check as check
from components.validation import own_checks

STORIES = [dict(story_number=1, height_m=3.8, seismic_weight_kN=1000.0, lateral_force_kN=40.0),
           dict(story_number=2, height_m=7.6, seismic_weight_kN=800.0, lateral_force_kN=70.0)]
DISPLACEMENTS = [0.002, 0.005]
BY_HAND = 2 * math.pi * math.sqrt((1000 * 0.002**2 + 800 * 0.005**2) / (9.81 * (40 * 0.002 + 70 * 0.005)))


def test_quotient_follows_equation_5_1_1_and_the_shorter_period_is_used():
    rows = check.floor_rows(STORIES, DISPLACEMENTS)
    result = check.review(rows, height_m=95.0, aw_m2=2.073174515)
    assert result["rayleigh_s"] == pytest.approx(BY_HAND, rel=1e-12)
    assert result["limit_s"] == pytest.approx(1.9813, abs=1e-4)
    assert result["adopted_s"] == result["rayleigh_s"] and result["governs"] == "Rayleigh"
    slow = check.floor_rows(STORIES, [100 * d for d in DISPLACEMENTS])
    slow = check.review(slow, height_m=95.0, aw_m2=2.073174515)
    assert slow["adopted_s"] == slow["limit_s"] and slow["governs"] == "1.25 × empirical"


def test_workbook_formulas_give_the_program_values(tmp_path):
    rows = check.floor_rows(STORIES, DISPLACEMENTS)
    result = check.review(rows, height_m=95.0, aw_m2=2.073174515)
    path = check.write_workbook(tmp_path / "Rayleigh.xlsx", {"X": dict(result, floors=rows)}, state="ULS")
    sheet = openpyxl.load_workbook(path)["X"]
    cells = {cell.coordinate: cell.value for line in sheet.iter_rows() for cell in line if cell.value is not None}

    def value(ref):
        text = cells[ref]
        if not str(text).startswith("="):
            return text
        text = text[1:].replace("^", "**").replace("PI()", "math.pi").replace("SQRT", "math.sqrt").replace("MIN", "min")
        for part in set(check.re.findall(r"SUM\(([A-Z]+)(\d+):\1(\d+)\)", text)):
            total = math.fsum(value(f"{part[0]}{i}") for i in range(int(part[1]), int(part[2]) + 1))
            text = text.replace(f"SUM({part[0]}{part[1]}:{part[0]}{part[2]})", repr(total))
        return eval(check.re.sub(r"\b[A-Z]{1,2}\d+\b", lambda m: repr(value(m.group())), text), {"math": math, "min": min})

    label = {v: k for k, v in cells.items() if k.startswith("A")}
    for name, key in (("Rayleigh period T1, s", "rayleigh_s"), ("Empirical period, s", "empirical_s"),
                      ("1.25 × empirical, s", "limit_s"), ("Period used, s", "adopted_s")):
        row = label[name][1:]
        assert cells[f"B{row}"].startswith("=")
        assert value(f"B{row}") == pytest.approx(result[key], rel=1e-10)
        assert cells[f"C{row}"] == pytest.approx(result[key], rel=1e-12)


def test_floor_twist_is_held_at_zero_for_the_displacements():
    import openseespy.opensees as ops
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    corners = [(0.0, 0.0), (8.0, 0.0), (8.0, 6.0), (0.0, 6.0)]
    ops.geomTransf("Linear", 1, 1, 0, 0)
    for i, (x, y) in enumerate(corners, 1):
        ops.node(i, x, y, 0.0)
        ops.node(10 + i, x, y, 3.0)
        ops.fix(i, 1, 1, 1, 1, 1, 1)
        stiff = 4.0 if y == 0 else 1.0
        ops.element("elasticBeamColumn", i, i, 10 + i, 0.2, 3e7, 1.2e7, 0.01, stiff * 0.003, stiff * 0.003, 1)
    ops.node(99, 4.0, 3.0, 3.0)
    ops.fix(99, 0, 0, 1, 1, 1, 0)
    ops.rigidDiaphragm(3, 99, 11, 12, 13, 14)
    held = check.held_displacements(ops, {99: 100.0}, {99: [11, 12, 13, 14]}, 1, [1, 2, 3, 4])
    turned = max(abs(ops.nodeDisp(n, 6)) for n in (11, 12, 13, 14))
    ops.wipe()
    assert turned < 1e-12 and len(held) == 1 and held[0] > 0


def test_saved_floor_table_opens_again_for_a_hand_check(tmp_path):
    rows = check.floor_rows(STORIES, DISPLACEMENTS)
    path = check.write_floors(tmp_path / "Rayleigh_ULS_X.csv", rows)
    assert check.read_floors(path) == dict(height_m=7.6, rows=[(1000.0, 0.002, 40.0), (800.0, 0.005, 70.0)])
    with path.open(encoding="utf-8-sig", newline="") as stream:
        table = list(csv.reader(stream))
    (tmp_path / "Other.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    assert table[0][:5] == ["Storey", "Height m", "Wi kN", "Fi kN", "di m"]
    with pytest.raises(ValueError, match="Rayleigh"):
        check.read_floors(tmp_path / "Other.csv")


def test_only_a_saved_run_of_the_same_model_is_compared(tmp_path):
    for i, (model, period) in enumerate((("old", 1.9), ("same", 1.7)), 1):
        folder = tmp_path / "03_ESM/RUNS/LINEAR_FOUNDATION_ULS/CASE" / f"2026122{i}" / "02_RESULTS"
        folder.mkdir(parents=True)
        axes = {a: dict(rayleigh_s=period) for a in "XY"}
        (folder / "Linear_Combination_Source.json").write_text(
            json.dumps(dict(model_sha256=model, config_sha256="c", esm_axes=axes)), encoding="utf-8")
    assert check.saved_periods(tmp_path, "ULS", "same", "c") == {"X": 1.7, "Y": 1.7}
    assert check.saved_periods(tmp_path, "ULS", "new", "c") == {}
    assert check.saved_periods(tmp_path, "SLS", "same", "c") == {}


def test_gui_both_studios_and_the_command_line_offer_the_check(tmp_path):
    jobs = {job["key"]: job for job in runner.make_jobs(tmp_path, tmp_path / "run", stages=("RAYLEIGH",), states=("ULS", "SLS"))}
    assert set(jobs) == {"RAYLEIGH_ULS", "RAYLEIGH_SLS"} and "RAYLEIGH" in runner.LINEAR_STAGES
    command = jobs["RAYLEIGH_SLS"]["command"]
    assert "components.nbc105.rayleigh_check" in command and command[command.index("--state") + 1] == "SLS"
    assert "RAYLEIGH" in own_checks.CHECKS
    (line,) = own_checks.commands("RAYLEIGH", [tmp_path], tmp_path)
    assert "components.nbc105.rayleigh_check" in line and str(tmp_path.resolve()) in line
    with pytest.raises(ValueError, match="export folder"):
        own_checks.run([], ["RAYLEIGH"], out=tmp_path / "none")


def test_section_5_window_takes_the_saved_floor_table(tmp_path):
    from components.ui import nbc105_section5 as window
    path = check.write_floors(tmp_path / "Rayleigh_ULS_X.csv", check.floor_rows(STORIES, DISPLACEMENTS))
    height, text = window.floor_table_text(path)
    rows = [tuple(line.split(",")) for line in text.splitlines()]
    result = window.period_review(height_m=95.0, system="concrete shear-wall system",
                                  walls=[(4.8, 12.0), (4.8, 12.0)], rayleigh_rows=rows)
    assert height == 7.6 and result["aw_m2"] == pytest.approx(2.073174515, abs=1e-9)
    assert result["adopted_s"] == pytest.approx(BY_HAND, rel=1e-9)


def test_result_lines_of_both_directions_are_shown():
    text = "[RESULT] Rayleigh ULS X: T1 1.7 s\nnoise\n[RESULT] Rayleigh ULS Y: T1 2.2 s\nFAILED M1 SLS: no site values\n"
    assert own_checks.result_line("RAYLEIGH", [text]) == (
        "Rayleigh ULS X: T1 1.7 s\nRayleigh ULS Y: T1 2.2 s\nFAILED M1 SLS: no site values")
