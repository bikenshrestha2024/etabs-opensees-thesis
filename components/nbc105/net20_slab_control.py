"""Matched CHS406.4x20 static load-path controls. [REF docs/validation/NET20_406.md]"""
import json
import re

import numpy as np
from threadpoolctl import threadpool_limits

from components.nbc105.p28_linear import rows, save, require, sha256_file


def floor_variant(text, element):
    """Isolate the floor formulation. Never substitute wall panels. [REF docs/validation/NET20_406.md]"""
    require(element in ("ShellMITC4", "ShellDKGQ"), "unknown slab")
    pattern = r"(?m)^    ops\.element\('ShellMITC4', (\d+), (\d+), (\d+), (\d+), (\d+), 500001\)$"
    data = re.findall(pattern, text)
    require(len(data) == 14000 and data[:7000] == data[7000:] and
            len({v[0] for v in data}) == 7000, "floor size, tag or ULS/SLS mismatch")
    return re.sub(pattern, lambda m: m.group().replace("ShellMITC4", element), text), data[:7000]


def control(study, name, element):
    """Record gravity segment forces and M1 unit-load path. [REF docs/validation/NET20_406.md]"""
    path = study / "Frame20" / name / (name + ".py")
    sha = sha256_file(path)
    require({r["script"] for r in rows(path.parent / "Audit.csv")} == {sha}, "unmatched trial")
    source, floor = floor_variant(path.read_text(encoding="utf8"), element)
    ns = {"__file__": str(path), "__name__": "_slab_control"}
    exec(compile(source, str(path), "exec"), ns)
    ops = ns["ops"]
    out = study / "SlabControl" / name / element
    out.mkdir(parents=True, exist_ok=True)
    payload = json.loads((study.parent / "Common480_CHS406x20_P28" / name /
                          "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    require([list(map(int, t[1:])) for t in floor] ==
            [s["nodes"] for s in payload["shells"] if s["category"] == "FLOOR"], "different floor topology")
    with threadpool_limits(1):
        reaction = ns["_gravity"]("gravity")
        applied = ns["INPUT"]["fullWeight"]
        require(abs(reaction[:, 2].sum()-applied) < .05, "gravity imbalance")
        output = []
        for i, f in enumerate(payload["frames"]):
            if f["category"] not in ("BEAM", "COLUMN"):
                continue
            tag = 100001 + i
            require(list(ops.eleNodes(tag)) == f["nodes"], "member mismatch")
            values = np.asarray(ops.eleResponse(tag, "localForce")).reshape(2, 6)
            require(np.isfinite(values).all(), "bad forces")
            for node, v in zip(f["nodes"], values, strict=True):
                output.append(dict(tag=tag, node=node, kind=f["category"], member=f["object"],
                                   **dict(zip(("N","Vy","Vz","T","My","Mz"), v, strict=True))))
        require(len(output) == 7500, "missing segments")
        save(out / "Gravity.csv", output)
        save(out / "Audit.csv", [dict(layout=name, formulation=element, script=sha, weight_kN=applied,
                                        support_kN=reaction[:,2].sum(), solver=ops.version(), panels=len(floor))])
        if name == "M1":
            # Linear influence test, no gravity, no changes to connections/apex restraints.
            ns["build"]("gravity", linear=True)
            node = 3938
            ns["_static"](([node], np.array([[0.,0.,-1000.,0.,0.,0.]])), second=True)  # Iterate on residual with linear transforms.
            tags = {int(t[0]) for t in floor}
            data = []
            for tag in ops.getEleTags():
                nodes = list(ops.eleNodes(tag))
                if node not in nodes:
                    continue
                f = np.asarray(ops.eleForce(tag)).reshape(len(nodes), 6)[nodes.index(node)]
                kind = ("FLOOR" if tag in tags else payload["frames"][tag-100001]["category"]
                        if 0 <= tag-100001 < len(payload["frames"]) else "OTHER")
                data.append(dict(tag=tag, kind=kind, type=ops.eleType(tag), vertical_kN=f[2],
                                 Mx_kNm=f[3], My_kNm=f[4], uz_mm=ops.nodeDisp(node,3)*1000))
            require(abs(sum(x["vertical_kN"] for x in data)+1000) < .001, "apex imbalance")
            save(out / "Apex.csv",data)
        ops.wipe()


def compare(study, name):
    """Compare paired gravity ends in the same local coordinates. [REF docs/validation/NET20_406.md]"""
    folder = study / "SlabControl" / name
    data = [rows(folder / scheme / "Gravity.csv") for scheme in ("ShellMITC4","ShellDKGQ")]
    result = []
    for group in ("BEAM", "COLUMN"):
        a,b = [[r for r in table if r["kind"] == group] for table in data]
        require([(r["node"], r["tag"]) for r in a] == [(r["node"], r["tag"]) for r in b], "different stations")
        for key in ("N","Vy","Vz","T","My","Mz"):
            x,y = (np.array([float(r[key]) for r in table]) for table in (a,b))
            i = int(np.argmax(abs(y-x)))
            result.append(dict(layout=name, kind=group, action=key, stations=len(x), max_MITC4=max(abs(x)),
                               max_DKGQ=max(abs(y)), max_change=abs(y[i]-x[i]), member=a[i]["member"],
                               node=a[i]["node"], tag=a[i]["tag"], MITC4=x[i], DKGQ=y[i]))
    save(folder / "GravityComparison.csv", result)
    return result



def strip(element, divisions, width):
    """Independent two-panel convergence example, no tower actions. [REF docs/validation/NET20_406.md]"""
    import openseespy.opensees as ops

    n = divisions
    require(element in ("ShellMITC4", "ShellDKGQ") and n >= 4 and n % 2 == 0, "mesh")
    require(width in (0.48, 0.55), "width")
    # Two 6x6 m thin plates. A prismatic beam shares every joint on
    # the common edge y=0. Outer edges simply supported in Z. Linear
    # bending only, no membrane strain, offsets, gravity or brace.
    ec, length = 33541020., 6.
    step = length / n
    def node(i, j):
        return 1 + i * (2 * n + 1) + j
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    try:
        for i in range(n + 1):
            for j in range(2*n + 1):
                t = node(i, j)
                ops.node(t, i*step, (j-n)*step, 0.)
                ops.fix(t, 1, 1, int(i in (0,n) or j in (0,2*n)), 0, 0, 1)
        ops.section("ElasticMembranePlateSection", 1, 2*ec, .2, .070, 0.)
        ops.geomTransf("Linear", 1, 0, 0, 1)
        for i in range(n):
            for j in range(2*n):
                ops.element(element, n+1+2*n*i+j, node(i,j), node(i+1,j),
                            node(i+1,j+1), node(i,j+1), 1)
            ops.element("elasticBeamColumn", i+1, node(i,n), node(i+1,n), width,
                        ec, ec/2.4, .02576564014075, .35*width/12, .35*width**3/12, 1)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(node(n//2,n), 0., 0., -1000., 0., 0., 0.)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("UmfPack")
        ops.algorithm("Linear")
        ops.integrator("LoadControl", 1.)
        ops.analysis("Static")
        require(ops.analyze(1) == 0, "strip analysis failed")
        ops.reactions()
        vertical = sum(ops.nodeReaction(t,3) for t in ops.getNodeTags())
        require(abs(vertical - 1000) < 1.e-4, "strip support imbalance")
        beam = ops.eleForce(n//2, 9) + ops.eleForce(n//2+1, 3)
        shell = sum(ops.eleForce(n+1+2*n*(n//2+a)+n+b, k) for a,b,k in
                    ((-1,-1,15),(-1,0,9),(0,-1,21),(0,0,3)))
        require(abs(beam+shell+1000.) < 1.e-5, "strip midpoint imbalance")
        # Compare a regular section x=1.5 m just to the left of the cut.
        return dict(formulation=element, width_mm=int(round(width*1000)), divisions=n, spacing_m=step,
                    deflection_mm=-1000*ops.nodeDisp(node(n//2,n),3), beam_at_load_kN=-beam,
                    slab_at_load_kN=-shell, quarter_moment_kNm=abs(ops.eleForce(n//4,11)),
                    support_total_kN=vertical, solver=ops.version())
    finally:
        ops.wipe()
