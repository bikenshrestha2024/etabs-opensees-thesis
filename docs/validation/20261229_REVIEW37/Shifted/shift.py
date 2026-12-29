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
routes_path=out/'Study37/Routing/Routes.csv'
pairs_path=routes_path.with_name('Pairs.csv')
assert rp.sha(routes_path)=='f22283e68f03f5d19e557801ad7cfc234ef638393b3eed524d997cf5b6454615'
assert rp.sha(pairs_path)=='54b19e5cd0d9162f19f4b856f5d71d6b33dee198a8017b5dc9e63f06b437c6e6'
routes={(r['beam'],r['end']):r for r in rp.read(routes_path)}
assert len(routes)==72 and sum(float(r['bottom_lift_mm'])==55 for r in routes.values())==8
base={(x['layout'],x['beam'],x['zone']):x for x in rp.read(out/'Study37/Span/Zones.csv') if x['size_mm']=='1175'}
assert len(base)==756
basej={(x['layout'],x['node'],x['axis']):x for x in rp.read(out/'Study37/Span/Joints.csv') if x['size_mm']=='1175'}

def offset(rc,r,q):
    # Physical centres supplied by the independent geometry screen.
    top,bot,inside,outside,side,a,b,c=[float(q[k])for k in ('top_mm','bottom_mm','inner_mm','outer_mm','side_offset_mm','row1_mm','row2_mm','row3_mm')]
    pts=[(x,y,40)for y in [top,bot]for x in [-outside,-inside,0,inside,outside]]+[(x,y,20) for y in (a,b,c)for x in (-side,side)]
    assert min(min(587.5-abs(x),y,1175-y)-d/2 for x,y,d in pts)>=41
    gap=min(math.dist(p[:2],v[:2])-(p[2]+v[2])/2 for i,p in enumerate(pts)for v in pts[:i])
    assert gap>=40 and math.isclose(gap,float(q['within_gap_mm']))
    assert top==61+r['inward_mm'] and bot==1175-top-float(q['bottom_lift_mm'])
    r['top_effective_mm']=1175-top
    r['bottom_effective_mm']=bot
    for depth in (1175-top,bot):
        assert rc.beam_minimum_ratio(45,550)<=5*rc.bar_area(40)/(1175*depth)<=.025
    for positive,label in [(True,'Mr_sagging_kNm'),(False,'Mr_hogging_kNm')]:
        layers=[(y if positive else 1175-y,rc.bar_area(d)) for _,y,d in pts]
        curve=rc.interaction(1175.,1175.,layers,45.,550.)
        r[label]=float(rc.moment_capacity(curve,0.))
        assert r[label]>0 and math.isfinite(r[label])
    return [(x,587.5-y,d)for x,y,d in pts],gap

def shear(rc,u,r,q):
    # Recompute with actual effective depths and outer main-bar spacing.
    V=u['V_kN'];T=u['T_kNm']
    b1=2*float(q['outer_mm'])
    d1=float(q['bottom_mm'])-float(q['top_mm'])
    A=rc.bar_area(16)*8/75.
    stress=links=outer=0.
    for d in (r['top_effective_mm'],r['bottom_effective_mm']):
        tau=(V+1.6*T/1.175)*1000/(1175*d)
        tc=rc.table_19(100*5*rc.bar_area(40)/(1175*d),45)
        fs=rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT
        req=T*1e6/(b1*d1*fs) if tau>tc else 0.
        steel=max(req+V*1000/(2.5*d1*fs) if tau>tc else 0.,(tau-tc)*1175/fs,.4*1175/fs)
        stress=max(stress,tau);links=max(links,steel/A);outer=max(outer,req/(2*A/8))
    u.update(tau_MPa=stress,links=links,outer=outer,pitch_use=.75)
    u['strength_use']=max(u['moment_use'],u['mechanism'],stress/4,links,outer)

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
    for size in [1175]:
        rp.guard()
        detail=json.loads(gzip.decompress(file.read_bytes()))
        positions={};gaps={}
        head=dict(layout=layout,size_mm=size,trial='Shift55')
        for r in detail['beams']:
            key=(r['beam'],r['zone'])
            if key in sel:
                assert r['top']==[5,40,1] and r['bottom']==[13 if key[1]=='MIDDLE' else 5,40,1]
                assert r['hoops']==dict(legs=8,hoop_mm=16,spacing_mm=75)
                rp.change(ck.rc,r,r['top'][0],r['bottom'][0],40,size,size)
                if key in routes:
                    positions[key],gaps[key]=offset(ck.rc,r,routes[key])
                else:
                    positions[key],gaps[key]=cages._bars(dp._beam(r,25))
            else:
                positions[key]=f['beam_bar_centres_mm']['_'.join(key)]
        conflicts=cages._joint_screen(p,detail,positions,sel)
        assert sum(r['other']=='Column below' for r in conflicts)==72
        assert all(r['top_flush_gap_mm']>=17 for r in conflicts)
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
            before=base[layout,*key]
            if key in routes: shear(ck.rc,r,z,routes[key])
            for k in ['V_direct_kN','T_kNm','pull_shear_kN','unbalance_kN']:
                assert math.isclose(r[k],float(before[k]),abs_tol=1.e-8)
            row={**head,'lift_mm':routes.get(key,{}).get('bottom_lift_mm',0),'d_bottom_mm':z['bottom_effective_mm'],
                 'old_hog_kNm':before['hog_kNm'],'old_sag_kNm':before['sag_kNm'],'old_max':before['max_use'],**{k:r[k]for k in keys},'reference_D_mm':1175,'side_bars':str(z['side']),'clear_bar_mm':gaps[key],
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
        joint_rows.extend({**head,**r,'previous_ratio':basej[layout,str(r['node']),r['axis']]['ratio']} for r in changed)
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
          aligned_top_overlaps=sum(r['top_flush_gap_mm']<0 for r in conflicts),min_bar_clear_mm=min(gaps.values()))
        summary.append(result)
        print(layout,size,round(result['max_use'],6),result['beam'],result['over'],round(sc['ratio'],6),flush=True)
records=[]; summary=[]; project=[]; joint_rows=[]; source=[]
for layout in ['M5','M6','M1','M3','M4','M0','M2']:
    check(layout)
    gc.collect()
assert len(records)==756 and len(summary)==7 and len(source)==7
dest.mkdir(exist_ok=True,parents=True)
for k,table in [('Zones',records),('Summary',summary),('Sources',source),('Joints',joint_rows)]:
    rp.save(dest/(k+'.csv'),table)
