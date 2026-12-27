"""Build and independently verify the U800 workbook using only sibling U800 files."""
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
reg={k:r['model_sha256'] for k,r in indexed(read('Build/U800Gravity')).items()}
assert hashlib.sha256('|'.join(reg[k] for k in models).encode()).hexdigest()=='1969b4dd8435a59e3c517ae9e480c2d08db129e446cc06737e8d120260121276'
weights=indexed(read('Build/Weights','model_sha256'))
components=indexed(read('Build/Components','model_sha256'))
sources=indexed(read('Frame/Sources','model_sha256'))
floors=sorted(read('Build/Assignments'),key=lambda r:(r['layout'],int(r['level'])))
paths=read('Build/Paths')
periods=sorted([r for r in read('Build/Periods') if r['state']=='ULS'],key=lambda r:(r['layout'],r['axis']))
manifest.pop('Build/Periods') # SLS rows may be appended. Pin the ULS rows below.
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
    assert int(sources[m]['folders'])==49
    check(sources[m]['gravity_kN'],weights[m]['model_D_03L_kN'])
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
jamb=read('Plate/Jambs')
trans=read('Plate/Transfer')
ex=read('Plate/Exchange','model_sha256')
rc=read('Ends/ColumnReserve')
rw=read('Ends/WallReserve')
assert [len(r) for r in (beams,cols,heads,jamb,trans,ex,rc,rw)]==[1786,450,700,76,900,1575,128,80]
assert len(set((r['beam'],r['zone']) for r in beams))==1786
assert all(float(r['grade_MPa'])==550 for r in beams) and all(float(r['longitudinal_fy_MPa'])==550 for r in cols)
for key,arr in [('maxB',beams),('maxC',cols)]:check(caps[key],max(float(r['use']) for r in arr))
data=dict(models=models,weights=weights,components=components,sources=sources,floors=floors,paths=paths,periods=periods,members=members,beams=beams,cols=cols,caps=caps,heads=heads,jamb=jamb,trans=trans,ex=ex,rc=rc,rw=rw)
print('Verified input rows',flush=True)
subprocess.run([base/'node/bin/node.exe','make.mjs'],input=json.dumps(data).encode(),check=True)
cfg=json.load(open('meta.json',encoding='utf8'))
book=Path('Working.xlsx')
out=Path('Roof800.xlsx')
common=['--middle']
checks=[]
for t,end in cfg['last'].items():
    common+=['--print-output' if t not in cfg['long'] else '--print-support',t]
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
        for letter,key in zip('CDEFGHI',('dead_kN','live_kN','full_D_L_kN','capacity_D_halfL_kN','model_D_03L_kN','removed_at_base_kN','active_Table5_kN')):
            check(cells['Gravity',letter+str(i)],w[key])
        check(cells['Summary',f'E{i}'],w['active_Table5_kN'])
        check(cells['Summary',f'D{i}'],w['full_D_L_kN'])
        check(cells['Weights',f'K{i}'],components[m]['total_self_kN'])
        check(cells['Gravity',f'K{i}'],w['residual_kN'],1e-7)
    for i,r in enumerate(floors,10):
        check(cells['Floors',f'M{i}'],r['superimposed_D_L_kN'])
    for i,r in enumerate(paths,10):
        check(cells['Paths',f'H{i}'],r['residual_kN'],1e-7)
    for i,r in enumerate(beams,10):
        assert cells['Beams',f'C{i}']==r['beam']
        check(cells['Beams',f'O{i}'],r['use'])
    for i,r in enumerate(cols,10):
        assert cells['Columns',f'C{i}']==r['column']
        check(cells['Columns',f'N{i}'],r['use'])
    for i,r in enumerate(heads,10):
        check(cells['Diagonals',f'K{i}'],r['use'])
assert periods==sorted([r for r in read('Build/Periods') if r['state']=='ULS'],key=lambda r:(r['layout'],r['axis']))
for name,sha in manifest.items():assert hashlib.sha256((Path('..')/f'{name}.csv').read_bytes()).hexdigest()==sha,name
os.replace(book,out)
print('Verified U800 workbook',len(tabs),'sheets',len(formulas),'formula caches',out.stat().st_size,'bytes')
