"""Verify published pieces against linked files and the Studio queue. Starts no solver."""
import csv, json, math, sys, hashlib
from pathlib import Path

sys.path.insert(0,str(Path.cwd()))
from components.nonlinear_time_history import peak_window as windows
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import _linked_motions
from components.ui.studio_damped_nltha import make_jobs

root = Path(__file__).resolve().parents[1]

def periods(study):
    with (study/'Build/Modal.csv').open(encoding='utf-8-sig') as f:
        return {(r['layout'],int(r['mode'])):math.tau/float(r['omega_rad_s']) for r in csv.DictReader(f)
                if r['state']=='ULS' and r['case']=='X_E0' and int(r['mode'])<=6}

def main():
    source = Path(windows.STUDY)/'Intervals.json'
    ref = json.loads(source.read_bytes())['intervals']
    assert len(ref)==19 and sorted(r['rank'] for r in ref)==list(range(1,20))
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    basis = json.loads((root/'ResearchBasis.json').read_bytes())
    identities=basis['model_hashes']
    previous=periods(root.parent/'Member4000')
    current=periods(root)
    assert len(current)==42 and current.keys()==previous.keys()
    ratios={k:current[k]/previous[k] for k in current}
    if not all(.95<=x<=1.12 for x in ratios.values()):
        raise ValueError('Refresh the member peak study before running the new geometry')
    links={}
    cases=[]
    for name in sorted(identities):
        case=load_case(root/'Cases'/name)
        assert case.model_sha256==identities[name] and case.can_launch_analyses
        cases.append((name,case.root,case.model_sha256))
        links[name]=_linked_motions(case)
        assert len(links[name])==16
    jobs=make_jobs(cases,list(windows.STUDIED),('XY','YX'),
                   dict(limit_state='ULS',level='NONLINEAR_RC',reinforcement='DESIGNED',peak_window=True))
    assert len(jobs)==133
    rows=[]
    for i,job in enumerate(jobs):
        p=job['plan']
        layout=job['name']
        key=p['event'],p['orientation'],p['peak_part']
        assert key==windows.RUN_ORDER[i//7] and layout==cases[i%7][0]
        records=[r for r in links[layout] if r['event']==key[0]]
        q=windows.published_piece(*key, records)
        a,d=q['start_s'],q['duration_s']
        assert all(a+d<=r['duration']+1e-9 and all(math.isclose(x/r['dt'],round(x/r['dt']),abs_tol=1e-6) for x in (a,d)) for r in records)
        rows.append(dict(rank=i//7+1,layout=layout,event=key[0],orientation=key[1],part=key[2],
                         start_s=a,end_s=round(a+d,9),duration_s=d,model_sha256=identities[layout],
                         intervals_sha256=digest,status='INPUTS_CHECKED_ONLY'))
    with (root/'Build/QuickChecks.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with (root/'Build/PeriodReuse.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['layout','mode','Depth650_4000_s','Member4000_s','ratio'])
        for k in sorted(current):w.writerow([*k,current[k],previous[k],ratios[k]])
    print(len(rows), 'inputs checked, no solver started', min(ratios.values()),max(ratios.values()))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Input checks require assertions')
    main()
