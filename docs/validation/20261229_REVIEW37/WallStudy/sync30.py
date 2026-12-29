"""Compare signed simultaneous samples with the independent plate extrema.

The N, M and V maxima are untimed. Never infer all-step coincidence from a
timestamp belonging to the total wall shear or from a rounded sample value.
Every sensitivity uses forces from the P36 model, even for a thicker gauge.
"""
import os
import psutil
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
from collections import defaultdict,Counter
import math, gzip, json, hashlib, struct
import numpy as np
from bounds30 import base as here, repo, rows, read, sha, folder, write, calc
assert __debug__

def key(r):return r['run'],r['pier'],float(r['z_m'])
def decoded(path):return json.loads(gzip.decompress(path.read_bytes()))
cuts=decoded(here/'AllStepBounds.json.gz')
old=decoded(here.parents[1]/'Study36/WallStudy/AllStepBounds.json.gz')
index={key(x):x for x in cuts}
assert len(index)==len(cuts) and len(old)==14625 and all(index[key(r)]==r for r in old)
checks=defaultdict(list)
for c in cuts:
    if c['lower_fy_bound'] is not None and c['lower_fy_bound']>1:
        assert c['Preview_bound']<=c['lower_fy_bound']
        checks[c['run']].append(c)
sources={(r['run'],r['file'].split('/')[-1]):r for r in rows(here/'WallSources.csv')}
native={r['run']:r for r in rows(here/'CutSources.csv')}
cases={r['run']:r for r in rows(here.parent/'Composite/Windows.csv')}
limits={(r['run'],int(r['assumed_MPa'])):float(r['peak']) for r in rows(here/'WallSensitivity.csv') if r['profile']=='third50'}
cache=here.parents[1]/'Study36/WallStudy'
summary=rows(cache/'PlateCoincidence.csv')
traces=decoded(cache/'PlateSamples.json.gz')
oldcases={r['run']for r in old}
for r in summary:
    for k in ('upper_345','upper_335','sample_345','sample_335'):r[k]=float(r[k])
assert {key(r):r['trace_sha256']for r in summary}=={key(r):r['sha256']for r in traces}
for name,items in checks.items():
    if name in oldcases:
        assert {key(r)for r in items}=={key(r)for r in summary if r['run']==name}
        continue
    run=cases[name]
    d=folder(run)
    assert sha(d/'Member_History_Index.json')==run['index_sha256']==sources[name,'Member_History_Index.json']['sha256']
    assert sha(d/'Wall_Pier_Section_Forces.json')==run['section_sha256']==native[name]['sha256']
    ix=read(d/'Member_History_Index.json')
    g,=[r for r in ix['groups']if r['category']=='PIER']
    assert g['channels'][6:9]==['V_PLATE_kN','N_PLATE_kN','M_PLATE_kNm']
    pos={(x.rsplit('@',1)[0],float(x.rsplit('@',1)[1])):1+g['first']+i*len(g['channels'])+6 for i,x in enumerate(g['members'])}
    assert len(pos)==375 and ix['first_column']=='time_s'
    rec=sources[name,ix['data']]
    path=d/ix['data']
    assert path.stat().st_size==int(rec['bytes'])==int(run['samples'])*ix['columns']*4
    # Read only the selected small sections of each existing history.
    a=np.memmap(path,mode='r',dtype='<f4').reshape(-1,ix['columns'])
    times=a[:,0].astype('d')
    assert times[0]==0 and np.all(np.diff(times)>0) and len(times)<int(run['states'])
    start=float(rec['start_s'])
    def when(i):return round(start+times[i],6)
    sections={(j['pier'],j['z_m']):j for j in read(d/'Wall_Pier_Section_Forces.json')['cuts']}
    for b in items:
        k=(b['pier'],b['z_m'])
        i=pos[k]
        vector=a[:,i:i+3].astype('d')
        assert np.isfinite(vector).all()
        labels=['plate_shear_kN','plate_vertical_kN','plate_moment_kNm']
        for j,field in enumerate(labels):
            lo,hi=map(np.float32,sections[k][field])
            assert lo<=vector[:,j].min() and hi>=vector[:,j].max()
        peaks=np.argmax(abs(vector),axis=0)
        raw=np.column_stack([times,vector]).astype('<f4').tobytes()
        digest=hashlib.sha256(raw).hexdigest()
        traces.append(dict(run=name,pier=b['pier'],z_m=b['z_m'],start_s=start,
                           sha256=digest,series=np.column_stack([times,vector]).tolist()))
        row=dict(layout=run['layout'],earthquake=run['earthquake'],direction=run['direction'],part=run['part'],
                 storey=b['storey'],pier=b['pier'],z_m=b['z_m'],L_mm=b['L_mm'],trial_mm=b['t_mm'],
                 every_state_count=run['states'],sample_count=len(times),sample_interval_s=ix['step_s'],
                 peak_sample_V_s=when(peaks[0]),peak_sample_N_s=when(peaks[1]),peak_sample_M_s=when(peaks[2]),
                 upper_345=b['Preview_bound'],upper_335=b['lower_fy_bound'],above_345=b['Preview_bound']>1)
        for y in (345,335):
            score=[calc(v,n,m,b['t_mm'],b['L_mm'],y) for v,n,m in vector]
            j=int(np.argmax(score))
            peak=score[j]
            assert peak<=row['upper_'+str(y)]+1e-6 and peak<=limits[name,y]+1.e-9
            row.update({f'sample_{y}':peak,f'record_{y}_s':when(j),f'V_{y}_kN':vector[j,0],
                        f'N_{y}_kN':vector[j,1],f'M_{y}_kNm':vector[j,2]})
        summary.append(dict(**row,trace_sha256=digest,run=name))
    del a
assert len(summary)==len({key(r) for r in summary})==sum(len(v) for v in checks.values())
write(here/'PlateCoincidence.csv', sorted(summary,key=lambda r:-r['upper_345']))
(here/'PlateSamples.json.gz').write_bytes(gzip.compress(json.dumps(traces,separators=(',',':'),allow_nan=False).encode(),mtime=0))
for r in decoded(here/'PlateSamples.json.gz'):
    assert hashlib.sha256(np.asarray(r['series'],dtype='<f4').tobytes()).hexdigest()==r['sha256']
for y in (345,335):
    a=[r for r in summary if r[f'upper_{y}']>1]
    print('Upper bounds above one, MPa',y,len(a),Counter(r['storey'] for r in a),
          'largest corresponding synchronized sample',max(r[f'sample_{y}'] for r in a),
          'same first sampled absolute N, M and V peaks',sum(r['peak_sample_N_s']==r['peak_sample_M_s']==r['peak_sample_V_s'] for r in a))
