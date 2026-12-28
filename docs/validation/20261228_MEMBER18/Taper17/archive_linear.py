"""Collect published linear combinations and period evidence for one isolated layout.

Usage: python -B archive_linear.py path/to/Taper17 M0 ULS destination
"""
import csv, hashlib, io, json, math, sys, zipfile
from collections import Counter
from pathlib import Path

def read(path):
    return json.loads(path.read_bytes())

def archive(study, layout, state, destination):
    assert __debug__ and study.name=='Taper17' and layout in {f'M{k}' for k in range(7)}
    assert state in ('ULS','SLS')
    case=study/'Cases'/layout
    built=read(study/'Build'/('Built'+layout+'.json'))
    run=max(p for p in case.glob('09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json') if any(j['key']=='RAYLEIGH_'+state and j['status']=='DONE' for j in read(p)['jobs'])).parent
    status=read(run/'Status.json')
    def matches(data):
        return data['model_sha256']==built['model_sha256'] and data['config_sha256']==built['config']
    assert matches(status)
    for stage in ('COMBINATIONS','RAYLEIGH'):
        (job,)=[r for r in status['jobs'] if r['key']==stage+'_'+state]
        assert job['status']=='DONE'
    directory=run/('RAYLEIGH_'+state)
    ray=read(directory/'Rayleigh_Check.json')
    assert matches(ray) and ray['state']==state and ray['agrees']
    for axis in 'XY':
        d=ray['axes'][axis]
        assert abs(d['adopted_s']-min(1.25*d['empirical_s'],d['rayleigh_s']))<1e-7
        assert abs(d['rayleigh_s']-d['saved_esm_rayleigh_s'])<1e-7
    files={f'Period/{p.name}':p for p in directory.iterdir() if p.suffix in ('.csv','.json')}
    assert len(files)==3
    seen=set()
    counts=Counter()
    summaries=[]
    for p in sorted(case.glob('**/LINEAR_FOUNDATION_'+state+'/*/*/02_RESULTS/Linear_Combination_Source.json')):
        card=read(p)
        if not matches(card):
            continue
        method=card['method']
        name=p.parents[2].name
        assert name not in seen and card['native_opensees'] and card['limit_state']==state
        assert card['wall_concrete']=='BESIDE_PLATE' and len(card['physical_supports'])==32
        seen.add(name)
        counts[method]+=1
        q=p.parent
        member=q/('Native_Member_Actions.csv' if method=='ESM' else 'Native_Member_Component_Envelopes.csv')
        if name=='ULS_GRAVITY':
            grav=q/'Native_Member_Gravity_1.0D_0.5L.csv'
            files[name+'/'+grav.name]=grav
        result=dict(combination=name,method=method)
        for file,group in ((member,'frame'),(q/'Native_Wall_Section_Actions.csv','wall'),(q/(name+'.csv'),'support')):
            with file.open(encoding='utf-8-sig',newline='') as stream:
                rows=csv.DictReader(stream)
                scopes=set()
                count=0
                fields=[f for f in rows.fieldnames if f.endswith(('_kN','_kNm'))]
                assert fields
                for row in rows:
                    assert row['combination']==name
                    count+=1
                    scopes.add(row['scope'])
                    assert all(math.isfinite(float(row[k])) for k in fields)
                assert len(scopes)==1 and count>0
                scope=scopes.pop()
                if group!='support' and method=='MRSM':
                    assert scope=='CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT'
                result[group+'_rows']=count
                result[group+'_scope']=scope
        for f in (p,member,q/'Native_Wall_Section_Actions.csv',q/(name+'.csv'),q/(name+'.json'),q.parent/'00_INPUT_SOURCE/CASE_MANIFEST.json'):
            files[name+'/'+f.name]=f
        summaries.append(result)
    assert counts==({'ESM':17,'MRSM':16}if state=='ULS' else {'ESM':8,'MRSM':8}), counts
    out=io.StringIO()
    w=csv.DictWriter(out,list(summaries[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(summaries)
    meta=dict(layout=layout,state=state,model_sha256=built['model_sha256'],config_sha256=built['config'],attempt=run.name,counts=dict(counts),scope='Numerical linear combinations and Rayleigh check only. MRSM components are not concurrent. Member design remains open.',sha256={})
    def add(key,b):
        assert b'Users' not in b and b'@gmail' not in b, key
        meta['sha256'][key]=hashlib.sha256(b).hexdigest()
        z.writestr(zipfile.ZipInfo(key),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=3)
    target=destination/(layout+'_'+state+'_actions.zip')
    assert not target.exists()
    tmp=target.with_suffix('.partial')
    with zipfile.ZipFile(tmp,'w')as z:
        add('Combinations.csv',out.getvalue().encode())
        for name,p in sorted(files.items()):
            add(name,p.read_bytes())
        z.writestr(zipfile.ZipInfo('Manifest.json'),json.dumps(meta,indent=2,sort_keys=True))
    with zipfile.ZipFile(tmp)as z:
        for key,digest in meta['sha256'].items():
            assert hashlib.sha256(z.read(key)).hexdigest()==digest
    tmp.rename(target)
    print(target.name,counts,target.stat().st_size,hashlib.sha256(target.read_bytes()).hexdigest())
if __name__=='__main__':
    archive(Path(sys.argv[1]).resolve(),sys.argv[2],sys.argv[3],Path(sys.argv[4]))
