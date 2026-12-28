"""Study-specific projected stud layout on 2500 and 4000 mm pier panels.
Run from the repository root. Does not invoke OpenSees. See README.md.
"""
from pathlib import Path
from math import pi,tan,cos,radians
from collections import defaultdict
import json,csv,hashlib,importlib.util
import sys
sys.path.insert(0,str(Path.cwd()))
import numpy as np

here=Path(__file__).resolve().parent
ref=here.parents[1]/"Level800"
spec=importlib.util.spec_from_file_location("old_wall",ref/"Plate/wall.py")
wall=importlib.util.module_from_spec(spec)
spec.loader.exec_module(wall)
source="OpenSees_Complete_Model_Data_V118.json"
H=4000
X=H-1500
layouts=("M0","M1","M3","M5")


def read(path):
    with path.open(encoding="utf-8-sig",newline="")as stream:
        return list(csv.DictReader(stream))


def save(name,rows):
    with (here/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
        f=csv.DictWriter(stream,list(rows[0]),lineterminator="\n")
        f.writeheader()
        f.writerows(rows)


def profile(k,variant):
    trial=None
    if variant=="R96":
        if k in (3,4,5):
            trial=(36,5,27.1,72,30,32)
        elif k==25:
            trial=(32,5,9.6,70,32,36)
    return wall.detail(k,trial)


def grid(k,w,edges):
    if w==2000:
        xs=np.arange(460,1341,80)+(200 if edges==(0,) else 0)
    elif w==4000:
        xs=np.r_[np.arange(1000,1801,80),np.arange(2200,3001,80)]
    else:
        assert w==6000
        xs=np.arange(1260,4741,120)
    z=262+76*np.arange(27) if w!=6000 else 260+120*np.arange(30)
    pair=[]
    for face in (-1,1):
        keep=np.ones((len(z),len(xs)),bool)
        for edge in edges:
            direction=face*(1 if edge==0 else -1)
            dx=np.abs(xs-edge)
            for m in (k-1,k):
                if not m:continue
                for variant in ("original","R96"):
                    d=profile(m,variant)
                    theta=radians(d["angle_deg"])
                    zline=(m-k+1)*H-750+direction*(1000+dx)*tan(theta)
                    normal=np.abs(z[:,None]-zline)*cos(theta)
                    keep&=~((dx<=d["seat_projection_mm"]+41)&(normal<=d["group_height_mm"]/2+41))
        pair.append(keep)
    return xs,z,np.stack(pair)


def mapping(model,remap):
    data=json.loads(model.read_bytes())
    groups=defaultdict(list)
    for r in data["shells"]:
        if r["category"]!="SHEAR WALL" or r["properties"].get("steel_plate_m")!=.036:continue
        xyz=np.rint([[v*1000 for v in data["nodes"][str(tag)][:3]]for tag in r["nodes"]]).astype(int)
        if remap:
            level,delta=np.divmod(xyz[:,2],3800)
            assert set(delta)<={0,2300}
            xyz[:,2]=level*H+np.where(delta==0,0,X)
        axis=0 if np.ptp(xyz[:,1])==0 else 1
        refline="XY"[axis]+str(xyz[0,1-axis]//1000)
        groups[refline,min(xyz[:,2])].append((r["object"],tuple(r["nodes"]),tuple(xyz[:,axis]),tuple(xyz[:,2])))
    assert sum(map(len,groups.values()))==3200
    return groups


def main():
    digest,=[r["model_sha256"] for r in read(ref/"Build/Weights.csv") if r["layout"]=="M0"]
    model=ref/"U800"/"M0"/source
    assert hashlib.sha256(model.read_bytes()).hexdigest()==digest
    groups=mapping(model,True)
    vol=pi/4*(19**2*150+32**2*10)/1e9
    unit=vol*(7.85*9.81-24.992618)
    rows=[];grids=[];nodes=[];shell=[];audit=[]
    for line in ("X6","X12","Y6","Y12","Y18"):
        for lo,hi in (((6,8),(10,14),(16,18)) if line[0]=="X" else ((6,12),)):
            width=(hi-lo)*1000
            h=X if line[0]=="X" else H
            edges=() if width==6000 else ((0,width) if width==4000 else ((width,) if lo==6 else (0,)))
            for k in range(1,26):
                base=(k-1)*H
                key=f"{line}_Z{base/1000:g}-{(base+h)/1000:g}_X{lo}-{hi}"
                xs,z,mask=grid(k,width,edges)
                side,u,v=mask.nonzero()
                x=xs[v]+1000*lo
                y=z[u]+base
                n=len(x)
                steel=n*vol*7850
                disp=n*vol*24992.618/9.81
                normal=((side*2-1).mean()*(18+(19**2*150*75+32**2*10*155)/(19**2*150+32**2*10)))/1000
                fixed=float(line[1:])+normal
                A,B=(x.mean()/1000,fixed) if line[0]=="X" else (fixed,x.mean()/1000)
                rows.append(dict(pier=key,floor=k,width_mm=width,height_mm=h,shanks=n,volume_m3=n*vol,
                    steel_kg=steel,displaced_kg=disp,net_kg=steel-disp,net_kN=n*unit,x_mm=xs[v].mean(),z_mm=z[u].mean(),
                    X_m=A,Y_m=B,Z_m=y.mean()/1000,minus_count=int(mask[0].sum()),plus_count=int(mask[1].sum())))
                encode=lambda a:" ".join("".join(map(str,row.astype(int)))for row in a)
                grids.append(dict(pier=key,x_mm=" ".join(map(str,xs)),z_mm=" ".join(map(str,z)),
                     minus=encode(mask[0]),plus=encode(mask[1])))
                pitch_z=max(max(np.diff(z[col]))for face in mask for col in face.T)
                pitch_x=max(max(np.diff(xs[row]))if row.sum()>1 else 0 for face in mask for row in face)
                end=max(max(min(z[col]),h-max(z[col]))for face in mask for col in face.T)
                counts=mask.sum(axis=(0,2))
                audit.append(dict(pier=key,floor=k,width_mm=width,height_mm=h,z_candidates_mm=grids[-1]["z_mm"],
                      x_candidates_mm=grids[-1]["x_mm"],minus_face=grids[-1]["minus"],plus_face=grids[-1]["plus"],
                      rows_mm=" ".join(map(str,z[counts>0])),shanks_per_row=" ".join(map(str,counts[counts>0])),
                      shanks=n,max_inner_x_mm=pitch_x,max_inner_z_mm=pitch_z,max_end_band_z_mm=end,
                      over_608=max(pitch_x,pitch_z,end)>608))
                covered=np.zeros(n,int)
                forces=defaultdict(float)
                mx=mz=0.
                for obj,ids,xx,zz in groups[line,base]:
                    sel=(x>=min(xx))&(x<max(xx))&(y>=min(zz))&(y<max(zz))
                    if not np.any(sel):continue
                    covered+=sel
                    shell.append(dict(pier=key,object=obj,nodes=" ".join(map(str,ids)),shanks=int(sel.sum()),net_kN=unit*sel.sum()))
                    for tag,xc,zc in zip(ids,xx,zz):
                        weight=unit*np.sum((1-abs(x[sel]-xc)/np.ptp(xx))*(1-abs(y[sel]-zc)/np.ptp(zz)))
                        forces[tag]+=weight
                        mx+=weight*xc
                        mz+=weight*zc
                assert (covered==1).all()
                assert abs(sum(forces.values())-n*unit)<1e-8
                assert max(abs(mx-unit*x.sum()),abs(mz-unit*y.sum()))<1e-6
                nodes.extend(dict(pier=key,node=tag,net_kN=f)for tag,f in forces.items() if f>1e-10)
    assert len(rows)==225 and len({r["pier"] for r in rows})==225
    for title,values in [("Grid",grids),("GridAudit",audit),("Mass",rows),("ShellMass",shell),("NodeMass",nodes)]:
        save(title,values)
    print("shell/node rows",len(shell),len(nodes),"total shanks",sum(r["shanks"]for r in rows),
          "net kN",sum(r["net_kN"]for r in rows),"panel spacing review",sum(r["over_608"]for r in audit))


if __name__=="__main__":
    if not __debug__:raise ValueError("Assertions required")
    main()
