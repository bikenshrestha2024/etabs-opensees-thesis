"""One detached L5R40 diagnostic. Inspection stops at the solver boundary.

Run from the application root under etabs_env312. No scheduler or launch on import.
Only M5 currently has the matched 96-mode demand and verified profile for this runner.
"""
import argparse
from contextlib import ExitStack
import csv
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time
from unittest.mock import patch

if not __debug__ or os.name!="nt":
    raise RuntimeError("Windows with assertions enabled required")
sys.dont_write_bytecode=True
for key in ("MKL_NUM_THREADS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
os.environ.pop("KMP_DUPLICATE_LIB_OK",None)
os.environ["OPENSEES_LINTEL_FY_MPA"]="550"
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]
APP=Path.cwd().resolve()
STUDY=HERE.parent
BASE=OUT/"Depth650_4000"
OLD=BASE/"Cases/Nonlinear_Queue"
MATRIX=HERE/"Matrix.json"
PROFILE=STUDY/"Adapter/L5R40"
ENGINE=OUT/"Study40/Lower5/Engine"
CHECKS=BASE/"Build/QuickChecks.csv"
PEAKS=STUDY/"Components/L5R40/Peaks.csv"
GiB=2**30
assert APP.parent/"outputs/Study42/Trials"==HERE
assert Path(sys.executable).resolve()==Path("D:/condaenvs/etabs_env312/python.exe").resolve()
scratch=HERE/"Scratch"
assert scratch.resolve()==scratch
scratch.mkdir(exist_ok=True)
for key in ("MPLCONFIGDIR","TEMP","TMP","TMPDIR"):
    os.environ[key]=str(scratch)
sys.path[:0]=[str(PROFILE.parent),str(APP)]

def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()

def check(path,digest):
    assert sha(path)==digest,path

def read(path):
    return json.loads(path.read_bytes())

def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as fp:
        return list(csv.DictReader(fp))

def write(path,data):
    assert path.resolve()==path and path.is_relative_to(HERE)
    with path.open("x",encoding="utf8",newline="\n") as fp:
        json.dump(data,fp,sort_keys=True,indent=2,allow_nan=False)
        fp.write("\n")

def holds():
    check(OLD/"20261227_215741/Status.json","c7ca51e96cb00d65613408820fc1c988a06a44f5176c6567f9e5fbf0142fd277")
    check(OUT/"Study36/DispatcherPaused.json","9f7671846130696a633173245a5afece1de5a2a1b8aae9ade164ad1f60c34f6f")
    for queue in (OLD,OUT/"Study33/TrialF/Cases/Nonlinear_Queue"):
        check(queue/"PAUSE_STARTS","ed21869b794dedec19b1d3fd8149291fb00b5c5144b13fab4c5dd5e5fcc66175")
    for folder in (HERE,OUT/"Study40/Studio",STUDY/"Kocaeli"):
        assert not any((folder/name).exists() for name in ("Pause","STOP","PAUSE_STARTS")),folder

def select(case_id):
    holds()
    check(MATRIX,"067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea")
    check(CHECKS,"1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62")
    check(PROFILE.parent/"matched_sections.py","39646047272ba87ab0710a12fada008d3013a07be1bce63241e268260d2cb875")
    check(PROFILE/"Verified.json","fa9557f833bfbf54d0ac06b75c59e36c3de092bb47340c3a9d3c7e1ebc035a23")
    check(PEAKS,"c25d33d65002f21ca05294f95ff2f2c76fbbec1e5c02d13db3451497574c4a36")
    jobs=read(MATRIX)
    assert len(jobs)==len({j["id"] for j in jobs})==133
    job,=[j for j in jobs if j["id"]==case_id]
    assert job["study"]=="L5R40" and job["layout"]=="M5" and job["enable"] is False,"Only verified L5 M5 diagnostics"
    assert job["plate_schedule_mm"]==[55]*5+[36]*20
    pack=read(PROFILE/"Verified.json")
    assert pack["verified_commands"] is True and pack["layout"]==job["layout"]
    assert job["frame_sha256"]==pack["mechanical_frame_sha256"]
    assert (pack["beams"],pack["columns"],pack["headers"],pack["piers"],pack["pier_shells"])==(3300,450,100,225,3200)
    for field in ("model_sha256","config_sha256"):
        assert job[field]==pack[field]
    check(OUT/"Study40/Frames/Tables/Digest.json",job["design_table_sha256"])
    p=job["plan"]
    event,axis,part=p["event"],p["orientation"],p["peak_part"]
    assert p["level"]=="NONLINEAR_RC" and p["peak_window"] and p["modes"]==96 and axis in ("XY","YX")
    assert case_id==f"L5R40_M5_{event.replace(' ','-')}_{axis}_ULS_{part}"
    assert p["dt_s"]==.0025 and p["tolerance"]==1e-7 and p["beam_axial"]==1e-5
    assert p["damping_percent"]==2.5 and p["scale"]==1 and p["limit_state"]=="ULS"
    assert p["cd"] is p["alpha"] is None and p["braces"]=="BUCKLING"
    assert p["coupling_beams"]=="HINGE" and p["hinge_pinching"]=="TESTED" and p["hinge_stiffness"]==20
    assert p["reinforcement"]=="DESIGNED" and p["wall_boundaries"]=="ALL_ENDS"
    r,=[r for r in rows(CHECKS) if (r["layout"],r["event"],r["orientation"],int(r["part"]))==("M5",event,axis,part)]
    assert job["intervals_sha256"]==r["intervals_sha256"]
    assert p["start_s"]==float(r["start_s"]) and p["duration_s"]==float(r["duration_s"])
    index,=(BASE/"Cases/M5").rglob("Linked_Motions.json")
    info=read(index)
    assert info["identity"]["model_sha256"]==r["model_sha256"]
    pair=[t for t in info["records"] if t["event"]==event]
    assert [t["component"] for t in pair]==["A","B"]
    for t,direction in zip(pair,"xy" if axis=="XY" else "yx",strict=True):
        check(index.parent/(t["content_hash"]+".txt"),job["motion_"+direction+"_sha256"])
        assert t["content_hash"]==job["motion_"+direction+"_sha256"]
        assert t["source_sha256"]==job["source_"+direction+"_sha256"]
        check(Path(t["source"]),t["source_sha256"])
    return job,pair

def resources():
    class Mem(ctypes.Structure):
        _fields_=[("size",ctypes.c_uint32),("load",ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ("phys","free","commit","commitFree","virt","vfree","extended")]
    m=Mem()
    m.size=ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.free/GiB,m.commitFree/GiB,shutil.disk_usage(HERE).free/GiB

def _sample():
    holds()
    pin=read(OUT/"Study36/DispatcherPaused.json")
    dispatcher=psutil.Process(pin["dispatcher"])
    assert dispatcher.status()==psutil.STATUS_STOPPED and dispatcher.create_time()==pin["created"]
    active={p.pid:p for p in dispatcher.children()}
    assert set(active)<=set(map(int,pin["children"]))
    def include(pid,started):
        if psutil.pid_exists(pid):
            p=psutil.Process(pid)
            assert p.create_time()==started,"PID identity changed"
            active[pid]=p
    old=read(OUT/"Study21/WatchOnce.json")
    include(old["pid"],old["started"])
    approvals=[read(f) for f in (STUDY/"Kocaeli").glob("*_admission_*.json")]
    assert any(j["pid"]==25900 and j["created"]==1798567555.046156 for j in approvals)
    for j in approvals:
        include(j["pid"],j["created"])
    control=OUT/"Study40/Studio/Batch.lock"
    known_control=[]
    if control.is_file():
        assert int(control.read_text().strip())==2456
        group=psutil.Process(2456)
        assert group.create_time()==1798562984.6878614
        known_control=[p for p in [group,*group.children(recursive=True)] if p.name().lower() in {"python.exe","pythonw.exe"}]
    elastic={}
    for file in sorted((STUDY/"L5").glob("M*/Elastic/*Resources.json")):
        entry=read(file)
        pid=entry["pid"]
        if psutil.pid_exists(pid):
            parent=psutil.Process(pid)
            assert parent.create_time()==entry["started"],"Elastic PID identity changed"
            elastic[pid]=[p for p in [parent,*parent.children(recursive=True)]
                          if p.name().lower() in {"python.exe","pythonw.exe"}]
            assert elastic[pid] and pid not in active
    growth=commit=0.
    for worker in active.values():
        m=worker.memory_info()
        growth+=max(0.,2.5-m.rss/GiB)
        commit+=max(0.,3.-m.private/GiB)
    for processes in ([known_control] if known_control else [])+list(elastic.values()):
        use=[p.memory_info() for p in processes]
        growth+=max(0.,2.5-sum(m.rss for m in use)/GiB)
        commit+=max(0.,3.-sum(m.private for m in use)/GiB)
    slots=len(active)+bool(known_control)+len(elastic)+1
    cpu=psutil.cpu_percent(interval=1)
    physical=psutil.cpu_count(logical=False)
    ram,free,disk=resources()
    rec=dict(utc=time.time(),workers=sorted(active),C36=sorted(p.pid for p in known_control),
             elastic={str(pid):sorted(p.pid for p in workers)for pid,workers in elastic.items()},slots=slots,
             physical=physical,cpu=cpu,ram=ram,commit=free,disk=disk,projected_ram=ram-2.5-growth,projected_commit=free-3.-commit)
    print("Resources",json.dumps(rec,sort_keys=True),flush=True)
    if (not physical or slots>min(7,physical) or cpu>100*(physical-1)/physical
            or disk<18 or ram<4.25 or free<5 or rec["projected_ram"]<2.5 or rec["projected_commit"]<3):
        raise SystemExit(2)
    return rec

def sample():
    try:
        return _sample()
    except (psutil.NoSuchProcess,psutil.AccessDenied,json.JSONDecodeError) as exc:
        print("Resource sample unavailable",type(exc).__name__,flush=True)
        raise SystemExit(2) from exc

class Inspected(BaseException):
    pass

def execute(job,records,target,dry):
    from matched_sections import runtime
    from tools.preview50_wall import step_cuts
    plan=job["plan"]
    axis=plan["orientation"]
    assert target.resolve()==target and target.is_relative_to(HERE) and not target.exists()
    with runtime("L5R40","M5",PROFILE,outputs=OUT) as ctx:
        from components.model import common_sections,lintel_demand_opensees as header
        from components.ui.opensees_studio_case import load_case
        from components.nonlinear_time_history import building_exploratory as building,peak_window,wall_coupling_checks as wall
        from components.nonlinear_time_history.batch_execution import _native_worker_environment
        assert _native_worker_environment()==dict(os.environ)
        engine=ctx.runner
        case=load_case(ctx.arm.case)
        assert case.can_launch_analyses and case.model_sha256==job["model_sha256"] and case.config_sha256==job["config_sha256"]
        assert not ctx.arm.cfg["outrigger_layout"]["damped"] and ctx.arm.cfg["outrigger_layout"]["variant"]=="M5"
        assert common_sections.case_differences(case.root)==["Steel plates in the walls: 36 mm and 55 mm instead of 36 mm"]
        assert ctx.arm.cfg["core_trial"]["plate_schedule_mm"]==job["plate_schedule_mm"]
        assert engine.coupling_demand(case,"ULS")==ctx.arm.header
        check(ctx.arm.header,read(PROFILE/"Verified.json")["header_sha256"])
        intervals=APP/peak_window.STUDY
        check(intervals/"Intervals.json",job["intervals_sha256"])
        with patch.object(peak_window,"STUDY",str(intervals)):
            piece=peak_window.published_piece(plan["event"],axis,plan["peak_part"],records)
        assert all(piece[k]==plan[k] for k in ("start_s","duration_s"))
        oriented=records if axis=="XY" else records[::-1]
        if not dry:
            sample()  # Recheck after model preparation, before creating the single-use result folder.
        target.mkdir(parents=True)
        folder=target/f"M5_{plan['event'].replace(' ','-')}_{axis}_ULS_{plan['peak_part']}"
        folder.mkdir()
        print("[OUTPUT]",folder,flush=True)
        # The generic Studio guard intentionally permits only the stock P36 schedule.
        # Use its lower-level RC solver on this independently verified L5 model.
        card=dict(numerical_sizing_sha256=None,device_basis="NO_DEVICES",other_sections=[],linear_reference=None,
                  plan=plan,scope=engine.SCOPE,layout="M5",storeys=ctx.arm.cfg["outrigger_layout"].get("storeys"),devices=[],
                  model_sha256=case.model_sha256,config_sha256=case.config_sha256,source_edb_sha256=case.source_edb_sha256,
                  sizing_sha256=None,records=[{k:r[k] for k in ("event","component","dt","duration","source_sha256")} for r in oriented])
        write(folder/"Inputs.json",card)
        inputs=sha(folder/"Inputs.json")
        bound=step_cuts._identity(job,inputs)
        original=building.run
        native=wall.PierForces.sample
        recorder=None
        def gate(cfg):
            nonlocal recorder
            assert Path(cfg["output_dir"])==folder/"NONLINEAR_RC" and Path(cfg["live_control_folder"])==folder/"Control"
            assert Path(cfg["model_folder"]).resolve()==ctx.arm.case and cfg["expected_model_sha256"]==job["model_sha256"]
            assert cfg["pair_id"]==plan["event"] and cfg["orientations"]==[axis]
            assert cfg["record_start_s"]==plan["start_s"] and cfg["duration_s"]==plan["duration_s"]
            assert cfg["supplemental_fvd"]==dict(devices=[],host_policy="REPLACE")
            assert read(folder/"Nonlinear_RC_Config.json")==cfg
            for field,rec in zip(("x_path","y_path"),records,strict=True):
                check(Path(cfg[field]),rec["source_sha256"])
            for field,key in (("reinforcement_design","expected_reinforcement_sha256"),("wall_boundary_manifest","expected_boundary_sha256")):
                path=Path(cfg[field])
                assert path.parent==folder and read(path)==read(PROFILE/path.name)
                check(path,cfg[key])
            assert cfg["expected_reinforcement_sha256"]==ctx.schedule_sha256
            strength=folder/"Coupling_Beam_Strength.json"
            check(strength,cfg["coupling_beam_demand_sha256"])
            assert read(strength)==ctx.strength
            assert cfg["dt_s"]==.0025 and cfg["scale"]==1 and cfg["beam_axial_stiffness_ratio"]==1e-5
            assert cfg["inherent_damping_ratio"]==.025 and cfg["transient_system"]=="Pardiso"
            assert cfg["convergence_tolerance"]==1e-7 and cfg["final_relaxed_tolerance"] is None
            assert cfg["brace_model"]=="BUCKLING"
            assert all(cfg[k] for k in ("base_motion_audit","all_members_nonlinear","member_histories","full_recorders","energy_balance","wall_coupling_checks"))
            assert os.environ["OPENSEES_SUPPORT_CASE"]=="PHYSICAL_32" and os.environ["OPENSEES_SEISMIC_MASS_POLICY"]=="SOURCE_DISTRIBUTED"
            assert os.environ["OPENSEES_GRAVITY_PROFILE"]=="SEISMIC_SOURCE"
            paths={"output_dir","live_control_folder","wall_boundary_manifest","reinforcement_design","x_path","y_path","model_folder"}
            identity=dict(binding=bound,job=job,engine_sha256=sha(Path(engine.__file__)),solver_sha256=sha(Path(building.__file__)),
                          hook_sha256=sha(Path(step_cuts.__file__)),script_sha256=sha(Path(__file__)),matrix_sha256=sha(MATRIX),
                          profile_sha256=sha(PROFILE/"Verified.json"),cuts=375,actions_per_cut=24,
                          config={k:v for k,v in cfg.items() if k not in paths},records=card["records"],
                          elastic_flags=[r for r in rows(PEAKS) if r["status"]=="ABOVE REFERENCE"],
                          scope="Diagnostic only. Elastic shear and torsion exceed the beam reference. No member approval.")
            write(target/"Identity.json",identity)
            print("Verified at solver boundary",job["id"],bound["job_sha256"],inputs,flush=True)
            if dry:
                raise Inspected
            assert identity==read(HERE/"InspectedV2"/job["id"]/"Identity.json")
            holds()
            with ExitStack() as stack:
                def sample_pier(obj,t,*,shared=None):
                    nonlocal recorder
                    assert shared is not None and not shared
                    if recorder is None:
                        recorder=stack.enter_context(step_cuts.Recorder(folder/"SignedCuts",job,inputs,obj))
                    assert recorder.p is obj
                    result=native(obj,t,shared=shared)
                    recorder.capture(t,shared)
                    return result
                stack.enter_context(patch.object(wall.PierForces,"sample",sample_pier))
                summary=original(cfg)
                assert recorder is not None
            assert recorder.receipt_sha256
            write(target/"Capture.json",dict(receipt_sha256=recorder.receipt_sha256,states=recorder.states,binding=bound))
            return summary
        with patch.object(building,"run",gate),patch.object(header,"run_lintel_demand",side_effect=RuntimeError("No extra header solve")):
            try:
                result=engine.run_nonlinear_rc(case,plan,[],oriented,folder)
            except Inspected:
                assert dry
                return
        assert not dry and result["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
        write(folder/"Completed.json",result)
        data=folder/"NONLINEAR_RC"/axis
        summary=read(data/"Case_Summary.json")
        gate_info=summary["completion_gate"]
        assert gate_info==result["summary"]["cases"][0]["completion_gate"]
        assert gate_info["status"]=="TRUNCATED_DIAGNOSTIC" and not gate_info["full_record_completed"]
        assert gate_info["accepted_states"]==recorder.states and gate_info["time_monotonic"] and gate_info["accepted_channels_finite"]
        assert summary["model_sha256"]==job["model_sha256"] and summary["pair_id"]==plan["event"] and summary["orientation"]==axis
        assert summary["diagnostics"]["accepted_test_tolerance"]<=1e-7 and not summary["diagnostics"].get("relaxed_tolerance_steps")
        assert summary["diagnostics"]["final_relaxed_tolerance"] is None
        assert read(data/"Energy_Balance.json")["status"]=="PASS"
        idx=read(data/"Full_Recorder_Index.json")
        assert idx["samples"]==recorder.states and idx["status"]=="COMPLETE" and not idx["unread_elements"] and not idx["unavailable_responses"]
        assert len(idx["wall_shell_tags"])==3200 and len(idx["coupling_hinges"])==100
        clock=[float(r["time_s"]) for r in rows(data/f"BaseShear_RoofDisplacement_{axis}.csv")]
        signed=step_cuts.verify(folder/"SignedCuts",job,inputs,clock,read(data/"Wall_Pier_Section_Forces.json"),read(target/"Capture.json")["receipt_sha256"])
        assert signed["states"]==recorder.states and signed["peak_matches"]==375
        write(target/"Finished.json",dict(run=folder.name,gate=gate_info,completed_sha256=sha(folder/"Completed.json"),
             signed=signed,member_sha256=sha(data/"Member_History.f32"),identity_sha256=sha(target/"Identity.json"),
             scope="Finished diagnostic only. The elastic beam alert remains open."))
        print("Finished",job["id"],signed,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--resources",action="store_true")
    group.add_argument("--run-one",action="store_true")
    opt=parser.parse_args()
    job,pair=select(opt.job)
    target=HERE/"Runs"/opt.job
    dry=HERE/"InspectedV2"/opt.job
    assert not target.exists() and target.resolve()==target
    if opt.resources:
        sample()
        return
    if not opt.run_one:
        if (dry/"Identity.json").is_file():
            old=read(dry/"Identity.json")
            assert old["job"]==job and old["script_sha256"]==sha(Path(__file__))
            print("Inspected earlier",opt.job,old["binding"]["inputs_sha256"])
            return
        execute(job,pair,dry,True)
        return
    import msvcrt
    preflight=read(dry/"Identity.json")
    assert preflight["job"]==job and preflight["script_sha256"]==sha(Path(__file__))
    with (HERE/"L5SingleCase.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        shared=STUDY/"Admission.lock"
        assert shared.resolve()==shared
        with shared.open("a+b") as gate:
            gate.seek(0)
            try:
                msvcrt.locking(gate.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc:
                print("An elastic or trial admission is in progress.",flush=True)
                raise SystemExit(2) from exc
            samples=[]
            for i in range(3):
                if i:
                    time.sleep(30)
                assert not target.exists()
                samples.append(sample())
            if any(r[k]!=samples[0][k] for r in samples for k in ("workers","C36","elastic")):
                print("Worker inventory changed during sampling.",flush=True)
                raise SystemExit(2)
            assert select(opt.job)==(job,pair) and not target.exists()
            write(HERE/f"{opt.job}_admission_{time.time_ns()}.json",dict(pid=os.getpid(),created=psutil.Process().create_time(),samples=samples))
        execute(job,pair,target,False)

if __name__=="__main__":
    main()
