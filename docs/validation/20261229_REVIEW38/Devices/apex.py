"""Project simultaneous signed FVD forces at each top node from reviewed traces."""
from pathlib import Path
import sys,csv,os,ast,json,math,hashlib,collections
if not __debug__:raise RuntimeError('Enable assertions')
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'): os.environ[key]='1'
import numpy as np
t=Path(sys.argv[1])
src=Path('../outputs/Depth650_4000')
def read(f):
    with f.open(encoding='utf-8-sig',newline='')as inp:return list(csv.DictReader(inp))
def sha(f):
    with f.open('rb')as inp:return hashlib.file_digest(inp,'sha256').hexdigest()
receivers=read(src/'Build/JointMap.csv')
devices=read(t/'Devices.csv')
results=[]
for h in read(t/'Evidence.csv'):
    layout=h['layout']
    if layout not in ('M2','M4','M6'):continue
    base=src/'Cases'/layout/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER'/h['run']
    folder=base/'NONLINEAR_RC'/h['direction']
    trace=folder/'Device_Accepted_Step_History.csv'
    script=folder/'Direct_OpenSeesPy_Model.py'
    assert sha(trace)==h['Device_Accepted_Step_History_sha256'] and sha(script)==h['Direct_OpenSeesPy_Model_sha256']
    assert sha(base/'Inputs.json')==h['Inputs_sha256']
    inp=json.loads((base/'Inputs.json').read_bytes())
    tags={d['tag']:d for d in inp['devices']}
    nodes={}
    with script.open('r',encoding='utf8')as fd:
        for line in fd:
            if line.startswith('ops.node('):
                items=ast.literal_eval(line[line.index('('):line.rindex(')')+1]);nodes[items[0]]=np.array(items[1:4])
    raw=np.loadtxt(trace,delimiter=',',skiprows=1,usecols=(0,1,6),encoding='utf8').reshape(-1,len(tags),3)
    time=raw[:,0,0]+inp['plan']['start_s']
    a=collections.defaultdict(list)
    for i,tag in enumerate(raw[0,:,1]):
        d=tags[tag]
        v=nodes[d['node_j']]-nodes[d['node_i']]
        a[d['node_j']].append((d,v/math.hypot(*v),raw[:,i,2]))
    keys={k:h[k]for k in ('layout','motion','direction','part')}
    for apex,legs in sorted(a.items()):
        assert len(legs)==2
        (j,v1,f1),(k,v2,f2)=legs
        assert j['bay']==k['bay'] and j['storey']==k['storey'] and j['axis']==k['axis']
        assert np.allclose(v1[:2],-v2[:2]) and abs(v1[2]-v2[2])<1e-7
        floor=j['storey'];axis=j['axis']
        frames={j['source_frame'],k['source_frame']}
        receiver,=[b for b in receivers if b['layout']==layout and int(b['level'])==floor and set(b['FVD_inline'].split(','))==frames and b['axis']==axis]
        ax=0 if axis=='X' else 1
        H=-v1[ax]*f1-v2[ax]*f2
        Z=-v1[2]*f1-v2[2]*f2
        V=np.hypot(H,Z)
        assert np.allclose(H,v1[ax]*(f2-f1)) and np.allclose(Z,-v1[2]*(f2+f1))
        i=np.argmax(V);iz=np.argmax(abs(Z));ih=np.argmax(abs(H))
        scale=(5370 if floor==13 else 5030)/5200 if layout=='M6'else 1
        results.append(dict(**keys,storey=floor,axis=axis,bay=j['bay'],beam=receiver['span'],apex=apex,tag1=j['tag'],tag2=k['tag'],
            record_s=time[i],F1_at_R_kN=f1[i],F2_at_R_kN=f2[i],H_at_R_kN=H[i],Z_at_R_kN=Z[i],peak_R_kN=V[i],
            peak_abs_H_kN=abs(H[ih]),at_H_s=time[ih],peak_abs_Z_kN=abs(Z[iz]),at_Z_s=time[iz],H_at_Z_kN=H[iz],
            scaled_R_kN=scale*V[i]if layout=='M6' else '',scaled_abs_Z_kN=scale*abs(Z[iz])if layout=='M6' else '',basis='Conditional tension-positive basicForce. Device pair only.'))
assert 2*len(results)==len(devices)
if not (t/'Apex.csv').exists():
    with (t/'Apex.csv').open('x',newline='',encoding='utf8')as out:
        w=csv.DictWriter(out,list(results[0]),lineterminator='\n');w.writeheader();w.writerows(results)
else:assert read(t/'Apex.csv')==[{k:str(v)for k,v in r.items()}for r in results]
print(len(results),'apex-window pairs')
