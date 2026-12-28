"""M6 SLS wall-end fixed-force sensitivity only. No anchorage or wall interface approval. Run from the solver checkout with the sibling Cage17 and Taper17 study folders.
No writes to a case, solver input, queue or control file. Recheck all 41 grouped actions, including both spectra and FRAME25."""
import json, sys, os, gzip, math, psutil
from pathlib import Path
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[2]/'Cage17'))
if os.name=='nt': psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
from install import dr,dp,rd,rc,rows,write,Capture,sha,need
import check as ck
def run(m):
    need(psutil.virtual_memory().available>1.55*2**30,'RAM')
    base=here.parents[2]/'Cage17'/m
    path=base/'CandidateSections.json.gz'
    ref,=rows(base/'FrameChecks.csv')
    need(sha(path)==ref['section_sha256'],'Wrong sections')
    p,a,loc,receipt=ck.load(here.parents[2]/'Taper17',m)
    need(len([k for k in a.names if k.startswith('MRSM')])==12,'Missing spectra')
    out=here
    out.mkdir(exist_ok=True)
    summary=[];details=[];changes=[];groups=[]
    for count,dia,pitch,mid in [(4,40,100,200),(5,36,100,200),(7,32,100,200),(5,40,100,200),(5,36,75,200),(7,32,75,175),(5,40,75,150)]:
        need(psutil.virtual_memory().available>1.55*2**30,'RAM')
        version=f'{count}D{dia}-end{pitch}-mid{mid}'
        detail=json.loads(gzip.decompress(path.read_bytes()))
        need(detail['model_sha256']==receipt['model_sha256']==ref['model_sha256'],'Model identity')
        ends={('795','END'),('798','START'),('799','START'),('802','END')}
        members={k for k,z in ends}
        target=set(ends)
        for r in detail['beams']:
            key=(r['beam'],r['zone'])
            if key[0] in members and key[1]=='MIDDLE':
                h=r['hoops']
                need((h['legs'],h['hoop_mm'],h['spacing_mm'])==(6,12,200),'Middle link schedule')
                h['spacing_mm']=mid
            if key not in target: continue
            target.remove(key)
            h=r['hoops']
            need((h['legs'],h['hoop_mm'],h['spacing_mm'])==(4,10,100),'Wall-end link schedule')
            h['spacing_mm']=pitch
            edge=25+rd.HOOP_ALLOWANCE+r['inward_mm']
            w,H=r['width_mm'],r['depth_mm']
            face=rc.Face(count,dia,1)
            gap=(w-2*edge-count*dia)/(count-1)
            need(gap>=max(25,dia) and face.area>=4*rc.bar_area(40),'Fit')
            need((w,H,r['z_m'])==(650,1050,24.0),'Beam identity')
            for field in ('top','bottom'):
                need(r[field]==[4,40,1] and r[field+'_extra_mm']==0,'Check geometry before extending trial')
                r[field]=[count,dia,1]
                r[field+'_outer']=count
                r[field+'_effective_mm']=rc.effective_depth(H,face,edge)
            curve=rc.beam_curve(w,H,face,face,edge,45.,550.)
            mr=float(rc.moment_capacity(curve,0.))
            r['Mr_hogging_kNm']=r['Mr_sagging_kNm']=mr
        need(not target,'Missing beam ends')
        model=dr.DesignedModel(Capture(),detail,confine_all_ends=True)
        with patch.object(dr,'beam_section',dp._beam), patch.object(dr,'column_section',dp._column), patch.object(rd,'FY',550.):
            tags=model.frames(p)
        need(len(tags)==3750 and all(model.frame_cores.values()),'Confinement')
        b,f=ck.beams(p,a,loc,detail)
        c,j,pm=ck.columns(p,a,loc,detail)
        if not summary:
            initial=j
            for measure,val in [('max_beam',max(x['strength_use'] for x in b)),('max_column',max(x['strength_use'] for x in c)),('min_SCWB',min(x['ratio'] for x in j if not x['roof']))]:
                need(math.isclose(float(ref[measure]),val,rel_tol=1e-9),measure)
        for y,x in zip(initial,j,strict=True):
            if y['beam_Mr']!=x['beam_Mr']:
                changes.append(dict(layout=m,trial=version,original_ratio=y['ratio'],**x))
        for x in b:
            if x['beam'] in members:
                details.append(dict(layout=m,trial=version,**x))
        for i,k in enumerate(a.names):
            groups.append(dict(layout=m,trial=version,action=k,beam_flex=f[i].max(),column_PM=pm[i].max()))
        summary.append(dict(layout=m,trial=version,end_mm=pitch,middle_mm=mid,area_mm2=face.area,effective_mm=rc.effective_depth(H,face,edge),clear_mm=gap,Mr_kNm=mr,
            catalogue=face in rc.beam_faces(w,edge),local_flex=max(x['moment_use'] for x in b if (x['beam'],x['zone']) in ends),
            local_links=max(max(x['links'],x['outer'])for x in b if x['beam'] in members),
            all_flex=f.max(),beam_peak=max(x['strength_use']for x in b),beam_links=max(max(x['links'],x['outer']) for x in b),
            beam_over=sum(x['strength_use']>1 or x['pitch_use']>1 for x in b),mechanism=max(x['mechanism'] for x in b),
            column_PM=pm.max(),column_peak=max(x['strength_use']for x in c),supplemental=max(x['supplemental']for x in c),
            min_SCWB=min(x['ratio']for x in j if not x['roof']),joint_link=max(x['link_use']for x in j),
            column_over=sum(x['strength_use']>1 for x in c),joint_flags=sum(x['SCWB']=='review' or x['link_use']>1 for x in j),approved=False))
        print(m,version,summary[-1]['local_flex'],summary[-1]['beam_peak'],summary[-1]['beam_over'],flush=True)
    need(not changes,'Wall-only changes should not alter SCWB at column joints')
    for file,data in [('Trial',summary),('Local',details),('AffectedJoints',changes),('Groups',groups)]:
        if data:write(out/(file+'.csv'),data)
if __name__=='__main__':
    run('M6')
