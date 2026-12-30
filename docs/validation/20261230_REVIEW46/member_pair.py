"""Join the paired checks by physical member. Inputs are immutable Review 45 and Study46 tables."""
from pathlib import Path
import csv, gzip, hashlib, io, math, json, collections, sys
if not __debug__: raise RuntimeError("Assertions required")
root=Path.cwd()
x=Path(__file__).resolve().parent
base=x/'Pair'
def read(f):
    op=gzip.open if f.suffix=='.gz' else open
    with op(f,'rt',encoding='utf-8-sig',newline='') as fp: return list(csv.DictReader(fp,strict=True))
def save(f,rr):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(rr[0]),lineterminator='\n')
    w.writeheader();w.writerows(rr)
    value=s.getvalue().encode()
    if f.exists():assert f.read_bytes()==value
    else:
        with f.open('xb')as fp:fp.write(value)
def sha(f):
    with f.open('rb')as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def evaluate():
    trial=['Base','A','B','C']
    series={n:read(base/(n+'Beams.csv.gz'))for n in trial}
    brace={n:read(base/(n+'Braces.csv'))for n in trial}
    indices=lambda t:[(r['beam'],r['zone'],r['method'])for r in t]
    assert all(indices(t)==indices(series['Base']) and len(set(indices(t)))==5334 for t in series.values())
    assert all([r['brace']for r in t]==[r['brace']for r in brace['Base']] for t in brace.values())
    details=root/'docs/validation/20261230_REVIEW45/Members/L5R40_M5_Kocaeli_XY_ULS_1/Details.csv.gz'
    assert sha(details)==next(r['sha256']for r in read(details.parents[2]/'Evidence.csv')if r['path']==details.relative_to(root).as_posix())
    old=collections.defaultdict(list)
    for r in read(details):
        if r['member']=='Beam':old[r['object'].split(' / ')[0],r['key']].append(float(r['ratio']))
    by_id=collections.defaultdict(list)
    for i,q in enumerate(series['Base']):
        if q['z_m'] in ('51.8','99.6'):by_id[q['beam']].append(i)
    members=[]
    for k in sorted(by_id,key=int):
        ii=by_id[k]; first=ii[0]
        b=series['Base'][first]
        mm=lambda n:int(float(series[n][first]['width_mm']))
        d=int(float(b['depth_mm']))
        rec=bool(float(b['unbalance_kN']))
        assert mm('A')==mm('B')==mm('C') and (mm('A')>mm('Base'))==rec
        assert all(int(float(series[n][i]['width_mm']))==mm(n) and float(series[n][i]['depth_mm'])==d for n in trial for i in ii)
        sample=dict(storey=13 if b['z_m']=='51.8' else 25,beam=k,receiver=int(rec),width_mm=mm('Base'),trial_mm=mm('A'),depth_mm=d)
        for n in trial:
            crit=max((series[n][i] for i in ii),key=lambda q:float(q['governing']))
            sample[n]=crit['governing']
            sample[n+'_case']=crit['method']+' '+crit['zone']
        for stat in ('beam_shear_torsion','beam_yield','beam_core','beam_cover'):
            sample['old_'+stat]=max(old[k,stat])
        members.append(sample)
    assert len(members)==60 and sum(m['receiver'] for m in members)==56
    assert {r['beam'] for r in members if not r['receiver']}=={'269','341','516','524'}
    for n in trial:
        for lev in (13,25):
            group=[u for u in members if u['storey']==lev and u['receiver']]
            chk,=[v for v in read(base/'Levels.csv') if v['trial']==n and int(v['storey'])==lev]
            assert len(group)==28 and float(chk['beam_peak'])==max(float(v[n])for v in group)
    save(base/'MemberPair.csv',members)
    legs=[]
    for i,row in enumerate(brace['Base']):
        s=dict(storey=13 if float(row['z_m'])==48 else 25,brace=row['brace'],segment=row['segment'],T_kN=row['tension_history_kN'],C_kN=row['compression_history_kN'])
        for n in trial:
            leg=brace[n][i]
            assert (s['T_kN'],s['C_kN'])==(leg['tension_history_kN'],leg['compression_history_kN'])
            s[n+'_T']=leg['tension_history_ref'];s[n+'_C']=leg['compression_history_ref']
        assert s['A_T']==s['Base_T'] and s['A_C']==s['Base_C']
        legs.append(s)
    assert len({r['brace']for r in legs})==112
    save(base/'LegPair.csv',legs)
    for n in trial:
        print(n,sum(float(u[n])>1 for u in members),sum(max(float(u[n+'_C']),float(u[n+'_T']))>1 for u in legs))
if __name__=='__main__':evaluate()
