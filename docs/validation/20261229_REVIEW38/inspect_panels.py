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
import ast
def args(line):
    return ast.literal_eval(line[line.index('('):].strip())
def verify(r):
    d=folder(r)
    f=d/'Direct_OpenSeesPy_Model.py'
    deck=read(d.parent.parent/'Reinforcement_Design.json')
    designs={x['pier']:x for x in deck['walls']}
    inp=read(d.parent.parent/'Inputs.json')
    targets=read(d/'Wall_Coupling_Targets.json')
    assert len(designs)==225 and len(targets['hinges'])==100
    assert inp['model_sha256']==r['model_sha256'] and sha(d.parent.parent/'Inputs.json')==r['inputs_sha256']
    plate={}; rc={}; mat={}; nodes={}; j2=[]; sections=[]; pf=[]
    with f.open(encoding='utf8')as src:
        for l in src:
            if l.startswith('ops.node('):
                tag,*v=l[9:].split(',')
                nodes[int(tag)]=tuple(float(z.strip().rstrip(')'))for z in v[:3])
            elif l.startswith("ops.element('ASDShellQ4',"):
                a=args(l);assert a[1]not in plate
                plate[a[1]]=a
            elif l.startswith("ops.element('E_SFI_MVLEM_3D',"):
                a=args(l);assert a[1]not in rc
                rc[a[1]]=a
            elif l.startswith("ops.nDMaterial('FSAM',"):
                a=args(l);mat[a[1]]=a[6:8]
            elif l.startswith("ops.nDMaterial('J2Plasticity',"):j2.append(args(l))
            elif l.startswith("ops.nDMaterial('PlateFiber',"):pf.append(args(l))
            elif l.startswith("ops.section('LayeredShell',"):sections.append(args(l))
    assert len(j2)==1 and len(pf)==1 and len(sections)==1
    assert j2[0][1]==pf[0][2] and pf[0][1]==sections[0][3]
    assert sections[0][2:]==(3,8000002,.036)
    assert j2[0][4:]==(345000.,345000.,0.,0.)
    assert math.isclose(j2[0][3]*2.6,2e8)
    assert len(rc)==len(plate)==len(targets['walls'])==3200
    bycut=collections.defaultdict(list)
    for key in designs:
        plane,z,span=key.split('_')
        axis=int(plane.startswith('Y'))
        low,high=map(float,span[1:].split('-'))
        lower,_=map(float,z[1:].split('-'))
        upper=min([float(kk.split('_')[1][1:].split('-')[0]) for kk in designs if float(kk.split('_')[1][1:].split('-')[0])>lower]+[99.6])
        bycut[axis,float(plane[1:])].append((key,low,high,lower,upper))
    seen=set(); fibers=0; errs=[]; modifiers=set(); area=0.
    for ix,tag,coord in targets['walls']:
        a=rc.pop(tag);b=plate.pop(8000000+ix)
        assert a[2:6]==b[2:6] and sorted(a[2:6])==sorted(coord)
        assert b[6:]==(sections[0][1],'-noeas','-drillingNL')
        i,j,k,l=(nodes[m]for m in a[2:6])
        axis=int(abs(j[1]-i[1])>1e-8)
        keys=[name for name,lo,hi,bot,top in bycut[axis,round(i[1-axis],5)]
              if lo-1e-6<=min(i[axis],j[axis]) and max(i[axis],j[axis])<=hi+1e-6 and bot-1e-6<=i[2]<k[2]<=top+1e-6]
        assert len(keys)==1,(i,j,k,l,axis,list(bycut)[:4],a[:6])
        key=keys[0];wall=designs[key];seen.add(key)
        assert wall['plate_mm']==36 and wall['net_mm']==564 and wall['thickness_mm']==600
        n=a[6];th=a[8:8+n];w=a[9+n:9+2*n];tags=a[10+2*n:10+3*n]
        assert a[7]=='-thick' and a[8+n]=='-width' and a[9+2*n]=='-mat'
        assert len(set(th))==1 and math.isclose(th[0]+.036,.6)
        assert math.isclose(sum(w),math.dist(i,j),abs_tol=1e-7) and a[-2]=='-ThickMod'
        modifiers.add(a[-1]);area+=sum(w)*(k[2]-i[2])
        for m in tags:
            horizontal,vertical=mat[m]
            errs.append(abs(horizontal*.564-wall['horizontal_ratio']*.6))
            errs.append(min(abs(vertical*.564-wall[k]*.6)for k in ('web_ratio','end_ratio') if wall[k] is not None))
        fibers+=n
    assert not rc and not plate and seen==set(designs) and len(modifiers)==1
    assert max(errs)<1e-9,(r['layout'],max(errs))
    return dict(layout=r['layout'],run=r['run'],model_sha256=r['model_sha256'],direct_sha256=sha(f),design_sha256=sha(d.parent.parent/'Reinforcement_Design.json'),
                targets_sha256=sha(d/'Wall_Coupling_Targets.json'),pairs=3200,piers=len(seen),hinges=len(targets['hinges']),strips=fibers,
                max_bar_area_error_m=max(errs),web_area_m2=area,net_RC_mm=564,steel_mm=36,thickmod=modifiers.pop(),
                steel_E_GPa=200,steel_fy_MPa=345,outrigger_floors=' '.join(map(str,inp['storeys'])),
                device_floors=' '.join(map(str,sorted({v['storey'] for v in inp['devices']}))),devices=len(inp['devices']),
                assumption='Shared corner nodes. No independent interface slip.')
if __name__=='__main__':
    result=[]
    for r in rows(Path(sys.argv[1])):
        result.append(verify(r))
        if len(result)%7==0:print(len(result),flush=True)
    save(Path(sys.argv[2])/'PanelAudit.csv',result)
    print(len(result),result[0])
