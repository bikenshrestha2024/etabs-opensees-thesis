"""Retained M5 transfer replay, including the unresolved ESM sensitivity."""
import csv

import numpy as np
import pytest

from components.nbc105 import r90_columns as proposal
from components.sections.retained_fvd import REPORT


def table(name):
    with (REPORT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_mixed_bar_geometry_and_confinement():
    cage = proposal.section()
    assert cage.area == pytest.approx(62329.198247)
    assert .0398 < cage.area / 1250**2 < .04
    assert cage.gap == 40
    assert set(cage.points) == {(float(a["x_mm"]), float(a["y_mm"]), float(a["diameter_mm"]) / 2)
                                for a in table("R90Bars")}
    checks = proposal.transverse(dict(V_analysis_kN=642, V_capacity_kN=745), 3800)
    assert checks["cell_mm"] == 300
    assert checks["ash_provided_mm2"] > checks["ash_needed_mm2"] == 135
    assert checks["shear_use"] < 1


def test_saved_pairs_reproduce_and_keep_separate():
    columns = table("R90Columns")
    assert len(columns) == 48
    assert len(table("R90Joints")) == 96
    for method in ("MRSM", "ESM"):
        rows = [r for r in columns if r["method"] == method]
        assert sorted(int(r["storey"]) for r in rows) == sorted(list(range(1, 13))*2)
        assert max(float(r["ordinary_use"]) for r in rows) < 1
        targets = [r for r in rows if r["storey"] == "12"]
        assert {r["column"] for r in targets} == {"90", "110"}
        for row in targets:
            vector = np.array([[-float(row["compression_kN"]), float(row["My_kNm"]), float(row["Mz_kNm"])]])
            value, = proposal.interaction(vector, 3800)
            assert value == pytest.approx(float(row["envelope_use"]))
            if method == "MRSM":
                assert float(row["before_capped"]) > 1
                assert value == pytest.approx(.987377, abs=1.e-6)
            else:
                assert value > 1.8 and float(row["capped_use"]) < 1


def test_missing_segments_and_unbounded_actions_stop_replay():
    with pytest.raises(ValueError, match="missing transfer"):
        list(proposal.lines([]))
    with pytest.raises(ValueError, match="incomplete stack"):
        list(proposal.lines([dict(column=col, storey=12, z_m=41.8, x_m=x, y_m=0)
                             for x, col in enumerate(("90", "110"))]))
    with pytest.raises(ValueError, match="outside"):
        proposal.interaction(np.array([[40000., 0., 0.]]), 3800)
