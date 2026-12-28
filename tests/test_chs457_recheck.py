"""Guard the published M45 and net wall trial. [REF docs/validation/CHS457_RECHECK.md]"""

from math import sqrt
from pathlib import Path

import pytest

from components.nbc105 import chs457_recheck as review
from components.nbc105 import chs457_report as report
from components.nbc105.p28_linear import NAMES, rows

PUBLIC = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457"


def test_matched_runs_and_net_demand():
    folder = PUBLIC / "Recheck"
    from components.nbc105 import chs457_bars
    assert report._more(PUBLIC) == {**review.links(), **chs457_bars.links()}
    assert 'id="rerun"' in review.render(PUBLIC, report._table, False)
    matched = rows(folder / "Matched.csv")
    assert [r["layout"] for r in matched] == list(NAMES)
    for r in matched:
        assert r["reference_files_matched"] == r["alternative_files"] == "112"
        assert r["initial_cases"] == "8" and r["spectra"] == "12"
        assert r["M45_trial"] != r["M60_trial"]
    cases = rows(folder / "WallCases.csv")
    esm = [r for r in cases if r["action"] == "ESM_ULS"]
    assert [int(r["M45_over"]) for r in esm] == [0, 0, 0, 3, 0, 3, 0]
    assert [int(r["M60_net_over"]) for r in esm] == [0, 0, 0, 3, 0, 0, 0]
    assert all(r["M60_over"] == "0" for r in cases if r["action"] != "IS_INITIAL")
    signed = rows(folder / "Transfer_Walls.csv")
    crit = [r for r in signed if float(r["need_kN"]) > 0]
    assert len(crit) == 3
    for r in crit:
        assert r["layout"] == "M3" and r["release"] == "OPEN"
        v = sum(float(r[k]) for k in ("RC_kN", "plate_kN", "corner_kN"))
        assert v == pytest.approx(float(r["total_kN"]))
        assert abs(v) - 0.62 * sqrt(60) * 572 * 4800 / 1000 == pytest.approx(
            float(r["need_kN"])
        )
    assert max(float(r["need_kN"]) for r in crit) == pytest.approx(105.2961623)
    web = rows(folder / "Web.csv")
    for grade, old, net in (("45", 6, 6), ("60", 0, 3)):
        data = [
            r for r in web if r["grade_MPa"] == grade and r["action"] != "IS_INITIAL"
        ]
        assert len(data) == 9450
        for key, count in (("gross", old), ("net_all", net), ("bonded", 0)):
            uses = [r[key + "_area_index"] for r in data]
            assert uses.count("SECTION") == count
            assert max(float(v) for v in uses if v != "SECTION") < 1


def test_no_partial_comparison(tmp_path, monkeypatch):
    assert not report._more(tmp_path)
    (tmp_path / "Recheck").mkdir()
    with pytest.raises(ValueError, match="incomplete comparison"):
        report._more(tmp_path)
    source = review.rows

    def wrong(path):
        data = source(path)
        if path.name == "WallCases.csv":
            data[-1] = data[0]
        return data

    monkeypatch.setattr(review, "rows", wrong)
    with pytest.raises(ValueError, match="case set"):
        review.render(PUBLIC, report._table, False)
