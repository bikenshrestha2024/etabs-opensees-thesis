"""Regular-grid header links in a synthetic guided storey: is the beam a guided beam? (scratch only)"""
import sys
sys.path.insert(0, "/home/user/etabs-opensees-thesis")
import openseespy.opensees as ops
from components.model import lintel_beam_hinge as LB
from components.sections.coupling_beam_hinge import beam_shear_stiffness, stiffness_factors
E, NU, TW, LN, H, P = 30e6, .2, .6, 2., 1.5, 1000.

def run(columns, release_interior):
    width = columns + 1; pitch = LN / columns
    prop = dict(thickness=TW, E=E, nu=NU, material="test")
    nodes = {str(n): [((n - 1) % width) * pitch, 0., ((n - 1) // width) * .75] for n in range(1, 3 * width + 1)}
    shells = [dict(object="a", category="SHEAR WALL", nodes=[n, n + 1, n + 1 + width, n + width], properties=prop)
              for n in range(1, 2 * width) if n % width]
    data = dict(nodes=nodes, shells=shells, diaphragms=[], regular_grid_m=[pitch, 1., .8])
    LB.lintel_objects = lambda: {"a": dict(story="1", bay="test")}
    LB.spandrel_bay_map = lambda: {"span": "test"}
    plan = LB.lintel_beam_hinge_plan(data, "TBI", with_demand=False)
    r = plan["a"]
    ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n, xyz in nodes.items(): ops.node(int(n), *xyz)
    top = [n for n in range(2 * width + 1, 3 * width + 1)]
    master = 10 ** 6; ops.node(master, LN / 2, 0., 1.5); ops.fix(master, 1, 1, 1, 1, 1, 1)
    ops.rigidDiaphragm(3, master, *top)           # floor holds every top-row node in plan
    _, labels = LB.build_lintel_beam_hinges(ops, data, plan)
    held = set(top)
    if release_interior:
        for t, v in list(labels.items()):
            if v["category"] == "LINTEL_RIGID_LINK" and set(v["nodes"]) & held and "released" not in v["property"]:
                a, b = v["nodes"]; other = b if a not in held else a
                if other in (r["left_top"], r["right_top"]) or a in (r["left_top"], r["right_top"]) or b in (r["left_top"], r["right_top"]):
                    continue
                ops.remove("element", t)
                ops.geomTransf("Linear", 777, 1., 0., 0.) if 777 not in ops.getEleTags() and not hasattr(run, "tr") else None
                run.tr = True
                ops.element("elasticBeamColumn", t, a, b, 10., E, E / 2.4, 10., 10., 10., 777, "-releasey", 3)
                v["property"] += " released (test)"
    left = [1, 1 + width, 1 + 2 * width]; right = [width, 2 * width, 3 * width]
    for n in left[:2]: ops.fix(n, 1, 1, 1, 1, 1, 1)
    ops.fix(left[2], 0, 0, 1, 1, 1, 0)
    for n in right[:2]: ops.fix(n, 1, 1, 0, 1, 1, 1)
    ops.fix(right[2], 0, 0, 0, 1, 1, 0)
    for n in top[1:-1]: ops.fix(n, 0, 0, 0, 0, 1, 0)   # slab bending holds in-plane rotation
    ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
    ops.load(right[1], 0, 0, P, 0, 0, 0)
    ops.constraints("Transformation"); ops.numberer("RCM"); ops.system("BandGeneral")
    ops.algorithm("Linear"); ops.integrator("LoadControl", 1.); ops.analysis("Static")
    assert ops.analyze(1) == 0
    bf, sf = stiffness_factors(LN / H, "TBI")
    k = beam_shear_stiffness(e_kpa=E, nu=NU, ln_m=LN, depth_m=H, tw_m=TW, bending_factor=bf, shear_factor=sf)
    hinge = next(t for t, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE")
    V = abs(ops.eleResponse(hinge, "force")[2]); d = ops.nodeDisp(right[1], 3)
    segs = sorted((t for t, v in labels.items() if v["category"] == "LINTEL_BEAM"), key=lambda t: ops.nodeCoord(ops.eleNodes(t)[0])[0])
    m1 = ops.eleNodes(hinge)[0]
    Mmid = next(ops.eleResponse(t, "localForce")[10] for t in segs if ops.eleNodes(t)[1] == m1)
    Mend = ops.eleResponse(segs[0], "localForce")[4]
    rel = [v["property"] for v in labels.values() if v["category"] == "LINTEL_RIGID_LINK" and "released" in v["property"]]
    print(f"columns {columns} release_interior {release_interior}: V_spring {V:.1f} of P {P:.0f}, M_end {Mend:.1f} (guided {P*LN/2:.0f}), "
          f"M_mid {Mmid:.1f}, stiffness ratio P/(k d) {P/(k*d):.3f}, released links {len(rel)}")
    ops.wipe()

for c in (2, 4):
    run(c, False)
run(4, True)
