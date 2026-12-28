"""Re-evaluate prescribed bars on live signed combinations and 25% frame. Run from repository."""
from design import *
from forces import model,demands,sha

def beams(p,a,m,allq,picks):
    check=[]
    spans={s['beam']:s for s in rd.beam_zones(p,a.pulls)}
    hoops=rc.select_beam_hoops
    def links(*args,**kw):
        # The more conservative reduced tie dimensions are used even for the shifted bars.
        h,s=kw['tension'],kw['opposite']
        assert h.shift==s.shift
        kw.update(edge=41+h.shift,tie_centre=31+h.shift)
        return hoops(*args,**kw)
    for q in allq:
        span=spans[q['beam']]
        layout=picks[q['beam']]
        seq=itertools.cycle(dict.fromkeys(span['zones']))
        def prescribed(axial,hogging,torque,**kw):
            zone=next(seq)
            h,s=layout[zone][:2]
            assert kw['fy']==550 and kw['fck']==45 and np.abs(axial).max()<1.e-9
            for f in (h,s):
                assert max(kw['floor_area'],rc.beam_minimum_ratio(45,550)*800*depth(f))<=f.area<=.025*800*depth(f)
            assert not kw['column_face']or s.area>=h.area/2
            twist=rc.torsion_moment(torque,800,1000)
            ratio=max(float(np.max((hogging+twist)/strength(h,s))),float(np.max((twist-hogging)/strength(s,h))))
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
            assert abs(z['pull']-r.get('V_brace_pull_kN',0))<1.e-8
            r.update(top_extra_mm=h.extra,bottom_extra_mm=s.extra,top_outer=h.outer,bottom_outer=s.outer,inward_mm=h.shift,top_effective_mm=depth(h),bottom_effective_mm=depth(s),
                     clear_m=q['clear'],sway_length_m=q['L'],longitudinal_fy_MPa=550.,A=z['A'],B=z['B'],hog_case=z['hog_case'],sag_case=z['sag_case'],simple_kN=z['gravity'])
            check.append(r)
    return check

def columns(p,a,m,b):
    hoops=rc.select_column_hoops
    def confined(*args,**kwargs):
        values=hoops(*args,**kwargs)
        cg=kwargs['cage']
        # Use the entire outer set of transverse positions, @75 throughout all storeys.
        leg=cg.per_side
        tie=10. if cg.name=='D' else 12.
        pitch=60. if cg.name=='D' else 75.
        ash=.05*pitch*300.*45/550
        assert not values['reason'] and ash<=rc.bar_area(tie)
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

def run():
    if not __debug__:raise RuntimeError('Enable assertions')
    p,a,m=model(root.parent/'U800',root)
    data=demands(p,a,m)
    (root/'Demand.json').write_text(json.dumps(data,allow_nan=False),encoding='utf8')
    print('Fresh beam demands',len(data),flush=True)
    picks=search(data)
    assert len(picks)==750
    b=beams(p,a,m,data,picks)
    print('Final beam checks',len(b),Counter(x['reason'] for x in b),flush=True)
    c,j=columns(p,a,m,b)
    print('Column checks',len(c),Counter(x['reason'] for x in c),Counter(x['cage'] for x in c),flush=True)
    print('Joint checks',len(j),Counter((x['strong_column'],x['joint_shear']) for x in j),flush=True)
    (root/'Recheck.json').write_text(json.dumps(rd._clean([b,c,j]),allow_nan=False),encoding='utf8')
    from verify import verify
    verify()
if __name__=='__main__':run()
