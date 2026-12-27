"""Build and independently verify the U800 workbook using only sibling trial files."""
import csv, json, math, subprocess, sys, os, zipfile, hashlib, re
from pathlib import Path
from xml.etree import ElementTree as ET

assert __debug__
os.chdir(Path(__file__).resolve().parent)
os.environ["PYTHONUTF8"]="1"
base=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
guide=Path.home()/'.codex/plugins/cache/openai-primary-runtime/spreadsheets/26.1130.10127/skills/spreadsheets/container_tools'
models=['M'+str(i) for i in range(7)]
manifest={}
def read(name, sha=None, optional=False):
    p=Path('..')/f'{name}.csv'
    if optional and not p.is_file():return []
    data=p.read_bytes()
    manifest[name]=hashlib.sha256(data).hexdigest()
    rows=list(csv.DictReader(data.decode('utf-8-sig').splitlines()))
    for row in rows:
        if sha: assert row[sha]==reg[row['layout']],(name,row['layout'])
        assert None not in row and None not in row.values(),name
    return rows
def indexed(rows):
    assert len(rows)==7 and set(r['layout'] for r in rows)==set(models)
    return {r['layout']:r for r in rows}
def check(a,b,abs_tol=1e-6):
    assert math.isclose(float(a),float(b),abs_tol=abs_tol,rel_tol=1e-10),(a,b)
reg={k:r['model_sha256'] for k,r in indexed(read('Frame/Public/U800Gravity')).items()}
assert hashlib.sha256('|'.join(reg[k] for k in models).encode()).hexdigest()=='d7c45a0468f855b1c0a7f3acf5b6360deab836149ddbb386cce9ade9e1e50571'
weights=indexed(read('Build/Weights','model_sha256'))
jobs=read('Build/Jobs','model_sha256')
periods=read('Build/Periods',optional=True)
spec=read('Build/Spectrum','model_sha256',True)
geom=indexed(read('Ends/Layouts','trial_identity'))
fresh=read('Ends/FreshStatus','model',True)
frame=read('Frame/U800All/Trials',optional=True)
assert len(jobs)==len({(j['layout'],j['stage'])for j in jobs})==91
if fresh:fresh=indexed(fresh)
assert len(periods)==len(set((r['layout'],r['state'],r['axis']) for r in periods))
assert len(spec)==len(set((r['layout'],r['state'],r['case']) for r in spec)) in (0,84)
for r in periods:
    assert r['layout'] in models and r['state'] in ('ULS','SLS') and r['axis'] in 'XY'
    check(r['cap_s'],1.25*float(r['empirical_s']))
    check(r['used_s'],min(float(r['cap_s']),float(r['rayleigh_s'])))
    assert r['ESM_eligible'] in ('True','False')
for r in spec:
    check(r['corrected_CQC_pct'],100*abs(1-float(r['corrected_support_CQC_kN'])/float(r['inertia_CQC_kN'])),1e-8)
plate={}
flags=[]
trialRoot='Frame/U800All'
sources=read(trialRoot+'/Sources','model_sha256',True)
if frame:
    s=indexed(sources)
    for m in models:
        assert int(s[m]['folders'])==49
        check(s[m]['gravity_kN'],weights[m]['model_D_03L_kN'])
if fresh and all(int(r['missing'])==0 for r in fresh.values()):
    en=read('Ends/FreshSources','model_sha256')
    assert len(en)==len(set((r['layout'],r['case']) for r in en))==343
for m in models:
    w=weights[m]
    for col,factor in [('full_D_L_kN',1),('capacity_D_halfL_kN',.5),('model_D_03L_kN',.3)]:
        check(w[col],float(w['dead_kN'])+factor*float(w['live_kN']))
    check(w['active_Table5_kN'],float(w['model_D_03L_kN'])-float(w['removed_at_base_kN']))
    check(w['residual_kN'],float(w['reactions_kN'])-float(w['full_D_L_kN']))
    assert sum(j['layout']==m for j in jobs)==13
    if spec:
        for st in ('ULS','SLS'):assert sum(r['layout']==m and r['state']==st for r in spec)==6
    H=read(f'Plate/U800_{m}_Headers','sha',True)
    P=read(f'Plate/U800_{m}_Piers','sha',True)
    if H and P:
        assert len(H)==len(set(r['beam'] for r in H))==100
        assert len(P)==len(set(r['pier'] for r in P))==225
        assert all(r['layout']==m for r in H+P)
        for b in H:
            if float(b['use'])>1: flags.append([m,b['beam'],int(b['face']),float(b['deg']),float(b['As_req']),float(b['As_prov']),b['case']])
        pmax=max(P,key=lambda r:float(r['full_pier_forced_interface_index']))
        hmax=max(H,key=lambda r:float(r['use']))
        check(hmax['use'],float(hmax['As_req'])/float(hmax['As_prov']))
        plate[m]=[hmax['beam'],float(hmax['As_req']),float(hmax['As_prov']),float(hmax['use']),
                  sum(float(r['use'])>1 for r in H),pmax['pier'],float(pmax['full_pier_forced_interface_index']),
                  max(float(r['steel_upper_local']) for r in P),max(float(r['gross_MPa']) for r in P),max(float(r['net_MPa']) for r in P)]
bounds=read('Plate/U800_CommonBoundaries','sha',True)
if bounds:
    assert len(plate)==7 and len(bounds)==len(set(r['pier'] for r in bounds))==225
    bounds=[sum(int(r['seats']) for r in bounds if r[k+'_trigger']=='True') for k in ('gross','net')]
if frame:
    assert all(j['status']=='DONE' for j in jobs if j['stage'].startswith('COMBINATIONS_'))
    assert len(frame)==len(set(r['trial'] for r in frame)) or len(frame)==len(set((r['trial'],r['share'])for r in frame))
cages=[]
raw=Path('..')/trialRoot/'Raw/Bars300.json'
if raw.exists() and frame and Path('../Build/JointBands.csv').exists():
    bs,cs,js=[read('Build/'+v)for v in ('BeamCages','ColumnCages','JointBands')]
    braw,craw,_=json.loads(raw.read_bytes())
    assert len(bs)==len(braw)==1786 and len(cs)==len(craw)==450 and len(js)==1100
    for b,r in zip(bs,braw):
        assert (b['beam'],b['zone'],b['case'])==(str(r['beam']),r['zone'],r['case'])
        assert r['width_mm']==800 and r['depth_mm']==1000 and r['fck_MPa']==45
        check(b['use'],r['use'])
        check(b['tau_MPa'],r['hoops']['stress_MPa'])
    for c,r in zip(cs,craw):
        assert (c['column'],c['case'])==(str(r['column']),r['case'])
        check(c['use'],r['use'])
    for f in range(1,26):
        bf,cf,jf=[[r for r in group if int(r['floor'])==f]for group in [bs,cs,js]]
        cages.append([f,len(bf),sum(bool(r['reason'])for r in bf),max(float(r['tau_MPa']) for r in bf),
                      min(min(float(r[k+'_margin_mm'])for k in ('top','bottom')) for r in bf),
                      len(cf),sum(bool(r['reason']) for r in cf),max(float(r['use'])for r in cf),
                      len(jf),sum(float(r['nominal_min_mm'])<0 for r in jf),max(float(r['Y_shift_trial_mm'])for r in jf)])
    baseline=next(r for r in frame if r['trial']=='Bars300')
    check(sum(r[2]for r in cages),baseline['failed_B'])
    check(sum(r[6]for r in cages),baseline['failed_C'])
critical=read('Plate/Critical')
returns=read('Plate/Returns')
header=read('Plate/Headers')
jamb=read('Plate/Jambs')
assert [len(critical),len(returns),len(header),len(jamb)]==[12,54,100,200]
member=[]
for cat in ('Panels','Braces','PierSizing'):
    arr=read('Build/'+cat,'model_sha256',True)
    if cat=='PierSizing' and len(arr)<1575:
        print('Pending pier sizing table', len(arr))
        arr=[]
    for m in models:
        cases=[r for r in arr if r['layout']==m]
        needed={'Panels':350,'Braces':int(geom[m]['CHS']),'PierSizing':225}[cat]
        if arr:assert len(cases)==needed
        if cases:
            peaks=max(float(r['use'])for r in cases)
            bad=sum(bool(r['reason'])or float(r['use'])>1 for r in cases)
            member.append([m,cat,len(cases),peaks,bad,
               max(float(r['workpoint_use'])for r in cases) if cat=='Braces' else None])
        else:member.append([m,cat,0 if not needed else 'Pending','No CHS' if not needed else 'Pending',None,None])
slip=read('Build/Slip',optional=True)
if slip:
    assert len(slip)==5400
    for r in critical:
        group=[s for s in slip if r['width']==s['width_mm'] and r['path']==s['path'] and r['RC_assumed_MPa']==s['RC_MPa']]
        check(max(float(s['elastic_peak'])for s in group),r['index'])
        r['maxPlastic']=max(float(s['post_cap_mm'])for s in group)
        r['maxSlip']=max(float(s['required_slip_mm'])for s in group)
routes=read(trialRoot+'/Routes',optional=True)
monotone=read('Build/SlipOpenSees',optional=True)
if monotone:assert len(monotone)==48 and max(abs(float(r['error_mm']))for r in monotone)<1e-6
clos=read('Plate/Closures',optional=True)
if clos:assert bounds and len(clos)==bounds[1]
twolevel=read('Ends/TwoLevels',optional=True)
receivers=[]
if twolevel:
    assert len(twolevel)==256 and len(set((r['layout'],r['node'],r['spread'])for r in twolevel))==256
    for m in models[1:]:
        group=[r for r in twolevel if r['layout']==m and r['spread']=='variable']
        receivers.append([m,len(group),4*len(group),sum(int(r['slab_openings'])for r in group),
            *(max(float(r[k])for r in group)for k in ('required_fc_MPa','four_face_30','two_face_30','truss_chord_index','bare_posts_flexure'))])
balance=read('Frame/Balance/Result')
assert len(balance)==1 and balance[0]['status']=='HOLD'
bal=balance[0]
assert indexed(read('Frame/Balance/Sources','model_sha256'))==indexed(sources)
ends=read('Frame/Balance/BalancedEnds')
lanes=read('Frame/Balance/Lanes_Balanced')
cross=read('Frame/Balance/Crossings_Balanced')
check(len(ends),bal['changed'])
check(len(lanes),bal['joint_axis_faces'])
check(len(cross),bal['through_crossings'])
check(sum(t['clash_remains']=='True' for t in lanes),bal['geometric_clashes'])
check(sum(t['short_25']=='True' for t in lanes),bal['below_25'])
check(min(float(t['min_XY_mm'])for t in cross),bal['min_cross_mm'])
check(sum(float(t['min_XY_mm'])<0 for t in cross),bal['cross_conflicts'])
assert len(periods)==28 and len(spec)==84
corners=read('Frame/Balance/CornerFace')
def zone_key(r): return r['beam'],r['zone']
end_by_key={zone_key(r):r for r in ends}
assert set(map(zone_key,corners))==set(end_by_key) and len(corners)==len(end_by_key)==48
for c in corners:
    e=end_by_key[zone_key(c)]
    assert e['level']==c['floor'] and c['wall_axes']=='XY'
    check(c['tau_535_MPa'],e['new_tau'])
    check(c['Vcapacity_535_kN'],e['new_Vcapacity'])
    check(c['Vheld_kN'],max(float(c['Vcapacity_505_kN']),float(e['Vanalysis']),float(e['Vpull'])))
    check(c['tau_505_MPa'],(1.05*float(c['Vheld_kN'])+2*float(c['T_kNm']))*1000/(800*float(c['d_mm'])))
    assert (float(c['tau_505_MPa'])>4)==(c['over_4_MPa']=='True')
bad=[c for c in corners if c['over_4_MPa']=='True']
assert len(bad)==24 and len({c['beam']for c in bad})==12 and set(c['zone'] for c in bad)=={'START','END'}
assert indexed(read('Frame/Face/Sources','model_sha256'))==indexed(sources)
near=read('Frame/Face/Result')[0]
nearrows=read('Frame/Face/NearEnds')
nearby={zone_key(t):t for t in nearrows}
assert set(nearby)==set(end_by_key) and len(nearrows)==48
assert max(float(t['tau_MPa'])for t in nearrows)<=4
check(max(float(t['tau_MPa'])for t in nearrows),near['peak_tau'])
assert max(float(t[k])for t in nearrows for k in ('top_db','bottom_db'))==40
assert near['status']=='HOLD' and [int(near[k])for k in ('Bflags','Cflags','Jflags')]==[0]*3
nlanes=read('Frame/Face/Lanes_Near')
ncross=read('Frame/Face/Crossings_Near')
check(len(nlanes),near['joint_axis_faces'])
check(len(ncross),near['through_crossings'])
check(sum(t['clash_remains']=='True' for t in nlanes),near['geometric_clashes'])
check(sum(t['short_25']=='True' for t in nlanes),near['below_25'])
check(sum(float(t['min_XY_mm'])<0 for t in ncross),near['cross_conflicts'])
for c in corners:
    t=nearby[zone_key(c)]
    assert t['floor']==c['floor']
    t['before']=c['tau_505_MPa']
data=dict(near=near,nearrows=nearrows,corners=corners,balance=balance,ends=ends,receivers=receivers,routes=routes,monotone=monotone,clos=clos,member=member,critical=critical,returns=returns,header=header,jamb=jamb,weights=weights,cages=cages,flags=flags, jobs=jobs, periods=periods, spec=spec, geom=geom, fresh=fresh, frame=frame, plate=plate,bounds=bounds,models=models)
print('Loaded U800 stages',sum(j['status']=='DONE'for j in jobs),'/91, periods',len(periods),'/28, MRSM',len(spec),'/84, frame rows',len(frame),', wall layouts',len(plate),', brace layouts',len(fresh),flush=True)
subprocess.run([base/'node/bin/node.exe','make.mjs'],input=json.dumps(data).encode(),check=True)
cfg=json.load(open('meta.json',encoding='utf8'))
book=Path('Working.xlsx')
out=Path('Trial800.xlsx')
common=['--middle']
checks=[]
for t,end in cfg['last'].items():
    common+=['--print-output',t]
    checks+=['--title',f'{t}!B2:{end}2','--gutter',t+'!A']
for t in cfg['headers']:checks+=['--neutral-header',t]
for t in cfg['bodies']:checks+=['--result-body',t]
opts=[]
for a in cfg['links']:opts+=['--direct-link',a]
for code,args in [('set_default_font',common),('check_style',common+checks),('check_formulas',opts),('check_worksheet_order',[])]:
    x=subprocess.run([sys.executable,'-B','-c','import os,runpy,sys; os.fchmod=lambda fd,mode:None;sys.argv.pop(0);sys.path.insert(0,os.path.dirname(sys.argv[0]));runpy.run_path(sys.argv[0],run_name="__main__")',guide/(code+'.py'),book,*args],capture_output=True,text=True,encoding='utf-8')
    print(code,x.returncode,(x.stdout+x.stderr)[-1600:] if x.returncode else 'passed')
    if x.returncode:raise SystemExit(x.returncode)
with zipfile.ZipFile(book) as z: parts={f:z.read(f) for f in z.namelist()}
for ix,name in enumerate(cfg['last'],1):
    key=f'xl/worksheets/sheet{ix}.xml'
    xml=parts[key].decode('utf8')
    if name in cfg['long']:
        pane='<x:pane xSplit="2" ySplit="9" topLeftCell="C10" activePane="bottomRight" state="frozen"/>'
        xml=re.sub(r'<x:pane\b[^>]*/>', '', xml)
        xml=re.sub(r'(<x:sheetView\b[^>]*?)/>',r'\1></x:sheetView>',xml)
        xml=re.sub(r'(<x:sheetView\b[^>]*>)',r'\1'+pane,xml,count=1)
        assert pane in xml
        parts[key]=xml.encode('utf-8')
with zipfile.ZipFile(book,'w',zipfile.ZIP_DEFLATED) as z:
    for p,v in parts.items():z.writestr(p,v)
with zipfile.ZipFile(book) as z:
    assert z.testzip() is None
    strings=[''.join(e.itertext())for e in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    tabs=[c.attrib['name'] for c in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
    assert tabs==list(cfg['last'])
    cells={}
    formulas={}
    for i,name in enumerate(tabs,1):
        xml=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
        if name in cfg['long']: assert len(xml.findall('.//{*}pane'))==1
        for c in xml.findall('.//{*}c'):
            key=(name,c.get('r'))
            assert c.get('t')!='e',key
            value=c.findtext('{*}v')
            if c.get('t')=='s':value=strings[int(value)]
            if c.find('{*}f') is not None:
                assert value not in (None,''),key
                formulas[key]=c.findtext('{*}f')
            cells[key]=value
    for (tab,cell),f in formulas.items():
        val=cells[tab,cell]
        if tab=='Summary':
            other,ref=f.split('!')
            expected=cells[other.strip("'"),ref]
            if expected!=val:check(val,expected,1e-8)
    assert 'HOLD' in cells['Summary','B5']
    for i,m in enumerate(models,10):
        w=weights[m]
        check(cells['Gravity',f'E{i}'],w['full_D_L_kN'])
        check(cells['Gravity',f'G{i}'],w['residual_kN'],1e-7)
        check(cells['Gravity',f'J{i}'],w['active_Table5_kN'])
        check(cells['Summary',f'C{i}'],w['active_Table5_kN'])
        for axis,col,force in [('X','D','F'),('Y','E','G')]:
            a=next((x for x in periods if x['layout']==m and x['axis']==axis and x['state']=='ULS'),None)
            if a:check(cells['Summary',f'{col}{i}'],a['used_s']);check(cells['Summary',f'{force}{i}'],a['ESM_kN'])
            else:assert cells['Summary',f'{col}{i}']=='Pending'
        if m in plate:check(cells['Transfer',f'F{i}'],plate[m][3])
    for i,r in enumerate(receivers,35):
        for j,val in enumerate(r[1:],67):check(cells['Receivers',chr(j)+str(i)],val)
    for i,r in enumerate(cages,10):
        for j,val in enumerate(r,66):check(cells['Cages',chr(j)+str(i)],val)
    for i,r in enumerate(flags,32):check(cells['Transfer','H'+str(i)],r[4]-r[5])
    check(cells['Balance','F10'],bal['maxB'])
    check(cells['Balance','F16'],bal['min_cross_mm'])
    for i,c in enumerate(corners,10):
        check(cells['Wall face',f'M{i}'],c['tau_505_MPa'])
        check(cells['Wall face',f'N{i}'],float(c['tau_505_MPa'])-4)
    for i,r in enumerate(nearrows,20):
        check(cells['Revised ends',f'L{i}'],r['tau_MPa'])
        check(cells['Revised ends',f'M{i}'],4-float(r['tau_MPa']))
    for i,r in enumerate(ends,25):
        check(cells['Balance',f'I{i}'],r['new_tau'])
    for i,r in enumerate(critical,10):
        check(cells['Returns','G'+str(i)],r['index'])
    for i,r in enumerate(spec,10):
        check(cells['Spectrum',f'K{i}'],r['corrected_CQC_pct'],1e-8)
for name,sha in manifest.items():assert hashlib.sha256((Path('..')/f'{name}.csv').read_bytes()).hexdigest()==sha,name
os.replace(book,out)
print('Verified U800 workbook',len(tabs),'sheets',len(formulas),'formula caches',out.stat().st_size,'bytes')
