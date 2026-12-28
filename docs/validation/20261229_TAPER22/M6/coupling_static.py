"""Replay M6 signed static coupling demand directly from source CSVs.
Per-end numerator uses max(abs(V), 2 abs(M)/span) / sin(a) + abs(P)/cos(a).
Check the triangle bound independently, preserving actual static signs and both endpoints.
No corresponding signed-history interpretation is available for spectral maxima.
"""
import csv,hashlib,math,os
from collections import defaultdict
from pathlib import Path
import psutil
if os.name=='nt': psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
base=Path(__file__).resolve().parent
out=base.parents[1]
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(name,items):
    with (base/name).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=items[0] if items else data[0],lineterminator='\n')
        w.writeheader()
        w.writerows(items)
def check(m):
    sections={x['beam']:x for x in rows(base/'Coupling.csv') if x['layout']==m}
    assert len(sections)==100
    raw=defaultdict(dict)
    for x in rows(base/'Sources.csv'):
        if not (x['layout']==m and x['action'].startswith('ESM_ULS_') and x['path'].endswith('/Native_Wall_Section_Actions.csv')):continue
        f=out/'Taper17/Cases'/m/x['path']
        assert sha(f)==x['sha256']
        sign='POS' if '_POS_' in x['action'] else 'NEG'
        assert '_'+sign+'_' in x['action']
        for a in rows(f):
            if a['kind']!='COUPLING_BEAM':continue
            assert a['scope']=='CONCURRENT_SIGNED_STATIC_ACTIONS' and x['action']==a['combination']
            key=(a['member'],a['cut'],x['grouped'])
            assert sign not in raw[key] and float(a['length_m'])==float(sections[a['member']]['span_m'])
            raw[key][sign]=tuple(float(a[k]) for k in ('P_kN','V_in_kN','M_in_kNm'))
    assert len(raw)==1600
    candidates=defaultdict(list)
    for (member,cut,case),pair in raw.items():
        s=sections[member]
        L,angle,steel=[float(s[k]) for k in ('span_m','angle_deg','steel_mm2')]
        def area(forces,deg=angle):
            P,V,M=map(abs,forces)
            a=math.radians(deg)
            return (max(V,2*M/L)/math.sin(a)+P/math.cos(a))*1000/(1.74*550)
        A,B=pair['POS'],pair['NEG']
        bound=tuple(max(abs(a),abs(b)) for a,b in zip(A,B))
        score=area(bound)/steel
        sign=max(pair,key=lambda k:area(pair[k]))
        P,V,M=pair[sign]
        assert score+1.e-10>=area(pair[sign])/steel
        data=dict(layout=m,member=member,storey=s['storey'],cut=cut,group=case,actual_case=case.replace('_PM_',f'_{sign}_'),
              P_kN=P,V_kN=V,M_kNm=M,governs='V' if abs(V)>2*abs(M)/L else '2M/L',
              bound_P_kN=bound[0],bound_V_kN=bound[1],bound_M_kNm=bound[2],steel_mm2=steel,
              signed_required_mm2=area(pair[sign]),bound_required_mm2=area(bound),
              signed_ratio=area(pair[sign])/steel,bound_ratio=score,angle_deg=angle,
              bound_at_extra_0p1_deg=area(bound,angle+.1)/steel,projected_cover_extra_0p1_mm=s['cover_plus_0p1_deg_mm'],
              model_adoption=False)
        candidates[member].append(data)
    envelope=[]
    for member,opts in candidates.items():
        for field in ('signed_ratio','bound_ratio'):
            record=max(opts,key=lambda x:x[field])
            envelope.append(dict(controls=field,**record))
    benchmark,=[x for x in rows(base/'ByMethod.csv') if x['layout']==m and x['group']=='Coupling diagonal groups' and x['method']=='ESM_ULS']
    bound=[x for x in envelope if x['controls']=='bound_ratio']
    signed=[x for x in envelope if x['controls']=='signed_ratio']
    assert sum(x['bound_ratio']>1 for x in bound)==int(benchmark['above_one'])
    assert math.isclose(max(x['bound_ratio'] for x in bound),float(benchmark['peak_use']),rel_tol=1.e-10)
    print(m,'signed max',max(x['signed_ratio'] for x in signed),'signed high',sum(x['signed_ratio']>1 for x in signed),'bound max',max(x['bound_ratio'] for x in bound))
    return envelope
if __name__=='__main__':
    if not __debug__:raise ValueError('Enable assertions')
    data=[x for name in ('M6',) for x in check(name)]
    save('CouplingStatic.csv',data)
    save('CouplingFlags.csv',[x for x in data if x['bound_ratio']>1])
