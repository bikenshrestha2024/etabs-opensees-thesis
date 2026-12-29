"""Isolated shear patch only. Run from the repository root. No solver or queue files are updated."""
import argparse, csv, hashlib, io, json, math, os, sys
from pathlib import Path
if not __debug__:
    raise RuntimeError('Enable assertions')
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
elif hasattr(os,'nice'):
    os.nice(15)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("dest",type=Path)
parser.add_argument("--outputs",type=Path,default=Path('../outputs'))
parser.add_argument("--verify",action='store_true')
args=parser.parse_args()
sys.path.insert(0,str(Path.cwd()))
from components.nonlinear_time_history import wall_steel_plates as web
import ast
import openseespy.opensees as op

revision=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_38')
m5=args.outputs/'Depth650_4000/Cases/M5'
sources=[]
def digest(f):
    with f.open('rb')as stream:
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    sources.append(dict(file=f.as_posix().removeprefix(Path.cwd().as_posix()+'/'),sha256=sha))
    return sha
def rows(f):
    digest(f)
    with f.open(encoding='utf-8-sig')as stream:
        return list(csv.DictReader(stream))
def csv_out(name,items):
    path=args.dest/(name+'.csv')
    buf=io.StringIO()
    w=csv.DictWriter(buf,list(items[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(items)
    data=buf.getvalue()
    if args.verify:
        assert data==path.read_text(encoding='utf8'),path
    else:
        with path.open('x',encoding='utf8',newline='')as f:f.write(data)

read=lambda path:json.loads(path.read_bytes())
r,=[r for r in rows(revision/'PanelAudit.csv') if r['run'].startswith('M5_Gorkha_XY')]
run,=[x for x in rows(revision/'CriticalPier.csv') if x['run']==r['run']]
V=abs(float(run['total_kN']))
d=m5/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC/XY'
f=d/'Direct_OpenSeesPy_Model.py'
g=d.parent.parent/'Reinforcement_Design.json'
assert r['direct_sha256']==digest(f) and r['design_sha256']==digest(g)
assert r['targets_sha256']==digest(d/'Wall_Coupling_Targets.json')
design,=[x for x in read(g)['walls']if x['pier']==run['cut'].split('@')[0]]
target=read(d/'Wall_Coupling_Targets.json')['walls']
nodes={}
for l in f.open():
 if l.startswith('ops.node('):
    i,*v=l[9:].split(','); nodes[int(i)]=tuple(float(z.strip().rstrip(')'))for z in v[:3])
wall=[(j,k,n)for j,k,n in target if all(abs(x-12)<1e-6 and 6-1e-6<=y<=12+1e-6 and min(abs(z-4),abs(z-8))<1e-6 for x,y,z in (nodes[i]for i in n))]
assert len(wall)==8
tags={k for j,k,n in wall}|{8000000+j for j,k,n in wall}

def select(starts,tags):
 out={}
 with f.open(encoding='utf8') as stream:
  for line in stream:
   if line.startswith(starts) and int(line.split(',')[1]) in tags:
    q=ast.literal_eval(line[line.index('('):].strip())
    assert q[1] not in out
    out[q[1]]=q
 assert set(out)==tags
 return out
elem=select(("ops.element('E_SFI_MVLEM_3D',","ops.element('ASDShellQ4',"),tags)
fsam=select("ops.nDMaterial('FSAM',",{a for j,k,n in wall for a in elem[k][20:25]})
uni=select('ops.uniaxialMaterial(',{a for q in fsam.values() for a in q[3:6]})

ij={j:elem[k][2:6] for j,k,n in wall}
points=sorted({i for n in ij.values() for i in n})
top=[i for i in points if nodes[i][2]>6]
bot=[i for i in points if nodes[i][2]<6]
assert len(points)==18 and len(top)==len(bot)==9
assert run['cut']=='Y12_Z4-8_X6-12@4' and design['plate_mm']==36 and design['fck_MPa']==45
assert web.E==2e8 and web.FY==345 and web.POISSON==.3
steel=select(("ops.nDMaterial('J2Plasticity',","ops.nDMaterial('PlateFiber',","ops.section('LayeredShell',"),{8000001,8000002,8001360})
assert steel[8000001]==('J2Plasticity',8000001,web.E/3/(1-2*web.POISSON),web.E/2/(1+web.POISSON),345000.,345000.,0.,0.)
assert steel[8000002]==('PlateFiber',8000002,8000001)
assert steel[8001360]==('LayeredShell',8001360,3,8000002,.036)
assert all(math.isclose(q[6]*.564,design['horizontal_ratio']*.600) and any(math.isclose(q[7]*.564,design[a]*.600) for a in ('web_ratio','end_ratio'))for q in fsam.values())
length={}
for j,k,n in wall:
    q=elem[k]
    assert ij[j]==(n[0],n[1],n[3],n[2])
    assert q[6:13]==(5,'-thick',.564,.564,.564,.564,.564)
    assert q[25:]==('-Density',0.,*web.nonlinear_concrete(.600,.036)[1])
    assert elem[8000000+j]==('ASDShellQ4',8000000+j,*ij[j],8001360,'-noeas','-drillingNL')
    length[j]=sum(q[14:19])
assert math.isclose(sum(length.values()),6,abs_tol=1e-8)
digest(Path(web.__file__))

def build(t,free=False):
    op.wipe()
    op.model('basic','-ndm',3,'-ndf',6)
    for i in points:
        op.node(i,*nodes[i])
        op.fix(i,1,int(i in bot),int(i in bot or not free),1,1,1)

    net,opts=web.nonlinear_concrete(.600,t)
    for a in uni.values(): op.uniaxialMaterial(*a)
    for a in fsam.values():
        if t==.036:
            op.nDMaterial(*a)
        else:
            op.nDMaterial(*a[:6],a[6]*.564/net,a[7]*.564/net,*a[8:])
    for j,k,n in wall:
        a=elem[k]
        op.element(*a[:8],*([net]*5),*a[13:27],*opts)
    ps=web.place(op,ij,{j:t for j in ij})
    assert set(op.getEleTags())==tags
    op.timeSeries('Linear',1)
    op.pattern('Plain',1,1)
    for i in top:op.sp(i,2,1.)
    op.constraints('Transformation')
    op.numberer('RCM')
    op.system('UmfPack')
    op.test('NormUnbalance',1e-6,50)
    op.algorithm('Newton')
    op.integrator("LoadControl",.00002)
    op.analysis('Static')
    return ps


def force(e):
    a=op.eleForce(e)
    assert len(a)==24 and abs(a[1]+a[7]+a[13]+a[19])<1e-5
    return -(a[1]+a[7])

def field(j,e):
    v=op.eleResponse(e,'stresses')
    assert len(v)==32
    return length[j]*sum(v[2::8])/4

def point(ps,free,du):
    assert all(abs(op.nodeDisp(i,2)-du)<1e-11 for i in top)
    vc=sum(force(k)for j,k,n in wall)
    vs=sum(force(e)for e in ps.values())
    membrane=sum(field(j,e)for j,e in ps.items())
    op.reactions()
    base=-sum(op.nodeReaction(i,2)for i in bot)
    err=max(abs(base-vc-vs),abs(base-sum(op.nodeReaction(i,2)for i in top)))
    axial=sum(op.nodeReaction(i,3)for i in top)
    vertical=max(abs(op.nodeReaction(i,3))for i in top) if free else 0.
    assert err<1e-4,(du,err)
    return dict(u_mm=du*1000,total_kN=base,RC_kN=vc,plate_nodal_kN=vs,plate_membrane_kN=membrane,top_Z_kN=axial),err,vertical

def rounded(x):
    return {key:round(v,8) if isinstance(v,float) else v for key,v in x.items()}

def run_path(t,free,count):
    ps=build(t,free)
    preset=dict(plate_mm=int(1000*t),top_Z='free' if free else 'restrained',step_mm=4/count)
    branch=[('positive',0,count)]
    if not free:branch.extend([('reverse',count,-count),('reload',-count,count)])
    prev={key:0. for key in ('u_mm','total_kN','RC_kN','plate_nodal_kN','plate_membrane_kN','top_Z_kN')}
    for name,a,b in branch:
        si=1 if b>a else -1
        op.integrator('LoadControl',.004*si/count)
        target=si*V
        maxerr=0
        maxZ=0
        lastZ=0
        post=0
        crossing=None
        for i in range(a+si,b+si,si):
            if op.analyze(1):raise RuntimeError((t,name,i))
            x,err,z=point(ps,free,.004*i/count)
            maxerr=max(maxerr,err)
            maxZ=max(maxZ,z)
            post+=int(z>1e-4)
            if si*prev['total_kN']<V<=si*x['total_kN'] and crossing is None:
                assert max(lastZ,z)<1e-4,(i,lastZ,z)
                frac=(target-prev['total_kN'])/(x['total_kN']-prev['total_kN'])
                y={key:prev[key]+frac*(v-prev[key])for key,v in x.items()}
                mc=.8*6*(.6-t)*1000*.62*math.sqrt(design['fck_MPa'])
                assert abs(y['RC_kN']+y['plate_nodal_kN']-target)<1e-4
                assert abs(y['plate_membrane_kN']/(6*t*1000))<web.FY/math.sqrt(3)
                crossing=rounded(dict(**preset,path=name,from_kN=prev['total_kN'],to_kN=x['total_kN'],**y,
                    plate_nodal_pct=100*y['plate_nodal_kN']/target,
                    membrane_avg_MPa=y['plate_membrane_kN']/(6*t*1000),
                    RC_ref_kN=mc,RC_reference_ratio=abs(y['RC_kN'])/mc))
            if count==200 and i%10==0:curve.append(rounded(dict(**preset,path=name,**x)))
            lastZ=z
            prev=x
        assert crossing
        crossing.update(steps=abs(a-b),max_Y_error_kN=float('%.4g'%maxerr),freeZ_postcommit_steps_gt_0p0001=post,max_freeZ_postcommit_kN=float('%.6g'%maxZ))
        print(crossing['plate_mm'],free,name,count,crossing['plate_nodal_pct'],crossing['RC_reference_ratio'],maxerr,flush=True)
        matched.append(crossing)
    op.wipe()

curve,matched=[],[]
for free in (True,False):
    for t in (.036,.055):
        run_path(t,free,200)
        run_path(t,free,100)
assert len(matched)==16
if not args.verify:args.dest.mkdir(parents=True,exist_ok=True)
csv_out('Matched',matched)
csv_out('Path',curve)
csv_out('Sources',sources)
