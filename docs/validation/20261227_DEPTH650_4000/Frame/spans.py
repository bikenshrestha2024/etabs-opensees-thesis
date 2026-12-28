"""Variable-width beams grouped by support and by steel-brace function.

All seven layouts share each candidate cage schedule. One row per physical span
takes the worst of its zones. Smaller width checks retain the current forces,
capacity shear and bar depths. They are sizing indicators only. A revised beam
still needs new mass, stiffness, member actions and detailing.
"""
from collections import defaultdict
import math, json, argparse
import numpy as np
from audit import read, write, close, HERE

def stress_use(V,T,d,b):
    # IS 456 §§40,41.3. V kN already factored, T kNm, d and b mm.
    return (V+1600.*T/b)*1000./(4.*b*d)

def width_needed(V,T,d):
    # Positive root at the 4 MPa design ceiling.
    return (V+math.sqrt(V*V+4*.004*d*1600.*T))/(2.*.004*d)

def governing(analysis,capacity,imbalance):
    return ('analysis','capacity','imbalance')[int(np.argmax((analysis,capacity,imbalance)))]

from functools import lru_cache

@lru_cache(None)
def topology(layout,digest,omitted):
    # Store identifiers only, release the parsed mechanical model between layouts.
    from forces import rd,sha,register
    cases=HERE.parent/'Cases'
    path=cases/layout/'OpenSees_Complete_Model_Data_V118.json'
    assert sha(path)==digest==register(cases,layout)['model_sha256']
    p=json.loads(path.read_bytes())
    place={i:i for i,t in enumerate(p['frames'])if t['category']!='BRACE' or 'round_m'in t['properties']}
    assert len(p['frames'])-len(place)==omitted
    adjacent=rd.beside_braces(p,place)
    active,apex=set(),set()
    for q in rd.beam_zones(p,rd.brace_pulls(p,place)):
        if set(q['segments'])&adjacent:active.add(q['beam'])
        if 'apex_node'in q:
            assert q['beam'] in active
            apex.add(q['beam'])
    return frozenset(active),frozenset(apex)

def functions(folder):
    active=defaultdict(set)
    apex=defaultdict(set)
    for row in read(folder,'Sources'):
        layout=row['layout']
        a,b=topology(layout,row['model_sha256'],int(row['omitted_damper_hosts']))
        for key in a:active[key].add(layout)
        for key in b:apex[key].add(layout)
    return active,apex

def spans(folder):
    active,apex=functions(folder)
    spans=defaultdict(list)
    for r in read(folder,'Beams'):
        spans[r['beam']].append(r)
    assert len(spans)==750
    result=[]
    for b,rows in spans.items():
        assert len(rows) in (2,3)
        peak=max(rows,key=lambda r:float(r['tau_MPa']))
        storey=int(peak['storey'])
        wall=math.isclose(float(peak['sway_m']),5.05)
        role='apex' if b in apex else 'other_brace_adjacent' if b in active else 'wall_to_column' if wall else 'ordinary'
        L=5050 if wall else 4700
        # NBC 105:2025 Annex A §4.1.1, conservative clear length for the wall return.
        width=int(peak['width_mm'])
        D=int(peak['depth_mm'])
        assert width/D>.30 and 200<=width<=D<=1300 and 4*D<=L
        which=governing(*[float(peak[k+'_kN'])for k in ['analysis','capacity','pull']])
        B=0.
        upper=0.
        d_limit=0.
        for r in rows:
            d=min(float(r[k+'_d_mm'])for k in ['top','bottom'])
            V=float(r['design_kN'])
            T=float(r['T_kNm'])
            close(V,1.05*max(float(r[k+'_kN'])for k in ['analysis','capacity','pull']))
            close(stress_use(V,T,d,width),float(r['tau_MPa'])/4.)
            B=max(B,width_needed(V,T,d))
            Vupper=max(V,1.05*float(r['max_pull_kN']))
            close(stress_use(Vupper,T,d,width),float(r['max_pull_tau_MPa'])/4.)
            upper=max(upper,width_needed(Vupper,T,d))
            d_limit=max(d_limit,width_needed(V,T,D))
        result.append(dict(branch=folder.name,beam=b,storey=storey,role=role,
                           active_layouts=' '.join(sorted(active[b])),apex_layouts=' '.join(sorted(apex[b])),
                           wall_return=wall,clear_screen_mm=L,width_mm=width,depth_mm=D,b_over_D=width/D,D_over_clear=D/L,
                           zones=len(rows),shear_zone=peak['zone'],shear_cause=which,
                           analysis_kN=peak['analysis_kN'],capacity_kN=peak['capacity_kN'],imbalance_kN=peak['pull_kN'],
                           T_kNm=peak['T_kNm'],stress_MPa=float(peak['tau_MPa']),stress_use=float(peak['tau_MPa'])/4.,
                           peak_beam_use=max(float(r['use'])for r in rows),
                           flexure_use=max(float(r['flexure'])for r in rows),
                           pull_use=max(float(r['pull_use'] or 0)for r in rows),
                           upper_stress_use=max(float(r['max_pull_tau_MPa'])/4. for r in rows),
                           fixed_action_width_mm=B,upper_width_mm=upper,gross_depth_bound_mm=d_limit))
    return result

def distributions(data):
    out=[]
    for role in ['all','apex','other_brace_adjacent','wall_to_column','ordinary']:
        subset=[r for r in data if role=='all'or r['role']==role]
        if not subset:continue
        val=dict(branch=data[0]['branch'],role=role,spans=len(subset),zones=sum(q['zones']for q in subset))
        for key in ['stress_use','flexure_use','peak_beam_use','upper_stress_use']:
            values=np.array([q[key]for q in subset])
            val.update({f'{key}_{v}':float(np.quantile(values,t))for v,t in [('p50',.50),('p90',.9),('max',1.)]})
            if key=='stress_use':
                vals=np.histogram(values,bins=[0.,.5,.75,.90,.95,np.inf])[0].tolist()
                val.update(dict(zip(('below50','50_to_lt75','75_to_lt90','90_to_lt95','95_plus'),vals,strict=True)))
                val['above100']=int((values>1.).sum())
        for size in (600,650,700,750,800,850,875,900,950,1000,1050,1100):
            val[f'fixed_width_gt_{size}']=sum(q['fixed_action_width_mm']>size for q in subset)
        val.update(gross_depth_width_gt_800=sum(q['gross_depth_bound_mm']>800. for q in subset),
                   upper_width_gt_800=sum(q['upper_width_mm']>800. for q in subset),
                   upper_width_gt_900=sum(q['upper_width_mm']>900. for q in subset))
        high=max(subset,key=lambda r:r['stress_use'])
        val.update(peak_beam=high['beam'],peak_zone=high['shear_zone'],peak_floor=high['storey'],
                   peak_cause=high['shear_cause'],peak_MPa=high['stress_MPa'])
        out.append(val)
    assert sum(r['spans']for r in out[1:])==750
    return out

if __name__=='__main__':
    assert __debug__
    cli=argparse.ArgumentParser()
    cli.add_argument('branches',nargs='+',choices=('Base/Direct','Common/Direct','Common/AnnexB','Detail/AnnexB','Corner25/DirectPull','Corner25/YieldCap'))
    table=[]
    for name in cli.parse_args().branches:
        folder=HERE/name
        data=spans(folder)
        write(folder/'SpanWidths.csv',data)
        table.extend(dict(study=name,**rec) for rec in distributions(data))
        print(name,'verified',len(data),'spans',flush=True)
    write(HERE/'SpanRoles.csv',table)
