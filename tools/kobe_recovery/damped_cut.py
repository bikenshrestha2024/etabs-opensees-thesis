"""Compare recorded tower damping on a prescribed subassembly. [REF damped_cut.py.md]"""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from . import opening_reversal as study
from .m6_wall_audit import digest, require

i = study.i
STRUCTURE = {"ElasticTimoshenkoBeam3d", "ForceBeamColumn3d", "ShellDKGQ", "ShellMITC4"}
EXCLUDED = {"TwoNodeLink", "ZeroLength", "CorotTruss", "ElasticBeam3d"}


def project(vector, relative):
    length = math.hypot(*vector)
    require(length > 0 and len(vector) == 3, "Invalid link")
    return math.sumprod(vector, relative) / length


def controls(receipt, model_sha256):
    doc = json.loads(receipt.read_bytes())
    scope = doc["scope"]
    require(
        scope["layout"] == "M6"
        and scope["orientation"] == receipt.parent.name
        and scope["model_sha256"] == model_sha256
        and scope.get("wall_control") == "FITTED_WALL_RESEARCH"
        and bool(scope.get("fitted_trial_sha256")),
        "Damping receipt does not match assembly",
    )
    d = doc["damping"]
    eigenvalue = min(d["gravity_loaded_eigenvalues_rad2_s2"])
    require(eigenvalue > 0 and math.isfinite(eigenvalue), "Damping eigenvalue")
    period = math.tau / math.sqrt(eigenvalue)
    a, b = d["alpha_mass_per_s"], d["beta_initial_stiffness_s"]
    require(
        d["method"] == "INITIAL_STIFFNESS_STRUCTURAL_REGIONS"
        and set(d["excluded_element_types"]) == EXCLUDED
        and set(d["element_types"]) == STRUCTURE | EXCLUDED
        and d["target_damping_ratio"] == 0.025
        and a > 0
        and b > 0
        and len(d["anchor_periods_s"]) == 2
        and math.isclose(d["fundamental_period_s"], period)
        and all(
            math.isclose(t, period * f)
            for t, f in zip(d["anchor_periods_s"], (1.5, 0.25), strict=True)
        )
        and all(
            abs((a * t / math.tau + b * math.tau / t) / 2 - 0.025) < 1e-10
            for t in d["anchor_periods_s"]
        ),
        "Damping basis changed",
    )
    return {
        "alpha": a,
        "beta": b,
        "periods": d["anchor_periods_s"],
        "receipt": digest(receipt),
    }


def assign(op, cut, params):
    kinds = {e: op.eleType(e) for e in cut.members}
    require(set(kinds.values()) == STRUCTURE | EXCLUDED, str(Counter(kinds.values())))
    tags = [e for e, k in kinds.items() if k in STRUCTURE]
    nodes = {n for e in tags for n in cut.members[e]}
    orphan = sorted(n for n in set(cut.xyz) - nodes if any(op.nodeMass(n)))
    params["mass_only"] = orphan
    if orphan:
        op.region(
            9402, "-nodeOnly", *orphan, "-rayleigh", params["alpha"], 0.0, 0.0, 0.0
        )
    op.region(
        9401, "-ele", *tags, "-rayleigh", params["alpha"], 0.0, params["beta"], 0.0
    )
    params["counts"] = dict(Counter(kinds.values()))
    params["structural"] = sorted(STRUCTURE)


def inverted_balance(row, damping, inertia):
    """Vertical leg actions and transferred force on beam 379, in kN."""
    z = 3.8 / math.hypot(3.0, 3.8)
    a, b = (z * row[f"link{t}_kN"] for t in (105009, 105010))
    for n, force in ((1204, -a), (1208, -b), (4860, a + b)):
        require(abs(row[f"n{n}_link_kN"] - force) < 1e-8, f"Wrong leg force at {n}")
        row[f"n{n}_damping_kN"] = damping[n][2]
        row[f"n{n}_inertia_kN"] = inertia[n]
        row[f"n{n}_error_kN"] += damping[n][2] + inertia[n]
    # Element resisting forces have the opposite sign to load on the beam.
    row["apex_Fz_kN"] = -row["n4860_link_kN"]
    row["apex_H_kN"] = abs(a - b) * 3.0 / 3.8


def observe(original, args, cut, gravity, masses, *, inverted=False):
    op = args[0]
    op.reactions("-rayleigh")
    damping = {n: tuple(op.nodeReaction(n)) for n in gravity}
    v = {n: tuple(op.nodeVel(n)) for n in gravity}
    # The original sampler restores dynamic reactions. Preserve static member
    # forces for geometry corrections, including the corotational braces.
    effective = {n: i.eq._diff(p, damping[n]) for n, p in gravity.items()}
    r = original(args, cut, effective, masses)
    if inverted:
        inertia = {n: masses[n] * op.nodeAccel(n, 3) for n in i.joint.INVERTED_JOINTS}
        inverted_balance(r, damping, inertia)
    for n in i.joint.JOINTS:
        r[f"n{n}_error_kN"] += damping[n][2]
    for k in (0, 2):
        r[f"balance_{'xyz'[k]}_kN"] -= math.fsum(f[k] for f in damping.values())
    for n, tag in zip((16822, 17029), args[3], strict=True):
        duplicate = cut.members[tag][1]
        r[f"n{n}_damping_kN"] = damping[n][2] + damping[duplicate][2]
    r["damping_kW"] = math.fsum(math.sumprod(v[n], f) for n, f in damping.items())
    for tag in sorted(e for e in cut.members if f"link{e}_mm" in r):
        a, b = cut.members[tag]
        vector = i.eq._diff(cut.xyz[b], cut.xyz[a])
        u = project(vector, i.eq._diff(op.nodeDisp(b)[:3], op.nodeDisp(a)[:3]))
        require(abs(1000 * u - r[f"link{tag}_mm"]) < 1e-8, "FVD projection mismatch")
        r[f"link{tag}_mps"] = project(vector, i.eq._diff(v[b][:3], v[a][:3]))
    require(
        all(map(math.isfinite, r.values())) and r["damping_kW"] >= -1e-8,
        "Invalid state or negative damping power",
    )
    return r


def install(data, doc):
    """Use only the active 3-BC work line, leaving the steel X unaffected."""
    from .diagonal_screen import inputs, schedule

    _, links, nodes, plan = inputs("M6")
    props = doc["links"][0]["parameters"]
    _, expected = schedule(links, nodes, doc["selected"], props["Cd"])
    require(
        doc["selected"] != "Crossed"
        and expected == doc["links"]
        and plan["model_sha256"] == doc["model_sha256"],
        "Incorrect selection",
    )
    active = {u["tag"]: u for u in expected if u["bay"] == "3-BC" and u["storey"] == 13}
    require(
        len(active) == doc["units_per_bay"]
        and len({tuple(r["nodes"]) for r in active.values()}) == 1,
        "Crossed or missing unit",
    )
    original = {t: data["frames"].pop(t) for t in data["links"]}
    for tag, r in active.items():
        base = original[tag % 800000]
        require(base["nodes"] == r["nodes"], "Changed cut work point")
        data["frames"][tag] = base
    data["links"] = {t: dict(r, group="C") for t, r in active.items()}
    data["device"] = props


def install_inverted(data, doc, *, nominal=6200):
    """Replace the two diagonal links in 3-BC using the actual beam midpoint."""
    from .apex_projection import axes

    tags = (105009, 105010)
    legs = [u for u in doc["links"] if u["bay"] == "3-BC" and u["storey"] == 13]
    active = {r["tag"]: r for r in legs}
    require(
        doc["selected"] == "Inverted"
        and doc["nominal"] == nominal
        and len(legs) == 2
        and set(active) == set(data["links"]) == set(tags),
        "Wrong inverted trial or tags",
    )
    original = [data["links"][tag] for tag in tags]
    pairs = axes(data["m"], original)["Inverted"]
    require(pairs == [[1204, 4860], [1208, 4860]], "Changed inverted beam node")
    frames = {}
    props = {"K": data["device"]["K"], "Cd": doc["nominal"], "alpha": 0.4}
    for tag, pair, old in zip(tags, pairs, original, strict=True):
        r = active[tag]
        source = data["frames"][tag]
        require(
            old["nodes"] == source["nodes"]
            and r["source_frame"] == old["source_frame"] == source["object"]
            and r["axis"] == old["axis"] == "X"
            and r["nodes"] == [r["node_i"], r["node_j"]] == pair
            and math.isclose(r["length_m"], math.hypot(3, 3.8), abs_tol=1e-9)
            and r["parameters"] == props,
            "Wrong inverted leg or Maxwell card",
        )
        # Only category and endpoints are consumed for a twoNodeLink.
        frames[tag] = {
            "category": "BRACE",
            "nodes": pair,
            "object": source["object"],
            "length": r["length_m"],
        }
    data["frames"].update(frames)
    data["links"] = {t: dict(r, group="C") for t, r in active.items()}
    data["device"] = props
    data["inverted"] = True


def inverted_selection(home, model, *, common):
    """Keep the archived M6-specific coefficient separate from the shared schedule."""
    from . import inverted_design as design

    nominal = design.COMMON if common else 6200
    root = home / "Layouts_Study" / ("Common" if common else "Inverted")
    selection = root / "Selected/M6.json"
    doc = json.loads(selection.read_bytes())
    require(
        doc["layout"] == "M6"
        and doc["selected"] == "Inverted"
        and doc["nominal"] == nominal
        and doc["units_per_bay"] == 2
        and doc["folder"] == "Apex/M6/" + design.folder(nominal)
        and doc["model_sha256"] == model,
        "Wrong inverted selection",
    )
    if common:
        require(doc == design.schedule("M6", home=home), "Wrong common schedule")
    else:
        plan, points, basis = design.inventory("M6", home)
        require(
            doc["basis"] == basis
            and doc["workbook_sha256"] == plan["workbook_sha256"]
            and doc["links"] == design.legs(plan["links"], points, nominal)
            and doc["model_sha256"] == plan["model_sha256"],
            "Wrong archived M6 inputs",
        )
    return selection, doc, root / "M6"


def inverted_case(data, home, model, *, common=False):
    selection, doc, folder = inverted_selection(home, model, common=common)
    install_inverted(data, doc, nominal=doc["nominal"])
    return selection, doc, folder


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "worker-repo", "out", "receipt"):
        p.add_argument("--" + name, type=Path, required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--selected", action="store_true")
    mode.add_argument("--inverted", action="store_true")
    mode.add_argument("--common", action="store_true")
    p.add_argument("--method", choices=study.METHODS, default="average")
    p.add_argument("--fraction", type=float, default=0.0)
    p.add_argument("--through", type=float, default=3.6)
    p.add_argument("axis", choices=("XY", "YX"))
    p.add_argument("divisions", type=int)
    a = p.parse_args()
    inverted = a.inverted or a.common
    require(
        i.wall_runtime.identity()
        and a.receipt.parent.name == a.axis
        and not a.out.exists(),
        "Wrong solver, axis or directory",
    )
    op = i.joint.walls.native()
    data = i.eq.cube_inputs(i.joint.source(a.direct, a.worker_repo))
    model = digest(a.direct / "XY/model/OpenSees_Complete_Model_Data_V118.json")
    params = controls(a.receipt, model)
    motion_source = study.motion.source
    if a.selected:
        from .diagonal_screen import ROOT

        schedule = ROOT / "Selected/M6.json"
        doc = json.loads(schedule.read_bytes())
        folder = ROOT / doc["folder"]
        require(
            folder.resolve().is_relative_to((ROOT / "Check/M6").resolve())
            and doc["layout"] == "M6"
            and doc["model_sha256"] == model,
            "Wrong selected case",
        )
        install(data, doc)
    elif inverted:
        schedule, doc, folder = inverted_case(data, Path.cwd(), model, common=a.common)
        params.update(
            apex=4860,
            endpoints={t: r["nodes"] for t, r in data["links"].items()},
            joint_module=digest(Path(i.joint.__file__)),
        )
    if a.selected or inverted:
        params.update(selection=digest(schedule), active_fvd_tags=sorted(data["links"]))

        def source(one, axis):
            check = json.loads(
                (folder / ("M6_Kobe_" + axis) / "Complete.json").read_bytes()
            )
            require(
                check["candidate"] == doc["selected"]
                and check["cd"] == data["device"]["Cd"],
                "Wrong motion",
            )
            if inverted:
                original = (
                    one
                    / "Layouts_Study/Diagonal"
                    / doc["folder"]
                    / axis
                    / "Response.csv"
                )
                require(
                    check["identity"]["basis"] == doc["basis"]
                    and check["artifacts"]["Response.csv"] == digest(original),
                    "Inverted response mismatch",
                )
            return motion_source(one, axis, selected=folder)
    else:
        source = motion_source
    params.update(
        device={k: data["device"][k] for k in ("K", "Cd", "alpha")},
        module=digest(Path(__file__)),
        preload_basis=i.joint.GRAVITY_BASIS,
        preload_model=model,
        preload_apex_kN=i.joint.gravity(data, 4860)[2],
        preload_module=digest(Path(i.joint.__file__)),
    )
    build, sample = i.assemble, i.sample

    def assemble(*args):
        result = build(*args)
        params["preload_total_kN"] = math.fsum(v[2] for v in result[2].values())
        assign(op, result[1], params)
        return result

    def checked(*args):
        return observe(sample, *args, inverted=inverted)

    checks = i.eq.CHECKS
    if inverted:
        checks += tuple(f"n{n}_error_kN" for n in i.joint.INVERTED_JOINTS)
    try:
        with (
            patch.object(i.eq, "CHECKS", checks),
            patch.object(i, "assemble", assemble),
            patch.object(i, "sample", checked),
            patch.object(study.motion, "source", source),
        ):
            r = study.kobe(
                op,
                data,
                Path.cwd(),
                a.out,
                a.axis,
                a.divisions,
                a.through,
                a.fraction,
                a.method,
                smooth=True,
            )
    finally:
        if a.out.is_dir():
            with (a.out / "Damping.json").open("x") as f:
                json.dump(params, f, indent=2, allow_nan=False)
    require(r["complete"] and r["balanced"], "Review failed run")
    print(a.out, r["elapsed_s"], r["retries"])


if __name__ == "__main__":
    main()
