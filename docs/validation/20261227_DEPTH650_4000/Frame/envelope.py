"""Size ONE link pattern at each zone for both reaction assumptions, with both bending signs."""
from pathlib import Path
from unittest.mock import patch
from audit import HERE, read, write, close
from design import Face,depth,rc

def face(row,label):
    db,outer,inner,extra=[float(row[label+k])for k in ('_diameter_mm','_outer','_inner','_extra_gap_mm')]
    v=Face(int(outer+inner),db,int(outer),float(row['inward_mm']),extra,float(row['depth_mm']))
    close(depth(v),row[label+'_d_mm'])
    return v

def check(folder):
    rows=[]
    for r in read(folder,'Beams'):
        top,bot=face(r,'top'),face(r,'bottom')
        zone=r['zone']
        elems=[]
        torque=float(r['T_kNm'])
        assert top.shift>=-4
        for name,stress in [('pull_kN','tau_MPa'),('max_pull_kN','max_pull_tau_MPa')]:
            V=1.05*max(float(r[k])for k in ('analysis_kN','capacity_kN',name))
            for f in (top,bot):
                with patch.object(rc,'effective_depth',lambda D,f,e:depth(f)):
                    limits=rc._beam_hoop_limits(V,torque,width=float(r['width_mm']),depth=float(r['depth_mm']),edge=41+top.shift,
                             tension=f,fck=45,fy=550,hinge=zone!='MIDDLE' or float(r['max_pull_kN'])>0,
                             smallest_bar=min(top.diameter,bot.diameter),tie_centre=31+max(0,top.shift))
                elems.append(limits)
            close(max(t[0]for t in elems[-2:]),r[stress])
        max_tau=max(t[0]for t in elems)
        need=max(t[2]for t in elems)
        outer=max(t[3]for t in elems)
        limit=min(t[4]for t in elems)
        def use(dia,legs,pitch):
            one=rc.bar_area(dia)/pitch
            return max(max_tau/4.,need/(legs*one),outer/(2*one),pitch/limit)
        base=(float(r['tie_mm']),int(r['links']),float(r['pitch_mm']))
        choices=[(dia,legs,pitch)for dia in (10.,12.,16.)for legs in (4,6)
                 for pitch in (75.,100.,125.,150.,200.,250.,300.)if 41+min(0,top.shift)-dia>=25 and use(dia,legs,pitch)<=1. and (float(r['width_mm'])-62)/(legs-1)<=300.]
        # Retain the physical baseline and record an explicit failure if no
        # tested ties can satisfy the alternate support-reaction envelope.
        pick=base if use(*base)<=1 or not choices else min(choices,key=lambda q:(rc.bar_area(q[0])*q[1]/q[2],-q[2]))
        dia,legs,pitch=pick
        assert 41+min(0,top.shift)-dia>=25 and (use(*pick)<=1. or not choices)
        rows.append(dict(beam=r['beam'],zone=zone,storey=r['storey'],top_d_mm=depth(top),bottom_d_mm=depth(bot),
                  support_tie_mm=base[0],support_legs=base[1],support_pitch_mm=base[2],
                  support_pattern_use_on_both=use(*base),upgrade=pick!=base,envelope_ok=use(*pick)<=1,
                  tie_mm=dia,legs=legs,pitch_mm=pitch,max_MPa=max_tau,
                  required_mm2_per_m=1000*need,provided_mm2_per_m=1000*legs*rc.bar_area(dia)/pitch,
                  required_outer_mm2_per_m=1000*outer,provided_outer_mm2_per_m=2000*rc.bar_area(dia)/pitch,
                  spacing_limit_mm=limit,stress_use=max_tau/4.,total_steel_use=need*pitch/(legs*rc.bar_area(dia)),
                  outer_steel_use=outer*pitch/(2*rc.bar_area(dia)),pitch_use=pitch/limit))
    assert len(rows)==len({(v['beam'],v['zone'])for v in read(folder,'Beams')})
    assert len({v['beam']for v in rows})==750
    write(folder/'EnvelopeLinks.csv',rows)
    indexed={(r['beam'],r['zone']):r for r in rows}
    corners=[]
    for r in read(folder,'CornerDetails'):
        t=indexed[r['beam'],r['end']]
        corners.append(dict(r,links=t['legs'],tie_mm=t['tie_mm'],pitch_mm=t['pitch_mm'],
                            envelope_link_upgrade=t['upgrade']))
    assert len(corners)==16
    write(folder/'CornerEnvelope.csv',corners)
    return dict(branch=folder.name,locations=len(rows),flags=sum(not r['envelope_ok']for r in rows),stronger_links=sum(r['upgrade']for r in rows),
                stronger_at_corners=sum(r['envelope_link_upgrade']for r in corners),
                max_stress_use=max(r['stress_use']for r in rows),
                max_total_steel_use=max(r['total_steel_use']for r in rows),
                max_outer_steel_use=max(r['outer_steel_use']for r in rows),
                max_pitch_use=max(r['pitch_use']for r in rows))
if __name__=='__main__':
    assert __debug__
    summaries=[check(HERE/'Corner25'/k)for k in ('DirectPull','YieldCap')]
    write(HERE/'Corner25/LinkSummary.csv',summaries)
    for r in summaries:print(r)
