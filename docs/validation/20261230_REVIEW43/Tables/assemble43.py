"""Prepare Review 43 Studio tables from a verified Review 42 + new Kocaeli merge.

From the Studio repository use the thesis Python with -B and pass the merge
subdirectory name, then a new output name. No solver, network or UI window.
"""
from collections import Counter
from pathlib import Path
import argparse
import csv
import io
import math
import re
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Use enabled assertions")
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
REPO=Path.cwd().resolve()
assert HERE==REPO.parent/"outputs/Study43/Tables"
ACQ=HERE.parents[1]/"Study42/Acquisition"
REPORTS=REPO/"REPORTS"
REL=Path("STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
PRIOR=REPORTS/REL/"REVIEW_42"
sys.path[:0]=[str(ACQ),str(REPO)]
from verify import rows,sha,verify
from components.ui import plate_comparison as plates,assignment_tabs as tabs

FAMILIES={"Beam","Column","Shear wall","Coupling beam","Steel plate","Brace","FVD"}
CUMULATIVE=("Sources","Windows","ReviewChecks")


def encode(records,columns=None):
    stream=io.StringIO(newline="")
    writer=csv.DictWriter(stream,fieldnames=columns or list(records[0]),lineterminator="\n")
    if columns is None:
        writer.writeheader()
    writer.writerows(records)
    return stream.getvalue().encode("utf8")


def put(path,content):
    assert path.resolve()==path and path.is_relative_to(HERE)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as fp:
        fp.write(content)


def prior_tables():
    index=rows(REPORTS/"INDEX.csv")
    out={}
    for name in (*CUMULATIVE,"Sizing","Impact","IFC","KocaeliDelta"):
        file=PRIOR/(name+".csv")
        entry,=[r for r in index if r["file"]==file.relative_to(REPORTS).as_posix()]
        assert entry["sha256"]==sha(file),file
        out[name]=rows(file)
    assert {k:len(out[k]) for k in ("Sources","Windows","ReviewChecks","Sizing","Impact","KocaeliDelta")}=={
        "Sources":45,"Windows":45,"ReviewChecks":1970,"Sizing":3222,"Impact":529,"KocaeliDelta":50}
    return out


def impact(r):
    status={"N/A":"NA","NO DATA":"MISSING"}.get(r["status"],r["status"])
    if r["role"]=="Comparison" and r["ratio"]:
        status="REFERENCE" if float(r["ratio"])<=1 else "REVIEW"
    loc=" / ".join(x for x in ("S"+r["storey"] if r["storey"] else "",r["object"]) if x)
    return dict(study="P36",layout=r["layout"],method="NLTHA",axis=r["direction"],
                member=r["member"],check=r["check"],ratio=r["ratio"],status=status,
                location=loc,basis=r["basis"] or r["remark"] or "Model-specific screen")


def sizing(r,i):
    loc=" ".join(filter(None,(r["earthquake"],r["direction"],"part "+r["part"],
                               "floor "+r["storey"] if r["storey"] else "",r["object"])))
    return dict(model="P36",layout=r["layout"],method="NLTHA",member=r["member"],check=r["check"],
                status=r["status"],ratio=r["ratio"],location=loc,source=f"REVIEW_43/ReviewChecks.csv #{i}",
                action=r["role"]+" | "+r["remark"],model_sha256=r["model_sha256"])


def releases(merged,windows):
    files=rows(merged/"Receipts.csv")
    assert len({x["url"] for x in files})==len(files)==3*len(windows)
    for w in windows:
        m=w["layout"]
        assets=[x for x in files if x["layout"]==m and x["orientation"]=="XY"]
        assert {x["kind"] for x in assets}=={"Excel workbook","Word report","Window ZIP"}
        for asset in assets:
            assert re.fullmatch("[a-f0-9]{64}",asset["sha256"]) and int(asset["bytes"])>0
            prefix="https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/"
            if asset["kind"]=="Window ZIP":
                assert asset["url"]==w["archive_url"]==prefix+f"window_05_{m}.zip"
                assert asset["sha256"]==w["archive_sha256"]
            else:
                assert asset["url"].startswith(prefix+f"05_{m}_Kocaeli_XY_Results_")
    assert all(r["archive_verified"]=="True" for r in rows(merged/"Solver.csv"))


def build(merged,*,release=True):
    old=prior_tables()
    paths={k:PRIOR/(k+".csv") for k in old}
    added=verify(merged)
    for k in CUMULATIVE:
        fresh=merged/paths[k].name
        assert fresh.read_bytes().startswith(paths[k].read_bytes())
        assert rows(fresh)==old[k]+added[k]
    wins=added["Windows"]
    selected={r["layout"] for r in wins}
    assert len(selected)==len(wins) and selected in ({"M4"},{"M3","M4"})
    if release:
        releases(merged,wins)
    checks=added["ReviewChecks"]
    assert len(checks)==sum({"M4":32,"M3":31}[m] for m in selected)
    for w in wins:
        m=w["layout"]
        assert (w["earthquake"],w["direction"],w["part"])==("Kocaeli","XY","1")
        assert {r["model_sha256"] for r in old["Windows"] if r["layout"]==m}=={w["model_sha256"]}
        assert not any((a["layout"],a["earthquake"],a["direction"])==(m,"Kocaeli","XY") for a in old["Windows"])
        checked=[r for r in checks if r["run"]==w["run"]]
        assert {r["member"] for r in checked}==FAMILIES
        assert len({r["key"] for r in checked})==len(checked)=={"M4":32,"M3":31}[m]
    ext=[sizing(r,i) for i,r in enumerate(checks,len(old["ReviewChecks"])+2)]
    size=old["Sizing"]+ext
    assert len({tuple(r.values()) for r in size})==len(size)
    # Retain every old row in order except for exactly seven placeholders per new result.
    def replace(r):
        return r["study"]=="P36" and r["layout"] in selected and r["method"]=="NLTHA" and r["axis"]=="XY"
    placeholders=[r for r in old["Impact"] if replace(r)]
    assert len(placeholders)==7*len(selected)
    for m in selected:
        assert {r["member"] for r in placeholders if r["layout"]==m}==FAMILIES
    assert all((r["status"],r["check"]) in {("PENDING","Kocaeli interval"),("NA","Installation")}
               and not r["ratio"] for r in placeholders)
    keep=[r for r in old["Impact"] if not replace(r)]
    boundary=next(i for i,r in enumerate(keep) if r["study"]=="L5R40" and r["method"]=="NLTHA")
    result=keep[:boundary]+[impact(r) for r in checks]+keep[boundary:]
    key=("study","layout","method","axis","member","check")
    assert len({tuple(r[k]for k in key)for r in result})==len(result)==len(old["Impact"])+len(ext)-len(placeholders)
    assert [r for r in result if not replace(r)]==keep
    assert len(list(plates.impact_rows(result)))==len(result)
    assert [r for r in result if r["study"]=="P36" and r["check"] not in ("Kocaeli interval","Installation")]==[
        impact(r) for r in old["ReviewChecks"]+checks if r["earthquake"]=="Kocaeli"]
    delta=rows(merged/"CaseStoreys.csv")
    assert list(delta[0])==list(old["KocaeliDelta"][0])
    assert len(delta)==25*len(selected)
    assert {(r["layout"],r["event"],r["axis"],int(r["storey"])) for r in delta}=={
        (m,"Kocaeli","XY",k) for m in selected for k in range(1,26)}
    assert all(math.isfinite(float(r[k])) and float(r[k])>=0 and r[k+"_cut"] for r in delta
               for k in ("whole36","web36","ref36","ref55"))
    output={"Sizing.csv":paths["Sizing"].read_bytes()+encode(ext,list(old["Sizing"][0])),
            "Impact.csv":encode(result),"IFC.csv":paths["IFC"].read_bytes(),
            "KocaeliDelta.csv":(merged/"CaseStoreys.csv").read_bytes()}
    check_readers(output,size,result,delta,wins)
    return output


def check_readers(output,size,result,delta,wins):
    """Exercise the actual read-only Studio loaders against a private index."""
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        temp=Path(temp)
        reports=temp/"REPORTS"
        issue=reports/REL/"REVIEW_43"
        index=[]
        for filename,content in output.items():
            f=issue/filename
            put(f,content)
            index.append(dict(file=f.relative_to(reports).as_posix(),sha256=sha(f)))
        for number,name in ((40,"CaseStoreys.csv"),(41,"KocaeliXY.csv"),(42,"KocaeliDelta.csv")):
            f=issue.parent/f"REVIEW_{number}"/name
            put(f,(PRIOR.parent/f"REVIEW_{number}"/name).read_bytes())
            if number==42:
                index.append(dict(file=f.relative_to(reports).as_posix(),sha256=sha(f)))
        put(reports/"INDEX.csv",encode(index))
        for w in wins:
            path,loaded=tabs._read_sizing([temp],w["layout"],w["model_sha256"])
            assert path==issue and len(loaded)==len(size)
        assert rows(issue/"Sizing.csv")==size
        assert plates.impact_data(issue.parent/"REVIEW_40")== (43,result)
        floors=plates.plate_windows(issue.parent/"REVIEW_40")
        assert floors[-len(delta):]==delta and len(floors)==25*(45+len(wins))
        print("Studio loaders verified",len(size),"sizing rows,",len(result),"impact rows,",
              len(delta),"new floors,",len(floors),"total floors",flush=True)
        print("New P36 status counts",dict(Counter(r["status"] for r in result if r["study"]=="P36"
              and r["axis"]=="XY" and r["layout"] in {w["layout"] for w in wins})))


def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("merge",help="Merged folder name in Study42/Acquisition")
    p.add_argument("destination",help="New folder name in Study43/Tables")
    args=p.parse_args()
    assert all(re.fullmatch("[a-zA-Z0-9_-]+",s) for s in (args.merge,args.destination))
    merged=ACQ/args.merge
    dest=HERE/args.destination
    assert merged.is_dir() and merged.resolve()==merged and not dest.exists()
    files=build(merged)
    dest.mkdir()
    for name,content in files.items():
        put(dest/name,content)
        assert (dest/name).read_bytes()==content
        print(name,sha(dest/name))
    print("Prepared",dest)


if __name__=="__main__":
    main()
