"""Envelope independent plate maxima as conservative bounds on the P36 records. No new solve."""
import csv, json, hashlib, math, gzip, os, sys
from collections import Counter, defaultdict
from pathlib import Path
assert __debug__
repo=Path.cwd()
assert (repo/'components/model/run_all_checks.py').is_file()
out=repo.parent/'outputs'
base=Path(__file__).resolve().parent
dest=evidence=base
live=out/'Depth650_4000/Cases'
prev=base.parent/'Progress'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def save(p,data):
    p.write_bytes((json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
def write(p,data):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def same(a,b,eps=1e-8):
    assert math.isclose(float(a),float(b),rel_tol=eps,abs_tol=eps),(a,b)
def calc(v,n,m,t,L,fy):
    """Project in-plane interaction only, for kN, kNm, mm and MPa."""
    strength=.9*fy*t*L/1000
    shear=abs(v)/(.6*strength)
    r=1-3*(v/strength)**2
    if r<=0:return math.inf
    reduced=strength*math.sqrt(r)
    return max(shear,(n/reduced)**2+4000*abs(m)/(L*reduced))
def folder(r):
    return live/r['layout']/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/r['run']/'NONLINEAR_RC'/r['direction']
def gauge(level):return (55,55,50,45,40)[level-1] if level<=5 else 36
def envelope():
    cases=rows(prev/'Windows.csv')
    assert len(cases)==len({r['run']for r in cases})>31
    index={(r['run'],r['pier'],float(r['z_m'])):r for r in rows(base.parent/'Composite/Cuts.csv')}
    assert len(index)==375*len(cases)
    samples={r['run']:r for r in rows(base/'WallTrial.csv')}
    sources=[]; bounds=[]; cuts=[]; ledger=[]
    cache=base.parents[1]/'Study36/WallStudy'
    prior=defaultdict(list)
    oldsrc={r['run']:r for r in rows(cache/'CutSources.csv')}
    oldwin={r['run']:r for r in rows(cache/'WindowBounds.csv')}
    for r in json.loads(gzip.decompress((cache/'AllStepBounds.json.gz').read_bytes())):prior[r['run']].append(r)
    assert prior.keys()==oldsrc.keys()==oldwin.keys() and len(prior)+1==len(cases)
    for c in cases:
        name=c['run']; d=folder(c)
        if name in prior:
            assert oldsrc[name]['model_sha256']==c['model_sha256'] and len(prior[name])==375
            for t in prior[name]:
                j=index.pop((name,t['pier'],t['z_m']))
                same(t['total_abs_kN'],j['all_step_total_abs_kN']);same(t['V_abs_kN'],j['all_step_plate_abs_kN']);same(t['P36_whole'],j['screen_ratio'])
            oldwin[name]['with_NMV']=int(oldwin[name]['with_NMV'])
            bounds.append(oldwin[name]);sources.append(oldsrc[name]);cuts.extend(prior[name])
            continue
        path=d/'Wall_Pier_Section_Forces.json'
        native=read(path)
        assert len(native['cuts'])==375
        assert sha(d.parent.parent/'Inputs.json')==c['inputs_sha256']
        design=read(d.parent.parent/'Reinforcement_Design.json')
        assert design['model_sha256']==c['model_sha256']
        wall={r['pier']:r for r in design['walls']}
        sources.append(dict(run=name,sha256=sha(path),model_sha256=c['model_sha256'],samples=native['samples']))
        sub=[]
        for raw in native['cuts']:
            pier=raw['pier'];z=raw['z_m']
            j=index.pop((name,pier,z))
            width=wall[pier]['length_mm']
            story=int(j['storey']);T=gauge(story)
            assert int(j['states'])==native['samples'] and wall[pier]['plate_mm']==36
            total=max(map(abs,raw['shear_kN']))
            v=max(map(abs,raw['plate_shear_kN']))
            same(total,j['all_step_total_abs_kN']);same(v,j['all_step_plate_abs_kN'])
            ratio=1.3*total/(.9*.6*345*width*36/1000)
            same(ratio,j['screen_ratio'])
            row=dict(run=name,storey=story,pier=pier,z_m=z,L_mm=width,t_mm=T,total_abs_kN=total,V_abs_kN=v,
                     N_abs_kN=None,M_abs_kNm=None,P36_whole=ratio,Preview_whole=ratio*36/T,P36_bound=None,
                     Preview_bound=None,lower_fy_bound=None)
            if 'plate_vertical_kN' in raw and 'plate_moment_kNm' in raw:
                n=max(map(abs,raw['plate_vertical_kN']));m=max(map(abs,raw['plate_moment_kNm']))
                row.update(N_abs_kN=n,M_abs_kNm=m,P36_bound=calc(v,n,m,36,width,345),
                           Preview_bound=calc(v,n,m,T,width,345),lower_fy_bound=calc(v,n,m,T,width,335))
                assert all(math.isfinite(row[k]) for k in ('P36_bound','Preview_bound','lower_fy_bound'))
            sub.append(row)
        assert len({(r['pier'],r['z_m']) for r in sub})==375
        cuts.extend(sub)
        usable=[r for r in sub if r['P36_bound']!=None]
        assert len(usable)==(375 if int(samples[name]['channels'])>=3 else 0)
        best=max(sub,key=lambda r:r['P36_whole'])
        info=dict(layout=c['layout'],event=c['earthquake'],direction=c['direction'],part=c['part'],
                  cuts=len(sub),with_NMV=len(usable),screen_pier=best['pier'],P36_whole=best['P36_whole'],
                  trial_whole=max(r['Preview_whole']for r in sub),sample_P36=None,bound_P36=None,
                  bound_345=None,bound_335=None,location_345=None,run=name)
        if usable:
            peak=max(usable,key=lambda r:r['Preview_bound'])
            info.update(sample_P36=float(samples[name]['p36']),bound_P36=max(r['P36_bound'] for r in usable),
                        bound_345=peak['Preview_bound'],bound_335=max(r['lower_fy_bound']for r in usable),
                        location_345=peak['pier']+'@'+str(peak['z_m']))
            assert info['sample_P36']<=info['bound_P36']+1e-6
        bounds.append(info)
    assert not index and sum(r['with_NMV']for r in bounds)==375*(len(cases)-6)
    write(dest/'WindowBounds.csv',bounds)
    write(evidence/'CutSources.csv',sources)
    with (evidence/'AllStepBounds.json.gz').open('wb') as file:
        file.write(gzip.compress(json.dumps(cuts,separators=(',',':'),allow_nan=False).encode(),mtime=0))
    for level in range(1,26):
        items=[r for r in cuts if r['storey']==level and r['P36_bound']!=None]
        entry=dict(storey=level,trial_mm=gauge(level),cuts=len(items))
        for fy,field in [(345,'Preview_bound'),(335,'lower_fy_bound')]:
            peak=max(items,key=lambda t:t[field])
            def fits(r,t):
                s=1.3*r['total_abs_kN']*1000/(.9*.6*fy*r['L_mm']*t)
                return s<=1 and calc(r['V_abs_kN'],r['N_abs_kN'],r['M_abs_kNm'],t,r['L_mm'],fy)<=1
            required=next(t for t in range(36,121) if all(fits(r,t) for r in items))
            entry.update({f'upper_{fy}':peak[field],f'over_{fy}':sum(r[field]>1 for r in items),
                          f'min_integer_{fy}_mm':required,f'run_{fy}':peak['run'],
                          f'cut_{fy}':peak['pier']+'@'+str(peak['z_m'])})
        ledger.append(entry)
    write(dest/'FloorBounds.csv',ledger)
    print('Total',len(cuts),'peak bounds',[(k,max(r[k]for r in cuts if r[k]!=None))for k in ('P36_whole','Preview_whole','Preview_bound','lower_fy_bound')])
    print([(r['storey'],r['min_integer_345_mm'],r['min_integer_335_mm'])for r in ledger[:7]])


if __name__=='__main__': envelope()
