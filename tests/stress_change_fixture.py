"""Small OpenSees models for tests/test_stress_change.py: a wall strip, a floor panel and a column.

Units kN and m. Each builder returns (payload, element_map) in the assembled-export format the stress
sampler reads; frames use the solver tag base of the assembled models.
"""
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

E = 30.0e6
T_WALL, T_FLOOR = 0.3, 0.2
COLUMN = dict(A=0.25, Iy=0.25 * 0.25 / 12, Iz=0.25 * 0.25 / 12, b=0.5, d=0.5)


def _analyse(ops):
    ops.system("BandGeneral")
    ops.numberer("RCM")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.0)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0


def build(ops, *, wall_load=0.0, floor_load=0.0, column_axial=0.0, column_shear=0.0, nu=0.0):
    """Wall strip 2 x 2 m in the plane y = 0 (4 shells, base fixed), a floor panel 2 x 1 m at z = 10 m held
    on its x = 10 edge, and a 3 m cantilever column at (20, 0). Top wall load is the total vertical force
    (kN, spread consistently); floor load pulls the free edge along +x; column loads act at the top."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    nodes, shells, element_map = {}, [], {}
    for i, x in enumerate((0.0, 1.0, 2.0)):
        for j, z in enumerate((0.0, 1.0, 2.0)):
            tag = 1 + i + 3 * j
            nodes[tag] = [x, 0.0, z]
    for tag, (x, y, z) in {20: (10, 0, 10), 21: (12, 0, 10), 22: (12, 1, 10), 23: (10, 1, 10),
                           30: (20, 0, 0), 31: (20, 0, 3)}.items():
        nodes[tag] = [float(x), float(y), float(z)]
    for tag, xyz in nodes.items():
        ops.node(tag, *xyz)
    for tag in (1, 2, 3, 20, 23, 30):
        ops.fix(tag, 1, 1, 1, 1, 1, 1)
    ops.section("ElasticMembranePlateSection", 1, E, nu, T_WALL, 0.0)
    ops.section("ElasticMembranePlateSection", 2, E, nu, T_FLOOR, 0.0)
    etag = 1000
    for j in range(2):
        for i in range(2):
            quad = [1 + i + 3 * j, 2 + i + 3 * j, 5 + i + 3 * j, 4 + i + 3 * j]
            etag += 1
            ops.element("ShellMITC4", etag, *quad, 1)
            element_map.setdefault("AREA:W1", []).append(etag)
            shells.append(dict(object="W1", category="SHEAR WALL", nodes=quad,
                               properties=dict(property="Wall 300", material="M30", thickness=T_WALL)))
    etag += 1
    ops.element("ShellMITC4", etag, 20, 21, 22, 23, 2)
    element_map["AREA:F1"] = [etag]
    shells.append(dict(object="F1", category="FLOOR", nodes=[20, 21, 22, 23],
                       properties=dict(property="Slab 200", material="M30", thickness=T_FLOOR)))
    ops.geomTransf("Linear", 1, 0.0, 1.0, 0.0)
    ops.element("elasticBeamColumn", FRAME_SOLVER_TAG_BASE, 30, 31, COLUMN["A"], E, 0.4 * E, 0.01,
                COLUMN["Iy"], COLUMN["Iz"], 1)
    frames = [dict(object="C1", category="COLUMN", nodes=[30, 31], physical_width_m=COLUMN["b"],
                   physical_depth_m=COLUMN["d"],
                   properties=dict(section="Col 500", A=COLUMN["A"], Iy=COLUMN["Iy"], Iz=COLUMN["Iz"]))]
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    for node, share in ((7, 0.25), (8, 0.5), (9, 0.25)):
        ops.load(node, 0.0, 0.0, -wall_load * share, 0.0, 0.0, 0.0)
    for node in (21, 22):
        ops.load(node, 0.5 * floor_load, 0.0, 0.0, 0.0, 0.0, 0.0)
    ops.load(31, column_shear, 0.0, -column_axial, 0.0, 0.0, 0.0)
    _analyse(ops)
    payload = dict(nodes={str(k): v for k, v in nodes.items()}, shells=shells, frames=frames)
    return payload, element_map
