"""Inspect one isolated M5 unloaded TBI proxy. Only --launch requests a new analysis."""
import argparse
import json
import math
import msvcrt
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

if not __debug__ or os.name != "nt":
    raise RuntimeError("Use Windows and enabled assertions")
sys.dont_write_bytecode = True
for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_THREAD_LIMIT"):
    os.environ[k] = "1"
os.environ.update(MKL_THREADING_LAYER="SEQUENTIAL", MKL_DYNAMIC="FALSE", PYTHONDONTWRITEBYTECODE="1")
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]
BASE = OUT / "Study40/Lower5"
BUILD = OUT / "Study46/BuildPair"
HEADERS = HERE.parent / "Header/Verified"
sys.path.insert(0, str(OUT/"Study46/Response"))
import hashlib


def pin(path, expected):
    assert path.resolve() == path
    with path.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest() == expected, path


pin(OUT/"Study46/Response/response46.py", "e1530be3cada7bd8e5844f537a3937bb41ea38fbe3888b0c954dc9a8a72eed9a")
pin(BASE/"Header/header.py", "f8e62ca038165b0b392b01f111d480f79fc2b2bed016b2a74c1682c4b233c9b9")
pin(BASE/"Header/proxy96.py", "223b4dc3e1a147a5b8c64bdbc7f8caaa767cef83b5a469c55ff4e6bdc0b41c4e")
import response46
ep = response46.ep
sys.path.insert(0, str(BASE/"Header"))
import proxy96
import header
sha, read = ep.digest, ep.read
H = dict(A="674573f383ffc71c4aefeecccade4f33100b5af3f222c875206a04e3b5215506",
         B="5210049600ebcf4afb91ac9c623389c71e9db71bb8e8a24f799c9c2070349ed5")
INPUTS = (ep.MODEL, ep.CONFIG, "OpenSees_Complete_Export_Report_V118.json",
          "OpenSees_Load_Conversion_Audit.json", "OpenSees_Source_Model_Metadata_V118.json",
          "OpenSees_Element_Connectivity.json", "OpenSees_Section_Assignment_Audit.json",
          "NBC105_ESM_Story_Weights_Assembled_V118.csv", ep.LAYOUT, ep.SITE)


def protect(event, args):
    if event == "open":
        path, _, flags = args
        if isinstance(path,(str,bytes)) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND):
            if os.fsdecode(path).lower() != os.devnull:
                if not Path(os.fsdecode(path)).resolve().is_relative_to(HERE):
                    raise PermissionError("Proxy writes must stay under Study47/Proxy")


def prepare(label):
    root = BUILD / "EA" / label
    engine, case = root/"Engine", root/"Cases/M5"
    proxy96.ENGINE = engine
    proxy96.setup()
    assert Path(sys.executable).resolve() == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
    ep.guard()
    ep.gate.check(BUILD/"v1/Summary.csv",ep.PIN)
    model, = [r for r in ep.table(BUILD/"v1/Summary.csv") if r["variant"] == label]
    ep.stage(label, root, case, engine, model, False)
    for key, digest in proxy96.PIN.items():
        if key == ep.CS:
            assert (engine/key).read_bytes() == ep.variant_code(label)
        else:
            pin(engine/key,digest)
    pin(HEADERS/(label+"Hinges.json"),H[label])
    hinge = read(HEADERS/(label+"Hinges.json"))
    for k in ("model_sha256","config_sha256"):
        assert model[k] == hinge[k]
    records = response46.extract(label,model,[])
    assert records["baseline"] == records["spectrum"] == "VERIFIED"
    assert records["supports"] == 32 and records["modes"] == 96
    assert not any(read(path)["status"] != "FINISHED" for path in ep.gate.status(case))
    files = {key:sha(case/key) for key in INPUTS}
    for key in INPUTS[:-2]:
        pin(BUILD/"v1"/label/"Cases/M5"/key, files[key])
    assert files[ep.MODEL] == model["model_sha256"] and files[ep.CONFIG] == model["config_sha256"]
    from components.model import lintel_beam_hinge as lh, lintel_demand_opensees as ld, common_sections
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
    assert Path(lh.__file__).resolve().is_relative_to(engine)
    assert Path(ld.__file__).resolve().is_relative_to(engine)
    common_sections.require_current(case)
    site = read(case/ep.SITE)
    assert all(site[k]==header.TBI[k] for k in ("Z","soil","I","rmu","omegau","omegas"))
    assert ld.spectrum_inputs(header.TBI)==header.TBI and lh.linear_coupling_beams(case)=="TBI"
    payload = read(case/ep.MODEL)
    assert ld.lintel_geometry(payload,lh.lintel_objects())==header.GEOMETRY
    objects = lh.lintel_beam_hinge_plan(payload,"TBI",False,model_dir=case)
    openings = node_derived_pier_layout(payload,files[ep.MODEL])["openings"]
    names = {}
    for op in openings:
        cells = [payload["shells"][i] for i in op["header_shell_indices"]]
        assert len(cells)==2 and all(not c["properties"].get("steel_plate_m") for c in cells)
        oid, = {str(c["object"]) for c in cells}
        assert oid not in names
        spec = hinge["assignments"][oid]
        assert spec["opening"] == op["id"] and spec["bay"] == objects[oid]["bay"]
        assert spec["storey"] == int(objects[oid]["story"][5:]) and objects[oid]["fy_mpa"] == 550
        names[oid] = op["id"]
    assert len(names) == len(set(names.values())) == 100 and set(objects) == set(names) == set(hinge["assignments"])
    filename = f"ULS_TBI_{files[ep.MODEL][:12]}_{files[ep.CONFIG][:12]}.json"
    native = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / filename
    ctx = (case,lh.model_identity(case),payload,names,native)
    assert not any(m.startswith("openseespy") for m in sys.modules)
    return ctx, files, hinge


def verify(ctx, path, hinge):
    raw = header.verify_raw(ctx,path)
    assert raw["nmodes"]==96 and min(raw["periods_s"])>1/33
    assert raw["damper_hosts"]==dict(status="NOT_A_DAMPED_LAYOUT",frames=[])
    assert raw["basis"] == "TBI" and raw["gravity_patterns_removed"] is True
    ratios = {str(r["object"]):r["vu_kN"]/hinge["assignments"][str(r["object"])]["design_kN"] for r in raw["lintels"]}
    assert len(ratios)==100 and all(0 < r < math.inf for r in ratios.values())
    return dict(receipt_sha256=sha(path),model_sha256=hinge["model_sha256"],config_sha256=hinge["config_sha256"],
                mode_count=96,mass=raw["effective_modal_mass_ratio"],T1_s=raw["periods_s"][0],headers=len(ratios),
                peak_kN=max(r["vu_kN"] for r in raw["lintels"]),max_ratio=max(ratios.values()),
                governing_object=max(ratios,key=ratios.get),over=sum(v>1 for v in ratios.values()),
                scope="Dedicated unloaded TBI ULS CQC proxy. No design approval or nonlinear run.")


def holds(root):
    ep.holds(root)
    for folder in (HERE,HERE.parent):
        assert not any((folder/k).exists() for k in ("Pause","STOP","PAUSE_STARTS"))
    for p in (BUILD/"EA").glob("*/Elastic/*Resources.json"):
        r = read(p)
        if psutil.pid_exists(r["pid"]):
            assert psutil.Process(r["pid"]).create_time() != r["started"], "Original elastic controller active"


def exclude_other_trials():
    # A separately owned T1 process can be absent from the Study42 runner table.
    for proc in psutil.process_iter(["name","cmdline"]):
        if proc.pid == os.getpid() or not (proc.info["name"] or "").lower().startswith("python"):
            continue
        args=proc.info["cmdline"]
        if not args:
            raise RuntimeError("Cannot establish the active Python inventory")
        if any(Path(v).name.lower() in {"nonlinear_run.py","proxy47.py","nonlinear_demand.py"}
               or "outriggerbeams" in v.lower() for v in args):
            raise RuntimeError(f"Separate trial active, pid {proc.pid}. No admission.")


def sample(root):
    holds(root)
    exclude_other_trials()
    if ep.gate.worker_table():
        # The existing elastic gate verifies owner, birth, model, clock and time remaining.
        return ep.owner(root,"baseline")
    rec = ep.gate.sample()
    assert not rec["workers"]
    for proc in psutil.process_iter(["name","cmdline"]):
        if proc.pid==os.getpid() or not (proc.info["name"] or "").lower().startswith("python"):
            continue
        args = proc.info["cmdline"]
        assert args, "Cannot verify idle Python inventory"
        names = {Path(k).name.lower() for k in args if k.endswith(".py")}
        assert not names.intersection({"runner.py","other.py","continuation.py","m5_batch.py","isolated.py",
                                       "proxy96.py","batch46.py","elastic_pair.py","l5_gate.py"})
    return rec


def run(label, ctx, inputs, hinge):
    from components.model.lintel_demand_opensees import run_lintel_demand
    from threadpoolctl import threadpool_limits
    root = BUILD/"EA"/label
    case, _, _, _, native = ctx
    dest = HERE/label
    shared = ep.STUDY/"Admission.lock"
    assert not dest.exists() and dest.resolve()==dest and shared.resolve()==shared
    with shared.open("rb") as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        samples = []
        for i in range(3):
            if i:
                time.sleep(30)
            samples.append(sample(root))
        assert all(r["workers"] == samples[0]["workers"] for r in samples)
        if samples[0]["workers"]:
            for k in ("owner","job"):
                assert all(r[k] == samples[0][k] for r in samples)
            assert len({r["clock"]["run_id"] for r in samples})==1
            a,b,c = [r["clock"]["time_s"] for r in samples]
            assert a < b < c
        assert {key:sha(case/key) for key in inputs}==inputs
        assert not native.exists() and not dest.exists()
        holds(root)
        dest.mkdir(exist_ok=False)
        ep.gate.save(dest/"Admission.json",dict(samples=samples,variant=label,inputs=inputs,pid=os.getpid(),
                  created=psutil.Process().create_time(),script_sha256=sha(Path(__file__)),header_map_sha256=H[label]))
        with tempfile.TemporaryDirectory(dir=dest) as tmp, threadpool_limits(limits=1):
            scratch = Path(tmp)
            local = scratch/"Cases/M5"
            for key,digest in inputs.items():
                (local/key).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(case/key,local/key)
                pin(local/key,digest)
            from components.model.common_sections import require_current
            require_current(local)
            holds(root)
            assert not native.exists()
            exclude_other_trials()
            raw = run_lintel_demand(local,header.TBI,basis="TBI",nmodes=96,axes=("X","Y"),scratch_dir=scratch)
            candidate = dest/"Candidate.json"
            ep.gate.save(candidate,raw)
            info = verify(ctx,candidate,hinge)
            assert {k:sha(case/k) for k in inputs}==inputs and not native.exists()
            assert not any(str(p) in json.dumps(raw) for p in (OUT,scratch))
            target = dest/native.name
            candidate.rename(target)
            assert verify(ctx,target,hinge)==info
            ep.gate.save(dest/"Verified.json",info)
            print(info,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("variant",choices=("A","B"))
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--resources",action="store_true")
    mode.add_argument("--launch",action="store_true")
    args=parser.parse_args()
    os.chdir(HERE)
    for key in ("MPLCONFIGDIR","TMP","TEMP","TMPDIR"):
        os.environ[key]=str(HERE)
    sys.addaudithook(protect)
    ctx, inputs, hinge = prepare(args.variant)
    dest = HERE/args.variant
    native = ctx[-1]
    files = [p for p in (native,dest/native.name) if p.is_file()]
    if files:
        assert len(files) == 1, "Duplicate receipts"
        info = verify(ctx,files[0],hinge)
        if files[0].parent == dest:
            assert read(dest/"Verified.json") == info
        print("Existing proxy",info)
    elif dest.exists():
        raise RuntimeError("Existing reservation without a verified receipt. Investigate without retrying.")
    elif args.launch:
        run(args.variant,ctx,inputs,hinge)
    else:
        if args.resources:
            print(sample(BUILD/"EA"/args.variant))
        print("Inputs verified",args.variant,len(ctx[3]),"openings. Unloaded TBI receipt absent. No analysis launched.")


if __name__=="__main__":
    main()
