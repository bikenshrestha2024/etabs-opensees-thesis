"""Storey stiffness profile: table reading, NBC 105:2025 §5.4.1.2 screen, report and launcher 41."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from components.validation import storey_stiffness_profile as sp
from components.validation.stiffness_sensitivity_report import STOREY_COLUMNS

ROOT = Path(__file__).resolve().parents[1]


def _rows(stiffness, case="A", axis="X"):
    return [dict(variant=case, direction=axis, storey=i + 1, stiffness=k) for i, k in enumerate(stiffness)]


def test_profiles_accept_every_key_set_and_sort_bottom_to_top():
    review = [dict(limit_state="SLS", axis="y", storey=2, story_stiffness_kN_per_m=80.0),
              dict(limit_state="SLS", axis="y", storey=1, story_stiffness_kN_per_m=90.0)]
    assert sp.profiles_from_review(dict(responses=review)) == {("SLS", "Y"): [(1, 90.0), (2, 80.0)]}
    table = [dict(case="M6", axis="X", storey_number="1", storey_stiffness_kN_per_m="5e5")]
    assert sp.profiles_from_rows(table) == {("M6", "X"): [(1, 5e5)]}


def test_blank_zero_and_nonfinite_stiffness_become_none():
    p = sp.profiles_from_rows(_rows(["", 0, "nan", "inf", 10]))
    assert [k for _, k in p["A", "X"]] == [None, None, None, None, 10.0]


def test_duplicate_and_missing_storeys_raise():
    with pytest.raises(ValueError, match="Duplicate"):
        sp.profiles_from_rows(_rows([1, 2]) + _rows([3]))
    with pytest.raises(ValueError, match="not consecutive"):
        sp.profiles_from_rows([dict(variant="A", direction="X", storey=s, stiffness=1) for s in (1, 2, 4)])


def test_screen_flags_soft_storey_with_both_nbc_ratios():
    result = sp.screen(sp.profiles_from_rows(_rows([50, 100, 100, 100, 100])))
    rows = {r["storey"]: r for r in result["rows"]}
    assert rows[1]["status"] == "IRREGULAR"
    assert rows[1]["ratio_to_above"] == pytest.approx(0.5)
    assert rows[1]["ratio_to_three_above_mean"] == pytest.approx(0.5)
    assert rows[2]["status"] == "PASS" and rows[4]["ratio_to_three_above_mean"] is None
    assert rows[5]["status"] == "TOP STOREY"
    assert result["overall"] == "SOFT STOREY FOUND" and [r["storey"] for r in result["soft_storeys"]] == [1]
    assert result["thresholds"] == dict(adjacent=0.7, three_above_mean=0.8)


def test_screen_three_above_mean_alone_can_trigger():
    # 0.75 of the storey above passes 0.7, but 75 / mean(100, 100, 100) = 0.75 fails 0.8.
    rows = {r["storey"]: r for r in sp.screen(sp.profiles_from_rows(_rows([75, 100, 100, 100])))["rows"]}
    assert rows[1]["ratio_to_above"] == pytest.approx(0.75) and rows[1]["status"] == "IRREGULAR"


def test_screen_missing_stiffness_is_not_evaluated_and_profiles_stay_separate():
    profiles = sp.profiles_from_rows(_rows([None, 100, 100]) + _rows([100, 100, 100], case="B"))
    result = sp.screen(profiles)
    a = {r["storey"]: r["status"] for r in result["rows"] if r["case"] == "A"}
    assert a == {1: "NOT EVALUATED", 2: "PASS", 3: "TOP STOREY"}
    assert result["overall"] == "NO SOFT STOREY IN EVALUATED STOREYS"


def test_publish_writes_every_output(tmp_path):
    pytest.importorskip("matplotlib")
    from components.validation.storey_stiffness_report import COLUMNS, publish
    result = sp.screen(sp.profiles_from_rows(_rows([50, 100, 100, 100, 100]) + _rows([100] * 5, axis="Y")))
    paths = publish(result, dict(label="unit", route="storey table"), tmp_path)
    names = {p.name for p in paths}
    assert {"Storey_Stiffness.json", "Storey_Stiffness_Profile.csv", "Soft_Storeys.csv",
            "Storey_Stiffness_Profile.png"} <= names
    with (tmp_path / "Soft_Storeys.csv").open(encoding="utf-8-sig") as f:
        soft = list(csv.DictReader(f))
    assert len(soft) == 1 and soft[0]["storey"] == "1" and tuple(soft[0]) == COLUMNS
    data = json.loads((tmp_path / "Storey_Stiffness.json").read_text(encoding="utf-8"))
    assert "5.4.1.2" in data["read_first"] and data["result"]["overall"] == "SOFT STOREY FOUND"


def _launcher(*args):
    return subprocess.run([sys.executable, str(ROOT / "41_STOREY_STIFFNESS.py"), *args], cwd=ROOT,
                          capture_output=True, text=True, timeout=300)


def test_launcher_reads_launcher_40_storey_table(tmp_path):
    pytest.importorskip("matplotlib")
    table = tmp_path / "Storey_Response.csv"
    with table.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=STOREY_COLUMNS)
        w.writeheader()
        for variant, ks in (("AS_BUILT", [100, 100, 100, 100]), ("WALL_CRACKED_ULS", [60, 100, 100, 100])):
            for i, k in enumerate(ks):
                w.writerow(dict(variant=variant, direction="X", storey=i + 1, node=i + 10, height=3.0 * (i + 1),
                                force=1.0, displacement=0.01, drift_ratio=0.001, shear=1.0, stiffness=k))
    out = tmp_path / "out"
    done = _launcher("--table", str(table), "--out", str(out))
    assert done.returncode == 0, done.stderr
    assert "[41] SOFT STOREY FOUND: 1 soft storey rows" in done.stdout
    with (out / "Soft_Storeys.csv").open(encoding="utf-8-sig") as f:
        (soft,) = list(csv.DictReader(f))
    assert soft["case"] == "WALL_CRACKED_ULS" and soft["storey"] == "1"


def test_launcher_table_requires_out(tmp_path):
    done = _launcher("--table", str(tmp_path / "x.csv"))
    assert done.returncode != 0 and "--table requires --out" in done.stderr
