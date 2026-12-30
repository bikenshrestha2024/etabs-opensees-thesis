"""Offline cross-checks for the dated common Trial 1 damper report. No analysis imports.

[REF docs/source/docs/validation/20261230_FVD_T1/verify.py.md]
"""
import argparse
from collections import Counter
import csv
import hashlib
from itertools import product
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

_ROOT = Path(__file__).resolve().parents[3] / "REPORTS"
_HOME = _ROOT / "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
_LEVELS = (("M2", 13), ("M4", 13), ("M6", 13), ("M6", 25))
_CD = (4800, 5200, 5800)
_EVENTS = {"Chi-Chi": 89.99, "Gorkha": 322.94, "Hector Mine": 45.29, "Kobe": 40.94,
           "Kocaeli": 29.99, "Landers": 48.115, "Loma Prieta": 39.975, "Northridge": 39.96}
_FILES = {
    "Results": "Actual Legs Matched Modes Motions Refined Sizing",
    "MembersFinal": "ColumnFlags ColumnPMM ColumnSensitivity LinearAudit MemberChecks",
    "Plate": "PlateFlags PlateFloors PlateSource PlateSummary",
}


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames
        assert names and len(names) == len(set(names)), path
        rows = list(reader)
    assert rows and all(None not in row and None not in row.values() for row in rows), path
    for row in rows:
        for key, v in row.items():
            if key.endswith("sha256"):
                assert re.fullmatch("[0-9a-f]{64}", v), (path.name, key)
    return rows


def _index(folder):
    entries = [r for r in _rows(_ROOT / "INDEX.csv") if (_ROOT / r["file"]).parent == folder]
    paths = {_ROOT / r["file"] for r in entries}
    assert paths and len(entries) == len(paths) and paths == {p for p in folder.iterdir() if p.is_file()}, folder
    for r in entries:
        path = _ROOT / r["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"], path.name


def _unique(rows, *keys):
    table = {tuple(r[k] for k in keys): r for r in rows}
    assert len(table) == len(rows), ("Duplicate", keys)
    return table


def _eq(a, b):
    assert math.isfinite(float(a)) and math.isclose(float(a), float(b), rel_tol=1e-8, abs_tol=1e-9), (a, b)


def _motion_key(row):
    return row["layout"], int(row["level"]), int(row["Cd"]), float(row["factor"]), row["event"], row["axis"]


def _motions(data, assignments):
    modes = {r["layout"]: r for r in data["Modes"]}
    assert len(data["Modes"]) == len(modes) == 3 and sum(int(r["legs"]) for r in modes.values()) == 80
    assert len({r["basis_sha256"] for r in modes.values()}) == 3
    for layout, n, count in (("M2", 20, 19), ("M4", 20, 18), ("M6", 40, 18)):
        r = modes[layout]
        assert (int(r["legs"]), int(r["modes"]), int(r["prepared"])) == (n, 96, count)
        assert float(r["T1_s"]) > 0 and all(90 <= float(r[k]) <= 100 for k in ("X_pct", "Y_pct"))
    for key in ("studio_element", "source_frame", "ifc_guid"):
        assert len(_unique(assignments, "layout", key)) == 188
    legs = {level: set() for level in _LEVELS}
    braces = Counter()
    for r in assignments:
        level = r["layout"], int(r["storey"])
        assert r["model_sha256"] == modes[level[0]]["model_sha256"]
        assert [int(r["T1_" + k]) for k in ("beams", "columns", "walls", "plates", "coupling")] == [750,450,225,225,100]
        if r["kind"] == "FVD":
            legs[level].add(r["studio_element"])
            assert (float(r["Cd"]), float(r["alpha"])) == (5200, .4)
            _eq(r["K_kN_m"], 362478.46104403114)
        else:
            assert r["kind"] == "BRACE" and (float(r["CHS_OD_mm"]), float(r["CHS_wall_mm"])) == (406.4,20)
            braces[level] += 1
    assert all(len(tags) == 20 for tags in legs.values()) and braces == {k:36 for k in _LEVELS[1:]}
    pool = {_motion_key(r): r for r in data["Motions"]}
    assert len(pool) == len(data["Motions"]) == 576
    assert set(pool) == {(m, l, *k) for m, l in _LEVELS for k in product(_CD, (.85, 1., 1.15), _EVENTS, ("XY", "YX"))}
    fine = {_motion_key(r): r for r in data["Refined"]}
    assert len(fine) == len(data["Refined"]) == 26
    pairs = {}
    for runs, count, step in ((pool, 432, .0025), (fine, 19, .00125)):
        events = {(m, *k) for m, _, *k in runs}
        assert len(events) == count and set(runs) == {(m, l, *k) for m, *k in events for l in ([13,25] if m=="M6" else [13])}
        for key, r in runs.items():
            m, l, cd, factor, event, axis = key
            assert r["model_sha256"] == modes[m]["model_sha256"] and int(r["devices"]) == 20
            assert abs(float(r["energy_error"])) < .001
            _eq(r["step_s"], step)
            _eq(r["seconds"], _EVENTS[event])
            xy = (r["x_sha256"], r["y_sha256"])[::1 if axis == "XY" else -1]
            assert pairs.setdefault(event, xy) == xy
            assert all(r[field + "_leg"] in legs[m,l] for field in ("force","speed","stroke","energy"))
            assert 0 < float(r["work_kJ"]) <= float(r["level_kJ"]) and float(r["piston_mm"]) > 0
            _eq(r["force_kN"], cd * factor * float(r["speed_m_s"])**.4)
            if m == "M6" and l == 25:
                for field in ("drift_x_pct", "drift_y_pct", "energy_error"):
                    _eq(r[field], runs[m, 13, *key[2:]][field])
            if runs is fine:
                for field in ("force_kN", "piston_mm"):
                    change = 100 * (float(r[field])/float(pool[key][field]) - 1)
                    _eq(r[field + "_change_pct"], change)
                    assert abs(change) < .01
    assert len({v for xy in pairs.values() for v in xy}) == 16
    selected = {(m, 1., "Kocaeli", axis) for m in modes for axis in ("XY","YX")}
    for r in data["Sizing"]:
        m, l, cd = r["layout"], int(r["level"]), int(r["Cd"])
        group = [s for k, s in pool.items() if k[:3] == (m, l, cd)]
        assert len(group) == 48
        for field in ("force_kN", "speed_m_s", "piston_mm", "work_kJ"):
            peak = max(group, key=lambda x:float(x[field]))
            _eq(peak[field], r[field])
            _eq(peak["factor"], r[field + "_factor"])
            assert peak["event"] + " " + peak["axis"] == r[field + "_motion"]
            if cd == 5200:
                selected.add((m, float(peak["factor"]), peak["event"], peak["axis"]))
        _eq(r["drift_pct"], max(float(s[k]) for s in group if float(s["factor"]) == 1
                                for k in ("drift_x_pct", "drift_y_pct")))
        force = max(float(r["force_kN"]), 1.15 * cd * (1.3 * float(r["speed_m_s"]))**.4)
        travel = 1.3 * float(r["piston_mm"]) + 10
        for field, value in (("force_check_kN", force), ("travel_check_mm", travel),
                             ("force_ratio", force/3000), ("travel_ratio", travel/125)):
            _eq(r[field], value)
        assert force <= 3000 and travel <= 125 and r["status"] == "WITHIN"
    assert len(_unique(data["Sizing"], "layout", "level", "Cd")) == 12
    assert {(m, f, event, ax) for m, _, cd, f, event, ax in fine if cd == 5200} == selected
    return modes["M2"]["model_sha256"], pairs["Loma Prieta"]



def _plates(data):
    summary = {r["layout"]:r for r in data["PlateSummary"]}
    sources = {r["layout"]:r for r in data["PlateSource"]}
    floors = _unique(data["PlateFloors"], "layout", "storey")
    flags = _unique(data["PlateFlags"], "layout", "pier", "z_m")
    assert len(summary) == len(data["PlateSummary"]) == len(sources) == len(data["PlateSource"]) == 4
    assert len(floors) == 100 and len(flags) == 28
    for layout, states in zip(("M0","M1","M2","M3"), (2274,2262,2249,2275)):
        r = summary[layout]
        src = sources[layout]
        assert int(r["states"]) == states and int(r["samples"]) == 276
        assert (src["start_s"], src["duration_s"]) == ("4.355", "5.5")
        rows = [q for q in flags.values() if q["layout"] == layout]
        assert int(r["piers_over"]) == len({q["pier"] for q in rows})
        assert int(r["cuts_over"]) == len(rows)
        best = max(rows, key=lambda q:float(q["peak_ref"]))
        assert all(r[k] == best[k] for k in best)
        for q in rows:
            assert float(q["peak_ref"]) > 1 and 4.355 <= float(q["peak_record_s"]) <= 9.855
            assert 0 <= int(q["state_index"]) < states and float(q["plate_mm"]) == 55
            length = 1000 * abs(float(q["pier"].split("_X")[-1].split("-")[1])
                                - float(q["pier"].split("_X")[-1].split("-")[0]))
            v, n, m = (float(q[k]) for k in ("V_plate_kN","N_plate_kN","M_plate_kNm"))
            _eq(q["V_total_kN"], v + float(q["V_RC_kN"]) + float(q["V_link_kN"]))
            _eq(q["plate_pct"], 100*v/float(q["V_total_kN"]))
            stress = (1000*v)/(55*length)
            _eq(q["shear_at_peak"], abs(stress)/(.6*.9*345))
            fy = math.sqrt((.9*345)**2 - 3*stress**2)
            _eq(q["axial_term"], (n*1000/(fy*55*length))**2)
            _eq(q["bending_term"], abs(m)*4e6/(fy*55*length**2))
            _eq(q["peak_ref"], float(q["axial_term"])+float(q["bending_term"]))
        for k in range(1,26):
            p = floors[layout, str(k)]
            assert float(p["plate_mm"]) == (55 if k <= 5 else 36)
            level = [q for q in rows if int(q["storey"]) == k]
            assert len(level) == int(p["cuts_over"]) and (float(p["peak_ref"]) > 1) == bool(level)
            if level:
                _eq(p["peak_ref"], max(float(q["peak_ref"]) for q in level))
            if k <= 2:
                _eq(p["fixed_min_mm"], r[f"S{k}_min_mm"])
        _eq(r["max_shear_ref"], max(float(floors[layout, str(k)]["max_shear_ref"]) for k in range(1,26)))
        assert float(r["S1_70_S2_60"]) < 1 and (float(r["S1_70_S2_60_335"]) > 1) == (layout == "M0")
    return summary["M2"], sources["M2"]


def _members(data, plate):
    checks = {r["key"]:r for r in data["MemberChecks"]}
    assert len(checks) == len(data["MemberChecks"]) == 46
    assert Counter((r["role"], r["status"]) for r in checks.values()) == {
        ("Screen","WITHIN"):23, ("Comparison","REVIEW"):11, ("Comparison","WITHIN"):7,
        ("Coverage","GAP"):4, ("Coverage","ABSENT"):1}
    assert {k for k,r in checks.items() if r["status"]=="GAP"} == {"joint","column_pmm","device_sign","beam_history"}
    assert checks["brace"]["status"] == "ABSENT"
    for row in checks.values():
        if row["role"] == "Coverage":
            assert not any(row[k] for k in ("ratio","demand","capacity"))
        else:
            assert row["unit"] and 0 <= int(row["above"]) <= int(row["rows"])
            _eq(row["ratio"], float(row["demand"])/float(row["capacity"]))
            assert (float(row["ratio"]) > 1) == (int(row["above"]) > 0) == (row["status"] == "REVIEW")
    for member, key in (("plate_use", "sampled_ref"), ("signed_plate_NMV","peak_ref"),
                        ("signed_plate_shear","max_shear_ref"), ("plate_shear","max_shear_ref")):
        _eq(checks[member]["ratio"], plate[key])
    _eq(checks["signed_plate_NMV"]["record_s"], plate["peak_record_s"])
    _eq(checks["drift"]["capacity"], .025)
    for k in ("beam_shear", "column_shear", "coupling_shear"):
        assert checks[k]["unit"] == "kN"
    assert checks["coupling_turn"]["unit"] == "mrad"
    ends = _unique(data["ColumnPMM"], "column", "end")
    flags = _unique(data["ColumnFlags"], "column", "end", "record_s")
    assert len(ends) == 900 and len(flags) == 5
    assert len({k[0] for k in ends}) == 450 and all(k[1] in ("I","J") for k in ends)
    assert all(int(r["samples"]) == 276 for r in ends.values())
    assert [k for k in ends if int(ends[k]["above"])] == [("193","J")]
    assert all(k[:2] == ("193","J") and float(r["ratio"]) > 1 for k,r in flags.items())
    peak = max(flags.values(), key=lambda r:float(r["ratio"]))
    assert peak == ends["193","J"] and int(peak["above"]) == 5
    _eq(checks["column_pmm_sample"]["ratio"], peak["ratio"])
    _eq(checks["column_pmm_sample"]["rows"], 900 * 276)
    sensitivity = _unique(data["ColumnSensitivity"], "column", "end", "bars")
    assert set(sensitivity) == set(product(("193","199"), ("I","J"), ("20","24","28")))
    for (col,end,bars),r in sensitivity.items():
        _eq(r["area_mm2"], math.pi*18**2*int(bars))
        _eq(r["added_mm2"], math.pi*18**2*(int(bars)-20))
        if bars == "20":
            _eq(r["ratio"], ends[col,end]["ratio"])
        else:
            assert float(r["ratio"]) < 1 and int(r["above"]) == 0
    assert len(_unique(data["LinearAudit"], "family","field")) == 4
    for r in data["LinearAudit"]:
        assert r["ancestor_sha256"] != r["matched_sha256"] and int(r["changed"]) == int(r["total"])
    return checks


def _actual(data, assignments, source, checks, model, pair):
    assert model == source["model_sha256"] and pair == (source["x_sha256"],source["y_sha256"])
    legs = {r["device"]:r for r in data["Legs"]}
    assert len(legs) == len(data["Legs"]) == 20
    for dev in assignments:
        if dev["layout"] == "M2":
            r = legs[dev["studio_element"]]
            assert dev["source_frame"] == r["host"] and r["level"] == "13"
            assert r["motion"] == "Loma Prieta" and r["axis"] == "XY" and r["layout"] == "M2"
            assert r["states"] == "2249" and r["stage"] == "INTERVAL DONE" and r["sign"] == "UNVERIFIED"
            assert all(r[k] == source[k] for k in ("model_sha256","inputs_sha256","bars_sha256"))
            assert float(r["time"]) == float(r["duration_s"]) == 5.5
            for k in ("force_kN","speed_m_s","travel_mm"):
                _eq(r[k], abs(float(r["signed_"+k])))
                assert 0 <= float(r[k.split("_")[0]+"_time_s"]) <= 5.5
    match = {r["measure"]:r for r in data["Matched"]}
    assert len(match) == len(data["Matched"]) == 4
    for k in ("force_kN","travel_mm","speed_m_s","work_kJ"):
        r = match[k]
        assert (r["stage"],r["P36_modes"],r["T1_modes"]) == ("INTERVAL DONE","40","96")
        assert (r["P36_states"],r["T1_states"],r["through_s"]) == ("2244","2249","5.5")
        _eq(r["T1"], (sum if k == "work_kJ" else max)(float(leg[k]) for leg in legs.values()))
        _eq(r["change_pct"], 100 * (float(r["T1"])/float(r["P36"])-1))
    actual, = data["Actual"]
    assert (actual["layout"],actual["level"],actual["event"],actual["axis"]) == ("M2","13","Loma Prieta","XY")
    assert (actual["states"],actual["seconds"],actual["legs"]) == ("2249","5.5","20")
    assert float(actual["work_ledger_error_kJ"]) < 1e-6
    for name,field,demand,limit,unit in (
            ("damper_force","force_check_kN",1.15*1.3**.4*float(match["force_kN"]["T1"]),3000,"kN"),
            ("damper_stroke","travel_check_mm",1.3*float(match["travel_mm"]["T1"])+10,125,"mm")):
        _eq(actual[field], demand)
        _eq(checks[name]["demand"], demand)
        _eq(checks[name]["capacity"], limit)
        assert checks[name]["unit"] == unit and demand <= limit



def _decision(xml, data):
    cells = {c.attrib["r"]:c.findtext("{*}v") for c in xml.findall(".//{*}c")}
    assert len(xml.findall(".//{*}f")) == 48
    for num, row in enumerate(data["Matched"], 7):
        _eq(cells[f"C{num}"], row["P36"])
        _eq(cells[f"D{num}"], row["T1"])
        _eq(cells[f"E{num}"], float(row["change_pct"])/100)
    for num, field, limit in ((7, "force_check_kN", 3000), (8, "travel_check_mm", 125)):
        _eq(cells[f"F{num}"], data["Actual"][0][field])
        _eq(cells[f"G{num}"], limit)
        _eq(cells[f"H{num}"], float(data["Actual"][0][field])/limit)
    for num, row in enumerate(data["Sizing"], 13):
        keys = ("level","Cd","force_kN","speed_m_s","piston_mm","force_check_kN","travel_check_mm","drift_pct")
        for column, key in zip("CDEFGHIJ", keys, strict=True):
            _eq(cells[column + str(num)], row[key])


def _office(folder, required, data):
    for extension, part in (("xlsx", "xl/workbook.xml"), ("docx", "word/document.xml")):
        path = folder / f"FVD_T1.{extension}"
        if not required and not path.exists():
            continue
        with ZipFile(path) as z:
            assert z.testzip() is None, path
            xml = ET.fromstring(z.read(part))
            if extension == "xlsx":
                assert [s.attrib["name"] for s in xml.findall(".//{*}sheet")] == [
                    "Decision","Members","Plates","Columns","Devices","Motions","Refinement"]
                _decision(ET.fromstring(z.read("xl/worksheets/sheet1.xml")), data)
            else:
                body = "".join(t.text or "" for t in xml.findall(".//{*}t"))
                assert all(k in body for k in ("Kocaeli YX","Kobe XY","5,200","1.34241","1.34342","1.02997"))
            for name in z.namelist():
                if name.endswith(".xml") and name.startswith(("word/", "xl/")):
                    content = z.read(name).decode("utf-8")
                    assert not re.search(r"#(REF!|DIV/0!|VALUE!|N/A\b|NAME\?|NUM!|NULL!|SPILL!|CALC!)", content), name
                    if name.startswith("xl/worksheets/"):
                        assert not ET.fromstring(content).findall('.//{*}c[@t="e"]'), name


def _main(work):
    if not __debug__:
        raise ValueError("Verification requires assertions")
    folder = work or _HOME / "FVD_T1"
    _index(_HOME / "FVD_M246")
    if work is None:
        _index(folder)
    data = {name:_rows((folder / group if work else folder) / (name + ".csv"))
            for group,names in _FILES.items() for name in names.split()}
    assignments = _rows(_HOME / "FVD_M246/Assignments.csv")
    model, pair = _motions(data, assignments)
    plate, source = _plates(data)
    checks = _members(data, plate)
    _actual(data, assignments, source, checks, model, pair)
    _office(folder, work is None, data)
    print("Verified 16 CSVs, 80 devices, 432 cases / 576 levels, 19 refinements / 26 levels, "
          "20 M2 legs, 46 member checks, 900 column ends, 28 plate flags.")
    if work is None:
        print("Report hashes, workbook and document verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, help="Check the dated staging tables before publication")
    _main(parser.parse_args().work)
