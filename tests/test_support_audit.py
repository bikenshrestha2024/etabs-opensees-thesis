"""Offline incidence checks for Trial F. [REF tools/preview50_sizing/README.md]"""

import hashlib
import json

import pytest

from tools.preview50_sizing import support_audit as a


def test_pier_run_needs_shared_nodes_and_stops_at_opening():
    edges = {
        1: {(0, 1): (2, 1.2, "A")},
        2: {(0, 1): (3, 0.8, "B")},
        4: {(0, 1): (5, 2.0, "C")},
    }
    assert a._run(edges, 1, (0, 1)) == (2.0, "A B")
    with pytest.raises(ValueError):
        a._run(edges, 1, (1, 1))
    edges[3] = {(0, 1): (1, 2.0, "D")}
    with pytest.raises(ValueError):
        a._run(edges, 1, (0, 1))


def test_bar_projection_uses_outer_surface_and_thicker_adjacent_plate():
    face = [[x, 400, 40] for x in [-282, -141, 0, 141, 282]]
    bars = face + [[x, -y, d] for x, y, d in face] + [[275, 0, 16]]
    data = a._strip(bars, [5, 40, 1], 600, [36, 45], 40)
    assert data["min_offset_mm"] == 42.5 and data["max_offset_mm"] == 240
    assert (data["outside_cover"], data["in_plate"], data["in_strip"]) == (2, 1, 2)
    with pytest.raises(ValueError):
        a._strip(bars[:-2], [5, 40, 1], 600, [36], 40)


def test_wall_plate_must_match_both_assignment_and_level():
    shell = dict(object="98", properties=dict(thickness=0.6, steel_plate_m=0.055))
    core = dict(plate_schedule_mm=[55, 50], plate_by_object_mm={"98": 55})
    assert a._wall(shell, core, 1) == (600, 55)
    with pytest.raises(ValueError):
        a._wall(shell, core, 2)
    core["plate_by_object_mm"]["98"] = 50
    with pytest.raises(ValueError):
        a._wall(shell, core, 1)


@pytest.mark.parametrize(
    "count,step,diameter,in_strip,outside",
    [
        (9, 141, 40, 2, 6),
        (5, 282, 40, 0, 4),
        (7, 268 / 3, 32, 4, 2),
        (5, 134, 32, 2, 2),
    ],
)
def test_straight_face_limits(count, step, diameter, in_strip, outside):
    bars = [
        [(i - count // 2) * step, z, diameter]
        for z in (-450, 450)
        for i in range(count)
    ]
    data = a._strip(bars, [count, diameter, 1], 600, [36], 40)
    assert data["outside_cover"] == outside and data["in_plate"] == 1
    assert data["in_strip"] == in_strip


def test_geometry_reader_also_checks_bytes_after_shells(tmp_path):
    cfg = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    cfg.write_bytes(b"{}")
    target = {"config": hashlib.sha256(cfg.read_bytes()).hexdigest()}
    path = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    obj = dict(
        config_sha256=target["config"],
        nodes={},
        frames=[],
        shells=[],
        gravity=dict(f=1),
    )
    path.write_bytes(json.dumps(obj, indent=2).encode())
    target["model_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    data, _ = a._model(tmp_path, target)
    assert data["nodes"] == {} and data["gravity"] == {}
    obj["gravity"]["f"] = 2
    path.write_bytes(json.dumps(obj, indent=2).encode())
    with pytest.raises(ValueError, match="Model changed"):
        a._model(tmp_path, target)


def test_coincident_shell_without_shared_point_id_does_not_receive_beam():
    model = dict(
        frames=[],
        nodes={"8": [0, 0, 4], "9": [0, 0, 4]},
        shells=[dict(category="FLOOR", object="slab", nodes=[9])],
    )
    cfg = dict(
        storey_heights_mm=[3800 if i in (13, 25) else 4000 for i in range(1, 26)],
        elastic_wall_edge_plan=dict(connectors=[]),
        core_trial=dict(beam_shell_objects=list(range(100))),
    )
    with pytest.raises(ValueError, match="Missing floor or wall"):
        a._geometry(model, cfg, dict(beams=[]), [dict(node="8")])
