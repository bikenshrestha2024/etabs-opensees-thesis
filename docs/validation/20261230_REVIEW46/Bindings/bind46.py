"""Rebuild and verify both A/B sections without OpenSees or a live run."""
from pathlib import Path
from collections import Counter
import csv, hashlib, io, json, math, os, sys
if not __debug__:
    raise RuntimeError("Run with assertions enabled")
sys.dont_write_bytecode=True
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[v]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
here=Path(__file__).resolve().parent
out=Path.cwd().parent/"outputs"
s40=out/"Study40"
s46=out/"Study46"
tables=s40/"Frames/Tables"
pair=s46/"BuildPair/v1"
dest=here/"Tables"
sys.path[:0]=list(map(str,[s46/"BuildPair",s40/"Frames",s40/"Lower5/Engine"]))
def sha(file):
    with file.open("rb")as src:return hashlib.file_digest(src,"sha256").hexdigest()
assert sha(s40/"Frames/frame40.py")=="226014eb8effe51395987a58de922bf28a2f851a7bfda22621d5c9fe2cb31fd7"
assert sha(tables/"Digest.json")=="bac9b342893760bc5a4d0e2d02a362dbd5223b17b425cf1f47908bb83949e75d"
assert sha(pair/"Summary.csv")=="c757e96f46263e108938d768ae8dd846837a5f723c0d20d3c5dea61a90efcbf5"
import build_pair as bp
bp.guard()
import frame40 as f

def save(path,data):
    if path.exists():
        assert path.read_bytes()==data, path
    else:
        with path.open("xb")as stream:stream.write(data)

def write(path,records):
    buf=io.StringIO(newline="")
    w=csv.DictWriter(buf,list(records[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    save(path,buf.getvalue().encode())

def frame_digest(mapping):
    return f.digest({i:f.signature(q)for i,q in mapping.items()})

class Inspect:
    """Record the native section commands in memory without any solver calls."""
    def __init__(self):
        self.points={};self.cover={};self.laws={};self.gj={}
    def uniaxialMaterial(self,name,tag,*args):
        assert tag not in self.laws and all(math.isfinite(v)for v in args)
        self.laws[tag]=name
    def section(self,name,tag,label,gj):
        assert name=="Fiber" and tag not in self.points and label=="-GJ" and math.isfinite(gj) and gj>0
        self.at=tag
        self.points[tag]=[]
        self.cover[tag]=[]
        self.gj[tag]=gj
    def patch(self,shape,tag,ny,nz,x,y,u,v):
        assert shape=="rect" and min(ny,nz)>0 and u>x and v>y
        self.cover[self.at].append((self.laws[tag],(u-x)*(v-y)))
    def fiber(self,x,y,a,tag):
        assert self.laws[tag]=="Steel02"
        self.points[self.at].append((x*1000,y*1000,a*1e6))

def materialize():
    for name,h in f.read(tables/"Digest.json").items():assert sha(tables/name)==h
    assert sha(bp.SOURCE/bp.MODEL)==bp.PARENT
    base=f.read_sections(tables,f.geom(bp.SOURCE/bp.MODEL))
    assert frame_digest(base)=="008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f"
    receivers=s46/"Pair/Receivers.csv"
    assert sha(receivers)==bp.INPUTS["Receivers.csv"]
    targets={(r["beam"],r["zone"]):r for r in f.rows(receivers)}
    assert len(targets)==168 and len({k[0]for k in targets})==56
    sections={r["id"]:r for r in f.rows(tables/"Sections.csv")}
    binding=f.rows(tables/"Map.csv")
    changes=[];changed=set()
    for row in binding:
        if row["kind"]!="BEAM":continue
        key=row["member"],row["zone"]
        q=targets.pop(key,None)
        if q is None:continue
        ids=json.loads(row["indices"])
        assert ids==list(map(int,q["segments"].split())) and changed.isdisjoint(ids)
        changed.update(ids)
        before=base[ids[0]]
        assert all(base[i]==before for i in ids)
        w=float(q["width_mm"])
        assert before[1:3]==(float(q["previous_mm"]),float(q["depth_mm"]))
        assert w=={1168:1375,1175:1375,1250:1400}[before[1]]
        assert q["steel_ok"]=="True"
        after=(before[0],w,*before[2:])
        sid=f.ident(f.signature(after))[:16]
        assert sid!=row["matched_id"]
        data=f.row_record(sid,after)
        if sid in sections:assert data==sections[sid]
        sections[sid]=data
        changes.append(dict(beam=key[0],zone=key[1],floor=q["storey"],segments=row["indices"],
                            old=row["matched_id"],new=sid,old_mm=before[1],width_mm=w,depth_mm=before[2],
                            bars=len(before[4]),positions_areas_sha256=f.digest(before[4])))
        row.update(source="Pair46-"+row["source"],matched_id=sid,width_change=1)
    assert not targets and len(changed)==248 and len(binding)==2228
    dest.mkdir(exist_ok=True)
    write(dest/"Map.csv",binding)
    write(dest/"Sections.csv",list(sections.values()))
    save(dest/"WallAndHeader.json",(tables/"WallAndHeader.json").read_bytes())
    d={k:sha(dest/k)for k in ("Map.csv","Sections.csv","WallAndHeader.json")}
    save(dest/"Digest.json",(f.raw(d)+"\n").encode())
    write(here/"Changes.csv",changes)
    return base, changed

def check(row,base,changed):
    bp.guard()
    label=row["variant"]
    stage=s46/"BuildPair/EA"/label
    engine=stage/"Engine"
    cs="components/model/common_sections.py"
    code=sha(engine/cs)
    assert code=={"A":"12873508072dcab4ffb54119c8ed1a8993364c6e36f4b2fee4e0358a14fcbd9e",
                  "B":"e7685b6256055249841172625c1ced7458fe0623f1dde84b9e344ccd58333867"}[label]
    sys.path.insert(0,str(engine))
    from components.nonlinear_time_history import designed_reinforcement as dr
    from components.model import wall_effective_stiffness as wes,common_sections
    assert Path(common_sections.__file__).resolve()==engine/cs
    for module in (dr,wes):
        source=Path(module.__file__).resolve()
        assert sha(source)==sha(s40/"Lower5/Engine"/source.relative_to(engine))
    case=pair/label/"Cases/M5"
    for filename in (bp.MODEL,bp.CONFIG):
        assert sha(stage/"Cases/M5"/filename)==sha(case/filename)
    assert sha(case/bp.MODEL)==row["model_sha256"] and sha(case/bp.CONFIG)==row["config_sha256"]
    assert row["parent"]==bp.PARENT and row["receiver_sha256"]==bp.INPUTS["Receivers.csv"]
    cfg=f.read(case/bp.CONFIG)
    payload=f.read(case/bp.MODEL)
    assert cfg["member_scope"]["study"]=="L5Pair46"+label
    assert cfg["core_trial"]["plate_schedule_mm"]==[55]*5+[36]*20
    assert cfg["core_trial"]["steel_round_mm"]==[float(row["OD_mm"]),float(row["t_mm"])]
    assert payload["config_sha256"]==row["config_sha256"]
    mapped=f.read_sections(dest,payload)
    assert Counter(q[0] for q in mapped.values())=={"COLUMN":450,"BEAM":3300}
    assert {i for i in mapped if mapped[i]!=base[i]}==changed
    for i in changed:
        q=mapped[i]
        assert q[0]==base[i][0]=="BEAM" and q[2:]==base[i][2:] and q[1]>base[i][1]
    try:f.read_sections(tables,payload)
    except AssertionError:pass
    else:raise ValueError("Parent map unexpectedly fits widened export")
    torsion=wes.torsion_trial(cfg,payload)
    assert len(torsion)==42 and all(0<x<=1 for x in torsion.values())
    spy=Inspect()
    model=dr.DesignedModel(spy,f.read(dest/"WallAndHeader.json"),confine_all_ends=True)
    assert model.bar_law()==model.design["witness_rebar_law"] and model.fy==550
    for i,sec in mapped.items():
        factor=torsion.get(str(payload["frames"][i]["object"]),1.) if sec[0]=="BEAM" else 1.
        tag=model.section(*sec,torsion_factor=factor,confined=True)
        native=model.rows[tag-dr.FRAME_TAG_BASE]
        f.match(sec,native)
        assert native["torsion_factor"]==factor
        assert native["fcc_MPa"]>0 and native["eps_cu"]>0 and native["core_law"][0]=="Concrete04"
        for pt,act in zip(sec[4],spy.points[tag],strict=True):
            for u,v in zip(pt,act,strict=True):f.near(u,v)
            assert min(sec[1]/2-abs(pt[0]),sec[2]/2-abs(pt[1]))+1e-6>=sec[5]+sec[6]+math.sqrt(pt[2]/math.pi)
        assert [m for m,_ in spy.cover[tag]]==["Concrete04"]+["Concrete01"]*4
        f.near(sum(area for _,area in spy.cover[tag])*1e6,sec[1]*sec[2])
    assert "openseespy.opensees" not in sys.modules
    return dict(variant=label,model_sha256=row["model_sha256"],config_sha256=row["config_sha256"],
        table_digest_sha256=sha(dest/"Digest.json"),mechanical_frame_sha256=frame_digest(mapped),
        changed_beams=56,changed_zones=168,changed_segments=len(changed),unchanged_beams=3300-len(changed),
        unchanged_columns=450,total=3750,native_sections=len(model.rows),torsion_factors=len(torsion),
        steel_centroids_changed=0,section_calls_sha256=f.digest([model.rows,spy.points,spy.gj]),
        staged_sections_sha256=code,scope="Offline exact frame assignment only")

def main():
    base,changed=materialize()
    if len(sys.argv)==2:
        row,=[q for q in f.rows(pair/"Summary.csv")if q["variant"]==sys.argv[1]]
        print(f.raw(check(row,base,changed)))
        return
    import subprocess
    verified=[json.loads(subprocess.check_output([sys.executable,"-u","-B","-X","utf8",__file__,v],
              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)))for v in "AB"]
    assert [r["variant"]for r in verified]==["A","B"]
    for k in ("mechanical_frame_sha256","section_calls_sha256"):
        assert verified[0][k]==verified[1][k]
    write(here/"Summary.csv",verified)
    print(verified)

if __name__=="__main__":main()

