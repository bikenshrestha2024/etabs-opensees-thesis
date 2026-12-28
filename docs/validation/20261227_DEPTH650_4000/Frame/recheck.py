"""Re-evaluate prescribed bars on live signed combinations and 25% frame. Run from repository."""
from design import *
from forces import demands,sha
from direct import route

def beams(p,a,m,allq,picks):
    check=[]
    spans={s['beam']:s for s in rd.beam_zones(p,a.pulls)}
    hoops=rc.select_beam_hoops
    def links(*args,**kw):
        # Preserve minimum tie dimensions for the shifted bars.
        h,s=kw['tension'],kw['opposite']
        assert h.shift==s.shift
        kw.update(edge=41+h.shift,tie_centre=31+max(0,h.shift))
        result=hoops(*args,**kw)
        # Keep projected leg spacing within 300 mm for the wider members.
        if (kw['width']-62)/(result['legs']-1)>300:
            assert result['legs']==4
            result['legs']=6
            result['provided_mm2_per_m']*=1.5
            result['use']=max(result['stress_MPa']/4,result['needed_mm2_per_m']/result['provided_mm2_per_m'])
        if h.shift<0:
            # A 37 mm bar offset permits 25 mm cover and a 12 mm link.
            assert h.shift>=-4
            rate=6*rc.bar_area(12)/75.
            req=result['needed_mm2_per_m']/1000
            limits=[rc._beam_hoop_limits(*args,width=kw['width'],depth=kw['depth'],edge=kw['edge'],
                      tension=f,fck=45,fy=550,hinge=kw['hinge'],smallest_bar=kw['smallest_bar'],tie_centre=kw['tie_centre'])for f in (h,s)]
            use=max(req/rate,result['stress_MPa']/4,max(x[3]for x in limits)/(rate/3),75/min(x[4]for x in limits))
            result.update(hoop_mm=12.,spacing_mm=75.,legs=6,provided_mm2_per_m=rate*1000,use=use,
                          reason='SECTION_TOO_SMALL_FOR_SHEAR' if use>1. else '')
        return result
    for q in allq:
        span=spans[q['beam']]
        width=q['zone']['START']['width']
        layout=picks[q['beam']]
        seq=itertools.cycle(dict.fromkeys(span['zones']))
        def prescribed(axial,hogging,torque,**kw):
            zone=next(seq)
            h,s=layout[zone][:2]
            assert kw['depth']==q['depth'] and kw['width']==width and kw['fy']==550 and kw['fck']==45 and np.abs(axial).max()<1.e-9
            for f in (h,s):
                assert max(kw['floor_area'],rc.beam_minimum_ratio(45,550)*width*depth(f))<=f.area<=.025*width*depth(f)
            assert not kw['column_face']or s.area>=h.area/2
            twist=rc.torsion_moment(torque,width,q['depth'])
            ratio=max(float(np.max((hogging+twist)/strength(h,s,width))),float(np.max((twist-hogging)/strength(s,h,width))))
            assert abs(ratio-layout[zone][5])<1.e-9
            return h,s,ratio,''
        def menu(*args):
            return (layout['MIDDLE'][1],)
        with patch.object(rd,'beam_zones',lambda *_:[span]),patch.object(rc,'select_beam_faces',prescribed),patch.object(rc,'beam_faces',menu),patch.object(rc,'effective_depth',lambda D,f,e:depth(f)),patch.object(rc,'select_beam_hoops',links),patch.object(rc,'OVERSTRENGTH',1.4*q['clear']/q['L']):
            fresh=rd.design_beams(p,a,m)
        for r in fresh:
            zone=r['zone']
            h,s=layout[zone][:2]
            z=q['zone'][zone]
            assert abs(z['V']-r['V_analysis_kN'])<1.e-8 and abs(z['T']-r['T_kNm'])<1.e-8
            assert abs(z['max_pull']-r.get('V_brace_pull_kN',0))<1.e-8
            r.update(max_pull_kN=z['max_pull'],max_pull_tau=r['hoops']['stress_MPa'],max_pull_use=r['use'],max_pull_reason=r['reason'])
            if z['pull']!=z['max_pull']:
                r['V_brace_pull_kN']=z['pull']
                assert zone!='MIDDLE'
                with patch.object(rc,'effective_depth',lambda D,f,e:depth(f)):
                    local=links(1.05*max(z['pull'],r['V_analysis_kN'],r['V_capacity_kN']),r['T_kNm'],
                        width=width,depth=q['depth'],edge=41,tension=h,opposite=s,fck=45,fy=550,hinge=True,
                        smallest_bar=min(h.diameter,s.diameter),tie_centre=31)
                reasons=[v for v in r['reason'].split(';') if v and v!='SECTION_TOO_SMALL_FOR_SHEAR']
                if local['reason']:reasons.append(local['reason'])
                r.update(hoops=local,use=max(r['bending_use'],local['use']),reason=';'.join(reasons))
            r.update(top_extra_mm=h.extra,bottom_extra_mm=s.extra,top_outer=h.outer,bottom_outer=s.outer,inward_mm=h.shift,top_effective_mm=depth(h),bottom_effective_mm=depth(s),
                     clear_m=q['clear'],sway_length_m=q['L'],longitudinal_fy_MPa=550.,A=z['A'],B=z['B'],hog_case=z['hog_case'],sag_case=z['sag_case'],simple_kN=z['gravity'])
            check.append(r)
    return check

def columns(p,a,m,b):
    hoops=rc.select_column_hoops
    def confined(*args,**kwargs):
        values=hoops(*args,**kwargs)
        cg=kwargs['cage']
        # Hold the selected transverse cage throughout each column. Keep D at Ø10/60,
        # other cages at Ø12/75. A failed generic menu must not silently clear here.
        assert round(kwargs['clear_mm'],4)in (2650,2750,2850,2950)
        values['clear_mm']=round(kwargs['clear_mm'],4)
        assert values.get('reason') in ('','SECTION_TOO_SMALL_FOR_SHEAR'), values
        leg=cg.per_side
        tie=10. if cg.name=='D' else 12.
        pitch=60. if cg.name=='D' else 75.
        ash=max(.18*((1300/1220)**2-1),.05)*pitch*300.*45/550
        assert ash<=rc.bar_area(tie)
        outer=max(x for x,y,d in points(cg))
        track=sorted(y for x,y,d in points(cg)if x==outer)
        assert len(track)==leg
        track[0],track[-1]=-610+tie/2,610-tie/2
        link=max(np.diff(track))+tie
        assert link<=300
        provided=leg*rc.bar_area(tie)/pitch
        use=max(values['stress_MPa']/4.,values['needed_mm2_per_m']/1000/provided,ash/rc.bar_area(tie))
        values.update(hoop_mm=tie,legs=leg,link_mm=link,spacing_mm=pitch,middle_spacing_mm=pitch,
                      ash_needed_mm2=ash,ash_provided_mm2=rc.bar_area(tie),provided_mm2_per_m=1000*provided,
                      use=use,reason='COLUMN_LINKS' if use>1 else '')
        return values

    lookup={(c.count,c.diameter):c for c in CAGES}
    with patch.object(rc,'column_cages',lambda *_:CAGES),patch.object(rc,'column_curve',curve),patch.object(rc,'select_column_hoops',confined):
        c,j=rd.design_columns(p,a,m,b,column_fy=550.)
        # Keep the denser cage through the floor-13 joint. This prevents the
        # outgoing and incoming vertical bars from closing a through channel.
        heavy={(r["x_m"],r["y_m"])for r in c if r["bars"]==56}
        if heavy:
            fixed={r["segment"]:r for r in c}
            def actual(r):
                if (r["x_m"],r["y_m"])in heavy and r["storey"]<=14:
                    return CAGES[-1]
                return lookup[(r["bars"],r["bar_mm"])]
            with patch.object(rc,"saved_cage",actual):
                c,j=rd.design_columns(p,a,m,b,column_fy=550.,fixed_cages=fixed)
    for row in c:
        cg=lookup[(row['bars'],row['bar_mm'])]
        row['cage']=cg.name
        row['steel_mm2']=cg.area
        row['n36']=sum(d==36 for x,y,d in points(cg))
        row['n40']=sum(d==40 for x,y,d in points(cg))
        row['largest_bar_mm']=row.pop('bar_mm')
        row.pop('bundle')
        row.pop('corner_bars')
    return c,j
