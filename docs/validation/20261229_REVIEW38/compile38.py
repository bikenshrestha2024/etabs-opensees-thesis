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
sys.path.insert(0,str(Path.cwd()))
from components.ui.member_checks import _wall_display
prev=rev/'REVIEW_37'
dest=h/'Office/Release'
def emit(k,v):save(dest/(k+'.csv'),v)
def load(k):return rows(h/(k+'.csv'))
def old(k):return rows(prev/(k+'.csv'))
runs=load('P36/Windows')
assert len({r['run']for r in runs})==42
assert len({(r['layout'],r['direction'],r['earthquake'])for r in runs})==42
assert all(r['direction'] in ('XY','YX')and r['earthquake']in ('Gorkha','Chi-Chi','Loma Prieta')for r in runs)
group=collections.defaultdict(list)
for a in load('Wall/PeakLedger'):
    L={'X6-12':6,'X10-14':4,'X16-18':2,'X6-8':2}[a['cut'].split('_')[-1].split('@')[0]]
    T=abs(float(a['total_kN']))
    D=1.3*T
    cap=lambda t,fy:.90*.60*fy*t*L
    a.update(width_m=L,project_kN=D,dc36=D/cap(36,345),old_dc55=D/cap(55,345),old_dc55_335=D/cap(55,335))
    group[a['run']].append(a)
assert len(group)==42
governing={k:max(a,key=lambda x:x['dc36'])for k,a in group.items()}
assert sum(i['dc36']>1 for a in group.values()for i in a)==1
assert all(len(a)==375 for a in group.values())
emit('Governing',list(governing.values()))
fresh={r['run']for r in load('Extra')}
checks=old('ReviewChecks')
base=len(checks)
for r in load('P36/MethodChecks'):
    if r['run']not in fresh:continue
    v=_wall_display(r)
    if v['key']=='wall_shear_pier':
        g=governing[v['run']]
        assert g['basis']=='Simultaneous recorder'
        v['remark']=f"At peak, signed kN on {g['cut']} total {float(g['total_kN']):.2f}, plate {float(g['plate_kN']):.2f}, RC {float(g['rc_kN']):.2f}, link {float(g['link_kN']):.2f}. " +v['remark']
    checks.append(v)
assert len(checks)==1884
assert len({tuple(r[k] for k in 'layout method member check run key object storey'.split())for r in checks})==len(checks)
for a in (i for i in checks if i['key']=='wall_shear_pier'):
    assert math.isclose(governing[a['run']]['dc36'],float(a['ratio']),rel_tol=.00001)
assert sum(x['status']=='OVER'for x in checks)==1
emit('ReviewChecks',checks)
sizing=old('Sizing')
for i,r in enumerate(sizing):
    if i<base:
        r['source']=r['source'].replace('REVIEW_37/ReviewChecks','REVIEW_38/ReviewChecks')
    elif '/'not in r['source']and '.csv'in r['source']:r['source']='REVIEW_37/'+r['source']
for j,r in enumerate(checks[base:],base+2):
    sizing.append(dict(model='P36',layout=r['layout'],method=r['method'],member=r['member'],check=r['check'],status=r['status'],ratio=r['ratio'],location=f"Chi-Chi YX part 1 floor {r['storey']} {r['object']}",source=f"REVIEW_38/ReviewChecks.csv #{j}",action=r['role']+' | '+r['remark'],model_sha256=r['model_sha256']))
ifc=old('IFC')
for o in ifc:
    f=p/'Cases/REPORTS/AssignmentIFC'/o['file']
    assert sha(f)==o['sha256']
    if o['profile']=='TrialF':
        raw=f.read_text()
        ids={r['IFC_reference']for r in old('ReceiverOptions')if r['layout']==o['layout']}
        assert len(ids)==40 and all(raw.count(i)==1 for i in ids)
emit('IFC',ifc)
emit('Receivers',old('ReceiverOptions'))
extra=[]
def hold(profile,layout,method,member,check,location,file,note):
    oid,=[r for r in ifc if r['profile']==profile and r['layout']==layout]
    extra.append(dict(model=profile,layout=layout,method=method,member=member,check=check,status='HOLD',ratio='',location=location,source='REVIEW_38/'+file+'.csv',action=note,model_sha256=oid['model_sha256']))
for j in range(7):
    m=f'M{j}'
    a=max([r for r in governing.values()if r['layout']==m],key=lambda r:r['dc36'])
    hold('P36',m,'NLTHA','Shear wall','Transfer and load sharing',a['earthquake']+' '+a['direction']+' '+a['cut'],'Governing',f"P36 whole-cut D/C {a['dc36']:.6f}. A 55 mm sensitivity cannot establish the new response.")
    hold('P36',m,'NLTHA','Steel plate','H6 applicability','All piers','CriticalPier','Prove restraint, anchors and boundary load path. Zero additional RC strength in H6 web check.')
    hold('P36',m,'NLTHA','Coupling beam','End force interaction','All headers','Headers','Need concurrent N, V, M and T, anchorage and cage fit.')
    hold('TrialF',m,'ESM','Beam','Congested receiver sensitivity','Storey 13','Receivers','Alternative sizes are held. IFC retains the parent geometry.')
    if j in (1,3,4,5,6):
        hold('TrialF',m,'ESM','Brace','Apex and gusset force transfer','Active CHS','BraceOptions','20 mm reference. 22 mm raises both receiver stresses above unity at fixed forces.')
    if j in (2,4,6):
        hold('P36',m,'NLTHA','FVD','Device qualification','Installed pairs','FVD','Check stroke, force, power, heat and support stiffness against qualification tests.')
emit('Sizing',sizing+extra)
emit('Holds',extra)
emit('PanelAudit',load('Base/PanelAudit')+load('Extra/PanelAudit'))
for n,f in dict(CriticalPier='Wall/CriticalPier',HighDemand='Wall/HighDemand',Coverage='Wall/Coverage',Headers='Coupling/Intervals42',HeaderMethods='Coupling/ByMethod',HeaderBands='Coupling/Bands',HeaderLinks='Coupling/Links',BraceOptions='Braces/Tables42/Options',Braces='Braces/Tables42/Summary',FVD='Devices/Pair/Summary',DeviceOptions='Devices/Pair/ForceBalance',Matches='Devices/Pair/Pairs',BeamWindows='P36/BeamWindows').items():emit(n,load(f))
ref=[]
for i in [36,55]:
    for grade in [345,335]:
        for L in [2,4,6]:
            r=max([r for v in group.values()for r in v if r['width_m']==L],key=lambda r:abs(float(r['total_kN'])))
            T=abs(float(r['total_kN']))
            strength=.6*grade*L*i
            RC=.8*L*(600-i)*.62*math.sqrt(45)
            ref.append(dict(thickness_mm=i,Fy_assumed_MPa=grade,L_m=L,layout=r['layout'],event=r['earthquake'],direction=r['direction'],cut=r['cut'],P36_kN=T,nominal_plate_kN=strength,phiVn_kN=.9*strength,factored_kN=T*1.3,old_dc=T*1.3/(.9*strength),net_RC_reference_kN=RC,share_needed=max(0,1-RC/T),scope='Old actions. Conditional web yield benchmark only.'))
emit('Thickness',ref)
print(len(sizing+extra),collections.Counter((r['role'],r['status'])for r in checks if r['method']=='NLTHA'))
print([(r['layout'],r['cut'],r['dc36'])for r in governing.values()if r['run']in fresh])
