"""Compare 4.7 m clear-span receivers under archived Preview50 actions.
No analysis model, queue or solver is written or run. Use python -B.
[REF tools/preview50_sizing/README.md]
"""
import os,sys,math,gzip,json,gc,csv,hashlib
from pathlib import Path
if not __debug__: raise RuntimeError('Assertions required')
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
import psutil
if os.name=='nt': psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else: os.nice(15)
sys.path.insert(0,str(Path.cwd()))
from tools.preview50_sizing import replay as rp, cages
from components.nonlinear_time_history import depth650_sections as dp
import numpy as np
out,dest=map(Path,sys.argv[1:3])
ref=out/'Study33/Cages'
original={s['layout']:s for s in rp.read(ref/'Summary.csv')}
frozen=rp.REPORTS/'REVIEW_35/Inputs.csv'
keys=['beam','zone','width_mm','depth_mm','z_m','capacity_kN','unbalance_kN','pull_shear_kN','mechanism','moment_use','critical_flex','V_direct_kN','V_kN','T_kNm','tau_MPa','links','outer','pitch_use','strength_use']
def check(layout):
    rp.guard()
    ck,p,a,loc,cage,used=rp.inputs(out,layout)
    assert used==[z for z in rp.read(frozen) if z['layout']==layout] and len(used)==49
    file=ref/layout/'FrameSections.json.gz'
    assert rp.sha(file)==original[layout]['frame_sha256']
    f=json.loads(gzip.decompress(file.read_bytes()))
    assert f['trial']=='F' and f['preview50_model_sha256']==used[0]['model_sha256']
    sel={(r['beam'],r['zone']) for r in f['beams'] if r['width_mm']==r['depth_mm']==1250 and math.isclose(r['clear_m'],4.7)}
    ids={i for i,k in sel}
    assert len(ids)==36 and len(sel)==108 and not ids.intersection(('287','295','321','331'))
    assert all(sum(r['z_m']==z and r['beam']in ids for r in f['beams'])==54 for z in [51.8,99.6])
    net=ck.rd._joints(p,f['beams'])
    touched={(node,'XY'[axis])for node,axes in net.items()for axis,side in axes.items() if any(r['beam'] in ids for r in side.values())}
    assert sum(r['beam']in ids for axes in net.values() for side in axes.values()for r in side.values())==72
    source.append(dict(layout=layout,combinations=49,model=used[0]['model_sha256'],frame=rp.sha(file),review35_inputs=rp.sha(frozen)))
    for size in [1150,1175]:
        rp.guard()
        detail=json.loads(gzip.decompress(file.read_bytes()))
        positions={};gaps={}
        head=dict(layout=layout,size_mm=size)
        for r in detail['beams']:
            key=(r['beam'],r['zone'])
            if key in sel:
                assert r['top']==[5,40,1] and r['bottom']==[13 if key[1]=='MIDDLE' else 5,40,1]
                assert r['hoops']==dict(legs=8,hoop_mm=16,spacing_mm=75)
                rp.change(ck.rc,r,r['top'][0],r['bottom'][0],40,size,size)
                positions[key],gaps[key]=cages._bars(dp._beam(r,25))
            else:
                positions[key]=f['beam_bar_centres_mm']['_'.join(key)]
        conflicts=cages._joint_screen(p,detail,positions,sel)
        assert sum(r['other']=='Column below' for r in conflicts)==72
        if layout=='M5':
            project.extend({**head,**r}for r in conflicts)
        else:
            assert conflicts==[{k:v for k,v in z.items() if k not in head} for z in project if z['size_mm']==size]
        b,u=ck.beams(p,a,loc,detail)
        col,joints,v=ck.columns(p,a,loc,detail)
        assert np.isfinite(u).all() and np.isfinite(v).all()
        sub=[]
        for i,r in enumerate(b):
            key=(r['beam'],r['zone'])
            if key not in sel: continue
            z=detail['beams'][i]
            assert key==(z['beam'],z['zone'])
            row={**head,**{k:r[k]for k in keys},'reference_D_mm':1175,'side_bars':str(z['side']),'clear_bar_mm':gaps[key],
                 'effective_mm':z['top_effective_mm'],'hog_kNm':z['Mr_hogging_kNm'],'sag_kNm':z['Mr_sagging_kNm'],
                 'max_use':max(r['strength_use'],r['pitch_use'])}
            for group in dict.fromkeys(map(rp.label,a.names)):
                ix=[j for j,s in enumerate(a.names)if rp.label(s)==group]
                row['flex_'+group]=float(u[ix,i].max())
            records.append(row)
            sub.append(row)
        assert len(sub)==108
        changed=[r for r in joints if (r['node'],r['axis']) in touched]
        assert len(changed)==len(touched)
        joint_rows.extend({**head,**r} for r in changed)
        levels=[r for r in changed if not r['roof']]
        all_levels=[r for r in joints if not r['roof']]
        worst=max(sub,key=lambda r:r['max_use'])
        sc=min(levels,key=lambda r:r['ratio'])
        sc2=min(all_levels,key=lambda r:r['ratio'])
        def peak(k):
            return max(r[k]for r in sub)
        result=dict(**head,clear_span_mm=4700,depth_reserve_mm=1175-size,beam_zones=len(sub),over=sum(r['max_use']>1 for r in sub),
          flexure=peak('moment_use'),apex=max((r['mechanism']for r in sub if r['unbalance_kN']),default=None),
          stress=peak('tau_MPa')/4,links=peak('links'),outer=peak('outer'),pitch=peak('pitch_use'),max_use=worst['max_use'],
          beam=worst['beam'],zone=worst['zone'],joint_axes=len(changed),roof_waivers=len(changed)-len(levels),
          changed_SCWB=sc['ratio'],changed_node=sc['node'],changed_axis=sc['axis'],all_SCWB=sc2['ratio'],all_node=sc2['node'],all_axis=sc2['axis'],
          SCWB_over=sum(r['ratio']<=1.2 for r in all_levels),joint_links=max(r['link_use']for r in joints),
          all_col_PM=max(r['PM']for r in col),all_col_use=max(max(r['strength_use'],r['supplemental'])for r in col),
          unresolved_projections=sum(r['review']=='Projected overlap'for r in conflicts),min_bar_clear_mm=min(gaps.values()))
        summary.append(result)
        print(layout,size,round(result['max_use'],6),result['beam'],result['over'],round(sc['ratio'],6),flush=True)
records=[]; summary=[]; project=[]; joint_rows=[]; source=[]
for layout in ['M5','M6','M1','M3','M4','M0','M2']:
    check(layout)
    gc.collect()
assert len(records)==1512 and len(summary)==14 and len(source)==7
dest.mkdir(exist_ok=True,parents=True)
for k,table in [('Zones',records),('Summary',summary),('Projections',project),('Sources',source),('Joints',joint_rows)]:
    rp.save(dest/(k+'.csv'),table)
