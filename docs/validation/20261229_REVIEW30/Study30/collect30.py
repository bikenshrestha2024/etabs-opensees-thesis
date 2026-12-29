"""Read only completed and reviewed study outputs. Run from the solver checkout."""
from pathlib import Path
import os,hashlib,csv,json,math,shutil,zipfile,gzip,sys,time
from collections import Counter
import psutil
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
if not __debug__:raise RuntimeError('Assertions required')
repo=Path.cwd()
x=Path(__file__).resolve().parent
out=x.parent
root=out/'Taper17'
prev=out/'Study22'
p=prev/'P36'
save=x/'Progress'
save.mkdir(exist_ok=True)
archive=x/'Actions'
pub=repo/'docs/validation/20261227_DEPTH650_4000'
dr=out/'Dual17/Taper17'
def read(f):return json.loads(f.read_bytes())
def sha(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))
def write(f,rs):
    with (save/f).open('w',encoding='utf-8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rs[0]),lineterminator='\n')
        w.writeheader();w.writerows(rs)
def copy(f,name):
    path=save/name
    shutil.copy2(f,path)
    assert sha(f)==sha(path)
def pack(name,files):
    path=archive/name
    if not path.exists():
        with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for f in files:
                raw=f.read_bytes()
                if f.name=='NBC105_Modal_V111.json':
                    meta=json.loads(raw)
                    meta['story_mode_shapes_csv']='Modal_Story_Mode_Shapes.csv'
                    raw=json.dumps(meta,ensure_ascii=False).encode()
                assert b'Users\\' not in raw
                z.writestr(zipfile.ZipInfo(f.name),raw,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)
        for f in files:
            if f.name!='NBC105_Modal_V111.json':assert z.read(f.name)==f.read_bytes()
def key(r):return (r['layout'],r['earthquake'],r['direction'],str(r['part']))
def native():
    windows=rows(p/'Windows.csv')
    table=rows(p/'MethodChecks.csv')
    assert all(w['archive_sha256'] for w in windows)
    summary=[]
    for w in windows:
        name=w['archive_url'].split('/')[-1].split('.')[0]
        card=read(pub/'Build/Published'/(name+'.json'))
        assert read(out/'Depth650_4000/Build/Published'/(name+'.json'))==card
        a=card['archive'];s=card['summary']
        assert a['sha256']==w['archive_sha256'] and a['model']==w['model_sha256']==s['model_sha256']
        assert (card['layout'],a['event'],a['axis'],str(card['plan']['peak_part']))==key(w)
        tag=name[7:]+'_'+a['event'].replace(' ','_')+'_'+a['axis']
        where=pub/'QuickResults/Runs'/tag
        value=read(where/'Values.json')
        assert value['model_sha256']==a['model'] and value['accepted_steps']+1==a['states']
        damp=rows(where/'Dampers.csv') if (where/'Dampers.csv').exists() else []
        assert len(damp)=={'M2':20,'M4':20,'M6':40}.get(w['layout'],0)
        def peak(k):return max((float(z[k]) for z in damp),default='')
        sub=[v for v in table if v['method']=='NLTHA' and key(v)==key(w)]
        assert sub and all(r['run']==w['run'] for r in sub)
        above=sum(v['status']=='REVIEW' for v in sub)
        screen=max(float(v['ratio']) for v in sub if v['role']=='Screen')
        note=''
        if w['earthquake']=='Loma Prieta' and w['layout']!='M6' and w['direction']=='XY':note='Repeat last • plate shear only'
        if w['earthquake'] in ('Loma Prieta','Gorkha') and w['layout']=='M0' and w['direction']=='YX':note='Repeat last • 3 of 6 plate components'
        for axis in 'XY':
            assert abs(value['drift_'+axis+'_percent']-100*s['max_floor_edge_drift_'+axis])<.000051
            assert abs(value['top_'+axis+'_mm']-1000*s['peak_roof_U'+axis+'_m'])<.051
        summary.append(dict(layout=w['layout'],motion=a['event'],direction=a['axis'],part=w['part'],start_s=s['record_start_s'],length_s=a['accepted_s'],
            edge_X=100*s['max_floor_edge_drift_X'],edge_Y=100*s['max_floor_edge_drift_Y'],story_X=100*s['max_story_drift_X'],story_Y=100*s['max_story_drift_Y'],
            roof_X=1000*s['peak_roof_UX_m'],roof_Y=1000*s['peak_roof_UY_m'],Vx=s['peak_base_shear_X_kN'],Vy=s['peak_base_shear_Y_kN'],
            devices=len(damp),force=peak('force_kN'),stroke=peak('stroke_mm'),screen=screen,above_ref=above,steps=a['states']-1,note=note,run=w['run'],archive=w['archive_sha256']))
    assert len({r['run'] for r in summary})==len(windows)
    write('Response.csv',sorted(summary,key=lambda r:(r['motion'],r['direction'],r['part'],r['layout'])))
    for f in ('Windows.csv','MethodChecks.csv','BeamWindows.csv'):copy(p/f,f)
    print(len(windows),'P36 windows',len(table),'checks',flush=True)

if __name__=='__main__':
    native()
    # Preserve the seven elastic trial tables, trace and M5 XY data exactly.
    prior=repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_27'
    for tab in ('Bars','Coupling','ESM_shares','Frame','Geometry','Gravity','LayoutReview','Links','MRSM','Methods','Periods','Stages','WallEnds'):
        copy(prior/(tab+'.csv'),tab+'.csv')
