"""Read-only mechanical and motion preflight. No process, queue or solver entry point."""
from collections import Counter
from contextlib import contextmanager, ExitStack
from types import SimpleNamespace
from pathlib import Path
import csv, ctypes, hashlib, importlib.util, json, math, os, re, shutil, sys
from unittest.mock import patch

if not __debug__:
    raise RuntimeError("Use assertions")
sys.dont_write_bytecode = True
for k in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
os.environ.update(MKL_THREADING_LAYER="SEQUENTIAL", OPENSEES_LINTEL_FY_MPA="550")
import psutil
if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)

HERE = Path(__file__).resolve().parent
APP = Path.cwd().resolve()
OUT = APP.parent/"outputs"
PAIR = OUT/"Study46"
EA = PAIR/"BuildPair/EA"
HEADERS = OUT/"Study47/Header"
AD = OUT/"Study42/Adapter"
BASE = OUT/"Depth650_4000"
DATA = "OpenSees_Complete_Model_Data_V118.json"
CFG = "OpenSees_Complete_Model_Config_V118.json"
FRAME_HASH = "4221d9124bec865e98385acbfb6fa266737ffe6814cf55ec73d4ccfb469d6bd7"
SCOPE = "Offline comparison of M5 A/B assignments only. No solver or launch authority."
PINS = {
    "Study42/Trials/Matrix.json": "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea",
    "Study42/Trials/runner.py": "37fce75f2f2dc746a4660cfeb6fbb8c444749a97b05cc091c3fc51d513434f05",
    "Study42/Adapter/check_adapter.py": "c4d8f516922c67becf9ddbfd551efb89bc7472325e2958ce627fcce3deab4d83",
    "Study42/Adapter/matched_sections.py": "39646047272ba87ab0710a12fada008d3013a07be1bce63241e268260d2cb875",
    "Study46/BuildPair/v1/Summary.csv": "c757e96f46263e108938d768ae8dd846837a5f723c0d20d3c5dea61a90efcbf5",
    "Study46/Bindings/Summary.csv": "0ff5585cecf261b0f2b7353194155c6c60f7c244468d495d8bd863a174f37ff6",
    "Study46/Bindings/Tables/Digest.json": "46a058534664ae8740292d61b15ae23d7e9f0f20c670a5371bf22dc98e9f53b3",
    "Study46/ComparisonPlan.csv": "12a27be9bd632ed5dc197ea3bb35c4438f1ebb1170586e2f732a950bee380514",
    "Study46/Response/Review47/Evidence.csv": "a3a30f605e9c918086c174b4d7517335a423fbba829621c63edbc85843369352",
    "Study46/Recorder/pmm_steps.py": "270adb0ce9ede5f7e5ed2a9ffe1fc6e8b01ebde872876e769cf14a20e2d88c55",
    "Study46/Columns/pmm46.py": "18306d50ac01453dbdaf8cfcce536ca104afea5bb061c4ea2c31ded7a6f6ea9a",
    "Study40/Frames/frame40.py": "226014eb8effe51395987a58de922bf28a2f851a7bfda22621d5c9fe2cb31fd7",
    "Depth650_4000/Build/QuickChecks.csv": "1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62",
    "A": "75a5c00dd4d78f8b666807338f93e0da8430f321c8ff371d36a729cda763221e",
    "A_RT": "d52daefd0136cb1655fc552d5885cd3e838b102ad4bb2aa9351b2c45c15f05a4",
    "B": "23f463c2abb305bcaaddb5df6bb1de7166d930eca9f46ddf796299a3c8d28293",
    "B_RT": "c873e1d01bdfe264d129e2463d69e062420d56e648c136cbb2a791591baaf4da",
    "tools/preview50_wall/step_cuts.py": "78594946fdb483b34c8126cccc46cce2399d4fc1022ee6625c230cc4b46e2f61",
    "tools/preview50_wall/coverage.py": "d5ae94ed1fb2236d5d658fea3c993eb0413e4c6fd86fce4f5e9b0083a1567d5d",
    "Study47/Header/Verified/AHinges.json": "674573f383ffc71c4aefeecccade4f33100b5af3f222c875206a04e3b5215506",
    "Study47/Header/Verified/BHinges.json": "5210049600ebcf4afb91ac9c623389c71e9db71bb8e8a24f799c9c2070349ed5",
    "Study47/Header/Verified/HeaderSources.csv": "071af94d4244a613ce521368d559492b30822014f970d1c1167a00bad564bd06"
}
TABLE_HASH = PINS["Study46/Bindings/Tables/Digest.json"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def reject(value):
    raise ValueError(f"Invalid numeric value {value}")


def read(path):
    return json.loads(path.read_bytes(), parse_constant=reject)


def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def code(root):
    index = {f.relative_to(root).as_posix():sha(f) for f in root.rglob("*.py") if "__pycache__" not in f.parts}
    return hashlib.sha256(json.dumps(index,sort_keys=True).encode()).hexdigest()


def checked(path,pin):
    require(path.resolve()==path and sha(path)==pin, f"Stale or redirected source {path}")
    return path


def guard():
    require(APP.parent/"outputs/Study47/Adapter"==HERE, "Run from the main project root")
    require(os.name=="nt" and Path(sys.executable).resolve()==Path("D:/condaenvs/etabs_env312/python.exe").resolve(),
            "Wrong environment")
    class Memory(ctypes.Structure):
        _fields_=[("length",ctypes.c_uint32),("load",ctypes.c_uint32)]+[(k,ctypes.c_uint64)for k in
                  ("total","free","commit","avail","virtual","vfree","extended")]
    m=Memory()
    m.length=ctypes.sizeof(m)
    require(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) and min(m.free,m.avail)>5*2**30
            and shutil.disk_usage(OUT).free>18*2**30, "Offline capacity gate")


def sources():
    for rel, pin in PINS.items():
        if "/" in rel:
            checked((APP if rel.startswith("tools/") else OUT)/rel, pin)


def model_sources(label):
    require(label in ("A","B"), "Unexpected variant")
    root = EA/label
    case = root/"Cases/M5"
    built, = [r for r in rows(PAIR/"BuildPair/v1/Summary.csv") if r["variant"]==label]
    bound, = [r for r in rows(PAIR/"Bindings/Summary.csv") if r["variant"]==label]
    require(bound["mechanical_frame_sha256"]==FRAME_HASH and bound["table_digest_sha256"]==TABLE_HASH,
            "Unverified A/B mechanical inputs")
    for name,key in ((DATA,"model_sha256"), (CFG,"config_sha256")):
        require(built[key]==bound[key], "Assembly/frame discrepancy")
        checked(case/name,built[key])
        checked(PAIR/"BuildPair/v1"/label/"Cases/M5"/name,built[key])
    require(code(root/"Engine")==PINS[label] and code(case/"OpenSees_Runtime_V118")==PINS[label+"_RT"],
            "Engine or runtime drift")
    evidence = [r for r in rows(PAIR/"Response/Review47/Evidence.csv") if r["variant"]==label]
    require(len(evidence)==len({r["kind"] for r in evidence})==12, "Incomplete stage evidence")
    for r in evidence:
        path=checked(root/r["path"],r["sha256"])
        require(path.stat().st_size==int(r["bytes"]), "Truncated stage evidence")
    for phase,expected in (("baseline",{"GRAVITY","LOAD_PATH","MODAL_ULS"}),
                           ("spectrum",{"IS_INITIAL","COMBINATIONS_ULS","RAYLEIGH_ULS","DRIFT_ULS","MRSM_ULS"})):
        receipt=read(root/"Elastic"/(phase+"Receipt.json"))
        require(receipt["status"]=="FINISHED" and receipt["model_sha256"]==built["model_sha256"]
                and receipt["config_sha256"]==built["config_sha256"] and Path(receipt["export"])==case
                and len(receipt["jobs"])==len(expected) and {r["key"] for r in receipt["jobs"]}==expected
                and all(r["status"]=="DONE" for r in receipt["jobs"]), "Invalid response stage")
    for r in rows(HEADERS/"Verified/HeaderSources.csv"):
        if r["variant"]==label:
            checked(case/r["file"],r["sha256"])
    return built


def motion_jobs(label):
    alljobs=read(OUT/"Study42/Trials/Matrix.json")
    parent={j["id"]:j for j in alljobs if j["layout"]=="M5"}
    comparisons=rows(PAIR/"ComparisonPlan.csv")
    require(len(alljobs)==len({j["id"] for j in alljobs})==133 and len(parent)==19
            and len(comparisons)==len({c["comparison_id"]for c in comparisons})==38,"Inventory mismatch")
    quick=rows(BASE/"Build/QuickChecks.csv")
    index,=(BASE/"Cases/M5").rglob("Linked_Motions.json")
    info=read(index)
    built,=[r for r in rows(PAIR/"BuildPair/v1/Summary.csv")if r["variant"]==label]
    jobs={}
    for c in comparisons:
        if c["trial"]!=label:continue
        j=parent[c["parent_id"]]
        p=j["plan"]
        axis=p["orientation"]
        require(c["comparison_id"]==j["id"].replace("L5R40","R46"+label)
                and c["parent_job_sha256"]==digest(j) and j["model_sha256"]==built["parent"]
                and j["enable"] is False and c["model_sha256"]==built["model_sha256"]
                and c["config_sha256"]==built["config_sha256"], "Parent or comparison identity mismatch")
        require((p["event"],axis,p["peak_part"],p["start_s"],p["duration_s"])==
                (c["event"],c["axis"],int(c["part"]),float(c["start_s"]),float(c["duration_s"]))
                and math.isclose(p["start_s"]+p["duration_s"], float(c["end_s"])), "Window mismatch")
        require(p["peak_window"] and p["level"]=="NONLINEAR_RC" and p["modes"]==96 and p["limit_state"]=="ULS"
                and p["scale"]==1 and p["damping_percent"]==2.5 and p["dt_s"]==.0025 and p["tolerance"]==1e-7
                and p["beam_axial"]==1e-5 and p["braces"]=="BUCKLING" and p["coupling_beams"]=="HINGE"
                and p["hinge_pinching"]=="TESTED" and p["hinge_stiffness"]==20 and p["reinforcement"]=="DESIGNED"
                and p["wall_boundaries"]=="ALL_ENDS" and p["cd"] is p["alpha"] is None,"Control mismatch")
        q,=[r for r in quick if (r["layout"],r["event"],r["orientation"],int(r["part"]))==
            ("M5",p["event"],axis,p["peak_part"])]
        require(q["model_sha256"]==info["identity"]["model_sha256"] and j["intervals_sha256"]==q["intervals_sha256"]
                and p["start_s"]==float(q["start_s"]) and p["duration_s"]==float(q["duration_s"]), "Wrong interval")
        pair=[t for t in info["records"] if t["event"]==p["event"]]
        require([r["component"]for r in pair]==["A","B"],"Wrong input components")
        for rec,d in zip(pair,axis.lower(),strict=True):
            require(rec["content_hash"]==j["motion_"+d+"_sha256"]==c["motion_"+d+"_sha256"]
                    and rec["source_sha256"]==j["source_"+d+"_sha256"],"Motion orientation mismatch")
            checked(index.parent/(rec["content_hash"]+".txt"),rec["content_hash"])
            checked(Path(rec["source"]),rec["source_sha256"])
        jobs[c["comparison_id"]]=dict(j,study="R46"+label,id=c["comparison_id"],model_sha256=c["model_sha256"],
                config_sha256=c["config_sha256"],frame_sha256=FRAME_HASH,design_table_sha256=TABLE_HASH,
                parent_job_sha256=digest(j),engine_sha256=PINS[label],runtime_sha256=PINS[label+"_RT"])
        jobs[c["comparison_id"]]["header_parameters_sha256"]=PINS["Study47/Header/Verified/"+label+"Hinges.json"]
    require(len(jobs)==19 and len({j["plan"]["event"]for j in jobs.values()})==8, "Missing comparison")
    return jobs


def recorders(label):
    """Isolated namespace. Preserve the native identity checks, extending only the schema whitelist."""
    sources()
    require(label in ("A","B"), "Variant")
    hashes={key:digest(job) for key,job in motion_jobs(label).items()}
    sys.path[:0]=[str(APP),str(PAIR/"Recorder")]
    import pmm_steps as pm
    require(Path(pm.__file__).resolve()==PAIR/"Recorder/pmm_steps.py","Wrong PMM reader")
    spec=importlib.util.spec_from_file_location("tools.preview50_wall._pair47",APP/"tools/preview50_wall/step_cuts.py")
    cuts=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cuts)
    require(Path(sys.modules["tools.preview50_wall.coverage"].__file__).resolve()==APP/"tools/preview50_wall/coverage.py",
            "Wrong coverage module")
    def schema(job):
        require(digest(job)==hashes.get(job["id"]),"Wrong comparison digest")
        return "R46"+label+"-pier-v1"
    cuts._schema=schema
    return cuts,pm


# No unloaded proxy has been verified. Keep empty until independent checks bind each future case.
PROXY_PINS={}


def bind_proxy(arm,label):
    """Bind one independently reviewed Study47 proxy. Never copy it into the EA case."""
    require(label in PROXY_PINS,"No verified unloaded TBI proxy")
    import matched_sections as a
    location=HEADERS.parent/"Proxy"/label
    native=arm.case/"07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand"/arm.header.name
    require(not native.exists(),"Unreconciled second receipt")
    verified=read(checked(location/"Verified.json",PROXY_PINS[label]))
    require(verified["model_sha256"]==arm.pin["model"] and verified["config_sha256"]==arm.pin["config"]
            and verified["mode_count"]==96 and verified["headers"]==100,"Wrong proxy record")
    arm.pin["header"]=verified["receipt_sha256"]
    arm.header=checked(location/native.name,arm.pin["header"])
    raw=a.verify_header(arm)
    require(len(raw["periods_s"])==96 and all(math.isfinite(v)and v>1/33 for v in raw["periods_s"])
            and raw["gravity_patterns_removed"] is True and raw["basis"]=="TBI"
            and len(raw["lintels"])==100 and {str(x["object"])for x in raw["lintels"]}==set(arm.diagonal)
            and all(0<x["vu_kN"]<math.inf for x in raw["lintels"]), "Invalid proxy")
    return raw


def runtime_check(arm, label, folder, job, inputs, cfg):
    raw=bind_proxy(arm,label)
    plan=job["plan"]
    axis=plan["orientation"]
    card=read(checked(folder/"Inputs.json",inputs))
    require(job["model_sha256"]==arm.pin["model"]==card["model_sha256"]==cfg["expected_model_sha256"]
            and job["config_sha256"]==arm.pin["config"]==card["config_sha256"]
            and card["plan"]==plan and card["layout"]=="M5" and card["devices"]==[]
            and cfg==read(folder/"Nonlinear_RC_Config.json") and Path(cfg["model_folder"]).resolve()==arm.case
            and Path(cfg["output_dir"])==folder/"NONLINEAR_RC" and Path(cfg["live_control_folder"])==folder/"Control"
            and cfg["pair_id"]==plan["event"] and cfg["orientations"]==[axis]
            and cfg["duration_s"]==plan["duration_s"] and cfg["record_start_s"]==plan["start_s"],
            "Runtime identity mismatch")
    require(cfg["supplemental_fvd"]==dict(devices=[],host_policy="REPLACE") and cfg["brace_model"]=="BUCKLING"
            and cfg["dt_s"]==.0025 and cfg["scale"]==1 and cfg["beam_axial_stiffness_ratio"]==1e-5
            and cfg["inherent_damping_ratio"]==.025 and cfg["transient_system"]=="Pardiso"
            and cfg["convergence_tolerance"]==1e-7 and cfg["final_relaxed_tolerance"] is None
            and all(cfg[k]for k in ("base_motion_audit","all_members_nonlinear","member_histories",
                                    "full_recorders","energy_balance","wall_coupling_checks")),
            "Solver or recorder mismatch")
    require([r["component"]for r in card["records"]]==(["A","B"]if axis=="XY" else ["B","A"]),
            "Input components")
    for d,rec in zip("xy",card["records"],strict=True):
        require(rec["event"]==plan["event"] and rec["source_sha256"]==job["source_"+d+"_sha256"],
                "Oriented motion digest")
    for field,d in zip(("x_path","y_path"),axis.lower(),strict=True):
        checked(Path(cfg[field]),job["source_"+d+"_sha256"])
    for field,key,expected in (("reinforcement_design","expected_reinforcement_sha256",arm.schedule),
                               ("wall_boundary_manifest","expected_boundary_sha256",arm.boundary)):
        path=checked(Path(cfg[field]),cfg[key])
        require(path.parent==folder and read(path)==json.loads(json.dumps(expected,allow_nan=False)),
                "Input binding "+field)
    strength=read(checked(folder/"Coupling_Beam_Strength.json",cfg["coupling_beam_demand_sha256"]))
    require(strength==arm.dr.coupling_beam_demand(arm.schedule,arm.payload,raw),"Strength mismatch")
    require(os.environ["OPENSEES_SUPPORT_CASE"]=="PHYSICAL_32"
            and os.environ["OPENSEES_SEISMIC_MASS_POLICY"]=="SOURCE_DISTRIBUTED"
            and os.environ["OPENSEES_GRAVITY_PROFILE"]=="SEISMIC_SOURCE","Support, mass or gravity mismatch")


@contextmanager
def capture(arm, label, folder, job, inputs, cfg, native):
    """Future isolated worker only. Yield a PierForces.sample replacement and a mutable receipt."""
    cuts,pm=recorders(label)
    binding=cuts._identity(job,inputs)
    runtime_check(arm,label,folder,job,inputs,cfg)
    receipt={}
    signed=columns=None
    with ExitStack() as stack:
        def sample(obj,t,*,shared=None):
            nonlocal signed,columns
            require(isinstance(shared,dict) and not shared,"Force cache must be new")
            if signed is None:
                signed=stack.enter_context(cuts.Recorder(folder/"SignedCuts",job,inputs,obj))
                columns=stack.enter_context(pm.Recorder(folder/"ColumnPMM",job,inputs,obj))
            require(signed.p is obj,"Pier sampler changed")
            result=native(obj,t,shared=shared)
            signed.capture(t,shared)
            columns.capture(t,signed)
            return result
        yield sample,receipt
        require(signed is not None and signed.states==columns.states,"No matching captures")
    require(signed.receipt_sha256 and columns.receipt_sha256,"Missing final receipts")
    receipt.update(binding=binding,states=signed.states,signed_sha256=signed.receipt_sha256,
                   pmm_sha256=columns.receipt_sha256,proxy_sha256=PROXY_PINS[label])


def readback(label, folder, job, inputs, receipt_path, external_digest):
    """Independent verified receipt and native clocks required. No approval inferred."""
    cuts,pm=recorders(label)
    receipt=read(checked(receipt_path,external_digest))
    require(receipt["binding"]==cuts._identity(job,inputs) and label in PROXY_PINS
            and receipt["proxy_sha256"]==PROXY_PINS[label],"Unexpected capture")
    axis=job["plan"]["orientation"]
    data=folder/"NONLINEAR_RC"/axis
    clock=[float(r["time_s"])for r in rows(data/f"BaseShear_RoofDisplacement_{axis}.csv")]
    pm.valid_times(clock,job["plan"])
    completed=read(folder/"Completed.json")
    summary=read(data/"Case_Summary.json")
    idx=read(data/"Full_Recorder_Index.json")
    require(completed["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
            and summary["completion_gate"]==completed["summary"]["cases"][0]["completion_gate"]
            and read(data/"Energy_Balance.json")["status"]=="PASS" and idx["status"]=="COMPLETE"
            and not idx["unread_elements"] and not idx["unavailable_responses"]
            and len(set(idx["wall_shell_tags"]))==3200 and len(idx["coupling_hinges"])==100
            and len(clock)==receipt["states"]==idx["samples"],"Unfinished or unavailable channels")
    signed=cuts.verify(folder/"SignedCuts",job,inputs,clock,read(data/"Wall_Pier_Section_Forces.json"),
                       receipt["signed_sha256"])
    columns=pm.verify(folder/"ColumnPMM",job,inputs,clock,receipt["pmm_sha256"])
    require(signed["states"]==columns["states"]==len(clock) and columns["terminal_ends"]==900
            and signed["peak_matches"]==375,"Incomplete coverage")
    return dict(signed=signed,columns=columns,scope="Recorder coverage only")


def preflight(label):
    guard()
    sources()
    built=model_sources(label)
    arm=arm_profile(label,built)
    result=trace(label,arm)
    jobs=motion_jobs(label)
    cuts,pm=recorders(label)
    for job in jobs.values():
        require(cuts._identity(job,"0"*64)["job_sha256"]==digest(job),"Identity mismatch")
    require(not any(k.startswith("openseespy")for k in sys.modules),"Solver imported")
    result.update(variant=label,model_sha256=built["model_sha256"],config_sha256=built["config_sha256"],
                  mechanical_frame_sha256=FRAME_HASH,source_pins_sha256=digest(PINS),adapter_sha256=sha(Path(__file__)),
                  handoff={k:digest(j)for k,j in jobs.items()},status="OFFLINE ONLY",solver_run=False,
                  recorder_bytes_per_state=cuts._SIZE+pm.WIDTH*8,approved=False,scope=SCOPE,enable=False)
    return result





def arm_profile(label, built):
    """Reuse the Study42 mechanical checks against the paired tables and native EA code."""
    root = EA/label
    engine = root/"Engine"
    case = root/"Cases/M5"
    study,layout,stories,stack = "R46"+label,"M5",5,[55]*5+[36]*20
    pin = dict(model=built["model_sha256"],config=built["config_sha256"],header=None)
    cfg = read(case/CFG)
    require(cfg["member_scope"]["study"]=="L5Pair46"+label and cfg["core_trial"]["plate_schedule_mm"]==stack,
            "Wrong A/B configuration")
    sys.path[:0]=[str(AD),str(APP)]
    import matched_sections as a
    require(Path(a.__file__).resolve()==AD/"matched_sections.py","Wrong source module")
    for key, mod in list(sys.modules.items()):
        if key == "components" or key.startswith("components."):
            origin = getattr(mod, "__file__", None)
            require(origin and Path(origin).resolve().is_relative_to(engine), "Use one isolated engine per process")
    sys.path.insert(0, str(engine))
    from components.nonlinear_time_history import designed_reinforcement as dr, wall_boundary_mapping as wm
    from components.nonlinear_time_history import wall_steel_plates as wp
    from components.nbc105 import reinforcement_design as rd
    from components.model import lintel_beam_hinge as lh, wall_effective_stiffness as wes
    frames = OUT/"Study40/Frames"
    tables = PAIR/"Bindings/Tables"
    require(sha(tables / "Digest.json") == TABLE_HASH, "Reinforcement source changed")
    for n, v in read(tables / "Digest.json").items():
        require(sha(tables / n) == v, "Mechanical input changed " + n)
    f = a.load_source("frame40", frames / "frame40.py", "226014eb8effe51395987a58de922bf28a2f851a7bfda22621d5c9fe2cb31fd7")
    payload = read(case / DATA)
    sections = f.read_sections(tables, payload)
    require(f.digest({k: f.signature(v) for k, v in sections.items()}) == FRAME_HASH,
            "Explicit fibre assignments do not match the reviewed frame")
    require(Counter(x[0] for x in sections.values()) == {"BEAM": 3300, "COLUMN": 450}, "Frame inventory")
    torsion = wes.torsion_trial(cfg, payload)
    require(len(torsion) == 42 and all(0 < x <= 1 for x in torsion.values()), "Missing compatibility beam torsion")
    wp.validate_schedule(cfg, {int(k): v for k, v in payload["nodes"].items()}, payload["shells"])
    require(wp.E == 200e6 and wp.FY == 345, "Unexpected plate materials")
    schedule = read(tables / "WallAndHeader.json")
    walls = {w["pier"]: w for w in schedule["walls"]}
    topo = wm.node_derived_pier_layout(payload, pin["model"])
    thickness = {}
    for p in topo["piers"]:
        indices = p["source_shell_indices"]
        w = walls[p["id"]]
        vals = {payload["shells"][i]["properties"]["steel_plate_m"] for i in indices}
        require(len(vals) == 1, "Inconsistent plate within pier")
        t = vals.pop() * 1000
        require(w["thickness_mm"] == 600 and t == (55 if w["z_m"] < 4 * stories else 36), "Pier geometry")
        for i in indices:
            props = payload["shells"][i]["properties"]
            require(i not in thickness and props["thickness"] == .6, "Duplicate or malformed panel")
            thickness[i] = t / 1000
        end = w["end_zone_mm"] if w["end_bars"] else 0
        area = 600 * ((w["length_mm"] - 2 * end) * w["web_ratio"] + 2 * end * (w["end_ratio"] or 0))
        w.update(plate_mm=t, net_mm=600-t, vertical_steel_mm2=area)
    require(len(walls) == len(topo["piers"]) == 225 and len(thickness) == 3200, "Missing plated piers")
    require(set(thickness) == {i for i, s in enumerate(payload["shells"]) if s["properties"].get("steel_plate_m")},
            "Plate outside pier")
    boundary = wm.designed_boundary_manifest(payload, pin["model"], schedule["walls"])
    require(len(boundary["panels"]) == 1150, "Unexpected boundaries")
    diagonal = {}
    headers = {h["beam"]: h for h in schedule["coupling_beams"]}
    for op in topo["openings"]:
        ids = op["header_shell_indices"]
        keys = {str(payload["shells"][i]["object"]) for i in ids if i not in thickness}
        require(len(keys) == 1 and set(ids).isdisjoint(thickness), "Missing or plated header")
        item = headers[op["id"]]
        count, dia = item["diagonal_bars"]
        area = count * math.pi * dia**2 / 4
        vn = 2 * .55 * area * math.sin(math.radians(item["diagonal_angle_deg"]))
        require(math.isclose(area, item["diagonal_provided_mm2"]) and math.isclose(.87 * vn, item["design_strength_kN"]),
                "Diagonal strength inconsistent with assigned bars")
        diagonal[keys.pop()] = item
    require(len(headers) == len(diagonal) == 100 and set(diagonal) == set(lh.lintel_objects()), "Header identities")
    schedule.update(study=study, layout=layout, model_sha256=pin["model"], config_sha256=pin["config"],
                    plate_schedule_mm=stack, mechanical_frame_sha256=FRAME_HASH, table_digest_sha256=TABLE_HASH,
                    approved=False, summary={}, scope=SCOPE, frame_capacity_status="NOT_IN_THIS_ASSIGNMENT",
                    sections={row["id"]: row for row in f.rows(tables / "Sections.csv")},
                    frame_map=[{k: item[k] for k in ("kind", "member", "zone", "matched_id")} |
                               {"indices": json.loads(item["indices"])} for item in f.rows(tables / "Map.csv")])
    expected = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / (
        "ULS_TBI_" + pin["model"][:12] + "_" + pin["config"][:12] + ".json")
    return SimpleNamespace(engine=engine, root=root, case=case, pin=pin, cfg=cfg, payload=payload, sections=sections, torsion=torsion,
                           boundary=boundary, diagonal=diagonal, schedule=schedule, thickness=thickness,
                           dr=dr, rd=rd, lh=lh, wm=wm, wp=wp, f=f, header=expected)



def trace(label,arm):
    import check_adapter as ca
    require(Path(ca.__file__).resolve()==AD/"check_adapter.py","Wrong trace module")
    ops=ca.Trace()
    model=arm.dr.DesignedModel(ops,arm.schedule,confine_all_ends=True)
    frames={i:model.section(*sec,torsion_factor=arm.torsion.get(str(arm.payload["frames"][i]["object"]),1.)
                             if sec[0]=="BEAM" else 1.,confined=True) for i,sec in arm.sections.items()}
    with patch.object(arm.rd,"FY",550.):
        walls=model.walls(arm.payload,arm.pin["model"])
    ca.check_frames(arm,ops,dict(frames=frames,walls=walls,plates=model.plates))
    require(arm.lh.linear_coupling_beams(arm.case)=="TBI","No shell coupling setup")
    chs=[arm.rd.chs_resistance(f,arm.payload["nodes"]) for f in arm.payload["frames"] if f["category"]=="BRACE"]
    require(len(chs)==112 and all(c["nbc_klr_pass"] and c["K"]==1 for c in chs),"Brace mismatch")
    h=read(HEADERS/"Verified"/(label+"Hinges.json"))
    require(h["variant"]==label and h["model_sha256"]==arm.pin["model"] and h["config_sha256"]==arm.pin["config"]
            and h["modes"]==96 and h["cases"]==6 and h["headers"]==100 and h["steel_MPa"]==550
            and set(h["assignments"])==set(arm.diagonal) and h["pinching"]=="TESTED" and h["stiffness"]==20,
            "Wrong header evidence")
    for key, item in arm.diagonal.items():
        spec=h["assignments"][key]
        require(spec["opening"]==item["beam"] and [spec["count"],spec["diameter_mm"]]==item["diagonal_bars"]
                and math.isclose(item["design_strength_kN"],spec["design_kN"])
                and math.isclose(item["diagonal_angle_deg"],spec["angle_deg"])
                and spec["material"]=="Pinching4" and all(math.isfinite(x)for x in spec["arguments"][:-1])
                and math.isclose(spec["nominal_kN"],spec["arguments"][0]) and spec["arguments"][-1]=="energy",
                "Header mismatch "+key)
    require(not any(k.startswith("openseespy")for k in sys.modules),"Solver imported")
    return dict(frame_segments=len(frames),templates=len(ops.sections),plated_panels=len(ops.plates),
                piers=len(arm.schedule["walls"]),headers=len(arm.diagonal),braces=len(chs),
                FVD="Absent on M5",brace_scope="Count, K and slenderness only",
                elastic_header_ratio=h["highest_ratio"],runtime_verified=False,unloaded_proxy="Required separately")


if __name__=="__main__":
    require(sys.argv[1:]in (["A"],["B"],["A","--report"],["B","--report"]),"Use pair47.py A or B [--report]")
    result=preflight(sys.argv[1])
    if len(sys.argv)==3:
        path=HERE/("Preflight"+sys.argv[1]+".json")
        if path.exists():
            require(read(path)==result,"Prior verification differs. Preserve it.")
        else:
            with path.open("xb") as f:
                f.write(json.dumps(result,indent=2,allow_nan=False).encode()+b"\n")
        print(path,sha(path))
    else:
        print(json.dumps(result,indent=2,allow_nan=False))


