"""One isolated M6, M0–M4 L5R40 window. No service or queue.

Default inspection stops immediately before the solver. --inspect-hosts needs
only the pinned assignment. --run-one requires a matching prior inspection.
"""
import argparse
from collections import Counter
from contextlib import ExitStack,contextmanager
import json
import math
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

sys.dont_write_bytecode=True
import runner as base
from runner import HERE,STUDY,APP,OUT,BASE,CHECKS,MATRIX,read,sha,check,rows,write,Inspected
check(Path(base.__file__),"37fce75f2f2dc746a4660cfeb6fbb8c444749a97b05cc091c3fc51d513434f05")
WIDE=STUDY/"Wide"
sys.path.insert(0,str(WIDE))
check(WIDE/"other_sections.py","3b1aa7c0ae07e1eb851ded50c2572b4d74c161560319d2afdea658f321bc09fb")
import other_sections as profiles
check(WIDE/"l5_gate.py",profiles.GATE)
import l5_gate as elastic
assert Path(elastic.__file__).resolve()==WIDE/"l5_gate.py"
LEGS=BASE/"Build/LegsM2M4M6.csv"
LAYOUTS=("M6","M0","M1","M2","M3","M4")
CHS={"M6":72,"M0":0,"M1":20,"M2":0,"M3":56,"M4":36}
LEVELS={"M2":[13]*20,"M4":[13]*20,"M6":[13]*20+[25]*20}

def holds():
    base.holds()
    elastic.holds()
    assert not (WIDE/"PAUSE_STARTS").exists()

def select(name):
    holds()
    check(MATRIX,"067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea")
    check(CHECKS,"1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62")
    job,=[j for j in read(MATRIX) if j["id"]==name]
    layout,p=job["layout"],job["plan"]
    assert layout in LAYOUTS and job["study"]=="L5R40" and job["enable"] is False
    assert job["plate_schedule_mm"]==[55]*5+[36]*20
    check(OUT/"Study40/Frames/Tables/Digest.json",job["design_table_sha256"])
    event,axis,part=p["event"],p["orientation"],p["peak_part"]
    assert name==f"L5R40_{layout}_{event.replace(' ','-')}_{axis}_ULS_{part}"
    assert p["peak_window"] and p["modes"]==96 and p["limit_state"]=="ULS" and p["level"]=="NONLINEAR_RC"
    assert p["dt_s"]==.0025 and p["tolerance"]==1e-7 and p["damping_percent"]==2.5 and p["beam_axial"]==1e-5
    assert p["braces"]=="BUCKLING" and p["host_policy"]=="REPLACE" and p["scale"]==p["cd_factor"]==1
    assert (p["cd"],p["alpha"])==((5200,.4) if layout in LEVELS else (None,None))
    row,=[r for r in rows(CHECKS) if (r["layout"],r["event"],r["orientation"],int(r["part"]))==(layout,event,axis,part)]
    assert job["intervals_sha256"]==row["intervals_sha256"]
    assert all(float(row[k])==p[k] for k in ("start_s","duration_s"))
    index,=(BASE/"Cases"/layout).rglob("Linked_Motions.json")
    info=read(index)
    assert info["identity"]["model_sha256"]==row["model_sha256"]
    pair=[r for r in info["records"] if r["event"]==event]
    assert [r["component"] for r in pair]==["A","B"]
    for r,k in zip(pair,"xy" if axis=="XY" else "yx",strict=True):
        assert r["content_hash"]==job[f"motion_{k}_sha256"] and r["source_sha256"]==job[f"source_{k}_sha256"]
        check(index.parent/(r["content_hash"]+".txt"),r["content_hash"])
        check(Path(r["source"]),r["source_sha256"])
    return job,pair

def inventory(job,arm):
    """Cross-check current model, actual omitted tags, and registered V-leg endpoints."""
    layout=job["layout"]
    root=STUDY/"L5"/layout/"Cases"/layout
    hosts=arm.hosts
    from components.ui.opensees_studio_case import load_case
    from components.model import damper_hosts,common_sections
    from components.nonlinear_time_history import damped_outrigger as rc
    from components.ui.opensees_studio_inputs import _identity
    case=load_case(root)
    assert root==case.root==arm.case and job["model_sha256"]==case.model_sha256 and job["config_sha256"]==case.config_sha256
    assert arm.cfg["core_trial"]["plate_schedule_mm"]==job["plate_schedule_mm"]
    assert common_sections.case_differences(root)==["Steel plates in the walls: 36 mm and 55 mm instead of 36 mm"]
    check(LEGS,"cda48f757a93eee8d3eae11cb04fac7ec8d9ce3ad9b980af5cbf73b7f98e92c0")
    legs=[r for r in rows(LEGS) if r["layout"]==layout]
    levels=LEVELS.get(layout,[])
    expected={r["source"]:(int(r["i"]),int(r["j"]),int(r["storey"]),r["bay"]) for r in legs}
    assert len(legs)==len(expected)==len(levels)
    assert sorted(expected)==hosts["frames"] and bool(levels)==arm.cfg["outrigger_layout"]["damped"]
    devices=[]
    review_sha=None
    if levels:
        path=damper_hosts.review_path(root,case.model_sha256)
        review=read(path)
        review_sha=sha(path)
        assert review["identity"]==_identity(case) and review["layout"]==layout and review["grid"]==[] and review["active"] is False
        assert review["proposed"]==arm.devices
        for n,r in enumerate(arm.devices,1):
            assert r["parameters"]==dict(K=362478.46104403114,Cd=5200,alpha=.4)
            assert expected[str(r["source_frame"])]==(r["node_i"],r["node_j"],r["storey"],r["bay"])
            devices.append(dict(r,kind="FVD",tag=rc.DEVICE_TAG_BASE+n,nominal_cd=5200.,cd_factor=1.))
        assert sorted(r["storey"] for r in devices)==levels
        assert all(v==2 for v in Counter((r["storey"],r["node_j"]) for r in devices).values())
    tags=rc.host_element_tags(arm.payload,devices)
    assert len(tags)==len(set(tags))==len(levels)
    frames={rc.FRAME_SOLVER_TAG_BASE+n:str(f["object"]) for n,f in enumerate(arm.payload["frames"]) if f["category"]=="BRACE"}
    assert {frames[t] for t in tags}==set(expected)
    retained={t:f for t,f in frames.items() if t not in tags}
    assert len(retained)==CHS[layout] and not (set(retained.values())&set(expected))
    from components.nonlinear_time_history import peak_window
    from tools.preview50_wall import step_cuts
    step_cuts._identity(job,sha(MATRIX))
    check(APP/peak_window.STUDY/"Intervals.json",job["intervals_sha256"])
    print(layout,"assigned CHS",len(retained),"REPLACE hosts",len(tags),"FVD levels",dict(Counter(levels)),
          "Cd 5200, alpha 0.4 per device" if levels else "No dampers",flush=True)
    return case,devices,tags,retained,review_sha

def recorder_coverage(data,audit,stats,states,devices,retained):
    """Require full PIER order. Only the known FVD sign convention remains open."""
    from tools.preview50_wall.coverage import CHANNELS
    groups=read(data/"Member_History_Index.json")["groups"]
    pier,=[x for x in groups if x["category"]=="PIER"]
    assert len(CHANNELS)==12 and tuple(pier["channels"])==tuple(CHANNELS)
    assert len(set(pier["members"]))==len(pier["members"])==375
    assert int(stats["sampled_plate_channels"])==6
    assert stats["status"]==("COVERAGE OPEN" if devices else "INVENTORY CHECKED") and not stats["errors"]
    assert len(rows(audit/"Channels.csv"))==int(stats["peak_channels"])>0
    cuts=rows(audit/"Pier.csv")
    assert len(cuts)==int(stats["simultaneous_shear"])==375 and {r["pier"] for r in cuts}==set(pier["members"])
    coverage=rows(audit/"Coverage.csv")
    expected=[]
    if not retained:
        expected.append(("Braces","ABSENT"))
    if not devices:
        expected.append(("FVD","ABSENT"))
    else:
        expected.append(("Device_Accepted_Step_History.csv","SIGN OPEN"))
        sign,=[r for r in coverage if r["status"]=="SIGN OPEN"]
        assert int(sign["rows"])==states*len(devices) and int(sign["columns"])==13
    assert coverage and Counter((r["source"],r["status"]) for r in coverage if r["status"]!="CHECKED")==Counter(expected)
    assert (audit/"Devices.csv").is_file()==bool(devices) and (audit/"Braces.csv").is_file()==bool(retained)
    if devices:
        items=rows(audit/"Devices.csv")
        assert Counter((int(r["tag"]),r["member"],int(r["storey"]),r["axis"]) for r in items)==Counter(
            (d["tag"],str(d["source_frame"]),d["storey"],d["axis"]) for d in devices)
        assert all(int(r["samples"])==states and r["sign_status"]=="UNVERIFIED"
                   and r["energy_sign_approved"]=="False" for r in items)
    if retained:
        items=rows(audit/"Braces.csv")
        assert len(items)==len(retained) and {int(r["tag"]):r["member"] for r in items}==retained

def verify_result(job,target,folder,result,omitted_tags,retained,receipt,inputs):
    from tools.preview50_wall import step_cuts
    from audit_channels import Audit
    layout,plan=job["layout"],job["plan"]
    axis=plan["orientation"]
    check(folder/"Inputs.json",inputs)
    check(folder/"SignedCuts/Receipt.json",receipt)
    identity=read(target/"Identity.json")
    capture=read(target/"Capture.json")
    assert identity["job"]==job and identity["binding"]==step_cuts._identity(job,inputs)==capture["binding"]
    assert identity["omitted"]==omitted_tags and identity["braces"]==len(retained)==CHS[layout]
    assert not set(omitted_tags).intersection(retained) and capture["receipt_sha256"]==receipt
    card=read(folder/"Inputs.json")
    assert card["plan"]==plan and all(card[k]==job[k] for k in ("layout","model_sha256","config_sha256"))
    devices=card["devices"]
    assert sorted(d["storey"] for d in devices)==LEVELS.get(layout,[])
    assert len(set(omitted_tags))==len(omitted_tags)==len(devices)
    assert all(d["parameters"]==profiles.PARAMETERS and d["cd_factor"]==1 for d in devices)
    assert result["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
    write(folder/"Completed.json",result)
    data=folder/"NONLINEAR_RC"/axis
    summary=read(data/"Case_Summary.json")
    gate=summary["completion_gate"]
    assert gate==result["summary"]["cases"][0]["completion_gate"]
    assert gate["accepted_states"]==capture["states"] and math.isclose(gate["achieved_time_s"],plan["duration_s"],abs_tol=1e-8)
    assert gate["status"]=="TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["time_monotonic"] and gate["accepted_channels_finite"]
    assert summary["diagnostics"]["accepted_test_tolerance"]<=1e-7 and not summary["diagnostics"].get("relaxed_tolerance_steps")
    assert read(data/"Energy_Balance.json")["status"]=="PASS"
    installed=data/"Supplemental_FVD_Installation.json"
    assert installed.is_file()==bool(devices)
    if devices:
        actual=read(installed)
        assert actual["devices"]==devices and actual["host_policy"]=="REPLACE"
        assert actual["removed_host_element_tags"]==omitted_tags and actual["installed_before_gravity"] is True
    braces=read(data/"Buckling_Braces.json")["braces"]
    assert len(braces)==len(retained) and {b["tag"]:str(b["source"]) for b in braces}==retained
    assert all(b["round"] and b["width_m"]==.4064 and b["wall_m"]==.02 for b in braces)
    idx=read(data/"Full_Recorder_Index.json")
    assert idx["samples"]==gate["accepted_states"] and idx["status"]=="COMPLETE"
    assert not idx["unread_elements"] and not idx["unavailable_responses"]
    assert sorted(idx["devices"])==sorted(d["tag"] for d in devices)
    clock=[float(r["time_s"]) for r in rows(data/f"BaseShear_RoofDisplacement_{axis}.csv")]
    signed=step_cuts.verify(folder/"SignedCuts",job,inputs,clock,read(data/"Wall_Pier_Section_Forces.json"),receipt)
    assert signed["states"]==gate["accepted_states"] and signed["peak_matches"]==375
    audit=target/"Audit"
    assert Audit(data).run(audit)==0
    stats,=rows(audit/"Summary.csv")
    assert stats["run"]==folder.name and stats["orientation"]==axis and stats["event"]==plan["event"]
    assert all(stats[k]==job[k] for k in ("layout","model_sha256","config_sha256"))
    assert list(map(float,stats["plate_mm"].split()))==job["plate_schedule_mm"]
    expected=dict(accepted_states=gate["accepted_states"],beam=3300,column=450,wall=3200,
                  coupling_beam=100,plate=3200,pier_cuts=375,fvd=len(devices),brace=len(braces))
    assert all(int(stats[k])==n for k,n in expected.items())
    recorder_coverage(data,audit,stats,gate["accepted_states"],devices,retained)
    write(target/"Finished.json",dict(run=folder.name,gate=gate,completed_sha256=sha(folder/"Completed.json"),
          signed=signed,member_sha256=sha(data/"Member_History.f32"),identity_sha256=sha(target/"Identity.json"),
          audit_status=stats["status"],receipt_sha256=receipt,inputs_sha256=inputs,
          channels={f.name:sha(f) for f in audit.glob("*.csv")},braces=len(braces),FVD=len(devices),
          scope="Finished sizing diagnostic only. Review reference and coverage flags separately."))

def execute(job,pair,target,dry):
    layout,p=job["layout"],job["plan"]
    axis=p["orientation"]
    pack=profiles.pack_path(layout)
    with profiles.runtime("L5R40",layout,pack,outputs=OUT) as ctx:
        from components.nonlinear_time_history import building_exploratory as building,peak_window,wall_coupling_checks as wall
        from components.nonlinear_time_history.batch_execution import _native_worker_environment
        from components.model import lintel_demand_opensees as header
        from tools.preview50_wall import step_cuts
        assert _native_worker_environment()==dict(os.environ)
        case,devices,tags,retained,review=inventory(job,ctx.arm)
        evidence=read(pack/"Evidence.json")
        assert evidence["review_sha256"]==review and evidence["damper_hosts"]==ctx.arm.hosts
        assert read(pack/"Verified.json")["mechanical_frame_sha256"]==job["frame_sha256"]
        assert ctx.runner.coupling_demand(case,"ULS")==ctx.arm.header
        with patch.object(peak_window,"STUDY",str(APP/peak_window.STUDY)):
            piece=peak_window.published_piece(p["event"],axis,p["peak_part"],pair)
        assert all(piece[k]==p[k] for k in ("duration_s","start_s"))
        ordered=pair if axis=="XY" else pair[::-1]
        if not dry:
            base.sample()
        assert target.resolve()==target and target.is_relative_to(HERE) and not target.exists()
        target.mkdir(parents=True)
        folder=target/job["id"].removeprefix("L5R40_")
        folder.mkdir()
        print("[OUTPUT]",folder,flush=True)
        card=dict(plan=p,layout=layout,storeys=ctx.arm.cfg["outrigger_layout"].get("storeys"),devices=devices,
                  device_basis="NUMERICAL_NOMINATION_ONLY" if devices else "NO_DEVICES",sizing_sha256=review,
                  numerical_sizing_sha256=None,other_sections=[],linear_reference=None,scope=ctx.runner.SCOPE,
                  model_sha256=case.model_sha256,config_sha256=case.config_sha256,source_edb_sha256=case.source_edb_sha256,
                  records=[{k:r[k] for k in ("event","component","dt","duration","source_sha256")} for r in ordered])
        write(folder/"Inputs.json",card)
        inputs=sha(folder/"Inputs.json")
        bound=step_cuts._identity(job,inputs)
        solver=building.run
        native=wall.PierForces.sample
        def boundary(cfg):
            assert Path(cfg["output_dir"])==folder/"NONLINEAR_RC" and Path(cfg["live_control_folder"])==folder/"Control"
            assert Path(cfg["model_folder"]).resolve()==ctx.arm.case and cfg["expected_model_sha256"]==job["model_sha256"]
            assert cfg["pair_id"]==p["event"] and cfg["orientations"]==[axis]
            assert cfg["record_start_s"]==p["start_s"] and cfg["duration_s"]==p["duration_s"]
            assert cfg["supplemental_fvd"]==dict(devices=devices,host_policy="REPLACE")
            assert read(folder/"Nonlinear_RC_Config.json")==cfg
            for field,record in zip(("x_path","y_path"),pair,strict=True):
                check(Path(cfg[field]),record["source_sha256"])
            for field,key in (("reinforcement_design","expected_reinforcement_sha256"),("wall_boundary_manifest","expected_boundary_sha256")):
                path=Path(cfg[field])
                assert path.parent==folder and read(path)==read(pack/path.name)
                check(path,cfg[key])
            assert cfg["expected_reinforcement_sha256"]==ctx.schedule_sha256
            strength=folder/"Coupling_Beam_Strength.json"
            check(strength,cfg["coupling_beam_demand_sha256"])
            assert read(strength)==ctx.strength
            assert cfg["dt_s"]==.0025 and cfg["scale"]==1 and cfg["beam_axial_stiffness_ratio"]==1e-5
            assert cfg["inherent_damping_ratio"]==.025 and cfg["transient_system"]=="Pardiso"
            assert cfg["convergence_tolerance"]==1e-7 and cfg["final_relaxed_tolerance"] is None
            assert cfg["brace_model"]=="BUCKLING" and os.environ["OPENSEES_SUPPORT_CASE"]=="PHYSICAL_32"
            assert os.environ["OPENSEES_SEISMIC_MASS_POLICY"]=="SOURCE_DISTRIBUTED" and os.environ["OPENSEES_GRAVITY_PROFILE"]=="SEISMIC_SOURCE"
            assert all(cfg[k] for k in ("base_motion_audit","all_members_nonlinear","member_histories","full_recorders","energy_balance","wall_coupling_checks"))
            paths={"output_dir","live_control_folder","wall_boundary_manifest","reinforcement_design","x_path","y_path","model_folder"}
            ident=dict(binding=bound,job=job,script_sha256=sha(Path(__file__)),matrix_sha256=sha(MATRIX),
                       recorder_sha256=sha(Path(step_cuts.__file__)),audit_sha256=sha(HERE/"audit_channels.py"),
                       evidence=evidence,config={k:v for k,v in cfg.items() if k not in paths},
                       omitted=tags,braces=len(retained),cuts=375,actions_per_cut=24,
                       scope="Isolated L5R40 diagnostic. No member acceptance or production authorization.")
            write(target/"Identity.json",ident)
            print("Verified solver boundary",job["id"],inputs,flush=True)
            if dry:
                raise Inspected
            assert ident==read(HERE/"OtherInspected"/job["id"]/"Identity.json")
            holds()
            recorder=None
            with ExitStack() as stack:
                def capture(obj,t,*,shared=None):
                    nonlocal recorder
                    assert shared is not None and not shared
                    if recorder is None:
                        recorder=stack.enter_context(step_cuts.Recorder(folder/"SignedCuts",job,inputs,obj))
                    assert recorder.p is obj
                    value=native(obj,t,shared=shared)
                    recorder.capture(t,shared)
                    return value
                stack.enter_context(patch.object(wall.PierForces,"sample",capture))
                summary=solver(cfg)
                assert recorder is not None
            assert recorder.receipt_sha256
            write(target/"Capture.json",dict(receipt_sha256=recorder.receipt_sha256,states=recorder.states,binding=bound))
            return summary
        with patch.object(building,"run",boundary),patch.object(header,"run_lintel_demand",side_effect=RuntimeError("No demand solve")):
            try:
                result=ctx.runner.run_nonlinear_rc(case,p,devices,ordered,folder)
            except Inspected:
                assert dry
                return
        assert not dry
        verify_result(job,target,folder,result,tags,retained,read(target/"Capture.json")["receipt_sha256"],inputs)

@contextmanager
def lock(path):
    import msvcrt
    assert path.resolve()==path
    with path.open("a+b") as fp:
        fp.seek(0)
        try:
            msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            print("Busy",path.name,flush=True)
            raise SystemExit(2) from exc
        yield

def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("job")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--inspect-hosts",action="store_true")
    group.add_argument("--resources",action="store_true")
    group.add_argument("--run-one",action="store_true")
    args=parser.parse_args()
    job,pair=select(args.job)
    if args.inspect_hosts:
        inventory(job,profiles.profile(job["layout"]).arm)
        return
    target=HERE/"Runs"/args.job
    dry=HERE/"OtherInspected"/args.job
    assert target.resolve()==target and not target.exists(),"Existing attempt, check its receipt"
    if not (args.resources or args.run_one):
        if not dry.exists():
            execute(job,pair,dry,True)
            return
        # Validate existing input identities without rewriting inspected files.
        profile=profiles.profile(job["layout"])
        evidence=profiles.demand(profile)
        pack=profiles.pack_path(job["layout"])
        profiles.verify(profile,profiles.attach(profile,evidence),pack,evidence)
        inventory(job,profile.arm)
    if not (dry/"Identity.json").is_file():
        raise profiles.Pending("Verified solver-boundary inspection required")
    prior=read(dry/"Identity.json")
    assert prior["job"]==job and prior["script_sha256"]==sha(Path(__file__))
    assert prior["evidence"]==read(profiles.pack_path(job["layout"])/"Evidence.json")
    assert prior["recorder_sha256"]==sha(APP/"tools/preview50_wall/step_cuts.py")
    assert prior["audit_sha256"]==sha(HERE/"audit_channels.py")
    if not (args.resources or args.run_one):
        print("Verified inspection",args.job,prior["binding"]["inputs_sha256"])
        return
    with lock(HERE/"L5SingleCase.lock"):
        with lock(STUDY/"Admission.lock"):
            samples=[]
            for i in range(1 if args.resources else 3):
                if i:
                    time.sleep(30)
                holds()
                samples.append(base.sample())
            if args.resources:
                return
            if any(x[k]!=samples[0][k] for x in samples for k in ("workers","C36","elastic")):
                raise SystemExit(2)
            assert args.run_one and select(args.job)==(job,pair) and not target.exists()
            write(HERE/f"{args.job}_admission_{time.time_ns()}.json",dict(
                pid=os.getpid(),created=base.psutil.Process().create_time(),samples=samples))
        execute(job,pair,target,False)

if __name__=="__main__":
    try:
        main()
    except profiles.Pending as exc:
        print(str(exc),flush=True)
        raise SystemExit(2)
