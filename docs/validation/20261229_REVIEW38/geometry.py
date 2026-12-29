"""Review 38. Offline inspection only. Run in the repository, with sibling outputs."""
import os, sys, json, math, csv, gzip, hashlib, io, collections
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
for name in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
out=Path('../outputs')
p=out/'Depth650_4000'
h=out/'Study38'
rev=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050')
pub=rev/'U55_AUDIT'
def sha(f):
    with f.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def read(f):return json.loads(f.read_bytes())
def rows(f):
    with f.open(encoding='utf-8-sig', newline='')as s:return list(csv.DictReader(s))
def save(f,items):
    f.parent.mkdir(exist_ok=True,parents=True)
    o=io.StringIO()
    w=csv.DictWriter(o,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows(items)
    b=o.getvalue().encode('utf8')
    if f.exists():assert f.read_bytes()==b,f
    else:f.write_bytes(b)
def folder(r):return p/'Cases'/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']
import re
dest=h/'Office/Release'
def parse(f):
    parts=dict(re.findall(r'^#(\d+)=(.*?);$',f.read_text(),re.M))
    def refs(i):return re.findall(r'#(\d+)',parts[i])
    def solid(i):
        profile,pos,axis=refs(i)
        assert parts[i].startswith('IFCEXTRUDEDAREASOLID(')and parts[profile].startswith('IFCRECTANGLEPROFILEDEF(')
        origin,z,x=refs(pos)
        vector=lambda id:tuple(map(float,parts[id].split('((')[1].split('))')[0].split(',')))
        assert vector(z)==vector(axis)==(0,0,1)
        L,t=map(float,parts[profile][:-1].split(',')[-2:])
        if L<t:L,t,x=t,L,(-vector(x)[1],vector(x)[0],0)
        else:x=vector(x)
        return L,t,float(parts[i].split(',')[-1][:-1]),vector(origin),x
    pairs={}
    for i,desc in parts.items():
        if not desc.startswith(('IFCPLATE(','IFCWALL(')):continue
        a,b=desc.split("'")[1],desc.split("'")[-2]
        role,pier=b.split('-',1)
        assert len(a)==22 and role in ('W','P') and (role,pier)not in pairs
        _,place,shape=refs(i)
        rep,=refs(shape)
        pairs[role,pier]=a,[solid(k)for k in refs(rep)[1:]],refs(place)[0]
    assert len(pairs)==450 and len({v[0]for v in pairs.values()})==450
    return pairs
web=[r for r in rows(pub/'P36Rebar.csv')if r['member']=='Wall pier']
assert len(web)==225
geometry=[];summary=[]
for row in rows(dest/'IFC.csv'):
    f=p/'Cases/REPORTS/AssignmentIFC'/row['file']
    assert sha(f)==row['sha256']
    pairs=parse(f)
    steel=0
    for r in web:
        pier=r['object']
        floor=int(r['storey'])
        gp,[(L,t,H,origin,x)],level=pairs['P',pier]
        gw,skins,lev=pairs['W',pier]
        assert len(skins)==2 and lev==level
        assert abs(1000*L-float(r['wall_length_mm']))<.001 and abs(H-(3.8 if floor in (13,25)else 4))<.00001
        offsets=[]
        for ll,tc,hh,pos,ax in skins:
            assert ll==L and H==hh and ax==x and abs(tc*2+t-.600)<1e-7
            dx,dy,dz=[a-b for a,b in zip(pos,origin)]
            assert dz==0 and abs(dx*x[0]+dy*x[1])<1e-7
            offsets.append(round(1000*(-dx*x[1]+dy*x[0]),5))
        assert sorted(offsets)==[-round(500*(tc+t),5),round(500*(tc+t),5)]
        steel+=L*t*H
        if row['profile']=='P36':assert t==.036
        if row['profile']in ('TrialF','Preview50'):assert math.isclose(t*1000,[55,55,50,45,40][floor-1]if floor<=5 else 36)
        geometry.append(dict(profile=row['profile'],layout=row['layout'],storey=floor,pier=pier,plate_guid=gp,wall_guid=gw,plate_mm=round(t*1000,4),skin_mm=round(tc*1000,4),width_m=L,height_m=H,U55_plate_mm=55,U55_skin_mm=272.5,decision='HOLD. Existing geometry retained.'))
    if row['steel_m3']:assert math.isclose(steel,float(row['steel_m3']),abs_tol=.00001)
    summary.append(dict(file=row['file'],piers=225,skins=450,steel_m3=round(steel,6),gross_mm=600,uniform55_m3=186.252,delta_m3=round(186.252-steel,6),sha256=row['sha256']))
save(h/'Wall/Mapping.csv',geometry)
save(dest/'Revit.csv',summary)
# Ideal elastic shear bifurcation check on unsupported steel between assumed perfect edge supports.
# This does not model the H6 composite eigenproblem, anchors or inelastic resistance.
screens=[]
for r in web:
    k=int(r['storey']);H=3800 if k in (13,25)else 4000
    L=float(r['wall_length_mm'])
    beta=L/H
    kv=5.34+4/beta**2 if beta>=1 else 4+5.34/beta**2
    calc=lambda t:kv*math.pi**2*200000/(12*(1-.3**2))*(t/H)**2
    a=lambda key:2*math.pi/4*float(r[key+'_dia_mm'])**2/(600*float(r[key+'_pitch_mm']))
    v=a('web');horiz=a('horizontal')
    pitch=max(float(r[key+'_pitch_mm'])for key in ['horizontal','web'])
    assert min(v,horiz)>=.0025 and pitch<=450
    screens.append(dict(storey=k,pier=r['object'],L_mm=L,H_mm=H,rhoV_gross=v,rhoH_gross=horiz,max_pitch_mm=pitch,skin55_mm=272.5,k_v=kv,elastic36_MPa=calc(36),elastic55_MPa=calc(55),nominal_MPa=.6*345,ideal_t_mm=math.sqrt(.6*345/calc(1)),basis='Simply supported elastic plate. No strength credit.'))
save(dest/'Stability.csv',screens)
print(len(geometry),min(screens,key=lambda r:r['elastic55_MPa']),min(r['rhoV_gross']for r in screens),min(r['rhoH_gross']for r in screens))
