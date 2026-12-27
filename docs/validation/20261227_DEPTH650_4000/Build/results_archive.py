"""Depth650 results. Archive only immutable solver output, never source earthquake files or credentials.

Every finished run gives a ZIP file in the GitHub release and one commit on main with its page, checks, figures and summary.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import requests

sys.path.insert(0,str(Path.cwd()))
import queue_pace

REPO = "bikenshrestha2024/etabs-opensees-thesis"
TAG = "depth650-records-20261227"
BASE = Path(__file__).resolve().parent
STUDY = BASE.parent
CASES = STUDY/"Cases"
API = "https://api.github.com/repos/"+REPO
BRANCH = "main"
REMOTE = "https://github.com/"+REPO+".git"
RESULTS = "docs/validation/20261227_DEPTH650_4000/QuickResults"
SUMMARIES = "docs/validation/20261227_DEPTH650_4000/Build/Published"
SITE = BASE/"Site"          # small clone of main that holds the result pages only
QUIET = dict(GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="never")
FULL_RUNS = 14              # Northridge XY and YX of seven layouts
LINK = "https://github.com/"+REPO+"/releases/tag/"+TAG
PRIVATE = re.compile(r"(?i)(?:(?<![a-z])[a-z]:[\\/]|[/\\](?:users|home)[/\\]|[a-z0-9._+-]+@[a-z0-9.-]+\.[a-z]{2,}|gh[pousr]_[a-z0-9]{25,})")


def require(ok,message):
    if not ok:
        raise ValueError(message)


def dump(data):
    return (json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()


def clean(data):
    if isinstance(data,dict):
        return {k:clean(v) for k,v in data.items()}
    if isinstance(data,list):
        return [clean(v) for v in data]
    if isinstance(data,str) and PRIVATE.search(data):
        if re.match(r"^[a-zA-Z]:[\\/]",data):
            return data.replace("\\","/").rsplit("/",1)[-1]
        return "[local reference removed]"
    return data


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def verify_zip(path):
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("Archive.json"))
        names = [row["file"] for row in manifest["files"]]
        require(len(names)==len(set(names)) and sorted(names+["Archive.json"])==sorted(z.namelist()),"Inventory mismatch")
        for row in manifest["files"]:
            name = row["file"]
            require(not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts and
                    "\\" not in name and ":" not in name and name.startswith("NONLINEAR_RC/"),"Unexpected output path")
            with z.open(name) as f:
                require(hashlib.file_digest(f,"sha256").hexdigest()==row["sha256"],"Result mismatch "+name)
    return manifest


def package(folder, target, label, kind, axis):
    data = folder/"NONLINEAR_RC"/axis
    summary = json.loads((data/"Case_Summary.json").read_bytes())
    gate = summary["completion_gate"]
    require(summary["orientation"]==axis and gate["accepted_channels_finite"] and gate["time_monotonic"],
            "Invalid accepted states")
    require((data/"Full_Recorder_Index.json").is_file() and (data/"Member_History.f32").is_file(),"Missing recorders")
    require(kind in {"startup","window","full"} and gate["full_record_completed"]==(kind=="full"),"Wrong run type")
    require(abs(gate["achieved_time_s"]-gate["requested_duration_s"])<1.e-7,"Partial run")
    metadata = dict(name=label,kind=kind,event=summary["pair_id"],orientation=axis,model_sha256=summary["model_sha256"],
                    gate=gate,scope="Research results only. Completion is not design approval.",files=[],
                    omitted="Source motions, scripts, input commands, machine paths and local process files.")
    if (folder/"Inputs.json").is_file():
        card = json.loads((folder/"Inputs.json").read_bytes())
        metadata.update(plan=clean(card["plan"]),layout=card["layout"],config_sha256=card["config_sha256"],
                        records=clean(card["records"]))
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for file in sorted(data.rglob("*")):
            if not file.is_file() or file.suffix.lower() not in {".csv",".out",".json",".first_time",".f32",".pdf",".png"}:
                continue
            if file.name=="OpenSees_Bidirectional_Input_Commands.json":
                continue
            require(not file.is_symlink() and file.resolve().is_relative_to(data.resolve()),"Linked file")
            rel=file.relative_to(folder).as_posix()
            require(not PRIVATE.search(rel),"Private name")
            sig=hashlib.sha256()
            before=file.stat()
            if file.suffix.lower()==".json":
                payload=file.read_bytes()
                if PRIVATE.search(payload.decode("utf-8-sig")):
                    payload=dump(clean(json.loads(payload)))
                require(not PRIVATE.search(payload.decode("utf-8-sig")),"Review metadata "+file.name)
                z.writestr(zipfile.ZipInfo(rel),payload,compress_type=zipfile.ZIP_DEFLATED,compresslevel=4)
                sig.update(payload)
            else:
                member=zipfile.ZipInfo(rel)
                member.compress_type=zipfile.ZIP_DEFLATED
                with file.open("rb") as src,z.open(member,"w",force_zip64=True) as dst:
                    tail=b""
                    for block in iter(lambda:src.read(1024*1024),b""):
                        if file.suffix.lower() in {".csv",".out",".first_time"}:
                            # These files are generated numeric data, with optional CSV headings.
                            boundary=tail+block
                            require(not re.search(rb"(?i)[a-z]:[\\/]|[/\\](users|home)[/\\]|gh[pousr]_[a-z0-9]{25,}",boundary),
                                    "Local path in "+file.name)
                            tail=boundary[-64:]
                        sig.update(block)
                        dst.write(block)
            require((file.stat().st_size,file.stat().st_mtime_ns)==(before.st_size,before.st_mtime_ns),"Updated result")
            metadata["files"].append(dict(file=rel,sha256=sig.hexdigest(),bytes=z.getinfo(rel).file_size))
        content=dump(metadata)
        require(not PRIVATE.search(content.decode()),"Review manifest")
        z.writestr(zipfile.ZipInfo("Archive.json"),content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=4)
    verify_zip(target)
    return metadata


def site(*words):
    """Run git in the small clone of the result pages. The clone is made on first use."""
    def git(*command):
        done=subprocess.run(["git",*command],capture_output=True,text=True,encoding="utf-8",timeout=600,env=dict(os.environ,**QUIET),
                            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if done.returncode:
            raise RuntimeError("git "+command[0 if command[0]!="-C" else 2]+": "+(done.stderr.strip().splitlines() or ["failed"])[-1][:120])
        return done.stdout.strip()

    if not (SITE/".git").is_dir():
        with tempfile.TemporaryDirectory(dir=SITE.parent,ignore_cleanup_errors=True) as tmp:
            new=Path(tmp)/"clone"
            git("clone","--quiet","--depth","1","--filter=blob:none","--no-checkout","--branch",BRANCH,REMOTE,str(new))
            git("-C",str(new),"sparse-checkout","set","--no-cone","/.gitattributes","/"+RESULTS+"/","/"+SUMMARIES+"/")
            git("-C",str(new),"checkout","--quiet",BRANCH)
            new.rename(SITE)
    return git("-C",str(SITE),*words)


def review(files):
    """No local path, address or key may reach GitHub."""
    for path in files:
        if path.suffix.lower() in {".md",".json",".csv"}:
            require(not PRIVATE.search(path.read_text(encoding="utf-8-sig")),"Private text in "+path.name)


def push_files(message,files):
    """Let ``files`` write into the results folder and push the change as one commit. Return False when nothing changed.

    Somebody else can push at the same time. Then the newest main is read and the files are written again. Nothing is forced.
    """
    for _ in range(5):
        site("fetch","--quiet","--depth","1","origin",BRANCH)
        site("reset","--quiet","--hard","FETCH_HEAD")
        site("clean","-fdq")
        files(SITE/RESULTS)
        site("add","-A","--",RESULTS,*([SUMMARIES] if (SITE/SUMMARIES).is_dir() else []))
        changed=site("diff","--cached","--name-only").splitlines()
        if not changed:
            return False
        review([SITE/name for name in changed if (SITE/name).is_file()])
        name,mail=site("log","-1","--format=%an%n%ae").splitlines()
        require(mail.endswith("@users.noreply.github.com"),"Unexpected author")
        site("-c","user.name="+name,"-c","user.email="+mail,"commit","--quiet","-m",message)
        try:
            site("push","--quiet","origin","HEAD:"+BRANCH)
            return True
        except RuntimeError as exc:
            problem=exc
    raise problem


def github():
    require(site("remote","get-url","origin")==REMOTE=="https://github.com/"+REPO+".git","Wrong results repository")
    found=subprocess.run(["git","credential","fill"],input=("protocol=https\nhost=github.com\npath="+REPO+".git\n\n").encode(),
                         capture_output=True,timeout=40,env=dict(os.environ,**QUIET))
    require(found.returncode==0,"GitHub authentication required")
    values=dict(line.split("=",1) for line in found.stdout.decode().splitlines() if "=" in line)
    session=requests.Session()
    session.headers.update({"Authorization":"Bearer "+values["password"],"Accept":"application/vnd.github+json"})
    return session


def release(session):
    page=session.get(API+"/releases/tags/"+TAG,timeout=40)
    if page.status_code==404:
        page=session.post(API+"/releases",json=dict(
            tag_name=TAG,target_commitish="6b3f291574b79f9ebbedd71e6b960d71403dc122",
            name="Depth650 • M0–M6 numerical results",prerelease=True,make_latest="false",
            body="Generated OpenSees responses for the Depth650 study. Each ZIP contains an Archive.json file with per-file SHA-256 hashes. Startup files cover 0.12 seconds only. Window files are diagnostic segments. Only full files cover the full motion. File availability records solver completion, not engineering acceptance. The current index and restore instructions are on main in docs/validation/20261227_DEPTH650_4000."),timeout=60)
    page.raise_for_status()
    info=page.json()
    require(info["tag_name"]==TAG and info["html_url"]==LINK,"Release mismatch")
    return info["id"]


def existing(number,name):
    for page in range(1,12):
        r=requests.get(f"{API}/releases/{number}/assets",params={"per_page":100,"page":page},timeout=60)
        r.raise_for_status()
        assets=r.json()
        for asset in assets:
            if asset["name"]==name:
                return asset
        if len(assets)<100:
            return None
    raise ValueError("Too many assets")


def readback(asset,target=None):
    url=asset["browser_download_url"]
    require(url=="https://github.com/"+REPO+"/releases/download/"+TAG+"/"+asset["name"],"Unexpected URL")
    h=hashlib.sha256()
    with requests.get(url,timeout=(20,240),stream=True) as response:
        response.raise_for_status()
        for block in response.iter_content(1024*1024):
            h.update(block)
            if target is not None:
                target.write(block)
    actual=h.hexdigest()
    require("sha256:"+actual==asset["digest"],"Independent download hash mismatch")
    return actual


def publish(folder, label, kind, axis, receipts):
    require(re.fullmatch(r"[A-Za-z0-9_-]+",label),"Archive label")
    receipts.mkdir(exist_ok=True,parents=True)
    receipt=receipts/(label+".json")
    if receipt.exists():
        return json.loads(receipt.read_bytes())
    name=label+".zip"
    with tempfile.TemporaryDirectory(dir=receipts) as tmp:
        path=Path(tmp)/name
        meta=package(folder,path,label,kind,axis)
        expected=digest(path)
        require(path.stat().st_size<2**31,"Split archive before uploading")
        with github() as session:
            number=release(session)
            asset=existing(number,name)
            if asset is None:
                with path.open("rb") as src:
                    r=session.post(f"https://uploads.github.com/repos/{REPO}/releases/{number}/assets",
                        params={"name":name},headers={"Content-Type":"application/zip"},data=src,timeout=(40,900))
                r.raise_for_status()
                asset=r.json()
        require(asset["state"]=="uploaded" and asset["size"]==path.stat().st_size and
                asset["digest"]=="sha256:"+expected,"Conflicting remote SHA or size")
        require(readback(asset)==expected,"Remote download verification failed")
        member,=[item for item in meta["files"] if item["file"]==f"NONLINEAR_RC/{axis}/Member_History.f32"]
        info=dict(name=name,kind=kind,member_sha256=member["sha256"],url=asset["browser_download_url"],sha256=expected,files=len(meta["files"]),
                  bytes=asset["size"],model=meta["model_sha256"],event=meta["event"],axis=axis,
                  accepted_s=meta["gate"]["achieved_time_s"],states=meta["gate"]["accepted_states"])
        stage=receipt.with_suffix(".tmp")
        stage.write_bytes(dump(info))
        stage.replace(receipt)
        print("Verified",label,info["files"],info["bytes"],info["sha256"],flush=True)
        return info

def restore(name,destination):
    require(re.fullmatch(r"[A-Za-z0-9_-]+\.zip",name),"Use the exact ZIP filename")
    page=requests.get(API+"/releases/tags/"+TAG,timeout=60)
    page.raise_for_status()
    asset=existing(page.json()["id"],name)
    require(asset and asset["state"]=="uploaded","No verified archive by that name")
    folder=destination/name[:-4]
    require(not folder.exists(),"Choose a new destination")
    destination.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        archive=Path(tmp)/name
        with archive.open("xb") as stream:
            readback(asset,stream)
        manifest=verify_zip(archive)
        require(manifest["name"]==folder.name,"Wrong archive")
        stage=Path(tmp)/"data"
        stage.mkdir()
        with zipfile.ZipFile(archive) as z:
            z.extractall(stage)
        stage.rename(folder)
    print("Verified and restored",folder,flush=True)


def startup():
    for model in ("M0","M2"):
        paths=list((STUDY/"Smoke").glob("RC"+model+"_*/NONLINEAR_RC/XY/Case_Summary.json"))
        require(len(paths)==1,"Missing or ambiguous startup result")
        summary=json.loads(paths[0].read_bytes())
        require(summary["pair_id"]=="Northridge" and summary["completion_gate"]["achieved_time_s"]==.12,
                "Check startup identity")
        publish(paths[0].parents[2],"startup_"+model,"startup","XY",BASE/"Verified")


def candidates():
    queue=CASES/"Nonlinear_Queue"
    with (BASE/"QuickChecks.csv").open(encoding="utf-8-sig") as f:
        expected=list(csv.DictReader(f))
    require(len(expected)==133,"Incomplete list of quick checks")
    _,_,jobs=queue_pace.merged(queue,{queue_pace.key(e):e for e in expected})
    for entry,job in zip(expected,jobs,strict=True):
        if job["status"]=="DONE":
            require(job["model_sha256"]==entry["model_sha256"],"Unexpected model")
            yield job,"window_%02d_%s"%(int(entry["rank"]),entry["layout"]),"window"
    yield from full_records(queue,{e["layout"]:e["model_sha256"] for e in expected})


def full_records(queue,hashes):
    """Finished full records of the present models in every queue, each once."""
    found={}
    for path in sorted(queue.glob("*/Status.json")):
        for job in json.loads(path.read_bytes())["jobs"]:
            if job["status"]=="DONE" and job.get("part",0)==0 and hashes.get(job["layout"])==job["model_sha256"]:
                found.setdefault(f"full_{job['pair'].replace(' ','-')}_{job['direction']}_{job['layout']}",job)
    for label,job in found.items():
        yield job,label,"full"



def screen_before_upload(folder,info,card):
    import queue_audit as audit
    axis=info["axis"]
    if info["kind"]=="window":
        row,=[r for r in audit.rows("QuickChecks.csv")
              if ("window_%02d_%s.zip"%(int(r["rank"]),r["layout"]))==info["name"]]
        design,=[r for r in audit.rows("InstalledDesigns.csv") if r["layout"]==card["layout"]]
        require(row["event"]==info["event"] and row["orientation"]==axis,"Window identity")
        checks=audit.finished(folder,row,design,card)
    else:
        checks={"screen":"FULL_RECORD_REVIEW_PENDING"}
    proof=hashlib.sha256(json.dumps(audit._fingerprint(folder,axis),sort_keys=True).encode()).hexdigest()
    return checks,proof


def offload(folder,info,label):
    """Only a byte-identical, independently downloaded f32 may leave this workstation."""
    if shutil.disk_usage(folder).free>=18*2**30:return
    proof=json.loads((BASE/"Published"/(label+".json")).read_bytes())
    axis=info["axis"]
    root=CASES/proof["layout"]
    require(root.resolve()==root and folder.resolve()==folder and folder.is_relative_to(root),"Run path changed")
    data=folder/"NONLINEAR_RC"/axis
    source=data/"Member_History.f32"
    receipt=data/"Member_History_GitHub.json"
    if receipt.exists() or not source.exists():return
    require(source.resolve()==source and source.is_relative_to(root) and source.stat().st_nlink==1 and
            proof["archive"]==info and info["name"]==label+".zip" and info["member_sha256"]==proof["member_sha256"]
            and digest(source)==info["member_sha256"] and (folder/"Completed.json").is_file()
            and not (folder/"Failed.json").exists(),"Ineligible for offload")
    # Verify the public artifact again immediately before any local removal.
    require(readback(dict(browser_download_url=info["url"],name=info["name"],digest="sha256:"+info["sha256"]))==
            info["sha256"] and digest(source)==info["member_sha256"],"History verification failed")
    marker=dict(archive=info,index_sha256=digest(data/"Member_History_Index.json"),sha256=info["member_sha256"],
                bytes=source.stat().st_size,screen=proof["screen"])
    with receipt.open("xb") as f:
        f.write(dump(marker))
        f.flush()
        os.fsync(f.fileno())
    require(json.loads(receipt.read_bytes())==marker,"Offload metadata")
    try:
        source.unlink()
    except OSError:
        receipt.unlink()
        raise
    print("Offloaded verified member recorder",label,marker["bytes"],flush=True)


def page_name(label,inputs):
    """Folder of a run in QuickResults/Runs. The rank of the interval comes first."""
    plan=inputs["plan"]
    rank=label.split("_")[1] if label.startswith("window_") else "Full"
    return "_".join((rank,inputs["layout"],plan["event"].replace(" ","_"),plan["orientation"]))


def commit_result(info,folder):
    """One commit on main with the page, figures, checks and summary of a run, after the independent ZIP download."""
    from components.nonlinear_time_history import record_demands, result_book, run_page
    label=info["name"][:-4]
    require(re.fullmatch(r"(?:window_\d\d|full_[A-Za-z-]+_(?:XY|YX))_M[0-6]",label),"Unexpected result ID")
    saved=BASE/"Published"/(label+".json")
    if saved.is_file():
        return
    inputs=json.loads((folder/"Inputs.json").read_bytes())
    summary=clean(json.loads((folder/"NONLINEAR_RC"/info["axis"]/"Case_Summary.json").read_bytes()))
    require(summary["model_sha256"]==info["model"]==inputs["model_sha256"] and
            inputs["plan"]["event"]==info["event"]==summary["pair_id"] and
            summary["completion_gate"]["achieved_time_s"]==info["accepted_s"],"Receipt no longer matches run")
    checks,proof=screen_before_upload(folder,info,inputs)
    body=dump(dict(screen=checks,screen_evidence_sha256=proof,member_sha256=info["member_sha256"],archive=info,layout=inputs["layout"],plan=clean(inputs["plan"]),summary=summary,
                   scope="Completed solver output only. Review member and energy checks before interpreting."))
    require(not PRIVATE.search(body.decode()) and len(body)<400000,"Review summary before publication")
    run=result_book.load_run(folder)
    rows=record_demands.member_rows(run,json.loads((folder/"Reinforcement_Design.json").read_bytes()))

    def files(results):
        page=results/"Runs"/page_name(label,inputs)
        if not (page/"README.md").is_file():
            run_page.write(run,rows,page,archive={k:info[k] for k in ("url","sha256","bytes")})
        run_page.write_list(results/"Runs",results/"Runs.csv",total=133)
        summaries=SITE/SUMMARIES
        summaries.mkdir(parents=True,exist_ok=True)
        (summaries/saved.name).write_bytes(body)

    plan=inputs["plan"]
    push_files(f"Add the finished run {inputs['layout']} {plan['event']} {plan['orientation']}"+(f" part {plan['peak_part']}" if plan.get("peak_part") else " full record"),files)
    saved.parent.mkdir(exist_ok=True)
    tmp=saved.with_suffix(".tmp")
    tmp.write_bytes(body)
    tmp.replace(saved)
    print(time.ctime(),"On main",label,flush=True)


def sweep():
    for job,label,kind in candidates():
        try:
            _save_one(job,label,kind)
        except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
            print(time.ctime(),label,type(exc).__name__,str(exc).split("?")[0][:150],flush=True)


def _save_one(job,label,kind):
    if (BASE/"Published"/(label+".json")).exists() and shutil.disk_usage(BASE).free>=18*2**30:return
    root=(CASES/job["layout"]).resolve()
    log=Path(job["log"])
    require(log.resolve().is_relative_to(root),"Invalid log root")
    with log.open(encoding="utf8",errors="replace") as f:
        located=[Path(line[9:].strip()) for line in f.read(50000).splitlines() if line.startswith("[OUTPUT] ")]
    require(len(located)==1 and located[0].resolve().is_relative_to(root),"Invalid job path")
    folder=located[0]
    if not (folder/"Completed.json").is_file() or (folder/"Failed.json").exists():return
    card=json.loads((folder/"Inputs.json").read_bytes())
    require(card["layout"]==job["layout"] and card["model_sha256"]==job["model_sha256"]
            and card["plan"]["event"]==job["pair"] and card["plan"]["orientation"]==job["direction"]
            and card["plan"].get("peak_part",0)==job["part"],"Changed plan")
    if kind=="full" and card["plan"].get("duration_s"):return          # a trial of chosen seconds is no full record
    if shutil.disk_usage(folder).free<2*2**30 and not (BASE/"Verified"/(label+".json")).exists():
        raise OSError("Insufficient workspace to verify archive")
    info=publish(folder,label,kind,job["direction"],BASE/"Verified")
    commit_result(info,folder)
    offload(folder,info,label)


def release_full():
    """Judge the 133 intervals when all are finished and on GitHub. Only then the full Northridge pair starts, as XY and as YX, once."""
    queue=CASES/"Nonlinear_Queue"
    with (BASE/"QuickChecks.csv").open(encoding="utf-8-sig") as f:
        folder,state,jobs=queue_pace.merged(queue,{queue_pace.key(e):e for e in csv.DictReader(f)})
    gates=[json.loads(path.read_bytes())["status"] for path in queue.glob("*/NorthridgeGate.json")]
    if (state["status"]!="FINISHED" or any(job["status"]!="DONE" for job in jobs) or "DISPATCHED" in gates or
            len(list((BASE/"Published").glob("window_*.json")))!=133):
        return "DISPATCHED" if "DISPATCHED" in gates else "WAITING"
    if not (folder/"NorthridgeGate.json").exists():
        import after_windows
        after_windows.evaluate(folder.name)
    return json.loads((folder/"NorthridgeGate.json").read_bytes())["status"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["startup","sweep","watch","restore"])
    parser.add_argument("name",nargs="?")
    parser.add_argument("--dest",type=Path,default=Path.cwd()/"Restored")
    args=parser.parse_args()
    if args.action=="startup": startup()
    elif args.action=="restore": restore(args.name,args.dest)
    elif args.action=="sweep": sweep()
    else:
        import psutil
        mark=BASE/"Publisher.json"
        if mark.is_file():
            other=json.loads(mark.read_bytes())
            if psutil.pid_exists(other["pid"]) and abs(psutil.Process(other["pid"]).create_time()-other["started"])<1:
                print("Another publishing program works already",flush=True)
                return
        mark.write_text(json.dumps(dict(pid=os.getpid(),started=psutil.Process().create_time())),encoding="utf8")
        print("Watching every queue for finished results",flush=True)
        while not (BASE/"StopArchive").exists():
            try:
                sweep()
                if release_full()=="HELD" or len(list((BASE/"Published").glob("full_Northridge_*.json")))==FULL_RUNS:
                    break
            except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
                print(time.ctime(),type(exc).__name__,str(exc).split("?")[0][:165],flush=True)
            time.sleep(180)


if __name__=="__main__":
    main()
