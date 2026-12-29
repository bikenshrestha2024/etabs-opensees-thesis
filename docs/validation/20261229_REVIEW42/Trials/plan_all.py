"""Bind the complete trial schedule to short-window inputs to archived assignments. Writes no live files."""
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
    checks=p/'Build/QuickChecks.csv'
    assert sha(checks)=='1cd9c5e17b303b45dcbf0c7bec6d0e76ba17b00e6e797bcd4719e8bbe5647b62'
    assert __debug__
    intervals=sha(Path(peak_window.STUDY)/'Intervals.json')
    inputs=study/'Plans/Matched.json'
    assert sha(inputs)=='42be461e974cf1aaf72700cd6af5237271f79f4d5ed059e315343e6728f227ca'
    templates={(u['layout'],u['plan']['orientation']):u for u in data(inputs)if u['study']=='L5R40'}
    assert len(templates)==14
    for k,v in data(frames/'Digest.json').items():assert sha(frames/k)==v
    cases={}
    for i in range(7):
        layout=f'M{i}'
        index,=(p/'Cases'/layout).rglob('Linked_Motions.json')
        info=data(index)
        assert len(info['records'])==16
        for u in info['records']:
            assert sha(index.parent/(u['content_hash']+'.txt'))==u['content_hash']
        cases[layout]=info
    jobs=[];ledger=[]
    def order(row):
        events=['Kocaeli','Gorkha','Loma Prieta','Chi-Chi','Kobe','Landers','Northridge','Hector Mine']
        return (events.index(row['event']),int(row['part']),row['orientation'],[5,6,0,2,1,3,4].index(int(row['layout'][1])))
    for row in sorted(rows(checks),key=order):
        layout,event,axis,part=row['layout'],row['event'],row['orientation'],int(row['part'])
        info=cases[layout]
        assert info['identity']['model_sha256']==row['model_sha256']
        pair=[r for r in info['records']if r['event']==event]
        assert [x['component']for x in pair]==['A','B']
        win=peak_window.published_piece(event,axis,part,pair)
        assert intervals==row['intervals_sha256']
        assert all(math.isclose(win[k],float(row[k]),abs_tol=1e-9)for k in ('start_s','duration_s'))
        assert math.isclose(win['start_s']+win['duration_s'],float(row['end_s']))
        src=pair if axis=='XY' else pair[::-1]
        template=templates[layout,axis]
        plan=dict(template['plan'],event=event,peak_part=part,start_s=win['start_s'],duration_s=win['duration_s'])
        job=dict(template,id=f"L5R40_{layout}_{event.replace(' ','-')}_{axis}_ULS_{part}",plan=plan,
            motion_x_sha256=src[0]['content_hash'],motion_y_sha256=src[1]['content_hash'],
            source_x_sha256=src[0]['source_sha256'],source_y_sha256=src[1]['source_sha256'])
        assert event!='Kocaeli' or job==template
        bound=step_cuts._identity(job,sha(checks))
        jobs.append(job)
        ledger.append(dict(id=job['id'],study='L5R40',layout=layout,event=event,axis=axis,part=part,start_s=win['start_s'],
            duration_s=win['duration_s'],end_s=row['end_s'],job_sha256=bound['job_sha256'],model_sha256=job['model_sha256']))
    assert len(jobs)==len({u['id']for u in jobs})==133
    for d in {(r['event'],r['axis'],r['part'])for r in ledger}:
        sel=[j for j in jobs if (j['plan']['event'],j['plan']['orientation'],j['plan']['peak_part'])==d]
        assert len(sel)==7 and len({j['motion_x_sha256'] for j in sel})==len({j['motion_y_sha256']for j in sel})==1
    dest=study/'Trials'
    dest.mkdir(exist_ok=True)
    with (dest/'Matrix.json').open('x',encoding='utf8',newline='')as fp:
        json.dump(jobs,fp,allow_nan=False,indent=2,sort_keys=True)
    save(dest/'TrialWindows.csv',ledger)
    print(len(jobs),sha(dest/'Matrix.json'))
if __name__=='__main__':collect()
