"""Inspect a matched L5 case. Explicit baseline or TBI96 only, one case, never a queue."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

if not __debug__ or os.name!="nt":
    raise RuntimeError("Use the thesis Windows installation with assertions")
sys.dont_write_bytecode=True
for key in list(os.environ):
    if key.startswith("OPENSEES_"):
        del os.environ[key]
for key in ("MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS","OPENBLAS_NUM_THREADS","OMP_THREAD_LIMIT"):
    os.environ[key]="1"
os.environ.update(MKL_THREADING_LAYER="SEQUENTIAL",PYTHONDONTWRITEBYTECODE="1",OPENSEES_LINTEL_FY_MPA="550")
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]
AD=HERE.parent/"Adapter"
CONTROL=OUT/"Study40/Control"
L5=OUT/"Study40/Lower5"
ENGINE=L5/"Engine"
QUEUE=OUT/"Depth650_4000/Cases/Nonlinear_Queue"
KO=HERE.parent/"Kocaeli"
TRIALS=HERE.parent/"Trials"
RUNS="09_SOFTWARE_DIAGNOSTICS/Run_All_Checks"
PINS="afaa7957095136abdfc07188c3a1e19c5f27f3f1dbb63937236b9aeee4e93f55"
GIB=2**30
BASEJOBS={"GRAVITY","LOAD_PATH","MODAL_ULS"}
SPECTRUM={"IS_INITIAL","COMBINATIONS_ULS","RAYLEIGH_ULS","DRIFT_ULS","MRSM_ULS"}

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open("rb")as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()

def save(path,obj):
    with path.open("x",encoding="utf8",newline="\n")as fp:
        json.dump(obj,fp,indent=2,sort_keys=True,allow_nan=False)
        fp.write("\n")

def code(folder):
    return hashlib.sha256(json.dumps({f.relative_to(folder).as_posix():sha(f)for f in folder.rglob("*.py")
                      if "__pycache__" not in f.parts},sort_keys=True).encode()).hexdigest()

def check(path,expected):
    assert path.resolve()==path and sha(path)==expected,path

def source(layout):
    assert layout in ("M0","M1","M2","M3","M4","M6")
    path=HERE/"l5_inputs.json"
    check(path,PINS)
    pin=read(path)
    for rel,digest in (pin["source"]|pin[layout]).items():
        if rel!="runtime_sha256":
            check(OUT/rel,digest)
    case=HERE.parent/"L5"/layout/"Cases"/layout
    assert code(ENGINE)==pin["code"] and code(case/"OpenSees_Runtime_V118")==pin[layout]["runtime_sha256"]
    return case

def model(layout):
    sys.path[:0]=[str(AD),str(L5/"Header")]
    import matched_sections as a
    import header
    arm=a._arm(OUT,"L5R40",layout)
    from components.model import lintel_beam_hinge as lh,lintel_demand_opensees as ld
    from components.model import damper_hosts as dh,run_all_checks as rc,common_sections as cs
    from components.ui.opensees_studio_case import load_case
    case=load_case(arm.case)
    assert case.can_launch_analyses and case.model_sha256==arm.pin["model"] and case.config_sha256==arm.pin["config"]
    hosts=dh.trial_hosts(case.root,case.model_sha256,case.config_sha256,arm.cfg)
    assert len(hosts)=={"M2":20,"M4":20,"M6":40}.get(layout,0)
    cs._check_inventory(case.root,arm.payload,hosts,arm.cfg)
    expected=dh.find_hosts(case.root,model_sha256=case.model_sha256,config_sha256=case.config_sha256,
                           layout=arm.cfg["outrigger_layout"])
    assert sorted(map(str,hosts))==expected["frames"]
    if hosts:
        review=read(dh.review_path(case.root,case.model_sha256))
        assert all(k["parameters"]==dict(Cd=5200,K=362478.46104403114,alpha=.4)for k in review["proposed"])
    assert all(rc.study_site_values(case.root)[k]==header.TBI[k]for k in ("Z","soil","I","rmu","omegau","omegas"))
    assert lh.linear_coupling_beams(case.root)=="TBI"
    assert ld.lintel_geometry(arm.payload,lh.lintel_objects())==header.GEOMETRY
    names={k:v["beam"]for k,v in arm.diagonal.items()}
    assert len(names)==100 and set(names)==set(lh.lintel_objects())
    ctx=(arm.case,lh.model_identity(arm.case),arm.payload,names,arm.header)
    assert arm.header.resolve()==arm.header and arm.header.is_relative_to(arm.case)
    return arm,expected,ctx

def verify_tbi(ctx,hosts,path):
    import header
    raw=header.verify_raw(ctx,path)
    assert raw["nmodes"]==96 and min(raw["periods_s"])>1/33 and raw["damper_hosts"]==hosts
    assert all(.90<=raw["effective_modal_mass_ratio"][k]<=1.00001 for k in "XY")
    return dict(sha256=sha(path),peak_kN=max(v["vu_kN"]for v in raw["lintels"]),
                count=len(raw["lintels"]),mass=raw["effective_modal_mass_ratio"],modes=96)

def verify_jobs(record,case,build,required):
    assert record["status"]=="FINISHED" and Path(record["export"]).resolve()==case
    assert all(record[k]==build[k]for k in ("model_sha256","config_sha256"))
    assert len(record["jobs"])==len(required) and {j["key"]for j in record["jobs"]}==required
    assert all(j["status"]=="DONE"for j in record["jobs"])

def modal(record,case,build):
    verify_jobs(record,case,build,BASEJOBS)
    name=Path(next(i for i in record["jobs"]if i["key"]=="MODAL_ULS")["output"]).name
    path=case/"04_MODAL/RUNS/ULS"/name/"02_RESULTS/NBC105_Modal_V111.json"
    assert path.resolve()==path and path.is_relative_to(case)
    v=read(path)
    assert v["model_sha256"]==build["model_sha256"] and v["model_config_sha256"]==build["config_sha256"]
    assert v["gravity_profile"]=="SEISMIC_SOURCE" and v["seismic_mass_policy"]=="SOURCE_DISTRIBUTED"
    s=v["selected_support_case_verification"]
    assert s["selected_profile"]=="PHYSICAL_32" and s["actual_supports"]==32 and v["limit_state"]=="ULS"
    assert v["requested_modes"]==v["returned_modes"]==len(v["rows"])==96 and not v["modes_at_or_above_33_Hz"]
    assert all(90<=v["cumulative_U"+k+"_percent"]<=100.0001 and v["U"+k+"_90_percent_reached"]is True for k in "XY")
    return sha(path)

def control_closed():
    check(CONTROL/"Build/BuiltM5.json","42f3cb60e452def6146d169df259f0ce31e64fa57ab88d9b968e5c5e57b89cb8")
    if (OUT/"Study40/Studio/Batch.lock").exists():
        return False
    for phase,expected in (("baseline",BASEJOBS),("spectrum",SPECTRUM)):
        path=CONTROL/"Elastic"/(phase+"Receipt.json")
        if not path.is_file():
            return False
        case=CONTROL/"Cases/M5"
        verify_jobs(read(path),case,read(CONTROL/"Build/BuiltM5.json"),expected)
        assert sum(sha(i)==sha(path)for i in (case/RUNS).glob("*/Status.json"))==1
    return True

def holds():
    check(QUEUE/"20261227_215741/Status.json","c7ca51e96cb00d65613408820fc1c988a06a44f5176c6567f9e5fbf0142fd277")
    check(OUT/"Study36/DispatcherPaused.json","9f7671846130696a633173245a5afece1de5a2a1b8aae9ade164ad1f60c34f6f")
    for folder in (QUEUE,OUT/"Study33/TrialF/Cases/Nonlinear_Queue"):
        check(folder/"PAUSE_STARTS","ed21869b794dedec19b1d3fd8149291fb00b5c5144b13fab4c5dd5e5fcc66175")
    for folder in (HERE, KO, TRIALS,OUT/"Study40/Studio"):
        assert not (folder/"Pause").exists() and not (folder/"STOP").exists()


def worker_table():
    pin=read(OUT/"Study36/DispatcherPaused.json")
    owner=psutil.Process(pin["dispatcher"])
    assert owner.create_time()==pin["created"] and owner.status()==psutil.STATUS_STOPPED
    active={p.pid:p for p in owner.children()}
    assert set(active)<=set(map(int,pin["children"]))
    check(OUT/"Study21/WatchOnce.json","4b668999d0350f7f1459f2203b0ac31fc2f416c9132f8c9abf5ce02f1c59b34e")
    watcher=read(OUT/"Study21/WatchOnce.json")
    if psutil.pid_exists(watcher["pid"]):
        p=psutil.Process(watcher["pid"])
        assert p.create_time()==watcher["started"]
        active[p.pid]=p
    check(KO/"M5_XY_admission_1798567619109759900.json","b46f5b3a5ffd20f7ed3a99936012e67a60b3740d6411a46fde45657345d726a3")
    check(KO/"M5_XY/Identity.json","eaca5494d28186c086cb1b77f41d9b128dc5736b0dd0b3da11c1069978990c5d")
    for path in KO.glob("*_admission_*.json"):
        item=read(path)
        if psutil.pid_exists(item["pid"]):
            p=psutil.Process(item["pid"])
            assert p.create_time()==item["created"] and any(Path(x).name=="isolated.py" for x in p.cmdline())
            for worker in [p,*p.children(recursive=True)]:
                # Windows accounts for the console host in available RAM already.
                # Only the actual solver and its compute children reserve future growth.
                if worker.pid!=p.pid and worker.name().casefold()=="conhost.exe":
                    continue
                active[worker.pid]=worker
        elif path.name.startswith("M5_XY_"):
            assert not any((KO/"M5_XY").glob("M*/NONLINEAR_RC/XY/*.out.part")), "Cannot verify running M5 XY worker"
    include_admitted(TRIALS,active)
    return active

def include_admitted(folder,active):
    for path in folder.glob("*_admission_*.json"):
        info=read(path)
        pid=info["pid"]
        if psutil.pid_exists(pid):
            p=psutil.Process(pid)
            if p.create_time()!=info["created"]:
                raise RuntimeError("Trial worker PID has been reused")
            active[p.pid]=p


def batch_gate(folder,deadline,name="BatchGate.lock"):
    import msvcrt
    path=folder/name
    assert path.resolve()==path
    while True:
        fp=path.open("a+b")
        try:
            fp.seek(0)
            msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            fp.close()
            if time.monotonic()>=deadline:
                raise SystemExit("Concurrent admission holds "+name)
            time.sleep(min(15,max(0,deadline-time.monotonic())))
            holds()
        else:
            return fp


def sample():
    holds()
    assert control_closed(),"C36 or Studio batch remains active"
    active=worker_table()
    class Mem(ctypes.Structure):
        _fields_=[("size",ctypes.c_uint32),("load",ctypes.c_uint32)]+[(k,ctypes.c_uint64)
                 for k in ("phys","free","commit","commitFree","virt","vfree","extended")]
    m=Mem()
    m.size=ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    ram,free,disk=m.free/GIB,m.commitFree/GIB,shutil.disk_usage(HERE).free/GIB
    growing=[p.memory_info() for p in active.values()]
    head=ram-2.5-sum(max(0.,2.5-v.rss/GIB)for v in growing)
    remain=free-3.-sum(max(0.,3.-v.private/GIB)for v in growing)
    cpu=psutil.cpu_percent(interval=1)
    physical=psutil.cpu_count(logical=False)
    ids=sorted((p.pid,p.create_time()) for p in active.values())
    rec=dict(utc=time.time(),workers=ids,ram=ram,free_commit=free,disk=disk,physical=physical,
             after_ram=head,after_commit=remain,cpu=cpu)
    print("Resource sample",json.dumps(rec),flush=True)
    if (not physical or len(ids)+1>min(7,physical) or cpu>100*(physical-1)/physical
            or ram<4.25 or free<5 or disk<18 or head<2.5 or remain<3):
        raise SystemExit("Insufficient reserved headroom")
    return rec

def status(case):
    return set((case/RUNS).glob("*/Status.json"))

def previous(arm,phase,dest):
    assert not arm.header.exists(),"Header demand already recorded"
    before=status(arm.case)
    if phase=="baseline":
        assert not before, "An earlier attempt exists"
        return None
    original,=before
    proven=dest/"baselineReceipt.json"
    assert sha(original)==sha(proven)
    return modal(read(proven),arm.case,read(arm.root/"Build"/f"Built{arm.case.name}.json"))

def solve_header(arm,ctx,hosts,dest,prior):
    import header
    from threadpoolctl import threadpool_limits
    from components.model.lintel_demand_opensees import run_lintel_demand
    os.environ.update(header.SWITCHES,OPENSEES_LINTEL_BEAM_HINGE="TBI")
    with tempfile.TemporaryDirectory(dir=dest) as scratch, threadpool_limits(limits=1):
        result=run_lintel_demand(arm.case,header.TBI,basis="TBI",nmodes=96,axes=("X","Y"),scratch_dir=scratch)
        candidate=Path(scratch)/"receipt.json"
        save(candidate,result)
        report=verify_tbi(ctx,hosts,candidate)
        assert source(arm.case.name)==arm.case
        assert previous(arm,"header",dest)==prior
        holds()
        arm.header.parent.mkdir(exist_ok=True,parents=True)
        assert arm.header.resolve()==arm.header
        candidate.rename(arm.header)
        assert verify_tbi(ctx,hosts,arm.header)==report
    save(dest/"headerReceipt.json",dict(report,model_sha256=arm.pin["model"],config_sha256=arm.pin["config"],
                                        modal_sha256=prior))
    print("Verified TBI receipt",report,flush=True)

def solve_baseline(arm,dest):
    cmd=[sys.executable,"-B","-m","components.model.run_all_checks",str(arm.case),"--stages",
         "GRAVITY","MODAL","--states","ULS","--workers","1"]
    with (dest/"baseline.log").open("xb") as fp:
        subprocess.run(cmd,cwd=ENGINE,stdout=fp,stderr=subprocess.STDOUT,check=True,
                       creationflags=subprocess.IDLE_PRIORITY_CLASS|subprocess.CREATE_NO_WINDOW)
    assert source(arm.case.name)==arm.case
    holds()
    file,=status(arm.case)
    proof=modal(read(file),arm.case,read(arm.root/"Build"/f"Built{arm.case.name}.json"))
    with (dest/"baselineReceipt.json").open("xb") as fp:
        fp.write(file.read_bytes())
    print("Verified baseline",proof,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("layout",choices=("M0","M1","M2","M3","M4","M6"))
    parser.add_argument("--launch",choices=("baseline","header"))
    parser.add_argument("--wait-minutes",type=int,default=0)
    args=parser.parse_args()
    assert 0<=args.wait_minutes<=1440
    layout=args.layout
    case=source(layout)
    arm,hosts,ctx=model(layout)
    assert arm.case==case
    dest=arm.root/"Elastic"
    c36=control_closed()
    print("L5R40",layout,"plate 55 on 1-5 and 36 above","model",arm.pin["model"][:12],
          "headers",len(ctx[3]),"omitted hosts",len(hosts["frames"]),"C36 closed",c36,flush=True)
    if not args.launch:
        if arm.header.exists():
            print(verify_tbi(ctx,hosts,arm.header))
        else:
            print("Baseline receipts",len(status(case)),"CQC pending")
        print("Inspected only. No analysis requested.")
        return
    import msvcrt
    assert Path(sys.executable).resolve()==Path("D:/condaenvs/etabs_env312/python.exe").resolve()
    phase=args.launch
    with (HERE/"L5Elastic.lock").open("a+b")as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        deadline=time.monotonic()+60*args.wait_minutes
        holds()
        prior=previous(arm,phase,dest)
        while not control_closed():
            holds()
            if time.monotonic()>=deadline:
                raise SystemExit("Waiting for C36 spectrum receipt and end of Studio batch")
            time.sleep(min(30,max(0,deadline-time.monotonic())))
        with batch_gate(TRIALS,deadline), batch_gate(HERE.parent,deadline,"Admission.lock"):
            assert source(layout)==case
            samples=[]
            for i in range(3):
                if i:
                    time.sleep(30)
                assert previous(arm,phase,dest)==prior
                samples.append(sample())
            assert all(x["workers"]==samples[0]["workers"]for x in samples)
            assert sorted((p.pid,p.create_time())for p in worker_table().values())==samples[0]["workers"]
            assert control_closed() and previous(arm,phase,dest)==prior and not (dest/(phase+"Resources.json")).exists()
            holds()
            assert dest.resolve()==dest
            dest.mkdir(exist_ok=True)
            save(dest/(phase+"Resources.json"),dict(samples=samples,pid=os.getpid(),started=psutil.Process().create_time(),
                                                    script_sha256=sha(Path(__file__)),inputs_sha256=PINS))
        if phase=="baseline":
            solve_baseline(arm,dest)
        else:
            solve_header(arm,ctx,hosts,dest,prior)

if __name__=="__main__":
    main()
