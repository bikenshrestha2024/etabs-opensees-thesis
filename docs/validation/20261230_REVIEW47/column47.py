"""Paired M5 column sensitivity. No frame-only analysis, new section or nonlinear solve."""
from pathlib import Path
import sys
import copy
import numpy as np
base=Path.cwd().parent/'outputs'
sys.path.insert(0,str(base/'Study46'))
import matched46 as z
from trials46 import guard

def amplify(a,indices,factor):
    """Retain original combinations. Add amplified axial and bending earthquake terms only."""
    if factor<=1 or not np.isfinite(factor) or not indices:
        raise ValueError("Invalid amplification or empty set")
    raised=[k for k,n in enumerate(a.names)if n.startswith(('ESM_ULS_','MRSM_ULS_'))]
    assert len(raised)==16 and len(a.names)==17
    b=copy.copy(a)
    b.names=list(a.names)+[str(factor)+'x '+a.names[k] for k in raised]
    b.signed=list(a.signed)+[a.signed[k] for k in raised]
    b.frame_g=np.concatenate([a.frame_g,a.frame_g[raised]])
    extra=a.frame_e[raised].copy()
    extra[:,indices,:,:]*=np.array([factor,1.,1.,1.,factor,factor])
    b.frame_e=np.concatenate([a.frame_e,extra])
    assert np.isfinite(b.frame_e).all()
    return b

def compare(key):
    guard()
    states,_=z.rsp.collect()
    pin,=[r for r in states if r['variant']==key]
    assert pin['spectrum']==pin['baseline']=='VERIFIED'
    folder=base/'Study46/BuildPair/EA'/key/'Cases/M5'
    p,a,loc,sources=z.load_actions(folder,pin)
    out=base/'Study46/Response'/('Frame_'+key)
    assert [v['sha256']for v in z.rows(out/'Sources.csv')]==[v['sha256']for v in sources]
    md,_,_,_,d,sec,_=z.init()
    D,T=(508,18) if key=='B' else (406.4,20)
    pp,aa,dd,_,_=z.frame_action(md,p,a,loc,d,sec,D,T,{1168:1375,1175:1375,1250:1400})
    factors=z.rd.brace_factors(pp,aa,loc)
    assert set(factors.values())=={2.75}
    columns=[loc[r['segment']]for r in dd['columns']]
    ids=sorted(set(columns)&set(factors))
    extended=amplify(aa,ids,2.75)
    from types import SimpleNamespace
    import gzip,csv
    with gzip.open(out/'Columns.csv.gz','rt',encoding='utf-8-sig')as fp:
        ref={int(i['column']):float(i['PM']) for i in csv.DictReader(fp)}
    rc=z.ck.rc
    result=[]
    for i,r in enumerate(dd['columns']):
        if columns[i] not in ids:
            continue
        pts=r['section_bar_centres_mm']
        cage=SimpleNamespace(area=r['steel_mm2'],curve=rc.interaction(1300,1300,[(650+y,rc.bar_area(dia)) for _,y,dia in pts],45.,550.))
        h=round(1000*pp['frames'][r['segment']]['length'])
        forces,where=extended.sets('frame',columns[i],[0,4,5])
        assert np.isfinite(forces).all() and h in (3800,4000)
        N,Y,Z=forces.T
        N=-N
        v=rc.column_use(cage,N,Y,Z,size=1300,edge=56,fck=45,fy=550,height_mm=h,curve=cage.curve)
        low,high=min(cage.curve[0]),max(cage.curve[0])
        outside=(N<low)|(N>high)
        assert np.array_equal(outside,~np.isfinite(v))
        before=v[where<17].max()
        assert np.isclose(before,ref[int(r['column'])],atol=1e-9,rtol=1e-9)
        j=int(np.argmax(np.maximum(low-N,N-high) if outside.any() else v))
        status='OUTSIDE_CURVE' if outside.any() else ('OVER' if v[j]>1 else 'WITHIN')
        result.append(dict(model=key,storey=r['storey'],column=r['column'],x_m=r['x_m'],y_m=r['y_m'],
                     ordinary_PM=before,conditional_PM='' if outside.any() else v[j],factor=2.75,
                     critical=extended.names[where[j]],N_kN=N[j],My_kNm=Y[j],Mz_kNm=Z[j],
                     curve_min_kN=low,curve_max_kN=high,status=status))
    assert len(result)==len(ids)
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    from collections import Counter
    checks=[]
    for key in 'AB':
        data=compare(key)
        print(key,len(data),max(r['conditional_PM'] or 0 for r in data),Counter((r['status'],r['storey'])for r in data if r['status']!='WITHIN'))
        checks.extend(data)
    target=Path(sys.argv[1])
    target.mkdir()
    z.write(target,'ColumnSensitivity.csv',checks)
