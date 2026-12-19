import math

import pytest

from components.model.lintel_beam_hinge import build_lintel_beam_hinges, plan_lintel_top_edges


@pytest.mark.parametrize("columns", [2, 4])
def test_regular_opening_retains_every_node_and_a_single_shear_hinge(monkeypatch, columns):
    from components.model import lintel_beam_hinge as lintel

    ops = pytest.importorskip("openseespy.opensees")
    prop = dict(thickness=.6, E=30e6, nu=.2, material="test")
    width = columns + 1
    pitch = 2. / columns
    nodes = {str(n): [((n-1) % width)*pitch, 0., ((n-1)//width)*.75] for n in range(1, 3*width+1)}
    shells = [dict(object="a", category="SHEAR WALL", nodes=[n, n+1, n+1+width, n+width], properties=prop)
              for n in range(1, 2*width) if n % width]
    data = dict(nodes=nodes, shells=shells, diaphragms=[], regular_grid_m=[pitch, 1., .8])
    monkeypatch.setattr(lintel, "lintel_objects", lambda: {"a": dict(story="1", bay="test")})
    monkeypatch.setattr(lintel, "spandrel_bay_map", lambda: {"span": "test"})
    plan = lintel.lintel_beam_hinge_plan(data, "TBI", with_demand=False)
    with pytest.raises(ValueError, match="already connects" if columns == 4 else "no coincident floor"):
        plan_lintel_top_edges(data, plan, [.25, .75])
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for n, xyz in nodes.items():
            ops.node(int(n), *xyz)
        _, labels = build_lintel_beam_hinges(ops, data, plan)
        assert len(ops.getNodeTags()) == len(nodes) + 1
        assert {n for e in ops.getEleTags() for n in ops.eleNodes(e)} == set(ops.getNodeTags())
        assert sum(v["category"] == "LINTEL_BEAM" for v in labels.values()) == columns
        assert sum(v["category"] == "LINTEL_SHEAR_HINGE" for v in labels.values()) == 1
        for e in ops.getEleTags():
            a, b = ops.eleNodes(e)
            assert (ops.nodeCoord(a) == ops.nodeCoord(b)) == (labels[e]["category"] == "LINTEL_SHEAR_HINGE")
        for n in (1, 1+width, 1+2*width, width, 2*width, 3*width):
            ops.fix(n, 1, 1, 1, 1, 1, 1)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2*width+2, 0., 0., -10., 0., 0., 0.)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.algorithm("Linear")
        ops.integrator("LoadControl", 1.)
        ops.analysis("Static")
        assert ops.analyze(1) == 0
        ops.reactions()
        assert sum(ops.nodeReaction(n, 3) for n in ops.getFixedNodes()) == pytest.approx(10.)
    finally:
        ops.wipe()
    shells[-2] = shells[0]
    with pytest.raises(ValueError, match="invalid regular|planar 2 by 2"):
        lintel.lintel_beam_hinge_plan(data, "TBI", with_demand=False)


@pytest.fixture
def bay():
    nodes = {str(tag): xyz for tag, xyz in enumerate((
        (0, 0, 0), (0, 0, 1.5), (1, 0, 0), (1, 0, 1.5), (2, 0, 0), (2, 0, 1.5),
        (0, 1, 1.5), (1, 1, 1.5), (2, 1, 1.5)), 1)}
    floor = [dict(category="FLOOR", object="slab", nodes=quad, properties={"E": 30e6})
             for quad in ([2, 4, 8, 7], [4, 6, 9, 8])]
    data = dict(nodes=nodes, shells=floor, diaphragms=[])
    plan = dict(beam=dict(axis=0, left_bottom=1, left_top=2, mid_bottom=3, mid_top=4,
                          right_bottom=5, right_top=6, z_bottom=0., z_top=1.5, s_left=0., s_right=2.,
                          ln_m=2., depth_m=1.5, tw_m=.6, e_kpa=30e6, nu=.2, basis="TBI",
                          backbone=None, vu_kN=None, vn_kN=None, status="RESEARCH", nbc105_5_5=None))
    return data, plan


def test_top_edge_plan_uses_nearest_slab_edges_and_fails_on_a_gap(bay):
    data, plan = bay
    plan_lintel_top_edges(data, plan, [.2, .4, .6, .8])
    stations = plan["beam"]["top_edge"]
    assert [r["host_nodes"][:2] for r in stations] == [(2, 4), (2, 4), (4, 6), (4, 6)]
    assert stations[2]["weights"] == pytest.approx((.8, .2, 0.))
    data["shells"].pop()
    with pytest.raises(ValueError, match="no coincident floor shell edge"):
        plan_lintel_top_edges(data, plan, [.2, .4, .6, .8])


def test_native_embedded_station_conserves_reactions_and_takes_no_applied_couple(bay):
    ops = pytest.importorskip("openseespy.opensees")
    data, plan = bay
    plan_lintel_top_edges(data, plan, [.2, .4, .6, .8])
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for tag, xyz in data["nodes"].items():
            ops.node(int(tag), *xyz)
        _, labels = build_lintel_beam_hinges(ops, data, plan)
        edges = {tag: row for tag, row in labels.items() if row["category"] == "LINTEL_TOP_EDGE_TRANSFER"}
        assert len(edges) == 4
        assert sum(row["category"] == "LINTEL_BEAM" for row in labels.values()) == 6
        tag, edge = next(iter(edges.items()))
        upper, left, right, corner = edge["nodes"]
        for element in set(ops.getEleTags()) - {tag}:
            ops.remove("element", element)
        for node in set(ops.getNodeTags()) - set(edge["nodes"]):
            ops.remove("node", node)
        for node in (left, right, corner):
            ops.fix(node, 1, 1, 1, 1, 1, 1)
        ops.fix(upper, 0, 0, 0, 1, 1, 1)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(upper, 10., 20., -40., 0., 0., 0.)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.algorithm("Linear")
        ops.integrator("LoadControl", 1.)
        ops.analysis("Static")
        assert ops.analyze(1) == 0
        ops.reactions()
        assert ops.nodeReaction(left) == pytest.approx([-6., -12., 24., 0., 0., 0.])
        assert ops.nodeReaction(right) == pytest.approx([-4., -8., 16., 0., 0., 0.])
        assert ops.nodeReaction(corner) == pytest.approx([0.] * 6)
        penalty = edge["station"]["host_e_kpa"] * math.sqrt(edge["station"]["host_area_m2"])
        assert ops.nodeDisp(upper)[:3] == pytest.approx([force / penalty for force in (10., 20., -40.)])
    finally:
        ops.wipe()
