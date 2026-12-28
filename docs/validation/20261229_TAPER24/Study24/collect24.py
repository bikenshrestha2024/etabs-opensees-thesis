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
def joint(names):
    methods=[];links=[];trials=[];overall=[];static=[]
    for src in (out/'Study21/Elastic',prev/'Taper',prev/'M6',out/'Study23/M2',out/'Study23/M4'):
        if not (src/'ByMethod.csv').exists():continue
        f=src.parent if src.name=='Elastic' else src
        for file,ls in [(src/'ByMethod.csv',methods),(f/'FrameMethods.csv',methods),(f/'LinkSensitivity.csv',links),(f/'CouplingStatic.csv',static)]:
            if file.exists():ls.extend(r for r in rows(file) if r['layout'] in names)
    for m in names:
        receipt=read(root/'Build'/('Solved'+m+'.json'))
        H=receipt['model_sha256']
        assert len(receipt['jobs'])==13 and all(j['status']=='DONE' for j in receipt['jobs'])
        sets=[r for r in methods if r['layout']==m]
        assert len(sets)>=54 and all(r['model_sha256']==H for r in sets)
        assert len(set((r['group'],r['method']) for r in sets))==len(sets)
        frame=out/'Cage17'/m
        control,=rows(frame/'FrameChecks.csv')
        assert control['model_sha256']==H and control['section_sha256']==sha(frame/'CandidateSections.json.gz')
        beams=rows(frame/'Beams.csv')
        g,=[r for r in rows(dr/'Gravity.csv') if r['layout']==m]
        assert abs(float(g['applied_kN'])-float(g['reaction_kN']))<1e-6
        b=max(beams,key=lambda r:float(r['links']))
        mech=max(beams,key=lambda r:float(r['mechanism']))
        frame25=max(float(r['peak_use']) for r in sets if r['method'].startswith('Frame25'))
        overall.append(dict(layout=m,gravity_kN=g['applied_kN'],PdeltaX=g['initial_PDelta_X'],PdeltaY=g['initial_PDelta_Y'],links=b['links'],
            link_zone=b['beam']+' '+b['zone'],height_m=b['z_m'],frame25=frame25,scwb=control['min_SCWB'],mechanism=mech['mechanism'],
            apex=mech['beam'] if float(mech['mechanism']) else '',imbalance_kN=mech['unbalance_kN'],column=control['max_column'],SCWB_flags=control['SCWB_flags'],
            col_flags=control['column_count_over'],beam_flags=control['beam_count_over'],model_sha256=H))
        tt=rows(out/'Study20'/m/'Trial.csv')
        assert len(tt)==7 and all(t['layout']==m for t in tt)
        trials.extend(tt)
        if m=='M4':
            for state in ('ULS','SLS'):
                source=root/'Cases'/m
                f=source/'05_MRSM/RUNS'/state
                val,=f.rglob('MRSM_Results_V132.json')
                spec=read(val)
                assert len(spec)==6 and all(a['model_sha256']==H and a['mass_participation_percent']>=90 for a in spec.values())
                parts=[val]+sorted(f.rglob('*_Drift_V132.csv'))+sorted(f.rglob('*_Modal_Force_Equilibrium_V132.csv'))
                assert len(parts)==13
                pack(m+'_'+state+'_spectra.zip',parts)
                md=[next((source/'04_MODAL/RUNS'/state).rglob(n)) for n in ('NBC105_Modal_V111.json','Modal_Story_Mode_Shapes.csv','NBC105_Modal_V111.csv')]
                assert read(md[0])['model_sha256']==H
                pack(m+'_'+state+'_modal.zip',md)
    order=['Gravity','ESM_ULS','ESM_SLS','MRSM_ULS','MRSM_SLS','Frame25','Frame25_PD']
    methods.sort(key=lambda r:(r['layout'],order.index(r['method']),r['group']))
    write('Methods.csv',methods);write('Frame.csv',overall);write('Bars.csv',trials);write('Links.csv',links);write('Coupling.csv',static)
    for table in ('Periods','MRSM','Geometry','Gravity','ESM_shares','Stages'):
        data=[r for r in rows(dr/(table+'.csv')) if r['layout'] in names]
        write(table+'.csv',data)
    print(names,Counter(r['status'] for r in methods))
from detail import review
if __name__=='__main__':
    native()
    joint(sorted(sys.argv[1:]))
    review(save)
