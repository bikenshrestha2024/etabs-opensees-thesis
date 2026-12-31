"""Tables of one building run for the Excel workbook and the Word report.

[REF docs/source/components/nonlinear_time_history/report_tables.py.md]

Every table is read from files that the run has saved, so it also works for a stopped or running run. A table whose
files are missing is left out and named by ``missing``. Units are in the column headers. A state or a ratio is a
screen of the analysis result and not a code acceptance.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
from typing import NamedTuple

import numpy as np

from components.nonlinear_time_history import aci_wall_shear, full_recorders as recorders, material_states, member_histories, member_states
from components.nonlinear_time_history.damped_outrigger import DRIFT_LIMITS
from components.sections import concrete_grade
from components.validation import report_sources

HEADER_ROW = 4          # title, note and an empty row stand above every table in the workbook
MODEL = "OpenSees_Complete_Model_Data_V118.json"
BRACES = "Buckling_Braces.json"
AXES = "XY"
CATEGORIES = dict(BEAM="Beams", COLUMN="Columns", WALL="Walls")
NEAR = 0.95             # a brace within 5 % of a strength is named as being at it
MOST_ROWS = 2100        # longest time table: a 41 s record at 0.02 s
NAMES = ("Storeys", "Building history", "Storey histories", "Beams", "Columns", "Walls", "Wall piers", "Steel plates", "Wall planes", "Wall shear ACI", "Openings", "Coupling beams", "Braces", "Dampers", "Slabs",
         "Concrete strengths", "Section strengths", "Yielding", "Material state count", "State timeline", "Material states", "Histories", "Energy", "Run time", "Checks")
LATER = ("Run time", "Wall planes", "Wall shear ACI")      # runs before 24 and 25 December 2026 did not save them


class Column(NamedTuple):
    """One table column. ``formula`` uses {key} for the other cells of the row. The value is stored beside it.

    [REF docs/source/components/nonlinear_time_history/report_tables.py.md]
    """
    key: str
    header: str
    style: str = "0.0"
    formula: str | None = None


class Table(NamedTuple):
    """One table of the report. [REF docs/source/components/nonlinear_time_history/report_tables.py.md]"""
    name: str
    title: str
    columns: tuple
    rows: list
    note: str = ""


def _number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig")) if Path(path).is_file() else None


def _csv(path):
    from components.nonlinear_time_history.result_book import _rows

    return _rows(path)


def payload(run):
    """Use the run-specific solver snapshot when available, else the case model.

    [REF docs/source/components/nonlinear_time_history/report_tables.py.md]
    """
    folder = run["folder"]
    snapshot = folder / "NONLINEAR_RC" / "isolated_model" / MODEL
    if snapshot.is_file():
        expected = _json(folder / "Inputs.json").get("model_sha256")
        raw = snapshot.read_bytes()
        if not expected or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Isolated model differs from the recorded analysis inputs")
        return json.loads(raw)
    return next((_json(p / MODEL) for p in folder.parents if (p / MODEL).is_file()), None)


def _peaks(run, file):
    """(tags, member names, {channel: position}, minimum, maximum) of one envelope file, or None."""
    if not run["index"] or not any(r["file"] == file for r in run["index"]["native"]):
        return None
    try:
        row, data = recorders.read_peaks(run["data"], file)
    except (OSError, ValueError):
        return None
    return row["tags"], row.get("source") or list(map(str, row["tags"])), {c: k for k, c in enumerate(row["channels"])}, data[0], data[1]


def _storey(run, tag):
    return run["index"]["storey_of"][str(tag)] + 1


def _group(run, category):
    """(member names, tags, {channel: position}, data) of one group of member histories, or None."""
    if run["members"] is None or not len(run["members"].time):
        return None
    try:
        names, channels, data = run["members"].group(category)
    except KeyError:
        return None
    tags = next(g for g in run["members"].index["groups"] if g["category"] == category).get("tags") or [None] * len(names)
    return names, tags, {c: k for k, c in enumerate(channels)}, data


def _design(run):
    """The design whose bars and plates the run used, or None. A bar pack comes with its beam and column rows."""
    from components.nonlinear_time_history import bar_pack

    design = _json(run["folder"] / "Reinforcement_Design.json")
    return bar_pack.design_rows(design, bar_pack.linear_results(run["folder"])) if bar_pack.is_pack(design) else design


def _plates(run):
    """All forces of the steel plate of every pier, from the histories of its cuts."""
    from components.nonlinear_time_history import wall_steel_plates as steel

    walls, saved = {w["pier"]: w for w in (_design(run) or {}).get("walls", ()) if w.get("plate_mm")}, _group(run, "PIER")
    if not walls or saved is None or "V_PLATE_kN" not in saved[2]:
        return None
    names, _, at, data = saved
    base, rows = np.array(run["index"]["storey_base_z_m"]), {}
    for k, name in enumerate(names):
        pier = name.split("@")[0]
        if pier not in walls:
            continue
        wall, series = walls[pier], {c: np.array(data[:, k, i], float) for c, i in at.items() if "PLATE" in c}
        area = wall["length_mm"] * wall["plate_mm"]
        row = rows.setdefault(pier, dict(storey=int(np.searchsorted(base, float(pier.split("_Z")[1].split("-")[0]) + 1e-3)), pier=pier, length_mm=wall["length_mm"],
                                         plate_mm=wall["plate_mm"], shear_strength_kN=steel.STRENGTH_FACTOR * steel.SHEAR_YIELD * steel.FY * area / 1e3))
        found = {f"{c.replace('_PLATE', '')}": float(abs(v).max()) for c, v in series.items() if c != "N_PLATE_kN"}
        if "N_PLATE_kN" in series:
            n = series["N_PLATE_kN"]
            found.update(compression_kN=max(0., float(n.max())), tension_kN=max(0., -float(n.min())),
                         use=float(steel.elastic_use(wall, n, series["M_PLATE_kNm"], abs(series["V_PLATE_kN"]), expected=True)[1].max()))
        row.update({c: max(row.get(c, 0.), v) for c, v in found.items()})
    n = "#,##0"
    return Table("Steel plates", "Peak forces of the steel plate in every wall pier", (
        Column("storey", "Storey", "0"), Column("pier", "Pier", "@"), Column("length_mm", "Length (mm)", n), Column("plate_mm", "Plate (mm)", "0"),
        Column("V_kN", "In-plane shear (kN)", n), Column("shear_strength_kN", "Shear strength (kN)", n), Column("ratio", "Shear / strength", "0.00", "{V_kN}/{shear_strength_kN}"),
        Column("compression_kN", "Axial compression (kN)", n), Column("tension_kN", "Axial tension (kN)", n), Column("M_kNm", "In-plane moment (kN·m)", n),
        Column("V_OUT_kN", "Out-of-plane shear (kN)", n), Column("M_OUT_kNm", "Out-of-plane moment (kN·m)", "0.0"), Column("T_kNm", "Torsion (kN·m)", "0.0"),
        Column("use", "Axial force, bending and shear together / real yield strength", "0.00")),
        [dict(r, ratio=r["V_kN"] / r["shear_strength_kN"]) for r in rows.values()],
        "The plate works with the wall, so these are parts of the pier forces. Shear strength 0.9 × 0.6 Fy A, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126. "
        "The last column takes 1.1 Fy without a safety factor, Table A3.2, p. 9.1-6. At 1 the plate yields, which is no failure. The strain of the plate decides. "
        "Runs that started before 23:36 on 27 December 2026 saved the in-plane forces only, and the first of them only the shear.")


def _strengths(run):
    """Concrete and section strengths with and without the hoops, for the bars of this run."""
    design = _design(run)
    if not design or not design.get("steel_fy_MPa") or not design.get("cover_mm") or not design.get("beams"):
        return []
    from components.nbc105 import member_strengths

    ranked = all("use" in r for r in (*design["beams"], *design["columns"]))       # a bar pack without linear results names no governing member
    concrete, moments = member_strengths.concrete_rows(design), member_strengths.moment_rows(design) if ranked else []
    basis = concrete_grade.BASIS_NOTE + " Confined concrete after Mander et al. 1988, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). The values come from the functions that build the solver model."
    n = "#,##0"
    return [
        Table("Concrete strengths", "Unconfined and confined concrete of every member size", (
            Column("element", "Members", "@"), Column("size", "Size (mm)", "@"), Column("members", "Rows of the design", "0"), Column("hoops", "Hoops (mm)", "@"),
            Column("fck_MPa", "Cube strength (MPa)"), Column("design_MPa", "Design stress (MPa)"), Column("cylinder_MPa", "Unconfined cylinder strength (MPa)"),
            Column("fcc_low_MPa", "Confined strength, lowest (MPa)"), Column("fcc_high_MPa", "Confined strength, highest (MPa)"),
            Column("gain", "Confined / unconfined, lowest", "0.00", "{fcc_low_MPa}/{cylinder_MPa}"), Column("peak_pct", "Strain at unconfined strength (%)", "0.00"),
            Column("lost_pct", "Unconfined concrete lost at (%)", "0.00"), Column("ecc_low_pct", "Strain at confined strength, lowest (%)", "0.00"),
            Column("ecc_high_pct", "Strain at confined strength, highest (%)", "0.00"), Column("ecu_low_pct", "Hoops break at, lowest (%)", "0.00"),
            Column("ecu_high_pct", "Hoops break at, highest (%)", "0.00")),
            [dict(r, gain=r["fcc_low_MPa"] / r["cylinder_MPa"] if r["fcc_low_MPa"] else None) for r in concrete],
            basis + " The small cage of a coupling beam diagonal lies outside the hoop ratios for which the formula was tested. Its value informs only. The strength of the coupling "
            "beams in the model comes from their diagonal bars."),
        Table("Section strengths", "Strength of the governing beam and column of every size, with unconfined and with confined concrete", (
            Column("element", "Members", "@"), Column("size", "Size (mm)", "@"), Column("member", "Member", "@"), Column("z_m", "Level (m)", "0.00"), Column("reason", "Chosen for", "@"),
            Column("direction", "Bending", "@"), Column("plain_axial_kN", "Axial strength, unconfined (kN)", n), Column("confined_axial_kN", "Axial strength, confined core alone (kN)", n),
            Column("axial_kN", "Axial force for the moment (kN)", n), Column("design_kNm", "Factored design moment strength (kN·m)", n),
            Column("plain_kNm", "Moment strength, unconfined (kN·m)", n), Column("confined_kNm", "Moment strength, confined (kN·m)", n),
            Column("plain_ductility", "Curvature ductility, unconfined", "0.0"), Column("confined_ductility", "Curvature ductility, confined", "0.0"),
            Column("ended_by", "Confined section ends by", "@")), moments, "Bent in OpenSees at constant axial force, without safety factors. " + basis)][:2 if ranked else 1]


def _states(run):
    """Rows of the material states, saved or worked out from the histories of an unfinished run."""
    rows = _csv(run["data"] / material_states.FILE)
    if rows:
        return rows
    from components.nonlinear_time_history.result_book import DESIGNED

    report = _json(run["data"] / DESIGNED)
    if report is None or run["members"] is None or not len(run["members"].time):
        return []
    return material_states.members(run["members"], report)


def _state_text(run):
    """{solver tag: state in words}. An older run has only the three states of the strain screen."""
    found = {int(r["element"]): material_states.TEXT[r["state"]] for r in run.get("materials") or ()}
    return found or {int(r["element"]): r["state"].replace("_", " ").capitalize() for r in run["states"]}


def _storeys(run):
    limit, columns, count = DRIFT_LIMITS[run["plan"]["limit_state"]], [Column("storey", "Storey", "0")], run["storeys"]
    data = dict(storey=list(range(1, count + 1)), limit=[limit] * count)
    for a in AXES:
        data[f"drift_{a}"] = run["drift"][a]
        data[f"ratio_{a}"] = np.asarray(run["drift"][a]) / limit
        columns += [Column(f"drift_{a}", f"Peak drift {a}", "0.000%")]
    if run.get("edges"):
        for a in AXES:
            data[f"centre_{a}"] = abs(run["centre"][a]).max(axis=1)
            columns.append(Column(f"centre_{a}", f"Drift {a} at the floor centre", "0.000%"))
    if run.get("twist") is not None:
        data["twist_mrad"] = 1000 * abs(run["twist"]).max(axis=1)
        columns.append(Column("twist_mrad", "Peak floor twist (mrad)", "0.000"))
    columns.append(Column("limit", "Drift limit", "0.0%"))
    columns += [Column(f"ratio_{a}", f"Drift {a} / limit", "0.00", f"{{drift_{a}}}/{{limit}}") for a in AXES]
    if run["complete"]:
        for a in AXES:
            data[f"residual_{a}"] = run["residual"][a]
            columns.append(Column(f"residual_{a}", f"Residual drift {a}", "0.000%"))
    for a in AXES:
        data[f"disp_{a}"] = 1000 * abs(run["disp"][a]).max(axis=1)
        data[f"accel_{a}"] = abs(run["accel"][a]).max(axis=1)
    columns += [Column(f"disp_{a}", f"Peak displacement {a} (mm)") for a in AXES]
    columns += [Column(f"accel_{a}", f"Peak acceleration {a} (m/s²)", "0.00") for a in AXES]
    if run["forces"] is not None:
        for action, header in (("VX_kN", "Shear X"), ("VY_kN", "Shear Y"), ("MY_kNm", "Overturning about Y"), ("MX_kNm", "Overturning about X")):
            unit = action.split("_")[1].replace("kNm", "kN·m")
            for g in ("total", *recorders.GROUPS):
                values = np.array([abs(run["forces"][f"S{k + 1}_{g}_{action}"]).max() for k in range(count)])
                if g == "total" or values.any():
                    data[f"{g}_{action}"] = values
                    columns.append(Column(f"{g}_{action}", f"{header}, {g} ({unit})", "#,##0"))
    rows = [{k: (int(v[i]) if k == "storey" else float(v[i])) for k, v in data.items()} for i in range(count)]
    return Table("Storeys", "Peak storey response", tuple(columns), rows,
                 ("Drift is the larger of the two floor edges. " if run.get("edge_drift", True) else
                  "Drift is at the floor centre, because the floor twist or the floor geometry is not saved. ")
                 + "Each group has its own peak time, so the groups do not add up to the total.")


def _kept(time, values):
    """Steps of a shortened time table: every n-th step and the two peaks of every column."""
    step = max(1, math.ceil(len(time) / MOST_ROWS))
    return step, sorted({*range(0, len(time), step), *(int(pick(v)) for v in values for pick in (np.argmax, np.argmin))})


def _storey_history(run):
    """Drift and twist of every storey in time, at the edge with the larger peak."""
    if not run.get("centre"):
        return None
    data, columns = {}, [Column("time_s", "Time (s)", "0.000")]
    for a in AXES:
        for k, centre in enumerate(run["centre"][a]):
            lines = run["edges"][a][k] if run["edges"] else [centre]
            data[f"drift_{a}_{k + 1}"] = max(lines, key=lambda v: abs(v).max())
            columns.append(Column(f"drift_{a}_{k + 1}", f"Storey {k + 1}: drift {a}", "0.000%"))
    for k, twist in enumerate(run["twist"] if run["twist"] is not None else ()):
        data[f"twist_{k + 1}"] = 1000 * twist
        columns.append(Column(f"twist_{k + 1}", f"Storey {k + 1}: twist (mrad)", "0.000"))
    step, kept = _kept(run["time"], data.values())
    return Table("Storey histories", "Storey drift and floor twist in time", tuple(columns),
                 [dict(time_s=float(run["time"][i]), **{k: float(v[i]) for k, v in data.items()}) for i in kept],
                 ("Drift is at the floor edge with the larger peak." if run["edges"] else "Drift is at the floor centre.")
                 + (f" One step in {step} and every peak are listed." if step > 1 else ""))


def _building(run):
    time, data = run["time"], {}
    for a in AXES:
        data[f"roof_{a}"], data[f"shear_{a}"] = 1000 * run["disp"][a][-1], run["shear"][a]
    step, kept = _kept(time, data.values())
    return Table("Building history", "Roof displacement and base shear in time", (
        Column("time_s", "Time (s)", "0.000"), *(Column(f"roof_{a}", f"Roof displacement {a} (mm)", "0.00") for a in AXES),
        *(Column(f"shear_{a}", f"Base shear {a} (kN)", "#,##0") for a in AXES)),
        [dict(time_s=float(time[i]), **{k: float(v[i]) for k, v in data.items()}) for i in kept],
        "Base shear is the sum of the support reactions without gravity." + (f" One step in {step} and every peak are listed. All steps are in the run folder." if step > 1 else ""))


def _frames(run, category):
    title = category.capitalize()
    force = _peaks(run, f"{title}_Peak_Local_Force.out")
    if force is None:
        return None
    tags, names, at, low, high = force
    size = np.maximum(abs(low), abs(high))
    turn = _peaks(run, f"{title}_Peak_Chord_Rotation.out")
    turn = np.zeros(len(tags)) if turn is None else np.maximum(abs(turn[3]), abs(turn[4]))[:, [k for c, k in turn[2].items() if c.startswith("theta")]].max(axis=1)
    longer, saved = {}, _group(run, category)
    if saved and "lengthening_m" in saved[2]:
        longer = dict(zip(saved[1], 1000 * saved[3][:, :, saved[2]["lengthening_m"]].max(axis=0)))
    larger = lambda k, *channels: float(max(size[k, at[c]] for c in channels))
    states, rows = _state_text(run), []
    for k, tag in enumerate(tags):
        row = dict(storey=_storey(run, tag), member=names[k], element=tag, compression_kN=max(0., -float(low[k, at["N_J"]])),
                   tension_kN=max(0., float(high[k, at["N_J"]])), VZ_kN=larger(k, "Vz_I", "Vz_J"), VY_kN=larger(k, "Vy_I", "Vy_J"),
                   T_kNm=larger(k, "T_I", "T_J"), rotation_mrad=1000 * float(turn[k]), state=states.get(tag, ""))
        for end in "IJ":
            row[f"MY_{end}_low_kNm"], row[f"MY_{end}_high_kNm"] = float(low[k, at[f"My_{end}"]]), float(high[k, at[f"My_{end}"]])
        row["MY_kNm"], row["MZ_kNm"] = larger(k, "My_I", "My_J"), larger(k, "Mz_I", "Mz_J")
        if category == "BEAM":
            row["lengthening_mm"] = float(longer[tag]) if tag in longer else None
        rows.append(row)
    columns = [Column("storey", "Storey", "0"), Column("member", "Member", "@"), Column("element", "Element", "0"),
               Column("compression_kN", "Axial compression (kN)"), Column("tension_kN", "Axial tension (kN)")]
    if category == "BEAM":
        columns += [Column("VZ_kN", "Shear, vertical (kN)"), Column("VY_kN", "Shear, sideways (kN)"), Column("T_kNm", "Torsion (kN·m)"),
                    *(Column(f"MY_{e}_{s}_kNm", f"Moment end {e}, {w} (kN·m)") for e in "IJ" for s, w in (("low", "lowest"), ("high", "highest"))),
                    Column("MZ_kNm", "Sideways moment (kN·m)"), Column("rotation_mrad", "Chord rotation (mrad)", "0.00"),
                    Column("lengthening_mm", "Lengthening (mm)", "0.00")]
        note = "One row per beam element. A beam is modelled with several elements, so a member has several rows. Moments are local end forces of the element."
    else:
        columns += [Column("VY_kN", "Shear, local y (kN)"), Column("VZ_kN", "Shear, local z (kN)"), Column("T_kNm", "Torsion (kN·m)"),
                    Column("MY_kNm", "Moment about local y (kN·m)"), Column("MZ_kNm", "Moment about local z (kN·m)"),
                    Column("rotation_mrad", "Chord rotation (mrad)", "0.00")]
        note = "Axial force includes gravity. Peaks of different actions do not happen at the same time. Histories holds them together in time."
    columns.append(Column("state", "Material state", "@"))
    return Table(CATEGORIES[category], f"Peak forces of every {category.lower()}", tuple(columns), rows, note)


def _walls(run):
    saved = _group(run, "WALL")
    if saved is None:
        return None
    names, tags, at, data = saved
    low, high, states, rows = data.min(axis=0), data.max(axis=0), _state_text(run), []
    edges = [at["first_vertical_strain"], at["last_vertical_strain"]]
    stress = [at[c] for c in ("first_vertical_stress", "last_vertical_stress") if c in at]
    for k, tag in enumerate(tags):
        rows.append(dict(storey=_storey(run, tag), member=names[k], element=tag, tension=1000 * max(0., float(high[k, edges].max())),
                         compression=1000 * max(0., -float(low[k, edges].min())),
                         stress_compression=-float(low[k, stress].min()) / 1000 if stress else None,
                         stress_tension=float(high[k, stress].max()) / 1000 if stress else None,
                         curvature=1000 * float(max(-low[k, at["curvature"]], high[k, at["curvature"]])),
                         shear=1000 * float(max(-low[k, at["shear_deformation"]], high[k, at["shear_deformation"]])), state=states.get(tag, "")))
    return Table("Walls", "Peak strains of every wall element", (
        Column("storey", "Storey", "0"), Column("member", "Wall shell", "@"), Column("element", "Element", "0"),
        Column("tension", "Vertical tension strain (‰)", "0.000"), Column("compression", "Vertical compression strain (‰)", "0.000"),
        Column("stress_compression", "Edge panel compression (MPa)", "0.00"), Column("stress_tension", "Edge panel tension (MPa)", "0.00"),
        Column("curvature", "Curvature (1/km)", "0.000"), Column("shear", "Shear deformation (‰)", "0.000"), Column("state", "Material state", "@")), rows,
        "Strain and stress are of the first and the last panel of each element. The stress is the panel stress of concrete and bars together.")


def _plated(run):
    return (any(r.get("plate_mm") for r in run.get("pier_checks", ())) or
            any(r.get("decides") == "plate" for r in run.get("aci_checks") or ()) or
            any("V_PLATE_kN" in g["channels"] for g in getattr(run.get("members"), "index", {}).get("groups", ())))


def _piers(run):
    checks = {r["pier"]: r for r in run["pier_checks"]}
    plated = _plated(run)
    exact = {"peak_cut_m": "Cut z (m)", "peak_s": "Window time (s)", "signed_total_kN": "Total V (kN)",
             "signed_plate_kN": "Plate V (kN)", "signed_rc_kN": "RC V (kN)", "signed_link_kN": "Jamb V (kN)",
             "net_rc_mm": "Net RC (mm)", "rc_peak_abs_kN": "Independent RC peak (kN)",
             "rc_peak_stress_MPa": "RC peak on net leaves (MPa)", "rc_reference_MPa": "RC reference (MPa)"}
    if not any(r.get("signed_total_kN") not in (None, "") for r in checks.values()):
        exact = {}
    saved, peak = _group(run, "PIER"), {}
    if saved:
        names, _, at, data = saved
        for name, low, high in zip(names, data.min(axis=0), data.max(axis=0)):
            row = peak.setdefault(name.split("@")[0], defaultdict(float))
            size = np.maximum(abs(low), abs(high))
            for key, value in dict(compression_kN=high[at["N_kN"]], tension_kN=-low[at["N_kN"]], history_shear=size[at["V_kN"]],
                                   **{c: size[at[c]] for c in ("M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm") if c in at}).items():
                row[key] = max(row[key], float(value))
    if not checks and not peak:
        return None
    base, rows = np.array(run["index"]["storey_base_z_m"]) if run["index"] else np.zeros(1), []
    for name in checks or peak:
        check, forces = checks.get(name, {}), peak.get(name, {})
        z = _number(check.get("z_min_m"))
        z = float(name.split("_Z")[1].split("-")[0]) if z is None else z
        rows.append(dict(storey=int(np.searchsorted(base, z + 1e-3)), pier=name, length_mm=_number(check.get("length_mm")),
                         thickness_mm=_number(check.get("thickness_mm")), shear_kN=_number(check.get("shear_kN")) or forces.get("history_shear"),
                         **{k: forces.get(k) for k in ("compression_kN", "tension_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm")},
                         stress=_number(check.get("stress_MPa")), limit=_number(check.get("stress_limit_MPa")), ratio=_number(check.get("stress_ratio")),
                         needed=_number(check.get("steel_needed_mm2")), provided=_number(check.get("steel_provided_mm2")),
                         **{k: _number(check.get(k)) for k in exact},
                         screen=str(check.get("screen", "")).replace("_", " ").capitalize()))
    return Table("Wall piers", "Peak section forces of every wall pier", (
        Column("storey", "Storey", "0"), Column("pier", "Pier", "@"), Column("length_mm", "Length (mm)", "#,##0"),
        Column("thickness_mm", "Thickness (mm)", "#,##0"), Column("compression_kN", "Axial compression (kN)", "#,##0"),
        Column("tension_kN", "Axial tension (kN)", "#,##0"), Column("shear_kN", "In-plane shear (kN)", "#,##0"),
        Column("M_kNm", "In-plane moment (kN·m)", "#,##0"), Column("V_OUT_kN", "Out-of-plane shear (kN)", "#,##0"),
        Column("M_OUT_kNm", "Out-of-plane moment (kN·m)", "#,##0"), Column("T_kNm", "Torsion (kN·m)", "#,##0"),
        Column("stress", "Shear stress (MPa)", "0.00"), Column("limit", "Stress limit (MPa)", "0.00"),
        Column("ratio", "Shear stress / limit", "0.00", "{stress}/{limit}"), Column("needed", "Horizontal steel needed (mm²)", "#,##0"),
        Column("provided", "Horizontal steel provided (mm²)", "#,##0"), Column("screen", "Gross RC reference" if plated else "Shear screen", "@"),
        *(Column(k, name, "0.00000" if k == "peak_s" else "0.00") for k, name in exact.items())), rows,
        ("Stress and steel area compare total shear against a hypothetical gross RC wall. Composite acceptance remains open. " if plated else "")
        + ("Signed forces use the same cut and step at peak absolute total shear. The separate RC maximum can occur at a different cut and time. " if exact else "")
        + "Pier names give direction, elevation and span in metres. Axial force includes gravity.")


def _planes(run):
    """Shear of each whole wall on the planes through its openings. [REF NBC105-2025 Annex A §5.6(1), printed p. 79]"""
    if not run["plane_checks"]:
        return None
    base = np.array(run["index"]["storey_base_z_m"])
    rows = [dict(storey=int(np.searchsorted(base, float(r["z_min_m"]) + 1e-3)), plane=r["plane"], piers=int(r["piers"]), area=_number(r["net_area_m2"]),
                 shear_kN=_number(r["shear_kN"]), time=_number(r["peak_shear_time_s"]), stress=_number(r["stress_MPa"]), limit=_number(r["stress_limit_MPa"]),
                 ratio=_number(r["stress_ratio"]), screen=str(r["screen"]).replace("_", " ").capitalize()) for r in run["plane_checks"]]
    return Table("Wall planes", "Shear of each whole wall on the planes through its openings", (
        Column("storey", "Storey", "0"), Column("plane", "Wall", "@"), Column("piers", "Piers", "0"), Column("area", "Net area (m²)", "0.00"),
        Column("shear_kN", "Shear of all piers together (kN)", "#,##0"), Column("time", "Time (s)", "0.00"), Column("stress", "Shear stress (MPa)", "0.00"),
        Column("limit", "Stress limit (MPa)", "0.00"), Column("ratio", "Shear stress / limit", "0.00", "{stress}/{limit}"), Column("screen", "Shear screen", "@")), rows,
        "NBC 105:2025 Annex A §5.6(1), p. 79, asks for the shear strength on the horizontal planes through the openings. The shear is the sum of the piers "
        "at one instant. The Wall piers table grades each pier by itself."
        + (" The stress ratio uses a hypothetical gross RC section under total shear." if _plated(run) else ""))


def _aci(run):
    """Wall shear by ACI 318-25 Appendix A. [REF ACI 318-25 §A.11.3.2.1, p. 630; docs/source/components/nonlinear_time_history/report_tables.py.md]"""
    rows = [dict(scope=aci_wall_shear.SCOPES[r["scope"]], storey=int(r["storey"]), member=r["member"], stress=_number(r["stress_MPa"]), limit=_number(r["limit_MPa"]),
                 use=_number(r["use"]), decides=str(r["decides"]).capitalize()) for r in run.get("aci_checks") or ()]
    if not rows:
        return None
    return Table("Wall shear ACI", "Wall shear against ACI 318-25 Appendix A", (
        Column("scope", "Checked together", "@"), Column("storey", "Storey", "0"), Column("member", "Wall or pier", "@"), Column("stress", "Shear stress on the net area (MPa)", "0.00"),
        Column("limit", "Allowed mean of the records (MPa)", "0.00"), Column("use", "Stress / allowed", "0.00", "{stress}/{limit}"), Column("decides", "Strength set by", "@")), rows,
        aci_wall_shear.RULE + ". Allowed stress = 0.75 × 0.9 Vne / 1.3 with Vne = 1.5 (0.166 √f'ce + ρ fy) in MPa, at most 1.00 √f'c for all walls of a direction and "
        "1.25 √f'c for one pier. The plate project screen uses 0.9 × 0.6 Fy × plate / wall thickness / 1.3 against total demand. "
        "ANSI/AISC 341-22 H6 applicability, stability and force transfer need separate verification. One window gives no design verdict.")


def _coupling(run):
    checks = {r["beam"]: r for r in run["beam_checks"]}
    if not checks:
        return None
    saved, rows, slips = _group(run, "COUPLING BEAM"), [], run["beams"] or {}
    actions, lengths = {}, {}
    if saved:
        names, _, at, data = saved
        lengths = dict(zip(names, next(g for g in run["members"].index["groups"] if g["category"] == "COUPLING BEAM")["length_m"]))
        for k, name in enumerate(names):
            one = {c: np.array(data[:, k, i], dtype=float) for c, i in at.items()}
            half = one["V_kN"] * lengths[name] / 2
            actions[name] = {c: float(abs(v).max()) for c, v in one.items()} | dict(
                end=float(np.maximum(abs(one["M_kNm"] + half), abs(one["M_kNm"] - half)).max()))
    for name, check in checks.items():
        one, slip = actions.get(name, {}), slips.get(f"L{name}_slip_m")
        turn, plateau, loss = (_number(check[k]) for k in ("hinge_rotation_rad", "plateau_rad", "strength_loss_rad"))
        state = ("Elastic" if check["screen"] == "NOT_YIELDED" else "Strength lost" if loss and turn > loss else
                 "Losing strength" if plateau and turn > plateau else "Yielded")
        rows.append(dict(storey=int(check["storey"].lower().replace("story", "")), beam=name, bay=check["bay"], length_m=lengths.get(name),
                         shear_kN=_number(check["shear_kN"]), capacity_kN=_number(check["capacity_kN"]), ratio=_number(check["shear_ratio"]),
                         N_kN=one.get("N_kN"), V_OUT_kN=one.get("V_OUT_kN"), T_kNm=one.get("T_kNm"), M_OUT_kNm=one.get("M_OUT_kNm"), end_moment_kNm=one.get("end"),
                         slip_mm=1000 * float(abs(slip).max()) if slip is not None else None, rotation_mrad=1000 * turn, plateau_mrad=1000 * plateau,
                         state=state))
    return Table("Coupling beams", "Peak forces and rotation of every coupling beam", (
        Column("storey", "Storey", "0"), Column("beam", "Beam", "@"), Column("bay", "Bay", "@"), Column("length_m", "Clear length (m)", "0.00"),
        Column("shear_kN", "Shear (kN)", "#,##0"), Column("capacity_kN", "Shear capacity (kN)", "#,##0"),
        Column("ratio", "Shear / capacity", "0.00", "{shear_kN}/{capacity_kN}"), Column("N_kN", "Axial force (kN)"),
        Column("V_OUT_kN", "Sideways shear (kN)"), Column("T_kNm", "Torsion (kN·m)"), Column("end_moment_kNm", "End moment (kN·m)", "#,##0"),
        Column("M_OUT_kNm", "Sideways moment (kN·m)"),
        Column("slip_mm", "Mid-span slip (mm)", "0.00"), Column("rotation_mrad", "Hinge rotation (mrad)", "0.00"),
        Column("plateau_mrad", "Strength loss starts (mrad)", "0.0"), Column("state", "State", "@")), rows,
        "The hinge stands at mid-span. The end moment is the mid-span moment plus or minus shear times half the length, at the same time.")


def _openings(run, coupling):
    """Forces of the two piers and the strain at the two jambs beside every wall opening."""
    model, piers = run["payload"], {r["pier"]: r for r in (run["pier_table"].rows if run["pier_table"] else ())}
    if model is None or not piers:
        return None
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout

    xyz = lambda n: np.array(model["nodes"][str(n)])
    layout = node_derived_pier_layout(model, run["model_sha256"])
    saved, base = _group(run, "WALL"), np.array(run["index"]["storey_base_z_m"])
    strain = {}
    if saved:
        names, _, at, data = saved
        ends = [at["first_vertical_strain"], at["last_vertical_strain"]]
        strain = {n: (float(hi[ends].max()), float(lo[ends].min())) for n, lo, hi in zip(names, data.min(axis=0), data.max(axis=0))}
    places = {}
    for f in model["frames"]:
        places.setdefault(str(f["object"]), []).append((xyz(f["nodes"][0]) + xyz(f["nodes"][1])) / 2)
    beams = [(np.mean(places[r["beam"]], axis=0), r) for r in (coupling.rows if coupling else ()) if r["beam"] in places]
    rows = []
    for opening in layout["openings"]:
        line, _, gap = opening["id"].split("_")
        along, across = (0, 1) if line[0] == "X" else (1, 0)
        header = np.array([xyz(n) for i in opening["header_shell_indices"] for n in model["shells"][i]["nodes"]])
        sides = header[:, along].min(), header[:, along].max()
        level, head, top = header[0, across], header[:, 2].min(), header[:, 2].max()
        storey = int(np.searchsorted(base, head + 1e-3))
        row = dict(storey=storey, opening=opening["id"], width_m=opening["width_m"], height_m=float(head - base[storey - 1]))
        for side, jamb, end in (("left", sides[0], "end_xy_m"), ("right", sides[1], "start_xy_m")):
            for p in layout["piers"]:
                if p["id"][0] != line[0] or p["id"] not in piers or not p["z_min_m"] - 1e-6 <= base[storey - 1] < p["z_max_m"] - 1e-6:
                    continue
                if abs(p[end][along] - jamb) > 1e-3 or abs(p[end][across] - level) > 1e-3:
                    continue
                found = piers[p["id"]]
                row.update({f"{side}_{k}": found[k] for k in ("compression_kN", "tension_kN", "shear_kN", "M_kNm")})
                near = [strain[str(i)] for i in p["source_shell_indices"] if str(i) in strain
                        and np.abs(np.array([xyz(n)[along] for n in model["shells"][i]["nodes"]]) - jamb).min() < 1e-3]
                if near:
                    row[f"{side}_strain_tension"], row[f"{side}_strain_compression"] = 1000 * max(v[0] for v in near), -1000 * min(v[1] for v in near)
        for place, beam in beams:
            if sides[0] - 1e-3 <= place[along] <= sides[1] + 1e-3 and abs(place[across] - level) < 1e-3 and head - 1e-3 <= place[2] <= top + 1e-3:
                row.update(beam=beam["beam"], beam_shear=beam["shear_kN"], beam_moment=beam["end_moment_kNm"], beam_state=beam["state"])
        rows.append(row)
    side = lambda s: (Column(f"{s}_compression_kN", f"{s.capitalize()} pier compression (kN)", "#,##0"), Column(f"{s}_tension_kN", f"{s.capitalize()} pier tension (kN)", "#,##0"),
                      Column(f"{s}_shear_kN", f"{s.capitalize()} pier shear (kN)", "#,##0"), Column(f"{s}_M_kNm", f"{s.capitalize()} pier moment (kN·m)", "#,##0"),
                      Column(f"{s}_strain_tension", f"{s.capitalize()} jamb tension strain (‰)", "0.000"),
                      Column(f"{s}_strain_compression", f"{s.capitalize()} jamb compression strain (‰)", "0.000"))
    return Table("Openings", "Forces and strains around every wall opening", (
        Column("storey", "Storey", "0"), Column("opening", "Opening", "@"), Column("width_m", "Width (m)", "0.00"), Column("height_m", "Height (m)", "0.00"),
        *side("left"), *side("right"), Column("beam", "Coupling beam", "@"), Column("beam_shear", "Beam shear (kN)", "#,##0"),
        Column("beam_moment", "Beam end moment (kN·m)", "#,##0"), Column("beam_state", "Beam state", "@")), rows,
        "Left is the side with the smaller coordinate. Jamb strain is the largest vertical strain of the wall elements that touch the opening edge.")


def _braces(run):
    limits, history = _json(run["data"] / BRACES), run["braces"]
    if history is None:
        return None
    if limits is None:
        # Braces of the elastic tower are ordinary members without a strength.
        limits = dict(braces=[dict(source=s, tag=t) for r in (run["index"] or {}).get("native", ()) if r["file"].startswith("Brace_") for s, t in zip(r["source"], r["tags"])])
    bases = {b.get("chs_basis") for b in limits["braces"]}
    workpoint = bool(bases - {None})
    if workpoint:
        from components.nbc105.reinforcement_design import CHS_BASIS
        if bases != {CHS_BASIS}:
            raise ValueError("Mixed or unrecognised CHS bases in Buckling_Braces.json.")
    rows, seen = [], set()
    for brace in limits["braces"]:
        force, longer = history.get(f"B{brace['source']}_N_kN"), history.get(f"B{brace['source']}_extension_m")
        if force is None or brace["tag"] in seen:
            continue
        seen.add(brace["tag"])
        tension, compression = max(0., float(force.max())), max(0., -float(force.min()))
        longer = longer[np.isfinite(longer)]
        ends = dict(longer_mm=1000 * float(longer.max()), shorter_mm=-1000 * float(longer.min())) if len(longer) else dict(longer_mm=None, shorter_mm=None)
        if "buckling_kN" not in brace:
            rows.append(dict(storey=_storey(run, brace["tag"]), brace=str(brace["source"]), element=brace["tag"], tension_kN=tension, compression_kN=compression, state="", **ends,
                             **dict.fromkeys(("length_m", "slenderness", "yield_kN", "tension_ratio", "buckling_kN", "compression_ratio"))))
            continue
        buckled, pulled = compression >= NEAR * brace["buckling_kN"], tension >= NEAR * brace["yield_kN"]
        rows.append(dict(storey=_storey(run, brace["tag"]), brace=str(brace["source"]), element=brace["tag"], length_m=brace["length_m"],
                         slenderness=brace["slenderness"], tension_kN=tension, yield_kN=brace["yield_kN"], tension_ratio=tension / brace["yield_kN"],
                         compression_kN=compression, buckling_kN=brace["buckling_kN"], compression_ratio=compression / brace["buckling_kN"],
                         **ends, state=("At the buckling load and tension yield" if buckled and pulled else "At the buckling load" if buckled else
                                "At tension yield" if pulled else "Below both strengths")))
        if workpoint:
            rows[-1].update(state="Near both references" if buckled and pulled else "Near compression reference" if buckled else
                            "Near tension reference" if pulled else "Below references",
                            **{key: brace[key] for key in ("chs_basis", "E_MPa", "design_tension_kN", "design_compression_kN")})
    extra = (Column("chs_basis", "Basis", "@"), Column("E_MPa", "E (MPa)", "#,##0"),
             Column("design_tension_kN", "Design T (kN)", "#,##0"), Column("design_compression_kN", "Design C (kN)", "#,##0")) if workpoint else ()
    note = (f"NLTHA force ratios use nominal references at pin centres. Near means ≥ {NEAR:.0%}. "
            "Design T and C use IS 800 curve b for compression and a 1.10 resistance divisor. Check cyclic deformation separately."
            if workpoint else f"Near means ≥ {NEAR:.0%} of the reference. This table reports axial forces. "
            "End releases allow rotation. A bowed fibre brace can develop internal bending.")
    return Table("Braces", "Peak force of every steel brace", (
        Column("storey", "Storey", "0"), Column("brace", "Brace", "@"), Column("element", "Element", "0"), Column("length_m", "Length (m)", "0.00"),
        Column("slenderness", "Slenderness"), Column("tension_kN", "Tension (kN)", "#,##0"), Column("yield_kN", "Yield strength (kN)", "#,##0"),
        Column("tension_ratio", "Tension / yield", "0.00", "{tension_kN}/{yield_kN}"), Column("compression_kN", "Compression (kN)", "#,##0"),
        Column("buckling_kN", "Nominal C (kN)" if workpoint else "Buckling strength (kN)", "#,##0"),
        Column("compression_ratio", "Compression / nominal C" if workpoint else "Compression / buckling", "0.00", "{compression_kN}/{buckling_kN}"),
        Column("longer_mm", "Largest extension (mm)", "0.00"), Column("shorter_mm", "Largest shortening (mm)", "0.00"),
        Column("state", "State", "@"), *extra), rows, note) if rows else None


def _dampers(run):
    if not run["dampers"]:
        return None
    from components.nonlinear_time_history.result_book import _work

    known = {str(d["tag"]): d for d in run["devices"]}
    rows = []
    for tag, time, stroke, force in run["dampers"]:
        device = known.get(str(tag), {})
        rule, speed = device.get("parameters", {}), float(run["damper_speed"].get(str(tag), abs(np.gradient(stroke, time)).max() if len(time) > 1 else 0.))
        cd, alpha = rule.get("Cd"), rule.get("alpha")
        peak = float(abs(force).max())
        rows.append(dict(storey=device.get("storey"), tag=int(tag), frame=str(device.get("source_frame", "")), axis=device.get("axis", ""), bay=device.get("bay", ""),
                         Cd=cd, alpha=alpha, force_kN=peak, stroke_mm=1000 * float(abs(stroke).max()), arm_mm=1000 * peak / rule["K"] if rule.get("K") else None, velocity_m_s=speed,
                         law_kN=cd * speed ** alpha if cd else None, energy_kJ=float(_work(time, [(time, stroke, force)])[-1])))
    return Table("Dampers", "Peak response of every fluid viscous damper", (
        Column("storey", "Storey", "0"), Column("tag", "Damper", "0"), Column("frame", "Source frame", "@"), Column("axis", "Direction", "@"), Column("bay", "Bay", "@"),
        Column("Cd", "Cd (kN·(s/m)^α)", "#,##0"), Column("alpha", "α", "0.00"), Column("force_kN", "Force (kN)", "#,##0"), Column("stroke_mm", "Displacement (mm)", "0.0"),
        Column("arm_mm", "Stiff arm alone (mm)", "0.0"), Column("velocity_m_s", "Velocity (m/s)", "0.000"), Column("law_kN", "Cd·v^α (kN)", "#,##0", "{Cd}*{velocity_m_s}^{alpha}"),
        Column("energy_kJ", "Energy taken (kJ)", "#,##0")), rows,
        "The damper has a stiff arm in series, so its force can be a little below Cd·v^α of the total velocity. The arm takes the largest force divided by its stiffness as movement. "
        "This part of the displacement takes no energy.")


def _slabs(run):
    peak = _peaks(run, "Slab_Peak_Force_Per_Metre.out")
    if peak is None:
        return None
    tags, _, at, low, high = peak
    if any(str(tag) not in run["index"]["storey_of"] for tag in tags):
        return None                                     # saved before the recorder gave slabs a storey
    size, worst = np.maximum(abs(low), abs(high)), {}
    for k, tag in enumerate(tags):
        now = [max(size[k, at[f"{q}_{p}"]] for p in range(1, 5)) for q in recorders.SLAB]
        worst[_storey(run, tag)] = np.maximum(worst.get(_storey(run, tag), 0.), now)
    label = dict(n="Membrane force", m="Bending moment", q="Shear force")
    return Table("Slabs", "Largest slab force per metre at every floor", (
        Column("storey", "Storey", "0"), *(Column(q, f"{label[q[0]]} {q.split('_')[0]} ({'kN·m/m' if 'kNm' in q else 'kN/m'})", "0.0") for q in recorders.SLAB)),
        [dict(storey=s, **dict(zip(recorders.SLAB, map(float, v)))) for s, v in sorted(worst.items())],
        "The floor slabs are elastic shells with reduced stiffness. Values are the largest of all integration points of the floor.")


def _material_tables(run):
    rows, limits = run["materials"], {}
    if not rows:
        return []
    from components.nonlinear_time_history.result_book import DESIGNED

    report = _json(run["data"] / DESIGNED) or {}
    layouts = {r.get("section_tag"): r for r in report.get("layouts", ())}
    base = run["index"]["frame_tag_base"]
    stress = defaultdict(dict)
    for native in run["index"]["native"]:
        for title, key in (("Cover", "cover"), ("Core", "core"), ("Bar", "steel")):
            if f"_Peak_{title}_" in native["file"] and (peak := _peaks(run, native["file"])):
                at = next(k for c, k in peak[2].items() if "stress" in c)
                for tag, lo, hi in zip(peak[0], peak[3][:, at], peak[4][:, at]):
                    value = max(-lo, hi) if key == "steel" else max(0., -lo)
                    stress[tag][key] = max(stress[tag].get(key, 0.), float(value) / 1000)
    for tag, section in report.get("frame_section", {}).items():
        limits[int(tag) + base] = layouts.get(section, {})
    whole = []
    for r in rows:
        tag = int(r["element"])
        section, now = limits.get(tag, {}), stress.get(tag, {})
        whole.append(dict(category=CATEGORIES[r["category"]], storey=_storey(run, tag), member=r["member"], element=tag,
                          **{f"{m}_compression": _scaled(r[f"{m}_compression_strain"]) for m in ("cover", "core", "steel")},
                          steel_tension=_scaled(r["steel_tension_strain"]), cover_stress_MPa=now.get("cover"), cover_strength=section.get("fco_MPa"),
                          core_stress_MPa=now.get("core"), core_strength=section.get("fcc_MPa"), steel_stress_MPa=now.get("steel"),
                          steel_strength=report.get("steel_fy_MPa") if section else None,
                          **{e: _number(r[f"{e}_s"]) for e in material_states.EVENTS}, state=material_states.TEXT[r["state"]], key=r["state"]))
    states = [material_states.ELASTIC, *material_states.EVENTS]
    count = defaultdict(Counter)
    for r in whole:
        count[r["storey"], r["category"]][r["key"]] += 1
    counted = [dict(storey=s, category=c, members=sum(n.values()), **{k: n[k] for k in states}) for (s, c), n in sorted(count.items())]
    time = run["members"].time if run["members"] is not None and len(run["members"].time) else run["time"]
    time = time[::max(1, math.ceil(len(time) / 400))]
    groups = {c: [r for r in rows if r["category"] == c] for c in CATEGORIES}
    curves = {f"{c}_{e}": 100 * np.searchsorted(np.sort([t for r in some if (t := _number(r[f"{e}_s"])) is not None]), time + 1e-6, "right") / len(some)
              for c, some in groups.items() if some for e in material_states.EVENTS}
    timeline = [dict(time_s=float(t), **{k: float(v[i]) for k, v in curves.items()}) for i, t in enumerate(time)]
    first = "First time of "
    return [
        Table("Material state count", "Members in each material state by storey", (
            Column("storey", "Storey", "0"), Column("category", "Members", "@"), Column("members", "Number", "0", "SUM({%s}:{%s})" % (states[0], states[-1])),
            *(Column(k, material_states.TEXT[k], "0") for k in states)), counted,
            "Each member is counted once, in the furthest state it reached at either end. The order runs from the elastic state to the crushed core."),
        Table("State timeline", "Share of the members that have reached each state", (
            Column("time_s", "Time (s)", "0.00"), *(Column(f"{c}_{e}", f"{CATEGORIES[c]}: {material_states.TEXT[e].lower()} (%)") for c, some in groups.items() if some
                                                     for e in material_states.EVENTS)), timeline),
        Table("Material states", "Unconfined cover, confined core and steel of every member", (
            Column("category", "Members", "@"), Column("storey", "Storey", "0"), Column("member", "Member", "@"), Column("element", "Element", "0"),
            Column("cover_compression", "Cover compression strain (‰)", "0.000"), Column("cover_stress_MPa", "Cover stress (MPa)"), Column("cover_strength", "Unconfined strength (MPa)"),
            Column("core_compression", "Core compression strain (‰)", "0.000"), Column("core_stress_MPa", "Core stress (MPa)"), Column("core_strength", "Confined strength (MPa)"),
            Column("steel_tension", "Steel tension strain (‰)", "0.000"), Column("steel_compression", "Steel compression strain (‰)", "0.000"),
            Column("steel_stress_MPa", "Steel stress (MPa)"), Column("steel_strength", "Yield strength (MPa)"),
            *(Column(e, f"{first}'{material_states.TEXT[e].lower()}' (s)", "0.00") for e in material_states.EVENTS), Column("state", "Furthest state", "@")), whole,
            "Strains are of the outermost fibre of each material. A wall panel has one strain for concrete and bars. The plain concrete of a wall web is listed under cover and the confined concrete of a pier end under core.")]


def _scaled(value):
    value = _number(value)
    return None if value is None else 1000 * abs(value)


def critical(run):
    """The member of each kind that the histories and the loops follow: {kind: (group, member position, name, storey, reason)}.

    [REF docs/source/components/nonlinear_time_history/report_tables.py.md]
    """
    chosen = {}
    bending = ("MY_I", "MY_J")
    for kind, category, channels, reason in (
            ("beam", "BEAM", ("theta_y_I", "theta_y_J"), "widest rotation range"), ("column", "COLUMN", ("theta_y_I", "theta_y_J", "theta_z_I", "theta_z_J"), "widest rotation range"),
            ("wall", "WALL", ("first_vertical_strain", "last_vertical_strain"), "widest strain range"), ("pier", "PIER", ("M_kNm",), "widest moment range"),
            ("coupling", "COUPLING BEAM", ("slip_m",), "widest slip range")):
        saved = _group(run, category)
        if saved is None:
            continue
        names, tags, at, data = saved
        places = [at[c] for c in channels if c in at]
        if not places and set(bending) <= set(at):      # the elastic tower saves no rotations
            places, reason = [at[c] for c in bending], "widest moment range"
        if not places:
            continue
        swing = np.ptp(np.array(data[:, :, places]), axis=0).max(axis=1)
        k = int(swing.argmax())
        chosen[kind] = category, k, names[k], _storey(run, tags[k]) if str(tags[k]) in run["index"]["storey_of"] else None, reason
    return chosen


def _histories(run):
    chosen = critical(run)
    if not chosen:
        return None
    time = np.array(run["members"].time, dtype=float)
    step = max(1, math.ceil(len(time) / MOST_ROWS))
    data, columns, notes = dict(time_s=time), [Column("time_s", "Time (s)", "0.00")], []
    label = dict(beam="Beam", column="Column", wall="Wall element", pier="Pier", coupling="Coupling beam")
    unit = lambda c: ("(kN·m)" if c.startswith(("M", "T")) else "(kN)" if c.startswith(("N", "V")) else "(rad)" if c.startswith("theta") else "(1/m)" if c.startswith(("K", "curv")) else
                      "(m)" if c.endswith("_m") else "(kN/m²)" if "stress" in c else "")
    for kind, (category, k, name, storey, reason) in chosen.items():
        _, _, at, group = _group(run, category)
        notes.append(f"{label[kind]} {name}" + (f" of storey {storey}" if storey else "") + f" has the {reason}.")
        for channel, i in at.items():
            data[f"{kind}_{channel}"] = np.array(group[:, k, i], dtype=float)
            text = channel.removesuffix("_kNm").removesuffix("_kN").removesuffix("_m").replace("_", " ").replace("theta", "rotation")
            columns.append(Column(f"{kind}_{channel}", f"{label[kind]} {name}: {text} {unit(channel)}".strip(), "0.00000" if unit(channel) in ("", "(rad)", "(1/m)", "(m)") else "0.0"))
    if run["braces"]:
        name = max((n for n in run["braces"] if n.endswith("_N_kN")), key=lambda n: abs(run["braces"][n]).max())[1:-5]
        notes.append(f"Brace {name} has the largest force.")
        for q, header, style in (("N_kN", "axial force (kN)", "0.0"), ("extension_m", "extension (m)", "0.00000")):
            if not np.isfinite(run["braces"][f"B{name}_{q}"]).all():
                continue
            data[f"brace_{q.split('_')[0]}"] = np.interp(time, run["braces"]["time_s"], run["braces"][f"B{name}_{q}"])
            columns.append(Column(f"brace_{q.split('_')[0]}", f"Brace {name}: {header}", style))
    if run["dampers"]:
        tag, when, stroke, force = max(run["dampers"], key=lambda d: abs(d[3]).max())
        notes.append(f"Damper {tag} has the largest force.")
        for key, header, values, style in (("force", "force (kN)", force, "0.0"), ("stroke", "displacement (m)", stroke, "0.00000")):
            data[f"damper_{key}"] = np.interp(time, when, values)
            columns.append(Column(f"damper_{key}", f"Damper {tag}: {header}", style))
    rows = [{k: float(v[i]) for k, v in data.items()} for i in range(0, len(time), step)]
    return Table("Histories", "All actions of the critical members together in time", tuple(columns), rows, " ".join(notes) + " Every other member is in Member_History.f32.")


def _energy(run):
    e = run["energy"]
    if e is None:
        return None
    from components.nonlinear_time_history.result_book import ENERGY

    kept = [(k, label) for k, label in ENERGY if k in e]
    step = max(1, math.ceil(len(e["time_s"]) / 1000))
    # Every step uses the measure of the check. The recorder's own relative_error divides by the input so far, which is almost zero at first.
    peak = float(abs(e["input_kJ"]).max()) or 1.0
    rows = [dict(time_s=float(e["time_s"][i]), **{k: float(e[k][i]) for k, _ in kept}, error=float(abs(e["error_kJ"][i])) / peak) for i in range(0, len(e["time_s"]), step)]
    return Table("Energy", "Energy balance", (Column("time_s", "Time (s)", "0.00"), *(Column(k, f"{label} (kJ)", "#,##0") for k, label in kept),
                                              Column("error", "Balance error / peak input", "0.000%")), rows)


def _run_time(run):
    """Steps, iterations and computer time in each part of the record."""
    from components.nonlinear_time_history import step_performance

    rows = step_performance.summary(run["data"])
    if not rows:
        return None
    return Table("Run time", "Steps, iterations and computer time", (
        Column("from_s", "From (s)", "0.0"), Column("to_s", "To (s)", "0.00"), Column("steps", "Accepted steps", "#,##0"),
        Column("mean_iterations", "Iterations per step", "0.0"), Column("most_iterations", "Most iterations", "0"), Column("smallest_dt_s", "Smallest step (s)", "0.0000"),
        Column("solver_s_per_step", "Solving per step (s)", "0.00"), Column("recording_s_per_step", "Recording per step (s)", "0.00"),
        Column("hours", "Hours", "0.00"), Column("share_of_time_percent", "Share of the time (%)", "0.0")), rows,
        "Solving includes the rejected attempts. The computer load of other programs also changes these times.")


def _yielding(run):
    """How many members of each type pass yield, and the state of the building when the first one does."""
    from components.nonlinear_time_history import result_book

    rows, found = [], result_book.first_yield(run)
    for category, title in result_book.YIELD_ORDER:
        if category not in found:
            continue
        total, when = found[category]
        row = dict(members=title, total=total, yielded=len(when), share=len(when) / total, first_s=float(when[0]) if len(when) else None,
                   half_s=float(when[(len(when) - 1) // 2]) if len(when) else None)
        for a in AXES:
            k = result_book.at_time(run, when[0]) if len(when) else None
            row.update({f"roof_{a}_mm": None if k is None else 1000 * float(run["disp"][a][-1][k]), f"shear_{a}_MN": None if k is None else float(run["shear"][a][k]) / 1000})
        rows.append(row)
    if not rows:
        return None
    return Table("Yielding", "Members past yield, and the building when the first one yields", (
        Column("members", "Members", "@"), Column("total", "Number", "#,##0"), Column("yielded", "Past yield", "#,##0"), Column("share", "Share", "0.0%", "{yielded}/{total}"),
        Column("first_s", "First at (s)", "0.00"), Column("half_s", "Half of them by (s)", "0.00"),
        *(c for a in AXES for c in (Column(f"roof_{a}_mm", f"Roof {a} then (mm)", "0"), Column(f"shear_{a}_MN", f"Base shear {a} then (MN)", "0.0")))), rows,
        "Beams and columns: the bars pass their yield strain. The run looks at the bars about every 0.5 s, so the time can be that much late. Walls: the vertical strain at an edge of an element passes it. "
        "Coupling beams: the shear reaches the hinge strength. Steel braces: the force reaches yield or the buckling load.")


def _checks(run, tables):
    plan, result, rows = run["plan"], run["result"], []

    def add(check, value, limit, style, good="OK", bad="ABOVE LIMIT", reference="", fixed=None):
        verdict = fixed if fixed else "" if value is None else good if value <= limit else bad
        rows.append(dict(check=check, value=value, limit=limit, result=verdict, reference=reference, style=style, good=good, bad=bad, fixed=bool(fixed)))

    record = max((float(r.get("duration", 0.)) for r in run["records"]), default=0.) or None
    done = float(run["time"][-1])
    add("Full record reached", done, record, "0.00", reference="Length of the ground motion in seconds", fixed="OK" if run["complete"] else "PART OF THE RECORD")
    balance = _number((result.get("energy_balance") or {}).get("max_relative_error"))
    if balance is None and run["energy"] is not None and abs(run["energy"]["input_kJ"]).max() > 0:
        # The same measure as energy_balance.energy_balance_check: the largest error over the peak input energy.
        balance = float(abs(run["energy"]["error_kJ"]).max() / abs(run["energy"]["input_kJ"]).max())
    if balance is not None:
        add("Largest energy balance error", balance, 0.05, "0.000%", reference=f"Relative energy equation, {report_sources.paper('L299').short}. The 5 % limit is the setting of the energy recorder")
    limit = DRIFT_LIMITS[plan["limit_state"]]
    for a in AXES:
        add(f"Peak storey drift {a}", float(np.max(run["drift"][a])), limit, "0.00%", reference=f"{report_sources.nbc('5.5.3')}, {plan['limit_state']}")
    if run["forces"] is not None:
        for a in AXES:
            here, there = run["forces"][f"S1_total_V{a}_kN"], run["shear"][a]
            size = min(len(here), len(there))
            gap = min(abs(here[:size] - s * there[:size]).max() for s in (1, -1))
            add(f"Base shear {a}, columns, walls and braces against support reactions", float(gap / max(abs(there).max(), 1e-9)), 0.10, "0.000%", bad="DIFFERENT",
                reference="Largest difference as a share of the peak base shear. The reactions also hold the inherent damping forces. The 10 % limit is a project check")
    inventory = _json(run["data"] / member_states.INVENTORY)
    if inventory:
        add("Listed nonlinear assignments and RC confinement", None, None, "0", fixed="OK" if inventory["status"] == "ALL_NONLINEAR_AND_CONFINED" else inventory["status"].replace("_", " "),
            reference="Before loading. Check steel plate bindings separately. Yielding requires response evidence.")
    beams, piers, coupling = tables.get("Beams"), tables.get("Wall piers"), tables.get("Coupling beams")
    if beams:
        add("Largest beam axial compression (kN)", max(r["compression_kN"] for r in beams.rows), None, "#,##0", fixed="FOR INFORMATION",
            reference=f"A rigid floor turns beam lengthening into false compression unless the beams are released, {report_sources.paper('L293').short}")
    if piers and any(r["ratio"] for r in piers.rows):
        comparison = "RC REFERENCE" if _plated(run) else None
        add("Wall piers above the shear stress limit", sum((r["ratio"] or 0) > 1 for r in piers.rows), 0, "0", bad="ABOVE LIMIT", fixed=comparison,
            reference=f"{report_sources.nbc('A 5.2(3)')}, of {len(piers.rows)} piers")
        add("Wall piers that need more horizontal steel", sum(r["screen"] == "More horizontal steel" for r in piers.rows), 0, "0", bad="ABOVE LIMIT",
            fixed=comparison, reference=f"{report_sources.nbc('A 5.2(4)')}, piers below the stress limit")
    if "Wall shear ACI" in tables:
        for scope in aci_wall_shear.SCOPES.values():
            some = [r["use"] for r in tables["Wall shear ACI"].rows if r["scope"] == scope]
            if some:
                add(f"Highest wall shear by ACI 318-25, {scope[0].lower()}{scope[1:]}", max(some), 1., "0.00", bad="ABOVE IN THIS RECORD", reference=aci_wall_shear.RULE + ". The mean of the records decides")
    if coupling:
        add("Coupling beams past the start of strength loss", sum(r["rotation_mrad"] > r["plateau_mrad"] for r in coupling.rows), 0, "0",
            reference=f"{report_sources.paper('L112').short}, Table 5, of {len(coupling.rows)} beams")
    if "Material states" in tables:
        for category in ("Beams", "Columns", "Walls"):
            some = [r for r in tables["Material states"].rows if r["category"] == category]
            if some:
                add(f"{category} with the confined core past its strain limit", sum(r["key"] == "CORE_CRUSHED" for r in some), 0, "0", reference=f"{report_sources.paper('L073').short}, Table 1, of {len(some)} elements")
    return Table("Checks", "Checks of the run and of the building response", (
        Column("check", "Check", "@"), Column("value", "Value", "row"), Column("limit", "Limit", "row"), Column("result", "Result", "@", "row"), Column("reference", "Basis", "@")), rows,
        "These are screens of one analysis. They are not a design approval.")


def dampers(run):
    """Peak response of every damper of a run, or None. [REF docs/source/components/nonlinear_time_history/report_tables.py.md]"""
    inputs = _json(run["folder"] / "Inputs.json") or {}
    run["devices"] = inputs.get("devices") or (_json(run["data"] / "Supplemental_FVD_Installation.json") or {}).get("devices", [])
    run["damper_speed"] = _speeds(run) if run["dampers"] and run["plan"]["level"] != "ELASTIC_TOWER" else {}
    return _dampers(run)


def build(run):
    """All tables that the saved files of a run can give. ``run`` comes from ``result_book.load_run``.

    [REF docs/source/components/nonlinear_time_history/report_tables.py.md]
    """
    inputs = _json(run["folder"] / "Inputs.json") or {}
    damper_table = dampers(run)
    run["records"], run["layout"], run["model_sha256"] = inputs.get("records", []), inputs.get("layout", ""), inputs.get("model_sha256", "")
    run["materials"] = _states(run) if run["index"] else []
    run["payload"] = payload(run)
    found = {"Storeys": _storeys(run), "Building history": _building(run), "Storey histories": _storey_history(run)}
    if run["index"]:
        found.update(Beams=_frames(run, "BEAM"), Columns=_frames(run, "COLUMN"), Walls=_walls(run))
        run["pier_table"] = found["Wall piers"] = _piers(run)
        found["Wall planes"], found["Wall shear ACI"], found["Steel plates"] = _planes(run), _aci(run), _plates(run)
        found.update({t.name: t for t in _strengths(run)})
        found["Coupling beams"] = _coupling(run)
        found["Openings"] = _openings(run, found["Coupling beams"])
        found.update(Braces=_braces(run), Slabs=_slabs(run), Histories=_histories(run))
        found.update({t.name: t for t in _material_tables(run)})
        found["Yielding"] = _yielding(run)
    found.update(Dampers=damper_table, Energy=_energy(run), **{"Run time": _run_time(run)})
    found["Checks"] = _checks(run, {k: t for k, t in found.items() if t})
    return [found[n] for n in NAMES if found.get(n) is not None]


def _speeds(run):
    best = defaultdict(float)
    for row in _csv(run["data"] / "Device_Accepted_Step_History.csv"):
        best[row["element_tag"]] = max(best[row["element_tag"]], abs(float(row.get("relative_velocity_m_s") or 0.)))
    return best


def missing(found, run=None):
    """Names of the tables that this run could not give. With ``run``, members that the layout does not have are left out.

    [REF docs/source/components/nonlinear_time_history/report_tables.py.md]
    """
    absent = {n for n, there in (("Dampers", run["devices"]), ("Braces", run["braces"])) if not there} if run else ()
    return [n for n in NAMES if n not in found and n not in absent and n not in LATER]
