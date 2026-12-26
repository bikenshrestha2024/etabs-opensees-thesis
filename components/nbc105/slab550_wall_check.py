"""Read-only gravity and section audit for the 550/P36 research set.
[REF docs/validation/SLAB550_WALL_CHECK.md]
"""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as SHARE

MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
RUNTIME = "OpenSees_Runtime_V118"
WALL = "components/nonlinear_time_history/wall_steel_plates.py"
ASSEMBLY = "components/model/assembly.py"
G = 9.81
EC = 33541020.0
ES = 200000000.0
H = 0.6
TP = 0.036
UNIT = 7.85 * G


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _mass_status(measured, net, displaced):
    for i, key in enumerate(("GROSS_PLUS_STEEL", "NET_ONCE", "DOUBLE_DEDUCTION")):
        if abs(measured - net - (1 - i) * displaced) < 1.0e-5:
            return key
    return "UNRECONCILED"


def _section(e, h, concrete):
    eq = e * h / concrete
    if math.isclose(eq, H):
        return "GROSS_PLUS_STEEL"
    if math.isclose(eq, H - 2 * TP):
        return "DOUBLE_DEDUCTION"
    if math.isclose(eq, H - TP):
        return (
            "NET_ONCE"
            if math.isclose(e * h**3 / concrete, H**3 - TP**3)
            else "NET_MEMBRANE_ONLY"
        )
    return "UNRECONCILED"


def _share(thickness, factor):
    ratio = ES * TP / (EC * factor * thickness)
    return {"V": ratio * 1.2 / 1.3, "N": ratio * 0.96 / 0.91}


def _derive(folder):
    model = json.loads((folder / MODEL).read_bytes())
    cfg = json.loads((folder / CONFIG).read_bytes())
    detail = _rows(folder / "Gravity_Source_Load_Detail_V131.csv")
    stories = _rows(folder / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    area = displaced = gross = steel = 0.0
    by_object = defaultdict(float)
    measured = defaultdict(float)
    for cell in model["shells"]:
        if cell["category"] != "SHEAR WALL":
            continue
        p = cell["properties"]
        t = p.get("steel_plate_m", 0.0)
        x = cell["area"]
        _require(
            p["thickness"] == H and t in (0.0, TP) and math.isclose(p["E"], EC),
            "unknown P36 geometry",
        )
        if t:
            area += x
        gross += x * H * p["weight"]
        displaced += x * t * p["weight"]
        steel += x * t * UNIT
        by_object["AREA:" + str(cell["object"])] += x * (
            (H - t) * p["weight"] + t * UNIT
        )
    for record in detail:
        if record["component"] == "self_weight_shear wall":
            measured[record["source"]] += float(record["unfactored_kN"])
    _require(measured.keys() == by_object.keys() and area > 0, "wall source mapping")
    observed = sum(measured.values())
    net = gross - displaced + steel
    source_error = max(abs(measured[key] - value) for key, value in by_object.items())
    total = sum(float(record["unfactored_kN"]) for record in detail)
    load = -sum(
        v[2] for pat in model["unfactored_patterns"].values() for v in pat.values()
    )
    mass_weight = defaultdict(float)
    for pattern, forces in model["unfactored_patterns"].items():
        for n, v in forces.items():
            mass_weight[n] -= v[2] * cfg["mass_factors"][pattern]
    nodal = model["nodal_mass"]
    node_error = max(
        abs(mass_weight[n] - G * nodal.get(n, 0.0))
        for n in set(mass_weight) | set(nodal)
    )
    from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as SHARE
    seismic = sum(
        float(r["dead_load_kN"])
        + SHARE["other_live"] * float(r["other_live_load_kN"])
        + SHARE["storage_live"] * float(r["storage_live_load_kN"])
        for r in stories
    )
    # The source's horizontal mass ledger excludes all original restrained tags.
    # This is a mass convention, separate from the solver's 32 reaction points.
    active = sum(v * G for n, v in nodal.items() if n not in model["supports"])
    status = _mass_status(observed, net, displaced)
    if (
        status == "NET_ONCE"
        and max(source_error, node_error, abs(total - load), abs(seismic - active))
        > 1.0e-5
    ):
        status = "UNRECONCILED"
    return {
        "layout": folder.name,
        "model_sha256": _digest(folder / MODEL),
        "config_sha256": _digest(folder / CONFIG),
        "assembly_sha256": _digest(folder / RUNTIME / ASSEMBLY),
        "plate_code_sha256": _digest(folder / RUNTIME / WALL),
        "plated_area_m2": area,
        "all_wall_concrete_gross_kN": gross,
        "steel_kN": steel,
        "displaced_kN": displaced,
        "expected_wall_kN": net,
        "wall_ledger_kN": observed,
        "wall_source_error_kN": source_error,
        "full_gravity_kN": load,
        "full_gravity_error_kN": total - load,
        "mass_weight_kN": sum(nodal.values()) * G,
        "mass_node_error_kN": node_error,
        "seismic_weight_kN": seismic,
        "active_error_kN": active - seismic,
        "mass_status": status,
    }


def _design(source, model_hash):
    candidates = sorted(
        (source / "09_SOFTWARE_DIAGNOSTICS" / "REINFORCEMENT_DESIGN").glob(
            "*/Reinforcement_Design.json"
        ),
        reverse=True,
    )
    for file in candidates:
        packet = json.loads(file.read_bytes())
        if packet.get("model_sha256") != model_hash:
            continue
        rows = packet["walls"]
        status = "UNRECONCILED"
        for thickness, label in (
            (H, "GROSS_PLUS_STEEL"),
            (H - TP, "NET_ONCE"),
            (H - 2 * TP, "DOUBLE_DEDUCTION"),
        ):
            if len(rows) == 225 and all(
                math.isclose(row.get("plate_mm", 0.0), TP * 1000)
                and all(
                    math.isclose(row.get("plate_share", {}).get(k, -1.0), value)
                    for k, value in _share(thickness, 0.5).items()
                )
                for row in rows
            ):
                status = label
        return {
            "design": file.parent.name,
            "design_sha256": _digest(file),
            "pier_rows": len(rows),
            "reported_wall_mm": str(sorted({r.get("thickness_mm", 0.0) for r in rows})),
            "plate_to_RC_ratio_status": status,
        }
    return {
        "design": "",
        "design_sha256": "",
        "pier_rows": 0,
        "reported_wall_mm": "",
        "plate_to_RC_ratio_status": "NO_MATCH",
    }


def _capture(source, tmp):
    # Instrument only this child interpreter. All OpenSees calls still reach the native API.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source / RUNTIME))
    import openseespy.opensees as ops

    from OpenSees_Complete_Export_V118 import build_complete_model

    work = tmp / source.name
    work.mkdir()
    os.chdir(work)
    for file in source.glob("OpenSees*.json"):
        shutil.copyfile(file, work / file.name)
    for file in (source / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio").glob(
        "*/Inverted_V_Review.json"
    ):
        dest = work / file.relative_to(source)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, dest)
    os.environ.update(
        OPENSEES_SUPPORT_CASE="PHYSICAL_32",
        OPENSEES_GRAVITY_PROFILE="GRAVITY_1.0D_1.0L",
    )
    sections, shells = {}, {}
    old_section, old_element = ops.section, ops.element

    def capture_section(*a):
        if a[0] == "ElasticMembranePlateSection":
            sections[a[1]] = a[2:]
        return old_section(*a)

    def capture_element(*a):
        if a[0] == "ShellMITC4":
            shells[a[1]] = a[6]
        return old_element(*a)

    ops.section = capture_section
    ops.element = capture_element
    results = {"model": _digest(work / MODEL)}
    for state, factor in (("ULS", 0.5), ("SLS", 0.7)):
        sections.clear()
        shells.clear()
        report = build_complete_model(
            work, mode="elastic", preload=False, limit_state=state
        )
        _require(
            math.isclose(factor, report["wall_stiffness_factor"]),
            "unexpected wall factor",
        )
        active = set(ops.getEleTags())
        records = {}
        for tag, section in shells.items():
            if tag not in active:
                continue
            key = tuple(ops.eleNodes(tag))
            kind = "steel" if 8000000 <= tag < 8900000 else "concrete"
            _require(kind not in records.setdefault(key, {}), "overlapping wall shell")
            records[key][kind] = tuple(sections[section])
        _require(
            all(set(parts) == {"steel", "concrete"} for parts in records.values()),
            "unpaired plate",
        )
        concrete = {parts["concrete"] for parts in records.values()}
        steel = {parts["steel"] for parts in records.values()}
        _require(
            len(records) == 3400 and len(concrete) == len(steel) == 1,
            "unexpected plated panels",
        )
        e, nu, h, rho = next(iter(concrete))
        es, nus, t, rhos = next(iter(steel))
        _require(
            math.isclose(es, ES)
            and t == TP
            and nu == 0.2
            and nus == 0.3
            and rho == rhos == 0,
            "unexpected material",
        )
        results[state] = {
            "panels": len(records),
            "active_mass_weight_kN": sum(ops.nodeMass(n, 1) for n in ops.getNodeTags())
            * G,
            "E_kPa": e,
            "h_m": h,
            "rc_Et": e * h,
            "net_rc_Et": EC * factor * (H - TP),
            "steel_Et": es * t,
            "composite_Et_error_pct": 100
            * ((e * h + es * t) / (EC * factor * (H - TP) + es * t) - 1),
            "flexure_error_pct": 100 * (e * h**3 / (EC * factor * (H**3 - TP**3)) - 1),
            "section_status": _section(e, h, factor * EC),
        }
        ops.wipe()
    (tmp / "Capture.json").write_text(json.dumps(results), encoding="utf-8")


def _run(folder, out):
    record = _derive(folder)
    record.update(_design(folder, record["model_sha256"]))
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENSEES_")}
    env.update(
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1",
    )
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        cmd = [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            str(Path(__file__).resolve()),
            str(folder),
            str(tmp),
            "--capture",
        ]
        with (out / (folder.name + ".log")).open("w", encoding="utf-8") as log:
            subprocess.run(
                cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True
            )
        results = json.loads((Path(tmp) / "Capture.json").read_bytes())
    _require(
        results.pop("model") == record["model_sha256"]
        and _derive(folder).items() <= record.items(),
        "inputs changed during capture",
    )
    record.update(
        {
            state + "_" + key: value
            for state, info in results.items()
            for key, value in info.items()
        }
    )
    if any(
        abs(record[state + "_active_mass_weight_kN"] - record["seismic_weight_kN"])
        > 1.0e-5
        for state in ("ULS", "SLS")
    ):
        record["mass_status"] = "UNRECONCILED"
    return record


def main():
    """Stage and inspect seven layout pairs. [REF docs/validation/SLAB550_WALL_CHECK.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument(
        "--layouts",
        nargs="+",
        default=[f"M{i}" for i in range(7)],
        choices=[f"M{i}" for i in range(7)],
    )
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    _require(not out.is_relative_to(root), "keep output outside source")
    if args.capture:
        _capture(root, out)
        return
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for name in args.layouts:
        row = _run(root / name, out)
        records.append(row)
        print(
            name,
            row["mass_status"],
            row["ULS_section_status"],
            row["SLS_section_status"],
            row["plate_to_RC_ratio_status"],
            flush=True,
        )
    filename = "WallCheck.csv" if len(records) == 7 else "_".join(args.layouts) + ".csv"
    with (out / filename).open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    if any(
        row[k] == "DOUBLE_DEDUCTION"
        for row in records
        for k in row
        if k.endswith("status")
    ):
        raise SystemExit("Duplicate deduction detected. Review saved rows.")


if __name__ == "__main__":
    main()
