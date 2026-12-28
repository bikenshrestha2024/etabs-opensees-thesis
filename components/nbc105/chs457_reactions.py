"""Trace NET60 static wall actions back to the physical foundation.
[REF docs/validation/CHS457_REACTIONS.md]
"""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.nbc105 import chs457, chs457_net
from components.nbc105 import chs457_walls as walls
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file

# [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]
SUPPORTS = (
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    13,
    14,
    23,
    24,
    25,
    26,
    35,
    36,
    41,
    42,
    51,
    52,
    53,
    54,
    63,
    64,
    69,
    70,
    71,
    72,
    73,
    74,
    75,
    76,
)
DOF = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")


def _sum(values, points):
    result = values.sum(axis=0, dtype=float)
    result[3:] += np.cross(points, values[:, :3]).sum(axis=0)
    return result


def _wall(cuts, actions):
    # Invert wall_section_actions._terms at the bottom edge, then transport
    # moments from each section centroid to the original global origin.
    values, points = [], []
    for c, (p, v, q, t, m, b) in zip(cuts, actions, strict=True):
        s = sum(c["ends_m"]) / 2
        u = c["plane_m"]
        if c["axis"] == 0:
            points.append([s, u, 0.0])
            values.append([v, q, -p, b, -m, t])
        else:
            points.append([u, s, 0.0])
            values.append([q, v, -p, m, b, t])
    return _sum(np.array(values), np.array(points))


def _local(elements, reactions, loads):
    gap = abs(elements - reactions - loads).max(axis=0)
    require(max(gap) < 1e-6 and np.isfinite(gap).all(), "base node equilibrium")
    return max(gap[:3]), max(gap[3:])


def _loads(script, delta, count):
    # The R84 source digest is verified by walls.sections. Read only the five
    # gravity pattern literals, without executing a model or reading a solver.
    part = script.split("def _loads_gravity():", 1)[1].split("def _loads_uls():", 1)[0]
    blocks = part.split("json.loads('''")[1:]
    require(len(blocks) == 5 and "# 'Live'" in blocks[0], "gravity pattern order")
    dead = np.zeros((count, 6))
    live = np.zeros_like(dead)
    for i, block in enumerate(blocks):
        data = np.array(json.loads(block.split("'''", 1)[0]))
        np.add.at(live if i == 1 else dead, data[:, 0].astype(int), data[:, 1:])
    for tag, vector in delta.items():
        dead[int(tag)] += vector
    return dead, live


def _static(folder, files, params):
    yield "gravity", 1.0, 1.0, None, None
    yield "ULS_gravity", *params["strengthGravity"], None, None
    for state in ("uls", "sls"):
        path = folder / f"{state}_static.csv"
        require(sha256_file(path) == files[path.name], "static ledger")
        by_case = defaultdict(list)
        for v in rows(path):
            by_case[v["case"]].append(v)
        for case, axis, eq, ecc, d, l in params["schedule"][state]:
            floor = by_case.pop(case)
            require(
                [int(r["storey"]) for r in floor] == list(range(1, 26))
                and all(
                    r["axis"] == axis
                    and tuple(float(r[k]) for k in ("E", "ecc", "D", "L"))
                    == (eq, ecc, d, l)
                    for r in floor
                ),
                "story schedule",
            )
            force = np.array([float(r["Fi_kN"]) for r in floor])
            require(
                abs(force.sum() - float(floor[0]["V_kN"])) < 1e-6, "summed base shear"
            )
            i = "XY".index(axis)
            lateral = np.zeros((25, 6))
            lateral[:, i] = force
            lateral[:, 5] = (2 * i - 1) * ecc * 0.05 * params["width"][i] * force
            yield case, d, l, params["masters"], lateral
        require(not by_case, "unexpected ledger")


def _read(folder, files, key):
    path = folder / key
    require(sha256_file(path) == files[key], "changed " + key)
    return path


def _layout(root, study, name, ref, grade=60, *,net45=False):
    folder = study / "Run" / name
    files, code = walls._identity(folder, name,net45=net45)
    receipt = json.loads((folder / "Trial.json").read_bytes())
    chs457_net.check_grade(receipt, grade, net45=net45, study=study)
    require(ref["model"] == code, "reaction identity")
    params = json.loads((folder / "complete.json").read_bytes())["inputs"]
    obj = walls.sections(root, name)
    mesh = obj.native_mesh
    require(sorted(mesh.supports) == list(SUPPORTS), "physical foundation tags")
    xyz = np.zeros((max(mesh.coords) + 1, 3))
    xyz[list(mesh.coords)] = list(mesh.coords.values())
    base = np.array([i for i in mesh.coords if xyz[i, 2] == 0])
    nodes = {i for _, ns in mesh.layers for i in ns if xyz[i, 2] == 0}
    core = sorted(nodes)
    require(
        len(nodes.intersection(SUPPORTS)) == 14
        and set(base) - nodes == set(SUPPORTS) - nodes,
        "wall supports",
    )
    script = root / "OpenSees_Python" / chs457.EXPORT / (name + ".py")
    dead, live = _loads(
        script.read_text(encoding="utf-8-sig"), receipt["delta"], len(xyz)
    )
    require(
        abs((dead + live)[:, 2].sum() + params["fullWeight"]) < 1e-5
        and abs(live[:, 2].sum() + params["liveWeight"]) < 1e-5,
        "gravity ledger",
    )
    archive = study / "Walls" / name / "Signed.npz"
    require(sha256_file(archive) == ref["archive_sha256"], "cut identity")
    with np.load(archive, allow_pickle=False) as z:
        keys = list(z["cases"])
        ids = np.where(z["z_m"][:, 0] == 0)[0]
        cuts = [obj.cuts[i] for i in ids]
        require(
            len(ids) == 9
            and keys == walls._cases()
            and [c["member"] for c in cuts] == list(z["members"][ids])
            and tuple(z["components"]) == walls.WALL_COMPONENTS
            and z["faces"][0] == "bottom",
            "cut inventory",
        )
        data = z["actions"].sum(axis=1)
    tags = sizes = None
    for case, d, l, masters, lateral in _static(folder, files, params):
        applied = dead * d + live * l
        if masters is not None:
            applied[masters] += lateral
        readings = np.loadtxt(
            _read(folder, files, case + "_supports.csv"), delimiter=","
        )
        require(
            readings.shape == (32, 7)
            and list(np.sort(readings[:, 0])) == list(SUPPORTS),
            "support readings",
        )
        reaction = np.zeros_like(applied)
        reaction[readings[:, 0].astype(int)] = readings[:, 1:]
        with np.load(
            _read(folder, files, case + "_domain.npz"), allow_pickle=False
        ) as state:
            if tags is None:
                tags, sizes = state["tags"], state["sizes"]
                walls._offsets(tags, sizes, mesh.elements)
                endpoint = np.array([i for t in tags for i in mesh.elements[t]])
            require(
                np.array_equal(tags, state["tags"])
                and np.array_equal(sizes, state["sizes"]),
                "end order",
            )
            element = np.zeros_like(applied)
            np.add.at(element, endpoint, state["global_end_forces"].reshape(-1, 6))
        local_f, local_m = _local(element[base], reaction[base], applied[base])
        pier = _wall(cuts, data[keys.index(case), ids, 0, :])
        support = _sum(reaction[core], xyz[core])
        direct = _sum(applied[core], xyz[core])
        error = pier - support - direct
        require(np.max(abs(error)) < 1e-5, "pier and wall support mismatch")
        total = _sum(reaction, xyz)
        ext = _sum(applied, xyz)
        internal = _sum(element, xyz)
        residual = total + ext - internal
        f = max(abs((total + ext)[:3]))
        m = max(abs(residual[3:]))
        require(
            np.isfinite(residual).all() and f < 0.001 and m < 0.1, "assembly imbalance"
        )
        row = {
            "layout": name,
            "case": case,
            "D": d,
            "L": l,
            "direct_base_D_L_kN": -applied[base, 2].sum(),
            "max_node_kN": local_f,
            "max_node_kNm": local_m,
            "max_cut_kN": max(abs(error[:3])),
            "max_cut_kNm": max(abs(error[3:])),
            "global_force_kN": f,
            "assembly_moment_kNm": m,
        }
        for label, v in (
            ("applied", ext),
            ("reactions", total),
            ("internal", internal),
            ("core_support", support),
            ("core_direct", direct),
            ("cut", pier),
        ):
            row.update({label + "_" + k: x for k, x in zip(DOF, v, strict=True)})
        yield row


def build(root, study, out, *, grade=60,net45=False):
    """Verify M0–M6 signed static forces and moments in kN and kN m.
    [REF docs/validation/CHS457_REACTIONS.md]
    """
    root, study, out = map(Path, (root, study, out))
    refs = rows(study / "Walls/Index.csv")
    require([r["layout"] for r in refs] == list(NAMES), "incomplete layouts")
    records = []
    summary = []
    for ref in refs:
        name = ref["layout"]
        cases = list(_layout(root, study, name, ref, grade,net45=net45))
        require(
            len(cases) == 34
            and {r["case"] for r in cases}
            == set(walls._cases()) - {"uls_preload", "sls_preload"},
            "static coverage",
        )
        records.extend(cases)
        summary.append(
            {
                "layout": name,
                "trial": ref["model"],
                "cuts_sha256": ref["archive_sha256"],
                "signed_cases": len(cases),
                "supports": len(SUPPORTS),
                "base_piers": 9,
                **{
                    k: max(r[k] for r in cases)
                    for k in (
                        "max_node_kN",
                        "max_node_kNm",
                        "max_cut_kN",
                        "max_cut_kNm",
                        "global_force_kN",
                        "assembly_moment_kNm",
                    )
                },
            }
        )
    save(out / "Balance.csv", records)
    save(out / "Summary.csv", summary)
    return summary
