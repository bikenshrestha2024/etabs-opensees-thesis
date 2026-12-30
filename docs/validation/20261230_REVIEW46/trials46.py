"""Offline M5 Kocaeli XY. Hold the solved forces fixed and recheck the brace apex loads.
Use the original workspace and run from the repository with a fresh output path.
"""
from pathlib import Path
import sys, io, csv, gzip, json, math, hashlib, copy
import numpy as np
from collections import Counter
root=Path.cwd()
base=root.parent/'outputs'
sys.path[:0]=[str(root),str(base/'Study42/Components')]
from check42 import load, update, ck, rc, rd, split, beam_group, save, rows, sha, guard
from components.nonlinear_time_history.buckling_braces import round_section
assert __debug__
key='L5R40'
review=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_45'
d45=root/'docs/validation/20261230_REVIEW45'
job='L5R40_M5_Kocaeli_XY_ULS_1'
folder=base/'Study42/Trials/Runs'/job
adapter=base/'Study42/Adapter/L5R40'
def read(f):return json.loads(f.read_bytes())
def compressed(f):return list(csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode('utf-8-sig'))))
def single(f):
    entry,=rows(f)
    return entry
def write(out,name,records):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(records[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(records)
    content=buf.getvalue().encode('utf8')
    if name.endswith('.gz'):content=gzip.compress(content,mtime=0)
    with (out/name).open('xb') as f:f.write(content)
def number(r,k):return float(r[k])
def init():
    guard()
    pub=single(review/'L5Published.csv')
    f=read(folder/'Finished.json')
    assert pub['id']==job and pub['completed_sha256']==sha(folder/f['run']/'Completed.json')==f['completed_sha256']
    assert f['gate']['status']=='TRUNCATED_DIAGNOSTIC' and f['gate']['accepted_states']==3161
    details=d45/'Members'/job/'Details.csv.gz'
    assert sha(details)==next(r['sha256']for r in rows(d45/'Evidence.csv')if r['path']==details.relative_to(root).as_posix())
    md=compressed(details)
    assert len(md)==39409 and {d['model_sha256'] for d in md}=={pub['model_sha256']}
    p,a,loc,d,sec,s,plate=load(key)
    assert s[0]['model_sha256']==pub['model_sha256']
    assert s==[dict(r,bytes=int(r['bytes'])) for r in rows(base/'Study42/Components/L5R40/Sources.csv')]
    update(d,sec)
    return md,p,a,loc,d,sec,s
def frame_action(md,p,a,loc,d,sec,diameter,thickness,widths):
    # Copies exist only in this postprocessor. All 33 solved load cases are held fixed.
    guard()
    p=dict(p,frames=list(p['frames']))
    a=copy.copy(a)
    d=copy.deepcopy(d)
    area,inertia=round_section(diameter/1000,thickness/1000)
    for idx in loc:
        old=p['frames'][idx]
        if old['category']!='BRACE':continue
        props=dict(old['properties'],A=area,Iy=inertia,Iz=inertia,J=2*inertia,
                   round_m=[diameter/1000,thickness/1000],section=f'{diameter:g}*{thickness:g} CHS')
        p['frames'][idx]=dict(old,properties=props,physical_width_m=diameter/1000,physical_depth_m=diameter/1000)
    a.pulls=rd.brace_pulls(p,loc)
    assert len(a.pulls)==56
    bc=rd.design_braces(p,a,loc)
    assert len(bc)==112 and all(r['K']==1 and r['E_MPa']==200000 and r['buckling_alpha']==.34 and r['nbc_klr_pass'] for r in bc)
    for r in bc:
        forces=[v for v in md if v['object']==r['brace'] and v['key'] in ('brace_design_compression','brace_design_tension')]
        assert len(forces)==2
        for z in forces:
            k=z['key'].split('_')[-1]
            r[k+'_history_kN']=float(z['demand'])
            r[k+'_history_ref']=float(z['demand'])/r['design_'+k+'_kN']
    at={r['beam']:int(r['width_mm']) for r in d['beams'] if 'apex_node'in r}
    assert len(at)==56
    for q in d['beams']:
        if q['beam'] not in at:continue
        prev=at[q['beam']]
        w=widths.get(prev,prev)
        assert q['width_mm']==prev
        if w==prev:continue
        q['width_mm']=w
        h=q['depth_mm']
        pts=sec[q['segments'][0]][4]
        for sign,k in [(1,'Mr_sagging_kNm'),(-1,'Mr_hogging_kNm')]:
            layers=[(h/2-sign*z,bar)for _,z,bar in pts]
            q[k]=float(rc.moment_capacity(rc.interaction(w,h,layers,45.,550.),0.))
    beam=[]
    for method in ['ESM','MRSM','Gravity']:
        sub,idx=split(a,method)
        data=ck.beams(p,sub,loc,d)[0]
        assert len(data)==1778
        for item,q in zip(data,d['beams'],strict=True):
            item.update(method=method,original_mm=at.get(q['beam'],q['width_mm']))
            # Existing bar centroids stay fixed in the widened web.
            if q['beam'] in at:
                w=q['width_mm']
                pts=sec[q['segments'][0]][4]
                coords=[(x,z) for x,z,bar in pts if math.isclose(bar,rc.bar_area(40))]
                u,v=zip(*coords)
                b1=max(u)-min(u)
                d1=max(v)-min(v)
                assert min(b1,d1)>0
                fs=rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT
                T,V=item['T_kNm'],item['V_kN']
                hh=q['hoops']
                rate=rc.bar_area(hh['hoop_mm'])*hh['legs']/hh['spacing_mm']
                deff=min(q['top_effective_mm'],q['bottom_effective_mm'])
                tau=(V+1.6*T*1000/w)*1000/(w*deff)
                tc=rc.table_19(100*min(q['top'][0],q['bottom'][0])*rc.bar_area(40)/(w*deff),45)
                outer=T*1e6/(b1*d1*fs) if tau>tc else 0.
                item.update(tau_MPa=max(item['tau_MPa'],tau),links=max(item['links'],max(.40*w/fs,(tau-tc)*w/fs,
                    outer+V*1000/(2.5*d1*fs) if tau>tc else 0.)/rate),outer=max(item['outer'],outer*hh['legs']/(2*rate)))
            item['governing']=max(item['tau_MPa']/4,item['moment_use'],item['links'],item['outer'],item['pitch_use'],item['mechanism'])
            beam.append(item)
    return p,a,d,beam,bc
def summary(name,b,br):
    return dict(option=name,section=br[0]['section'],KLr=br[0]['slenderness'],tension_kN=br[0]['design_tension_kN'],
        compression_kN=br[0]['design_compression_kN'],elastic_brace=max(t['use']for t in br),
        tension=max(t['tension_history_ref']for t in br),compression=max(t['compression_history_ref']for t in br),
        apex_load_kN=max(t['unbalance_kN']for t in b),beam_peak=max(t['governing']for t in b),
        shear_torsion=max(t['tau_MPa']/4 for t in b),mechanism=max(t['mechanism'] for t in b),
        over_beams=len({t['beam']for t in b if t['governing']>1}),over_zones=len({(t['beam'],t['zone']) for t in b if t['governing']>1}))
def evaluate():
    md,p,a,loc,d,sec,s=init()
    options=[]
    trace=[]
    levels=[]
    results={}
    beamsets={}
    bracesets={}
    for name,D,T,widths in [
        ('Assigned',406.4,20,{}),('Four wider',406.4,20,{1168:1225}),
        ('Thicker CHS and four wider',406.4,25,{1168:1225}),
        ('508 CHS and four wider',508,18,{1168:1225}),
        ('A - larger beams, same CHS',406.4,20,{1168:1375,1175:1375,1250:1400}),
        ('C - larger beams, thicker CHS',406.4,25,{1168:1375,1175:1375,1250:1400}),
        ('B - larger beams, larger CHS',508,18,{1168:1375,1175:1375,1250:1400})]:
        pp,aa,dd,b,br=frame_action(md,p,a,loc,d,sec,D,T,widths)
        row=summary(name,b,br)
        options.append(row)
        print(name,round(row['shear_torsion'],6),row['over_beams'],round(row['mechanism'],6))
        code=name[0] if ' - larger beams' in name else ('Base' if name=='Assigned' else None)
        if code:
            beamsets[code]=[(v['beam'],v['zone'],v['width_mm'],v['depth_mm']) for v in dd['beams']]
            bracesets[code]=[(v['brace'],v['segment'],v['tension_history_kN'],v['compression_history_kN']) for v in br]
            results[code+'Beams.csv.gz']=b
            results[code+'Braces.csv']=br
            for st in (13,25):
                ids={v['beam'] for v in dd['beams'] if 'apex_node'in v and (v['z_m']==51.8)==(st==13)}
                g=[v for v in b if v['beam']in ids]
                h=[v for v in br if (v['z_m']==95.8)==(st==25)]
                assert len(ids)==28 and len(g)==252 and len(h)==56, (st,len(ids),len(g),len(h),set(v['z_m']for v in br))
                levels.append(dict(trial=code,storey=st,beams=len(ids),braces=len(h),
                    max_beam=max(g,key=lambda v:v['tau_MPa'])['beam'],
                    max_compression_brace=max(h,key=lambda v:v['compression_history_ref'])['brace'],
                    over_tension=sum(v['tension_history_ref']>1 for v in h),
                    over_compression=sum(v['compression_history_ref']>1 for v in h),**summary(name,g,h)))
        for method in ['ESM','MRSM','Gravity']:
            for w in (1168,1175,1250):
                subset=[r for r in b if r['method']==method and r['original_mm']==w and r['unbalance_kN']>0]
                peak=max(subset,key=lambda r:r['governing'])
                trace.append(dict(option=name,method=method,prior_mm=w,width_mm=peak['width_mm'],depth_mm=peak['depth_mm'],
                    beams=len({r['beam']for r in subset}),shear_torsion=max(r['tau_MPa']/4 for r in subset),
                    flexure_torsion=max(r['moment_use']for r in subset),mechanism=max(r['mechanism']for r in subset),
                    links=max(max(r['outer'],r['links'])for r in subset),governing=peak['governing'],beam=peak['beam'],zone=peak['zone']))
    assert math.isclose(options[0]['shear_torsion'],1.025476911890649)
    assert options[0]['over_beams']==4 and options[1]['over_beams']==0
    assert math.isclose(trace[9]['shear_torsion'],.9753441497351056)
    assert len(br)==112 and len(b)==5334 and options[-1]['over_beams']==0
    columns,joints,pm=ck.columns(pp,aa,loc,dd)
    assert len(columns)==450 and len(joints)==900
    summary_cols=dict(sections=len(columns),pm_max=float(pm.max()),column_max=max(max(v['strength_use'],v['supplemental'])for v in columns),
        joints=len(joints),joint_link=max(u['link_use'] for u in joints),
        nonroof_min=min(u['ratio']for u in joints if not u['roof']),scwb_review=sum(u['SCWB']=='review'for u in joints))
    print(summary_cols)
    changed=[]
    for q,orig in zip(dd['beams'],d['beams'],strict=True):
        w,h=q['width_mm'],q['depth_mm']
        if w==orig['width_mm']:continue
        pts=sec[q['segments'][0]][4]
        min_as=rc.beam_minimum_ratio(45.,550.)
        ratios=[f[0]*rc.bar_area(f[1])/(w*depth) for f,depth in [(q['top'],q['top_effective_mm']),(q['bottom'],q['bottom_effective_mm'])]]
        changed.append(dict(beam=q['beam'],zone=q['zone'],storey=13 if q['z_m']==51.8 else 25,previous_mm=orig['width_mm'],width_mm=w,depth_mm=h,
            segments=' '.join(map(str,q['segments'])),top_bars=q['top'][0],bottom_bars=q['bottom'][0],min_steel=min_as,
            top_ratio=ratios[0],bottom_ratio=ratios[1],steel_ok=min_as<=min(ratios) and max(ratios)<=.025,
            min_side_cover_mm=min(w/2-abs(x)-math.sqrt(area/math.pi)-q['hoops']['hoop_mm']for x,z,area in pts),
            depth_ratio=4*h/(1000*q['sway_length_m']),relative_to_column_mm=w-1300))
    assert len(changed)==168
    print('steel open',sum(not q['steel_ok'] for q in changed),'depth check',max(q['depth_ratio']for q in changed))
    assert beamsets['A']==beamsets['B']==beamsets['C'] and len(set(beamsets['A'])-set(beamsets['Base']))==168
    assert all(z==bracesets['Base'] for z in bracesets.values())
    assert options[-3]['over_beams']==0 and options[-3]['compression']>1>options[-1]['compression']
    return {**results,'Levels.csv':levels,'FrameOptions.csv':options,'FrameGroups.csv':trace,'Receivers.csv':changed,'JointChecks.csv':[summary_cols],
            'JointDetails.csv.gz':joints,'ColumnFrames.csv.gz':columns,'Sources.csv':s}
if __name__=='__main__':
    out=Path(sys.argv[1])
    assert not out.exists()
    results=evaluate()
    out.mkdir()
    for k,records in results.items():write(out,k,records)
