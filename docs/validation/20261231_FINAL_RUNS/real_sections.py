"""Two comparisons beside the checks of a finished run, with separate material assumptions and with all forces of the same moment.

* ``coupling_signed``: the diagonals of a coupling beam under shear, bending and axial force. This sensitivity assigns only the tensile portion of N to the diagonals.
  The earlier comparison (``saved_evidence._beam_envelopes``) counts compression like tension. Its value is kept in ``beside``.
* ``wall_section``: axial force and bending of a whole pier, so concrete, bars and steel plate together. ``use`` has the plate at its expected
  strength, 1.1 Fy = 379.5 MPa. The columns with 345 have it at the strength of the model that gave the forces, each with its own pier and moment.
  The curve is ``components.ui.section58.wall_curve``, the one that Forms 46 and 47 use. ``beside`` takes the plate alone with its own part of
  the forces (``wall_steel_plates.elastic_use``).

Both are for information. The rotation of the beam and the strains of the wall and its plate decide. ``size_report.py`` calls ``update`` after every
finished run. Only saved samples are read and no solver runs. Until 2 January 2027 the plate had its stiffness in kN/m² beside stresses in MPa,
so it yielded at once. Rows without the 345 columns come from that time and are read again. [REF docs/source/components/ui/size_results.py.md]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import json
import math
from pathlib import Path

import numpy as np

TABLE = "Sections.csv"
FIELDS = "run", "layout", "event", "direction", "part", "check", "use", "beside", "storey", "place", "time_s", "N_kN", "V_kN", "M_kNm"
AT_345 = "use_345", "storey_345", "place_345", "time_345_s", "N_345_kN", "V_345_kN", "M_345_kNm"            # the plate at the strength of the model
FIELDS += AT_345
CRUSHED, COVER, FIBRES = .003, 40., 400            # ACI 318-25 §22.2.2.1, p. 439; clear cover of the walls in mm
BAYS = {"W21": ("X6", "8-10"), "W22": ("X6", "14-16"), "W37": ("X12", "8-10"), "W42": ("X12", "14-16")}        # as in saved_evidence.py


def beam_use(v, n, m, cage, fy, length):
    """Use of the diagonals with the sign of N (tension positive), the same with compression counted like tension, and the strength in kN."""
    angle = math.radians(cage["diagonal_angle_deg"])
    strength = 2 * cage["diagonal_provided_mm2"] * fy / 1e3 * math.sin(angle)
    shear = np.abs(v) + 2 * np.abs(m) / length
    return (shear + np.maximum(n, 0) * math.tan(angle)) / strength, (shear + np.abs(n) * math.tan(angle)) / strength, strength


def wall_curve(wall, fcc, fy=550., plate_mpa=None):
    """Whole-pier N–M, the plate at its expected yield stress or at ``plate_mpa``. All stresses are in MPa. [REF docs/source/components/ui/section58.py.md]"""
    from components.nonlinear_time_history.wall_steel_plates import EXPECTED_YIELD, FY
    from components.ui.section58 import wall_curve as section_curve
    return section_curve(wall, fcc, fy, plate_mpa=plate_mpa or EXPECTED_YIELD * FY)


def wall_use(curve, n, m):
    """How far each pair of axial force and moment reaches towards the strength curve. 1 lies on the curve."""
    axial, moment = curve[0] / curve[0][-1], curve[1] / curve[1].max()
    angle, order = np.arctan2(moment, axial), np.argsort(np.arctan2(moment, axial))
    n, m = np.asarray(n) / curve[0][-1], np.abs(m) / curve[1].max()
    return np.hypot(n, m) / np.interp(np.arctan2(m, n), angle[order], np.hypot(axial, moment)[order])


def read(top, bars=None):
    """The two rows of one finished run. ``top`` is its folder with Finished.json. ``bars`` holds walls by pier with other steel ratios, at the saved forces."""
    from components.nonlinear_time_history import designed_reinforcement as model
    from components.nonlinear_time_history.wall_steel_plates import FY, elastic_use
    from components.sections.column_confinement_option import resolve_ecu_coefficient

    top = Path(top)
    plan = json.loads((top / "Identity.json").read_bytes())["job"]
    folder = top / json.loads((top / "Finished.json").read_bytes())["run"]
    data, design = folder / "NONLINEAR_RC" / plan["plan"]["orientation"], json.loads((folder / "Reinforcement_Design.json").read_bytes())
    index = json.loads((data / "Member_History_Index.json").read_bytes())
    raw = np.memmap(data / "Member_History.f32", mode="r", dtype="<f4").reshape(-1, index["columns"])
    time = np.array(raw[:, 0], dtype=float)
    named = dict(run=top.name, layout=plan["layout"], event=plan["plan"]["event"], direction=plan["plan"]["orientation"], part=plan["plan"]["peak_part"])

    def group(name):
        found, = (g for g in index["groups"] if g["category"] == name)
        count, at = len(found["channels"]), 1 + found["first"]
        values = np.array(raw[:, at:at + count * len(found["members"])], dtype=float).reshape(len(time), len(found["members"]), count)
        return found["members"], {c: values[:, :, k] for k, c in enumerate(found["channels"])}

    def row(check, found, storey, place, v):
        use, _, at, j = max(found)
        return dict(named, check=check, use=round(use, 5), beside=round(max(f[1] for f in found), 5), storey=storey(j), place=place(j), time_s=round(float(time[at]), 4),
                    **{f"{c}": round(float(v[c][at, j]), 1) for c in ("N_kN", "V_kN", "M_kNm")})

    with (data / "Coupling_Beam_Checks.csv").open(encoding="utf-8-sig", newline="") as source:
        checks = {r["beam"]: r for r in csv.DictReader(source)}
    cages, length = {c["beam"]: c for c in design["coupling_beams"]}, json.loads((folder / "Coupling_Beam_Strength.json").read_bytes())["geometry"]["ln_m"]
    beams, v = group("COUPLING BEAM")
    level, found = [int(checks[b]["storey"].removeprefix("Story")) for b in beams], []
    for j, beam in enumerate(beams):
        line, gap = BAYS[checks[beam]["bay"]]
        use, bound, strength = beam_use(v["V_kN"][:, j], v["N_kN"][:, j], v["M_kNm"][:, j],
                                        cages[f"{line}_Z{4 * level[j] - .2 * (int(level[j] >= 13) + int(level[j] == 25)) - 1.5:g}_gap{gap}"], float(design["steel_fy_MPa"]), length)
        if not math.isclose(strength, float(checks[beam]["capacity_kN"]), rel_tol=1e-6):
            raise ValueError(f"{top.name}: another strength for coupling beam {beam}.")
        found.append((float(use.max()), float(bound.max()), int(use.argmax()), j))
    rows = [row("coupling_signed", found, lambda j: level[j], lambda j: beams[j], v)]

    walls, curves, found, model_strength = {w["pier"]: w for w in design["walls"]}, {}, [], []
    for name, other in (bars or {}).items():
        w = walls[name]
        inside = 2 * w["end_zone_mm"] * (other["end_ratio"] or 0)
        walls[name] = dict(w, end_ratio=other["end_ratio"], web_ratio=other["web_ratio"],
                           vertical_steel_mm2=w["thickness_mm"] * ((w["length_mm"] - 2 * w["end_zone_mm"]) * other["web_ratio"] + inside))
    grade = model.DesignedModel._grade(45.)
    piers, v = group("PIER")
    heights = sorted({w["z_m"] for w in design["walls"] if w["pier"].startswith("Y")})      # each storey starts at the foot of its Y walls
    for j, name in enumerate(piers):
        w = walls[name.split("@")[0]]
        key = tuple(w[k] for k in ("length_mm", "thickness_mm", "plate_mm", "end_zone_mm", "vertical_steel_mm2", "fck_MPa", "end_ratio")), tuple(w["end_bars"] or ()), json.dumps(w["end_hoops"], sort_keys=True)
        if key not in curves:
            core = model.wall_end_core(w, w["end_bars"][1], w["end_hoops"], grade["fc_cylinder_mpa"], abs(grade["eps_c0"]), float(design["steel_fy_MPa"]), resolve_ecu_coefficient()) if w["end_bars"] else None
            curves[key] = [wall_curve(w, core["fcc"] if core else grade["fc_cylinder_mpa"], float(design["steel_fy_MPa"]), plate) for plate in (None, FY)]
        use, weaker = (wall_use(curve, v["N_kN"][:, j], v["M_kNm"][:, j]) for curve in curves[key])
        plate = elastic_use(w, v["N_PLATE_kN"][:, j], v["M_PLATE_kNm"][:, j], v["V_PLATE_kN"][:, j], expected=True)[1]
        found.append((float(use.max()), float(plate.max()), int(use.argmax()), j))
        model_strength.append((float(weaker.max()), 0., int(weaker.argmax()), j))
    place = lambda j: sum(walls[piers[j].split("@")[0]]["z_m"] >= h - .01 for h in heights), lambda j: piers[j], v
    other = row("wall_section", model_strength, *place)
    rows.append(row("wall_section", found, *place) | dict(zip(AT_345, (other[k] for k in ("use", "storey", "place", "time_s", "N_kN", "V_kN", "M_kNm")))))
    return rows


def update(tops, folder, start):
    """Read the runs that are new and write ``Sections.csv`` into ``folder``. ``start`` holds the published table. Gives all rows."""
    def saved(place):
        try:
            with (Path(place) / TABLE).open(encoding="utf-8", newline="") as source:
                rows = list(csv.DictReader(source))
                return rows if rows and AT_345[0] in rows[0] else []                # rows from before the correction are read again
        except OSError:
            return []

    kept = max(saved(folder), saved(start), key=len)
    known = {r["run"] for r in kept}
    new = [Path(t) for t in tops if Path(t).name not in known]
    if len(new) > 3:
        with ProcessPoolExecutor(4) as pool:
            kept += [r for rows in pool.map(read, new) for r in rows]
    else:
        kept += [r for top in new for r in read(top)]
    if kept:
        with (Path(folder) / TABLE).open("w", encoding="utf-8", newline="") as target:
            table = csv.DictWriter(target, FIELDS, restval="", lineterminator="\n")
            table.writeheader()
            table.writerows(kept)
    return kept
