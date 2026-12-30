"""M5 L5R40 concurrent sampled column PMM check. All variants reuse L5 force tuples."""
import gzip,csv,io,json,math,sys,os,hashlib,collections,shutil
from pathlib import Path
from types import SimpleNamespace
import psutil
if not __debug__:raise RuntimeError("Enable assertions")
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k]="1"
os.environ["MKL_THREADING_LAYER"]="SEQUENTIAL"
sys.dont_write_bytecode=True
if os.name=="nt":psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
import numpy as np
repo=Path.cwd()
sys.path.insert(0,str(repo))
from components.nbc105 import rc_section_design as rc
here=Path(__file__).resolve().parent
out=repo.parent/"outputs"
R=out/"Study42/Trials/Runs/L5R40_M5_Kocaeli_XY_ULS_1"
def read(f):return json.loads(f.read_bytes())
def sha(f):
    with f.open("rb")as fp:return hashlib.file_digest(fp,"sha256").hexdigest()
def rows(f):
    with f.open(encoding="utf-8-sig",newline="") as fp:return list(csv.DictReader(fp))
def save(name,items):
    buf=io.StringIO(newline="")
    w=csv.DictWriter(buf,fieldnames=list(items[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(items)
    path=here/(name+".csv")
    data=buf.getvalue().encode()
    if name=="Ends":
        path=path.with_suffix(".csv.gz")
        data=gzip.compress(data,mtime=0)
    if path.exists():assert path.read_bytes()==data
    else:
        with path.open("xb")as fd:fd.write(data)
def ring(n):
    # Redistribute on all four faces. Keep 56 mm edge before the bar radius.
    assert n in (32,48,56)
    e=850-56-(20 if n==56 else 18)
    side=n//4
    pts=[]
    for i in range(side):
        x=round(-e+i*2*e/side,7)
        db=40 if n==56 and i not in (3,7,11)else 36
        for y,z in [(x,-e),(e,x),(-x,e),(-e,-x)]:
            pts.append((y,z,rc.bar_area(db)))
    return pts

def section(size,pts):
    assert len({(x,y) for x,y,a in pts})==len(pts)
    assert all(max(abs(x),abs(y))+(a/math.pi)**.5<=size/2-56+1e-6 for x,y,a in pts)
    assert set(pts)=={(y,x,a)for x,y,a in pts}=={(-x,y,a)for x,y,a in pts}
    area=sum(a for x,y,a in pts)
    curve=rc.interaction(size,size,[(size/2+y,a)for x,y,a in pts],45.,550.)
    return SimpleNamespace(area=area,curve=curve,bars=len(pts),size=size)

def evaluate(c,n,my,mz,height):
    use=rc.column_use(c,n,my,mz,size=c.size,edge=56,fck=45,fy=550,height_mm=height,curve=c.curve)
    outside=(n<c.curve[0][0])|(n>c.curve[0][-1])
    assert np.all(np.isinf(use[outside]))
    return use,outside

def inputs():
    assert psutil.virtual_memory().available>4.25*2**30 and shutil.disk_usage(out).free>18*2**30
    end=read(R/"Finished.json")
    d=R/end["run"]
    assert d.resolve().parent==R.resolve()
    h=d/"NONLINEAR_RC/XY"
    assert sha(d/"Completed.json")==end["completed_sha256"] and sha(R/"Identity.json")==end["identity_sha256"]
    assert sha(h/"Member_History.f32")==end["member_sha256"]
    assert end["gate"]["status"]=="TRUNCATED_DIAGNOSTIC" and end["gate"]["accepted_channels_finite"]
    idx=read(h/"Full_Recorder_Index.json")
    schedule=read(d/"Reinforcement_Design.json")
    assert schedule["plate_schedule_mm"]==[55]*5+[36]*20 and schedule["layout"]=="M5"
    assert schedule["model_sha256"]==read(R/"Identity.json")["job"]["model_sha256"]
    assert sha(d/"Reinforcement_Design.json")==read(h/"Designed_Reinforcement_In_Model.json")["design_sha256"]
    a={j:v for v in schedule["frame_map"] if v["kind"]=="COLUMN" for j in v["indices"]}
    index=read(h/"Member_History_Index.json")
    assert "Frame N is positive in tension" in index["sign"]
    group,=[g for g in index["groups"]if g["category"]=="COLUMN"]
    m=np.memmap(h/index["data"],dtype="<f4",mode="r").reshape(-1,index["columns"])
    first=group["first"]+1
    width=len(group["channels"])
    data=m[:,first:first+450*width].reshape(-1,450,width)
    t=np.asarray(m[:,0],float)
    n,my1,mz1,my2,mz2=(np.array(data[:,:,group["channels"].index(c)],float)for c in ("N","MY_I","MZ_I","MY_J","MZ_J"))
    n=-n
    assert np.isfinite([n,my1,mz1,my2,mz2]).all()
    assert len(group["members"])==len(a)==len(set(group["tags"]))==450
    info=[]
    for tag,member in zip(group["tags"],group["members"],strict=True):
        link=a[tag-idx["frame_tag_base"]]
        assert member==link["member"]
        info.append((tag,member,idx["storey_of"][str(tag)]+1,link["matched_id"]))
    assert collections.Counter(z for _,_,z,_ in info)=={s:18 for s in range(1,26)}
    file=h/"Column_Axial_History.csv"
    with file.open(encoding="utf-8-sig") as fd:header=fd.readline().strip().split(",")
    assert header[1:]==[f"C{b}_S{z}_N_kN"for _,b,z,_ in info]
    axial=np.loadtxt(file,delimiter=",",skiprows=1)
    active=axial[:,0]
    assert len(active)==end["gate"]["accepted_states"] and np.all(np.diff(active)>0)
    ix=np.searchsorted(active,t-1e-6)
    np.testing.assert_allclose(active[ix],t,rtol=0,atol=1e-6)
    np.testing.assert_allclose(axial[ix,1:],n,rtol=1e-6,atol=1.e-4)
    print("states",len(active),len(t),"axial",axial[:,1:].min(),axial[:,1:].max(),n.min(),n.max())
    return info,schedule,h,active,ix,axial[:,1:],n,(my1,mz1,my2,mz2)

def main():
    info,s,h,active,ix,alln,n,ms=inputs()
    d=h.parent.parent
    plan=read(d/"Inputs.json")["plan"]
    assert plan["event"]=="Kocaeli" and plan["orientation"]=="XY"
    assert active[-1]==plan["duration_s"] and ix[-1]==len(active)-1 and np.all(np.diff(ix)>0)
    assert np.all(np.isfinite(alln))
    final=rows(h/"Concurrent_Final_Frame_Actions.csv")
    ends={(int(r["element_tag"]),r["end"]):r for r in final}
    assert len(ends)==len(final)
    peak,=[g for g in read(h/"Full_Recorder_Index.json")["native"]if g["file"]=="Column_Peak_Local_Force.out"]
    assert peak["channels"]==[f"{p}_{k}" for k in "IJ" for p in ("N","Vy","Vz","T","My","Mz")]
    pos={tag:i for i,tag in enumerate(peak["tags"])}
    assert len(pos)==450
    values=np.loadtxt(h/peak["file"]).reshape(3,450,12)
    assert np.isfinite(values).all()
    misses=[]
    for side,e in enumerate("IJ"):
        actual=[[float(ends[tag,e][k])for k in ("N_kN","My_kNm","Mz_kNm")]for tag,*_ in info]
        np.testing.assert_allclose(actual,np.stack([n[-1]*(1-2*side),ms[side*2][-1],ms[side*2+1][-1]],axis=1),rtol=2e-6,atol=5e-5)
        for k in range(2):
            recorded=values[2,[pos[tag]for tag,*_ in info],4+side*6+k]
            sampled=np.max(abs(ms[side*2+k]),axis=0)
            assert (sampled<=recorded*1.00001+.0001).all()
            misses.append(recorded>sampled*1.001+.0001)
    summary=[];details=[];cages={};flags=[]
    for model in ("L5R40","S1-12_1700_fixed_forces"):
        raw_miss=miss=over=out_n=0
        starts=len(details);mins=[];ratios=[]
        for j,(tag,m,z,sid) in enumerate(info):
            q=s["sections"][sid]
            assert q["kind"]=="COLUMN"
            assert [float(q[key])for key in ("width_mm","depth_mm","fck_MPa","fy_MPa")]==[1300,1300,45,550]
            original=[tuple(p) for p in json.loads(q['fibres_y_z_mm_area_mm2'])]
            assert len(original)==int(q["bars"])
            assert abs(sum(a for x,y,a in original)-float(q["As_mm2"]))<.001
            wide=model!="L5R40" and z<=12
            b=1700 if wide else 1300
            rho0=sum(a for x,y,a in original)/b**2
            pts=ring(max(32,len(original))) if wide else original
            c=section(b,pts)
            rho=c.area/b**2
            raw_miss+=int(rho0<.01)
            miss+=int(not .01<=rho<=.04)
            key=(model,sid,b)
            bars=collections.Counter(round(2*(a/math.pi)**.5)for _,_,a in pts)
            pmin,pmax=c.curve[0][[0,-1]]
            if key not in cages:
                cages[key]=dict(variant=model,source_id=sid,size_mm=b,bars=" + ".join(f"{v}d{i}"for i,v in sorted(bars.items())),As_mm2=c.area,original_pct=100*rho0,used_pct=100*rho,min_axial_kN=pmin,max_axial_kN=pmax,columns=0)
            cages[key]["columns"]+=1
            mins.append(100*rho)
            axial=alln[:,j]
            out_n+=int(np.sum((axial<pmin)|(axial>pmax)))
            ratio=axial.max()/(.4*45*b*b/1000)
            ratios.append(ratio)
            over+=int(ratio>1)
            for side,e in enumerate("IJ"):
                my,mz=ms[2*side][:,j],ms[2*side+1][:,j]
                u,outside=evaluate(c,n[:,j],my,mz,3800 if z in (13,25)else 4000)
                valid=np.isfinite(u)&~outside
                def peakrow(i):
                    return dict(variant=model,storey=z,column=m,tag=tag,end=e,record_s=plan["start_s"]+active[ix[i]],
                             compression_kN=n[i,j],My_kNm=my[i],Mz_kNm=mz[i],PMM=u[i]if valid[i]else "")
                i=int(np.argmax(np.where(valid,u,-1)))
                high=np.flatnonzero(valid&(u>1))
                flags.extend(peakrow(a)for a in high)
                details.append(dict(**peakrow(i),samples=len(ix),outside=int(outside.sum()),unresolved=int((~valid).sum()),
                    over_one=len(high),axial_ref=ratio,source_id=sid,size_mm=b,steel_pct=100*rho,
                    My_peak_gap=int(misses[2*side][j]),Mz_peak_gap=int(misses[2*side+1][j])))
        rows1=details[starts:]
        best=max((r for r in rows1 if r["PMM"]!=""),key=lambda r:r["PMM"])
        summary.append(dict(variant=model,columns=len(info),states=len(active),sampled=len(ix),
            missing_states=len(active)-len(ix),samples=len(ix)*len(rows1),outside_samples=sum(r["outside"]for r in rows1),
            unresolved_samples=sum(r["unresolved"]for r in rows1),outside_axial=out_n,above_one_samples=sum(r["over_one"]for r in rows1),
            flagged_columns=len({r["tag"]for r in rows1 if r["over_one"]}),peak_PMM=best["PMM"],column=best["column"],
            storey=best["storey"],end=best["end"],record_s=best["record_s"],axial_ref_above=over,axial_ref_max=max(ratios),
            retained_below_1pct=raw_miss,used_outside_1_4pct=miss,used_min_pct=min(mins),
            My_peak_gaps=sum(r["My_peak_gap"] for r in rows1),Mz_peak_gaps=sum(r["Mz_peak_gap"]for r in rows1)))
        print(summary[-1])
    files=[R/"Finished.json",R/"Identity.json",d/"Inputs.json",d/"Completed.json",d/"Reinforcement_Design.json"]+[h/k for k in ("Column_Axial_History.csv","Member_History.f32","Full_Recorder_Index.json","Member_History_Index.json","Designed_Reinforcement_In_Model.json","Column_Peak_Local_Force.out","Concurrent_Final_Frame_Actions.csv")]+[Path(rc.__file__)]
    save("Sources",[dict(path=f.relative_to(repo.parent).as_posix(),bytes=f.stat().st_size,sha256=sha(f)) for f in files])
    save("Summary",summary)
    save("Cages",list(cages.values()))
    save("Ends",details)
    save("Flags",flags)

if __name__=="__main__":main()

