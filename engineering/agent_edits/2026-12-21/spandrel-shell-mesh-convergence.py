"""Mesh convergence of the V156 spandrel (coupling beam) modelled with ShellMITC4 + ElasticMembranePlateSection.

Lintel geometry as in the V156 plan: ln = 2.0 m, h = 1.5 m, tw = 0.6 m, E = 33.54 GPa, nu = 0.2. Left edge clamped,
right edge guided (no rotation, no axial movement, one common vertical displacement), shear P at the right edge.
Reports P/delta for meshes nx x nz against the Timoshenko fixed-guided beam stiffness used by the TBI option
(components.sections.coupling_beam_hinge.beam_shear_stiffness) and against the finest mesh (continuum reference).
Scratch diagnostic; no model change.
"""
import json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
import openseespy.opensees as ops
from components.sections.coupling_beam_hinge import beam_shear_stiffness

LN, H, TW, E, NU, P = 2.0, 1.5, 0.6, 33541019.999999993, 0.2, 1000.0


def solve(nx, nz):
    ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
    tag = lambda i, k: 1 + i + k * (nx + 1)
    for k in range(nz + 1):
        for i in range(nx + 1):
            ops.node(tag(i, k), LN * i / nx, 0.0, H * k / nz)
    ops.section("ElasticMembranePlateSection", 1, E, NU, TW, 0.0)
    e = 1
    for k in range(nz):
        for i in range(nx):
            ops.element("ShellMITC4", e, tag(i, k), tag(i + 1, k), tag(i + 1, k + 1), tag(i, k + 1), 1); e += 1
    lead = tag(nx, 0)
    for k in range(nz + 1):
        ops.fix(tag(0, k), 1, 1, 1, 1, 1, 1)
        n = tag(nx, k)
        ops.fix(n, 1, 1, 0, 1, 1, 1)  # guided: no axial, out-of-plane or rotation; vertical free
        if n != lead:
            ops.equalDOF(lead, n, 3)
    for k in range(1, nz):  # interior nodes: out-of-plane motion is decoupled in-plane; hold it
        for i in range(1, nx):
            ops.fix(tag(i, k), 0, 1, 0, 1, 0, 1)
    for i in range(1, nx):
        for k in (0, nz):
            ops.fix(tag(i, k), 0, 1, 0, 1, 0, 1)
    ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1); ops.load(lead, 0, 0, P, 0, 0, 0)
    ops.constraints("Transformation"); ops.numberer("RCM"); ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-12, 4); ops.algorithm("Linear"); ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1) != 0:
        raise RuntimeError(f"mesh {nx}x{nz} failed")
    return P / ops.nodeDisp(lead, 3)


k_tbi = beam_shear_stiffness(e_kpa=E, nu=NU, ln_m=LN, depth_m=H, tw_m=TW, bending_factor=1.0, shear_factor=None)
rows = [dict(mesh=f"{nx}x{nz}", nx=nx, nz=nz, k=solve(nx, nz)) for nx, nz in
        ((2, 1), (2, 2), (4, 2), (4, 3), (8, 6), (16, 12), (32, 24), (64, 48))]
ref = rows[-1]["k"]
for r in rows:
    r["k_over_finest"] = r["k"] / ref
    r["k_over_TBI_beam"] = r["k"] / k_tbi
print(json.dumps(dict(k_TBI_beam_kN_per_m=k_tbi, rows=rows), indent=1))
