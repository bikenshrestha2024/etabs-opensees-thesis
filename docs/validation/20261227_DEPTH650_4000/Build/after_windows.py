"""Evaluate a completed Depth650 quick batch before releasing the full Northridge pair as XY and as YX."""
from __future__ import annotations

from collections import Counter
import csv
import hashlib
import math
import os
import re
import sys
import subprocess
from pathlib import Path

import quick_gui as study
import queue_audit as audit
from components.ui import studio_damped_nltha as gui
from components.ui.opensees_studio_inputs import _linked_motions

HERE = Path(__file__).resolve().parent


def screen(state, rows, expected):
    if (state["status"] != "FINISHED" or len(rows) != 133 or len(expected) != 133
            or Counter(x["status"] for x in state["jobs"]) != {"DONE": 133}):
        return "Waiting for all 133 jobs to finish successfully"
    keys = ["rank","layout","event","orientation","part","start_s","end_s","duration_s","model_sha256"]
    for row, plan in zip(rows, expected, strict=True):
        if any(row[k] != plan[k] for k in keys):
            return "Wrong layout, record, part, interval or model"
        if (row["job"] != "DONE" or row["screen"] != "MEMBER_SCREEN_ONLY" or row["flags"] != 0
                or not row["governing"] or not 0 <= float(row["peak_use"]) <= 1
                or not math.isclose(float(row["reached_s"]),float(plan["duration_s"]), abs_tol=1e-8)):
            return "Missing evidence or an exceedance in " + row["layout"] + ", rank " + row["rank"]
    return ""


def verify_pair(case, name, signatures):
    rows = [x for x in _linked_motions(case) if x["event"] == "Northridge"]
    audit.check([(x["component"],x["source_sha256"]) for x in rows] ==
                [(key,signatures[name,key]) for key in "AB"], name+" Northridge source changed")


def full_jobs(digest=None):
    options = dict(peak_window=False, level="NONLINEAR_RC", duration_s=0., start_s=0.,
                   reinforcement="DESIGNED", limit_state="ULS", tolerance=1.e-7, dt_s=.0025,
                   damping_percent=2.5, hinge_pinching="TESTED", beam_axial=1.e-5, braces="BUCKLING")
    targets = [study.runner.make_plan(event="Northridge",orientation=axis,**options) for axis in ("XY","YX")]
    cases, holds = [], []
    designs = audit.rows("InstalledDesigns.csv")
    signatures = {(r["layout"], r["axis"]): r["source_sha256"] for r in audit.rows("LinkedPairs.csv")
                  if r["event"] == "Northridge"}
    audit.check([r["layout"] for r in designs] == [f"M{i}" for i in range(7)], "layout set")
    for row in designs:
        name = row["layout"]
        case = study.load_case(study.root / name)
        study.common_sections.require_current(case.root)
        audit.check(case.can_launch_analyses and case.model_sha256 == row["model_sha256"] and
                    case.config_sha256 == row["config_sha256"], name + " source changed")
        schedule = study.bars.latest_design(case.root,case.model_sha256)
        audit.check(schedule and hashlib.sha256(schedule.read_bytes()).hexdigest() == row["design_sha256"],
                    name + " reinforcement changed")
        verify_pair(case, name, signatures)
        if int(row["devices"]):
            review = study.read(study._receipt(case))
            if digest:
                review = [study.runner._depth650_full_review(case,review,target,digest) for target in targets][0]
            try:
                legs = study.runner.select_devices(case,review,cd=None,cd_factor=1.)
            except ValueError:
                holds.append(name)
                continue
            study.runner._verify_nominated_locations(case, name, legs)
            audit.check(len(legs)==int(row["devices"]) and
                        all(x["parameters"]["Cd"]==5200 and x["parameters"]["alpha"]==.4 and
                            x["parameters"]["K"]==362478.46104403114 and not x["parameters"].get("LGap",0)
                            for x in legs), "device properties changed")
        cases.append((name,case.root,case.model_sha256))
    audit.check(not holds, "No eligible linked FVD sizing for "+", ".join(holds))
    jobs = gui.make_jobs(cases, ["Northridge"], ("XY","YX"), options)
    audit.check(len(jobs) == 14 and len(gui.still_needed(jobs))==14, "existing or incomplete full-record jobs")
    audit.check(not gui.live_queues(study.root), "another queue is already running")
    return jobs


def numerical_sizing(batch, folder):
    """Screen the proposed family without altering the current FVD receipts."""
    from concurrent.futures import ProcessPoolExecutor
    from components.sections import fvd_building_sizing as sizing
    from components.nonlinear_time_history import peak_window
    from components.shared.file_hashing import sha256_file

    expected = {(r["layout"], r["event"], r["axis"]): r["source_sha256"] for r in audit.rows("LinkedPairs.csv")}
    designs = {r["layout"]: r for r in audit.rows("InstalledDesigns.csv")}
    sources, jobs, motions = {}, [], {}
    for name in ("M2","M4","M6"):
        case = study.load_case(study.root/name)
        study.common_sections.require_current(case.root)
        design = study.bars.latest_design(case.root,case.model_sha256)
        review = study.read(study._receipt(case))
        audit.check(case.can_launch_analyses and case.model_sha256 == designs[name]["model_sha256"]
                    and case.config_sha256 == designs[name]["config_sha256"]
                    and design and sha256_file(design)==designs[name]["design_sha256"]
                    and review["grid"]==[] and review["active"] is False, name+" proposal or inputs changed")
        sources[name] = dict(model=case.model_sha256, config=case.config_sha256, design=sha256_file(design),
                             links=review["proposed"])
        records = _linked_motions(case)
        signatures = {x["event"]+"/"+x["component"]:x["source_sha256"] for x in records}
        audit.check(len(signatures)==len(records)==16 and (not motions or motions==signatures)
                    and all(expected[name,x["event"],x["component"]]==x["source_sha256"] for x in records),
                    name+" check all paired records")
        motions = signatures
        dest = folder/"SizingModes"/name
        for event in peak_window.STUDIED:
            pair = [x for x in records if x["event"]==event]
            audit.check([x["component"] for x in pair]==["A","B"] and pair[0]["dt"]==pair[1]["dt"],
                        name+" "+event+" record mismatch")
            jobs.extend((str(dest),event,axis,pair,5200,factor)
                        for axis in ("XY","YX") for factor in (.85,1.,1.15))
        audit.check(not (folder/"STOP").exists() and not gui.live_queues(study.root),"Stop or another queue")
        print("Building modes for",name,flush=True)
        subprocess.run([sys.executable,"-B","-u","-m","components.sections.fvd_building_sizing",
                        str(case.root),str(dest),"--modes-only"], check=True)
        basis = sizing._study_basis(case,dest)
        audit.check(basis["modes"]==96 and len(basis["mass_percent"])==2 and
                    all(math.isfinite(v) and v>=90 for v in basis["mass_percent"]) and
                    len(basis["links"])==int(designs[name]["devices"]),name+" modal coverage")
        sources[name].update(modes=96,mass_percent=basis["mass_percent"],modes_sha256=sha256_file(dest/"Modes.npz"))
    print("Checking damper force and travel",len(jobs),"cases",flush=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        responses = list(pool.map(sizing._one,jobs,chunksize=1))
    grid = study.runner._depth650_rating(responses,peak_window.STUDIED)
    path = folder/"NumericalSizing.json"
    study.atomic_json(path,dict(batch=batch,approval=False,ledger_sha256=sha256_file(folder/"WindowChecks.csv"),
                               sources=sources,motions=motions,responses=responses,grid=grid))
    audit.check(len(grid)==3 and all(x["eligible"] for x in grid),"Damper force or stroke exceeded. Review NumericalSizing.json")
    return sha256_file(path)


def evaluate(batch):
    # The long-running supervisor may have imported modules several days earlier.
    audit.check(re.fullmatch(r"\d{8}_\d{6}",batch),"unexpected quick-check batch")
    subprocess.run([sys.executable,"-B","-u",str(HERE/"after_windows.py"),batch],check=True)


def _evaluate(batch):
    folder = audit.QUEUE / batch
    output = folder / "NorthridgeGate.json"
    if output.exists():
        return
    def save(status, reason):
        study.atomic_json(output, dict(batch=batch, status=status, reason=reason, approval=False))
        print(status,reason,flush=True)
    try:
        state, evidence = audit.reconcile(batch)
        with (folder / "WindowChecks.csv").open("w",encoding="utf8",newline="") as stream:
            w = csv.DictWriter(stream,fieldnames=list(evidence[0]))
            w.writeheader()
            w.writerows(evidence)
        reason = screen(state,evidence,audit.rows("QuickChecks.csv"))
        if reason:
            save("HELD",reason)
            return
        audit.check(not (folder/"STOP").exists(),"Stop requested")
        digest = numerical_sizing(batch,folder)
        jobs = full_jobs(digest)
        if (folder / "STOP").exists():
            save("HELD","Stop requested")
            return
        with (folder / "NorthridgeDispatch.lock").open("x",encoding="utf8") as lock:
            lock.write(batch)
        os.environ["OPENSEES_DEPTH650_RATING_SHA256"] = digest
        process = gui.start_queue(jobs,3)
        save("DISPATCHED",f"Full Northridge XY and YX for seven layouts, Studio process {process.pid}")
    except Exception as exc:
        save("HELD",f"{type(exc).__name__} — {exc}")



if __name__=="__main__":
    audit.check(len(sys.argv)==2 and re.fullmatch(r"\d{8}_\d{6}",sys.argv[1]),"Give the quick-check batch")
    _evaluate(sys.argv[1])
