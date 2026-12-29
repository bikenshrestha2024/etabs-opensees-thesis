"""Bind Kocaeli short-window inputs to archived assignments. Writes no live files."""
from pathlib import Path
import csv, hashlib, json, os, sys, psutil, math, collections
if not __debug__:raise RuntimeError("Enable assertions")
for name in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[name]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
sys.path.insert(0,str(Path.cwd()))
from components.nonlinear_time_history import peak_window
from tools.preview50_wall import step_cuts

out=Path.cwd().parent/'outputs'
study=out/'Study42'
p=out/'Depth650_4000'
frames=out/'Study40/Frames/Tables'
def sha(f):
    with f.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def rows(f):
    with f.open(encoding='utf-8-sig',newline='')as fp:return list(csv.DictReader(fp))
def data(f):return json.loads(f.read_bytes())
def save(f,rs):
    with f.open('x',encoding='utf8',newline='')as fp:
        w=csv.DictWriter(fp,fieldnames=list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
def collect():
    jobs=[];models=[];actions=[]
    checks=p/'Build/QuickChecks.csv'
    assert sha(checks)=='1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62'
    by={(r['layout'],r['orientation']):r for r in rows(checks)if r['event']=='Kocaeli'}
    assert len(by)==14
    for k,v in data(frames/'Digest.json').items():assert sha(frames/k)==v
    allrecords={}
    for i in range(7):
        layout='M'+str(i)
        case=p/'Cases'/layout
        index,=case.rglob('Linked_Motions.json')
        info=data(index)
        assert info['identity']['model_sha256']==by[layout,'XY']['model_sha256']==by[layout,'YX']['model_sha256']
        pair=[u for u in info['records']if u['event']=='Kocaeli']
        assert [u['component']for u in pair]==['A','B']
        for u in pair:
            assert u['npts']==5999 and u['duration']==29.99 and u['dt']==.005
            assert sha(index.parent/(u['content_hash']+'.txt'))==u['content_hash']
        for axis in ('XY','YX'):
            win=peak_window.published_piece('Kocaeli',axis,1,pair)
            row=by[layout,axis]
            assert sha(Path(peak_window.STUDY)/'Intervals.json')==row['intervals_sha256']
            assert all(win[k]==float(row[k])for k in ('start_s','duration_s'))
        allrecords[layout]=[(v['source_sha256'],v['content_hash']) for v in pair]
        l5=out/'Study40/Lower5'if i==5 else study/'L5'/layout
        changes,=rows(l5/'ModelDiff.csv')
        frame=changes['frame_sha256']
        assert frame=='008cded88a4eca44e9a45b2fafc9e422e019254ffe7771ea34d106d7a65d948f'
        assert changes['same_frame_sections']=='3750' and changes['identical_headers']=='100'
        variants=[('L5R40',l5,5),('U55R39',out/'Study39/U55',25)]
        if i==5:variants.append(('C36R40',out/'Study40/Control',0))
        for tag,arm,n in variants:
            folder=arm/'Cases'/layout
            model=folder/'OpenSees_Complete_Model_Data_V118.json'
            cfg=folder/'OpenSees_Complete_Model_Config_V118.json'
            receipt=data(arm/'Build'/('Built'+layout+'.json'))
            assert sha(model)==receipt['model_sha256'] and sha(cfg)==receipt['config_sha256']
            config=data(cfg);stack=[55]*n+[36]*(25-n)
            assert config['core_trial']['plate_schedule_mm']==stack and config['member_scope']['study']==tag
            devices=receipt['FVD']
            assert devices=={2:20,4:20,6:40}.get(i,0)
            if devices:
                d=data(folder/'09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio'/receipt['model_sha256']/'Inverted_V_Review.json')
                assert len(d['proposed'])==len({v['source_frame'] for v in d['proposed']})==devices
                assert d['identity']['model_sha256']==receipt['model_sha256'] and d['identity']['config_sha256']==receipt['config_sha256']
                assert all(v['parameters']==dict(Cd=5200,alpha=.4,K=362478.46104403114) for v in d['proposed'])
                if i==6:assert collections.Counter(v['storey'] for v in d['proposed'])=={13:20,25:20}
            assert math.isclose(receipt['full_D_L_kN'],receipt['dead_kN']+receipt['live_kN'])
            assert math.isclose(receipt['active_Table5_kN'],receipt['model_D_03L_kN']-receipt['removed_at_base_kN'])
            models.append(dict(study=tag,layout=layout,levels=n,frame_sha256=frame,**{key:receipt[key]for key in
                ('CHS','FVD','full_D_L_kN','active_Table5_kN','model_sha256','config_sha256')}))
            template=data(out/'Study39/U55/Inputs'/layout/'Gorkha.json')['plan']
            assert template['beam_axial']==1e-5 and template['dt_s']==.0025 and template['tolerance']==1e-7 and template['damping_percent']==2.5
            for axis in ('XY','YX'):
                src=pair if axis=='XY' else pair[::-1]
                r=by[layout,axis]
                plan=dict(template,event='Kocaeli',orientation=axis,start_s=float(r['start_s']),duration_s=float(r['duration_s']),
                          cd=5200 if devices else None,alpha=.4 if devices else None,modes=96,scale=1.0)
                job=dict(id=f'{tag}_{layout}_Kocaeli_{axis}_ULS_1',study=tag,layout=layout,plan=plan,plate_schedule_mm=stack,frame_sha256=frame,
                    config_sha256=receipt['config_sha256'],model_sha256=receipt['model_sha256'],
                    motion_x_sha256=src[0]['content_hash'],motion_y_sha256=src[1]['content_hash'],
                    source_x_sha256=src[0]['source_sha256'],source_y_sha256=src[1]['source_sha256'],
                    intervals_sha256=r['intervals_sha256'],design_table_sha256=sha(frames/'Digest.json'),enable=False)
                bound=step_cuts._identity(job,sha(checks))
                jobs.append(job)
                actions.append(dict(study=tag,layout=layout,axis=axis,begin_s=r['start_s'],end_s=r['end_s'],FVD=devices,
                    Cd=plan['cd'],alpha=plan['alpha'],status='PLAN ONLY',job_sha256=bound['job_sha256'],model_sha256=job['model_sha256']))
    assert all(d==allrecords['M0']for d in allrecords.values())
    assert len(jobs)==len(set(j['id']for j in jobs))==30
    dest=study/'Plans'
    dest.mkdir(exist_ok=False)
    with (dest/'Matched.json').open('x',encoding='utf8')as fp:
        json.dump(jobs,fp,allow_nan=False,indent=2,sort_keys=True)
    save(dest/'Matrix.csv',actions)
    save(dest/'Models.csv',models)
    print('Verified 15 assignment identities and 30 plans. No solver invoked.')
if __name__=='__main__':collect()
