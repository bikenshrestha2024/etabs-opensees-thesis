from types import SimpleNamespace
import json

import pytest

from components.ui import etabs_grid_display as grids


def make_capture(path, edb="edb"):
    """Small Cartesian API fixture with an offset and quarter-turn grid."""
    legacy = [2., 3., 90., "Cartesian", 2, 2, ["A", "C"], ["1", "2"], [0., 4.], [0., 6.],
              [True, True], [True, False], ["b", "b"], ["a", "a"], 0]
    detailed = [None]*18 + [0, 0]
    path.write_text(json.dumps({"source_edb_sha256": edb, "units": "m",
                                "grids": {"G1": {"grid": legacy, "cartesian": detailed}}}), encoding="utf-8")
    return path


def test_grid_keeps_local_labels_and_transforms_only_the_display(tmp_path):
    case = SimpleNamespace(root=tmp_path, model_sha256="model", source_edb_sha256="edb")
    assert grids.load_grid(case) is None
    grids.link_native_grid(case, make_capture(tmp_path / "capture.json"))
    overlay = grids.load_grid(case)
    global_system, named_system = grids.portable_grid_systems(overlay)
    assert global_system == {"name": "Global"}
    assert named_system["coord"] == {"origin": [2., 3., 0.], "rotation_deg": [0., 0., 90.]}
    assert named_system["grid"]["x_grid_lines"][1]["id"] == "C"
    lines = {label: (start, end, bubbles) for label, start, end, bubbles in grids.plan_segments(overlay)}
    assert list(lines) == ["A", "C", "1"]
    start, end, bubbles = lines["A"]
    assert start == pytest.approx((3., 3., 0.))
    assert end == pytest.approx((1., 3., 0.))
    assert bubbles == (end,)
    assert lines["1"][2] == (lines["1"][0],)


def test_grid_rejects_a_capture_from_a_different_edb(tmp_path):
    case = SimpleNamespace(root=tmp_path, model_sha256="model", source_edb_sha256="expected")
    with pytest.raises(ValueError, match="must match"):
        grids.link_native_grid(case, make_capture(tmp_path / "wrong.json"))
    assert grids.load_grid(case) is None


def test_grid_rejects_a_stale_sidecar_even_with_the_same_model_filename(tmp_path):
    case = SimpleNamespace(root=tmp_path, model_sha256="model", source_edb_sha256="edb")
    grids.link_native_grid(case, make_capture(tmp_path / "capture.json"))
    case.source_edb_sha256 = "different-edb"
    with pytest.raises(ValueError, match="different source or model"):
        grids.load_grid(case)
