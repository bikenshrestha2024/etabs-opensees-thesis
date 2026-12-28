"""Isolated R90 embedded plate study. Source models and nonlinear jobs stay untouched.
[REF docs/validation/P25.md, NBC 105:2025 §§3.4,5.2,6,7]
"""

import csv
import json
import math
import re
import runpy
from collections import Counter, defaultdict
from pathlib import Path

from components.modal.storey_mass_convention import storey_shares
from components.model.linear_domain import verified_script
from components.nbc105.constants import GRAVITY_M_S2 as G
from components.nonlinear_time_history.wall_steel_plates import require_no_plate
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case

STEEL = 7.85 * G  # 7850 kg/m³ per Claude's P25 wall_steel_plates.WEIGHT
SHS = 76.972865  # Retained brace unit weight (kN/m³), do not change source
T = 0.025
OFFSET = 8000000
SECTION = 8700000
# Two outer concrete skins. Preserve membrane EA and bending EI by matching
# the zeroth and second thickness moments about their common centre.


def skins(thickness):
    """Equivalent RC thickness (m), stiffness fraction. Only analysed candidates. [REF docs/source/components/nbc105/p25.py.md]"""
    if thickness not in (0.020, T, 0.030):
        raise ValueError("Study thickness must be 20, 25 or 30 mm")
    effective = math.sqrt((0.6**3 - thickness**3) / (0.6 - thickness))
    return effective, (0.6 - thickness) / effective


TE, EF = skins(T)


def require(check, msg):
    """Stop with ``msg`` when a check of the plate study fails. [REF docs/source/components/nbc105/p25.py.md]"""
    if not check:
        raise ValueError(msg)


def plan(case, script, *, thickness=T, participation=1.0):
    """Plate elements, added weight and added mass of one layout, from the verified beam script and the saved model. [REF docs/source/components/nbc105/p25.py.md]"""
    skins(thickness)
    require(
        participation == 1.0 or (participation == 0.5 and thickness == T),
        "plate stiffness",
    )
    variant = (
        {}
        if (thickness, participation) == (T, 1.0)
        else {"sensitivity_m": thickness, "stiffness_factor": participation}
    )
    model = case.payload
    require_no_plate(model)
    name = case.root.name

    def read(kind):
        with script.with_name(f"{name}_{kind}.csv").open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    elements = read("Elements")
    counts = Counter(x["family"] for x in elements)
    walls = [x for x in elements if x["family"] == "SHEAR WALL"]
    ids = {int(x["element"]) for x in walls}
    source = {str(x["source"]) for x in walls}
    require(
        len(ids) == 3400
        and counts["COUPLING BEAM"] == 200
        and len(elements) == len({x["element"] for x in elements}),
        "R90 mesh",
    )
    require(
        not {int(x["element"]) for x in elements} & {v + OFFSET for v in ids},
        "plate tag collision",
    )
    # Consistent quarter loads at each source rectangular panel corner.
    # Retain the original source-distributed mass policy through the numerical edge splits.
    extra = defaultdict(float)
    volume = 0.0
    included = 0
    for s in model["shells"]:
        if s["category"] != "SHEAR WALL" or str(s["object"]) not in source:
            continue
        prop = s["properties"]
        require(
            math.isclose(prop["thickness"], 0.6)
            and math.isclose(prop["weight"], 24.992618),
            "wall properties",
        )
        volume += s["area"] * thickness
        included += 1
        for n in s["nodes"]:
            extra[int(n)] += s["area"] * thickness * (STEEL - prop["weight"]) / 4
    require(
        included == 3200 and abs(volume - 3230 * thickness) < 0.0001,
        f"wall coverage {included}, {volume}",
    )
    require(
        all(
            abs(f["properties"]["weight"] - SHS) < 1e-5
            for f in model["frames"]
            if f["category"] == "BRACE"
        ),
        "steel unit weight",
    )
    dz = [0.0] * 25
    masses = {}
    z = [3.8 * (i + 1) for i in range(25)]
    for n, w in sorted(extra.items()):
        key = str(n)
        require(key in model["nodal_mass"], "missing source mass")
        at_base = all(model["supports"].get(key, [0] * 6)[:2])
        masses[n] = [0 if at_base else w / G, w / G]
        if not at_base:
            for j, share in storey_shares(model["nodes"][key][2], z, 0.0):
                dz[j] += w * share
    return {
        **variant,
        "layout": name,
        "model": case.model_sha256,
        "config": case.config_sha256,
        "script": sha256_file(script),
        "tcl": sha256_file(script.with_suffix(".tcl")),
        "counts": dict(counts),
        "plate_ids": sorted(ids),
        "wall_nodes": {
            int(x["element"]): [int(x[f"node_{i}"]) for i in range(1, 5)] for x in walls
        },
        "delta_kN": dict(extra),
        "volume_m3": volume,
        "dm": masses,
        "story_added_kN": dz,
        "full_added_kN": sum(extra.values()),
    }


# Observer reads each domain tag exactly once per sample. Forces are signed global end vectors.
OBSERVER = """
def _capture(path):
    ns=sorted(ops.getNodeTags())
    es=sorted(ops.getEleTags())
    vals=[ops.eleForce(e) for e in es]
    sizes=[len(v) for v in vals]
    u=np.array([ops.nodeDisp(n) for n in ns])
    flat=np.concatenate(vals)
    if min(sizes)<1 or not np.isfinite(flat).all() or not np.isfinite(u).all():
        raise ValueError("Invalid recorder vector")
    np.savez_compressed(path,nodes=ns,displacements=u,tags=es,sizes=sizes,global_end_forces=flat)
"""


def checked_plan(case, specfile):
    """Recompute a saved quantity trial from the actual geometry before reuse. [REF docs/source/components/nbc105/p25.py.md]"""
    spec = plan(case, verified_script(case))
    saved = json.loads(Path(specfile).read_bytes())
    if "boundary_trial" in saved:
        from components.nbc105.p25_boundary_run import apply

        spec = apply(case, spec)
    require(json.loads(json.dumps(spec)) == saved, "different plate spec")
    return spec


def generate(case, out, *, thickness=T, participation=1.0, boundary=False):
    """Write the plated script of one layout with its plate data into a new folder. [REF docs/source/components/nbc105/p25.py.md]"""
    script = verified_script(case)
    require(script, "verified beam scripts required")
    spec = plan(case, script, thickness=thickness, participation=participation)
    if boundary:
        from components.nbc105.p25_boundary_run import apply

        spec = apply(case, spec)
    te, ef = skins(thickness)
    modulus = "2e8" if participation == 1.0 else "1e8"
    name = case.root.name
    folder = out / name
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "Plate.json").write_text(json.dumps(spec), encoding="utf8")
    src = script.read_text(encoding="utf-8-sig")

    def sub(pattern, replace, count):
        nonlocal src
        src, n = re.subn(pattern, replace, src, flags=re.MULTILINE)
        require(n == count, f"script mismatch {pattern} {n} vs {count}")

    # Do not alter a slab or a coupling beam. Both concrete and plate sections have zero
    # density because their weights and masses are already assigned explicitly.
    def section(m):
        return f"    ops.section('ElasticMembranePlateSection', 500000, {float(m[1]) * ef!r}, 0.2, {te!r}, 0.0)\n    ops.section('ElasticMembranePlateSection', {SECTION}, {modulus}, 0.3, {thickness}, 0.0)"

    sub(
        r"^    ops.section\('ElasticMembranePlateSection', 500000, (\S+), 0.2, 0.6, 0.0\)",
        section,
        2,
    )
    ids = set(spec["plate_ids"])

    def shell(m):
        if spec["wall_nodes"].get(int(m[1])) != list(map(int, m[2].split(","))):
            return m[0]
        return (
            m[0]
            + f"\n    ops.element('ShellMITC4', {int(m[1]) + OFFSET}, {m[2]}, {SECTION})"
        )

    sub(
        r"^    ops.element\('ShellMITC4', (\d+), ([0-9, ]+), 500000\)",
        shell,
        (len(ids) + 200) * 2,
    )
    require(src.count(", 8700000)") == 2 * len(ids), "missing plate")
    sub(
        r"^        ops.mass\(\*row\)",
        """        if row[0] in P25_MASS:
            h,v=P25_MASS[row[0]]
            row[1]+=h
            row[2]+=h
            row[3]+=v
        ops.mass(*row)""",
        2,
    )
    sub(
        r"^    ops.pattern\('Plain', 700005, 700005\)",
        lambda m: (
            m[0]
            + """
    for node,weight in P25_WEIGHT.items():
        ops.load(node,0.,0.,-weight,0.,0.,0.)"""
        ),
        2,
    )
    sub(
        "^import openseespy.opensees as ops",
        lambda m: (
            m[0]
            + "\nP25_MASS="
            + repr(spec["dm"])
            + "\nP25_WEIGHT="
            + repr(spec["delta_kN"])
        ),
        1,
    )
    sub(
        "^def coefficient",
        lambda m: (
            "INPUT['preloadWeight']+="
            + repr(spec["full_added_kN"])
            + "\nINPUT['fullWeight']+="
            + repr(spec["full_added_kN"])
            + "\nINPUT['weights']=[w+delta for w,delta in zip(INPUT['weights'],"
            + repr(spec["story_added_kN"])
            + ",strict=True)]\n"
            + OBSERVER
            + "\n"
            + m[0]
        ),
        1,
    )
    sub(
        r"^        lateral = u-cache",
        lambda m: '        _capture(folder/(name+"_domain.npz"))\n' + m[0],
        1,
    )
    sub(
        "^        np.savetxt.*ULS_gravity_supports.*",
        lambda m: '        _capture(folder/"ULS_gravity_domain.npz")\n' + m[0],
        1,
    )
    sub(
        "^            reactions = _gravity.*",
        lambda m: m[0] + '\n            _capture(folder/"gravity_domain.npz")',
        1,
    )
    sub(
        "^    gravity = _gravity.*",
        lambda m: (
            m[0]
            + """
    _capture(folder/(state+"_preload_domain.npz"))
    all_nodes=sorted(ops.getNodeTags())
    actual=sum(ops.nodeMass(n,1) for n in all_nodes)*9.81
    if abs(actual-sum(INPUT["weights"]))>.01:
        raise ValueError(f"Seismic ledger mismatch {actual} vs {sum(INPUT['weights'])}")"""
        ),
        1,
    )
    sub(
        "^    modal = np.empty.*",
        lambda m: m[0] + "\n    nodal=np.empty((len(lam),len(all_nodes),6))",
        1,
    )
    sub(
        "^        modal\\[j\\] = .*",
        lambda m: (
            m[0]
            + "\n        nodal[j]=np.array([ops.nodeDisp(n) for n in all_nodes])*sign"
        ),
        1,
    )
    sub(
        "^ +global_end_forces=scale\\*envelope\\)",
        lambda m: (
            m[0][:-1]
            + ",nodes=all_nodes,displacements=amp*cqc(nodal*gamma[:,None,None],rho))"
        ),
        1,
    )
    if boundary:
        src = "# " + spec["boundary_trial"] + "\n" + src
        src = src.replace(
            "INPUT['preloadWeight']+=",
            f"INPUT['boundary_trial']={spec['boundary_trial']!r}\nINPUT['preloadWeight']+=",
        )
    if "sensitivity_m" in spec:
        src = (
            f"# Research sensitivity {1000 * thickness:g} mm, plate stiffness factor {participation:g}\n"
            + src
        )
        src = src.replace(
            "INPUT['preloadWeight']+=",
            f"INPUT['plate_variant']=({thickness!r},{participation!r})\nINPUT['preloadWeight']+=",
        )
    (folder / f"{name}.py").write_text(src, encoding="utf8")
    return folder


def solve(root, out, name, *, thickness=T, participation=1.0, boundary=False):
    """Run gravity, static and modal steps of one plated layout. [REF docs/source/components/nbc105/p25.py.md]"""
    from threadpoolctl import threadpool_limits

    case = load_case(root / name)
    folder = generate(
        case, out, thickness=thickness, participation=participation, boundary=boundary
    )
    if boundary or (thickness, participation) != (T, 1.0):
        from components.nbc105 import p25_tcl

        p25_tcl.generate(case, out)
    code = runpy.run_path(str(folder / f"{name}.py"))
    with threadpool_limits(limits=1):
        code["build"]("uls", linear=True)
        ops = code["ops"]
        print(
            "Mass",
            sum(ops.nodeMass(n, 1) for n in ops.getNodeTags()) * G,
            sum(code["INPUT"]["weights"]),
            flush=True,
        )
        require(
            abs(
                sum(ops.nodeMass(n, 1) for n in ops.getNodeTags()) * G
                - sum(code["INPUT"]["weights"])
            )
            < 0.01,
            "seismic weight mismatch",
        )
        code["run_standalone"]("all", output=folder / "analysis")
    from components.shared.disk_space import compress

    compress(folder)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("batch", type=Path)
    parser.add_argument("layout", choices=[f"M{i}" for i in range(7)])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--compress", action="store_true")
    args = parser.parse_args()
    root, batch, name = args.root.resolve(), args.batch.resolve(), args.layout
    if args.write:
        from components.nbc105 import p25_tcl

        selected = load_case(root / name)
        generate(selected, batch)
        p25_tcl.generate(selected, batch)
    elif args.compress:
        from components.shared.disk_space import compress

        require((batch / name / "Plate.json").is_file(), "Missing plate specification")
        compress(batch / name)
    else:
        solve(root, batch, name)
