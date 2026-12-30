"""Check the three damped common Trial 1 layouts against their indexed evidence.

[REF docs/source/docs/validation/20261230_T1_INTERACTION/coverage_check.py.md]
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
_REPORTS = _REPO / "REPORTS"
_HOME = _REPORTS / "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
_LAYOUTS = ("M2", "M4", "M6")
_FAMILIES = {
    "Beam": ("Beams", 1778, "650 × 1050 typical, 56 receivers 950 × 1150 mm"),
    "Column": ("Columns", 450, "1300 × 1300 mm"),
    "Joint": ("Beam-column joints", 900, "900 directional checks"),
    "Shear wall": ("Shear walls", 225, "600 mm gross, 225 piers"),
    "Steel plate": ("", 0, "55 mm S1–5, 36 mm S6–25"),
    "Coupling beam": ("Coupling beams", 100, "600 × 1500 mm, 2 m clear"),
    "Brace": ("Steel braces", 0, "CHS 406.4 × 20 mm"),
    "FVD": ("", 0, "Cd 5200, α 0.4"),
}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _sources():
    tables = {}
    with (_REPORTS / "INDEX.csv").open(encoding="utf-8-sig", newline="") as stream:
        index = list(csv.DictReader(stream))
    for group, names in (
        ("TRIAL1_M0_M6", "Members Upper_Case Result"),
        ("FVD_M246", "Assignments Tests"),
        ("FVD_T1", "Modes MemberChecks Sizing PlateSource Legs PlateSummary"),
    ):
        for name in names.split():
            path = _HOME / group / (name + ".csv")
            expected, = [r["sha256"] for r in index if _REPORTS / r["file"] == path]
            raw = path.read_bytes()
            _require(_sha(raw) == expected, f"Changed report {path.name}")
            tables[name] = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True))
    return tables


def _one(rows, layout):
    value, = [r for r in rows if r["layout"] == layout]
    return value


def _check_local(root, layout, modes, tests, devices, finished):
    from components.nonlinear_time_history import bar_pack

    case = root.parent / "Cases" / layout
    for section, kind in (("Data", "model"), ("Config", "config")):
        data = (case / f"OpenSees_Complete_Model_{section}_V118.json").read_bytes()
        _require(_sha(data) == modes[kind + "_sha256"], f"{layout} changed {kind}")
    cfg = json.loads(data)
    beam_sizes = Counter((w, cfg["beam_depths_mm"][k]) for k, w in cfg["beam_widths_mm"].items())
    _require(cfg["core_trial"]["plate_schedule_mm"] == [55]*5 + [36]*20 and
             cfg["core_trial"]["columns_mm"] == [1300, 1300] and
             beam_sizes == {(650, 1050): 672, (950, 1150): 56, (900, 1150): 10,
                            (1100, 1150): 10, (800, 1050): 2},
             f"{layout} section mismatch")
    receipt = (root / "Bars" / layout / "Verified.json").read_bytes()
    bars = json.loads(receipt)
    _require(bars["verified_commands"] and bars["layout"] == layout and
             all(bars[k] == modes[k] for k in ("model_sha256", "config_sha256")) and
             (bars["beams"], bars["columns"], bars["piers"], bars["headers"]) == (3300, 450, 225, 100),
             f"{layout} bar inventory")
    expected = {(r["source_frame"], int(r["studio_element"]), int(r["storey"])) for r in devices}
    checked = False
    for row in tests:
        job = row["job"]
        _require(job.startswith(f"OutriggerBeamsT1_{layout}_"), "Trial identity")
        target = root / "Prepared" / job
        name = job.removeprefix("OutriggerBeamsT1_")
        if row["prepared"] == "True":
            raw = (target / name / "Inputs.json").read_bytes()
            inputs = json.loads(raw)
            _require(_sha(raw) == row["inputs_sha256"] and _sha(receipt) == row["bars_sha256"]
                     and inputs["layout"] == layout and inputs["model_sha256"] == modes["model_sha256"]
                     and inputs["config_sha256"] == modes["config_sha256"], f"Inputs changed for {job}")
            legs = inputs["devices"]
            _require(len(legs) == len(expected) and
                     {(r["source_frame"], r["tag"], r["storey"]) for r in legs} == expected and
                     all(d["parameters"] == dict(Cd=5200, K=362478.46104403114, alpha=.4)
                         and d["cd_factor"] == 1 for d in legs), f"Device mismatch for {job}")
            if not checked:
                design = bar_pack.linear_results(target / name)
                _require(len(design["beams_present_bars"]) == 1778 and len(design["columns"]) == 450,
                         "Linear coverage changed")
                checked = True
        else:
            _require(not (target / "Identity.json").is_file(), f"New preparation for {job}")
    receipts = {p.parent.name: p for p in (root / "Runs").glob(f"OutriggerBeamsT1_{layout}_*/Finished.json")}
    _require(set(receipts) == set(finished), f"Refresh coverage for {layout}")
    for job, p in receipts.items():
        raw = p.read_bytes()
        data = json.loads(raw)
        _require(_sha(raw) == finished[job] and data["cuts"]["peak_matches"] == 375
                 and data["gate"]["accepted_states"] == 2249 and data["gate"]["achieved_time_s"] == 5.5
                 and data["gate"]["time_monotonic"] and data["gate"]["accepted_channels_finite"]
                 and _sha((p.parent / data["run"] / "Completed.json").read_bytes()) == data["completed_sha256"],
                 f"Invalid completion for {job}")


def _peak(rows, role):
    group = [r for r in rows if r["role"] == role]
    if not group:
        return "", "", ""
    row = max(group, key=lambda r: (float(r["ratio"]), bool(r["record_s"])))
    loc = f"S{row['storey']} · {row['object']}"
    if row["record_s"]:
        loc += f" · {float(row['record_s']):g} s"
    return row["ratio"], row["check"], loc


def _coverage(t, root=None):
    source = _one(t["PlateSource"], "M2")
    plate = _one(t["PlateSummary"], "M2")
    nmv, = [r for r in t["MemberChecks"] if r["key"] == "signed_plate_NMV"]
    _require(source["run"] == "M2_Loma-Prieta_XY_ULS_1" and plate["states"] == "2249"
             and nmv["role"] == "Comparison" and nmv["rows"] == "375"
             and math.isclose(float(nmv["ratio"]), float(plate["peak_ref"]))
             and math.isclose(float(nmv["record_s"]), float(plate["peak_record_s"])),
             "Plate reference does not match the signed history")
    _require(len({r["device"] for r in t["Legs"]}) == len(t["Legs"]) == 20 and
             all(r["run"] == "OutriggerBeamsT1_" + source["run"] and r["stage"] == "INTERVAL DONE"
                 and r["states"] == plate["states"] and all(r[k] == source[k] for k in
                 ("model_sha256", "inputs_sha256", "bars_sha256")) for r in t["Legs"]),
             "Mixed device histories")
    for m in _LAYOUTS:
        mode = _one(t["Modes"], m)
        model = mode["model_sha256"]
        result = _one(t["Result"], m)
        upper = _one(t["Upper_Case"], m)
        n = int(result["steel_legs"])
        levels = (13, 25) if m == "M6" else (13,)
        assignments = [r for r in t["Assignments"] if r["layout"] == m]
        devices = [a for a in assignments if a["kind"] == "FVD"]
        tests = [r for r in t["Tests"] if r["layout"] == m]
        braces = [a for a in assignments if a["kind"] == "BRACE"]
        _require(all(r["model_sha256"] == model for r in assignments + tests) and
                 len({r["source_frame"] for r in assignments}) == len(assignments) == n + len(devices)
                 and len(devices) == int(mode["legs"]) == int(result["dampers"]) and
                 Counter(int(r["storey"]) for r in devices) == Counter({z: 20 for z in levels})
                 and all((d["Cd"], d["alpha"]) == ("5200", "0.4") for d in devices)
                 and Counter(int(r["storey"]) for r in braces) == ({} if m == "M2" else {z: 36 for z in levels})
                 and all((r["CHS_OD_mm"], r["CHS_wall_mm"]) == ("406.4", "20") for r in braces)
                 and n == (0 if m == "M2" else 36 * len(levels)), f"Layout conflict for {m}")
        missing = [r for r in tests if r["prepared"] != "True"]
        _require(len({r["job"] for r in tests}) == len(tests) == 19 and len(tests)-len(missing) == int(mode["prepared"])
                 and [(r["event"], r["axis"]) for r in missing] == ([] if m == "M2" else [("Loma Prieta", "XY")]),
                 f"Preparation coverage changed for {m}")
        finished = {"OutriggerBeamsT1_" + r["run"]: r["finished_sha256"]
                    for r in t["PlateSource"] if r["layout"] == m and r["model_sha256"] == model}
        _require(len(finished) == int(m == "M2"), f"Unexpected NLTHA evidence for {m}")
        if root:
            _check_local(root, m, mode, tests, devices, finished)
        for family, (label, expected, assignment) in _FAMILIES.items():
            count = n if family == "Brace" else expected
            linear, location = "", ""
            if count:
                row, = [r for r in t["Members"] if r["layout"] == m and r["member"] == label]
                _require(int(row["checked"]) == count, f"{m} {family} count")
                linear = row["largest_use"]
                location = " ".join(x for x in (row["where"], row["zone"]) if x)
                if row["z_m"]:
                    location += f" · z {row['z_m']} m"
            records = [r for r in t["MemberChecks"] if r["family"] == family] if finished else []
            screen = _peak(records, "Screen")
            ref = _peak(records, "Comparison")
            scope = ["Loma Prieta XY · 5.50 s" if finished else "No common T1 NLTHA result"]
            gaps = [r["coverage"] for r in records if r["status"] == "GAP"]
            if not finished:
                gaps.append("19 windows outstanding, Loma Prieta XY unprepared")
            if family in ("Beam", "Column"):
                k = family.lower() + "s"
                basis = "Zero residual" if family == "Beam" else "2.75 sensitivity"
                scope.append(f"{basis} {float(upper[k+'_use']):.5f} ({upper[k+'_over']} over)")
            if family == "Brace":
                assignment = f"{n} {assignment}" if n else "None after device replacement"
                if not n:
                    scope = ["Absent"]
            if family == "Steel plate":
                gaps.append("Included in elastic wall check")
            if family == "FVD":
                assignment = f"{len(devices)} devices · " + assignment
                for level in levels:
                    a, = [r for r in t["Sizing"] if (r["layout"], r["level"], r["Cd"]) == (m, str(level), "5200")]
                    scope.append(f"96-mode S{level} force {float(a['force_ratio']):.4f}, stroke {float(a['travel_ratio']):.4f}")
            yield dict(layout=m, family=family, assignment=assignment, elastic_count=count or "", elastic_max=linear,
                       elastic_location=location, nonlinear_windows=len(finished) if screen[0] or ref[0] else 0,
                       screen_max=screen[0], screen_check=screen[1], screen_location=screen[2],
                       reference_max=ref[0], reference_check=ref[1], reference_location=ref[2],
                       scope=" · ".join(scope), gaps=" ".join(gaps), model_sha256=model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--outputs", type=Path, help="Check original T1 assignments and completed receipts")
    args = parser.parse_args()
    root = None
    if args.outputs:
        import sys
        sys.path.insert(0, str(_REPO))
        root = args.outputs.resolve() / "OutriggerBeams/T1/Nonlinear_M0_M6"
    rows = list(_coverage(_sources(), root))
    _require(len(rows) == 24 and len({(r["layout"], r["family"]) for r in rows}) == 24, "Incomplete coverage")
    content = io.StringIO()
    writer = csv.DictWriter(content, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    payload = content.getvalue().encode("utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        _require(args.output.read_bytes() == payload, "A different coverage table already exists")
    else:
        with args.output.open("xb") as stream:
            stream.write(payload)
    print("Verified 24 family rows across three common Trial 1 layouts", _sha(payload))
