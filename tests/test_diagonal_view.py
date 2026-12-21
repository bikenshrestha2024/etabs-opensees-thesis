"""Work point and offline rendering checks for the layout explorer."""

import csv
import json

import pytest

from tools.kobe_recovery import diagonal_view as view


def model():
    return {
        "nodes": {
            "1": [0, 6, 45.6],
            "2": [6, 6, 49.4],
            "3": [6, 6, 45.6],
            "4": [0, 6, 49.4],
        },
        "frames": [
            {"object": "57", "category": "BRACE", "nodes": [1, 2]},
            {"object": "58", "category": "BRACE", "nodes": [3, 4]},
        ],
    }


def test_x_or_host_is_exclusive():
    doc = model()
    (steel,) = view.bays(doc, [])
    assert steel["steel"] and steel["level"] == 13
    links = [
        {
            "source_frame": f["object"],
            "nodes": f["nodes"],
            "bay": "3-BC",
            "storey": 13,
            "axis": "X",
        }
        for f in doc["frames"]
    ]
    (host,) = view.bays(doc, links)
    assert not host["steel"] and host["label"] == "3-BC"
    with pytest.raises(ValueError):
        view.bays(doc, links[:1])
    links[0]["nodes"] = [1, 4]
    with pytest.raises(ValueError):
        view.bays(doc, links)


def test_midpoints_and_slope_are_in_model_coordinates():
    (bay,) = view.bays(model(), [])
    assert bay["lo"] == [0, 6, 45.6]
    assert bay["hi"] == [6, 6, 49.4]
    assert bay["mid"] == [[3, 6, 45.6], [3, 6, 49.4]]
    doc = model()
    doc["frames"].pop()
    with pytest.raises(ValueError):
        view.bays(doc, [])


def test_report_is_offline_and_safely_encodes_labels():
    html = view.render({"M0": "</script><script>unsafe"})
    assert "</script><script>unsafe" not in html
    assert 'href="Review.html"' in html
    assert "https://" not in html and "<script src=" not in html
    assert "Inverted V" in html and "Twin" in html


def test_modal_view_coefficients_and_apex_source(tmp_path):
    directory = tmp_path / "Check/M6"
    directory.mkdir(parents=True)
    with (directory / "Ranking.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "cd", "drift", "force"])
        for name in view.ds.TYPES:
            for value in [5471] if name == "Crossed" else reversed(view.ds.SIZES):
                w.writerow([name, value, 0.85, 2000])
    path = tmp_path / "Apex/Bases/M6/Basis.json"
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    for direction in ("V", "Inverted"):
        for size in (5471, 6000, 6200):
            d = (
                tmp_path
                / "Apex/M6"
                / (direction if size == 5471 else f"{direction}_{size}")
            )
            d.mkdir(parents=True)
            data = {
                "layout": "M6",
                "direction": direction,
                "source": view.s.sha(path),
                "results": [
                    {
                        "cd": size,
                        "drift": 0.87,
                        "force": 2111,
                        "apex": {"Fz_kN": -601, "apex": 9582},
                    }
                ],
            }
            (d / "Report.json").write_text(json.dumps(data))
    screens = view.screened(tmp_path, "M6")
    assert len(screens) == 11
    assert [x["cd"] for x in screens["TwinIn"]] == list(view.ds.SIZES)
    assert screens["A"][-1]["vertical"] == -601
    assert screens["V"][-1]["cd"] == 6200
    path.write_text("changed")
    with pytest.raises(ValueError, match="midpoint"):
        view.screened(tmp_path, "M6")
