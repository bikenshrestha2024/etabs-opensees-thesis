"""Study-specific stud and anchor checks. No global solve or changed mass files."""
import os,sys
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
from mass import read,save,here,ref,H,X,profile,wall,grid
from math import cos,sin,radians,pi,ceil
from collections import defaultdict
import numpy as np
sys.path.insert(0,str(ref/"Plate"))
# Only parameterized numerical kernels from Level800 are used. In particular the
# former station_masks and wall envelope routines assume an inapplicable height.
import panel as buckling
import path as transfer
from slip import solve as capped

def pier_inputs():
    for g in read(here/"GridAudit.csv"):
        w,h=int(g["width_mm"]),int(g["height_mm"])
        k=int(g["floor"])
        assert h==(X if w<6000 else H)
        edges=() if w==6000 else ((0,w) if w==4000 else ((w,)if g["pier"].endswith("X6-8")else (0,)))
        xs,z,mask=grid(k,w,edges)
        assert int(mask.sum())==int(g["shanks"])
        assert list(map(int,g["x_candidates_mm"].split()))==list(xs)
        assert list(map(int,g["z_candidates_mm"].split()))==list(z)
        for face,col in zip(mask,("minus_face","plus_face")):
            assert np.array_equal(face,np.array([list(s)for s in g[col].split()])=="1")
        yield g,w,h,xs,z,mask

def seats():
    by=defaultdict(list)
    for g,w,h,x,z,mask in pier_inputs():
        if w==6000:continue
        key=g["pier"]
        line,_,span=key.split("_")
        lo,hi=(int(s)*1000 for s in span[1:].split("-"))
        k=int(g["floor"])
        for sign,face in zip((-1,1),mask):
            zi,xi=face.nonzero()
            for edge in (lo,hi):
                if edge in (6000,18000):continue
                for level in (k-1,k):
                    if level<1:continue
                    by[line,level,edge].append((sign*(1 if edge==lo else -1),
                        abs(x[xi]+lo-edge),z[zi]+(k-1-level)*H+750))
    assert len(by)==200
    output=[]
    for (line,k,edge),adj in by.items():
        gap=8 if edge in (8000,10000)else 14
        beam=f"{line}_Z{(k*H-1500)/1000:g}_gap{gap}-{gap+2}"
        for variant in ("original","R96"):
            d=profile(k,variant)
            a=radians(d["angle_deg"])
            free=[]
            for sign,dx,z in adj:
                center=abs(z*cos(a)-sign*(1000+dx)*sin(a))
                free.extend(np.maximum(dx-d["seat_projection_mm"],center-d["group_height_mm"]/2)-16)
            assert min(free)>25
            db=d["db_mm"]
            avail=(1942-db*sin(a)/2)/cos(a)
            if k==25:
                avail=min(avail,(d["face_cover_mm"]-40)/sin(a))
            output.append(dict(beam=beam,station_mm=edge,variant=variant,
                min_box_gap_mm=min(free),work_zone_hits=sum(v<=25 for v in free),
                max_Ld_db=avail/(1.5*db),square_end_margin_mm=1942-d["square_end_projection_mm"],
                face_strip_remaining_mm=d["face_reserved_mm"]-88.5,
                link_415_use=d["link_index"]*550/415,**d))
    assert len(output)==400
    save("Seats",output)
    for mark in ("original","R96"):
        q=[r for r in output if r["variant"]==mark]
        print(mark,"min stud gap, hook gap, seat margin, face cover, support square-end failures:",
              min(r["min_box_gap_mm"] for r in q),min(r["hook_gap_mm"]for r in q),
              min(r["seat_margin_mm"]for r in q),min(r["face_cover_mm"]for r in q),
              sum(r["square_end_margin_mm"]<0 for r in q))

def strip_rows(w,h,g):
    z=tuple(map(int,g["rows_mm"].split()))
    n=tuple(map(int,g["shanks_per_row"].split()))
    assert len(z)==len(n) and sum(n)==int(g["shanks"]) and min(z)>0 and max(z)<h
    return z,n

def limits():
    data=[];controls=[];plate=[];slips=[]
    for g,w,h,x,z,mask in pier_inputs():
        common=dict(pier=g["pier"],floor=g["floor"],width_mm=w,height_mm=h)
        mx=tuple(x.tolist())
        mz=tuple(z.tolist())
        mult=tuple(mask.sum(axis=0).ravel().tolist())
        for count in (8,14):
            for K in (0,1,10,100):
                b=buckling.solve_grid(w,h,mult,mx,mz,count,K)
                plate.append(dict(**common,**b,status="CONDITIONAL_EDGES"))
        data.append(dict(**common,**transfer.buckling(w,h),status="HOLD"))
        rows,n=strip_rows(w,h,g)
        for kind,rc in (("exchange",0),("through",0),("through",3),("through",6)):
            tests=[transfer.strip(w,h,rows,n,e,K,kind,rc)for e in (.5,.7)for K in (25,100,400)]
            peak=max(tests,key=lambda r:r["elastic_index"])
            demand=w*transfer.P
            controls.append(dict(**common,expected_steel_kN=demand,shanks=sum(n),**peak,
                 collective_full_index=demand/(transfer.Q*sum(n)),
                 envelope_max_slip_mm=max(q["slip_mm"]for q in tests),status="HOLD"))
        for line,tag in ((transfer.P,"steel_expected"),(.62*45**.5*.8*.564,"RC_reference")):
            for le in (75,112.5,150):
                cap=min(transfer.Q,.45*45*19*le/1000)
                ratio=w*line/(cap*sum(n))
                tests=[capped(w,h,rows,n,e,K,"exchange",0,cap,line)for e in (.5,.7)for K in (25,100,400)]if ratio<1 else []
                slips.append(dict(**common,mode=tag,contact_mm=le,group_index=ratio,
                        peak_elastic=max((t["elastic_peak"]for t in tests),default=""),
                        ideal_slip_mm=max((t["required_slip_mm"]for t in tests),default=""),
                        saturated=max((t["saturated"]for t in tests),default=""),
                        residual_kN=max((t["residual_kN"]for t in tests),default=""),
                        status="IDEALIZED_MONOTONIC" if tests else "NO_COLLECTIVE_EQUILIBRIUM"))
    for title,rows in (("Buckling",data),("Panel",plate),("Transfer",controls),("Slip",slips)):
        save(title,rows)
    print("max group index, elastic index",max(r["collective_full_index"]for r in controls),
          max(r["elastic_index"]for r in controls))
    for K in (0,1,10,100):
        q=[r for r in plate if r["terms_each_dir"]==14 and r["normal_K_kN_per_mm"]==K]
        print("K",K,"nominal,expected",max(r["nominal_index"]for r in q),max(r["expected_index"]for r in q))

def edges():
    out=[]
    for width in (2000,4000,6000):
        for edge,length,depth in (("VBE",H,width//5-80),("HBE",width,1050-80)):
            for rc in (0,3,6):
                line=transfer.P+rc*.564
                end=line*length/2
                t_req=end/(.9*.6*.345*depth)
                out.append(dict(width_mm=width,edge=edge,span_mm=length,depth_mm=depth,
                     rc_MPa=rc,each_end_kN=end,P36_return_shear_use=t_req/36,
                     t_for_base_shear_mm=t_req,axial_min_mm=end/(.9*.345*depth),
                     rupture_min_mm=end/(.75*.6*.45*depth),
                     residual_diagonal_gap_mm=(600-t_req)/2-89-143 if edge=="VBE" and width<6000 else "",
                     status="HOLD"))
    save("Edges",out)

if __name__=="__main__":
    if not __debug__:raise ValueError("Assertions required")
    seats()
    limits()
    edges()
