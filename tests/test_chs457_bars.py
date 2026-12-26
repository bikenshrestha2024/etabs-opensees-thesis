"""Shared schedule and material identity checks. [REF docs/validation/CHS457_BARS.md]"""

from pathlib import Path

import pytest

from components.nbc105 import chs457_bars as bars
from components.nbc105.chs457_report import _table

OUT = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457"


def test_storey_panel():
    html = bars.render(OUT, _table)
    assert html.count("data-floor=") == 25
    assert 'id="m45-bars"' in html
    assert "6 gross ULS ESM" in html
    for key in bars.links():
        for stem in bars.links()[key][1]:
            assert (OUT / key / (stem + ".csv")).is_file()


@pytest.mark.parametrize(
    "file,field",
    [
        ("Reactions45/Materials.csv", "trial"),
        ("ColumnBars/Summary.csv", "layout"),
        ("WallBars/Schedule.csv", "pier"),
    ],
)
def test_wrong_or_duplicated_sources_rejected(monkeypatch, file, field):
    raw = bars.rows

    def read(path):
        data = raw(path)
        if path == OUT / file:
            data[0][field] = data[-1][field] if field != "layout" else "M9"
        return data

    monkeypatch.setattr(bars, "rows", read)
    with pytest.raises(ValueError):
        bars._tables(OUT)
