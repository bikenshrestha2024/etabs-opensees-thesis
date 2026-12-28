"""Replay P28 load transfer on the archived CHS457 actions. No solver edits.
[REF docs/validation/CHS457_TRANSFER.md]
"""

from itertools import product
from math import isclose, pi, sqrt
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from components.nbc105 import chs457_plate as plate
from components.nbc105 import p28_connectors as stud
from components.nbc105.p28_linear import NAMES, require, rows, save

# Independent inch-pound reference specimen. No M45 to cylinder conversion.
PSI = 5000.0
INCH = 25.4
KIP = 4.4482216152605
HEF = stud.LENGTH - 10
PITCH = 125
DEPTHS = (2400, 3000, 4000, 5000, 6000)
ACTIONS = (
    "gravity",
    "ULS_gravity",
    "ESM_ULS",
    "IS_INITIAL",
    "MRSM_ULS_bound",
    "ESM_SLS",
    "MRSM_SLS_bound",
)


def _concrete(nx, nz, pitch, psi):
    # ACI CODE-318-25 17.5.4, 17.6.2.1b, 17.6.2.2.1, 17.6.3.2.2a,
    # 17.7.3.1b, 17.10.5.4 and Table 21.2.1. One face. Cracked, cast-in.
    require(
        min(nx, nz) >= 2 and 0 < pitch < 3 * HEF and 0 < psi <= 5000, "group dimensions"
    )
    area = ((nx - 1) * pitch + 3 * HEF) * ((nz - 1) * pitch + 3 * HEF)
    basic = 24 * sqrt(psi) * (HEF / INCH) ** 1.5 * KIP / 1000
    group = basic * 0.95 * area / (9 * HEF**2)
    bearing = pi * (stud.HEAD**2 - stud.STEM**2) / (4 * INCH**2)
    return {
        "projected_mm2": area,
        "Nb_kN": basic,
        "phi_pryout_kN": 0.75 * 2 * group,
        "phi_pullout_kN": 0.75 * 0.65 * 0.95 * 8 * bearing * psi * KIP / 1000,
    }


def _share(total, steel, width, fck=45):
    """Force that must bypass the net concrete if corner action is credited zero."""
    limit = 0.62 * sqrt(fck)
    cap = limit * (600 - stud.T) * 0.8 * width / 1000
    demand = max(0.0, abs(total) - cap)
    require(demand == 0 or total * steel > 0, "plate cannot resist the required sign")
    return {
        "need_kN": demand,
        "fraction_needed": demand / abs(steel) if demand else 0.0,
        "net_limit_kN": cap,
        "gross_index": abs(total) * 1000 / (0.8 * width * 600 * limit),
    }


def _coupons():
    x, z = map(np.unique, zip(*_sites(6000), strict=True))
    active = np.ones((2, len(z), len(x)), dtype=bool)
    return {
        (k, refine): stud.coupon(6000, x, z, active, k, refine)
        for k, refine in ((25, 1), (100, 1), (100, 2), (400, 1))
    }


def _distribution(coupons, force):
    data = {}
    for (k, refine), r in coupons.items():
        data[f"k{k}_mesh{refine}_upper_index"] = r["use"]
        data[f"k{k}_mesh{refine}_plate_index"] = force / r["steel_limit_kN"]
        data[f"k{k}_mesh{refine}_slip_mm"] = (
            r["peak_slip_mm"] * force / r["upper_target_kN"]
        )
    capacity = _concrete(37, 23, 150, PSI)["phi_pryout_kN"]
    data["plate_pryout_index"] = force / (2 * capacity)
    data["upper_pryout_index"] = stud.expected(6000) / (2 * capacity)
    return data


def _walls(study, name, coupons, fck=45):
    # Signed components at the identical pier, face and case, never independent peaks.
    with np.load(study / "Walls" / name / "Signed.npz", allow_pickle=False) as data:
        indices = np.flatnonzero(np.char.startswith(data["cases"], "ESM_ULS_"))
        actions = data["actions"][indices]
        members = data["members"]
        for line in (6, 12, 18):
            label = f"Y{line}_Z45.6-49.4_X6-12"
            [j] = np.flatnonzero(members == label)
            signed = actions[:, :, j, :, 1]
            total = signed.sum(axis=1)
            require(len(indices) == 16 and np.isfinite(signed).all(), "ESM coverage")
            options = []
            for k, face in np.ndindex(total.shape):
                rc, steel, corner = signed[k, :, face]
                v = total[k, face]
                options.append(
                    {
                        "layout": name,
                        "pier": label,
                        "case": data["cases"][indices[k]],
                        "face": ("bottom", "top")[face],
                        "total_kN": v,
                        "RC_kN": rc,
                        "plate_kN": steel,
                        "corner_kN": corner,
                        **_share(v, steel, 6000, fck),
                    }
                )
            row = max(options, key=lambda r: abs(r["total_kN"]))
            force = abs(signed[:, 1]).max()
            yield {
                **row,
                "max_abs_plate_kN": force,
                **_distribution(coupons, force),
                "max_fraction_all_cases": max(r["fraction_needed"] for r in options),
                "max_abs_RC_kN": abs(signed[:, 0]).max(),
                "flagged": row["gross_index"] > 1,
                "release": "OPEN",
            }


def _sites(width):
    # Full-height paired sites for the elastic stud restraint sensitivity.
    nx, nz = plate.grid(width, 3800, 150)
    return [
        (width / 2 + (i - (nx - 1) / 2) * 150, 1900 + (j - (nz - 1) / 2) * 150)
        for i, j in product(range(nx), range(nz))
    ]


def _mode(width, order, scale):
    # Reuse the prior sine-series formulation, correcting its 180 mm spring length.
    points = _sites(width)
    h = stud.h
    factor = scale * h.grid.LENGTH_MM / stud.LENGTH
    data = h.mode(width, stud.T, order, restraint=factor, stations=points)
    return {
        **data,
        "applied_EA_ratio": scale,
        "paired_sites": len(points) if scale else 0,
        "spring_kN_mm": scale * h.ES * pi * stud.STEM**2 / (4 * stud.LENGTH * 1000),
        "target_mpa": 0.6 * h.FY,
    }


def _base(key, keys, w, c, r, depth):
    # Two faces share in-plane actions. Sum shear as signed vectors for the
    # concentric group reference, retaining torsion separately at each shank.
    data = plate._anchor(key, keys, w, c, r, depth, PITCH)
    group = _concrete(data["nx"], data["nz"], PITCH, PSI)
    face = np.linalg.norm(abs(c[:, :2]) + r[:, :2], axis=1) / 2
    critical = face.argmax()
    _, _, f = plate._group_matrix(w, depth, PITCH, key["pier"][0])
    peak = abs(c @ f.transpose(0, 2, 1)) + r @ abs(f.transpose(0, 2, 1))
    # Illustrative AISC I8.3 developed reinforcement alternative. Two Grade
    # 60 No.4 legs projected separately in each direction per stud. No sharing.
    legs = 2 * 0.20 * 60 * KIP
    vn = min(legs, stud.V / (0.75 * 0.65))
    tn = min(legs, stud.P / (0.75 * 0.75))
    v = np.hypot(peak[..., 0], peak[..., 1])
    t = peak[..., 2]
    pair = (v / (0.75 * 0.65 * vn)) ** (5 / 3) + (t / (0.75 * 0.75 * tn)) ** (5 / 3)
    require(
        isclose(
            data["steel_interaction"],
            float(((v / stud.V) ** (5 / 3) + (t / stud.P) ** (5 / 3)).max()),
        ),
        "shank replay",
    )
    return {
        **key,
        "width_mm": w,
        "embed_mm": depth,
        "pitch_mm": PITCH,
        "nx": data["nx"],
        "nz": data["nz"],
        "shank_case": data["case"],
        "shank_index": data["steel_interaction"],
        "face_case": keys[critical],
        "face_resultant_kN": face[critical],
        "fc_psi": PSI,
        **group,
        "pryout_index": face[critical] / group["phi_pryout_kN"],
        "pullout_index": t.max() / group["phi_pullout_kN"],
        "reinforcement_index": pair.max(),
        "peak_shear_kN": v.max(),
        "peak_pull_kN": t.max(),
        "release": "OPEN",
    }


def build(study: Path, out: Path, *, net=False, net45=False):
    """Check the stored seven-layout actions. [REF docs/validation/CHS457_TRANSFER.md]"""
    study, out = Path(study), Path(out)
    info = rows(study / "Walls/Index.csv")
    require([s["layout"] for s in info] == list(NAMES), "layout coverage")
    require(not (net and net45),"ambiguous net grade")
    if net or net45:
        import json

        from components.nbc105.chs457_net import wall_card
        for n in NAMES:
            require(json.loads((study/"Run"/n/"Trial.json").read_bytes())["wall_trial"]==wall_card(45 if net45 else 60),"net transfer grade")
        existing = {(r["layout"],r["pier"]):r for r in rows(study/"Modes/WallChecks.csv")
                    if r["action"]=="ESM_ULS" and "_Z45.6-49.4_" in r["pier"] and r["pier"].startswith("Y")}
        require(len(existing)==21,"transfer section coverage")
    else:
        existing = {(r["layout"], r["pier"]): r for r in rows(study / "Frame/Walls.csv")}
    archived = {
        (r["layout"], r["action"], r["pier"]): r
        for r in rows(study / "Plate/Anchorage.csv")
        if r["embed_mm"] == "2400" and r["pitch_mm"] == "125"
    }
    require(len(archived) == 441, "anchor coverage")
    walls = []
    base = []
    summary = []
    with threadpool_limits(limits=1):
        coupons = _coupons()
        for entry in info:
            name = entry["layout"]
            for group, keys, c, r, m, z in plate._records(study, entry,net45=net45):
                require(group in ACTIONS, "action label")
                panels = [
                    (label, idx[0], width)
                    for label, idx, width, l in plate._panels(m, z)
                    if l == 1
                ]
                require(len(panels) == 9, "footprint")
                for depth in DEPTHS:
                    trials = []
                    for label, i, width in panels:
                        key = {"layout": name, "action": group, "pier": label}
                        row = _base(key, keys, width, c[:, i, 0], r[:, i, 0], depth)
                        if depth == 2400:
                            old = archived[name, group, label]
                            require(
                                isclose(
                                    row["shank_index"],
                                    float(old["steel_interaction"]),
                                    abs_tol=1e-10,
                                )
                                and row["shank_case"] == old["case"],
                                "anchor identity",
                            )
                        trials.append(row)
                    base.extend(trials)
                    worst = max(trials, key=lambda a: a["pryout_index"])
                    summary.append(
                        {
                            "layout": name,
                            "action": group,
                            "embed_mm": depth,
                            "critical_pier": worst["pier"],
                            "critical_case": worst["face_case"],
                            **{
                                k: max(a[k] for a in trials)
                                for k in (
                                    "shank_index",
                                    "pryout_index",
                                    "pullout_index",
                                    "reinforcement_index",
                                )
                            },
                            "pryout_over": sum(a["pryout_index"] > 1 for a in trials),
                            "release": "OPEN",
                        }
                    )
            walls.extend(_walls(study, name, coupons,60 if net else 45))
        require(
            len(summary)
            == len({(s["layout"], s["action"], s["embed_mm"]) for s in summary})
            == 245,
            "summary",
        )
        if net or net45:
            for item in walls:
                ref=existing[item["layout"],item["pier"]]
                require(isclose(item["gross_index"],float(ref["gross_index"]),abs_tol=1e-9),"net cut disagreement")
        else:
            flagged = {(a["layout"], a["pier"]): a for a in walls if a["flagged"]}
            require(
                flagged.keys() == existing.keys() and len(flagged) == 6, "wall coverage"
            )
            for key, s in flagged.items():
                require(
                    isclose(s["need_kN"], float(existing[key]["min_net_transfer_kN"])),
                    "wall identity",
                )
        modes = [
            _mode(width, order, factor)
            for width in (2000, 4000, 6000)
            for factor in (0, 0.001, 0.01)
            for order in (18, 26)
        ]
    for title, table in (
        ("Summary", summary),
        ("Anchorage", base),
        ("Walls", walls),
        ("Buckling", modes),
    ):
        save(out / (title + ".csv"), table)
    return summary
