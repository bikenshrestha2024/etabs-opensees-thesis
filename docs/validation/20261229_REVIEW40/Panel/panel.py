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
from components.model.wall_effective_stiffness import wall_stiffness_factor
import openseespy.opensees as op

revision=Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_38')
m5=args.outputs/'Depth650_4000/Cases/M5'
sources=[]
def digest(f):
    with f.open('rb')as stream:
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    sources.append(dict(file=f.as_posix(),sha256=sha))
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
def isolate(f):
    """Stream only mesh nodes and object 625 from the frozen M5 export."""
    with f.open(encoding='utf8') as stream:
        assert stream.readline().startswith('{')
        cfgsha=json.loads('{'+stream.readline().strip()[:-1]+'}')['config_sha256']
        assert '"nodes"' in stream.readline()
        lines=[]
        for l in stream:
            if l.startswith('  },'):break
            lines.append(l)
        coords=json.loads('{'+''.join(lines)+'}')
        while not (l:=stream.readline()).startswith('  "shells":'):assert l
        items=[]
        for l in stream:
            if l.startswith('  ]'):break
            if l.startswith('    {'):lines=[]
            lines.append(l)
            if l.startswith('    }'):
                q=json.loads(''.join(lines).rstrip(',\r\n'))
                if q['category']=='SHEAR WALL' and str(q['object'])=='625':
                    pts=[coords[str(i)]for i in q['nodes']]
                    assert all(abs(x-12)<1e-6 and 6-1e-6<=y<=12+1e-6 and min(abs(z-4),abs(z-8))<1e-6 for x,y,z in pts)
                    items.append((q,pts))
    assert len(items)==8
    mat=items[0][0]['properties']
    assert all(row['properties']==mat for row,_ in items)
    assert math.isclose(sum(r['area']for r,_ in items),24)
    ys=sorted(set(round(y,6)for _,pts in items for x,y,z in pts))
    assert ys==[6,7.2,7.5,8.4,9,9.6,10.5,10.8,12]
    skew=max(abs(y-round(y,6))for _,pts in items for x,y,z in pts)
    assert skew<3e-9
    return mat,ys,cfgsha

run,=[r for r in rows(revision/'CriticalPier.csv')if (r['layout'],r['earthquake'],r['direction'])==('M5','Gorkha','XY')]
assert run['cut']=='Y12_Z4-8_X6-12@4'
audit,=[r for r in rows(revision/'PanelAudit.csv')if r['run']==run['run']]
file=m5/'OpenSees_Complete_Model_Data_V118.json'
cfg=m5/'OpenSees_Complete_Model_Config_V118.json'
assert digest(file)==audit['model_sha256']
mat,ys,cfghash=isolate(file)
assert digest(cfg)==cfghash
held=args.outputs/'Study39/U55/Inputs/M5'/cfg.name
digest(held)
trial=json.loads(held.read_bytes())['core_trial']
assert trial['plate_by_object_mm']['625']==55 and trial['plate_schedule_mm']==[55]*25
basis=json.loads(cfg.read_bytes())['wall_flexural_stiffness_basis']
factors=[(.25,'Low sensitivity'),(.35,'Intermediate sensitivity'),
         (wall_stiffness_factor(basis,'ULS'),'Project ULS'),
         (wall_stiffness_factor(basis,'SLS'),'Project SLS stiffness only'),
         (1.,'Gross concrete sensitivity')]
assert [v for v,_ in factors]==[.25,.35,.5,.7,1.]
for f in ('components/model/assembly.py','components/model/wall_effective_stiffness.py',
          'components/nonlinear_time_history/wall_steel_plates.py','components/nbc105/constants.py'):
    digest(Path(f))
Ec,nu,D=mat['E'],mat['nu'],mat['thickness']
assert mat['material']=='M45' and math.isclose(Ec,33541020,rel_tol=1e-12)
assert (nu,D,mat[web.PROPERTY],web.E,web.POISSON,web.FY)==(.2,.6,.036,2e8,.3,345)
V=abs(float(run['total_kN']))
assert math.isclose(V,32558.54144705252)
B,H=6.,4.
limit=.62*math.sqrt(45)
def calc(t,f):
    # Physically distinct leaves, kN and m. Independent of OpenSees section calculations.
    S=2e8/(2*1.3)*t
    C=f*33541020/(2*1.2)*(D-t)
    return S,C,S/(S+C),B*(S+C)/H

def patch(t,f,xs,zs,sign):
    """Uniform top shear. Restrain X and Z translations. Leave the drilling rotation free."""
    op.wipe()
    op.model('basic','-ndm',3,'-ndf',6)
    Ebar,dbar=web.net_concrete(Ec,D,t)
    assert math.isclose(Ebar*dbar,Ec*(D-t)) and math.isclose(Ebar*dbar**3,Ec*(D**3-t**3))
    op.section('ElasticMembranePlateSection',1,f*Ebar,nu,dbar,0.)
    def node(i,j):return 1+i+20*j
    for j,z in enumerate(zs):
        for i,x in enumerate(xs):
            op.node(node(i,j),12,x,z)
            op.fix(node(i,j),1,int(j==0),1,0,1,1)
    shells=[]
    tags={}
    for j in range(len(zs)-1):
        for i in range(len(xs)-1):
            k=len(shells)
            tags[k]=[k+1]
            props={**mat,web.PROPERTY:t}
            shells.append(dict(properties=props))
            op.element('ShellMITC4',k+1,node(i,j),node(i+1,j),node(i+1,j+1),node(i,j+1),1)
    steel=web.place_elastic(op,shells,tags)
    assert len(steel)==len(tags) and all(op.eleNodes(k+1)==op.eleNodes(steel[k][0])for k in tags)
    n=len(zs)-1
    op.timeSeries('Linear',1)
    op.pattern('Plain',1,1)
    for i in range(len(xs)):
        L=(xs[min(i+1,len(xs)-1)]-xs[max(0,i-1)])/2
        op.load(node(i,n),0.,sign*V*L/B,0.,0.,0.,0.)
    op.constraints('Plain')
    op.numberer('Plain')
    op.system('BandGeneral')
    op.algorithm('Linear')
    op.integrator('LoadControl',1)
    op.analysis('Static')
    assert op.analyze(1)==0
    S,C,share,K=calc(t,f)
    target_u=sign*V/K
    assert math.isclose(web.elastic_share(props,f)['V'],S/C)
    err=max(abs(op.nodeDisp(node(i,j),2)-target_u*(z-4)/H)/abs(target_u)
            for j,z in enumerate(zs)for i in range(len(xs)))
    op.reactions()
    reaction=sum(op.nodeReaction(node(i,0),2) for i in range(len(xs)))
    err=max(err,abs(reaction+sign*V)/V)
    forces=[]
    stresses=[]
    for group,frac,net in [(steel,share,t),(tags,1-share,D-t)]:
        top=bottom=0.
        samples=[]
        for ix,(tag,)in group.items():
            force=op.eleForce(tag)
            stress=op.eleResponse(tag,'stresses')
            assert len(force)==24 and len(stress)==32
            # ShellMITC4 returns in-plane shears as stress resultants in kN/m.
            samples.extend(q/(net*1000)for q in stress[2::8])
            j=ix//(len(xs)-1)
            if j==n-1:top+=force[13]+force[19]
            if j==0:bottom+=force[1]+force[7]
        hand_tau=sign*V*frac/(B*net*1000)
        err=max(err,abs(top/(sign*V*frac)-1),abs(bottom/(sign*V*frac)+1),
                max(abs(q/hand_tau-1)for q in samples))
        forces.append(top)
        stresses.append(sum(samples)/len(samples))
    err=max(err,abs((sum(forces)-sign*V)/V))
    assert err<1e-9,err
    disp=op.nodeDisp(node(0,n),2)
    return dict(plate_mm=round(1000*t),modifier=f,strips=len(xs)-1,bands=n,
            direction=sign,shear_kN=sign*V,reaction_kN=reaction,
            steel_kN=forces[0],RC_kN=forces[1],steel_hand_kN=sign*V*share,RC_hand_kN=sign*V*(1-share),
            steel_fraction=forces[0]/(sign*V),hand_fraction=share,top_mm=disp*1000,top_hand_mm=target_u*1000,
            steel_MPa=stresses[0],steel_hand_MPa=sign*V*share/(B*t*1000),
            RC_MPa=stresses[1],RC_hand_MPa=sign*V*(1-share)/(B*(D-t)*1000),
            worst_relative_error=err,engine=op.version())

results=[]
summary=[]
criteria=[]
try:
    for t in (.036,.055):
        ref=.8*B*(D-t)*1000*limit
        required=1-ref/V
        S,C,_,_=calc(t,1.)
        max_f=S*(1-required)/(C*required)
        assert math.isclose(calc(t,max_f)[2],required)
        criteria.append(dict(plate_mm=round(1000*t),net_mm=round(1000*(D-t)),old_peak_kN=V,
                ref_kN=ref,share_needed=required,modifier_at_ref=max_f,
                sampled_P36_share_min=run['min90'],sampled_P36_share_max=run['max90'],
                peak_P36_abs_share_bound=run['plate_fraction_max'],P36_peak_time=run['peak_record_s']))
        for f,label in factors:
            for x,z in [([6.,12.],[4.,8.]),(ys,[4.,8.]),(ys,[4.,6.5,8.])]:
                for sign in (1,-1):
                    r=patch(t,f,x,z,sign)
                    results.append(r)
                    if (len(x),len(z),sign)==(9,2,1):
                        summary.append(dict(plate_mm=r['plate_mm'],case=label,modifier=f,steel_fraction=r['steel_fraction'],
                            RC_kN=r['RC_kN'],steel_kN=r['steel_kN'],top_mm=r['top_mm'],
                            steel_MPa=r['steel_MPa'],RC_mean_MPa=r['RC_MPa'],
                            RC_08_MPa=r['RC_MPa']/.8,RC_reference_ratio=r['RC_kN']/ref,
                            scope='Isolated pure shear at old total. No building capacity decision.'))
finally:op.wipe()
assert len(results)==60 and len(summary)==10
if not args.verify:args.dest.mkdir(exist_ok=False,parents=True)
for name,items in [('Results',results),('Summary',summary),('Threshold',criteria),('Inputs',sources)]:
    csv_out(name,items)
print('Max relative error',max(r['worst_relative_error']for r in results))
for r in summary: print(*[round(r[k],6)for k in ('plate_mm','modifier','steel_fraction','RC_kN','steel_kN','steel_MPa','RC_mean_MPa','RC_08_MPa','RC_reference_ratio')])
print(criteria)
