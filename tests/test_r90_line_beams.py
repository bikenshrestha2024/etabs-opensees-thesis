"""The retained R90 beam model cannot share results with the old shell review."""

from collections import Counter

import pytest

from components.model import r90_line_beams as line
from components.ui.studio_line_beams import replace_headers
from components.ui.studio_member_groups import SIZED


def fixture_model(monkeypatch):
    source = {"nodes": {}, "diaphragms": [], "shells": []}
    plan, ties = {}, {}
    for i in range(100):
        z = 3.8 * (i + 1)
        row = {"ln_m": 2.0, "tw_m": 0.6, "depth_m": 1.5}
        for j, key in enumerate(("left", "mid", "right")):
            n = 6 * i + 2 * j + 1
            source["nodes"][str(n)] = [float(j), 0.0, z - 1.5]
            source["nodes"][str(n + 1)] = [float(j), 0.0, z]
            row[key + "_bottom"], row[key + "_top"] = n, n + 1
            if j != 1:
                ties[n, n + 1] = (n, n + 1, 601, 602)
        plan[str(i)] = row
    source["nodes"].update({"601": [-1, 0, 0], "602": [-1, 1, 0]})
    monkeypatch.setattr(line.hinge, "lintel_beam_hinge_plan", lambda *a, **kw: plan)
    monkeypatch.setattr(line.hinge, "_jamb_tie_nodes", lambda *a: ties)
    return source, {"new_nodes": {"700": [0.0, 1.0, 1.0]}}, ties


def test_r90_geometry_and_transfers(monkeypatch):
    model, wall, ties = fixture_model(monkeypatch)
    nodes, members, headers = line.line_inventory(model, wall)
    assert min(nodes) == 701 and len(nodes) == 400 and len(headers) == 100
    assert nodes[703] == nodes[704] == [1.0, 0.0, 3.05]
    assert Counter(v[0] for v in members.values()) == {
        "COUPLING BEAM": 200,
        "elastic joint": 100,
        "transfer arm": 600,
        "jamb tie": 200,
    }
    assert members[9000003] == ("elastic joint", "0", [703, 704])
    ties.popitem()
    with pytest.raises(ValueError, match="pier ties"):
        line.line_inventory(model, wall)


def test_studio_beam_replaces_only_the_headers(monkeypatch):
    model, wall, _ = fixture_model(monkeypatch)
    group = SIZED["COUPLING BEAM"]
    elements = [
        {"kind": "shell", "group": "COUPLING BEAM", "tag": i, "sec": 2}
        for i in range(200)
    ]
    elements.append({"kind": "shell", "group": "SHEAR WALL", "tag": 201, "sec": 1})
    project = {
        "nodes": [],
        "elements": elements,
        "structure_groups": {group: list(range(200))},
        "sections": [{"tag": 1, "t": 600}, {"tag": 2, "t": 600}],
    }
    trace = {
        "element_assignments": [
            {"selection_group": group, "source_object": str(i // 2)} for i in range(200)
        ]
        + [{}],
        "unrepresented": [],
    }
    replace_headers(project, trace, model, wall)
    assert project["sections"][0] == {"tag": 1, "t": 600}
    assert project["sections"][1]["h"] == 1500
    assert len(project["structure_groups"][group]) == 200
    assert Counter(el["kind"] for el in project["elements"]) == {
        "beam": 200,
        "shell": 1,
    }
    assert project["elements"][1]["nodes"] == [701, 703]
    assert trace["beam_review"] == "TBI"
