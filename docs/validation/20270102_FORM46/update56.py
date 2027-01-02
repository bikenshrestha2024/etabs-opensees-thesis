"""Closed Trial 3 increments. [REF docs/source/docs/validation/20270102_FORM46/update56.py.md]"""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]),str(HERE),str(HERE.parent/"20261231_FINAL_RUNS")]
import native54
import study55
import saved_evidence
from components.sections import fvd_building_sizing
from components.ui import acceptance46, size_results, strain46, transfer_walls

RUN = "OutriggerBeamsT3_M3_Hector-Mine_YX_ULS_2"


def _read(path):
    return json.loads(path.read_bytes())


def _require(ok, label):
    if not ok:
        raise ValueError("Signed increment mismatch in "+label)


def _installed(root, identity, folder):
    """Resolve the schedule by the archived job's digests. [REF docs/source/docs/validation/20270102_FORM46/update56.py.md]"""
    job = identity["job"]
    layout = job["layout"]
    matches = [root/name for name in (".", "Line_Bars", "Pair_Bars")
               if (root/name/"Setup.json").is_file()
               and study55._sha(root/name/"Setup.json") == identity["setup_sha256"]]
    _require(len(matches) == 1, "unique reinforcement setup")
    setup = _read(matches[0]/"Setup.json")
    bars = matches[0]/"Bars"/layout
    _require(study55._sha(bars/"Verified.json") == identity["bars_sha256"], "verified bars")
    verified = _read(bars/"Verified.json")
    _require(setup["study"] == verified["study"] == job["study"] == "OutriggerBeamsT3"
             and verified["layout"] == layout and setup["table_sha256"] == job["design_table_sha256"]
             and setup["frame_sha256"] == job["frame_sha256"] == verified["mechanical_frame_sha256"]
             and all(setup["cases"][layout][k] == verified[k] == job[k] == identity["binding"][k]
                     for k in ("model_sha256", "config_sha256")), "reinforcement job")
    name = "Reinforcement_Design.json"
    _require(study55._sha(folder/name) == study55._sha(bars/name) == verified["sha256"][name]
             == identity["config"]["expected_reinforcement_sha256"], "installed reinforcement")


def _closed(outputs, data, run):
    row, = [r for r in data["Response"] if r["run"]==run]
    layout, event, axis = row["layout"],row["event"],row["direction"]
    pairs = fvd_building_sizing._pairs(outputs/"Depth650_4000/Cases")
    token = event.replace(" ", "-")
    _require(event in pairs and layout in {f"M{i}" for i in range(7)} and axis in ("XY","YX")
             and row["part"] in ("1","2") and run==f'OutriggerBeamsT3_{layout}_{token}_{axis}_ULS_{row["part"]}', "window")
    label = f'final_{layout}_{token}_{axis}_{row["part"]}'
    root = outputs/"OutriggerBeams/T3/Nonlinear_M0_M6"
    top = root/"Runs"/run
    folder = top/run.removeprefix("OutriggerBeamsT3_")
    i = _read(top/"Identity.json")
    job = i["job"]
    j = i["binding"]
    plan = job["plan"]
    _require(job["id"] == j["job"] == run and job["layout"] == layout
             and plan["event"] == j["event"] == event and plan["orientation"] == axis
             and plan["peak_part"] == int(row["part"]) and plan["limit_state"] == "ULS"
             and plan["start_s"] == j["start_s"] == float(row["start_s"])
             and plan["duration_s"] == j["duration_s"] == float(row["length_s"]), "job identity")
    receipt = folder/"SignedCuts/Receipt.json"
    capture = _read(top/"Capture.json")
    end = _read(top/"Finished.json")
    marker = root/"Published"/(label+".json")
    published = _read(marker) if marker.is_file() else None
    if published is not None:
        archive = published["archive"]
        page_name = f'{layout}_{event.replace(" ", "_")}_{axis}' + ("" if row["part"]=="1" else "_"+row["part"])
        prefix, _, suffix = published["page"].partition("_")
        _require(prefix.isdigit() and suffix==page_name and archive["name"]==label+".zip"
                 and archive["event"]==event and archive["axis"]==axis
                 and archive["model"]==j["model_sha256"] and archive["member_sha256"]==end["member_sha256"]
                 and archive["states"]==capture["states"], "published archive")
    _require(end["identity_sha256"] == study55._sha(top/"Identity.json") and end["run"] == folder.name
             and capture["binding"]==j==_read(receipt)["identity"] and study55._sha(receipt)==capture["receipt_sha256"]
             and study55._sha(folder/"Inputs.json")==j["inputs_sha256"]
             and hashlib.sha256(json.dumps(job,sort_keys=True,separators=(",",":")).encode()).hexdigest()==j["job_sha256"],
             "closed source")
    _installed(root, i, folder)
    pair = pairs[event]
    _require([study55._sha(Path(r["samples_path"])) for r in (pair[::-1] if axis=="YX" else pair)]==[job["motion_x_sha256"],job["motion_y_sha256"]]
             and [r["source_sha256"] for r in _read(folder/"Inputs.json")["records"]]==[job["source_x_sha256"],job["source_y_sha256"]],
             "source and applied motion")
    subset = {k:[r for r in data[k] if r["run"]==run] for k in ("Response","Checks","Dampers")}
    row, = subset["Response"]
    checks = []
    published_use = {r["check"]:float(r["use"]) for r in subset["Checks"]}
    # M2 uses dampers without steel braces. Only M4 and M6 carry both systems.
    _require(len(published_use)==len(subset["Checks"])==22+2*(layout not in ("M0","M2"))+2*bool(subset["Dampers"])
             and bool(subset["Dampers"])==(layout in ("M2","M4","M6"))
             and all(math.isfinite(v) and v>=0 for v in published_use.values()), "summary")
    if published is not None:
        page = HERE.parent/"20261231_FINAL_RUNS/QuickResults/Runs"/published["page"]
        with (page/"Checks.csv").open(encoding="utf-8-sig",newline="") as stream:
            checks = list(csv.DictReader(stream))
        use = {r["check"]:float(r["use"]) for r in checks if r["counts"]=="decides"}
        _require(len(use)>=18 and len(published_use)==len(use)+4 and len(checks)==len({r["check"] for r in checks})
                 and set(published_use)-set(use)=={"both_axes_use","axial_use","joint_shear","wall_concrete_share"}
                 and all(math.isclose(float(r["use"]),published_use[r["check"]],abs_tol=.0000051)
                         for r in checks if r["check"] in published_use), "project checks")
    d = folder/"NONLINEAR_RC"/axis
    case = _read(d/"Case_Summary.json")
    diag = case["diagnostics"]
    _require(case["status"]=="COMPLETED_TRUNCATED_TRIAL" and case["energy_balance_status"]=="PASS"
             and case["record_start_s"]==float(row["start_s"]) and not _read(d/"Full_Recorder_Index.json")["unread_elements"]
             and diag["accepted_steps"]+1==capture["states"]==end["gate"]["accepted_states"]
             and diag["accepted_test_tolerance"]==1e-7 and diag["final_relaxed_tolerance"] is None
             and diag.get("failed_attempts",0)==diag.get("bisections",0),"completion")
    return top, row, acceptance46._hash(subset), checks


def build(outputs, dest, run=RUN):
    """Write only the incremental review archive. [REF docs/source/docs/validation/20270102_FORM46/update56.py.md]"""
    top,row,summary,checks = _closed(outputs,size_results.read(size_results.FOLDER),run)
    folder = top/run.removeprefix("OutriggerBeamsT3_")
    native = native54.scan(top,row)
    w = {"Run":run,"Identity SHA256":native["identity"],"Model SHA256":native["model"],
         "States":native["states"],"Design SHA256":native["design"],"Layout":row["layout"]}
    walls, beams = [], []
    saved_evidence._wall_evidence(folder, [], walls)
    saved_evidence._other_evidence(folder, [], beams)
    _require(len(walls)==225 and len(beams)==100, "pier and beam coverage")
    wall = {r["Pier"]:r for r in transfer_walls.evaluate([dict(x,run=run) for x in walls])}
    beam = {x["beam"]:strain46.coupling_row(x) for x in beams}
    root = outputs/"OutriggerBeams/T3"
    record = study55._one(root,run,w,wall,beam,{})
    transfer = dict(run=run,walls=walls,beams=beams,identity=native["identity"],members=record["member"],cuts=record["cuts"])
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        devices = [{"Device":x[0],"Force (kN)":x[1],"Run":run} for x in native["other"]["devices"]]
        motion = study55._more(root,Path(scratch),w,{"FVD verification":devices})
    motion["chords"] = study55._chords(root,run,record)
    obj = dict(native=native,transfer=transfer,record=record,motion=motion,summary=summary,
               checks=hashlib.sha256(json.dumps(checks,sort_keys=True).encode()).hexdigest() if checks else None)
    with dest.open("xb") as f:
        f.write(gzip.compress(json.dumps(obj,separators=(",",":"),allow_nan=False).encode(),mtime=0))
    print(study55._sha(dest))


if __name__=="__main__":
    build(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])
