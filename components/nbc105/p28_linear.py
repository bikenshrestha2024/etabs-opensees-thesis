"""28 mm plate and inverted-V system. [REF docs/validation/P28_LINEAR.md]"""

import argparse
import csv
import json
from collections import defaultdict
from math import isclose, pi
from pathlib import Path

import numpy as np

from components.model import core_review
from components.model.wall_effective_stiffness import wall_stiffness_factor
from components.nbc105 import combination_checks as cc
from components.nbc105 import r90_beam_review as beam
from components.nbc105 import r90_checks
from components.nbc105 import reinforcement_design as rd
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
from components.nbc105.p25 import require
from components.nbc105.p25_ribs import strengths
from components.nbc105.p28_interaction import JOINT_TRIALS, OPTIONS, rib_section
from components.nbc105.p28_interaction import (
    TRIALS as TRIALS,  # noqa: PLC0414 - baseline public API
)
from components.sections.retained_fvd import study_layout
from components.shared.file_hashing import sha256_file
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
from components.ui.opensees_studio_case import load_case
from components.ui.r90_plated_ifc import _matches

NAMES = tuple(f"M{i}" for i in range(7))
SLAB_MM = 140
BASE = "P28"
STATES = ("ULS", "SLS")


def rows(path):
    """Read a CSV table as a list of rows. [REF docs/validation/P28_LINEAR.md]"""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, data):
    """Write rows as a CSV table. An empty table is an error. [REF docs/validation/P28_LINEAR.md]"""
    data = list(data)
    require(bool(data), f"empty table {path.name}")
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def schedule(root, name):
    """Case, design and study information of one reviewed layout. [REF docs/validation/P28_LINEAR.md]"""
    case = load_case(root / name)
    require(_matches(case), "unreviewed case")
    sel = study_layout(case)
    path = rd.latest_design(case.root, case.model_sha256)
    design = json.loads(path.read_bytes())
    i = NAMES.index(name)
    nlegs = (0, 20, 0, 56, 36, 112, 72)[i]
    nfvd = (0, 0, 20, 0, 20, 0, 40)[i]
    require(
        case.can_launch_analyses
        and sel
        and int(sel["braces"]) == nlegs
        and int(sel["legs"]) == nfvd
        and design["model_sha256"] == case.model_sha256
        and design["common_bars"]["layouts"] == list(NAMES)
        and all(r["plate_mm"] == 28 for r in design["walls"])
        and [
            len(design[k])
            for k in (
                "beams",
                "columns",
                "coupling_beams",
                "walls",
                "braces",
                "joints",
                "slabs",
            )
        ]
        == [1750, 450, 100, 225, nlegs, 900, 350]
        and sum(r["legs"] for r in design["dampers"]) == nfvd
        and all(r["Cd"] == 5200 and r["alpha"] == 0.4 for r in design["dampers"]),
        "P28 schedule or layout mismatch",
    )
    return (
        case,
        design,
        {
            "layout": name,
            "steel": nlegs,
            "dampers": nfvd,
            "model": case.model_sha256,
            "config": case.config_sha256,
            "loads": sel["loads"],
            "design": sha256_file(path),
        },
    )


def revised_cages(design):
    # The revised roof proposal is confined to the four roof openings.
    """Coupling beam cages with the revised roof detail. [REF docs/validation/P28_LINEAR.md]"""
    out = []
    for row in design["coupling_beams"]:
        if isclose(row["z_m"], 93.5):
            row = dict(
                row,
                diagonal_angle_deg=13.75,
                diagonal_bars=[24, 20.0],
                diagonal_provided_mm2=24 * pi * 20**2 / 4,
            )
        out.append(row)
    require(sum(isclose(r["z_m"], 93.5) for r in out) == 4, "roof openings")
    return out


def capture(case, batch):
    """Collect the recorded element forces of one layout. [REF docs/validation/P28_LINEAR.md]"""
    name = case.root.name
    src = batch.parent
    tags = rows(src / (name + "_Elements.csv"))
    elements = np.sort([int(e["element"]) for e in tags])
    nodes = np.sort([int(n["node"]) for n in rows(src / (name + "_Nodes.csv"))])
    require(
        len(set(elements)) == len(elements)
        and len(set(nodes)) == len(nodes)
        and sum(e["family"] == "WALL STEEL PLATE" for e in tags) == 3400
        and sum(e["family"] == "COUPLING BEAM" for e in tags) == 200,
        "P28 tag inventory",
    )
    files = list((batch / name).glob("*_elements.npz"))
    require(len(files) == 12, "response captures")
    for file in files:
        with np.load(file) as rec:
            sizes = rec["sizes"]
            forces = rec["global_end_forces"]
            require(
                np.array_equal(np.sort(rec["tags"]), elements)
                and sizes.shape == elements.shape
                and np.isin(sizes, [12, 24, 30]).all()
                and sizes.sum() == forces.size
                and np.isfinite(forces).all(),
                "missing, repeated or invalid response vectors",
            )
    return {
        "nodes": len(nodes),
        "elements": len(elements),
        "MRSM_captures": len(files),
        "solver_sha": sha256_file(src / (name + ".py")),
        "tcl_sha": sha256_file(src / (name + ".tcl")),
    }


def cases_trial(case, batch, trial, tables, member_directory):
    """Force scaling is checked against each trial's own ESM base shear. [REF docs/validation/P28_LINEAR.md]"""
    files = {}
    name = case.root.name
    for state in STATES:
        root = batch / "interaction" / trial / f"{name}_{state}"
        for method in ("ESM", "MRSM"):
            folder = root / method
            d = json.loads((folder / FOUNDATION_RECEIPT).read_bytes())
            base = json.loads(
                (
                    batch
                    / member_directory
                    / f"{name}_{state}"
                    / method
                    / FOUNDATION_RECEIPT
                ).read_bytes()
            )
            require(
                d["model_sha256"] == case.model_sha256
                and d["config_sha256"] == case.config_sha256
                and all(
                    base[k] == d[k]
                    for k in (
                        "source_sha256",
                        "story_weight_sha256",
                        "site",
                        "wall",
                        "physical_supports",
                        "model_sha256",
                        "config_sha256",
                    )
                )
                and d["interaction"]["trial"] == trial
                and tuple(
                    d["interaction"][k] for k in ("brace_E", "plate_E", "b_mm", "t_mm")
                )
                == OPTIONS[trial]
                and d["limit_state"] == state
                and d["method"] == method
                and d["wall_sections"] == 475
                and max(
                    d["esm_direct_recheck_max_residual"],
                    d["esm_member_direct_recheck_max_residual"],
                )
                <= 0.005,
                "unmatched trial",
            )
            own = {p.name: p for p in folder.iterdir() if p.is_dir()}
            require(not files.keys() & own.keys(), "duplicate signed case")
            files.update(own)
            if method == "MRSM":
                m = d["modal"]
                require(
                    set(m["cases"]) == {"X_Eminus", "X_Eplus", "Y_Eminus", "Y_Eplus"}
                    and set(m["mass_percent"]) == {"X", "Y"}
                    and m["modes_recovered"] == 40
                    and min(m["mass_percent"].values()) >= 90,
                    "modal coverage",
                )
                for key, v in m["cases"].items():
                    shear = d["esm_axes"][key[0]]["base_shear_kN"]
                    raw = v["unscaled_base_shear_kN"]
                    require(
                        raw > 0
                        and isclose(
                            max(raw, shear), v["scaled_base_shear_kN"], abs_tol=0.005
                        )
                        and isclose(
                            raw * v["force_scale"],
                            v["scaled_base_shear_kN"],
                            abs_tol=0.005,
                        ),
                        "trial scaling",
                    )
                    tables["Trial_scale"].append(
                        {
                            "layout": name,
                            "trial": trial,
                            "state": state,
                            "case": key,
                            "ESM_kN": shear,
                            "raw_kN": raw,
                            "scale": v["force_scale"],
                            "mass_pct": m["mass_percent"][key[0]],
                        }
                    )
    return files


def checks(name, case, design, actions, trial, tables):
    """Concurrent action envelopes with one common schedule and separate sensitivities. [REF docs/validation/P28_LINEAR.md]"""
    place = {
        int(r["tag"]) - FRAME_SOLVER_TAG_BASE: i for i, r in enumerate(actions.frames)
    }
    uses = cc.member_uses(case.payload, design, actions, place)
    _fb, fp, b, t = OPTIONS.get(trial, (1.0, 1.0, 90, 14))
    levels = np.array(["SLS" if "_SLS_" in c else "ULS" for c in actions.names])
    basis = case.payload["wall_flexural_stiffness_basis"]
    for state in STATES:
        # RC wall stiffness varies by limit state. Share is the steel / RC force ratio.
        factor = (
            fp
            * wall_stiffness_factor(basis, "ULS")
            / wall_stiffness_factor(basis, state)
        )
        if factor != 1.0:
            walls = [
                dict(
                    w, plate_share={k: v * factor for k, v in w["plate_share"].items()}
                )
                for w in design["walls"]
            ]
            values = np.asarray(list(cc._walls(case.payload, walls, actions, place)))
            uses["walls"][1][:, levels == state] = values[:, levels == state]
    if trial == "R70" or trial in JOINT_TRIALS:
        for i, row in enumerate(design["braces"]):
            area, inertia = rib_section(b, t)
            slender = row["effective_length_m"] * 1000 / (inertia / area) ** 0.5
            y, c = rd.brace_strengths(area, slender, rd.BRACE_FY, row["buckling_alpha"])
            updated = dict(row, yield_kN=y, buckling_kN=c)
            uses["braces"][1][i] = next(
                cc._braces(case.payload, [updated], actions, place)
            )
    cages = revised_cages(design)
    proposed = np.array(list(cc._coupling_beams(case.payload, cages, actions, place)))
    for i, c in enumerate(actions.names):
        method = "Gravity" if c == "ULS_GRAVITY" else c.split("_")[0]
        for k, (members, values) in uses.items():
            require(
                values.shape == (len(members), 25) and np.isfinite(values).all(),
                "member envelope shape",
            )
            v = values[:, i]
            peak = int(v.argmax())
            revised = proposed[:, i] if k == "coupling_beams" else v
            require(np.isfinite(revised).all(), "revised demands")
            winner = members[int(revised.argmax())]
            tables["Checks"].append(
                {
                    "zone": members[peak].get("zone", ""),
                    "proposed_member": winner[cc.MEMBER[k]],
                    "proposed_zone": winner.get("zone", ""),
                    "proposed_z_m": winner["z_m"],
                    "layout": name,
                    "trial": trial,
                    "method": method,
                    "state": levels[i],
                    "pair": c,
                    "family": k,
                    "member": members[peak][cc.MEMBER[k]],
                    "z_m": members[peak]["z_m"],
                    "checked": len(v),
                    "over": int(sum(v > 1)),
                    "peak": float(v.max()),
                    "proposed_peak": float(revised.max()),
                    "proposed_over": int(sum(revised > 1)),
                }
            )
            for j in np.flatnonzero((v > 1) | (revised > 1)):
                tags = [
                    FRAME_SOLVER_TAG_BASE + seg
                    for seg in members[j].get("segments", [])
                ]
                tables["Flags"].append(
                    {
                        "zone": members[j].get("zone", ""),
                        "segments": " ".join(map(str, tags)),
                        "layout": name,
                        "trial": trial,
                        "pair": c,
                        "family": k,
                        "member": members[j][cc.MEMBER[k]],
                        "z_m": members[j]["z_m"],
                        "use": v[j],
                        "proposed_use": revised[j],
                    }
                )
    for j, w in enumerate(cages):
        if isclose(w["z_m"], 93.5):
            i = int(proposed[j].argmax())
            tables["Roof"].append(
                {
                    "layout": name,
                    "trial": trial,
                    "opening": w["beam"],
                    "pair": actions.names[i],
                    "demand_ratio": proposed[j, i],
                    "saved_peak": uses["coupling_beams"][1][j].max(),
                }
            )
    if trial == BASE:
        for leg in rd.design_braces(case.payload, actions, place):
            for width, thick in ((0, 0), (90, 14), (70, 18)):
                row = strengths(
                    width,
                    thick,
                    leg["length_m"],
                    leg["compression_kN"],
                    leg["tension_kN"],
                )
                tables["Braces"].append(
                    dict(layout=name, brace=leg["brace"], model_use=leg["use"], **row)
                )
    if trial == BASE or trial in JOINT_TRIALS:
        tables["IS"].extend(r90_checks.shear_rows(name, actions, cages, excluded_mm=28))
    tables["Net_wall"].extend(
        dict(trial=trial, state="SLS" if "_SLS_" in row["case"] else "ULS", **row)
        for row in beam.pier_shear(
            name, actions, design, excluded_mm=28, include_sls=True
        )
    )


def inspect(batch, name, trial=BASE, member_directory="matched"):
    """Check every member zone of one layout and trial for all load pairs. [REF docs/validation/P28_LINEAR.md]"""
    root = batch.parents[2]
    case, d, info = schedule(root, name)
    tables = defaultdict(list)
    if trial == BASE:
        files = beam.verified_cases(
            case, batch, tables, member_directory=member_directory
        )
        info.update(capture(case, batch))
        tables["Identity"].append(info)
        for k in ("joints", "slabs", "dampers"):
            if not d[k]:
                continue
            sm = d["summary"][k]
            tables["Schedule"].append(
                {
                    "layout": name,
                    "group": k,
                    "count": len(d[k]),
                    "saved_over": sm["not_satisfied"],
                    "saved_peak": sm.get("highest_use"),
                    "basis": "SAVED DESIGN ONLY",
                }
            )
        for row in d["dampers"]:
            tables["FVD"].append(
                dict(
                    layout=name,
                    **{
                        k: row[k]
                        for k in (
                            "storey",
                            "legs",
                            "Cd",
                            "alpha",
                            "K_kN_m",
                            "design_force_kN",
                            "design_stroke_mm",
                            "rated_force_kN",
                            "rated_stroke_mm",
                            "demand_from",
                        )
                    },
                    status="DYNAMIC VALIDATION OPEN",
                )
            )
    else:
        files = cases_trial(case, batch, trial, tables, member_directory)
    require(set(files) == set(d["combinations"]) and len(files) == 49, "signed cases")
    actions = rd.Actions(files)
    require(len(set(actions.names)) == len(actions.names) == 25, "case pairs")
    checks(name, case, d, actions, trial, tables)
    if (trial == BASE or trial in JOINT_TRIALS) and d["braces"]:
        for method in ("ESM", "MRSM"):
            act = rd.Actions(
                {
                    k: v
                    for k, v in files.items()
                    if k == "ULS_GRAVITY" or k.startswith(method + "_ULS_")
                }
            )
            neighbors = core_review.brace_neighbours(name, method, case.payload, act)
            tables["Annex_B"].extend(
                core_review.adjacent_capacity(
                    name, method, case.payload, act, d, neighbors
                )
            )
    if trial in JOINT_TRIALS:
        from components.nbc105.p28_joint import connection_checks

        connection_checks(name, trial, case, d, actions, tables)
    return tables


def process(batch, name, trial=BASE, member_directory="matched"):
    """Write the member checks of one layout and trial. [REF docs/validation/P28_LINEAR.md]"""
    tables = inspect(batch, name, trial, member_directory)
    target = batch / "review" / trial / name
    target.mkdir(parents=True, exist_ok=False)
    for table, data in tables.items():
        if data:
            save(target / (table + ".csv"), data)
    print(name, trial, len(tables["Checks"]), len(tables["Flags"]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("name", choices=NAMES)
    parser.add_argument("--trial", choices=[BASE, *OPTIONS], default=BASE)
    parser.add_argument(
        "--member-directory", choices=["matched", "verified"], default="matched"
    )
    process(**vars(parser.parse_args()))
