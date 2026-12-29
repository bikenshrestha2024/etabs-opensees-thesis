"""One isolated P36 Kocaeli quick window. Inspect by default. Never runs a queue.

Run with the original etabs_env312 Python from the repository root. The source
of truth for plan choices is the signed Studio manifest. Confirm the exact
engine-call inputs against same-layout and same-motion completed witnesses.
"""
import argparse
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
from unittest.mock import patch

if not __debug__ or os.name != "nt":
    raise RuntimeError("Require Windows and enabled assertions.")
sys.dont_write_bytecode = True
for key in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
os.environ.pop("KMP_DUPLICATE_LIB_OK", None)
os.environ["OPENSEES_LINTEL_FY_MPA"] = "550"
import psutil

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
BASE = OUT / "Depth650_4000"
CASES = BASE / "Cases"
BUILD = BASE / "Build"
QUEUE = CASES / "Nonlinear_Queue"
STATUS = QUEUE / "20261227_215741/Status.json"
MANIFEST = QUEUE / "Jobs_20261227_215729_771800.json"
APP = Path.cwd()
GiB = 2**30
HERE_EXPECTED = APP.parent / "outputs/Study42/Kocaeli"
assert HERE_EXPECTED == HERE and Path(sys.executable).resolve() == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
sys.path.insert(0, str(APP))
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in ("MPLCONFIGDIR", "TEMP", "TMP"):
    os.environ[key] = str(HERE / "Scratch")
(HERE / "Scratch").mkdir(exist_ok=True)
assert (HERE / "Scratch").resolve().parent == HERE

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()

def check(path, expected):
    assert sha(path) == expected, f"Unexpected data at {path}"

def write(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(obj, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")

def one(seq):
    found, = seq
    return found

def verify_files():
    check(MANIFEST, "dc731ea4aa40b9302cd9635514a4614ddaaf5430a663b0e7160dd9f02c209f5d")
    check(BUILD / "QuickChecks.csv", "1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62")
    check(BUILD / "InstalledDesigns.csv", "03dd25ddd14ee7d6c0484575d30451d7c7fb71f5791c72f0fc1ed989556c5a51")
    check(BASE / "ResearchBasis.json", "9145b6f711246dc199e3477a0d51b9f2f819d337192c8bf825555b5f9f1a0bcd")
    for f, expected in {
        "damped_outrigger": "77ac9631bde03ce45d7939febddf57de34339097c417debca4f150b6c2e2f5fc",
        "building_exploratory": "593923a07d509a112bfe32419d7cfcb0b47cb0568fc37b8de4c1329cec96abb4",
        "depth650_sections": "b9a7617bb7d9cab26a5b2445e284352f810adc746a0eea3f19a65aed0da2bf8a",
        "wall_steel_plates": "ee6c3a0ac69c0fb4bae19949a49f78ea5ad063284a33beda82fb3afc74c84c0b",
    }.items():
        check(APP / "components/nonlinear_time_history" / (f+".py"), expected)

def holds():
    check(STATUS, "c7ca51e96cb00d65613408820fc1c988a06a44f5176c6567f9e5fbf0142fd277")
    check(OUT / "Study36/DispatcherPaused.json", "9f7671846130696a633173245a5afece1de5a2a1b8aae9ade164ad1f60c34f6f")
    for folder in (QUEUE, OUT / "Study33/TrialF/Cases/Nonlinear_Queue"):
        check(folder / "PAUSE_STARTS", "ed21869b794dedec19b1d3fd8149291fb00b5c5144b13fab4c5dd5e5fcc66175")
    assert not (HERE / "Pause").exists() and not (HERE / "STOP").exists()
    assert not (OUT / "Study40/Studio/Pause").exists()

def table(file):
    with (BUILD / file).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

def candidate(layout, axis):
    assert (layout in {"M5", "M6"} and axis == "XY") or (layout in {f"M{i}" for i in range(7)} and axis == "YX")
    verify_files()
    holds()
    from components.ui.studio_damped_nltha import plan_key
    from components.nonlinear_time_history import peak_window
    jobs = read(MANIFEST)
    frozen = read(STATUS)["jobs"]
    assert len(jobs) == len(frozen) == 131
    target = (layout, "Kocaeli", axis, 1)
    job = one(j for j in jobs if (j["name"], j["plan"]["event"], j["plan"]["orientation"], j["plan"]["peak_part"]) == target)
    prior = one(j for j in frozen if (j["layout"], j["pair"], j["direction"], j["part"]) == target)
    official = one(j for j in table("QuickChecks.csv") if (j["layout"], j["event"], j["orientation"], int(j["part"])) == target)
    design = one(j for j in table("InstalledDesigns.csv") if j["layout"] == layout)
    assert prior["status"] == "WAITING" and not prior["log"] and prior["asked"] == plan_key(job["plan"])
    assert job["model_sha256"] == prior["model_sha256"] == official["model_sha256"] == design["model_sha256"] == read(BASE / "ResearchBasis.json")["model_hashes"][layout]
    assert Path(job["root"]).resolve() == CASES / layout
    assert official["status"] == "INPUTS_CHECKED_ONLY"
    check(Path(peak_window.STUDY) / "Intervals.json", official["intervals_sha256"])
    assert (int(official["rank"]), float(official["start_s"]), float(official["duration_s"]), float(official["end_s"])) == (
        (5, 2.125, 7.5, 9.625) if axis == "XY" else (10, 2.125, 5.5, 7.625))
    return job, official, design

def exclude_duplicates(layout, axis, official, *, reserved=False):
    holds()
    key = f"window_{int(official['rank']):02}_{layout}"
    for folder in (BUILD / "Published", BUILD / "Verified", APP / "docs/validation/20261227_DEPTH650_4000/Build/Published"):
        assert not (folder / (key+".json")).exists(), f"Already archived {key}"
    origin = CASES / layout / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
    assert not any(origin.glob(f"{layout}_Kocaeli_{axis}_ULS_*")), "Existing output in P36"
    destination = HERE / f"{layout}_{axis}"
    assert destination.exists() == reserved, "Existing or lost reservation. Do not retry."
    return origin, destination

def inputs(job, official, design, target, inspect):
    from components.nonlinear_time_history import damped_outrigger as runner, building_exploratory as building, depth650_cache
    from components.model import lintel_demand_opensees as header
    from components.nonlinear_time_history.batch_execution import _native_worker_environment
    layout, axis = job["name"], job["plan"]["orientation"]
    root = Path(job["root"])
    assert _native_worker_environment() == dict(os.environ)
    assert depth650_cache.ready(job), "Matched 40-mode coupling cache is required"
    origin = runner.runs_folder(root)
    old = one(origin.glob(layout+"_Chi-Chi_YX_ULS_*"))
    motion = one(runner.runs_folder(CASES / "M0").glob("M0_Kocaeli_XY_ULS_*"))
    for source in (old, motion):
        assert read(source/"Completed.json")["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
    card = read(old / "Inputs.json")
    witness = read(motion / "Inputs.json")
    ref = read(old / "Nonlinear_RC_Config.json")
    clock = dict(job["plan"], start_s=float(official["start_s"]), duration_s=float(official["duration_s"]))
    assert clock == dict(witness["plan"], orientation=axis, duration_s=clock["duration_s"])
    assert clock == dict(card["plan"], event="Kocaeli", orientation=axis, start_s=2.125, duration_s=clock["duration_s"])
    assert card["model_sha256"] == job["model_sha256"] and card["config_sha256"] == design["config_sha256"]
    assert ref["expected_reinforcement_sha256"] == design["design_sha256"]
    assert len(card["devices"]) == int(design["devices"])
    if layout == "M6":
        assert sorted(d["storey"] for d in card["devices"]) == [13]*20+[25]*20
    assert all(d["parameters"]["Cd"] == 5200 and d["parameters"]["alpha"] == .4 and d["cd_factor"] == 1.0 for d in card["devices"])
    assert target.resolve().is_relative_to(HERE) and not target.exists()
    target.mkdir(parents=True)
    cache = origin / "Coupling_Beam_Demand"
    demand = cache / f"ULS_{runner.HINGE_BASIS}_{card['model_sha256'][:12]}_{card['config_sha256'][:12]}.json"
    copied = target / cache.name / demand.name
    copied.parent.mkdir()
    shutil.copyfile(demand, copied)
    check(copied, sha(demand))
    original = building.run
    def gate(cfg):
        folder = Path(cfg["output_dir"]).parent
        assert folder.parent == target and Path(cfg["live_control_folder"]) == folder / "Control"
        r = read(folder / "Inputs.json")
        records = witness["records"]
        assert [v["source_sha256"] for v in records] == [
            "6a76407e56538def78b5f94a7f1e97fae19cec11342ec6e87c6fef8767551bb4",
            "c76a1d6c3bea5cf10094565d4ed83249507145c44e428036d0cf0a1970aaaaea"]
        assert r == dict(card, plan=clock, records=records if axis == "XY" else records[::-1])
        for field, record in zip(("x_path","y_path"),records,strict=True):
            check(Path(cfg[field]), record["source_sha256"])
        for field, digest in (("reinforcement_design","expected_reinforcement_sha256"),("wall_boundary_manifest","expected_boundary_sha256")):
            assert Path(cfg[field]).parent == folder
            check(Path(cfg[field]), ref[digest])
        check(folder / "Coupling_Beam_Strength.json", ref["coupling_beam_demand_sha256"])
        paths = {"output_dir","live_control_folder","reinforcement_design","wall_boundary_manifest","x_path","y_path"}
        expected = dict(ref,record_start_s=2.125, duration_s=clock["duration_s"],orientations=[axis],pair_id="Kocaeli")
        assert read(folder / "Nonlinear_RC_Config.json") == cfg
        assert {k for k in set(cfg)|set(expected) if cfg.get(k)!=expected.get(k)} <= paths
        assert cfg["base_motion_audit"] and cfg["all_members_nonlinear"] and cfg["member_histories"] and cfg["full_recorders"] and cfg["energy_balance"]
        assert cfg["dt_s"]==.0025 and cfg["scale"]==1 and cfg["beam_axial_stiffness_ratio"]==1e-5
        assert cfg["inherent_damping_ratio"]==.025 and cfg["transient_system"]=="Pardiso"
        assert cfg["convergence_tolerance"]==1e-7 and cfg["final_relaxed_tolerance"] is None
        assert os.environ["OPENSEES_SUPPORT_CASE"]=="PHYSICAL_32" and os.environ["OPENSEES_SEISMIC_MASS_POLICY"]=="SOURCE_DISTRIBUTED"
        assert os.environ["OPENSEES_GRAVITY_PROFILE"]=="SEISMIC_SOURCE"
        evidence = dict(layout=layout, orientation=axis, event="Kocaeli", start_s=2.125, duration_s=clock["duration_s"],
            input_sha256=sha(folder/"Inputs.json"), official=official, design=design, records=r["records"],
            config={k:v for k,v in cfg.items() if k not in paths | {"model_folder","supplemental_fvd"}},
            devices=len(card["devices"]), script_sha256=sha(Path(__file__)), cache_sha256=sha(copied))
        write(target / "Identity.json", evidence)
        print("Matched",layout,axis,clock["duration_s"],evidence["input_sha256"],flush=True)
        if inspect:
            raise Inspected
        assert evidence == read(HERE / "Inspected" / f"{layout}_{axis}" / "Identity.json")
        exclude_duplicates(layout, axis, official, reserved=True)
        sample()
        return original(cfg)
    with patch.object(runner, "runs_folder", lambda root:target), patch.object(building, "run", gate), \
         patch.object(header, "run_lintel_demand", side_effect=RuntimeError("No coupling solve allowed")):
        try:
            folder,result = runner.run(root,job["plan"],expected_model_sha256=job["model_sha256"])
        except Inspected:
            assert inspect
            return
        assert not inspect and result["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
        gate = read(folder/"NONLINEAR_RC"/axis/"Case_Summary.json")["completion_gate"]
        assert gate["status"]=="TRUNCATED_DIAGNOSTIC" and abs(gate["achieved_time_s"]-clock["duration_s"])<1e-7
        write(target/"Finished.json", dict(run=folder.name,gate=gate,completed_sha256=sha(folder/"Completed.json")))
        print("Finished short diagnostic",folder.name,flush=True)

class Inspected(BaseException):
    pass

def resources():
    class Mem(ctypes.Structure):
        _fields_=[("size",ctypes.c_uint32),("load",ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in ("phys","free","commit","commitFree","virt","vfree","extended")]
    m = Mem()
    m.size = ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.free / GiB, m.commitFree / GiB, shutil.disk_usage(HERE).free / GiB

def sample():
    holds()
    pin = read(OUT / "Study36/DispatcherPaused.json")
    parent = psutil.Process(pin["dispatcher"])
    assert parent.status() == psutil.STATUS_STOPPED and parent.create_time() == pin["created"]
    active = {p.pid:p for p in parent.children()}
    assert set(active) <= set(map(int,pin["children"]))
    ea = read(OUT / "Study21/WatchOnce.json")
    if psutil.pid_exists(ea["pid"]):
        worker = psutil.Process(ea["pid"])
        assert worker.create_time() == ea["started"]
        active[worker.pid] = worker
    studio = OUT / "Study40/Studio/Batch.lock"
    slots = len(active) + int(studio.exists()) + 1
    growth = 0.
    committed = 0.
    for p in active.values():
        info = p.memory_info()
        growth += max(0., 2.5 - info.rss/GiB)
        committed += max(0., 3. - info.private/GiB)
    cpu = psutil.cpu_percent(interval=1)
    physical = psutil.cpu_count(logical=False)
    ram, free, disk = resources()
    rec = dict(utc=time.time(),workers=sorted(active),slots=slots,physical=physical,cpu=cpu,ram=ram,commit=free,disk=disk,
               projected_ram=ram-2.5-growth,projected_commit=free-3.-committed)
    print("Resources",json.dumps(rec,sort_keys=True),flush=True)
    if (not physical or slots>min(7,physical) or cpu>100*(physical-1)/physical
            or disk<18 or ram<4.25 or free<5 or rec["projected_ram"]<2.5 or rec["projected_commit"]<3):
        raise SystemExit(2)
    return rec

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout",choices=[f"M{x}" for x in range(7)])
    parser.add_argument("axis",choices=["XY","YX"])
    opt = parser.add_mutually_exclusive_group()
    opt.add_argument("--resources",action="store_true")
    opt.add_argument("--run-one",action="store_true")
    args=parser.parse_args()
    layout,axis=args.layout,args.axis
    job,official,design=candidate(layout,axis)
    _,target=exclude_duplicates(layout,axis,official)
    if args.resources:
        sample()
        return
    dry=HERE/"Inspected"/target.name
    if not args.run_one:
        if (dry/"Identity.json").is_file():
            v=read(dry/"Identity.json")
            assert v["script_sha256"]==sha(Path(__file__)) and v["official"]==official and v["design"]==design
            print("Verified prior inspection",layout,axis,v["input_sha256"])
            return
        inputs(job,official,design,dry,True)
        return
    import msvcrt
    # The OS releases this one-process lock at exit. The case directory is a permanent single-use reservation.
    preflight=read(dry/"Identity.json")
    assert preflight["script_sha256"]==sha(Path(__file__)) and preflight["official"]==official and preflight["design"]==design
    with (HERE/"SingleCase.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        samples=[]
        for i in range(3):
            if i: time.sleep(30)
            exclude_duplicates(layout,axis,official)
            samples.append(sample())
        assert all(j["workers"]==samples[0]["workers"] for j in samples)
        assert (job,official,design)==candidate(layout,axis)
        exclude_duplicates(layout,axis,official)
        write(HERE / f"{target.name}_admission_{time.time_ns()}.json",dict(pid=os.getpid(),created=psutil.Process().create_time(),samples=samples))
        inputs(job,official,design,target,False)

if __name__ == "__main__":
    main()
