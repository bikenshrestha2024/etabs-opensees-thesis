"""Saved Trial 3 diagonal force and layout checks. [REF docs/source/tests/test_transfer_beams.py.md]"""
import csv
import json
from pathlib import Path

import pytest

from components.ui.transfer_beams import evaluate

ROOT = Path(__file__).resolve().parents[1] / "docs/validation"


@pytest.fixture(scope="module")
def rows():
    design = json.loads((ROOT / "20261231_BEAM_BARS/Tables/WallAndHeader.json").read_bytes())
    bars = {b["beam"]: b["diagonal_hoops_mm"] for b in design["coupling_beams"]}
    with (ROOT / "20261231_FINAL_RUNS/Evidence/Coupling.csv").open(encoding="utf-8-sig") as stream:
        return [dict(r, **dict(zip(("hoop_mm", "pitch_mm", "sets"), bars[r["opening"]])))
                for r in csv.DictReader(stream)]


def test_reproduces_installed_transfer_separately_from_rotation(rows):
    check = evaluate(rows)
    assert len(check) == 100
    assert sum(r["Windows"] for r in check) == len(rows)
    s = next(r for r in check if r["Beam"] == "469")
    assert s["Ratio"] >= 1.31177
    assert s["Reduced D/C"] == pytest.approx(s["Ratio"]/.87)
    assert s["Installed"].startswith("14Ø32")
    assert s["Outer reach (mm)"] == pytest.approx(1819.978, abs=.001)
    assert s["Required A (mm²)"] >= 14769.90
    assert all(not any(key.startswith("Option") for key in r) for r in check)
    assert all(r["Acceptance"] == "Open" for r in check)


def test_roof_and_projected_lengths(rows):
    check = evaluate(rows)
    s = next(r for r in check if r["Storey"] == 18)
    assert s["Outer reach (mm)"] == pytest.approx(1918.768, abs=.001)
    assert s["Along bar (mm)"] > 1920
    roof = max((r for r in check if r["Storey"] == 25), key=lambda r: r["Ratio"])
    assert "Along bar" in s["Finding"]
    assert sum(x["Along bar (mm)"]>1920 for x in check)==28
    assert roof["Width (mm)"] == 128
    assert roof["Cover (mm)"] >= 40
    assert roof["Outer reach (mm)"] < 1920
    assert roof["Reduced D/C"] == pytest.approx(roof["Demand (kN)"] / roof["0.87Vn (kN)"])


def test_rejects_mixed_operands_duplicates_and_bad_details(rows):
    r = rows[0]
    for bad in [dict(r, N_kN=1e5), dict(r, ratio=float("nan")), dict(r, pitch_mm=110),
                dict(r, bars=3), dict(r, design_kN=0)]:
        with pytest.raises(ValueError):
            evaluate([bad])
    with pytest.raises(ValueError):
        evaluate([r, r])
