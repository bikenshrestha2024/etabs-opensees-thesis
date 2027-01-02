"""Saved cut and fixed-action wall sensitivities. [REF docs/source/tests/test_transfer_walls.py.md]"""
import csv
import math
from pathlib import Path

import pytest

from components.ui.transfer_walls import evaluate


@pytest.fixture(scope="module")
def evidence():
    path = Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS/Evidence/Piers.csv"
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_installed_plate_and_net_concrete_sensitivity(evidence):
    results = evaluate(evidence)
    assert len(results) == len(evidence) == len({(r["Run"], r["Pier"]) for r in results})
    schedule = {}
    for r in results:
        t = r["Installed (mm)"]
        assert t == schedule.setdefault(r["Storey"], t)
        assert t == (55 if r["Storey"]<=5 else 36)
        cap = (600 - t) * .8 * r["L (mm)"] * .62 * math.sqrt(45) / 1000
        assert r["RC excess (kN)"] == pytest.approx(max(0., r["RC (kN)"] - cap))
        assert "residual" in r["Review"]
        assert "Option (mm)" not in r and "Divert (kN)" not in r
    assert list(sorted(schedule)) == list(range(1, 26))
    assert all(schedule[i] >= schedule[i + 1] for i in range(1, 25))


def test_retain_distinct_peaks_and_original_exceedances(evidence):
    rows = [v for v in evidence if v["run"] == "OutriggerBeamsT3_M0_Northridge_XY_ULS_1"
            and v["pier"] == "X6_Z24-26.5_X16-18"]
    original = dict(rows[0])
    r, = evaluate(rows)
    assert rows[0] == original
    assert r["RC ratio"] == pytest.approx(1.60899086)
    assert r["Plate ratio"] == pytest.approx(.44961757)
    assert r["RC excess (kN)"] == pytest.approx(r["RC (kN)"] - r["RC limit (kN)"])
    assert r["RC time (s)"] == pytest.approx(5.885)
    assert r["Need time (s)"] == pytest.approx(4.6675)
    assert r["Plate time (s)"] == pytest.approx(4.685)


def test_unmatched_missing_and_duplicate_rows_rejected(evidence):
    sample = evidence[0]
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate([sample, sample])
    for key, bad in [("plate_mm", 12), ("rc_limit_kN", 0), ("rc_ratio", "nan"),
                     ("plate_time_s", -1), ("required_mm", "inf"), ("pier", "unknown")]:
        with pytest.raises(ValueError):
            evaluate([{**sample, key: bad}])
    with pytest.raises(ValueError, match="Mismatched"):
        evaluate([dict(sample, required_mm=100, plate_ratio=.5)])
