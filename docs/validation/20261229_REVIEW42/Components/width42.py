"""Additional section sensitivity to width. Run from repository root beside check42.py. Does not start a solver."""
from check42 import load, update, ck, rc, rd, save, rows, sha, Path, sys, math, np, copy
from components.sections.definitions import rectangular_torsion_J

def run(key,dest):
    assert not dest.exists()
    p,a,loc,d,sec,s,schedule=load(key)
    update(d,sec)
    changed=copy.deepcopy(d)
    rows1=[]
    receiver={'287','295','321','331'}
    apex=set()
    for r in changed['beams']:
        if r['beam'] not in receiver:continue
        if r['zone']=='MIDDLE':
            assert r['apex_node'] in a.pulls
            apex.add(r['apex_node'])
        pts=sec[r['segments'][0]][4]
        w,h=1225.,1168.
        assert r['width_mm']==r['depth_mm']==h
        covers=[min(ext/2-abs(pt[i])-math.sqrt(pt[2]/math.pi)-16 for pt in pts)for i,ext in enumerate((w,h))]
        assert np.allclose(covers,[68.5,40])
        core=[ext-2*(cover+8)for ext,cover in zip((w,h),covers)]
        assert np.allclose(core,[1072,1072])
        gap=min(math.dist(u[:2],v[:2])-math.sqrt(u[2]/math.pi)-math.sqrt(v[2]/math.pi)
                for i,u in enumerate(pts) for v in pts[:i])
        assert gap>=40
        main=[pt for pt in pts if math.isclose(pt[2],rc.bar_area(40))]
        ratio=[sum(pt[2] for pt in main if sign*pt[1]>0)/(w*1092.)for sign in (1,-1)]
        assert min(ratio)>=rc.beam_minimum_ratio(45.,550.) and max(ratio)<=.025
        assert math.isclose(sum(pt[2] for pt in pts if pt not in main),6*rc.bar_area(20))
        r['width_mm']=w
        for sign,label in [(1,'Mr_sagging_kNm'),(-1,'Mr_hogging_kNm')]:
            layers=[(h/2-sign*z,area)for x,z,area in pts]
            r[label]=float(rc.moment_capacity(rc.interaction(w,h,layers,45.,550.),0.))
        rows1.append(dict(model=key,beam=r['beam'],zone=r['zone'],width_mm=w,depth_mm=h,span_mm=4675,
                     side_cover_mm=covers[0],vertical_cover_mm=covers[1],tie_core_width_mm=core[0],tie_core_depth_mm=core[1],
                     min_clear_mm=gap,top_count=r['top'][0],bottom_count=r['bottom'][0],top_pct=100*ratio[0],bottom_pct=100*ratio[1],
                     min_pct=100*rc.beam_minimum_ratio(45.,550.),max_pct=2.5,
                     Mr_hog_kNm=r['Mr_hogging_kNm'],Mr_sag_kNm=r['Mr_sagging_kNm'],gross_A_factor=w/h,
                     gross_I_major_factor=w/h,gross_I_other_factor=(w/h)**3,
                     gross_J_factor=rectangular_torsion_J(w,h)/rectangular_torsion_J(h,h),
                     gross_added_m2=(w-h)*h/1e6))
    assert len(rows1)==12 and len(apex)==4
    baseline,old,_=ck.columns(p,a,loc,d)
    c,j,pm=ck.columns(p,a,loc,changed)
    assert len(c)==450 and len(j)==900
    b,u=ck.beams(p,a,loc,changed)
    net=rd._joints(p,changed['beams'])
    selected={(n,'XY'[axis])for n,axes in net.items()for axis,side in axes.items()if any(r['beam'] in receiver for r in side.values())}
    assert len(selected)==4
    touched=set()
    records=[]
    for x,y in zip(old,j,strict=True):
        assert x["node"]==y['node'] and x['axis']==y['axis']
        if (y['node'],y['axis']) not in selected:
            assert x==y
            continue
        assert not y['roof'] and y['SCWB']=='pass' and y['link_use']<=1
        touched.add(y['column'])
        records.append(dict(model=key,column=y['column'],storey=y['storey'],node=y['node'],axis=y['axis'],
            Mr_columns_kNm=y['column_Mr'],Mr_beam_original_kNm=x['beam_Mr'],Mr_beam_trial_kNm=y['beam_Mr'],
            ratio_original=x['ratio'],ratio_trial=y['ratio'],minimum=y['required'],link_use=y['link_use']))
    assert len(records)==4
    allcols=max(max(v['strength_use'],v['supplemental'])for v in c)
    gov=min(v['ratio']for v in j if not v['roof'])
    full=[v for v in b if v['beam'] in receiver]
    assert len(full)==12
    summary=[dict(model=key,minimum_joint_ratio_nonroof=gov,minimum_affected_ratio=min(v['ratio_trial']for v in records),
            additional_joint_link_use=max(v['link_use']for v in j),column_governing=allcols,
            changed_column_V_count=sum(not math.isclose(r['V_kN'],t['V_kN'])for r,t in zip(baseline,c,strict=True)),
            apex_count=len(apex),maximum_imbalance_kN=max(a.pulls[n]for n in apex),
            apex_mechanism=max(v['mechanism']for v in full),max_flexure_torsion=max(v['moment_use']for v in full),
            governing_shear_torsion=max(v['tau_MPa']/4 for v in full))]
    dest.mkdir(parents=True)
    for name,data in [('SectionFit',rows1),('Hierarchy',records),('WidthSummary',summary)]:save(dest,name,data)
    print(summary[0]);print(records[0]);print(rows1[0])
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))
