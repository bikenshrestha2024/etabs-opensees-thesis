"""Isolated CHS 406.4 × 20 mm M45 and P28 trial. [REF docs/validation/CHS406_THICKNESS.md]"""

import ast
import hashlib
import json
import math
from contextlib import redirect_stdout
from pathlib import Path

from components.nbc105 import chs457, chs457_net, p28_move
from components.nbc105 import chs457_forces as forces
from components.nbc105.p28_linear import require, save, sha256_file

SIZE = (0.4064, 0.02)
SHA = {
    "M1": "3f3639d395e914b8262454cb01489f5d375e5d4f87f519b301f7390a84c3bb9e",
    "M3": "1b428179ea6351865a04ea71fa0a93c674d2f07473e21af454032a248eec20c8",
}


def _plan(root, name):
    spec = chs457.plan(root, name, size=SIZE)
    spec["wall_trial"] = chs457_net.wall_card(45)
    base = root / name / "OpenSees_Complete_Model_Data_V118.json"
    path = root.parent / "Common480_CHS406x20_P28" / name / base.name
    require(sha256_file(path) == SHA[name], "changed 20 mm comparison")
    candidate = json.loads(path.read_bytes())
    by_id = {
        str(f["object"]): f for f in candidate["frames"] if f["category"] == "BRACE"
    }
    for row in spec["changes"].values():
        f = by_id[str(row["member"])]
        q = f["properties"]
        require(
            f["nodes"] == row["nodes"]
            and q["round_m"] == list(SIZE)
            and math.isclose(q["A"], row["area"])
            and math.isclose(q["Iy"], row["iy"])
            and math.isclose(q["Iz"], row["iz"]),
            "changed brace",
        )
    reference = json.loads(base.read_bytes())
    require(
        math.isclose(
            candidate["total_downward_load_kN"],
            reference["total_downward_load_kN"] + sum(spec["storey_kN"]),
            rel_tol=1e-9,
        ),
        "changed mass",
    )
    _mass(reference["nodal_mass"], candidate["nodal_mass"], spec["delta"])
    spec["comparison_sha256"] = SHA[name]
    return spec, candidate


def solve(root, study, name):
    """One isolated alternate. [REF docs/validation/CHS406_THICKNESS.md]"""
    import psutil

    require(psutil.virtual_memory().available >= 3 * 1024**3, "RAM")
    dest = study / "Run" / name
    require(name in SHA and not dest.exists(), "fresh trial needed")
    spec, _ = _plan(root, name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Preserve the measured reactions for the independent preload audit.
    with (
        dest.with_suffix(".log").open("x", encoding="utf8") as log,
        redirect_stdout(log),
    ):
        p28_move._solve(
            root / "OpenSees_Python" / chs457.EXPORT / "Run",
            dest,
            name,
            spec,
            chs457.SOURCE[name],
        )


def _mass(reference, candidate, delta):
    require(reference.keys() == candidate.keys(), "different mass nodes")
    require({str(k) for k in delta} <= reference.keys(), "unknown mass tag")
    for k, v in candidate.items():
        require(
            abs((v - reference[k]) * 9.81 + delta.get(int(k), (0, 0, 0))[2]) < 1e-7,
            "node mass",
        )


def _verified(root, study, name):
    direct = root / "OpenSees_Python" / chs457.EXPORT
    run = study / "Run"
    folder = run / name
    files = p28_move.receipt(folder)
    expected, p = _plan(root, name)
    text = (direct / (name + ".py")).read_text(encoding="utf-8-sig")
    data = ast.literal_eval(text.split("\nINPUT = ", 1)[1].split("\n#", 1)[0].strip())
    expected.update(
        reference_model=expected["model"],
        reference_full_kN=data["fullWeight"],
        reference_seismic_kN=sum(data["weights"]),
    )
    sha = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    spec = json.loads((folder / "Trial.json").read_bytes())
    report = json.loads((folder / "complete.json").read_bytes())
    require(
        json.loads(json.dumps(expected)) == spec
        and report["model_sha256"] == sha
        and report["layout"] == name
        and report["stage"] == "all",
        "20 mm trial identity",
    )
    require(
        math.isclose(
            report["inputs"]["preloadWeight"], p["total_downward_load_kN"], abs_tol=1e-5
        ),
        "20 mm preload",
    )
    spec.update(
        dampers=0,
        beams=[],
        added_kN={"BEAM": 0, "BRACE": sum(spec["storey_kN"]), "STUB": 0},
    )
    info, _, _ = forces.report._verify_outputs(
        direct, run, name, (), spec, report, {"inputs": data}, sha, files
    )
    return info, p, report, files


def _summary(name, thickness, info, p, rows):
    require(
        len(rows) == len({r["tag"] for r in rows}) == chs457.LEGS[name],
        "incomplete leg table",
    )
    first = rows[0]
    q = p["frames"][first["tag"] - forces.BASE]["properties"]
    require(q["round_m"] == [SIZE[0], thickness / 1000], "inconsistent CHS")
    row = {
        "layout": name,
        "thickness_mm": thickness,
        "legs": len(rows),
        "A_mm2": q["A"] * 1e6,
        "I_mm4": q["Iy"] * 1e12,
        "EA_kN": q["E"] * q["A"],
        "EI_kNm2": q["E"] * q["Iy"],
        "min_full_kN": min(r["full_kN"] for r in rows),
        "yield_kN": first["yield_kN"],
    }
    for k in (
        "gravity_kN",
        "seismic_kN",
        "preload_kN",
        "min_mass_pct",
        "max_balance_kN",
        "uls_esm_pct",
        "uls_mrsm_pct",
        "sls_esm_pct",
        "sls_mrsm_pct",
        "initial_ratio",
        "trial",
    ):
        row[k] = info[k]
    for key in (
        "gravity",
        "ULS_gravity",
        "ESM_ULS",
        "MRSM_ULS",
        "ESM_SLS",
        "MRSM_SLS",
        "IS_INITIAL",
    ):
        peak = max(rows, key=lambda r: r[key + "_full"])
        row[key + "_full"] = peak[key + "_full"]
        row[key + "_full_flags"] = sum(r[key + "_full"] > 1 for r in rows)
        row[key + "_member"] = peak["brace"]
        row[key + "_max_C_kN"] = max(r[key + "_C_kN"] for r in rows)
        row[key + "_max_T_kN"] = max(r[key + "_T_kN"] for r in rows)
        row[key + "_face"] = max(r[key + "_face"] for r in rows)
    return row


def build(root, study, alternate, names=("M1", "M3"), *, output=None):
    """Separate full-pin axial envelopes from both independent domains. [REF docs/validation/CHS406_THICKNESS.md]"""
    summaries, legs = [], []
    require(
        names and len(set(names)) == len(names) and set(names) <= SHA.keys(),
        "trial layouts",
    )
    require(study.resolve() != alternate.resolve(), "distinct trial directories")
    for name in names:
        for folder, thickness in ((study, 19.05), (alternate, 20.0)):
            if folder == study:
                info, _, _, case, current, files = forces.verify(
                    root, study, name, net45=True
                )
                p = case.payload
            else:
                info, p, current, files = _verified(root, alternate, name)
            a, place, groups = forces._actions(root, folder, name, p, current, files)
            rows = list(forces._braces(name, p, a, place, groups))
            summary = _summary(name, thickness, info, p, rows)
            if folder == study:
                reference = summary.copy()
            summary["delta_weight_kN"] = summary["gravity_kN"] - reference["gravity_kN"]
            summary["EA_change_pct"] = 100 * (summary["EA_kN"] / reference["EA_kN"] - 1)
            summary["EI_change_pct"] = 100 * (
                summary["EI_kNm2"] / reference["EI_kNm2"] - 1
            )
            summaries.append(summary)
            legs.extend(dict(r, thickness_mm=thickness) for r in rows)
    target = (output or study) / "Thickness"
    save(target / "Braces.csv", legs)
    save(target / "Summary.csv", summaries)
    return summaries


if __name__ == "__main__":
    import sys

    solve(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])
