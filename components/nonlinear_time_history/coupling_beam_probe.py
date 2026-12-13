"""Isolated one-storey coupled-wall probe: lintel as shell panels versus lintel as a beam with rigid links.

[REF L112 Naish, Fry, Klemencic & Wallace (2013) ACI Struct J 110(6): effective stiffness 0.15 EcIg, FEMA 356 shear 0.4 EcAcw (pointer only, no table value used)]
[REF docs/source/components/nonlinear_time_history/coupling_beam_probe.py.md]
Geometry is the storey-1 wall line y = 6 m of the V156 export (pier x 6-8 m, opening x 8-10 m, pier x 10-14 m, storey 3.8 m, lintel z 2.3-3.8 m,
t = 0.6 m, E = 33.54 GPa, nu = 0.2). The piers are the same elastic shell mesh in every case; only the lintel changes:
  A  two ShellMITC4 panels sharing nodes with the piers (what the repository does now), optionally with an elastic stiffness factor;
  B  an ElasticTimoshenkoBeam between the pier faces, tied to the pier-edge nodes with rigidLink('beam') (bending factor and shear factor are inputs).
Linear elastic, in-plane, base fixed, lateral load on the top nodes. It tests how the lintel modelling changes lateral stiffness and the coupling
of the two piers. It has no reinforcement, no hinge, no capacity and no damping: not a coupling-beam model for acceptance.
"""
from __future__ import annotations

import json

E_KPA = 33541020.0
NU = 0.2
T_M = 0.6
H_STOREY = 3.8
Z_LEV = (0.0, 1.15, 2.3, 3.05, 3.8)
PIER_A = (6.0, 8.0)
PIER_B = (10.0, 14.0)
LINTEL_DEPTH = 1.5


def _grid(x0, x1, step, refine):
    n = max(1, round((x1 - x0) / step * refine))
    return [x0 + (x1 - x0) * i / n for i in range(n + 1)]


def _zlev(refine):
    out = [Z_LEV[0]]
    for a, b in zip(Z_LEV, Z_LEV[1:]):
        for k in range(1, int(refine) + 1):
            out.append(a + (b - a) * k / int(refine))
    return out


def run_case(kind, *, refine=1, lintel_factor=1.0, bending_factor=0.15, shear_factor=1.0, load_kN=1000.0, shear_model="timoshenko"):
    """Return roof drift, lateral stiffness and the pier axial couple for one lintel treatment (kind 'A' shell, 'B' beam, 'NONE' no lintel)."""
    import openseespy.opensees as ops
    refine = int(refine)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    zl = _zlev(refine)
    xa, xb = _grid(*PIER_A, 0.5, refine), _grid(*PIER_B, 0.5, refine)
    xl = _grid(8.0, 10.0, 1.0, refine)
    tag = {}

    def node(x, z):
        key = (round(x, 6), round(z, 6))
        if key not in tag:
            tag[key] = len(tag) + 1
            ops.node(tag[key], x, 6.0, z)
        return tag[key]

    ops.section("ElasticMembranePlateSection", 1, E_KPA, NU, T_M, 0.0)
    et = [0]

    def quad(xs, zs):
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                et[0] += 1
                ops.element("ShellMITC4", 10000 + et[0], node(xs[i], zs[j]), node(xs[i + 1], zs[j]), node(xs[i + 1], zs[j + 1]), node(xs[i], zs[j + 1]), 1)

    quad(xa, zl)
    quad(xb, zl)
    z_lint = [z for z in zl if z >= 2.3 - 1e-9]
    zmid = min(zl, key=lambda z: abs(z - 3.05))
    if kind == "A":
        ops.section("ElasticMembranePlateSection", 2, E_KPA * lintel_factor, NU, T_M, 0.0)
        for i in range(len(xl) - 1):
            for j in range(len(z_lint) - 1):
                et[0] += 1
                ops.element("ShellMITC4", 10000 + et[0], node(xl[i], z_lint[j]), node(xl[i + 1], z_lint[j]), node(xl[i + 1], z_lint[j + 1]), node(xl[i], z_lint[j + 1]), 2)
    elif kind == "B":
        g = E_KPA / (2 * (1 + NU))
        area = T_M * LINTEL_DEPTH
        iy = T_M * LINTEL_DEPTH ** 3 / 12.0 * bending_factor
        ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
        ia, ib = node(8.0, zmid), node(10.0, zmid)
        ops.element("ElasticTimoshenkoBeam", 90001, ia, ib, E_KPA, g, area, 1.0e-3 * area, iy, iy, 5.0 / 6.0 * area * shear_factor, 5.0 / 6.0 * area * shear_factor, 1)
        for x, m in ((8.0, ia), (10.0, ib)):
            for z in z_lint:
                if abs(z - zmid) > 1e-9:
                    ops.rigidLink("beam", m, node(x, z))
    for (x, z), n in tag.items():
        if z < 1e-9:
            ops.fix(n, 1, 1, 1, 1, 1, 1)
        else:
            ops.fix(n, 0, 1, 0, 1, 0, 1)
    top = [n for (x, z), n in tag.items() if abs(z - H_STOREY) < 1e-9]
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in top:
        ops.load(n, load_kN / len(top), 0, 0, 0, 0, 0)
    ops.system("BandGeneral")
    ops.numberer("RCM")
    ops.constraints("Transformation")
    ops.test("NormDispIncr", 1e-12, 20)
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    ok = ops.analyze(1)
    if ok != 0:
        ops.wipe()
        raise RuntimeError("analysis failed")
    ops.reactions()
    ux = sum(ops.nodeDisp(n, 1) for n in top) / len(top)
    ra = rb = 0.0
    for (x, z), n in tag.items():
        if z < 1e-9:
            rz = ops.nodeReaction(n, 3)
            if x <= PIER_A[1] + 1e-9:
                ra += rz
            else:
                rb += rz
    out = dict(kind=kind, refine=refine, lintel_factor=lintel_factor if kind == "A" else None,
               bending_factor=bending_factor if kind == "B" else None, shear_factor=shear_factor if kind == "B" else None,
               roof_ux_m=ux, stiffness_kN_per_m=load_kN / ux, pier_a_axial_kN=ra, pier_b_axial_kN=rb, axial_couple_kNm=_couple(tag, ops), n_nodes=len(tag))
    ops.wipe()
    return out


def _couple(tag, ops):
    """Moment of the base vertical reactions about the global y axis through x = 10 m (kN m)."""
    m = 0.0
    for (x, z), n in tag.items():
        if z < 1e-9:
            m += ops.nodeReaction(n, 3) * (x - 10.0)
    return m


def dispbeam_ignores_shear():
    """Cantilever tip deflection with dispBeamColumn for two aggregated shear stiffnesses, and with ElasticTimoshenkoBeam: shows which element sees shear."""
    import openseespy.opensees as ops
    res = {}
    for label, build in (("dispBeamColumn_GAs_x1", ("disp", 1.0)), ("dispBeamColumn_GAs_x0.01", ("disp", 0.01)),
                         ("ElasticTimoshenko_Av_x1", ("tim", 1.0)), ("ElasticTimoshenko_Av_x0.1", ("tim", 0.1))):
        ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
        ops.node(1, 0, 0, 0); ops.node(2, 2.0, 0, 0); ops.fix(1, 1, 1, 1, 1, 1, 1)
        ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
        b, h = T_M, LINTEL_DEPTH; a = b * h; i = b * h ** 3 / 12; g = E_KPA / (2 * (1 + NU))
        if build[0] == "disp":
            ops.uniaxialMaterial("Elastic", 1, E_KPA); ops.uniaxialMaterial("Elastic", 2, g * a * 5 / 6 * build[1])
            ops.section("Fiber", 1, "-GJ", 1.0e3)
            ops.patch("rect", 1, 4, 20, -b / 2, -h / 2, b / 2, h / 2)
            ops.section("Aggregator", 2, 2, "Vy", 2, "Vz", "-section", 1)
            ops.beamIntegration("Lobatto", 1, 2, 3)
            ops.element("dispBeamColumn", 1, 1, 2, 1, 1)
        else:
            ops.element("ElasticTimoshenkoBeam", 1, 1, 2, E_KPA, g, a, 1e-3 * a, i, i, 5 / 6 * a * build[1], 5 / 6 * a * build[1], 1)
        ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1); ops.load(2, 0, 0, 100.0, 0, 0, 0)
        ops.system("BandGeneral"); ops.numberer("RCM"); ops.constraints("Plain"); ops.test("NormDispIncr", 1e-12, 20)
        ops.algorithm("Linear"); ops.integrator("LoadControl", 1.0); ops.analysis("Static"); ops.analyze(1)
        res[label] = ops.nodeDisp(2, 3)
        ops.wipe()
    res["euler_bernoulli_m"] = 100.0 * 2.0 ** 3 / (3 * E_KPA * T_M * LINTEL_DEPTH ** 3 / 12)
    res["timoshenko_m"] = res["euler_bernoulli_m"] + 100.0 * 2.0 / (5 / 6 * g * T_M * LINTEL_DEPTH)
    return res


def run_all(refines=(1, 2)):
    cases = []
    for r in refines:
        cases.append(run_case("NONE", refine=r))
        cases.append(run_case("A", refine=r, lintel_factor=1.0))
        cases.append(run_case("A", refine=r, lintel_factor=0.15))
        cases.append(run_case("B", refine=r, bending_factor=1.0, shear_factor=1.0))
        cases.append(run_case("B", refine=r, bending_factor=0.15, shear_factor=1.0))
        cases.append(run_case("B", refine=r, bending_factor=0.15, shear_factor=0.1))
    return dict(status="ELASTIC_DIAGNOSTIC_NOT_ACCEPTANCE", cases=cases, element_check=dispbeam_ignores_shear())


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=1))
