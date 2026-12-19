"""Bound the local core slab response without adding a support to a building."""

from pathlib import Path
import sys, csv, math, json, os

for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"
import openseespy.opensees as ops


def refined(el, edge, prop, factor, mu):
    from core_patch import template, check

    cells = template()
    areas = check(cells)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    tags = {p: i + 1 for i, p in enumerate(areas)}
    mass = {}
    for (x, y), n in tags.items():
        ops.node(n, x, y, 3.8)
        restrained = y in (6, 12) or x == 12
        fix = int(restrained and edge == "rotation_fixed")
        ops.fix(n, 1, 1, int(restrained), fix, fix, 1)
        mass[n] = mu * areas[x, y]
        ops.mass(n, 0.0, 0.0, mass[n], 0.0, 0.0, 0.0)
    ops.section(
        "ElasticMembranePlateSection",
        1,
        prop["E"],
        prop["nu"],
        prop["thickness"],
        0.0,
        factor,
    )
    for i, cell in enumerate(cells, 1):
        ops.element(el, i, *[tags[p] for p in cell], 1)
    return solve(el, "local", edge, mu, mass, len(cells), [tags[x, 9] for x in (8, 16)])


def strip(el, h, edge, prop, factor, mu):
    nx, ny = round(8 / h), round(6 / h)

    def node(i, j):
        return 1 + i + (nx + 1) * j

    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    mass = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            tag = node(i, j)
            ops.node(tag, 8 + i * h, 6 + j * h, 3.8)
            restrained = j in (0, ny) or i == nx // 2
            fix = int(restrained and edge == "rotation_fixed")
            ops.fix(tag, 1, 1, int(restrained), fix, fix, 1)
            mass[tag] = (
                mu * h * h * (0.5 if i in (0, nx) else 1) * (0.5 if j in (0, ny) else 1)
            )
            ops.mass(tag, 0.0, 0.0, mass[tag], 0.0, 0.0, 0.0)
    ops.section(
        "ElasticMembranePlateSection",
        1,
        prop["E"],
        prop["nu"],
        prop["thickness"],
        0.0,
        factor,
    )
    for i in range(nx):
        for j in range(ny):
            ops.element(
                el,
                1 + i + j * nx,
                node(i, j),
                node(i + 1, j),
                node(i + 1, j + 1),
                node(i, j + 1),
                1,
            )
    return solve(el, h, edge, mu, mass, nx * ny, [node(i, ny // 2) for i in (0, nx)])


def solve(el, h, edge, mu, mass, panels, mid):
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    eig = ops.eigen(2)
    assert len(eig) == 2 and min(eig) > 0
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n, m in mass.items():
        ops.load(n, 0.0, 0.0, -m * 9.81, 0.0, 0.0, 0.0)
    assert ops.analyze(1) == 0
    ops.reactions()
    W = math.fsum(mass.values()) * 9.81
    R = math.fsum(ops.nodeReaction(n, 3) for n in mass)
    u = [ops.nodeDisp(n, 3) * 1000 for n in mid]
    assert (
        math.isclose(W, 48 * mu * 9.81, rel_tol=1e-9)
        and abs(R - W) < 1e-6
        and abs(u[0] - u[1]) < 1.0e-6
    )
    return dict(
        shell=el,
        pitch_m=h,
        line_rotation=edge,
        panels=panels,
        load_kN=W,
        recovered_kN=R,
        left_mm=u[0],
        right_mm=u[1],
        f1_Hz=math.sqrt(eig[0]) / (2 * math.pi),
        f2_Hz=math.sqrt(eig[1]) / (2 * math.pi),
    )


def audit(home):
    root = home / "Layouts/M0"
    model = json.loads((root / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
    cfg = json.loads((root / "OpenSees_Complete_Model_Config_V118.json").read_bytes())
    mass = {
        (x, y): model["nodal_mass"][n]
        for n, (x, y, z) in model["nodes"].items()
        if z == 3.8 and 8 <= x <= 16 and 6 < y < 12 and n in model["nodal_mass"]
    }
    mu = mass[9, 9]
    assert all(
        math.isclose(mass[x, y], mu * (0.5 if x in (8, 16) else 1), rel_tol=1e-8)
        for x in range(8, 17)
        if x != 12
        for y in range(7, 12)
    )
    core = [
        c
        for c in model["shells"]
        if c["category"] == "FLOOR" and c["object"] in ("866", "891")
    ]
    prop = core[0]["properties"]
    assert len(core) == 48 and all(c["properties"] == prop for c in core)
    del model
    rows = []
    for edge in ("rotation_fixed", "rotation_free"):
        for el in ("ShellDKGQ", "ShellMITC4"):
            rows.append(refined(el, edge, prop, cfg["slab_bending_factor"], mu))
            for h in (1.0, 0.5, 0.25, 0.125):
                res = strip(el, h, edge, prop, cfg["slab_bending_factor"], mu)
                rows.append(res)
                print(
                    el,
                    edge,
                    h,
                    round(res["f1_Hz"], 4),
                    round(res["left_mm"], 4),
                    flush=True,
                )
    ops.wipe()
    with (home / "Core_Slab_Convergence.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
