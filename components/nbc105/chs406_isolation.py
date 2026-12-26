"""M1 brace 1232 under one common signed load. [REF docs/validation/CHS406_ISOLATION.md]"""

import json
import math
from pathlib import Path

from components.nbc105 import chs406_thickness as tube
from components.nbc105 import chs457, p28_move
from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as WEIGHT  # Table 5-1, printed p. 30
from components.nbc105.p28_linear import require, rows, save, sha256_file

CASE = "ESM_ULS_E_Y_NEG_PARALLEL_YEminus"
TAG = 103759
SOURCE = "20261226T140541_547956Z_0d723ad7"
EXPECTED = {
    "Linear_Combination_Source.json": "91e9a6698cdbd353bbee4e50777566215c96d6a65d65ad0b320cdeb0ee3d83ff",
    "Native_Member_Actions.csv": "71c14e6f6c480442ab9ed96223fe65e92e47a678db58e7afb06522dc2623b9c2",
    "Reinforcement_Design.json": "dc9875c0d6c35c8958fa7385ef1333dd8db0df3a06f0337f8049f8aaa4c8e710",
}


def _sources(root):
    base = root.parent / "Common480_CHS406x20_P28" / "M1"
    case = base / "03_ESM/RUNS/LINEAR_FOUNDATION_ULS" / CASE / SOURCE
    design = (
        base
        / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_200707/Reinforcement_Design.json"
    )
    actions = case / "02_RESULTS/Native_Member_Actions.csv"
    (receipt,) = case.rglob("Linear_Combination_Source.json")
    for f in (receipt, actions, design):
        require(sha256_file(f) == EXPECTED[f.name], "comparison file changed")
    data = json.loads(design.read_bytes())
    meta = json.loads(receipt.read_bytes())
    require(
        meta["model_sha256"] == data["model_sha256"] == tube.SHA["M1"]
        and meta["geometry"] == "First-order elastic",
        "wrong comparison",
    )
    (brace,) = (item for item in data["braces"] if item["brace"] == "1232")
    signed = [
        float(row["P_kN"])
        for row in rows(actions)
        if row["object"] == "1232"
        and int(row["tag"]) == TAG
        and row["combination"] == CASE
    ]
    require(
        len(signed) == 2
        and all(math.isclose(-x, brace["compression_kN"]) for x in signed),
        "different governing case",
    )
    return meta["esm_axes"]["Y"], brace


def _check_axis(current, source):
    ref = current["uls"]["reference"]["Y"]
    for key, field in (("esm_kN", "base_shear_kN"), ("period_s", "adopted_s")):
        require(
            math.isclose(ref[key], source[field], rel_tol=1e-10), "different Y action"
        )
    require(
        math.isclose(
            sum(current["inputs"]["weights"]),
            source["seismic_weight_kN"],
            rel_tol=1e-10,
        ),
        "different seismic weight",
    )
    require(
        [k for k in current["inputs"]["schedule"]["uls"] if k[0] == CASE]
        == [[CASE, "Y", -1, -1, 1.0, 0.3]],
        "different combination",
    )
    return ref


def _forces(script, spec, current, net):
    trial = spec.copy()
    if not net:
        trial.pop("wall_trial")
    require(sha256_file(script) == chs457.SOURCE["M1"], "source identity")
    ns = {"__name__": "_isolation", "__file__": str(script)}
    text = p28_move.rewrite(script.read_text(encoding="utf-8-sig"), trial)
    exec(compile(text, str(script), "exec"), ns)  # noqa: S102 - pinned source
    ns["INPUT"] = current["inputs"]
    ops = ns["ops"]
    try:
        tags, dead, live = ns["_load_vectors"]()
        forces = -ns["_forces"](current["uls"]["reference"]["Y"]["period_s"], "uls")
        require(
            math.isclose(-sum(forces), current["uls"]["reference"]["Y"]["esm_kN"]),
            "load mismatch",
        )
        for second in (False, True):
            ns["_sparse"] = ns["_Sparse"]()
            ns["_structure_gravity"](first=not second)
            ns["_static"]((tags, dead + WEIGHT["other_live"] * live), forces, "Y", -1, second)
            local = ops.eleResponse(TAG, "localForce")
            require(
                len(local) == 12 and local[0] > 0 and math.isclose(local[0], -local[6]),
                "axial balance",
            )
            yield second, local[0]
    finally:
        ops.wipe()


def _contributions(cases):
    base = cases[False, False]
    for net, second in cases:
        wall = cases[True, False] - base if net else 0.0
        geometry = cases[False, True] - base if second else 0.0
        yield net, second, wall, geometry, cases[net, second] - base - wall - geometry


def build(root, study, alternate):
    """Replay the four elastic combinations for the same member and signed action. [REF docs/validation/CHS406_ISOLATION.md]"""
    import psutil
    from threadpoolctl import threadpool_limits

    root, study, alternate = map(Path, (root, study, alternate))
    source, brace = _sources(root)
    _, _, current, _ = tube._verified(root, alternate, "M1")
    ref = _check_axis(current, source)
    script = root / "OpenSees_Python" / chs457.EXPORT / "M1.py"
    spec, _ = tube._plan(root, "M1")
    require(spec["changes"][TAG]["member"] == "1232", "member identity")
    (comparison,) = (
        r
        for r in rows(study / "Thickness/Braces.csv")
        if r["layout"] == "M1"
        and r["brace"] == "1232"
        and float(r["thickness_mm"]) == 20
    )
    require(
        math.isclose(brace["buckling_kN"], float(comparison["face_kN"])),
        "different resistance",
    )
    from components.nbc105.chs406_fvd import _memory
    _memory(1500 if study.name == "NET20_406" else 3072)
    with threadpool_limits(limits=1):
        values = {
            (net, second): axial
            for net in (False, True)
            for second, axial in _forces(script, spec, current, net)
        }
    require(
        abs(values[False, False] - brace["compression_kN"]) < 1e-5
        and abs(values[True, True] - float(comparison["ESM_ULS_C_kN"])) < 1e-5,
        "replay mismatch",
    )
    output = []
    for net, second, wall, geometry, interaction in _contributions(values):
        axial = values[net, second]
        output.append(
            {
                "layout": "M1",
                "case": CASE,
                "brace": "1232",
                "tag": TAG,
                "thickness_mm": 20,
                "RC": "net" if net else "gross",
                "plate_mm": 28,
                "P_Delta": second,
                "reference_rayleigh_Y_s": ref["rayleigh_s"]
                if net
                else source["rayleigh_s"],
                "adopted_Y_s": ref["period_s"],
                "base_Y_kN": ref["esm_kN"],
                "seismic_weight_kN": source["seismic_weight_kN"],
                "compression_kN": axial,
                "wall_only_kN": wall,
                "geometry_only_kN": geometry,
                "interaction_kN": interaction,
                "face_m": brace["effective_length_m"],
                "face_kN": brace["buckling_kN"],
                "face_ratio": axial / brace["buckling_kN"],
                "pin_m": brace["length_m"],
                "pin_kN": float(comparison["full_kN"]),
                "pin_ratio": axial / float(comparison["full_kN"]),
                "net_domain_sha256": current["model_sha256"],
                "first_order_receipt": SOURCE,
            }
        )
    save(study / "Isolation/M1.csv", output)
    return output
