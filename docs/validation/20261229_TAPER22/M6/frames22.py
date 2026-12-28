"""Read-only member envelope replay. Run from the project checkout with the study folders next to it."""
import copy, csv, gzip, json, math, os, sys
from pathlib import Path
import psutil
if not __debug__:raise ValueError('Requires assertions')
if os.name=='nt': psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
def guard():
    import time
    for _ in range(30):
        if psutil.virtual_memory().available > 1.55*2**30: return
        time.sleep(3)
    raise RuntimeError('Wait for RAM before retrying')
guard()
home=Path(__file__).resolve().parent
out=home.parents[1]
sys.path.insert(0,str(out/'Cage17'))
import check as ck
def save(name,rows):
    with (home/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0] if rows else ['layout', 'beam', 'zone', 'z_m', 'legs', 'diameter_mm', 'baseline_mm', 'pitch_mm', 'V_kN', 'T_kNm', 'links', 'outer', 'pitch_use', 'flexure', 'mechanism', 'installed', 'approved'],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def method(k):
    if k=='ULS_GRAVITY':return 'Gravity'
    if k.startswith('FRAME25'):return 'Frame25_PD' if k.startswith('FRAME25_PD_') else 'Frame25'
    return '_'.join(k.split('_')[:2])
def audit(m):
    sec=out/'Cage17'/m
    ref,=ck.rows(sec/'FrameChecks.csv')
    path=sec/'CandidateSections.json.gz'
    assert ck.sha(path)==ref['section_sha256']
    detail=json.loads(gzip.decompress(path.read_bytes()))
    p,a,loc,receipt=ck.load(out/'Taper17',m)
    assert detail['model_sha256']==ref['model_sha256']==receipt['model_sha256']
    b,f=ck.beams(p,a,loc,detail)
    c,j,pm=ck.columns(p,a,loc,detail)
    stored={x['case']:x for x in ck.rows(sec/'Combinations.csv')}
    assert len(stored)==len(a.names)==41
    for i,k in enumerate(a.names):
        for u,name in [(f,'max_beam_moment'),(pm,'max_column_PM')]:
            assert math.isclose(u[i].max(),float(stored[k][name]),rel_tol=1.e-9)
    for k in dict.fromkeys(map(method,a.names)):
        sets=[i for i,n in enumerate(a.names) if method(n)==k]
        for kind,u,items in [('Beam flexure and torsion',f,b),('Column P-M-M',pm,c)]:
            i=max(sets,key=lambda i:u[i].max())
            z=int(u[i].argmax())
            el=items[z]
            beam=u is f
            level=round(el['z_m']/4) if beam else el['storey']
            assert not beam or math.isclose(level*4-.2*(level>=13)-.2*(level>=25),el['z_m'],abs_tol=1e-7)
            refonly='SLS' in k or k=='ESM_ULS'
            basis='SLS force sensitivity' if 'SLS' in k else 'ULS ESM comparison' if refonly else 'Strength screen'
            state=('Above reference' if refonly else 'Over screen') if u[i,z]>1 else ('Within reference' if refonly else 'Within screen')
            frame.append(dict(layout=m,method=k,group=kind,peak_use=u[i,z],critical=(el['beam']+' '+el['zone']) if beam else str(el['column']),
               storey=level,case=a.names[i],n_members=u.shape[1],above_one=int((u[sets].max(axis=0)>1).sum()),
               plate_mm='',basis=basis,status=state,model_sha256=ref['model_sha256']))
    for k in ('links','mechanism','outer','strength_use'):
        r=max(b,key=lambda x:x[k])
        print(m,k,r['beam'],r['zone'],r[k])
    for r,raw in zip(b,detail['beams'],strict=True):
        assert (r['beam'],r['zone'])==(raw['beam'],raw['zone'])
        if r['links']<.99 or raw['zone']!='MIDDLE':continue
        pitch=raw['hoops']['spacing_mm']
        for new in (pitch,pitch*.8):
            fresh=copy.deepcopy(raw)
            fresh['hoops']['spacing_mm']=new
            res=ck.beam_limits(fresh,r['V_kN'],r['T_kNm'])
            assert math.isclose(res['links'],r['links']*new/pitch)
            links.append(dict(layout=m,beam=r['beam'],zone=r['zone'],z_m=r['z_m'],legs=raw['hoops']['legs'],diameter_mm=raw['hoops']['hoop_mm'],
                   baseline_mm=pitch,pitch_mm=new,V_kN=r['V_kN'],T_kNm=r['T_kNm'],links=res['links'],outer=res['outer'],pitch_use=res['pitch_use'],
                   flexure=r['moment_use'],mechanism=r['mechanism'],installed=new==pitch,approved=False))
frame=[];links=[]
for name in ('M6',):audit(name)
assert len(frame)==14
save('FrameMethods.csv',frame)
save('LinkSensitivity.csv',links)
