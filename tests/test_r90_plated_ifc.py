"""Isolated geometry and source binding for the P28 review."""

import json
from types import SimpleNamespace

import pytest

from components.ui import r90_plated_ifc as p


def test_core_does_not_plate_headers_or_repeat_shells():
    body = {
        "nodes": {"1": [1, 6, 0], "2": [3, 6, 0], "3": [3, 6, 3.8], "4": [1, 6, 3.8]},
        "shells": [
            {
                "nodes": [1, 2, 3, 4],
                "object": "12",
                "category": "SHEAR WALL",
                "properties": {"thickness": 0.6, "steel_plate_m": 0.028},
                "area": 7.6,
            }
        ],
    }
    pier = {"id": "S1", "source_shell_indices": [0]}
    (plate,) = p.core(body, [pier], {})
    assert plate.bodies[0].size == pytest.approx((2, 0.028, 3.8))
    assert plate.bodies[0].centre == pytest.approx((2, 6, 1.9))
    with pytest.raises(ValueError, match="header"):
        p.core(body, [pier], {"12": True})
    with pytest.raises(ValueError, match="Duplicate"):
        p.core(body, [pier, pier], {})
    with pytest.raises(ValueError, match="Unassigned"):
        p.core(body, [], {})
    body["shells"][0]["properties"]["steel_plate_m"] = 0.025
    with pytest.raises(ValueError, match="P28"):
        p.core(body, [pier], {})


def test_page_rejects_invalid_model_and_changed_overlay(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "_out", lambda root: tmp_path)
    model, config, _ = p.PINS["M0"]
    case = SimpleNamespace(
        root=tmp_path / "M0", model_sha256=model, config_sha256=config
    )
    assert p.page(case) is None
    files = {}
    for name in ("index.html", "P28_Plates.ifc", "P28_M0.ifc"):
        path = tmp_path / name
        path.write_text(name)
        files[name] = p.sha256_file(path)
    (tmp_path / "P28.json").write_text(json.dumps({"pins": p.PINS, "files": files}))
    assert p.page(case) == tmp_path / "index.html"
    case.config_sha256 = "other"
    assert p.page(case) is None
    case.config_sha256 = config
    (tmp_path / "P28_Plates.ifc").write_text("other plate")
    assert p.page(case) is None
