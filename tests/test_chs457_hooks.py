"""Geometry of the exterior CHS457 projections. [REF docs/validation/CHS457_HOOKS.md]"""

from pathlib import Path

import pytest

from components.nbc105 import chs457_hooks as h


def test_opposing_d25_may_share_plane_but_d32_must_be_separated():
    f = h.rc.Face
    d25 = h._planes(f(3, 25, 1), f(3, 25, 1), 0, 0)
    assert d25[1][0] == d25[1][1]
    d32 = h._planes(f(3, 32, 1), f(3, 32, 1), 0, 0)
    assert abs(d32[1][0] - d32[1][1]) >= 64
    assert d32[0] > d25[0]


def test_outer_bars_wrap_inner_bars():
    ext, run, gap = h._planes(h.rc.Face(14, 20, 2), h.rc.Face(10, 20, 2), 0, 0)
    assert run[0] - run[1] >= 45 and run[2] - run[3] >= 45
    assert gap >= 25
    assert ext >= max(run) + 10 + 56


def test_stagger_computes_face_loss():
    a = h.rc.Face(14, 20, 2)
    b = h.rc.Face(3, 32, 1)
    assert h._shift(a, b) == 90
    assert h._shift(b, a) == 57
    assert h._lanes(b, ((0, 16),))[1] >= 0


def test_inconsistent_receipts_rejected(tmp_path):
    trial = tmp_path / "Frame"
    trial.mkdir()
    (trial / "Ends.csv").write_text("node,level\n1,1\n")
    with pytest.raises(ValueError, match="receipt"):
        h._checked(trial, "Ends")


def test_published_trial():
    trial = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/Hooks"
    ends = h.rows(trial / "Ends.csv")
    assert len({(r["node"], r["axis"]) for r in ends}) == len(ends) == 550
    assert sum(int(r["level"]) == 25 for r in ends) == 22
    assert sum(float(r["old_D_kN"]) for r in ends) == pytest.approx(1705.2)
    assert all(
        float(r["min_tangent_margin_mm"]) > 0 and float(r["hook_gap_mm"]) >= 25
        for r in ends
    )
    assert all(r["release"].startswith("OPEN") for r in ends)
    assert sum(int(r["extension_mm"]) for r in ends) < sum(
        int(r["old_extension_mm"]) for r in ends
    )
    conflicts = h.rows(trial / "Conflicts.csv")
    assert len({r["node"] for r in conflicts}) == len(conflicts) == 350
    assert sum(int(r["exterior_axes"]) == 2 for r in conflicts) == 200

    assert sum(float(r["split_clear_mm"]) < 5 for r in ends) == 2
    assert {int(r["beam"]) for r in ends if float(r["split_clear_mm"]) < 5} == {
        303,
        311,
    }
    for row in ends:
        for k in ("top", "bottom"):
            assert (
                sum(map(int, row["split_" + k + "_bars"].split("/")))
                == h._face(row[k]).count
            )
    assert sum(float(r["split_D_kN"]) for r in ends) == pytest.approx(1724.4)


def test_rerun_tables_must_match_exactly(tmp_path):
    receipt = {"Ends": [{"node": 1, "x": 2.5}]}
    h.save(tmp_path / "Ends.csv", receipt["Ends"])
    assert h._checked(tmp_path, "Ends", receipt) == [{"node": "1", "x": "2.5"}]
    receipt["Ends"][0]["node"] = 2
    with pytest.raises(ValueError, match="frame receipt"):
        h._checked(tmp_path, "Ends", receipt)
