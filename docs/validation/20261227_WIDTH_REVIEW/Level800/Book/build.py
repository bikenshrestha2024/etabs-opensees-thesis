"""Build and independently verify the local beam-width workbook from the sibling CSV files.

On Windows use the bundled Python runtime below to run build.py. The Node
package directory is a local junction. Recreate it after copying this folder
with the following command in PowerShell from the Book directory.

New-Item -ItemType Junction -Path node_modules -Target "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
"""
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
family=Path.cwd().parent.name
assert family in ('Level750','Level800'), family
width=int(family[-3:])
study=Path('..')/f'U{width}'
assert study.is_dir(), study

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
weights=indexed(read('Build/Weights'))
reg={k:r['model_sha256'] for k,r in weights.items()}
ids=indexed(read('Ends/Identities','trial_identity'))
height=indexed(read('Ends/Summary'))
components=indexed(read('Build/Components','model_sha256'))
for m in models:
    assert int(ids[m]['width_mm'])==width
    check(ids[m]['side_m'],height[m]['side_m'])
    check(ids[m]['head_m'],height[m]['head_m'])
    check(ids[m]['side_m'],2.91)
    check(ids[m]['head_m'],2.455)
    check(components[m]['Beams_kN'],width/1000*3687.5*24.992618)
    check(components[m]['Receiver_kN'],height[m]['added_kN'])
    check(components[m]['Receiver_kN'],ids[m]['hardware_kN'])
    model=study/m/'OpenSees_Complete_Model_Data_V118.json'
    with model.open('rb') as stream:
        assert hashlib.file_digest(stream,'sha256').hexdigest()==reg[m], model
print(f'{family} model hashes, receiver elevations and beam weights confirmed',flush=True)
if sys.argv[1:]==['--check-inputs']:
    raise SystemExit(0)
jobs=read('Build/Jobs','model_sha256')
sources=indexed(read('Frame/Sources','model_sha256'))
for m in models:
    assert sources[m]['config_sha256']==ids[m]['config_sha256']
    check(sources[m]['side_m'],ids[m]['side_m'])
    check(sources[m]['head_m'],ids[m]['head_m'])
    check(sources[m]['gravity_kN'],weights[m]['model_D_03L_kN'])

factors=read('Build/AppliedFactors','model_sha256')
spec=read('Build/Spectrum','model_sha256')
sls=sorted([r for r in read('Build/Periods') if r['state']=='SLS'],key=lambda r:(r['layout'],r['axis']))
assert len(sls)==14 and len(spec)==84
for m in models:
    assert len({r['stage'] for r in jobs if r['layout']==m and r['status']=='DONE'})==13
    assert len({(r['state'],r['case']) for r in factors if r['layout']==m})==49
    assert sum(r['layout']==m for r in spec)==12
assert all(row['status']=='DONE' for row in jobs)
assert len(jobs)==len(set((r['layout'],r['stage']) for r in jobs))
assert len(factors)==sum(int(r['folders']) for r in sources.values())

floors=sorted(read('Build/Assignments'),key=lambda r:(r['layout'],int(r['level'])))
paths=read('Build/Paths')
periods=sorted([r for r in read('Build/Periods') if r['state']=='ULS'],key=lambda r:(r['layout'],r['axis']))

assert len(periods)==14
for i,m in enumerate(models):
    layer=[r for r in floors if r['layout']==m]
    checks=[r for r in paths if r['layout']==m]
    assert len(layer)==25 and len(checks)==6 and all(r['status']=='PASS' for r in checks)
    assert [r['axis'] for r in periods if r['layout']==m]==['X','Y']
    for n,r in enumerate(layer,1):
        assert int(r['level'])==n
        check(r['line_wall_kN'],6*(7*int(r['wall7_spans'])+4*int(r['wall4_spans'])))
        for h in ('finish_kN','partition_kN'):check(r[h],1.5*float(r['area_m2']))
        check(r['occupied_kN'],0 if n==25 else 1920)
        check(r['roof_kN'],720 if n==25 else 0)


    for r in checks:
        check(r['independent_kN'],r['applied_kN'])
        check(r['independent_kN'],r['supports_kN'])
members=[]
for f in ['Panels','Braces','PierSizing']:
    rows=read('Build/'+f,'model_sha256')
    for m in models:
        g=[r for r in rows if r['layout']==m]
        if not g:
            assert f=='Braces' and m in ('M0','M2')
            members.append([m,'CHS',0,'No CHS',None,None,None,None])
            continue
        k={'Panels':'slab','Braces':'brace','PierSizing':'pier'}[f]
        governing=max(g,key=lambda r:float(r['use']))
        members.append([m,k.title(),len(g),governing[k],float(governing['use']),sum(float(r['use'])>1 or bool(r['reason']) for r in g),
                        max(float(r['workpoint_use']) for r in g) if f=='Braces' else None,
                        sum(float(r['is_shear_use'])>1 for r in g) if f=='PierSizing' else None])
beams=sorted(read('Frame/Beams'),key=lambda r:(int(r['storey']),int(r['beam']),{'START':0,'MIDDLE':1,'END':2}.get(r['zone'],1)))
cols=sorted(read('Frame/Columns'),key=lambda r:(int(r['storey']),int(r['column'])))
caps=read('Frame/Result')[0]
heads=read('Plate/Headers','model_sha256')
assert caps['source']==family
assert int(caps['width_mm'])==width and int(caps['depth_mm'])==1000
assert all(int(r['width_mm'])==width and int(r['depth_mm'])==int(caps['depth_mm']) for r in beams)
assert all(int(float(r['size_mm']))==int(caps['column_mm']) for r in cols)
def flagged(row,prefix=''):
    return bool(row[prefix+'reason']) or float(row[prefix+'use'])>1
beams.sort(key=lambda r:(not flagged(r),not flagged(r,'max_pull_'),-float(r['use']) if flagged(r) else 0))
cols.sort(key=lambda r:(not flagged(r),-float(r['use']) if flagged(r) else 0))
heads.sort(key=lambda r:-float(r['use']) if float(r['use'])>1 else 0)
d_cages={r['column'] for r in cols if r['cage']=='D'}
trial_rows=read('Frame/ColumnSensitivity',optional=not d_cages)
trials={r['column']:r for r in trial_rows}
assert len(trials)==len(trial_rows) and set(trials)==d_cages, 'Regenerate D cage sensitivity for this study'
sizing=read('Frame/ColumnSizing',optional=not d_cages)
size_summary=[]
for mm in sorted({int(r['size_mm']) for r in sizing}):
    sample=[r for r in sizing if int(r['size_mm'])==mm]
    assert len(sample)==len(d_cages) and {r['column'] for r in sample}==d_cages
    assert all(r['scope']=='INTERACTION_ONLY' and float(r['ratio'])<=.04 for r in sample)
    if mm==int(caps['column_mm']):
        for r in sample:check(r['use'],trials[r['column']]['adopted_biaxial'])
    control=max(sample,key=lambda r:float(r['use']))
    size_summary.append([mm,float(control['ratio']),len(sample),sum(float(r['use'])>1 for r in sample),
        float(control['use']),float(control['minimum_uniform_reduction_percent']),control['column'],control['case']])
assert not d_cages or {r[0] for r in size_summary}=={1300,1350,1400}
plate_summary=read('Plate/Summary')
assert all(int(r['beam_mm'])==width for r in plate_summary)
receivers=read('Ends/Checks')
receivers.sort(key=lambda r:r['check']!='gravity_net_30')
assert receivers[0]['check']=='gravity_net_30'
read('Frame/ColumnCoordinates')
for r in receivers:
    assert int(r['width_mm'])==width
    assert r['frame_register']==manifest['Frame/Columns']
    assert r['coordinates']==manifest['Frame/ColumnCoordinates']
stations=sorted(read('Ends/ColumnContact'),key=lambda r:-float(r['gravity_net_30']))
assert len(stations)==int(receivers[0]['count'])
assert sum(float(r['gravity_net_30'])>1 for r in stations)==int(receivers[0]['exceed'])
check(stations[0]['gravity_net_30'],receivers[0]['peak'])
contact=read('Plate/Contact','model_sha256')
for table_name, field, rows in [('Headers','use',heads),('Contact','effective_50pct_use',contact)]:
    record,=[q for q in plate_summary if q['table']==table_name and q['field']==field]
    check(record['peak'],max(float(x[field]) for x in rows))
    assert len(rows)==int(record['scope'])
    assert sum(float(x[field])>float(record['reference']) for x in rows)==int(record['above'])
piers=read('Build/PierSizing','model_sha256')
assert all((beams,cols,heads,receivers,contact,piers,stations))
def unique(rows,*keys):
    ids={tuple(r[k] for k in keys) for r in rows}
    assert len(ids)==len(rows),keys
    return ids
unique(beams,'beam','zone')
unique(cols,'column')
unique(heads,'layout','beam')
unique(receivers,'check')
assert unique(contact,'layout','pier')==unique(piers,'layout','pier')
assert len(contact)==sum(int(r['plated_piers']) for r in weights.values())
for r in cols:
    assert float(r['steel_ratio'])<=0.04
    if r['column'] in trials:
        t=trials[r['column']]
        check(r['bending_use'],t['adopted_biaxial'])
        check(r['steel_ratio'],t['adopted_ratio'])
        check(t['sensitivity_limit'],.044)
for key,arr in [('maxB',beams),('maxC',cols)]:check(caps[key],max(float(r['use']) for r in arr))
for key,arr,prefix in [('Bflags',beams,''),('max_pull_flags',beams,'max_pull_'),('Cflags',cols,'')]:
    assert sum(flagged(r,prefix) for r in arr)==int(caps[key])
data=dict(family=family,size_summary=size_summary,plate_summary=plate_summary,height=height,stations=stations,models=models,weights=weights,components=components,floors=floors,paths=paths,periods=periods+sls,members=members,beams=beams,cols=cols,caps=caps,heads=heads,trials=trials,receivers=receivers,contact=contact,piers=piers,jobs=jobs,factors=factors,spec=spec)
print('Verified input rows',flush=True)
subprocess.run([base/'node/bin/node.exe','make.mjs'],input=json.dumps(data).encode(),check=True)
cfg=json.load(open('meta.json',encoding='utf8'))
book=Path('Working.xlsx')
out=Path(family+'.xlsx')
common=['--middle']
checks=[]
for t,end in cfg['last'].items():
    common+=['--print-output' if t not in cfg['long'] else '--print-input',t]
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
        if tab=='Summary' and '!' in f and '(' not in f:
            other,ref=f.split('!')
            expected=cells[other.strip("'"),ref]
            if expected!=val:check(val,expected,1e-8)
    assert 'HOLD' in cells['Summary','B5']
    for i,m in enumerate(models,10):
        w=weights[m]
        for letter,key in zip('CDEFGHI',('dead_kN','live_kN','full_D_L_kN','capacity_D_halfL_kN','model_D_03L_kN','removed_at_base_kN','active_Table5_kN')):
            check(cells['Gravity',letter+str(i)],w[key])
        check(cells['Summary',f'E{i}'],w['active_Table5_kN'])
        check(cells['Summary',f'D{i}'],w['full_D_L_kN'])
        check(cells['Weights',f'M{i}'],components[m]['total_self_kN'])
        check(cells['Gravity',f'K{i}'],w['residual_kN'],1e-7)
        if float(height[m]['added_kN']):check(cells['Weights',f'H{i+22}'],height[m]['receiver_z_change_m'])
        else:assert cells['Weights',f'H{i+22}']=='n.a.'
    for i,r in enumerate(floors,10):
        check(cells['Floors',f'M{i}'],r['superimposed_D_L_kN'])
    for i,r in enumerate(paths,10):
        check(cells['Paths',f'H{i}'],r['residual_kN'],1e-7)
    for i,r in enumerate(beams,10):
        assert cells['Beams',f'C{i}']==r['beam']
        check(cells['Beams',f'O{i}'],r['use'])
        check(cells['Beams',f'P{i}'],r['max_pull_use'])
    for i,r in enumerate(cols,10):
        assert cells['Columns',f'C{i}']==r['column']
        check(cells['Columns',f'N{i}'],r['use'])
    for i,r in enumerate(heads,10):
        check(cells['Diagonals',f'K{i}'],r['use'])
    for i,r in enumerate(factors,10):
        check(cells['Cases',f'I{i}'],r['vertical_kN'])
    for i,r in enumerate(periods+sls,10):
        check(cells['Periods',f'G{i}'],r['used_s'])
    for i,r in enumerate(spec,10):check(cells['Spectrum',f'H{i}'],r['corrected_CQC_pct'])
    for row,point in enumerate(size_summary,10):
        check(cells['Trials',f'F{row}'],point[4])
        check(cells['Trials',f'E{row}'],point[3])
    for row,item in enumerate(plate_summary,19):
        check(cells['Trials',f'F{row}'],item['peak'])
        check(cells['Trials',f'G{row}'],item['above'])
    check(cells['Summary','I37'],len(d_cages))
    for i,r in enumerate(stations,10):
        check(cells['Bearing',f'H{i}'],r['gravity_net_30'])
    summary=[caps['Bflags'],caps['max_pull_flags'],caps['Cflags'],
             sum(float(r['use'])>1 for r in heads),receivers[0]['exceed'],
             sum(float(r['length_mm'])/float(r['thickness_mm'])<4 for r in piers),
             sum(r['status']=='DONE' for r in jobs),len(factors)]
    for c,expect in zip('BCDEFGHI',summary):
        check(cells['Summary',c+'21'],expect)
    for i,r in enumerate(receivers,10):check(cells['Receivers',f'D{i}'],r['peak'])
    for i,r in enumerate(contact,10):check(cells['Contact',f'F{i}'],r['effective_50pct_use'])
for name,sha in manifest.items():assert hashlib.sha256((Path('..')/f'{name}.csv').read_bytes()).hexdigest()==sha,name
os.replace(book,out)
print('Verified',family,'workbook',len(tabs),'sheets',len(formulas),'formula caches',out.stat().st_size,'bytes')
