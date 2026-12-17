import math

import pytest

from components.model.lintel_beam_hinge import build_lintel_beam_hinges, plan_lintel_top_edges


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
