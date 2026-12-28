"""Recheck roof-case identity and resolve fixed and sliding ends. [REF Ends/README.md]"""
from pathlib import Path
from itertools import product
from collections import defaultdict
from functools import lru_cache
from math import isclose, hypot, pi, sqrt
import csv,json,sys
import numpy as np
OUT = Path(__file__).resolve().parent
BASE = OUT.parent
ROOT = BASE/'U800'
PRIOR = Path('docs/validation/20261227_UNIFORM800/Ends')
if not (PRIOR/'trial.py').is_file(): raise RuntimeError('Run from repository root')
sys.path.insert(0,str(PRIOR.resolve()))
import trial, fresh, head
from trial import read,trace,G,S,T,C,check
def save(name,rows):
    """Only write nonempty CSV tables to the designated output. [REF Ends/README.md]"""
    assert rows and name.isalnum()
    with (OUT/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def stations():
    """Validate new exports, match the unchanged embedding and choose sliding seats. [REF Ends/README.md]"""
    assert __debug__
    wd=read(BASE/'Build/Weights.csv')
    old=read(PRIOR/'Layouts.csv')
    assert len(wd)==len(old)==7 and {s['layout'] for s in wd}=={'M'+str(i) for i in range(7)}
    by={(r['layout'],r['brace']):r for t in ['Legs','Devices'] for r in read(PRIOR/(t+'.csv'))}
    layouts=[]
    output=[]
    columns=[]
    for idx,wgt in enumerate(wd):
        m=wgt['layout']
        parent,=[l for l in old if l['layout']==m]
        root=ROOT/m
        src=root/'OpenSees_Complete_Model_Data_V118.json'
        cfg=root/'OpenSees_Complete_Model_Config_V118.json'
        md=trace(src)
        cfgd=trace(cfg)
        d=json.loads(src.read_bytes())
        c=json.loads(cfg.read_bytes())
        assert md==wgt['model_sha256'] and md!=parent['trial_identity'] and d['config_sha256']==cfgd
        assert c['roof_trial']['parent']==parent['trial_identity'] and c['roof_trial']['roof_live_kPa']==1.5
        assert c['uniform_frame_trial']['use_column_faces'] and c['outrigger_layout']['variant']==m
        assert isclose(float(wgt['level25_roof_kN']),720) and float(wgt['level25_other_kN'])==0
        assert isclose(float(wgt['full_D_L_kN']),float(wgt['dead_kN'])+46800.)
        assert isclose(float(wgt['model_D_03L_kN']),float(wgt['dead_kN'])+46080*.3)
        for name,value in [('Live',46080.),('Roof Live',720.)]:
            assert isclose(-sum(v[2] for v in d['unfactored_patterns'][name].values()),value)
        props=read(root/'ETABS_OpenSees_Beam_Weight_Reconciliation.csv')
        assert len(props)==750 and isclose(sum(float(p['clear_length_m']) for p in props),3687.5)
        cols={}
        bars={}
        for f in d['frames']:
            category=f['category']
            if category=='BRACE':
                bars[f['object']]=f
            if category in ('BEAM','COLUMN'):
                assert (f['physical_width_m'],f['physical_depth_m'])==((.8,1.) if category=='BEAM' else (1.3,1.3))
            if category=='COLUMN':
                cols[tuple(f['nodes'])]=f['object']
        assert len(cols)==450
        wall=[r for r in d['shells'] if r['category']=='SHEAR WALL']
        assert sum(r['properties'].get('steel_plate_m')==.036 and r['properties']['material']=='M45' and r['properties']['thickness']==.6 for r in wall)==3200
        host={}
        if int(parent['FVD_reserved']):
            path=root/'09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio'/md/'Inverted_V_Review.json'
            res=json.loads(path.read_bytes())
            assert res['identity']['model_sha256']==md and res['identity']['config_sha256']==cfgd and not res['active']
            host={str(r['source_frame']):r for r in res['proposed']}
        assert len(host)==int(parent['FVD_reserved']) and len(bars)-len(host)==int(parent['CHS'])
        assert {o for lm,o in by if lm==m}==set(bars)
        layout=dict(layout=m,trial_identity=md,parent=parent['trial_identity'],config_sha256=cfgd,
              CHS=len(bars)-len(host),FVD_reserved=len(host),status='HOLD')
        layouts.append(layout)
        xyz={int(n):tuple(round(x,6) for x in p[:3]) for n,p in d['nodes'].items()}
        for obj,f in bars.items():
            row=by[m,obj]
            if obj in host:
                h=host[obj]
                i,j=h['node_i'],h['node_j']
                assert h['parameters']['Cd']==5200 and h['parameters']['alpha']==.4 and 'Cd' in row
            else:
                i,j=f['nodes']
                assert f['properties']['round_m']==[.4064,.02] and 'Cd' not in row
            x,y,z=xyz[i]
            a,b,top=xyz[j]
            dx,dy=(a-x)/3,(b-y)/3
            u=int(row['upper'])
            assert [i,j]==[int(row['foot']),int(row['apex'])] and xyz[u]==(x,y,top)
            assert isclose(top-z,3.8) and sorted([abs(dx),abs(dy)])==[0,1]
            assert (dx,dy,x,y,z)==tuple(float(row[k]) for k in ('dx','dy','x_m','y_m','z_m'))
            col=cols.get((i,u))
            assert bool(col)==(row['role']=='Column')
            # A wall must have a plated return in the direction opposite to the projection.
            seam=[]
            if not col:
                for r in wall:
                    p=[xyz[n] for n in r['nodes']]
                    if not all(z-1e-6<=w<=top+1e-6 and abs((a-x)*dy-(b-y)*dx)<1e-6 and
                               (a-x)*dx+(b-y)*dy<=1.e-6 for a,b,w in p):continue
                    edge=sorted(w for a,b,w in p if (a,b)==(x,y))
                    if len(edge)==2 and r['properties'].get('steel_plate_m')==.036:seam.append(edge)
                t=z
                for lo,hi in sorted(seam):
                    assert isclose(t,lo)
                    t=hi
                assert isclose(t,top),(m,obj,x,y,z,dx,dy,seam)
            # All sliding seats point into the wall or along a chain of seats from that wall.
            # Choose away from centre along each axis, except continuous belts which run in + axis sense.
            fixed=(dx<0 if y in (0,18) else dx*(12-x)>0) if dx else (dy<0 if x in (-6,0,24,30) else dy*(9-y)>0)
            assert col or not fixed
            g=trial.geometry(650 if col else 300,70 if col else 120,150 if col else 500)
            assert min(g[k] for k in ('middle_margin_mm','upper_return_mm','free_CHS_mm'))>0
            output.append(dict(layout=m,brace=obj,mode='FVD' if obj in host else 'CHS',role=row['role'],column=col,
                      foot=i,upper=u,apex=j,x_m=x,y_m=y,z_m=z,dx=dx,dy=dy,fixed=int(fixed),plated_segments=len(seam),**g))
    assert len(output)==376
    for r in output:
        pair,=[k for k in output if k['layout']==r['layout'] and k['apex']==r['apex'] and k!=r]
        assert r['fixed']+pair['fixed']==1 and r['mode']==pair['mode']
        assert r['dx']==-pair['dx'] and r['dy']==-pair['dy']
        r['opposite']=pair['brace']
    for (m,n),gr in group(output).items():
        for axis in ('dx','dy'):assert sum(r['fixed'] for r in gr if r[axis])<=1
    return layouts,output
def group(rows):
    """Group by actual transfer point without adding fictitious devices. [REF Ends/README.md]"""
    d=defaultdict(list)
    for r in rows:d[r['layout'],r['foot']].append(r)
    return d
if __name__=='__main__':
    l,r=stations()
    save('Layouts',l)
    save('Ports',r)
    print('Verified',len(r),'legs',len(group(r)),'receivers')
    print('Role totals',[(t,sum(gr[0]['role']==t for gr in group(r).values())) for t in ['Column','Wall']])
