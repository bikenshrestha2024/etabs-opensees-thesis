"""Two-storey planar coupled wall in the assembled-export format, for tests/test_coupled_wall.py.

Two piers (P1 x 0-2 m, P2 x 4-6 m) in the plane y = 0, storey height 3 m, one 1 m deep lintel per storey
(x 2-4 m, z 2-3 m and 5-6 m) split into two 1 m panels. Pier panels are 1 m wide and split at the lintel
soffit so the jambs share nodes with the lintels.
"""
XS = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
ZS = (0.0, 2.0, 3.0, 5.0, 6.0)
E, NU, T = 30.0e6, 0.2, 0.3


def _tag(x, z):
    return 1 + XS.index(x) + 10 * ZS.index(z)


def model():
    """Model data, sets and lintel plan as geometry() expects. [REF tests/test_coupled_wall.py]"""
    nodes = {str(_tag(x, z)): [x, 0.0, z] for x in XS for z in ZS
             if not (x == 3.0 and z in (0.0,)) }
    shells = []

    def panel(obj, x0, x1, z0, z1):
        shells.append(dict(object=obj, category="SHEAR WALL",
                           nodes=[_tag(x0, z0), _tag(x1, z0), _tag(x1, z1), _tag(x0, z1)],
                           properties=dict(property="Wall", material="M30", thickness=T, E=E, nu=NU)))

    for obj, (z0, z1) in (("11", (0.0, 3.0)), ("12", (3.0, 6.0))):
        for x0 in (0.0, 1.0):
            for za, zb in ((z0, z0 + 2.0), (z0 + 2.0, z1)):
                panel(obj, x0, x0 + 1.0, za, zb)
    for obj, (z0, z1) in (("21", (0.0, 3.0)), ("22", (3.0, 6.0))):
        for x0 in (4.0, 5.0):
            for za, zb in ((z0, z0 + 2.0), (z0 + 2.0, z1)):
                panel(obj, x0, x0 + 1.0, za, zb)
    for obj, (z0, z1) in (("31", (2.0, 3.0)), ("32", (5.0, 6.0))):
        for x0 in (2.0, 3.0):
            panel(obj, x0, x0 + 1.0, z0, z1)
    used = {n for s in shells for n in s["nodes"]}
    nodes = {k: v for k, v in nodes.items() if int(k) in used}
    data = dict(nodes=nodes, shells=shells,
                diaphragms=[dict(master_tag=9001, master_xyz=[3.0, 0.0, 3.0]),
                            dict(master_tag=9002, master_xyz=[3.0, 0.0, 6.0])])
    sets = dict(P1=dict(kind="PIER", objects=["11", "12"]), P2=dict(kind="PIER", objects=["21", "22"]),
                S1=dict(kind="SPANDREL", objects=["31", "32"]))
    plan = {}
    for obj, (zb, zt), story in (("31", (2.0, 3.0), "Story1"), ("32", (5.0, 6.0), "Story2")):
        plan[obj] = dict(story=story, spandrel="S1", axis=0, left_bottom=_tag(2.0, zb), left_top=_tag(2.0, zt),
                         right_bottom=_tag(4.0, zb), right_top=_tag(4.0, zt), mid_bottom=_tag(3.0, zb),
                         mid_top=_tag(3.0, zt), s_left=2.0, s_right=4.0, z_bottom=zb, z_top=zt, ln_m=2.0,
                         depth_m=1.0, tw_m=T, e_kpa=E, nu=NU)
    return data, sets, plan


def build_ops(ops, data, top_loads):
    """Elastic ShellMITC4 model, base fixed, horizontal loads {node: Fx} at the top. Returns the element map."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, xyz in data["nodes"].items():
        ops.node(int(tag), *xyz)
        if xyz[2] == 0.0:
            ops.fix(int(tag), 1, 1, 1, 1, 1, 1)
    ops.section("ElasticMembranePlateSection", 1, E, NU, T, 0.0)
    element_map = {}
    for i, cell in enumerate(data["shells"], 1):
        ops.element("ShellMITC4", i, *cell["nodes"], 1)
        element_map.setdefault("AREA:" + cell["object"], []).append(i)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    for node, fx in top_loads.items():
        ops.load(node, fx, 0.0, 0.0, 0.0, 0.0, 0.0)
    ops.system("BandGeneral")
    ops.numberer("RCM")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.0)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    return element_map
