"""Shear of the resized beams under the forces that Trial 1 had in its finished nonlinear runs. An estimate. No solver runs.

    python -B docs/validation/20261230_FINAL_SIZES/estimate_beams.py <Trial 1 bar tables> <new bar tables> <result file> <run folder> [<run folder> ...]

The force of every beam piece comes from the saved history. It grows with the moment strength of the new end bars when these are stronger, and never falls.
The strength is that of the new size with its new hoops. Only a nonlinear run of the new building shows its real forces.
[REF IS 456:2000 40.2-40.4 and 41.3.1; NBC105-2025 Annex A 4.1.3.1, printed p. 62; README.md beside this file]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "20261230_OUTRIGGER_BEAMS"), str(HERE.parents[2])]


def read_cages(folder):
    """{(beam, piece): bar row} and {beam: {zone: bar row}} of one set of bar tables."""
    rows = lambda name: csv.DictReader((folder / name).open(encoding="utf-8-sig", newline=""))
    held, pieces, zones = {r["id"]: r for r in rows("Sections.csv")}, {}, {}
    for r in rows("Map.csv"):
        if r["kind"] == "BEAM":
            zones.setdefault(r["member"], {})[r["zone"]] = held[r["matched_id"]]
            pieces.update({(r["member"], i): held[r["matched_id"]] for i in json.loads(r["indices"])})
    return pieces, zones


def bars_of(cage):
    return [(z, area) for _, z, area in json.loads(cage["fibres_y_z_mm_area_mm2"])]


def shear_strength(cage, fck=45.):
    """Design shear strength in kN: concrete and hoops together, at most the stress limit of the section."""
    import numpy as np
    from components.nbc105 import rc_section_design as rc

    b, depth, faces = float(cage["width_mm"]), float(cage["depth_mm"]), []
    for side in (1, -1):
        near = [(side * z, a) for z, a in bars_of(cage) if side * z > .3 * depth]
        steel = sum(a for _, a in near)
        d = depth / 2 + sum(z * a for z, a in near) / steel
        faces.append((d, 100 * steel / (b * d)))
    d, ratio = min(f[0] for f in faces), min(f[1] for f in faces)
    concrete = float(np.interp(ratio, *zip(*rc.TABLE_19_M40)))
    hoops = float(cage["legs_y"]) * rc.bar_area(float(cage["link_mm"])) / float(cage["pitch_mm"])
    return min(concrete + hoops * rc.STEEL_FACTOR * rc.STIRRUP_FY_LIMIT / b, rc.table_20(fck)) * b * d / 1e3


def sway_moment(zones):
    """Largest sum of the two end moments when the beam yields at both ends, in kNm."""
    from components.nbc105 import rc_section_design as rc

    ends = []
    for zone in ("START", "END"):
        cage = zones[zone]
        b, depth = float(cage["width_mm"]), float(cage["depth_mm"])
        ends.append([float(rc.moment_capacity(rc.interaction(b, depth, [(depth / 2 + side * z, a) for z, a in bars_of(cage)], 45., 550.), 0.)) for side in (1, -1)])
    return max(ends[0][1] + ends[1][0], ends[0][0] + ends[1][1])


def one(job):
    old_tables, new_tables, folder = job
    from components.nonlinear_time_history import record_demands as rd, result_book
    from components.nonlinear_time_history.bar_pack import design_rows, linear_results

    (old, old_zones), (new, new_zones) = read_cages(old_tables), read_cages(new_tables)
    size = lambda c: (float(c["width_mm"]), float(c["depth_mm"]))
    design = design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), linear_results(folder))
    run, segment = result_book.load_run(folder), {rd.FRAME_TAG + s: (str(b["beam"]), s) for b in design["beams"] for s in b["segments"]}
    names, channels, values = run["members"].group("BEAM")
    tags = next(g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM")
    limits, at = rd.shear_strengths(design), [channels.index(k) for k in ("VY", "VZ", "T")]
    storeys = {int(r["element"]): r["storey"] for r in run["states"] if r["category"] == "BEAM"}
    growth, out, control = {}, [], []
    import numpy as np
    for k, tag in enumerate(tags):
        if tag not in segment:
            continue
        beam, piece = segment[tag]
        a, b = old[beam, piece], new[beam, piece]
        control.append(shear_strength(a) / limits[tag])
        if size(a) == size(b):
            continue
        if beam not in growth:
            growth[beam] = max(1., sway_moment(new_zones[beam]) / sway_moment(old_zones[beam]))
        history = np.asarray(values[:, k, :], float)
        shear, torque = np.hypot(history[:, at[0]], history[:, at[1]]), abs(history[:, at[2]])
        equal = lambda c: float((shear + 1.6 * np.minimum(torque, rd.cracking_torque(*size(c), 45.)) / (size(c)[0] / 1e3)).max())
        out.append(dict(run=folder.name, storey=storeys[tag], beam=beam, piece=piece, old_size="{:.0f} x {:.0f}".format(*size(a)), new_size="{:.0f} x {:.0f}".format(*size(b)), shear_kN=equal(a),
                        old_strength_kN=limits[tag], old_use=equal(a) / limits[tag], growth=growth[beam], new_strength_kN=shear_strength(b), estimated_use=equal(b) * growth[beam] / shear_strength(b)))
    return folder.name, len(control), min(control), max(control), out


if __name__ == "__main__":
    old_tables, new_tables, target = (Path(a).resolve() for a in sys.argv[1:4])
    jobs = [(old_tables, new_tables, Path(f).resolve()) for f in sys.argv[4:]]
    rows = []
    with ProcessPoolExecutor(min(5, len(jobs))) as pool:
        for name, count, low, high, found in pool.map(one, jobs):
            rows += found
            worst = max(found, key=lambda r: r["estimated_use"]) if found else {}
            print(name, count, f"pieces, strength against the report {low:.3f} to {high:.3f}, highest estimate", {k: round(v, 3) if isinstance(v, float) else v for k, v in worst.items() if k != "run"})
    if rows:
        with target.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
