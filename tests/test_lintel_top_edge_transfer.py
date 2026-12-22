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


@pytest.mark.parametrize("columns", [2, 4])
def test_regular_header_held_by_floor_stays_a_guided_beam(monkeypatch, columns):
    """Links from beam-axis stations to floor-held top nodes must not restrain the guided beam.

    A rigid diaphragm holds the whole top row before the build and slab bending holds the in-plane rotation of
    the interior top nodes; the left jamb is fixed, the right jamb guided. Guided beam: end moment P ln/2,
    mid-span moment 0, transverse stiffness k from beam_shear_stiffness (L112 mid-span shear hinge).
    [REF docs/validation/20261221_LINTEL_TBI_MIDSPAN_RESTRAINT_DIAGNOSIS.md]
    """
    from components.model import lintel_beam_hinge as lintel
    from components.sections.coupling_beam_hinge import beam_shear_stiffness, stiffness_factors

    ops = pytest.importorskip("openseespy.opensees")
    e, nu, tw, ln, h, p = 30e6, .2, .6, 2., 1.5, 1000.
    prop = dict(thickness=tw, E=e, nu=nu, material="test")
    width = columns + 1
    pitch = ln / columns
    nodes = {str(n): [((n-1) % width)*pitch, 0., ((n-1)//width)*.75] for n in range(1, 3*width+1)}
    shells = [dict(object="a", category="SHEAR WALL", nodes=[n, n+1, n+1+width, n+width], properties=prop)
              for n in range(1, 2*width) if n % width]
    data = dict(nodes=nodes, shells=shells, diaphragms=[], regular_grid_m=[pitch, 1., .8])
    monkeypatch.setattr(lintel, "lintel_objects", lambda: {"a": dict(story="1", bay="test")})
    monkeypatch.setattr(lintel, "spandrel_bay_map", lambda: {"span": "test"})
    plan = lintel.lintel_beam_hinge_plan(data, "TBI", with_demand=False)
    top = list(range(2*width+1, 3*width+1))
    left, right = [1, 1+width, 1+2*width], [width, 2*width, 3*width]
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for n, xyz in nodes.items():
            ops.node(int(n), *xyz)
        master = 10 ** 6
        ops.node(master, ln / 2, 0., 1.5)
        ops.fix(master, 1, 1, 1, 1, 1, 1)
        ops.rigidDiaphragm(3, master, *top)
        _, labels = build_lintel_beam_hinges(ops, data, plan)
        released = [v for v in labels.values() if v["category"] == "LINTEL_RIGID_LINK" and "released" in v["property"]]
        assert len(released) == columns - 1          # centre station, plus the two interior stations of a 4x2 header
        for n in left[:2]:
            ops.fix(n, 1, 1, 1, 1, 1, 1)
        ops.fix(left[2], 0, 0, 1, 1, 1, 0)
        for n in right[:2]:
            ops.fix(n, 1, 1, 0, 1, 1, 1)
        ops.fix(right[2], 0, 0, 0, 1, 1, 0)
        for n in top[1:-1]:
            ops.fix(n, 0, 0, 0, 0, 1, 0)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(right[1], 0., 0., p, 0., 0., 0.)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.algorithm("Linear")
        ops.integrator("LoadControl", 1.)
        ops.analysis("Static")
        assert ops.analyze(1) == 0
        bf, sf = stiffness_factors(ln / h, "TBI")
        k = beam_shear_stiffness(e_kpa=e, nu=nu, ln_m=ln, depth_m=h, tw_m=tw, bending_factor=bf, shear_factor=sf)
        hinge = next(t for t, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE")
        segments = sorted((t for t, v in labels.items() if v["category"] == "LINTEL_BEAM"),
                          key=lambda t: ops.nodeCoord(ops.eleNodes(t)[0])[0])
        m1 = ops.eleNodes(hinge)[0]
        mid = next(ops.eleResponse(t, "localForce")[10] for t in segments if ops.eleNodes(t)[1] == m1)
        assert abs(ops.eleResponse(hinge, "force")[2]) == pytest.approx(p, rel=1e-6)
        assert abs(ops.eleResponse(segments[0], "localForce")[4]) == pytest.approx(p * ln / 2, rel=1e-3)
        assert abs(mid) < 1e-3 * p * ln / 2
        # Guided stiffness within 1 % (the spring adds 0.5 %; rigid-link compliance the rest)
        assert p / (k * ops.nodeDisp(right[1], 3)) == pytest.approx(1., abs=.01)
    finally:
        ops.wipe()


@pytest.mark.parametrize("span", [2., 2.4])
def test_wall_mesh_two_by_two_header_without_regular_grid(monkeypatch, span):
    """wall_max_cell_size_m = 1.0 splits each lintel 2 x 2 with no regular_grid_m.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    from components.model import lintel_beam_hinge as lintel

    prop = dict(thickness=.6, E=30e6, nu=.2, material="test")
    width, pitch = 3, span / 2
    nodes = {str(n): [((n-1) % width)*pitch, 0., ((n-1)//width)*.75] for n in range(1, 3*width+1)}
    shells = [dict(object="a", category="SHEAR WALL", nodes=[n, n+1, n+1+width, n+width], properties=prop)
              for n in range(1, 2*width) if n % width]
    data = dict(nodes=nodes, shells=shells, diaphragms=[])
    monkeypatch.setattr(lintel, "lintel_objects", lambda: {"a": dict(story="1", bay="test")})
    monkeypatch.setattr(lintel, "spandrel_bay_map", lambda: {"span": "test"})
    row = lintel.lintel_beam_hinge_plan(data, "TBI", with_demand=False)["a"]
    assert row["header_stations"] == [(1, 4, 7), (2, 5, 8), (3, 6, 9)]
    assert (row["mid_bottom"], row["mid_top"]) == (2, 8)
    assert row["ln_m"] == pytest.approx(span) and row["depth_m"] == pytest.approx(1.5)
    broken = dict(data, shells=[shells[0], shells[0], shells[2], shells[3]])
    with pytest.raises(ValueError, match="invalid regular|planar 2 by 2"):
        lintel.lintel_beam_hinge_plan(broken, "TBI", with_demand=False)
    with pytest.raises(ValueError, match="needs exactly 2 shell panels, found 3"):
        lintel.lintel_beam_hinge_plan(dict(data, shells=shells[:3]), "TBI", with_demand=False)
