"""Publish one verified, completed Kocaeli P36 diagnostic. Read-only by default.

Run from the Studio repository, with Python 3.12 in the existing environment.
No solve, queue controls, archive sweep, offload, version-control writes or Published marker.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
sys.dont_write_bytecode=True
import psutil
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for n in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[n]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"

root=Path.cwd().resolve()
out=root.parent/"outputs"
study=out/"Study42"
base=out/"Depth650_4000/Build"
queue=base.parent/"Cases/Nonlinear_Queue"
here=Path(__file__).resolve().parent
assert here==study/"Publish" and root.name=="kobe-y-drift-nltha-speed"
scratch=here/"Scratch"
assert scratch.resolve()==scratch
scratch.mkdir(exist_ok=True)
for k in ("TMP","TEMP","TMPDIR","MPLCONFIGDIR"):
    os.environ[k]=str(scratch)
tempfile.tempdir=str(scratch)
sys.path[:0]=[str(root),str(base),str(study/"Acquisition")]
import results_archive as ra
import verify as acquisition
assert ra.BASE==base and Path(acquisition.__file__).resolve()==study/"Acquisition/verify.py"
assert ra.REPO=="bikenshrestha2024/etabs-opensees-thesis" and ra.TAG=="depth650-records-20261227"
assert ra.EDITION==2
res=root/ra.RESULTS
verified=base/"Verified"

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def rows(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def put(p,data):
    assert p.resolve()==p
    if p.exists():
        assert p.read_bytes()==data,p
        return
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as fp:
        fp.write(data)

def guard(layout,axis,label):
    status=queue/"20261227_215741/Status.json"
    manifest=queue/"Jobs_20261227_215729_771800.json"
    assert sha(status)=="c7ca51e96cb00d65613408820fc1c988a06a44f5176c6567f9e5fbf0142fd277"
    assert sha(manifest)=="dc731ea4aa40b9302cd9635514a4614ddaaf5430a663b0e7160dd9f02c209f5d"
    assert sha(base/"QuickChecks.csv")=="1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62"
    for old in ("Depth650_4000","Study33/TrialF"):
        assert sha(out/old/"Cases/Nonlinear_Queue/PAUSE_STARTS")=="ed21869b794dedec19b1d3fd8149291fb00b5c5144b13fab4c5dd5e5fcc66175"
    pause=read(out/"Study36/DispatcherPaused.json")
    pid=psutil.Process(32020)
    assert pause["dispatcher"]==pid.pid and pid.status()=="stopped" and pid.create_time()==pause["created"]
    assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(base).free>18*2**30
    key=(layout,"Kocaeli",axis,1)
    entry,=[x for x in read(status)["jobs"] if ra.queue_pace.key(x)==key]
    _,_,merged=ra.queue_pace.merged(queue,{ra.queue_pace.key(r):r for r in ra.quick_plan()})
    assert [x for x in merged if ra.queue_pace.key(x)==key]==[entry]
    assert label not in [n for _,n,_ in ra.candidates()], "Covered by normal archive publisher"
    job,=[j for j in read(manifest) if j["name"]==layout and j["plan"]["event"]=="Kocaeli" and j["plan"]["orientation"]==axis]
    return entry,job

def check(layout,axis,extract):
    rank=5 if axis=="XY" else 10
    seconds=7.5 if axis=="XY" else 5.5
    label=f"window_{rank:02}_{layout}"
    page=f"{rank:02}_{layout}_Kocaeli_{axis}"
    assert (layout,axis)!=("M0","XY"),"M0 XY is already on main"
    job,request=guard(layout,axis,label)
    row,=[r for r in ra.quick_plan() if r["layout"]==layout and int(r["rank"])==rank]
    assert row["orientation"]==axis and row["event"]=="Kocaeli" and int(row["part"])==1
    assert float(row["start_s"])==2.125 and float(row["duration_s"])==seconds
    original=base.parent/f"Cases/{layout}/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
    isolated=study/f"Kocaeli/{layout}_{axis}"
    pattern=f"{layout}_Kocaeli_{axis}_ULS_*"
    folder,=[f for path in (original,isolated) for f in path.glob(pattern)]
    assert folder.resolve()==folder and folder.is_dir()
    assert (folder/"Completed.json").is_file() and not (folder/"Failed.json").exists(),"Incomplete diagnostic"
    assert read(folder/"Completed.json")["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
    d=folder/"NONLINEAR_RC"/axis
    case=read(d/"Case_Summary.json")
    gate=case["completion_gate"]
    card=read(folder/"Inputs.json")
    plan=card["plan"]
    assert plan==dict(request["plan"],start_s=2.125,duration_s=seconds)
    assert card["layout"]==layout and row["model_sha256"]==card["model_sha256"]==job["model_sha256"]
    assert plan["tolerance"]==1e-7 and plan["dt_s"]==.0025 and plan["beam_axial"]==1e-5 and plan["damping_percent"]==2.5
    if axis=="XY" and layout in ("M1","M2","M3","M4"):
        assert folder.parent==original and job["status"]=="RUNNING"
        log=Path(job["log"]).read_text("utf8",errors="replace")
        assert [Path(l[9:].strip()) for l in log.splitlines() if l.startswith("[OUTPUT] ")]==[folder]
        assert "7.500/7.500s" in log and "relaxed_steps=0" in log
    else:
        assert folder.parent==isolated and job["status"]=="WAITING" and not job["log"]
        identity=read(isolated/"Identity.json")
        assert identity==read(isolated.parent/"Inspected"/isolated.name/"Identity.json")
        assert identity["input_sha256"]==sha(folder/"Inputs.json")
        assert read(isolated/"Finished.json")==dict(run=folder.name,gate=gate,completed_sha256=sha(folder/"Completed.json"))
    assert ra.page_name(label,card)==page
    assert not any(f.exists() for f in (res/"Runs"/page,root/ra.SUMMARIES/(label+".json"),base/"Published"/(label+".json")))
    assert not ra.published(label)
    assert (res/"Runs/05_M0_Kocaeli_XY/Values.json").is_file()
    acq=study/"Acquisition"/extract
    assert acq.resolve()==acq and acq.parent==study/"Acquisition"
    checked=acquisition.verify(acq)
    src,=checked["Sources"]
    solver,=rows(acq/"Solver.csv")
    for r in (src,solver,*checked["ReviewChecks"]):
        assert (r["run"],r["layout"],r["earthquake"],r["direction"])==(folder.name,layout,"Kocaeli",axis)
    assert src["inputs_sha256"]==solver["inputs_sha256"]==sha(folder/"Inputs.json")
    assert src["model_sha256"]==card["model_sha256"] and int(src["accepted_states"])==gate["accepted_states"]==int(solver["state_count"])
    for table,files in ((src,dict(member=d/"Member_History.f32",index=d/"Member_History_Index.json",
                                   clock=d/f"BaseShear_RoofDisplacement_{axis}.csv",envelope=d/"Wall_Pier_Section_Forces.json")),
                        (solver,dict(completed=folder/"Completed.json",summary=d/"Case_Summary.json",config=folder/"Nonlinear_RC_Config.json",
                                     gate=d/"Accepted_History_Completion_Gate.json",step=d/"Step_Performance.csv"))):
        for field,path in files.items():
            assert table[field+"_sha256"]==sha(path),field
    screen,proof=ra.screen_before_upload(folder,dict(name=label+".zip",kind="window",axis=axis,event="Kocaeli"),card)
    checks=checked["ReviewChecks"]
    scope=[r for r in checks if r["role"]=="Screen"]
    excess=[r for r in scope if r["status"]=="OVER"]
    refs=[r for r in checks if r["status"]=="REVIEW"]
    missing=[r for r in checks if r["status"]=="NO DATA"]
    plate,=[r for r in checks if r["key"]=="plate_use"]
    note=(f"**P36 diagnostic, {len(scope)-len(excess)} of {len(scope)} applicable screens within limit.** "
          f"Comparisons above reference {len(refs)}. Checks with missing data {len(missing)}. "
          f"The sampled plate interaction ratio is {float(plate['ratio']):.6f}. This short interval cannot establish full-record performance or the effect of a thicker plate.")
    print(page,folder.name,gate["accepted_states"],"states",proof,screen,note,flush=True)
    return dict(layout=layout,axis=axis,label=label,page=page,folder=folder,card=card,case=case,src=src,screen=screen,proof=proof,note=note)

def snapshot():
    """Require unique, plan-matched source pages and remember all refresh targets."""
    plan={ra.page_name(f"window_{int(r['rank']):02}_{r['layout']}",
                       {"layout":r["layout"],"plan":{"event":r["event"],"orientation":r["orientation"]}}):r for r in ra.quick_plan()}
    assert len(plan)==133
    listing={}
    for f in (res/"Runs").glob("*/Values.json"):
        assert f.resolve()==f
        v=read(f)
        if v["full_record"]:
            continue
        r=plan[f.parent.name]
        assert (v["model_sha256"],v["layout"],v["event"],v["direction"],int(v["part"]))==(
            r["model_sha256"],r["layout"],r["event"],r["orientation"],int(r["part"]))
        assert v["start_s"]==float(r["start_s"]) and v["length_s"]==float(r["duration_s"])
        listing[f.parent.name]=sha(f)
    assert len(listing)>=43 and len(rows(res/"Runs.csv"))==len(list((res/"Runs").glob("*/Values.json")))
    sources=[res/"Runs/README.md",res/"Runs.csv",res/"Sets/README.md",root/"REPORTS/INDEX.csv",
             *(root/ra.DESIGN/name for name in ra.LINEAR),*(root/ra.SET_FILES).glob("Kocaeli_M0-M6.*"),
             *(res/"Sets/Kocaeli").glob("*")]
    assert all(p.resolve()==p and p.is_file() for p in sources)
    return listing,{p.relative_to(root):sha(p) for p in sources}

def download(asset,target=None):
    assert target is None
    url=asset["browser_download_url"]
    assert re.fullmatch(r"[\w.-]+",asset["name"])
    assert url=="https://github.com/"+ra.REPO+"/releases/download/"+ra.TAG+"/"+asset["name"]
    h=hashlib.sha256()
    size=0
    with ra.requests.get(url,stream=True,timeout=(20,240)) as response:
        response.raise_for_status()
        for block in response.iter_content(1024*1024):
            h.update(block)
            size+=len(block)
    assert size==asset["size"] and "sha256:"+h.hexdigest()==asset["digest"]
    put(here/"Readback"/(asset["name"]+".json"),ra.dump(dict(bytes=size,sha256=h.hexdigest(),url=url)))
    print("Verified readback",asset["name"],size,h.hexdigest(),flush=True)
    return h.hexdigest()

def verify_readback(item):
    name=item["url"].split("/")[-1]
    assert re.fullmatch(r"[\w.-]+",name)
    assert read(here/"Readback"/(name+".json"))=={k:item[k] for k in ("url","bytes","sha256")}

def publish(layout,axis,label,page,folder,card,case,src,screen,proof,note):
    from components.nonlinear_time_history import result_book,record_demands,run_page
    import subprocess
    assert run_page.EDITION==ra.EDITION
    previous=snapshot()
    home=here/page
    assert home.resolve()==home and verified.resolve()==verified
    home.mkdir(exist_ok=True)
    stage=home/"Stage"
    assert not stage.exists(), "Existing pages require review. No second publication."
    def current_remote(*words):
        assert words==("remote","get-url","origin")
        return subprocess.check_output(["git",*words],text=True).strip()
    ra.SITE=root
    ra.site=current_remote
    assert ra.site("remote","get-url","origin")==ra.REMOTE
    ra.readback=download
    guard(layout,axis,label)
    info=ra.publish(folder,label,"window",axis,verified)
    verify_readback(info)
    assert info["model"]==card["model_sha256"] and info["member_sha256"]==src["member_sha256"]
    assert info["name"]==label+".zip" and info["axis"]==axis and info["event"]=="Kocaeli"
    assert info["states"]==int(src["accepted_states"]) and info["accepted_s"]==case["completion_gate"]["achieved_time_s"]
    run=result_book.load_run(folder)
    members=record_demands.member_rows(run,read(folder/"Reinforcement_Design.json"))
    reports=ra.office(run,home,page,verified)
    assert len(reports)==2 and {r["kind"] for r in reports}=={"Excel workbook","Word report"}
    for item in reports:
        verify_readback(item)
        filename=item["url"].split("/")[-1]
        assert filename.startswith(page+"_Results_") and sha(home/filename)==item["sha256"]
    assert sha(folder/"NONLINEAR_RC"/axis/"Member_History.f32")==src["member_sha256"]
    assert (screen,proof)==ra.screen_before_upload(folder,info,card)
    summary=ra.dump(dict(edition=ra.EDITION,screen=screen,screen_evidence_sha256=proof,
                         member_sha256=info["member_sha256"],archive=info,layout=layout,
                         plan=ra.clean(card["plan"]),summary=ra.clean(case),
                         scope="Completed solver output only. Review member and energy checks before interpreting."))
    assert len(summary)<400000 and not ra.PRIVATE.search(summary.decode())
    stage.mkdir()
    results=stage/ra.RESULTS
    new=results/"Runs"/page
    # Only the new page is permanent. Aggregate routines work on a scratch copy.
    shutil.copytree(res/"Runs",results/"Runs")
    for f in [root/"REPORTS/INDEX.csv",*(root/ra.DESIGN/name for name in ra.LINEAR)]:
        put(stage/f.relative_to(root),f.read_bytes())
    run_page.write(run,members,new,archive={k:info[k] for k in ("url","sha256","bytes")},reports=reports)
    md=new/"README.md"
    lines=md.read_text(encoding="utf8").splitlines()
    assert lines[0].startswith(f"# {layout}, Kocaeli {axis},") and lines[2].startswith("**")
    lines[2]=note
    md.write_text("\n".join(lines)+"\n",encoding="utf8",newline="\n")
    run_page.write_list(results/"Runs",results/"Runs.csv",total=133)
    assert len(rows(results/"Runs.csv"))==len(rows(res/"Runs.csv"))+1
    # ra.write_set deletes a pre-existing aggregate. This target must be new.
    kset=results/"Sets/Kocaeli"
    assert not kset.exists()
    made=ra.write_set(stage,"Kocaeli",axis)
    assert len(made) in (0,2)
    assert all(path.parent==stage/ra.SET_FILES and path.stem=="Kocaeli_M0-M6" for path in made)
    ks=rows(kset/"Runs.csv")
    assert len(ks)==14
    finished={(r["layout"],r["direction"]) for r in ks if r["state"]=="Finished"}
    assert (layout,axis) in finished and len(finished)==sum("_Kocaeli_" in n for n in previous[0])+1
    assert bool(made)==(sum(d==axis for _,d in finished)==7)
    listing=results/"Sets/README.md"
    revised,=[line for line in listing.read_text(encoding="utf8").splitlines() if "[Kocaeli]" in line]
    oldlist=(res/"Sets/README.md").read_text(encoding="utf8")
    old,=[line for line in oldlist.splitlines() if "[Kocaeli]" in line]
    if not made and "[Excel]" in old:
        revised=revised.rsplit("|",2)[0]+"|"+old.rsplit("|",2)[1]+"|"
    listing.write_text(oldlist.replace(old,revised),encoding="utf8",newline="\n")
    summary_path=stage/ra.SUMMARIES/(label+".json")
    put(summary_path,summary)
    files=[results/"Runs/README.md",results/"Runs.csv",listing,summary_path]
    for tree in (new,kset):
        files.extend(f for f in tree.rglob("*") if f.is_file())
    assert all((kset/f.name).is_file() for f in (res/"Sets/Kocaeli").glob("*")), "Stale aggregate files"
    if made:
        files.extend([*made,stage/"REPORTS/INDEX.csv"])
    assert len(set(files))==len(files)
    ra.review(files)
    assert snapshot()==previous, "Repository changed during publication"
    guard(layout,axis,label)
    diff={f.relative_to(stage):sha(f) for f in files}
    put(home/"Prepared.json",ra.dump({p.as_posix():digest for p,digest in diff.items()}))
    for path in diff:
        target=root/path
        assert target.resolve()==target
        if path not in previous[1]:
            assert not target.exists(),path
    # Replace only reviewed aggregate files. All new files must be absent.
    for path,digest in diff.items():
        target=root/path
        if path in previous[1]:
            assert sha(target)==previous[1][path]
            if digest==previous[1][path]:
                continue
            with tempfile.NamedTemporaryFile(dir=scratch,delete=False) as tmp:
                tmp.write((stage/path).read_bytes())
            Path(tmp.name).replace(target)
        else:
            put(target,(stage/path).read_bytes())
        assert sha(target)==digest
    print("Prepared",page,len(files),"files. Verify main before recording the Published marker.",flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout",choices=[f"M{i}" for i in range(7)])
    parser.add_argument("axis",choices=["XY","YX"])
    parser.add_argument("--extract",help="Single-window Acquisition subfolder. Defaults to Mx_AXIS")
    parser.add_argument("--publish",action="store_true",help="Upload this run only and prepare reviewed files for main")
    a=parser.parse_args()
    name=a.extract or f"{a.layout}_{a.axis}"
    assert re.fullmatch(r"[A-Za-z0-9_-]+",name)
    if a.publish:
        import msvcrt
        with (here/"One.lock").open("a+b") as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            publish(**check(a.layout,a.axis,name))
    else:
        check(a.layout,a.axis,name)
        snapshot()
        print("Dry run complete. No upload, queue changes or repository writes.",flush=True)

if __name__=="__main__":
    main()
