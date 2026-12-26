"""Floor load and weight audit of the separate 550 mm beam trial.
[REF docs/source/components/nbc105/slab_transfer_550.py.md]
"""

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as SHARE
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file

MODEL = "OpenSees_Complete_Model_Data_V118.json"
SOURCE = "Common550_CHS406x20_P36"
PATTERNS = ("Self Weight", "Floor Finish", "Partition", "Live")
KEYS = ("slab_kN", "finish_kN", "partition_kN", "live_kN")
PRESSURE = (0.14 * 24.992618, 1.5, 1.5, 4.0)
LEVELS = range(1, 26)
STORY = "NBC105_ESM_Story_Weights_Assembled_V118.csv"


def _check(a, b, label):
    require(math.isclose(a, b, abs_tol=1e-7, rel_tol=1e-10), f"{label} {a} vs {b}")


def _vectors(name, model):
    applied = defaultdict(Counter)
    for line in model["load_provenance"]:
        if line["component"] in ("area_load", "self_weight_floor"):
            applied[line["node"]][line["pattern"]] += line["downward_kN"]
    require(len(applied) == 8325, "floor nodes")
    for node, values in sorted(applied.items()):
        require(set(values) == set(PATTERNS), "floor load patterns")
        x, y, z = model["nodes"][str(node)]
        yield dict(
            layout=name,
            storey=round(z / 3.8),
            node=node,
            x_m=x,
            y_m=y,
            z_m=z,
            **dict(zip(KEYS, (values[p] for p in PATTERNS), strict=True)),
        )


def _intersections(slabs, beams):
    """Exact rectangular plan overlay. Count beam intersections once and with multiplicity."""

    def edges(axis):
        return np.unique(
            np.round([r[k] for r in slabs + beams for k in (axis, axis + 2)], 8)
        )

    x, y = edges(0), edges(1)
    area = np.outer(np.diff(x), np.diff(y))

    def coverage(rects):
        counts = np.zeros(area.shape, int)
        lo, hi = np.searchsorted(x, np.round(np.array(rects)[:, [0, 2]], 8)).T
        bottom, top = np.searchsorted(y, np.round(np.array(rects)[:, [1, 3]], 8)).T
        for i, j, k, l in zip(lo, hi, bottom, top):
            counts[i:j, k:l] += 1
        return counts

    floors = coverage(slabs)
    require(floors.max() == 1, "duplicated slab footprint")
    inside = coverage(beams) * floors
    return float(area[inside > 0].sum()), float((area * inside).sum())


def _plan(model, parent):
    cells, axes, beams = defaultdict(list), defaultdict(list), defaultdict(list)
    expected, weights = Counter(), Counter()
    for item in model["shells"]:
        p = item["properties"]
        require(p["material"] == "M45", "concrete")
        if item["category"] == "SHEAR WALL":
            plate = p.get("steel_plate_m", 0.0)
            require(plate in (0.0, 0.036) and p["thickness"] == 0.6, "wall section")
            weights["plate_m3"] += item["area"] * plate
            weights["wall_kN"] += item["area"] * (
                (0.6 - plate) * p["weight"] + plate * 7.85 * 9.81
            )
            continue
        require(item["category"] == "FLOOR" and p["thickness"] == 0.14, "floor section")
        _check(p["weight"], 24.992618, "concrete density")
        xyz = [
            tuple(round(c, 7) for c in model["nodes"][str(i)]) for i in item["nodes"]
        ]
        x, y, z = zip(*xyz)
        level = round(z[0] / 3.8)
        require(
            len(set(z)) == 1
            and level in LEVELS
            and len(set(zip(x, y))) == 4
            and len(set(x)) == len(set(y)) == 2,
            "floor geometry",
        )
        _check(z[0], level * 3.8, "floor elevation")
        area = (max(x) - min(x)) * (max(y) - min(y))
        _check(item["area"], area, "cell area")
        _check(
            abs(sum(x[i - 1] * y[i] - x[i] * y[i - 1] for i in range(4))) / 2.0,
            area,
            "cell polygon",
        )
        cells[level].append((min(x), min(y), max(x), max(y)))
        for node in item["nodes"]:
            expected["AREA:" + str(item["object"]), node, round(area / 4.0, 8)] += 1
    _check(weights["plate_m3"], 116.28, "36 mm steel")
    require(len({a for a, _, _ in expected}) == 350, "floor objects")
    for f in model["frames"]:
        p = f["properties"]
        if f["category"] == "BEAM":
            require(
                f["physical_width_m"] == 0.55 and f["physical_depth_m"] == 1.0, "beam"
            )
            axes[str(f["object"])].append(f)
        else:
            key = (
                "columns"
                if f["category"] == "COLUMN"
                else ("CHS" if p.get("round_m") else "FVD_host")
            )
            weights[key + "_kN"] += f["length"] * p["A"] * p["weight"]
            weights[key + "_segments"] += 1
    for row in rows(parent / "ETABS_OpenSees_Beam_Weight_Reconciliation.csv"):
        parts = sorted(axes.pop(row["etabs_object"]), key=lambda f: f["start"])
        x0, y0, z0 = (round(c, 7) for c in model["nodes"][str(parts[0]["nodes"][0])])
        x1, y1, z1 = (round(c, 7) for c in model["nodes"][str(parts[-1]["nodes"][-1])])
        require(z0 == z1 and ((x0 == x1) != (y0 == y1)), "beam axis")
        length = math.hypot(x1 - x0, y1 - y0)
        i, j = float(row["end_i_m"]), float(row["end_j_m"])
        _check(length - i - j, float(row["clear_length_m"]), "beam clear span")
        _check(length, sum(f["length"] for f in parts), "beam mesh")
        w = (length - i - j) * 0.55 * 24.992618
        _check(w, float(row["selected_weight_kN"]), "beam weight")
        weights["beam_clear_kN"] += w
        weights["beam_offsets_removed_kN"] += (i + j) * 0.55 * 24.992618
        dx, dy = (x1 - x0) / length, (y1 - y0) / length
        a, b = sorted((x0 + i * dx, x1 - j * dx))
        c, d = sorted((y0 + i * dy, y1 - j * dy))
        beams[round(z0 / 3.8)].append(
            (
                a - 0.275 * abs(dy),
                c - 0.275 * abs(dx),
                b + 0.275 * abs(dy),
                d + 0.275 * abs(dx),
            )
        )
    require(not axes, "unassigned beam")
    return cells, beams, expected, weights


def _applied(model, expected):
    records = {p: Counter() for p in PATTERNS}
    totals = Counter()
    components = Counter()
    for r in model["load_provenance"]:
        p, w, node = r["pattern"], r["downward_kN"], r["node"]
        totals[p, str(node)] += w
        components[r["component"]] += w
        if r["component"] in ("area_load", "self_weight_floor"):
            records[p][
                r["source"], node, round(w / PRESSURE[PATTERNS.index(p)], 8)
            ] += 1
    for p, entries in records.items():
        require(entries == expected, f"cell to node distribution {p}")
    return totals, components


def _floor(name, model, parent, data, cells, beams, out):
    ledger = rows(parent / "Gravity_Storey_Load_Breakdown_V131.csv")
    by_floor = defaultdict(list)
    for r in data:
        by_floor[r["storey"]].append(r)
    for level in LEVELS:
        rects = cells[level]
        require(
            len(rects) == 280
            and len(beams[level]) == 30
            and len(by_floor[level]) == 333,
            "floor counts",
        )
        area = sum((b - a) * (d - c) for a, c, b, d in rects)
        _check(area, 480.0, "slab area")
        unique, gross = _intersections(rects, beams[level])
        out["Geometry"].append(
            {
                "layout": name,
                "storey": level,
                "area_m2": area,
                "cells": len(rects),
                "clear_beams": len(beams[level]),
                "overlap_union_m2": unique,
                "overlap_sum_m2": gross,
                "possible_duplicate_kN": unique * PRESSURE[0],
            }
        )
        for key, q, col in zip(
            KEYS,
            PRESSURE,
            ("slab_self_weight_kN", "floor_finish_kN", "partition_kN", "live_kN"),
        ):
            w = sum(r[key] for r in by_floor[level])
            mx = -sum(r["y_m"] * r[key] for r in by_floor[level])
            my = sum(r["x_m"] * r[key] for r in by_floor[level])
            _check(w, q * area, key)
            _check(w, float(ledger[level][col]), "storey load")
            _check(mx, -9.0 * w, "Mx")
            _check(my, 12.0 * w, "My")
            out["Floors"].append(
                {
                    "layout": name,
                    "storey": level,
                    "component": key,
                    "q_kPa": q,
                    "area_m2": area,
                    "nodes": len(by_floor[level]),
                    "contributions": 4 * len(rects),
                    "expected_kN": q * area,
                    "applied_kN": w,
                    "x_m": my / w,
                    "y_m": -mx / w,
                    "Mx_kNm": mx,
                    "My_kNm": my,
                    "seismic_kN": w * (0.3 if key == "live_kN" else 1.0),
                }
            )


def _resultant(xyz, vectors):
    forces = vectors[:, :3]
    return np.r_[
        forces.sum(axis=0), (vectors[:, 3:] + np.cross(xyz, forces)).sum(axis=0)
    ]


def _patterns(name, model, parent, receipts, totals, out):
    nodes = model["nodes"]
    service = np.zeros(6)
    sums, mass = Counter(), Counter()
    for pattern, loads in model["unfactored_patterns"].items():
        active = model["gravity"][pattern]
        require(set(loads) == set(active), "factored node keys")
        v = np.array(list(loads.values()))
        xyz = np.array([nodes[n] for n in loads])
        factor = 0.3 if pattern == "Live" else 1.0
        target = np.array([active[n] for n in loads])
        _check(np.max(np.abs(target - v * factor)), 0.0, "gravity six components")
        _check(
            np.max(np.abs([totals[pattern, n] + f[2] for n, f in loads.items()])),
            0.0,
            "provenance",
        )
        require(all((pattern, n) in totals for n in loads), "missing load")
        if pattern in PATTERNS[1:]:
            _check(np.max(np.abs(v[:, [0, 1, 3, 4, 5]])), 0.0, "uniform floor loads")
        for n, f in active.items():
            mass[n] -= f[2]
        r = _resultant(xyz, v)
        service += r
        sums[pattern] = -r[2]
        _check(
            sums[pattern] * factor,
            model["gravity_by_pattern_kN"][pattern],
            "pattern total",
        )
    require(
        all(n in model["unfactored_patterns"][p] for p, n in totals),
        "unmapped provenance",
    )
    _check(sum(mass.values()), model["total_downward_load_kN"], "mass source")
    _check(sum(sums.values()), -service[2], "D + L")
    _check(sums["Wall"], 26100.0, "wall line loads")
    gravity = list((parent / "02_GRAVITY").rglob("Gravity_Result_V110.json"))
    require(len(gravity) == 1, "gravity archive")
    g = json.loads(gravity[0].read_bytes())
    require(
        g["ok"]
        and g["model_input_sha256"][MODEL] == receipts["model_sha256"]
        and g["gravity_profile"] == "GRAVITY_1.0D_1.0L",
        "service gravity source",
    )
    physical = set(map(str, g["support_node_tags"]))
    rr = g["reactions"]
    require(
        len(rr) == len(physical) == 32 and {str(r["node_tag"]) for r in rr} == physical,
        "supports",
    )
    reactions = _resultant(
        np.array([nodes[str(r["node_tag"])] for r in rr]),
        np.array(
            [
                [
                    r[k]
                    for k in ("rx_kN", "ry_kN", "rz_kN", "mx_kNm", "my_kNm", "mz_kNm")
                ]
                for r in rr
            ]
        ),
    )
    for direction, a, b in zip(
        ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"), service, reactions
    ):
        out["Balance"].append(
            {
                "layout": name,
                "component": direction,
                "applied": a,
                "reaction": b,
                "residual": a + b,
            }
        )
    require(max(abs((service + reactions)[:3])) < 0.01, "gravity force equilibrium")
    return sums, mass, physical


def _mass(name, model, parent, mass, physical, out):
    inactive = {n for n, flags in model["supports"].items() if all(flags[:2])}
    require(
        physical <= inactive and set(mass) == set(model["nodal_mass"]),
        "base flags or nodal mass",
    )
    levels = Counter()
    at_base = 0.0
    for node, weight in mass.items():
        _check(weight, 9.81 * model["nodal_mass"][node], "nodal mass")
        z = model["nodes"][node][2]
        if node in inactive:
            _check(z, 0.0, "inactive node")
            continue
        levels[max(1, round(z / 3.8))] += weight
        if z == 0:
            at_base += weight
    ledger = rows(parent / STORY)
    require(len(ledger) == 25 and set(levels) == set(LEVELS), "storey mass")
    for i, row in enumerate(ledger, 1):
        require(int(row["story_number"]) == i, "storey order")
        _check(float(row["height_m"]), 3.8 * i, "storey height")
        _check(float(row["other_live_load_kN"]), 1920.0, "occupied floor")
        _check(float(row["storage_live_load_kN"]), 0.0, "storage")
        _check(float(row["roof_live_load_kN_ignored"]), 0.0, "roof")
        w = float(row["dead_load_kN"]) + SHARE["other_live"] * float(row["other_live_load_kN"])
        _check(w, levels[i], "allocated seismic weight")
        out["Mass"].append(
            {
                "layout": name,
                "storey": i,
                "master": row["master_node_tag"],
                "dead_kN": row["dead_load_kN"],
                "live_share_kN": 576.0,
                "nodal_kN": levels[i],
                "ledger_kN": w,
                "residual_kN": w - levels[i],
                "mass_t": w / 9.81,
                "from_unflagged_z0_kN": at_base if i == 1 else 0.0,
            }
        )
    return {
        "configured_kN": sum(mass.values()),
        "physical_supports": len(physical),
        "physical_excluded_kN": sum(mass[n] for n in physical),
        "other_source_excluded_kN": sum(mass[n] for n in inactive - physical),
        "unflagged_z0_to_L1_kN": at_base,
        "active_ledger_kN": sum(levels.values()),
    }


def _cases(name, parent, receipts, sums, physical, out):
    seen = set()
    for directory, method in (("03_ESM", "ESM"), ("05_MRSM", "MRSM")):
        count = Counter()
        for f in sorted((parent / directory).rglob("Linear_Combination_Source.json")):
            q = json.loads(f.read_bytes())
            require(
                all(q[k] == v for k, v in receipts.items())
                and set(map(str, q["physical_supports"])) == physical,
                "linear source",
            )
            (result,) = [t for t in f.parent.glob("*.json") if t != f]
            rc = json.loads(result.read_bytes())
            factors = rc["load_pattern_factors"]
            d, l = factors["Self Weight"], factors.get("Live", 0.0)
            require(
                set(factors) <= set(sums)
                and all(factors[p] == d for p in sums if p != "Live"),
                "combination factors",
            )
            source = (
                "Static" if method == "ESM" and rc["case"] == "ULS_GRAVITY" else method
            )
            require(
                rc["method"] == source and rc["case"] not in seen,
                "duplicate or wrong case",
            )
            seen.add(rc["case"])
            count[rc["state"], d, l] += 1
            total = sum(sums[p] * a for p, a in factors.items())
            parts = [
                12000.0 * q0 * factor for q0, factor in zip(PRESSURE, (d, d, d, l))
            ]
            out["Combinations"].append(
                dict(
                    layout=name,
                    method=source,
                    state=rc["state"],
                    case=rc["case"],
                    D=d,
                    L=l,
                    **dict(zip(KEYS, parts)),
                    floor_loads_kN=sum(parts),
                    all_vertical_gravity_terms_kN=total,
                    geometry=q["geometry"],
                    basis=q["stiffness_basis"],
                    **receipts,
                )
            )
        target = Counter(
            {("ULS", 1.0, 0.3): 8, ("SLS", 1.0, 0.3): 8, ("ULS", 0.9, 0.0): 8}
        )
        if method == "ESM":
            target["ULS", 1.2, 1.5] += 1
        require(count == target, f"combination coverage {count}")


def _audit(name, parent, target, out):
    receipts = {
        "model_sha256": sha256_file(parent / MODEL),
        "story_weight_sha256": sha256_file(parent / STORY),
    }
    model = json.loads((parent / MODEL).read_bytes())
    require(
        model["etabs_beam_weight_policy"] == "ETABS_BEAM_CLEAR_LENGTH"
        and model["joint_volume_weight_policy"] == "AUDIT_ONLY",
        "weight policy",
    )
    cells, beams, expected, weights = _plan(model, parent)
    totals, cm = _applied(model, expected)
    vectors = list(_vectors(name, model))
    _floor(name, model, parent, vectors, cells, beams, out)
    for key, comp in (
        ("beam_clear_kN", "beam"),
        ("columns_kN", "column"),
        ("wall_kN", "shear wall"),
    ):
        _check(weights[key], cm["self_weight_" + comp], comp)
    _check(
        weights["CHS_kN"] + weights["FVD_host_kN"],
        cm["self_weight_brace"],
        "brace/host",
    )
    index = NAMES.index(name)
    require(
        weights["CHS_segments"] == (0, 20, 0, 56, 36, 112, 72)[index]
        and weights["FVD_host_segments"] == (0, 0, 20, 0, 20, 0, 40)[index],
        "layout",
    )
    sums, mass, physical = _patterns(name, model, parent, receipts, totals, out)
    active = _mass(name, model, parent, mass, physical, out)
    _cases(name, parent, receipts, sums, physical, out)
    path = target / "Loads" / (name + ".csv")
    if path.exists():
        require(
            rows(path) == [{k: str(v) for k, v in row.items()} for row in vectors],
            "stale loads",
        )
    else:
        save(path, vectors)
    for k in ("CHS_segments", "CHS_kN", "FVD_host_segments", "FVD_host_kN"):
        weights.setdefault(k, 0.0)
    overlap = sum(
        r["possible_duplicate_kN"] for r in out["Geometry"] if r["layout"] == name
    )
    out["Summary"].append(
        dict(
            layout=name,
            floors=25,
            nodes=len(vectors),
            assignments=4 * sum(expected.values()),
            slab_kN=cm["self_weight_floor"],
            finish_kN=sums["Floor Finish"],
            partition_kN=sums["Partition"],
            live_kN=sums["Live"],
            wall_line_kN=sums["Wall"],
            service_kN=sum(sums.values()),
            **active,
            **weights,
            possible_beam_slab_duplicate_kN=overlap,
            **receipts,
        )
    )


def build(root):
    """Audit all seven existing archives without changing any load or model. [REF docs/source/components/nbc105/slab_transfer_550.py.md]"""
    target = root / "Slab_Transfer_550"
    out = defaultdict(list)
    for name in NAMES:
        _audit(name, root / SOURCE / name, target, out)
    for table, data in out.items():
        save(target / "LoadAudit" / (table + ".csv"), data)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    print({k: len(v) for k, v in build(parser.parse_args().outputs).items()})
