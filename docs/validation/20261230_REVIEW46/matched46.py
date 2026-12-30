"""Use a completed spectrum only. Never substitute the parent histories in new ratios."""
import sys, os, json, csv, math, argparse
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here/'Response')]
import response46 as rsp
from trials46 import init,frame_action,write,rd,ck,sha,read,split,rows
from check42 import frame40,headers
if not __debug__:raise RuntimeError("Enable assertions")

def load_actions(folder,pin):
    frames=frame40.geom(ck.data(folder))
    assert sha(ck.data(folder))==pin['model_sha256'] and sha(ck.config(folder))==pin['config_sha256']
    cases={};sources=[]
    for typ,top in [('ESM','03_ESM'),('MRSM','05_MRSM')]:
        for meta in sorted((folder/top/'RUNS/LINEAR_FOUNDATION_ULS').glob('*/*/02_RESULTS/Linear_Combination_Source.json')):
            key=meta.parents[2].name
            assert key not in cases
            cases[key]=meta.parent; r=read(meta)
            assert all(pin[k]==r[k]for k in ('model_sha256','config_sha256'))
            assert r['wall_concrete']=='BESIDE_PLATE' and r['coupling_beam_basis']=='TBI' and len(set(r['physical_supports']))==32
            assert not r['damper_hosts_left_out']
            if typ=='MRSM':
                m=r['modal']
                assert min(m['mass_percent'].values())>=90 and m['modes_recovered']==m['modes']==96
            for name in [meta.name,'Native_Member_Component_Envelopes.csv' if typ=='MRSM' else 'Native_Member_Actions.csv','Native_Wall_Section_Actions.csv']+(['Native_Member_Gravity_1.0D_0.5L.csv'] if key=='ULS_GRAVITY' else []):
                f=meta.with_name(name)
                sources.append(dict(model=pin['model_sha256'],combination=key,path=f.relative_to(folder).as_posix(),sha256=sha(f)))
    assert len(cases)==33 and len(sources)==100
    a=rd.Actions(cases)
    loc=rd.member_places(frames,a)
    assert set(loc)==set(range(3862)) and len(a.names)==17
    assert all(np.isfinite(v).all() for v in (a.frame_g,a.frame_e,a.wall_g,a.wall_e,a.shear_gravity))
    a.pulls=rd.brace_pulls(frames,loc)
    a.adjacent={}
    return frames,a,loc,sources

def evaluate(key):
    lines,proof=rsp.collect()
    pin,=[p for p in lines if p['variant']==key]
    if (pin['baseline'],pin['spectrum'])!=('VERIFIED','VERIFIED'):
        raise SystemExit('Pending verified gravity, modal and spectrum receipts for '+key)
    parent=key=='L5R40'
    folder=(rsp.CONTROL if parent else here/'BuildPair/EA'/key)/'Cases/M5'
    md,p0,a0,l0,d,sec,files=init()
    p,a,loc,sources=load_actions(folder,pin)
    assert p['nodes']==p0['nodes'] and p['shells']==p0['shells']
    D,T=(508,18)if key=='B'else (406.4,20)
    widths={}if parent else {1168:1375,1175:1375,1250:1400}
    # frame_action also produces an old history sensitivity. Drop it before any evaluation or output.
    pp,aa,dd,beam,legs=frame_action(md,p,a,loc,d,sec,D,T,widths)
    braces=[{k:v for k,v in leg.items() if '_history_' not in k}for leg in legs]
    for b in dd['beams']:
        assert all(frame40.physical(p['frames'][i])==(b['width_mm'],b['depth_mm'])for i in b['segments'])
    assert all(v['properties']['round_m']==[D/1000,T/1000]for v in p['frames'] if v['category']=='BRACE')
    columns,joints,pm=ck.columns(pp,aa,loc,dd)
    h=[]
    for method in ('Gravity','ESM','MRSM'):
        sub,_=split(aa,method)
        h += [dict(r,method=method)for r in headers(sub,method)]
    assert len(columns)==450 and len(joints)==900 and len(h)==600
    metrics=dict(variant=key,model=pin['model_sha256'],receivers_over=len({v['beam']for v in beam if v['unbalance_kN'] and v['governing']>1}),
        beam_max=max(v['governing']for v in beam),beam_shear=max(v['tau_MPa']/4 for v in beam),
        apex_max=max(v['mechanism']for v in beam),brace_max=max(v['use']for v in braces),
        column_max=max(max(v['strength_use'],v['supplemental'])for v in columns),
        scwb_reviews=sum(v['SCWB']=='review'for v in joints),header_reference=max(v['ratio']for v in h))
    if parent:
        assert metrics['receivers_over']==4 and math.isclose(metrics['beam_shear'],1.025476911890649)
        assert [r['sha256']for r in sources]==[v['sha256']for v in files]
    return dict(Summary=[metrics],Sources=sources,Beams=beam,Braces=braces,Columns=columns,Joints=joints,Headers=h)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('key',choices=['L5R40','A','B'])
    ap.add_argument('--save',action='store_true')
    arg=ap.parse_args()
    results=evaluate(arg.key)
    if arg.save:
        dest=here/'Response'/('Frame_'+arg.key)
        dest.mkdir()
        for k,v in results.items():write(dest,k+('.csv'if k in ('Summary','Sources')else '.csv.gz'),v)
    print(results['Summary'][0])