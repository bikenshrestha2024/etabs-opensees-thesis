"""Isolated frame check. Run from the solver checkout with the sibling Cage17 and Taper17 study folders.
No writes to a case, solver input, queue or control file. Recheck all 41 grouped actions, including both spectra and FRAME25."""
import json, sys, os, gzip, math, psutil
from pathlib import Path
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'Cage17'))
if os.name=='nt': psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
from install import dr,dp,rd,rc,rows,write,Capture,sha,need
import check as ck
def run(m):
    base=here.parent/'Cage17'/m
    path=base/'CandidateSections.json.gz'
    ref,=rows(base/'FrameChecks.csv')
    need(sha(path)==ref['section_sha256'],'Wrong sections')
    p,a,loc,receipt=ck.load(here.parent/'Taper17',m)
    need(len([k for k in a.names if k.startswith('MRSM')])==12,'Missing spectra')
    out=here/m
    out.mkdir(exist_ok=True)
    summary=[];details=[];changes=[];groups=[]
    for count,dia,pitch in [(3,40,300),(5,32,300),(4,36,300),(4,40,300),(5,32,250),(4,36,250),(4,40,250)]:
        version=f'{count}D{dia}-{pitch}'
        detail=json.loads(gzip.decompress(path.read_bytes()))
        need(detail['model_sha256']==receipt['model_sha256']==ref['model_sha256'],'Model identity')
        target={('298','END'),('306','START')}
        for r in detail['beams']:
            key=(r['beam'],r['zone'])
            if key in [('298','MIDDLE'),('306','MIDDLE')]:
                h=r['hoops']
                need((h['legs'],h['hoop_mm'],h['spacing_mm'])==(6,12,300),'Middle link schedule')
                h['spacing_mm']=pitch
            if key not in target: continue
            target.remove(key)
            edge=25+rd.HOOP_ALLOWANCE+r['inward_mm']
            w,H=r['width_mm'],r['depth_mm']
            face=rc.Face(count,dia,1)
            gap=(w-2*edge-count*dia)/(count-1)
            need(gap>=max(25,dia) and face.area>=3*rc.bar_area(40),'Fit')
            need((w,H,r['z_m'])==(650,1050,79.8),'Beam identity')
            for field in ('top','bottom'):
                need(r[field]==[3,40,1] and r[field+'_extra_mm']==0,'Check geometry before extending trial')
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
        if count==3:
            initial=j
            for measure,val in [('max_beam',max(x['strength_use'] for x in b)),('max_column',max(x['strength_use'] for x in c)),('min_SCWB',min(x['ratio'] for x in j if not x['roof']))]:
                need(math.isclose(float(ref[measure]),val,rel_tol=1e-9),measure)
        for y,x in zip(initial,j,strict=True):
            if y['beam_Mr']!=x['beam_Mr']:
                changes.append(dict(layout=m,trial=version,original_ratio=y['ratio'],**x))
        for x in b:
            if x['beam'] in ('298','306'):
                details.append(dict(layout=m,trial=version,**x))
        for i,k in enumerate(a.names):
            groups.append(dict(layout=m,trial=version,action=k,beam_flex=f[i].max(),column_PM=pm[i].max()))
        summary.append(dict(layout=m,trial=version,middle_mm=pitch,area_mm2=face.area,effective_mm=rc.effective_depth(H,face,edge),clear_mm=gap,Mr_kNm=mr,
            catalogue=face in rc.beam_faces(w,edge),local_flex=max(x['moment_use'] for x in b if (x['beam'],x['zone']) in [('298','END'),('306','START')]),
            local_links=max(max(x['links'],x['outer'])for x in b if x['beam'] in ('298','306')),
            all_flex=f.max(),beam_peak=max(x['strength_use']for x in b),beam_links=max(max(x['links'],x['outer']) for x in b),
            beam_over=sum(x['strength_use']>1 or x['pitch_use']>1 for x in b),mechanism=max(x['mechanism'] for x in b),
            column_PM=pm.max(),column_peak=max(x['strength_use']for x in c),supplemental=max(x['supplemental']for x in c),
            min_SCWB=min(x['ratio']for x in j if not x['roof']),joint_link=max(x['link_use']for x in j),
            column_over=sum(x['strength_use']>1 for x in c),joint_flags=sum(x['SCWB']=='review' or x['link_use']>1 for x in j),approved=False))
        print(m,version,summary[-1]['local_flex'],summary[-1]['beam_peak'],summary[-1]['beam_over'],flush=True)
    for file,data in [('Trial',summary),('Local',details),('AffectedJoints',changes),('Groups',groups)]:
        if data:write(out/(file+'.csv'),data)
if __name__=='__main__':
    for m in sys.argv[1:] or ['M0']:run(m)
