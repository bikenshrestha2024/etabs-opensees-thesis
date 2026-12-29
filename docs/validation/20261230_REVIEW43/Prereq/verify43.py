"""Verify L5 prerequisites from frozen source files. No solver or scheduler imports.

Run from the repository with python -B -X utf8 verify43.py. By default the
script compares all products with the source. --emit creates missing files
beside this script in outputs/Study43/Prereq, without replacing existing files.
"""
from collections import Counter
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import sys

if not __debug__:
    raise RuntimeError("Enable assertions")
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name=="nt" else 15)
HERE=Path(__file__).resolve().parent
PARSER=argparse.ArgumentParser(description=__doc__)
PARSER.add_argument("--outputs",type=Path,default=Path.cwd().parent/"outputs")
PARSER.add_argument("--emit",action="store_true")
ARGS=PARSER.parse_args()
OUT=ARGS.outputs.resolve()
A=OUT/"Study42/Adapter"
W=OUT/"Study42/Wide"
M5=OUT/"Study40/Lower5"
PACK="07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand"
FRAME="008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f"
TABLES=OUT/"Study40/Frames/Tables"
PRODUCTS={}
DATA="OpenSees_Complete_Model_Data_V118.json"
CFG=DATA.replace("Data","Config")


def sha(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read(f):
    return json.loads(f.read_bytes())


def rows(f):
    with f.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def csv_bytes(records):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,list(records[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue().encode()


def add(name,data):
    assert name not in PRODUCTS
    if isinstance(data,dict):
        data=(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    assert not re.search(rb"(?i)([a-z]:[/\\]|/(users|home|mnt)/|\\\\|file://)",data),name
    PRODUCTS[name]=data


def close(a,b):
    return math.isclose(a,b,rel_tol=1.e-10,abs_tol=1.e-9)


def same(rec,model,config):
    assert rec["model_sha256"]==model and rec["config_sha256"]==config


def setup():
    assert sha(A/"Pins.json")=="cb9032b823871ea8c68aa041edb4ee93f5352ff25ed05ca33491b35897965312"
    assert sha(W/"l5_inputs.json")=="afaa7957095136abdfc07188c3a1e19c5f27f3f1dbb63937236b9aeee4e93f55"
    pinned=read(A/"Pins.json")["L5R40"]
    inputs=read(W/"l5_inputs.json")
    for rel,sig in inputs["source"].items():
        assert sha(OUT/rel)==sig, rel
    for rel,sig in pinned["engine"].items():
        assert sha(M5/"Engine/components"/rel)==sig, rel
    assert sha(TABLES/"Digest.json")=="bac9b342893760bc5a4d0e2d02a362dbd5223b17b425cf1f47908bb83949e75d"
    for name,sig in read(TABLES/"Digest.json").items():
        assert sha(TABLES/name)==sig
    return pinned["cases"],inputs


def geometry(layout,case,build,pack):
    with (case/DATA).open("rb")as fp:
        prefix,marker,_=fp.read(10*2**20).partition(b'  "gravity":')
    assert marker
    payload=json.loads(prefix+b'"gravity":{}}')
    assert payload["config_sha256"]==build["config_sha256"]
    cfg=read(case/CFG)
    assert cfg["member_scope"]["study"]=="L5R40" and cfg["member_scope"]["layout"]==layout
    assert cfg["outrigger_layout"]["variant"]==layout
    assert cfg["core_trial"]["plate_schedule_mm"]==[55]*5+[36]*20
    design=read(pack/"Reinforcement_Design.json")
    same(design,build["model_sha256"],build["config_sha256"])
    assert design["plate_schedule_mm"]==cfg["core_trial"]["plate_schedule_mm"]
    assert design["mechanical_frame_sha256"]==FRAME and not design["approved"]
    assert design["table_digest_sha256"]==sha(TABLES/"Digest.json")
    assert design["coupling_beams"]==read(TABLES/"WallAndHeader.json")["coupling_beams"]
    assert design["sections"]=={v["id"]:v for v in rows(TABLES/"Sections.csv")}
    log=read(pack/"Designed_Reinforcement_In_Model.json")
    assert log["design_sha256"]==sha(pack/"Reinforcement_Design.json")
    assert log["frame_elements"]==3750 and log["frame_sections"]==90 and log["steel_fy_MPa"]==550
    assert log["frame_cores_confined"]=={"BEAM":True,"COLUMN":True}
    tags={v["section_tag"]:v for v in log["layouts"] if "section_tag" in v}
    assert len(tags)==90
    used=set()
    for source,assignment in zip(rows(TABLES/"Map.csv"),design["frame_map"],strict=True):
        indices=json.loads(source["indices"])
        assert assignment==dict(indices=indices,**{k:source[k] for k in ("member","zone","kind","matched_id")})
        s=design["sections"][source["matched_id"]]
        for i,nodes in zip(indices,json.loads(source["ordered_nodes"]),strict=True):
            el=payload["frames"][i]
            assert i not in used and el["nodes"]==nodes and str(el["object"])==source["member"]
            used.add(i)
            tag=tags[log["frame_section"][str(i)]]
            assert el["category"]==tag["kind"]==s["kind"]
            for k in ("width","depth"):
                assert close(1000*el["physical_"+k+"_m"],tag[k+"_mm"]) and tag[k+"_mm"]==float(s[k+"_mm"])
            assert tag["bars"]==int(s["bars"]) and tag["hoop_mm"]==float(s["link_mm"])
    assert len(used)==3750
    plates={}
    for i,p in enumerate(payload["shells"]):
        t=p["properties"].get("steel_plate_m")
        if t:
            assert p["properties"]["thickness"]==.6
            z=max(payload["nodes"][str(n)][2] for n in p["nodes"])
            assert t==(.055 if z<=20.000001 else .036)
            plates[str(i)]=t
    assert plates==log["wall_plate_m_by_shell"] and Counter(plates.values())=={.055:640,.036:2560}
    assert len(design["walls"])==225
    for wall in design["walls"]:
        assert wall["plate_mm"]==(55 if wall["z_m"]<20 else 36)
        assert wall["thickness_mm"]==600 and wall["net_mm"]+wall["plate_mm"]==600
    braces=[v for v in payload["frames"] if v["category"]=="BRACE"]
    chs=[v for v in braces if v["properties"].get("round_m")==[.4064,.02]]
    assert all(v["properties"]["E"]==200e6 for v in chs)
    hosts={v["object"]:v for v in braces if v not in chs}
    assert len(chs)==build["CHS"] and len(hosts)==build["FVD"]==len(braces)-len(chs)
    level=Counter()
    legs=[]
    review_hash=None
    if hosts:
        path=case/"09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"/build["model_sha256"]/"Inverted_V_Review.json"
        review=read(path)
        review_hash=sha(path)
        same(review["identity"],build["model_sha256"],build["config_sha256"])
        assert review["layout"]==layout and review["selected"]==dict(Cd=5200,K=362478.46104403114,alpha=.4)
        legs=review["proposed"]
        assert sorted(v["source_frame"] for v in legs)==sorted(hosts)
        assert set(Counter(v["node_j"]for v in legs).values())=={2}
        for v in legs:
            assert v["node_i"] in hosts[v["source_frame"]]["nodes"] and v["parameters"]==review["selected"]
            x,y=[payload["nodes"][str(v[k])]for k in ("node_i","node_j")]
            assert close(y[2],{13:51.8,25:99.6}[v["storey"]]) and close(y[2]-x[2],3.8)
            assert tuple(round(abs(x[k]-y[k]),7)for k in (0,1))=={"X":(3.,0.),"Y":(0.,3.)}[v["axis"]]
            level[v["storey"]]+=1
    assert (len(chs),level[13],level[25])==[(0,0,0),(20,0,0),(0,20,0),(56,0,0),(36,20,0),(112,0,0),(72,20,20)][int(layout[1])]
    omitted=dict(frames=sorted(hosts),status="OMITTED" if hosts else "NOT_A_DAMPED_LAYOUT")
    return level,review_hash,omitted,cfg["wall_flexural_stiffness_basis"]


def baseline(layout,root,case,build):
    path=root/"Elastic/baselineReceipt.json"
    b=read(path)
    same(b,build["model_sha256"],build["config_sha256"])
    assert b["status"]=="FINISHED" and b["design_acceptance"]=="NOT_VERIFIED"
    assert Path(b["export"])==case
    assert sum(sha(f)==sha(path) for f in case.glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json"))==1
    jobs={j["key"]:j for j in b["jobs"]}
    assert set(jobs)=={"GRAVITY","LOAD_PATH","MODAL_ULS"} and len(b["jobs"])==3
    assert all(j["status"]=="DONE" and j["seconds"]>0 for j in jobs.values())
    assert len(jobs["LOAD_PATH"]["results"])==6 and all(row.endswith("PASS")for row in jobs["LOAD_PATH"]["results"])
    if layout not in ("M0","M6"):
        clean={k:b[k]for k in ("status","config_sha256","model_sha256","design_acceptance")}
        clean["baseline_sha256"]=sha(path)
        clean["jobs"]=[{k:j[k]for k in ("key","results","status","seconds")}for j in b["jobs"]]
        add(f"L5/{layout}/Elastic/Baseline.json",clean)
    gfile,=(case/"02_GRAVITY").rglob("Direct_OpenSees_Gravity_Summary.json")
    g=read(gfile)
    assert g["ok"] and g["support_case"]=="PHYSICAL_32" and g["support_count"]==32
    assert Path(g["case_folder"])==gfile.parent and g["profile"]=="GRAVITY_1.0D_1.0L"
    assert close(g["applied_downward_load_kN"],build["full_D_L_kN"])
    assert abs(g["global_vertical_residual_kN"])<1e-6 and close(g["total_vertical_reaction_kN"]-g["applied_downward_load_kN"],g["global_vertical_residual_kN"])
    mfile=Path(jobs["MODAL_ULS"]["output"])/"02_RESULTS/NBC105_Modal_V111.json"
    assert mfile.resolve().is_relative_to(case/"04_MODAL/RUNS/ULS")
    m=read(mfile)
    assert m["model_sha256"]==build["model_sha256"] and m["model_config_sha256"]==build["config_sha256"]
    assert m["limit_state"]=="ULS" and m["gravity_profile"]=="SEISMIC_SOURCE" and m["seismic_mass_policy"]=="SOURCE_DISTRIBUTED"
    sp=m["selected_support_case_verification"]
    assert (sp["selected_profile"],sp["actual_supports"])==("PHYSICAL_32",32)
    assert m["requested_modes"]==m["returned_modes"]==len(m["rows"])==96 and not m["modes_at_or_above_33_Hz"]
    for index,v in enumerate(m["rows"],1):
        assert int(v["mode"])==index and 0<v["frequency_Hz"]<33
        assert close(v["frequency_Hz"]*v["period_s"],1.)
    for k in "XY":
        pct=m["cumulative_U"+k+"_percent"]
        assert 90<=pct<=100.0001 and m["U"+k+"_90_percent_reached"] is True
        assert close(float(m["rows"][-1]["U"+k+"_cumulative_percent"]),pct)
    return g,m,sha(path),sha(gfile),sha(mfile)

def verify(layout,pin,inputs):
    historical=layout=="M5"
    root=M5 if historical else OUT/"Study42/L5"/layout
    pack=A/"L5R40" if historical else W/"Packs"/layout
    case=root/"Cases"/layout
    bfile=root/"Build"/f"Built{layout}.json"
    build=read(bfile)
    model,config=sha(case/DATA),sha(case/CFG)
    assert build["layout"]==layout and pin["model"]==model and pin["config"]==config
    same(build,model,config)
    if not historical:
        for rel,sig in inputs[layout].items():
            if rel!="runtime_sha256":
                assert sha(OUT/rel)==sig,rel
    vf=pack/"Verified.json"
    verified=read(vf)
    same(verified,model,config)
    assert verified["layout"]==layout and verified["study"]=="L5R40"
    assert verified["verified_commands"] and not verified["solver_run"] and verified["mechanical_frame_sha256"]==FRAME
    assert set(verified["sha256"])=={"HeaderMap.csv","Wall_Boundary_Zones.json","Designed_Reinforcement_In_Model.json",
                                     "Reinforcement_Design.json","Coupling_Beam_Strength.json"}
    for name,sig in verified["sha256"].items():
        assert sha(pack/name)==sig
    zone=read(pack/"Wall_Boundary_Zones.json")
    assert zone["model_sha256"]==model and len(zone["panels"])==1150
    level,review_hash,hosts,basis=geometry(layout,case,build,pack)
    g,m,bs,gs,ms=baseline(layout,root,case,build)
    hf=case/PACK/f"ULS_TBI_{model[:12]}_{config[:12]}.json"
    h=read(hf)
    assert sha(hf)==verified["header_sha256"]
    assert h["model_data_sha256"]==model and h["model_config_sha256"]==config and h["damper_hosts"]==hosts
    assert h["basis"]=="TBI" and h["modal_mass_gate"]=="PASS_90_PERCENT" and h["gravity_patterns_removed"]
    assert h["nmodes"]==h["modal_static_solves"]==len(h["periods_s"])==96 and min(h["periods_s"])>1/33
    assert h["support_case"]=="PHYSICAL_32" and h["seismic_mass_policy"]=="SOURCE_DISTRIBUTED"
    assert h["geometry"]==dict(depth_m=1.5,tw_m=.6,ln_m=2.,fck_mpa=45.)
    assert h["spectrum_config"]==dict(limit_state="ULS",soil="C",Z=.35,I=1.,rmu=3.5,omegau=1.4,omegas=1.2,damping=.05)
    assert h["input_identity"]==g["input_identity"]
    assert h["stiffness_status"]==m["modal_model_basis_audit"]["case_stiffness_basis"]
    assert all(.9<=h["effective_modal_mass_ratio"][k]<=1.000001 for k in "XY")
    trace=read(pack/"Coupling_Beam_Strength.json")
    inputs_by_name={v["object"]:v for v in h["lintels"]}
    rows_by_name={v["object"]:v for v in trace["lintels"]}
    mappings=rows(pack/"HeaderMap.csv")
    beams={x["beam"]:x for x in read(pack/"Reinforcement_Design.json")["coupling_beams"]}
    assert len(mappings)==len(h["lintels"])==len(trace["lintels"])==verified["headers"]==100
    assert len(inputs_by_name)==100 and set(inputs_by_name)==set(rows_by_name)=={v["object"]for v in mappings}
    assert len(beams)==100 and set(beams)=={v["opening"]for v in mappings}
    assert all(trace[k]==h[k]for k in h if k not in ("source","lintels"))
    for item in mappings:
        k=item["object"]
        raw=inputs_by_name[k]
        assert raw["story"]==item["story"] and raw["bay"]==item["bay"]
        assert 0<=min(raw["v_X_kN"],raw["v_Y_kN"]) and raw["vu_kN"]>0
        assert raw["vu_kN"]==max(raw["v_X_kN"],raw["v_Y_kN"])==float(item["elastic_CQC_kN"])
        assert raw["vu_kN"]==raw["v_"+raw["governing_axis"]+"_kN"]
        sec=beams[item["opening"]]
        n,d=sec["diagonal_bars"]
        assert n==int(item["diagonal_count"]) and d==int(item["bar_mm"])
        angle=sec["diagonal_angle_deg"]
        assert angle==float(item["angle_deg"])
        vn=2*.55*n*math.pi*d*d/4*math.sin(math.radians(angle))
        cap=sec["design_strength_kN"]
        assert close(vn,float(item["hinge_nominal_kN"])) and close(.87*vn,cap) and close(cap,float(item["design_strength_kN"]))
        assert rows_by_name[k]==dict(raw,elastic_vu_kN=raw["vu_kN"],vu_kN=cap)
        assert close(raw["vu_kN"]/cap,float(item["CQC_over_design_strength"]))
    critical=max(mappings,key=lambda x:float(x["CQC_over_design_strength"]))
    ratio=float(critical["CQC_over_design_strength"])
    assert close(ratio,verified["max_elastic_CQC_over_design_strength"])
    peak=max(h["lintels"],key=lambda x:x["vu_kN"])
    if historical:
        assert pin["header"]==sha(hf)==sha(M5/"Header"/("Verified_"+hf.name))
        evidence_sig=receipt_sig=""
    else:
        evidence=pack/"Evidence.json"
        receipt=root/"Elastic/headerReceipt.json"
        evidence_sig,receipt_sig=sha(evidence),sha(receipt)
        assert read(receipt)==dict(model_sha256=model,config_sha256=config,sha256=sha(hf),modal_sha256=ms,
                                   count=100,modes=96,mass=h["effective_modal_mass_ratio"],peak_kN=peak["vu_kN"])
        assert read(evidence)==dict(study="L5R40",layout=layout,model_sha256=model,config_sha256=config,
            review_sha256=review_hash,damper_hosts=hosts,inputs_sha256=sha(W/"l5_inputs.json"),gate_sha256=sha(W/"l5_gate.py"),
            adapter_sha256=sha(A/"matched_sections.py"),binding_sha256=sha(W/"other_sections.py"),
            trace_sha256=sha(A/"check_adapter.py"),baseline_sha256=bs,modal_sha256=ms,verified_sha256=sha(vf),
            header_receipt_sha256=receipt_sig,header_sha256=sha(hf))
        if layout!="M6":
            add(f"L5/{layout}/Elastic/headerReceipt.json",receipt.read_bytes())
            for f in (vf,evidence,pack/"HeaderMap.csv"):
                add(f"Wide/Packs/{layout}/"+f.name,f.read_bytes())
    return dict(layout=layout,study="L5R40",modes=96,T1_s=m["rows"][0]["period_s"],
        mass_X=m["cumulative_UX_percent"]/100,mass_Y=m["cumulative_UY_percent"]/100,CHS=build["CHS"],
        FVD=build["FVD"],FVD_13=level[13],FVD_25=level[25],Cd=5200 if level else "",alpha=.4 if level else "",
        gravity_kN=g["applied_downward_load_kN"],reaction_kN=g["total_vertical_reaction_kN"],
        residual_kN=g["global_vertical_residual_kN"],headers=100,header_modes=96,
        header_mass_X=h["effective_modal_mass_ratio"]["X"],header_mass_Y=h["effective_modal_mass_ratio"]["Y"],
        peak_input_kN=peak["vu_kN"],max_CQC_strength=ratio,critical_object=critical["object"],
        critical_story=critical["story"],critical_opening=critical["opening"],critical_input_kN=float(critical["elastic_CQC_kN"]),
        critical_strength_kN=float(critical["design_strength_kN"]),peak_object=peak["object"],peak_axis=peak["governing_axis"],
        header_T1_s=h["periods_s"][0],wall_basis=basis,shell_policy=h["stiffness_status"],acceptance="NOT_VERIFIED",
        model_sha256=model,config_sha256=config,frame_sha256=FRAME,build_sha256=sha(bfile),
        baseline_sha256=bs,gravity_sha256=gs,modal_sha256=ms,header_sha256=sha(hf),header_map_sha256=sha(pack/"HeaderMap.csv"),
        verified_sha256=sha(vf),evidence_sha256=evidence_sig,header_receipt_sha256=receipt_sig,review_sha256=review_hash or "")


def main():
    pins,inputs=setup()
    result=[verify(k,pins[k],inputs)for k in (f"M{i}"for i in range(7))]
    for key in ("layout","model_sha256","config_sha256","modal_sha256","header_sha256","verified_sha256"):
        assert len({x[key]for x in result})==7
    add("Prerequisites.csv",csv_bytes(result))
    for name,raw in PRODUCTS.items():
        path=HERE/name
        assert path.resolve()==path and path.is_relative_to(HERE)
        if ARGS.emit and not path.exists():
            assert HERE==OUT/"Study43/Prereq"
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb")as fp:
                fp.write(raw)
        assert path.read_bytes()==raw,path
    print(len(result),"verified L5 models,",len(PRODUCTS)-1,"public supplements")
    for item in result:
        print(item["layout"],item["T1_s"],item["peak_input_kN"],item["max_CQC_strength"],item["critical_story"])


if __name__=="__main__":
    main()
