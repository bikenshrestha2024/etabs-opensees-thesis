"""The checks of every finished run once more from its recorder files, in N, m and Pa. Read only, no solver runs.

    python -B docs/validation/20270102_UNIT_CHECK/unit_check.py <outputs folder> <result folder>

The project works in kN and m inside OpenSees and in MPa, mm and kN in the strength checks. A factor of 1,000 between the two is easy to miss.
On 2 January 2027 Codex found one: the whole wall section took the stiffness of the plate in kN/m² as if it were MPa. This program therefore
repeats the other checks without calling any strength function of the project. ``Units.csv`` gives its value over the published one.
[REF docs/validation/20270102_UNIT_CHECK/README.md]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SIZES = ROOT / "docs/validation/20261231_FINAL_RUNS/QuickResults/Sizes"
MPA, KN = 1e6, 1e3
CYLINDER, BAR, PLATE, E_STEEL = 36 * MPA, 550 * MPA, 345 * MPA, 200e9          # the strengths of the runs in Pa
TUBE = 1.25 * PLATE                                                             # real yield strength of the brace tube
PSI = 6894.757                                                                  # Pa
BRACE_MM = dict(brace_shortening=50.3, brace_extension=33.6)                    # published limits, rounded to 0.1 mm
DRIFT = .025
FIELDS = "check", "runs", "lowest", "highest", "largest_gap_run", "here", "published", "place_here", "place_published"


def root(stress, k):
    """k √f'c of ACI 318 in Pa, with the root taken in psi."""
    return k * math.sqrt(stress / PSI) * PSI


def rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def columns(path, names):
    import pandas as pd
    return pd.read_csv(path, usecols=names, encoding="utf-8-sig", dtype=float)[names].to_numpy()


def steel_depth(section, height):
    """Effective depth in m for the face with the smaller one, from the outer layers of bars."""
    bars = np.array(json.loads(section["fibres_y_z_mm_area_mm2"]))
    z, area = bars[:, 1] / 1e3, bars[:, 2]
    outer = abs(z) > .375 * height
    return min(height / 2 + side * (z * area)[outer & (side * z > 0)].sum() / area[outer & (side * z > 0)].sum() for side in (1, -1))


def hoops(section):
    """Area of the vertical hoop legs over their spacing, in m."""
    return float(section["legs_y"]) * math.pi / 4 * (float(section["link_mm"]) / 1e3) ** 2 / (float(section["pitch_mm"]) / 1e3)


def read(top):
    """``{check: (use, place)}`` of one run and the weight at its supports in kN."""
    top = Path(top)
    folder = top / json.loads((top / "Finished.json").read_bytes())["run"]
    data = next((folder / "NONLINEAR_RC").glob("[XY][XY]"))
    design = json.loads((folder / "Reinforcement_Design.json").read_bytes())
    index = json.loads((data / "Member_History_Index.json").read_bytes())
    raw = np.memmap(data / "Member_History.f32", mode="r", dtype="<f4").reshape(-1, index["columns"])
    out = {}

    def put(check, use, place):
        out[check] = max(out.get(check, (0., "")), (float(use), str(place)))

    def group(category):
        found, = [g for g in index["groups"] if g["category"] == category]
        count, first = len(found["channels"]), 1 + found["first"]
        values = np.array(raw[:, first:first + count * len(found["members"])], float).reshape(len(raw), -1, count)
        return found, {k: values[:, :, i] for i, k in enumerate(found["channels"])}

    section = {100001 + i: design["sections"][p["matched_id"]] for p in design["frame_map"] for i in p["indices"]}

    found, v = group("COLUMN")
    shear = np.hypot(abs(v["VY"]).max(axis=0), abs(v["VZ"]).max(axis=0)) * KN      # like the table: the largest of both directions, not at one moment
    axial = v["N"] * KN
    pressed = (axial * np.sign(np.median(axial[0]))).max(axis=0)
    for j, (name, tag) in enumerate(zip(found["members"], found["tags"])):
        s = section[tag]
        side, steel = float(s["width_mm"]) / 1e3, float(s["As_mm2"]) * 1e-6
        put("axial_use", pressed[j] / (.8 * (.85 * CYLINDER * (side ** 2 - steel) + BAR * steel)), name)
        bars = np.array(json.loads(s["fibres_y_z_mm_area_mm2"]))
        half = bars[:, 1] > 1
        depth = side / 2 + (bars[half, 1] * bars[half, 2]).sum() / bars[half, 2].sum() / 1e3
        put("column_shear_expected", shear[j] / min(hoops(s) * BAR * depth, root(1.3 * CYLINDER, 10) * side * depth), name)

    found, v = group("BEAM")
    shear, twist = np.hypot(v["VY"], v["VZ"]) * KN, abs(v["T"]) * KN
    for j, (name, tag) in enumerate(zip(found["members"], found["tags"])):
        s = section[tag]
        width, height = float(s["width_mm"]) / 1e3, float(s["depth_mm"]) / 1e3
        cracking = root(CYLINDER, 4) * (width * height) ** 2 / (2 * (width + height))
        depth = steel_depth(s, height)
        put("beam_shear_expected", (shear[:, j] + 1.6 * np.minimum(twist[:, j], cracking) / width).max() / min(hoops(s) * BAR * depth, root(1.3 * CYLINDER, 10) * width * depth), name)

    walls, (found, v) = {w["pier"]: w for w in design["walls"]}, group("PIER")
    for j, name in enumerate(found["members"]):
        w = walls[name.split("@")[0]]
        length, thick, plate = (w[k] / 1e3 for k in ("length_mm", "thickness_mm", "plate_mm"))
        strength, both, own = .9 * .6 * PLATE * length * plate, v["V_kN"][:, j] * KN, v["V_PLATE_kN"][:, j] * KN
        put("wall_shear_pier", 1.3 * abs(both).max() / strength, name)
        put("plate_shear", abs(own).max() / strength, name)
        concrete = min(1.5 * (root(1.3 * CYLINDER, 2) + w["horizontal_ratio"] * BAR), root(CYLINDER, 15))
        put("wall_concrete_share", abs(both - own).max() / (length * (thick - plate)) / concrete, name)
        area, real = length * plate, 1.1 * PLATE
        stress = abs(own) / area
        left = np.sqrt(np.maximum(1 - 3 * (stress / real) ** 2, 1e-9)) * real
        bent = abs(v["M_PLATE_kNm"][:, j]) * KN / (left * length * area / 4) + (v["N_PLATE_kN"][:, j] * KN / (left * area)) ** 2
        put("plate_use", np.maximum(bent, stress / (.6 * real)).max(), name)
    feet = sorted({w["z_m"] for w in design["walls"] if w["pier"].startswith("Y")})
    places = [(a, n) for a in "XY" for n in range(1, 26)]
    forces = abs(columns(data / "Storey_Forces_History.csv", [f"S{n}_walls_V{a}_kN" for a, n in places])).max(axis=0) * KN
    for (along, n), force in zip(places, forces):
        area = sum(w["length_mm"] * w["plate_mm"] * 1e-6 for w in design["walls"] if w["pier"].startswith(along) and abs(w["z_m"] - feet[n - 1]) < 1e-3)
        put("wall_shear_storey", 1.3 * force / (.9 * .6 * PLATE * area), f"S{n} {along}")

    for r in rows(data / "Member_States.csv"):
        if r["category"] == "WALL":
            put("wall_aci_concrete", abs(float(r["compression_strain"])) / .005, r["member"])
            put("wall_aci_bars", max(0., float(r["tension_strain"])) / .01, r["member"])
    found, v = group("COUPLING BEAM")
    limit = {r["beam"]: float(r["plateau_rad"]) for r in rows(data / "Coupling_Beam_Checks.csv")}
    for j, name in enumerate(found["members"]):
        put("coupling_turn", abs(v["slip_m"][:, j]).max() / 2. / limit[name], name)      # slip in m over the span of 2 m

    for r in rows(data / f"Floor_Edge_Drift_EXPLORATORY_{data.name}_V132.csv"):
        put("drift", float(r["design_drift_ratio"]) / DRIFT, f"S{r['story_number']} {r['axis']}")
    if (data / "Brace_Envelopes.csv").is_file():
        reached = {r["member"]: r for r in rows(data / "Brace_Envelopes.csv")}
        for b in json.loads((data / "Buckling_Braces.json").read_bytes())["braces"]:
            outer, wall, length, r = b["width_m"], b["wall_m"], b["length_m"], reached[b["source"]]
            radius = math.sqrt(outer ** 2 + (outer - 2 * wall) ** 2) / 4
            euler = math.pi ** 2 * E_STEEL / (length / radius) ** 2
            buckling = .658 ** (TUBE / euler) * TUBE if TUBE <= 2.25 * euler else .877 * euler
            put("brace_shortening", (-float(r["extension_min_m"]) - length * buckling / E_STEEL) * 1e3 / BRACE_MM["brace_shortening"], b["source"])
            put("brace_extension", (float(r["extension_max_m"]) - length * TUBE / E_STEEL) * 1e3 / BRACE_MM["brace_extension"], b["source"])
    if (data / "Device_Demand_Summary.csv").is_file():
        for r in rows(data / "Device_Demand_Summary.csv"):
            speed = (float(r["peak_force_kN"]) / 5200) ** (1 / .4)                     # m/s, from F = 5,200 v^0.4
            put("damper_force", 1.15 * 5200 * (1.3 * speed) ** .4 / 3000, r["element_tag"])
            put("damper_stroke", (1.3 * float(r["peak_displacement_m"]) + .010) / .125, r["element_tag"])
    weight = sum(float(x) for k, x in next(rows(data / "Support_Reaction_History.csv")).items() if k.endswith("FZ_kN"))
    return top.name, out, weight


def compare(found, published):
    """One row per check: the value here over the published one, from the lowest to the highest run. Values below 0.02 are left out."""
    table = []
    for check in sorted({k for _, out, _ in found for k in out}):
        pairs = [(out[check][0] / float(r["use"]), run, out[check], r) for run, out, _ in found if check in out
                 for r in published if r["run"] == run and r["check"] == check and float(r["use"]) > .02]
        if pairs:
            gap, run, here, r = max(pairs, key=lambda p: abs(p[0] - 1))
            ratios = [p[0] for p in pairs]
            table.append(dict(zip(FIELDS, (check, len(pairs), round(min(ratios), 4), round(max(ratios), 4), run, round(here[0], 5), r["use"], here[1], r["place"]))))
    return table


def main(outputs, target):
    """Write ``Units.csv`` for the published runs found in ``outputs``."""
    published = list(rows(SIZES / "Checks.csv"))
    wanted = {r["run"] for r in published}
    tops = [p.parent for p in Path(outputs, "OutriggerBeams/T3").glob("*/Runs/*/Finished.json") if p.parent.name in wanted]
    with ProcessPoolExecutor(8) as pool:
        found = list(pool.map(read, map(str, tops)))
    table = compare(found, published)
    Path(target).mkdir(parents=True, exist_ok=True)
    with Path(target, "Units.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    weights = [w for *_, w in found]
    print(len(found), "runs, weight at the supports", round(min(weights)), "to", round(max(weights)), "kN")
    return table


if __name__ == "__main__":
    for line in main(*sys.argv[1:]):
        print(*line.values())
