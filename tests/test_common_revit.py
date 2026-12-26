"""Revit files of the study with the common sizes. [REF docs/source/components/ui/common_revit.py.md]"""

import re
from types import SimpleNamespace

import numpy as np
import pytest

from components.model.common_sections import PLATE, RIBS_MM
from components.ui import common_revit as common
from components.ui import element_sizes
from components.ui import r90_revit as rev


def _nodes(points):
    return {str(i): list(p) for i, p in enumerate(points, 1)}


def _model():
    """One column, one beam, one steel leg, one floor panel and one wall panel of the first storey."""
    points = [(0, 0, 0), (0, 0, 3.8), (6, 0, 3.8), (3, 0, 0), (0, 6, 3.8), (6, 6, 3.8), (0, 9, 0), (6, 9, 0), (6, 9, 3.8), (0, 9, 3.8)]
    frame = lambda name, kind, a, b, size, section: dict(object=name, category=kind, nodes=[a, b], start=0, end=1, physical_width_m=size[0], physical_depth_m=size[1],
                                                         length=float(np.linalg.norm(np.subtract(points[b - 1], points[a - 1]))), properties=dict(section=section))
    frames = [frame("1", "COLUMN", 1, 2, (1.1, 1.1), "1100*1100"), frame("2", "BEAM", 2, 3, (.48, 1.), "480*1000"),
              frame("3", "BRACE", 4, 2, (.35, .35), "350*350*16 SHS ribs 84*15")]
    shells = [dict(object="4", category="FLOOR", nodes=[2, 3, 6, 5], area=36., properties=dict(thickness=.14)),
              dict(object="5", category="SHEAR WALL", nodes=[7, 8, 9, 10], area=22.8, properties=dict(thickness=.6, steel_plate_m=PLATE))]
    return dict(nodes=_nodes(points), frames=frames, shells=shells, supports=["1"])


def _parts(monkeypatch):
    monkeypatch.setattr(rev, "lintel_beam_hinge_plan", lambda *a, **k: {})
    case = SimpleNamespace(payload=_model(), root=None, model_sha256="a", config_sha256="b")
    return {p.kind: p for p in rev.members(case, layout=dict(legs=0), plate=PLATE, ribs=tuple(v / 1000 for v in RIBS_MM))}


def test_the_parts_have_the_common_sizes(monkeypatch):
    parts = _parts(monkeypatch)
    assert parts["BRACE"].section == "SHS350x350x16 4 ribs 84x15" and parts["PLATE"].section == "Steel 28 mm"
    ribs = [b.size for b in parts["BRACE"].bodies if .084 in b.size[:2]]
    assert len(ribs) == 4 and all(sorted(s[:2]) == [.015, .084] for s in ribs)
    leg = np.array(parts["BRACE"].bodies[2].centre) - (np.array((3, 0, 0)) + (0, 0, 3.8)) / 2
    assert np.linalg.norm(leg) == pytest.approx(.175 + .042)
    # Plate and the concrete on both sides fill the wall exactly once.
    wall = parts["WALL"].bodies
    assert parts["PLATE"].bodies[0].size[1] == PLATE and sum(b.size[1] for b in wall) + PLATE == pytest.approx(.6)
    assert abs(wall[0].centre[1] - 9) - wall[0].size[1] / 2 == pytest.approx(PLATE / 2)


def test_the_older_study_keeps_its_sizes():
    a, b, across = np.array((0., 0, 0)), np.array((3., 0, 3.8)), np.array((0., 1, 0))
    assert rev.brace_bodies(a, b, across, False)[2].size[:2] == (.09, .014)


def test_a_file_names_its_layout_and_has_whole_references(monkeypatch, tmp_path):
    path = common.write_ifc(tmp_path, "M1", _parts(monkeypatch).values())
    text = path.read_text("ascii")
    assert path.name == "Common_M1.ifc" and "R90" not in text and "Common_M1.ifc" in text
    assert text.count("=IFCWALL(") == text.count("=IFCPLATE(") == text.count("=IFCSLAB(") == 1
    assert set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text))


def test_only_a_matching_export_opens(monkeypatch, tmp_path):
    case = SimpleNamespace(root=tmp_path / "M1", model_sha256="a", config_sha256="b", payload=dict(shells=[]))
    monkeypatch.setattr(common, "folder", lambda root: tmp_path)
    assert common.page(case) is None
    (tmp_path / "Common_M1.ifc").write_text("geometry")
    common.write_index(tmp_path, [dict(layout="M1", model="a", config="b", braces=20, dampers=0, objects=5)])
    assert common.page(case) == tmp_path / "index.html"
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    monkeypatch.setattr("components.ui.opensees_studio_module._same_case", lambda c: c)
    element_sizes.open_plated_ifc(case)
    assert opened == [(tmp_path / "index.html").as_uri()]
    (tmp_path / "Common_M1.ifc").write_text("other")
    assert common.page(case) is None
    case.model_sha256 = "c"
    with pytest.raises(ValueError, match="common_revit"):
        element_sizes.open_plated_ifc(case)


def test_other_sizes_are_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(common, "case_differences", lambda root: ["Beams: 500*1000 instead of 480*1000"])
    with pytest.raises(ValueError, match="500"):
        common.export(SimpleNamespace(root=tmp_path / "M1"), tmp_path)
