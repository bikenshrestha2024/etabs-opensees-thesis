"""Incrementally extend the 40-window index using only completed P36 records.

Run with python -B refresh.py from any directory. Use --receipts to update
only the archive metadata, keeping the same set of completed windows.
All output stays beside this file, including temporary staging files.
"""
import csv
import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
sys.dont_write_bytecode = True
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
import psutil
if os.name=="nt":psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
here=Path(__file__).resolve().parent
out=here.parents[1]
repo=out.parent/"kobe-y-drift-nltha-speed"
study=out/"Depth650_4000"
baseline=out/"Study37/P36"
trace=baseline
assert here.parent.name=="Study38" and here.name=="P36"
os.chdir(here)
import member_checks as mc

def load(p):
    return json.loads(p.read_bytes())
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def key(r):
    return (r["earthquake"],r["direction"],int(r["part"]),r["layout"])
def scan():
    done={}
    for path in sorted((study/"Cases/Nonlinear_Queue").glob("*/Status.json")):
        for job in load(path)["jobs"]:
            if job["status"]!="DONE" and (job.get("layout") not in ("M5","M6") or job.get("direction")!="YX" or job.get("pair")!="Chi-Chi" or job.get("status")!="RUNNING"):continue
            with Path(job["log"]).open("rb") as f:
                folder,=[Path(s[9:].strip()) for s in f.read(50000).decode("utf8",errors="replace").splitlines() if s.startswith("[OUTPUT] ")]
            card=load(folder/"Inputs.json")
            plan=card["plan"]
            if not plan.get("peak_window") or plan["limit_state"]!="ULS" or plan["beam_axial"]!=1.e-5:continue
            assert folder.resolve().is_relative_to((study/"Cases").resolve())
            end=load(folder/"Completed.json")
            assert end["status"]=="NONLINEAR_RC_PROCESS_FINISHED"
            k=plan["event"],plan["orientation"],int(plan["peak_part"]),card["layout"]
            assert k not in done and end["model_sha256"]==card["model_sha256"]
            done[k]=folder
    frozen={key(r):r for r in mc.read(here/"Frozen.csv")}
    assert len(frozen)==42 and frozen.keys()<=done.keys()
    return {k:done[k] for k in frozen}
def extend():
    import beam_strains as bs
    if os.name=="nt":psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    old={key(x):x for x in mc.read(baseline/"Windows.csv")}
    done=scan()
    assert len(old)==40 and set(old)<=set(done)
    for k,r in old.items():
        assert done[k].name==r["run"] and sha(done[k]/"Inputs.json")==r["inputs_sha256"]
    new=sorted(set(done)-set(old))
    assert new
    fresh=mc.gather(repo,completed=[done[k] for k in new])
    raw=mc.read(baseline/"Raw.csv")+[{field:x.get(field,"") for field in mc.FIELDS} for x in fresh if key(x) in new]
    assert set(map(key,raw))==set(done)
    bs.save(here/"Raw.csv",sorted(raw,key=key))
    hashes=mc.read(trace/"BeamSources.csv")
    windows=mc.read(trace/"BeamWindows.csv")
    assert {x["run"] for x in hashes}=={x["run"] for x in windows}=={r["run"] for r in old.values()}
    name="BeamStrains.csv.gz"
    with gzip.open(trace/name,"rt",encoding="utf-8-sig",newline="") as src, (here/name).open("wb") as stream, \
            gzip.GzipFile(filename="BeamStrains.csv",fileobj=stream,mode="wb",compresslevel=3,mtime=0) as gz, \
            io.TextIOWrapper(gz,encoding="utf-8-sig",newline="") as dst:
        header=src.readline()
        dst.write(header)
        counts=Counter()
        for line in src:
            counts[line.partition(",")[0]]+=1
            dst.write(line)
        assert counts=={x["run"]:3300 for x in hashes}
        writer=csv.DictWriter(dst,fieldnames=header.strip().split(","),lineterminator="\n")
        for k in new:
            folder=done[k]/"NONLINEAR_RC"/k[1]
            local=list(bs.rows(folder,hashes))
            assert len(local)==3300
            writer.writerows(local)
            peak=max(local,key=lambda r:r["yield_ratio"])
            yielded=[r for r in local if r["yield_ratio"]>=1.]
            windows.append(peak|dict(segments=len(local),segments_at_yield_or_above=len(yielded),
                   beams_at_yield_or_above=len({r["member"]for r in yielded})))
            print(k,peak["member"],peak["yield_ratio"],len(yielded))
    bs.save(here/"BeamWindows.csv",sorted(windows,key=lambda r:r["run"]))
    bs.save(here/"BeamSources.csv",sorted(hashes,key=lambda r:r["run"]))

def verify():
    methods=mc.read(here/"MethodChecks.csv")
    nlh=[x for x in methods if x["method"]=="NLTHA"]
    previous=mc.read(baseline/"MethodChecks.csv")
    frozen=set(tuple(x.values()) for x in previous)
    assert frozen<=set(tuple(x.values()) for x in methods)
    elastic=[x for x in methods if x["method"]!="NLTHA"]
    assert len(elastic)==491
    wins=mc.read(here/"Windows.csv")
    names={w["run"] for w in wins}
    def pinned(r):
        return key(r),r['archive_sha256'],r['model_sha256']
    assert set(map(pinned,wins))==set(map(pinned,mc.read(here/"Frozen.csv")))
    assert len(wins)==len(names)==len({key(w) for w in wins})
    assert names==set(x["run"] for x in nlh)
    assert Counter(x["run"] for x in mc.read(here/"BeamPeaks.csv"))=={n:750 for n in names}
    assert all(not x["archive_sha256"] or len(x["archive_sha256"])==64 for x in wins)
    blobs=[x for x in here.iterdir() if x.suffix in (".py",".csv",".gz")]
    stats=dict(total=len(methods),windows=len(wins),published=sum(bool(x["archive_sha256"])for x in wins),
        nlh=len(nlh),dynamic_counts=dict(Counter(f"{x['role']} {x['status']}" for x in nlh)),elastic=len(elastic),
        beam_segments=3300*len(names),beam_peaks=750*len(names),preserved=len(previous),
        pending=[x["run"] for x in wins if not x["archive_sha256"]])
    print(stats)
    stats["sha256"]={p.name:sha(p) for p in sorted(blobs)}
    (here/"Checksums.json").write_text(json.dumps(stats,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":
    assert sys.argv[1:] in ([],["--receipts"])
    if len(sys.argv)==1:extend()
    subprocess.run([sys.executable,"-B",str(here/"assemble.py")],check=True)
    verify()
