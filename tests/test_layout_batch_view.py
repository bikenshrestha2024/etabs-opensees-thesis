"""Offline batch monitor with concurrent writer tails and missing case files."""

import csv
import json
from pathlib import Path

import pytest

from tools.kobe_recovery import layout_batch_view as view


def sample(root: Path):
    folder = root / "Cube" / "XY"
    folder.mkdir(parents=True)
    data = {
        "updated": "2026-12-20T21:00:00+05:45",
        "message": "Check <status> & retry",
        "cases": [
            {
                "layout": "M6",
                "orientation": "XY",
                "directory": "Cube/XY",
                "accepted_s": 0.01,
                "status": "running",
                "elapsed_dynamic_s": 7.5,
                "failed_attempts": 2,
                "reason": "",
            }
        ],
    }
    with (folder / "Building_History.csv").open("w", newline="") as f:
        out = csv.writer(f)
        out.writerow(
            [
                "time_s",
                "roof_X_m",
                "roof_Y_m",
                "max_drift_X",
                "max_drift_Y",
                "base_Fx_kN",
                "base_Fy_kN",
                "base_Fz_kN",
            ]
        )
        out.writerows(
            [
                (0.0, 0, 0, 0, 0, 0, 0, 20),
                (0.005, -0.13579, 0.005, 0.001252, 0.002, -12500, 10, 20),
                (0.01, 0.001, -0.01937, 0.001, 0.0025, 11000, -20, 20),
                (0.02, 0.9977, 0, 0.01, 0, 2, 3, 20),
            ]
        )
        f.write(".03,.12,")
    receipt = {
        "layout": "M6",
        "orientation": "XY",
        "accepted_s": 0.01,
        "target_s": 40.94,
        "accepted_states": 3,
    }
    (folder / "Progress.json").write_text(json.dumps(receipt))
    return data


def test_stress_links_agree_across_cube_and_batch(tmp_path, monkeypatch):
    root = tmp_path / "Fitted_Kobe"
    data = sample(root)
    url = "../Joint_Review/Consistency/Review.html"
    report = root / url
    report.parent.mkdir(parents=True)
    report.touch()
    assert url not in view.render(data, root)
    report.write_text("Wall layers and lintels")
    for name in ("Wall_Scan.csv", "Coupling_Scan.csv", "Scan_Nodes.csv"):
        (root / "Cube/XY" / name).write_text("History")
    page = view.render(data, root)
    assert page.count(f'href="{url}"') == page.count("Stress checks") == 1
    assert 'href="Cube/XY/Wall_Scan.csv"' in page
    assert 'href="Cube/XY/Coupling_Scan.csv"' in page
    assert 'href="Cube/XY/Scan_Nodes.csv"' in page
    assert "Coupling_Events.json" not in page
    view.review.publish(root)
    cube = (root / "Cube.html").read_text(encoding="utf8")
    data_json = cube.split("const data=", 1)[1].split(", cases=data.cases", 1)[0]
    assert json.loads(data_json)["links"].count(url) == 1
    assert f'"{url}":"Stress checks"' in cube
    assert view.review.stress_file(root) == report.resolve()
    assert view.review.stress_file(root.with_name("Other")) is None
    # Simulate a Windows junction without requiring elevated symlink privileges.
    original = Path.resolve
    target = report.resolve()
    monkeypatch.setattr(
        Path,
        "resolve",
        lambda p: tmp_path / "external.html" if p == target else original(p),
    )
    assert view.review.stress_file(root) is None
    assert url not in view.render(data, root)


def test_partial_response_and_links(tmp_path):
    data = sample(tmp_path)
    (tmp_path / "Cube.html").touch()
    (tmp_path / "Wall_Basis.xlsx").touch()
    (tmp_path / "Cube" / "XY_attempts.csv").touch()
    data["cases"][0]["reason"] = "DYNAMIC"
    page = view.render(data, tmp_path)
    assert "DYNAMIC" not in page
    assert page.index('class="case running"') < page.index('class="case waiting"')
    assert page.count('class="case ') == 14
    assert "Check &lt;status&gt; &amp; retry" in page
    assert "Partial" in page and "-135.79" in page and "-19.37" in page
    assert "-12,500" in page and "0.1252" in page and "0.2500" in page
    assert "997.70" not in page
    for path in (
        "Cube.html",
        "Wall_Basis.xlsx",
        "Cube/XY/Building_History.csv",
        "Cube/XY_attempts.csv",
    ):
        assert f'href="{path}"' in page
    assert "Wall_Basis.docx" not in page
    assert "Native_Device_History.csv" not in page
    assert "7.50" in page


@pytest.mark.parametrize(
    "issue",
    [
        "missing",
        "wrong_axis",
        "count",
        "clock",
        "nonfinite",
        "wrong_path",
        "missing_end",
        "fake_complete",
    ],
)
def test_bad_history_does_not_hide_the_queue(tmp_path, issue):
    data = sample(tmp_path)
    case = data["cases"][0]
    path = tmp_path / "Cube/XY/Progress.json"
    history = path.with_name("Building_History.csv")
    receipt = json.loads(path.read_bytes())
    if issue == "missing":
        history.rename(path.with_suffix(".bak"))
    elif issue == "wrong_axis":
        receipt["orientation"] = "YX"
    elif issue == "count":
        receipt["accepted_states"] = 5
    elif issue == "clock":
        receipt["accepted_s"] = 0.005
    elif issue == "nonfinite":
        history.write_text(history.read_text().replace("-0.13579", "nan"))
    elif issue == "wrong_path":
        case["directory"] = "../Primary/XY"
    elif issue == "missing_end":
        case["accepted_s"] = receipt["accepted_s"] = 0.009
    elif issue == "fake_complete":
        case["status"] = "complete"
    path.write_text(json.dumps(receipt))
    page = view.render(data, tmp_path)
    assert page.count('class="case ') == 14
    assert "Check" in page and "-135.79" not in page
    assert "../Primary" not in page and "0 / 14" in page


def test_no_cases_and_held_reason(tmp_path):
    data = {"cases": [], "updated": "2026-12-21", "message": ""}
    page = view.render(data, tmp_path)
    assert page.count('class="case ') == 14 and "0 / 14" in page
    data["cases"].append(
        {
            "layout": "M0",
            "orientation": "YX",
            "status": "held",
            "directory": "Layouts/M0/YX",
            "accepted_s": 0,
            "elapsed_dynamic_s": 0,
            "failed_attempts": 0,
            "reason": "<script>launch</script>",
        }
    )
    page = view.render(data, tmp_path)
    assert "&lt;script&gt;launch&lt;/script&gt;" in page
    assert "<script>launch</script>" not in page


def test_completed_receipt_and_cache_refresh(tmp_path):
    data = sample(tmp_path)
    assert "-135.79" in view.render(data, tmp_path)
    folder = tmp_path / "Cube/XY"
    path = folder / "Progress.json"
    receipt = json.loads(path.read_bytes())
    receipt.update(
        accepted_s=40.94,
        accepted_states=4,
        full_record=True,
        status="FULL SOLVER COMPLETE",
    )
    path.write_text(json.dumps(receipt))
    history = folder / "Building_History.csv"
    history.write_text(history.read_text().replace("0.02,0.9977", "40.94,0.9977"))
    data["cases"][0].update(status="complete", accepted_s=40.94)
    page = view.render(data, tmp_path)
    assert "1 / 14" in page and "997.70" in page and "-135.79" not in page


def test_failed_receipt_suppresses_stale_peaks(tmp_path):
    data = sample(tmp_path)
    p = tmp_path / "Cube/XY/Progress.json"
    p.write_text(json.dumps({**json.loads(p.read_bytes()), "status": "FAILED"}))
    html = view.render(data, tmp_path)
    assert "-135.79" not in html and "Check history" in html
