"""Small three-storey outrigger model in the assembled-export format, for the FVD layout study tests.

Core wall in the plane x = 0 (nodes at y = 0 and 6), columns at (6,0), (6,6), (12,0), (12,6) and (0,-6).
Storey 2 carries core-outrigger (CO) and belt-truss (BT) diagonals, the roof storey 3 a cap truss (CT).
"""
import json

LEVELS = (0.0, 3.0, 6.0, 9.0)
WALL = ((0.0, 0.0), (0.0, 6.0))
COLUMNS = ((6.0, 0.0), (6.0, 6.0), (12.0, 0.0), (12.0, 6.0), (0.0, -6.0))
BRACES = {  # object: (lower plan point, upper plan point, lower level index)
    "CO_X1": ((0.0, 0.0), (6.0, 0.0), 1), "CO_X2": ((0.0, 6.0), (6.0, 6.0), 1),
    "CO_Y1": ((0.0, 0.0), (0.0, -6.0), 1),
    "BT_X1": ((6.0, 0.0), (12.0, 0.0), 1), "BT_Y1": ((12.0, 0.0), (12.0, 6.0), 1),
    "CT_X1": ((6.0, 0.0), (12.0, 0.0), 2), "CT_Y1": ((12.0, 0.0), (12.0, 6.0), 2),
}


def model():
    nodes, tag = {}, {}
    for k, z in enumerate(LEVELS):
        for x, y in WALL + COLUMNS:
            n = len(nodes) + 1
            nodes[str(n)] = [x, y, z]
            tag[x, y, k] = n
    frames = [dict(object=f"C{x:g}_{y:g}_{k}", category="COLUMN", nodes=[tag[x, y, k], tag[x, y, k + 1]])
              for k in range(3) for x, y in COLUMNS]
    frames += [dict(object=name, category="BRACE", nodes=[tag[a + (k,)], tag[b + (k + 1,)]], hinged_brace=True)
               for name, (a, b, k) in BRACES.items()]
    shells = [dict(object=f"W{k}", category="SHEAR WALL",
                   nodes=[tag[0.0, 0.0, k], tag[0.0, 6.0, k], tag[0.0, 6.0, k + 1], tag[0.0, 0.0, k + 1]])
              for k in range(3)]
    diaphragms = [dict(storey_number=k, master_xyz=[3.0, 3.0, z]) for k, z in enumerate(LEVELS) if k]
    return dict(nodes=nodes, frames=frames, shells=shells, diaphragms=diaphragms)


def write_device_set(folder, values):
    """Assembled folder with an inactive override putting FVDs on the CO diagonals. values: {object: (K, Cd, alpha)}."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(model()), encoding="utf-8")
    assignments = {f"FRAME:{obj}": dict(target="FVD_MAXWELL", citation="TEST device set",
                                        parameters=dict(K=k, Cd=cd, alpha=a, weight_reviewed=False))
                   for obj, (k, cd, a) in values.items()}
    (folder / "OpenSees_Element_Overrides_V125.json").write_text(
        json.dumps(dict(schema_version=125, active=False, assignments=assignments)), encoding="utf-8")
    return folder


def build_ops(ops, *, brace_area=0.01, mass=50.0):
    """Elastic OpenSees model of the fixture: frame tags follow model()['frames'] from 100001, braces are trusses."""
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    m = model()
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n, xyz in m["nodes"].items():
        ops.node(int(n), *xyz)
        if xyz[2] == 0.0:
            ops.fix(int(n), 1, 1, 1, 1, 1, 1)
    E, G = 3.0e7, 1.25e7
    ops.geomTransf("Linear", 1, 1.0, 0.0, 0.0)
    ops.uniaxialMaterial("Elastic", 1, 2.0e8)
    ops.section("ElasticMembranePlateSection", 1, E, 0.2, 0.3, 0.0)
    for tag, f in enumerate(m["frames"], FRAME_SOLVER_TAG_BASE):
        if f["category"] == "COLUMN":
            ops.element("elasticBeamColumn", tag, *f["nodes"], 0.25, E, G, 0.009, 0.0052, 0.0052, 1)
        else:
            ops.element("Truss", tag, *f["nodes"], brace_area, 1)
    for tag, s in enumerate(m["shells"], 200001):
        ops.element("ShellMITC4", tag, *s["nodes"], 1)
    for k, z in enumerate(LEVELS):
        if not k:
            continue
        master = 9000 + k
        ops.node(master, 6.0, 0.0, z)
        ops.fix(master, 0, 0, 1, 1, 1, 0)
        ops.mass(master, mass, mass, 0.0, 0.0, 0.0, mass * 30.0)
        slaves = [int(n) for n, xyz in m["nodes"].items() if xyz[2] == z]
        ops.rigidDiaphragm(3, master, *slaves)
    return m
