"""Build and independently verify the U700 workbook using only sibling trial files."""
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
reg={k:r['model_sha256'] for k,r in indexed(read('Frame/Public/U700Gravity')).items()}
assert hashlib.sha256('|'.join(reg[k] for k in models).encode()).hexdigest()=='fa190b95cc41b2c411aa662fb4a6c35c57395683d7edfe61113c3c7196f4c409'
weights=indexed(read('Build/Weights','model_sha256'))
jobs=read('Build/Jobs','model_sha256')
periods=read('Build/Periods',optional=True)
spec=read('Build/Spectrum','model_sha256',True)
geom=indexed(read('Ends/Layouts','trial_identity'))
fresh=read('Ends/FreshStatus','model',True)
frame=read('Frame/U700All/Trials',optional=True)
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
trialRoot='Frame/U700All'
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
    H=read(f'Plate/U700_{m}_Headers','sha',True)
    P=read(f'Plate/U700_{m}_Piers','sha',True)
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
bounds=read('Plate/U700_CommonBoundaries','sha',True)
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
        assert r['width_mm']==700 and r['depth_mm']==1000 and r['fck_MPa']==45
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
tension=read(trialRoot+'/Uniform/Tension',optional=True) if frame else []
search=read(trialRoot+'/Uniform/ColumnSearch',optional=True) if frame else []
first=read(trialRoot+'/Uniform/FirstClear',optional=True) if frame else []
assert all(a['frame_only_clear']=='True' and sum(int(a[k])for k in ('B_fail','C_fail','J_fail'))==0 for a in first)
data=dict(first=first,weights=weights,cages=cages,flags=flags,search=search,tension=tension, jobs=jobs, periods=periods, spec=spec, geom=geom, fresh=fresh, frame=frame, plate=plate,bounds=bounds,models=models)
print('Loaded U700 stages',sum(j['status']=='DONE'for j in jobs),'/91, periods',len(periods),'/28, MRSM',len(spec),'/84, frame rows',len(frame),', wall layouts',len(plate),', brace layouts',len(fresh),flush=True)
subprocess.run([base/'node/bin/node.exe','make.mjs'],input=json.dumps(data).encode(),check=True)
cfg=json.load(open('meta.json',encoding='utf8'))
book=Path('Working.xlsx')
out=Path('Trial700.xlsx')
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
    for i,r in enumerate(cages,10):
        for j,val in enumerate(r,66):check(cells['Cages',chr(j)+str(i)],val)
    for i,r in enumerate(flags,32):check(cells['Transfer','H'+str(i)],r[4]-r[5])
    for i,r in enumerate(first,34):
        check(cells['Frame','F'+str(i)],r['max_B'])
        check(cells['Frame','G'+str(i)],r['max_C'])
    for i,r in enumerate(spec,10):
        check(cells['Spectrum',f'K{i}'],r['corrected_CQC_pct'],1e-8)
for name,sha in manifest.items():assert hashlib.sha256((Path('..')/f'{name}.csv').read_bytes()).hexdigest()==sha,name
os.replace(book,out)
print('Verified U700 workbook',len(tabs),'sheets',len(formulas),'formula caches',out.stat().st_size,'bytes')
