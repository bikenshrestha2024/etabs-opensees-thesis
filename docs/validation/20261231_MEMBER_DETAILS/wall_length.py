"""Length of the boundary elements of the shear walls, against NBC 105:2025 and beside ACI 318-25.

    python -B docs/validation/20261231_MEMBER_DETAILS/wall_length.py <outputs folder>

NBC 105:2025 Annex A §5.3(2), printed p. 78, sets the length: 0.2 times the wall length at each end. It decides. ACI 318-25 §18.10.6.4(a), p. 358,
asks for the larger of c − 0.1 lw and c/2, where c is the neutral axis depth at the nominal strength under the largest factored axial force. It is
shown beside it. The second table has the largest vertical compression strain that each finished nonlinear run recorded in the wall ends and in the
central part. Writes Tables/Wall_Length.csv and Tables/Wall_Strains.csv. Reads finished results only, no solver is started.
[REF README.md beside this file]
"""
from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import numpy as np

T3 = "OutriggerBeams/T3"
CYLINDER, CUBE = 36., 45.                                                     # MPa
CRUSHING, STIFFNESS, BARS, PLATE = .003, 2e5, 550., 345.                      # ACI 318-25 §22.2.2.1, and MPa
BETA1 = .85 - .05 * (CYLINDER - 28) / 7                                       # ACI 318-25 Table 22.2.2.4.3


def neutral_axis(wall, plate):
    """Depth of the neutral axis in mm at the nominal strength under the largest axial force. ``plate`` counts the steel plate of the wall."""
    length, thick = wall["length_mm"], wall["thickness_mm"] - (wall["plate_mm"] if plate else 0.)
    step = length / 2000
    x = (np.arange(2000) + .5) * step
    ends = (x < wall["end_zone_mm"]) | (x > length - wall["end_zone_mm"])
    steel = np.where(ends, wall["end_ratio"], wall["web_ratio"]) * wall["thickness_mm"] * step
    sheet = wall["plate_mm"] * step if plate else 0.

    def force(c):
        strain, block = CRUSHING * (c - x) / c, min(BETA1 * c, length)
        bars = np.clip(STIFFNESS * strain, -BARS, BARS) - .85 * CYLINDER * (x < block)
        return (.85 * CYLINDER * thick * block + (steel * bars).sum() + (sheet * np.clip(STIFFNESS * strain, -PLATE, PLATE)).sum()) / 1e3

    low, high = 1., 3 * length
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if force(middle) < wall["N_max_kN"] else (low, middle)
    return low


def aci_length(c, length):
    return max(c - .1 * length, c / 2)


def lengths(outputs):
    """One row for each wall length, over all storeys and all seven layouts."""
    found = {}
    for k in range(7):
        walls = json.loads((Path(outputs) / T3 / f"Nonlinear_M0_M6/Linear/T3_M{k}_AISC.json").read_text(encoding="utf-8"))["walls_present_bars"]
        storey = {z: n for n, z in enumerate(sorted({w["z_m"] for w in walls}), 1)}
        for w in walls:
            need = [aci_length(neutral_axis(w, plate), w["length_mm"]) for plate in (False, True)]
            found.setdefault(w["length_mm"], []).append((w, storey[w["z_m"]], *need))
    rows = []
    for length, all_ in sorted(found.items()):
        ends = {w["end_zone_mm"] for w, *_ in all_}
        if len(ends) != 1:
            raise ValueError(f"{length:g} mm walls have different ends.")
        end = ends.pop()
        over = [s for _, s, plain, _ in all_ if plain > end + .5]
        rows.append(dict(length_mm=f"{length:g}", walls=len(all_) // 7, boundary_mm=f"{end:g}", central_mm=f"{length - 2 * end:g}", boundary_over_length=f"{end / length:.2f}",
                         largest_edge_stress_over_fck=f"{max(w['edge_stress_MPa'] for w, *_ in all_) / CUBE:.2f}", aci_concrete_and_bars_mm=f"{max(r[2] for r in all_):.0f}",
                         aci_longer_up_to_storey=max(over, default=""), aci_with_plate_mm=f"{max(r[3] for r in all_):.0f}"))
    return rows


def strains(folder):
    """Largest vertical compression strain of one finished run in the boundary elements and in the central part of the walls."""
    from components.nonlinear_time_history import full_recorders

    folder = Path(folder)
    index = json.loads((folder / full_recorders.INDEX).read_text(encoding="utf-8"))
    ends = json.loads(next(folder.glob("Research_Material_Assignment*.json")).read_text(encoding="utf-8"))["wall_boundary_mapping"]["mapped_panels"]
    shell = {int(tag): str(name) for name, tags in index["wall_shell_tags"].items() for tag in (tags if isinstance(tags, list) else [tags])}
    most = dict(boundary=0., central=0.)
    for name in (r["file"] for r in index["native"] if r["file"].startswith("Wall_Peak_") and "_Panel_Strain_" in r["file"]):
        row, peaks = full_recorders.read_peaks(folder, name)
        for tag, strain in zip(row["tags"], -peaks[0, :, row["channels"].index("strain_vertical")], strict=True):
            part = "boundary" if shell[int(tag)] in ends else "central"
            most[part] = max(most[part], float(strain))
    return dict(run=folder.parents[1].name, **{f"{k}_strain": f"{v:.5f}" for k, v in most.items()})


def finished(outputs):
    return [p for base in ("Nonlinear_M0_M6", "Critical") for p in sorted((Path(outputs) / T3 / base / "Runs").glob("*/*/NONLINEAR_RC/*"))
            if (p.parents[1] / "Completed.json").is_file() and next(p.glob("Full_Recorder_Index.json"), None)]


def write(name, rows):
    with (HERE / "Tables" / name).open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    table = lengths(sys.argv[1])
    write("Wall_Length.csv", table)
    with ProcessPoolExecutor(6) as pool:
        runs = list(pool.map(strains, finished(sys.argv[1])))
    write("Wall_Strains.csv", runs)
    print(*table, f"{len(runs)} runs, largest strain in the central part {max(r['central_strain'] for r in runs)}, in the ends {max(r['boundary_strain'] for r in runs)}", sep="\n")
