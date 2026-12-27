"""The published page of one finished run. No solver is started. [REF docs/source/tests/test_run_page.py.md]"""
import csv
import json

import pytest

from components.nonlinear_time_history import record_demands, result_book, run_page
from test_result_book import _run


def row(check, use, storey=1, member="a", limit=1.):
    return dict(check=check, storey=storey, member=member, demand=use * limit, limit=limit, use=use)


ROWS = [row("drift", .5, 2, "X"), row("beam_shear", .7, 1, "b7", 1000.), row("beam_shear", .9, 2, "b9", 1000.), row("brace_tension", 1.1, 1, "12", 8000.)]


@pytest.fixture
def finished(tmp_path):
    folder = _run(tmp_path / "run", scale=2.)
    (folder / "Inputs.json").write_text(json.dumps(dict(layout="M1", model_sha256="a" * 64, plan=dict(
        event="Kobe", orientation="XY", limit_state="ULS", level="ELASTIC_TOWER", damping_percent=2.5, start_s=1.28, duration_s=7.5, peak_part=1))))
    return result_book.load_run(folder)


def test_a_page_holds_every_check_with_its_place_and_source(finished, tmp_path):
    archive = dict(url="https://example.org/window_01_M1.zip", sha256="b" * 64, bytes=5_000_000)
    values = run_page.write(finished, ROWS, tmp_path / "Runs" / "01_M1_Kobe_XY", archive=archive)
    names = {p.name for p in (tmp_path / "Runs" / "01_M1_Kobe_XY").iterdir()}
    assert {"README.md", "Checks.csv", "Use_By_Storey.csv", "Values.json", "01_Use.png", "02_Drift.png", "03_Top_Movement.png"} <= names
    text = (tmp_path / "Runs" / "01_M1_Kobe_XY" / "README.md").read_text(encoding="utf-8")
    assert "Every deciding check is met" in text and "0.90" in text and "b9" in text and record_demands.CHECKS["beam_shear"].basis in text
    assert archive["url"] in text and "b" * 64 in text and "no design approval" in text and str(tmp_path) not in text
    assert values["highest_use"] == .9 and values["highest_check"] == "beam_shear"                    # a side value of 1.1 does not decide
    checks = list(csv.DictReader((tmp_path / "Runs" / "01_M1_Kobe_XY" / "Checks.csv").open(encoding="utf-8-sig")))
    assert [(c["check"], c["counts"], c["storey"]) for c in checks] == [("drift", "decides", "2"), ("beam_shear", "decides", "2"), ("brace_tension", "side value", "1")]
    storeys = list(csv.DictReader((tmp_path / "Runs" / "01_M1_Kobe_XY" / "Use_By_Storey.csv").open(encoding="utf-8-sig")))
    assert [(s["storey"], s["beam_shear"], s["drift"]) for s in storeys] == [("1", "0.7", ""), ("2", "0.9", "0.5")]


def test_a_check_above_its_limit_is_named_first(finished, tmp_path):
    values = run_page.write(finished, ROWS + [row("coupling_turn", 1.2, 4, "c3")], tmp_path / "page")
    text = (tmp_path / "page" / "README.md").read_text(encoding="utf-8")
    assert "Above the limit" in text and "Every deciding check is met" not in text and values["above"] == ["coupling_turn"]


def test_the_list_of_runs_is_made_from_the_pages(finished, tmp_path):
    for name in ("02_M1_Kobe_XY", "01_M1_Kobe_XY"):
        run_page.write(finished, ROWS, tmp_path / "Runs" / name)
    assert run_page.write_list(tmp_path / "Runs", tmp_path / "Runs.csv", total=133) == 2
    text = (tmp_path / "Runs" / "README.md").read_text(encoding="utf-8")
    assert "2 of 133" in text and text.index("01_M1_Kobe_XY/README.md") < text.index("02_M1_Kobe_XY/README.md")
    rows = list(csv.DictReader((tmp_path / "Runs.csv").open(encoding="utf-8")))
    assert len(rows) == 2 and rows[0]["layout"] == "M1" and rows[0]["members"] == "All deciding checks inside their limits" and float(rows[0]["top_X_mm"]) > 0
